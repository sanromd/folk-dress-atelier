"""Embroidery format, version 1 (docs/embroidery.md): motifs and placements as data.

A design's embroidery can come as data instead of Python code (compositions.py, placement.py), so a design made
outside this repository (atelier-studio plan, section 10.4) reaches the engine and the app. The object goes in the
spec's `placements` field in place of a placement set name:

    {"embroidery": 1,
     "motifs": [{"key": "rose_spray", "name": "...", "label": "new", "source": "...",
                 "threads": {"red": {"hex": "#b3182a", "brand": "DMC", "code": "321"}},
                 "elements": [{"kind": "fill", "pts": [[0, 0], [4, 0], [2, 5]], "thread": "red", "stitch": "satin",
                               "angle": 90, "width": 0.6, "region": 1}]}],
     "placements": [{"motif": "rose_spray", "piece": "A-3", "layout": "single",
                     "anchor": {"edge": "cap", "at": "mid"}, "offset_mm": [0, 40], "scale": "chest",
                     "mirror": false, "ground": "#f2ead8"}]}

Motifs are in mm at 1:1 (size 110). Elements have the fields of embroidery.El. A counted band is a `chart` (rows of
one-character cells, a key from cell to thread, the cell size in mm) in place of `elements`. Placements sit on the
drafted pieces (cm). Checks come back as text codes: the work inside the seam line with its margin at every size,
satin areas no longer than SATIN_MAX_MM, and contrast against the ground.
"""
from __future__ import annotations

import math
import re

from shapely.affinity import rotate, scale as sscale, translate
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from . import embroidery as E
from .strings import T

FORMAT = 1
KINDS = ("fill", "line", "knot")
STITCHES = tuple(E.STITCH_LABEL)              # satin, longshort, chain, stem, knot, cross
LABELS = ("documented", "adapted", "new", "client")
LAYOUTS = ("single", "row", "between")
ANCHOR_AT = ("start", "mid", "end")
SCALES = ("fixed", "chest")
MARGIN_SEAM = 1.2        # cm inside a seam line that joins another piece (placement.MARGIN, project rule)
MARGIN_FINISHED = 0.5    # cm inside a finished edge that joins no piece (turned-under band edge, binding; inferred)
SATIN_MAX_MM = 8.0       # longest satin stitch; longer floats snag (hand-embroidery practice, recalled)
CONTRAST_MIN = 1.5       # lowest contrast ratio (WCAG formula) of the motif's strongest thread against the ground (inferred)
MAX_MOTIFS, MAX_ELEMENTS, MAX_POINTS = 64, 4000, 200000     # size limits for untrusted input (inferred)
HEX = re.compile(r"#[0-9a-fA-F]{6}")
KEY = re.compile(r"[a-z][a-z0-9_]{0,39}")
PIECE = re.compile(r"[A-Z][A-Z0-9]?(-[0-9]{1,2})?")


# ================================================================================================ validation
def validate(emb, garments=None) -> list:
    """Problems with an embroidery object, as text codes (empty when it can be placed). `garments` = the spec's
    garment codes; a placement on another garment is an error."""
    if not isinstance(emb, dict) or emb.get("embroidery") != FORMAT:
        return [T("emb.version", v=FORMAT)]
    errs = []
    extra = set(emb) - {"embroidery", "motifs", "placements"}
    for k in sorted(extra):
        errs.append(T("emb.key", key=str(k), where="embroidery"))
    motifs = emb.get("motifs")
    if not isinstance(motifs, list) or not motifs or len(motifs) > MAX_MOTIFS:
        return errs + [T("emb.motifs", max=MAX_MOTIFS)]
    keys, n_el, n_pts = set(), 0, 0
    for m in motifs:
        if not isinstance(m, dict) or not KEY.fullmatch(str(m.get("key", ""))) or m.get("key") in keys:
            errs.append(T("emb.motif_key", key=str(m.get("key") if isinstance(m, dict) else m)))
            continue
        k = m["key"]
        keys.add(k)
        for f in sorted(set(m) - {"key", "name", "label", "source", "threads", "elements", "chart", "period_mm"}):
            errs.append(T("emb.key", key=str(f), where=k))
        if m.get("label") not in LABELS:
            errs.append(T("emb.label", motif=k, labels=", ".join(LABELS)))
        if not isinstance(m.get("source"), str) or not m["source"].strip():
            errs.append(T("emb.source", motif=k))
        threads = m.get("threads")
        if not isinstance(threads, dict) or not threads:
            errs.append(T("emb.threads", motif=k))
            threads = {}
        for tk, tv in threads.items():
            if not KEY.fullmatch(str(tk)) or not isinstance(tv, dict) or not HEX.fullmatch(str(tv.get("hex", ""))) \
                    or not isinstance(tv.get("code"), str) or not isinstance(tv.get("brand"), str):
                errs.append(T("emb.thread", motif=k, thread=str(tk)))
        if ("elements" in m) == ("chart" in m):
            errs.append(T("emb.body", motif=k))
            continue
        if "period_mm" in m and not _num(m["period_mm"], 1.0, 1000.0):
            errs.append(T("emb.value", motif=k, key="period_mm"))
        if "chart" in m:
            errs += _check_chart(k, m["chart"], threads)
            continue
        els = m["elements"]
        if not isinstance(els, list) or not els:
            errs.append(T("emb.body", motif=k))
            continue
        for i, e in enumerate(els, 1):
            n_el += 1
            errs += _check_element(k, i, e, threads)
            if isinstance(e, dict) and isinstance(e.get("pts"), list):
                n_pts += len(e["pts"])
    if n_el > MAX_ELEMENTS or n_pts > MAX_POINTS:
        errs.append(T("emb.too_large", el=MAX_ELEMENTS, pts=MAX_POINTS))
    pls = emb.get("placements")
    if not isinstance(pls, list) or not pls:
        return errs + [T("emb.placements")]
    for i, p in enumerate(pls, 1):
        errs += _check_placement(i, p, keys, garments)
    return errs


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi


def _pt(p, lim=2000.0):
    return isinstance(p, list) and len(p) == 2 and all(_num(c, -lim, lim) for c in p)


def _check_element(k, i, e, threads):
    where = f"{k} {i}"
    if not isinstance(e, dict):
        return [T("emb.element", motif=k, n=i)]
    errs = [T("emb.key", key=str(f), where=where)
            for f in sorted(set(e) - {"kind", "pts", "thread", "stitch", "angle", "width", "region"})]
    kind = e.get("kind")
    pts = e.get("pts")
    need = {"fill": 3, "line": 2, "knot": 1}.get(kind)
    if need is None or not isinstance(pts, list) or len(pts) < need or not all(_pt(p) for p in pts):
        errs.append(T("emb.element", motif=k, n=i))
    if e.get("thread") not in threads:
        errs.append(T("emb.thread_missing", motif=k, n=i, thread=str(e.get("thread"))))
    if e.get("stitch", "satin") not in STITCHES:
        errs.append(T("emb.stitch", motif=k, n=i, stitches=", ".join(STITCHES)))
    if e.get("angle") is not None and not _num(e["angle"], -360.0, 360.0):
        errs.append(T("emb.value", motif=k, key="angle"))
    if "width" in e and not _num(e["width"], 0.1, 10.0):
        errs.append(T("emb.value", motif=k, key="width"))
    if "region" in e and not (isinstance(e["region"], int) and not isinstance(e["region"], bool) and 0 <= e["region"] <= 999):
        errs.append(T("emb.value", motif=k, key="region"))
    return errs


def _check_chart(k, ch, threads):
    if not isinstance(ch, dict) or set(ch) - {"rows", "key", "cell_mm"}:
        return [T("emb.chart", motif=k)]
    rows, key = ch.get("rows"), ch.get("key")
    if not _num(ch.get("cell_mm"), 0.5, 10.0) or not isinstance(rows, list) or not rows or len(rows) > 400 \
            or not all(isinstance(r, str) and len(r) == len(rows[0]) and 0 < len(r) <= 2000 for r in rows) \
            or not isinstance(key, dict):
        return [T("emb.chart", motif=k)]
    errs = []
    for c in sorted({c for r in rows for c in r} - {"."}):
        if c not in key:
            errs.append(T("emb.chart_cell", motif=k, cell=c))
    for c, tk in key.items():
        if len(str(c)) != 1 or c == "." or tk not in threads:
            errs.append(T("emb.thread_missing", motif=k, n=0, thread=str(tk)))
    return errs


def _check_anchor(i, a, key="anchor"):
    if not isinstance(a, dict):
        return [T("emb.anchor", n=i, key=key)]
    if "edge" in a and set(a) <= {"edge", "at", "cross"} and isinstance(a["edge"], str) \
            and (a.get("at", "start") in ANCHOR_AT or _num(a.get("at"), 0.0, 1.0)) and a.get("cross", False) in (True, False):
        return []
    if set(a) == {"bbox"} and isinstance(a["bbox"], list) and len(a["bbox"]) == 2 and all(_num(c, 0.0, 1.0) for c in a["bbox"]):
        return []
    return [T("emb.anchor", n=i, key=key)]


def _check_placement(i, p, keys, garments):
    if not isinstance(p, dict):
        return [T("emb.placement", n=i)]
    allowed = {"motif", "piece", "layout", "anchor", "offset_mm", "to", "to_offset_mm", "align", "edges", "inset_mm",
               "scale", "mirror", "across", "ground", "note"}
    errs = [T("emb.key", key=str(f), where=f"placement {i}") for f in sorted(set(p) - allowed)]
    if p.get("motif") not in keys:
        errs.append(T("emb.placement_motif", n=i, motif=str(p.get("motif"))))
    piece = str(p.get("piece", ""))
    if not PIECE.fullmatch(piece):
        errs.append(T("emb.placement_piece", n=i, piece=piece))
    elif garments is not None and piece.split("-")[0] not in garments and piece not in garments:
        errs.append(T("emb.placement_piece", n=i, piece=piece))
    lay = p.get("layout")
    if lay not in LAYOUTS:
        errs.append(T("emb.layout", n=i, layouts=", ".join(LAYOUTS)))
    if lay in ("single", "row"):
        errs += _check_anchor(i, p.get("anchor"))
    if lay == "row":
        errs += _check_anchor(i, p.get("to"), "to")
        if p.get("align", "top") not in ("top", "centre"):
            errs.append(T("emb.value", motif=f"placement {i}", key="align"))
    if lay == "between":
        ed = p.get("edges")
        if not (isinstance(ed, list) and len(ed) == 2 and all(isinstance(x, str) for x in ed)):
            errs.append(T("emb.value", motif=f"placement {i}", key="edges"))
        if not _num(p.get("inset_mm", 0.0), 0.0, 100.0):
            errs.append(T("emb.value", motif=f"placement {i}", key="inset_mm"))
    for key in ("offset_mm", "to_offset_mm"):
        if key in p and not _pt(p[key], 2000.0):
            errs.append(T("emb.value", motif=f"placement {i}", key=key))
    if p.get("scale", "fixed") not in SCALES or (lay != "single" and p.get("scale", "fixed") != "fixed"):
        errs.append(T("emb.scale", n=i))
    if p.get("mirror", False) not in (True, False):
        errs.append(T("emb.value", motif=f"placement {i}", key="mirror"))
    if not (isinstance(p.get("across", []), list) and all(isinstance(x, str) for x in p.get("across", []))):
        errs.append(T("emb.value", motif=f"placement {i}", key="across"))
    if not HEX.fullmatch(str(p.get("ground", ""))):
        errs.append(T("emb.ground", n=i))
    if "note" in p and not (isinstance(p["note"], str) and len(p["note"]) <= 500):
        errs.append(T("emb.value", motif=f"placement {i}", key="note"))
    return errs


# ================================================================================================ motifs
def motif(m: dict) -> E.Motif:
    """An embroidery.Motif from a format motif (a chart becomes one cross-stitch square per cell)."""
    out = E.Motif(m.get("name") or m["key"], source=m.get("source", ""))
    if "chart" in m:
        ch = m["chart"]
        c = float(ch["cell_mm"])
        for y, row in enumerate(ch["rows"]):
            for x, cell in enumerate(row):
                if cell == ".":
                    continue
                out.add(E.El("fill", [(x * c, y * c), ((x + 1) * c, y * c), ((x + 1) * c, (y + 1) * c), (x * c, (y + 1) * c)],
                             ch["key"][cell], "cross", 0.0))
        return out
    for e in m["elements"]:
        out.add(E.El(e["kind"], [tuple(map(float, p)) for p in e["pts"]], e["thread"], e.get("stitch", "satin"),
                     e.get("angle"), float(e.get("width", 0.6)), int(e.get("region", 0))))
    return out


def hex_of(m: dict, thread: str) -> str:
    return m["threads"][thread]["hex"]


def size_mm(m: dict):
    """(width, height) of a motif in mm."""
    if "chart" in m:
        c = float(m["chart"]["cell_mm"])
        return len(m["chart"]["rows"][0]) * c, len(m["chart"]["rows"]) * c
    xs = [p[0] for e in m["elements"] for p in e["pts"]]
    ys = [p[1] for e in m["elements"] for p in e["pts"]]
    return max(xs) - min(xs), max(ys) - min(ys)


def from_motif(key, mo: E.Motif, label, source=None, name=None, period_mm=None) -> dict:
    """A format motif from an embroidery.Motif (the auto satin angle is written out, so the data stands alone)."""
    used = sorted({e.thread for e in mo.elements})
    els = []
    for e in mo.elements:
        d = dict(kind=e.kind, pts=[[round(x, 3), round(y, 3)] for x, y in e.pts], thread=e.thread, stitch=e.stitch)
        if e.kind == "fill":
            ang = E._auto_angle(e) if e.stitch in ("satin", "longshort") else (e.angle or 0.0)
            d["angle"] = round(float(ang), 2)
        if e.kind == "line":
            d["width"] = round(float(e.width), 3)
        if e.region:
            d["region"] = int(e.region)
        els.append(d)
    out = dict(key=key, name=name or mo.name, label=label, source=source or mo.source,
               threads={t: thread_entry(t) for t in used}, elements=els)
    if period_mm:
        out["period_mm"] = float(period_mm)
    return out


def from_chart(key, ch: dict, label, cell_mm=25.4 / 14, period_cells=None) -> dict:
    """A format motif from a counted chart of charts.py."""
    key_map = {c: v[0] for c, v in ch["key"].items()}
    out = dict(key=key, name=ch["name"], label=label, source=ch["source"],
               threads={t: thread_entry(t) for t in sorted(set(key_map.values()))},
               chart=dict(rows=list(ch["grid"]), key=key_map, cell_mm=round(cell_mm, 4)))
    if period_cells:
        out["period_mm"] = round(period_cells * cell_mm, 3)
    return out


def thread_entry(name):
    hx, code = E.THREADS[name]
    return dict(hex=hx, brand="DMC", code=code)


def shape_cm(m: dict):
    """Outline of the work of a motif, in cm, origin at the motif origin (placement._motif_shape)."""
    if "chart" in m:
        c = float(m["chart"]["cell_mm"]) / 10.0
        boxes = []
        for y, row in enumerate(m["chart"]["rows"]):
            for run in re.finditer(r"[^.]+", row):
                boxes.append(box(run.start() * c, y * c, run.end() * c, (y + 1) * c))
        return unary_union(boxes)
    from .placement import _motif_shape
    return _motif_shape(motif(m))


# ================================================================================================ placement
def _anchor_point(piece, a, off_mm, seam_poly):
    if "bbox" in a:
        x0, y0, x1, y1 = seam_poly.bounds
        x, y = x0 + (x1 - x0) * a["bbox"][0], y0 + (y1 - y0) * a["bbox"][1]
    else:
        pts = piece.edge(a["edge"]).pts
        at = a.get("at", "start")
        f = {"start": 0.0, "mid": 0.5, "end": 1.0}.get(at, at)
        ls = LineString(pts)
        q = ls.interpolate(float(f), normalized=True)
        x, y = q.x, q.y
    dx, dy = off_mm or (0.0, 0.0)
    return x + dx / 10.0, y + dy / 10.0


def _edge_x(piece, edge, y):
    """x of an edge where it crosses height y (the first crossing), or None."""
    hit = LineString(piece.edge(edge).pts).intersection(LineString([(-500, y), (500, y)]))
    if hit.is_empty:
        return None
    xs = [hit.x] if hit.geom_type == "Point" else [g.x for g in getattr(hit, "geoms", []) if g.geom_type == "Point"]
    return min(xs) if xs else None


def _region(piece, ctx, across):
    """The area the work may cover: inside the seam line, less the margin at each edge (seam edges that join
    another piece MARGIN_SEAM, finished edges MARGIN_FINISHED, folds and the edges the work crosses none)."""
    from .placement import _seam_poly
    reg = _seam_poly(piece)
    joined = {(c, e) for j in ctx.joins for c, e, _ in j.a + j.b}
    for e in piece.edges:
        if e.fold or e.name in across or len(e.pts) < 2:
            continue
        m = MARGIN_SEAM if (piece.code, e.name) in joined else MARGIN_FINISHED
        reg = reg.difference(LineString(e.pts).buffer(m, cap_style=2))
    return reg


def _fits(region, g):
    return region.buffer(1e-4).contains(g)


def _fit_scale(shape, region, top_centre, s_max):
    from .placement import _place
    lo, hi = 0.3, s_max
    if _fits(region, _place(shape, top_centre, hi)):
        return hi
    for _ in range(30):
        mid = (lo + hi) / 2
        if _fits(region, _place(shape, top_centre, mid)):
            lo = mid
        else:
            hi = mid
    return lo


def place(emb: dict, ctx, design_id: str):
    """Every placement of an embroidery object on the drafted pieces of ctx: [(placement.Placement, [codes])]."""
    from .placement import Placement, _place, _seam_poly
    from .sizes import SIZES
    sz = ctx.sz
    ratio = sz.chest / SIZES["110"].chest
    P = {p.code: p for p in ctx.pieces}
    M = {m["key"]: m for m in emb["motifs"]}
    out = []
    for i, pl in enumerate(emb["placements"], 1):
        m = M[pl["motif"]]
        code = f"{design_id}-{pl['piece']}"
        piece = P.get(code)
        if piece is None:
            out.append((None, [T("emb.piece_missing", n=i, piece=code)]))
            continue
        sp = _seam_poly(piece)
        across = set(pl.get("across", []))
        missing = [e for e in list(across) + list(pl.get("edges", [])) + _anchor_edges(pl) if e not in {q.name for q in piece.edges}]
        if missing:
            out.append((None, [T("emb.edge_missing", n=i, piece=code, edge=missing[0])]))
            continue
        region = _region(piece, ctx, across)
        codes = []
        lay = pl["layout"]
        w_mm, h_mm = size_mm(m)
        h = h_mm / 10.0
        s = 1.0
        if lay == "single":
            shp = shape_cm(m)
            tc = _anchor_point(piece, pl["anchor"], pl.get("offset_mm"), sp)
            s_want = ratio if pl.get("scale") == "chest" else 1.0
            s = _fit_scale(shp, region, tc, s_want)
            g = _place(shp, tc, s)
            fits = s >= 0.98 * min(s_want, 1.0)
            anchor = T("place.fmt_single", motif=m.get("name") or m["key"], x=tc[0], y=tc[1])
            repeat = ""
        elif lay == "row":
            x0, y = _anchor_point(piece, pl["anchor"], pl.get("offset_mm"), sp)
            top = y - h / 2 if pl.get("align", "top") == "centre" else y
            to = pl["to"]
            if to.get("cross"):
                xe = _edge_x(piece, to["edge"], top + h / 2)
                if xe is None:
                    out.append((None, [T("emb.edge_missing", n=i, piece=code, edge=to["edge"])]))
                    continue
                dx, _ = pl.get("to_offset_mm") or (0.0, 0.0)
                x1 = xe + dx / 10.0
            else:
                x1, _ = _anchor_point(piece, to, pl.get("to_offset_mm"), sp)
            g = box(min(x0, x1), top, max(x0, x1), top + h)
            fits = _fits(region, g)
            anchor = T("place.fmt_row", motif=m.get("name") or m["key"], x=min(x0, x1), y=top, l=abs(x1 - x0), h=h)
            repeat = T("place.fmt_repeat", l=abs(x1 - x0), p=float(m.get("period_mm", w_mm)) / 10.0)
        else:   # between two edges
            ea, eb = (piece.edge(n) for n in pl["edges"])
            inset = float(pl.get("inset_mm", 0.0)) / 10.0
            g = sp
            if inset > 0:
                g = g.difference(LineString(ea.pts).buffer(inset, cap_style=3)).difference(LineString(eb.pts).buffer(inset, cap_style=3))
            width = LineString(ea.pts).distance(LineString(eb.pts)) - 2 * inset
            fits = _fits(region, g) and h <= width + 1e-6
            mid = (polyline_len(ea.pts) + polyline_len(eb.pts)) / 2
            anchor = T("place.fmt_between", motif=m.get("name") or m["key"], a=pl["edges"][0], b=pl["edges"][1], d=inset)
            repeat = T("place.fmt_repeat", l=mid, p=float(m.get("period_mm", w_mm)) / 10.0)
        if not fits:
            codes.append(T("emb.fit", motif=m["key"], piece=code, size=sz.code))
        pobj = Placement(design_id, sz.code, code, m["key"], lay, g, round(s, 2), bool(pl.get("mirror", False)),
                         repeat=repeat, anchor=anchor, fits=fits, note=pl.get("note", ""))
        codes += satin_codes(m, s, sz.code)
        codes += contrast_codes(m, pl["ground"], i)
        out.append((pobj, codes))
    return out


def polyline_len(pts):
    return LineString(pts).length


def _anchor_edges(pl):
    return [a["edge"] for a in (pl.get("anchor"), pl.get("to")) if isinstance(a, dict) and "edge" in a]


def satin_length_mm(e) -> float:
    """Longest satin stitch of a fill element: its longest chord along the stitch direction (mm)."""
    ang = e.angle if e.angle is not None else E._auto_angle(e)
    q = rotate(Polygon(e.pts).buffer(0), -ang, origin=(0, 0))
    if q.is_empty:
        return 0.0
    x0, y0, x1, y1 = q.bounds
    best = 0.0
    for k in range(1, 48):
        y = y0 + (y1 - y0) * k / 48
        hit = q.intersection(LineString([(x0 - 1, y), (x1 + 1, y)]))
        for g in getattr(hit, "geoms", [hit]):
            if g.geom_type == "LineString":
                best = max(best, g.length)
    return best


def satin_codes(m: dict, s: float, size: str) -> list:
    if "chart" in m:
        return []
    worst = 0.0
    n = 0
    for e in motif(m).elements:
        if e.kind == "fill" and e.stitch == "satin":
            L = satin_length_mm(e) * s
            if L > SATIN_MAX_MM + 1e-6:
                n += 1
                worst = max(worst, L)
    return [T("emb.satin_long", motif=m["key"], n=n, mm=worst, max=SATIN_MAX_MM, size=size)] if n else []


def _lum(hx):
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hx[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def contrast_codes(m: dict, ground: str, n: int) -> list:
    best = max(contrast(t["hex"], ground) for t in m["threads"].values())
    return [T("emb.contrast_low", motif=m["key"], ground=ground, r=best, min=CONTRAST_MIN)] if best < CONTRAST_MIN else []


def mark(emb: dict, ctx, design_id: str):
    """Draw each placement on its piece (outline + label), as designs._mark_placements does for the sets."""
    P = {p.code: p for p in ctx.pieces}
    for pl, _ in place(emb, ctx, design_id):
        if pl is None:
            continue
        pc = P[pl.piece]
        for g in getattr(pl.geom, "geoms", [pl.geom]):
            if g.geom_type != "Polygon" or g.is_empty:
                continue
            g = g.simplify(0.08)
            pc.lines.append(("place", [tuple(map(float, c)) for c in g.exterior.coords]))
        c = pl.geom.representative_point()
        txt = T("label.embroidery_scaled", key=pl.key, scale=pl.scale) if pl.scale != 1.0 else T("label.embroidery", key=pl.key)
        pc.labels.append((txt, (float(c.x), float(pl.geom.bounds[3]) + 0.8), 0.3))


def check(spec: dict, sizes) -> list:
    """The embroidery checks of a spec whose `placements` is an embroidery object, on every size:
    [{"size", "placement", "severity", "text"}] (severity error for a fit or a missing piece, warning otherwise)."""
    from . import spec as SP
    from .sizes import SIZES, chart_size
    out = []
    emb = spec.get("placements")
    if not isinstance(emb, dict):
        return out
    for s in sizes:
        sz = SIZES.get(str(s)) or chart_size(s)
        ctx = SP.draft(spec, sz)
        for i, (pl, codes) in enumerate(place(emb, ctx, spec["id"]), 1):
            for c in codes:
                sev = "error" if c.code in ("emb.fit", "emb.piece_missing", "emb.edge_missing") else "warning"
                out.append(dict(size=sz.code, placement=i, severity=sev, text=c))
    return out

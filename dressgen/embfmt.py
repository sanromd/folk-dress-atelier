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
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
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
MARGIN_FINISHED = 0.5    # cm inside a finished edge beyond its turn-up (inferred; the approved D1 band has 0.6 cm)
MARGIN_GATHER = 3.0      # cm from the gathered side of a gathered join: the gathers bunch the cloth (inferred)
MARGIN_CLOSURE = 1.0     # cm around a button, buttonhole, or hook, and around a button stand (inferred)
MARGIN_FOLD = 0.3        # cm clear of a fold line inside a piece (inferred; the approved D1 sleeve band has 0.33 cm)
ERRORS = ("emb.fit", "emb.piece_missing", "emb.edge_missing", "emb.row_end", "emb.row_short", "emb.along_large")
EDGE_WORDS = {"cf": "centre front", "cb": "centre back", "inner": "inner (upper) edge", "outer": "outer (lower) edge",
              "seam_a": "one side seam", "seam_b": "the other side seam", "left": "left end", "right": "right end",
              "top": "top edge", "bottom": "bottom edge", "hem": "hem", "waist": "waist seam", "neck": "neckline",
              "armhole": "armhole", "shoulder": "shoulder seam", "side": "side seam", "princess": "princess seam"}


def edge_words(name: str) -> str:
    """Plain words for an edge name of a piece."""
    return EDGE_WORDS.get(name, name.replace("_", " "))
SATIN_MAX_MM = E.SATIN_MAX_MM
CONTRAST_MIN = 1.5       # lowest contrast ratio (WCAG formula) of the motif's strongest thread against the ground (inferred)
MAX_MOTIFS, MAX_ELEMENTS, MAX_POINTS = 64, 4000, 200000     # size limits for untrusted input (inferred)
MAX_CELLS, MAX_CHART_ROWS, MAX_CHART_COLS, MAX_PLACEMENTS = 20000, 400, 2000, 200
MAX_ALONG = 20000         # elements of a band laid along a piece (repeats x elements), so outputs stay small
MAX_ALONG_PTS = 400000    # and their points (repeats x points)
HEX = re.compile(r"#[0-9a-fA-F]{6}")
KEY = re.compile(r"[a-z][a-z0-9_]{0,39}")
KEYLIKE = re.compile(r"[a-z][a-z0-9_]{0,39}")        # edge names
PIECE = re.compile(r"[A-Z][A-Z0-9]?(-[0-9]{1,2})?")


# ================================================================================================ validation
def whole(v) -> bool:
    """A JSON integer: an int, or a float with no fraction (JSON and JSON Schema do not tell 2 from 2.0)."""
    return (type(v) is int) or (type(v) is float and math.isfinite(v) and v.is_integer())


def validate(emb, garments=None) -> list:
    """Problems with an embroidery object, as text codes (empty when it can be placed). `garments` = the spec's
    garment codes and own piece codes; a placement on another garment is an error. Every value is type-checked, so
    untrusted input gives codes, not an exception."""
    if not isinstance(emb, dict) or not whole(emb.get("embroidery")) or emb.get("embroidery") != FORMAT:
        return [T("emb.version", v=FORMAT)]
    errs = [T("emb.key", key=_show(k), where="embroidery") for k in sorted(set(emb) - {"embroidery", "motifs", "placements"})]
    motifs = emb.get("motifs")
    if not isinstance(motifs, list) or not motifs or len(motifs) > MAX_MOTIFS:
        return errs + [T("emb.motifs", max=MAX_MOTIFS)]
    keys, n_el, n_pts, n_cells = set(), 0, 0, 0
    for m in motifs:
        key = m.get("key") if isinstance(m, dict) else None
        if not isinstance(key, str) or not KEY.fullmatch(key) or key in keys:
            errs.append(T("emb.motif_key", key=_show(key)))
            continue
        k = key
        keys.add(k)
        for f in sorted(set(m) - {"key", "name", "label", "source", "threads", "elements", "chart", "period_mm"}):
            errs.append(T("emb.key", key=_show(f), where=k))
        if "name" in m and not _text(m["name"], 120):
            errs.append(T("emb.value", motif=k, key="name"))
        if not isinstance(m.get("label"), str) or m["label"] not in LABELS:
            errs.append(T("emb.label", motif=k, labels=", ".join(LABELS)))
        if not _text(m.get("source"), 1000):
            errs.append(T("emb.source", motif=k))
        threads = m.get("threads")
        if not isinstance(threads, dict) or not threads or len(threads) > 64:
            errs.append(T("emb.threads", motif=k))
            threads = {}
        for tk, tv in threads.items():
            if not KEY.fullmatch(tk) or not isinstance(tv, dict) or set(tv) != {"hex", "brand", "code"} \
                    or not isinstance(tv["hex"], str) or not HEX.fullmatch(tv["hex"]) \
                    or not _text(tv["code"], 40) or not _text(tv["brand"], 40):
                errs.append(T("emb.thread", motif=k, thread=_show(tk)))
        if ("elements" in m) == ("chart" in m):
            errs.append(T("emb.body", motif=k))
            continue
        if "period_mm" in m and not _num(m["period_mm"], 1.0, 1000.0):
            errs.append(T("emb.value", motif=k, key="period_mm"))
        if "chart" in m:
            c_errs, cells = _check_chart(k, m["chart"], threads)
            errs += c_errs
            n_cells += cells
            continue
        els = m["elements"]
        if not isinstance(els, list) or not els:
            errs.append(T("emb.body", motif=k))
            continue
        for i, e in enumerate(els, 1):
            n_el += 1
            if n_el > MAX_ELEMENTS:
                break
            errs += _check_element(k, i, e, threads)
            if isinstance(e, dict) and isinstance(e.get("pts"), list):
                n_pts += len(e["pts"])
    if n_el > MAX_ELEMENTS or n_pts > MAX_POINTS or n_cells > MAX_CELLS:
        errs.append(T("emb.too_large", el=MAX_ELEMENTS, pts=MAX_POINTS, cells=MAX_CELLS))
    pls = emb.get("placements")
    if not isinstance(pls, list) or not pls or len(pls) > MAX_PLACEMENTS:
        return errs + [T("emb.placements", max=MAX_PLACEMENTS)]
    for i, p in enumerate(pls, 1):
        errs += _check_placement(i, p, keys, garments)
    return errs


def _num(v, lo, hi):
    """A JSON number within lo..hi (an integer too large for a float is out of range, not an error)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    if isinstance(v, float) and not math.isfinite(v):
        return False
    return lo <= v <= hi


def _text(v, n):
    if not (isinstance(v, str) and 0 < len(v.strip()) and len(v) <= n and v.isprintable()):
        return False
    try:
        v.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _show(v, n=40) -> str:
    s = v if isinstance(v, str) else type(v).__name__ if isinstance(v, (dict, list)) else repr(v)
    return s.encode("utf-8", "replace").decode("utf-8")[:n]


def _pt(p, lim=2000.0):
    return isinstance(p, list) and len(p) == 2 and all(_num(c, -lim, lim) for c in p)


def _check_element(k, i, e, threads):
    where = f"{k} {i}"
    if not isinstance(e, dict):
        return [T("emb.element", motif=k, n=i)]
    errs = [T("emb.key", key=_show(f), where=where)
            for f in sorted(set(e) - {"kind", "pts", "thread", "stitch", "angle", "width", "region"})]
    kind = e.get("kind") if isinstance(e.get("kind"), str) else None
    pts = e.get("pts")
    need = {"fill": 3, "line": 2, "knot": 1}.get(kind)
    if need is None or not isinstance(pts, list) or len(pts) < need or not all(_pt(p) for p in pts):
        errs.append(T("emb.element", motif=k, n=i))
    elif kind == "fill" and Polygon([tuple(p) for p in pts]).buffer(0).area < 0.01:
        errs.append(T("emb.element", motif=k, n=i))            # a fill with no area (repeated or collinear points)
    elif kind == "line" and LineString([tuple(p) for p in pts]).length < 0.1:
        errs.append(T("emb.element", motif=k, n=i))
    th = e.get("thread")
    if not isinstance(th, str) or th not in threads:
        errs.append(T("emb.thread_missing", motif=k, n=i, thread=_show(th)))
    st = e.get("stitch", "satin")
    if not isinstance(st, str) or st not in STITCHES:
        errs.append(T("emb.stitch", motif=k, n=i, stitches=", ".join(STITCHES)))
    if e.get("angle") is not None and not _num(e["angle"], -360.0, 360.0):
        errs.append(T("emb.value", motif=k, key="angle"))
    if "width" in e and not _num(e["width"], 0.1, 10.0):
        errs.append(T("emb.value", motif=k, key="width"))
    if "region" in e and not (whole(e["region"]) and 0 <= e["region"] <= 999):
        errs.append(T("emb.value", motif=k, key="region"))
    return errs


def _check_chart(k, ch, threads):
    """(codes, number of stitched cells) of a chart."""
    bad = ([T("emb.chart", motif=k)], 0)
    if not isinstance(ch, dict) or set(ch) != {"rows", "key", "cell_mm"}:
        return bad
    rows, key = ch["rows"], ch["key"]
    if not _num(ch["cell_mm"], 0.5, 10.0) or not isinstance(rows, list) or not rows or len(rows) > MAX_CHART_ROWS \
            or not all(isinstance(r, str) and len(r) == len(rows[0]) and 0 < len(r) <= MAX_CHART_COLS for r in rows) \
            or not isinstance(key, dict):
        return bad
    errs = []
    cells = sum(len(r) - r.count(".") for r in rows)
    if cells == 0:
        return bad
    for c in sorted({c for r in rows for c in r} - {"."}):
        if c not in key:
            errs.append(T("emb.chart_cell", motif=k, cell=_show(c)))
    for c, tk in key.items():
        if len(c) != 1 or c == "." or not isinstance(tk, str) or tk not in threads:
            errs.append(T("emb.thread_missing", motif=k, n=0, thread=_show(tk)))
    return errs, cells


def _check_anchor(i, a, key="anchor", cross=False):
    """An anchor on an edge ({"edge", "at"}; a row's end may have "cross": true) or a point of the bounding box."""
    if not isinstance(a, dict):
        return [T("emb.anchor", n=i, key=key)]
    if "edge" in a:
        allowed = {"edge", "at", "cross"} if cross else {"edge", "at"}
        at = a.get("at", "start")
        ok_at = (isinstance(at, str) and at in ANCHOR_AT) or _num(at, 0.0, 1.0)
        if set(a) <= allowed and isinstance(a["edge"], str) and KEYLIKE.fullmatch(a["edge"]) and ok_at \
                and a.get("cross", False) in (True, False) and type(a.get("cross", False)) is bool:
            return []
        return [T("emb.anchor", n=i, key=key)]
    if set(a) == {"bbox"} and isinstance(a["bbox"], list) and len(a["bbox"]) == 2 and all(_num(c, 0.0, 1.0) for c in a["bbox"]):
        return []
    return [T("emb.anchor", n=i, key=key)]


def _check_placement(i, p, keys, garments):
    if not isinstance(p, dict):
        return [T("emb.placement", n=i)]
    where = f"placement {i}"
    allowed = {"motif", "piece", "layout", "anchor", "offset_mm", "to", "to_offset_mm", "align", "edges", "inset_mm",
               "scale", "mirror", "across", "ground", "note"}
    errs = [T("emb.key", key=_show(f), where=where) for f in sorted(set(p) - allowed)]
    motif_key = p.get("motif")
    if not isinstance(motif_key, str) or motif_key not in keys:
        errs.append(T("emb.placement_motif", n=i, motif=_show(motif_key)))
    piece = p.get("piece")
    if not isinstance(piece, str) or not PIECE.fullmatch(piece):
        errs.append(T("emb.placement_piece", n=i, piece=_show(piece)))
    elif garments is not None and piece.split("-")[0] not in garments:
        errs.append(T("emb.placement_piece", n=i, piece=piece))
    lay = p.get("layout") if isinstance(p.get("layout"), str) else None
    if lay not in LAYOUTS:
        errs.append(T("emb.layout", n=i, layouts=", ".join(LAYOUTS)))
    if lay in ("single", "row"):
        errs += _check_anchor(i, p.get("anchor"))
    if lay == "row":
        errs += _check_anchor(i, p.get("to"), "to", cross=True)
        if p.get("align", "top") not in ("top", "centre"):
            errs.append(T("emb.value", motif=where, key="align"))
    else:
        for key in ("to", "to_offset_mm", "align"):
            if key in p:
                errs.append(T("emb.key", key=key, where=where))
    if lay == "between":
        ed = p.get("edges")
        if not (isinstance(ed, list) and len(ed) == 2 and all(isinstance(x, str) and KEYLIKE.fullmatch(x) for x in ed)
                and ed[0] != ed[1]):
            errs.append(T("emb.value", motif=where, key="edges"))
        if not _num(p.get("inset_mm", 0.0), 0.0, 100.0):
            errs.append(T("emb.value", motif=where, key="inset_mm"))
        if "anchor" in p or "offset_mm" in p:
            errs.append(T("emb.key", key="anchor", where=where))
    else:
        for key in ("edges", "inset_mm"):
            if key in p:
                errs.append(T("emb.key", key=key, where=where))
    for key in ("offset_mm", "to_offset_mm"):
        if key in p and not _pt(p[key], 2000.0):
            errs.append(T("emb.value", motif=where, key=key))
    scale = p.get("scale", "fixed")
    if not isinstance(scale, str) or scale not in SCALES or (lay != "single" and scale != "fixed"):
        errs.append(T("emb.scale", n=i))
    if type(p.get("mirror", False)) is not bool:
        errs.append(T("emb.value", motif=where, key="mirror"))
    across = p.get("across", [])
    if not (isinstance(across, list) and len(across) <= 20 and all(isinstance(x, str) and KEYLIKE.fullmatch(x) for x in across)):
        errs.append(T("emb.value", motif=where, key="across"))
    if not isinstance(p.get("ground"), str) or not HEX.fullmatch(p["ground"]):
        errs.append(T("emb.ground", n=i))
    if "note" in p and not _text(p["note"], 500):
        errs.append(T("emb.value", motif=where, key="note"))
    return errs


# ================================================================================================ motifs
def motif(m: dict) -> E.Motif:
    """An embroidery.Motif from a format motif (a chart becomes one cross-stitch square per cell)."""
    out = E.Motif(m.get("name") or m["key"], source=m.get("source", ""))
    if "chart" in m:
        ch = m["chart"]
        c = float(ch["cell_mm"])
        for y, row in enumerate(ch["rows"]):            # one fill per run of equal cells in a row
            for run in re.finditer(r"([^.])\1*", row):
                x0, x1 = run.start(), run.end()
                out.add(E.El("fill", [(x0 * c, y * c), (x1 * c, y * c), (x1 * c, (y + 1) * c), (x0 * c, (y + 1) * c)],
                             ch["key"][run.group(1)], "cross", 0.0))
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
    """A format motif from an embroidery.Motif (the auto satin angle is written out, so the data stands alone; a band
    of a shaded flower, with no angle and a region, keeps no angle: its stitches point to the centre)."""
    used = sorted({e.thread for e in mo.elements})
    els = []
    for e in mo.elements:
        d = dict(kind=e.kind, pts=[[round(x, 3), round(y, 3)] for x, y in e.pts], thread=e.thread, stitch=e.stitch)
        if e.kind == "fill" and not (e.angle is None and e.region):     # a shaded band keeps "towards the centre"
            ang = E._auto_angle(e) if e.stitch in ("satin", "longshort") and e.angle is None else (e.angle or 0.0)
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
    """The area the work may cover, and the fold-line strips it must not cross (docs/embroidery.md, Checks):
    inside the seam line, less MARGIN_SEAM at a seam that joins another piece, MARGIN_GATHER at the gathered side of
    a gathered join, at a finished edge that joins none its turn-up (edge allowance) plus MARGIN_FINISHED (only
    MARGIN_FINISHED on an applied band, whose turned edges are topstitched), nothing at a cut-on-fold edge or an edge
    the work crosses; and around buttons, buttonholes, hooks, and the button stand they make, MARGIN_CLOSURE."""
    from .placement import _seam_poly
    reg = _seam_poly(piece)
    joined = {(c, e) for j in ctx.joins for c, e, _ in j.a + j.b}
    gathered = {(c, e) for j in ctx.joins if j.kind == "gathered" for c, e, _ in j.a}
    gd = ctx.garments.get(piece.code.split("-")[1])
    band = gd is not None and gd.kind == "band"
    for e in piece.edges:
        if e.fold or e.name in across or len(e.pts) < 2:
            continue
        key = (piece.code, e.name)
        if key in gathered:
            m = MARGIN_GATHER
        elif key in joined:
            m = MARGIN_SEAM
        else:
            m = MARGIN_FINISHED + (0.0 if band else max(float(e.sa or 0.0), 0.0))
        reg = reg.difference(LineString(e.pts).buffer(m, cap_style=2))
    closures = [m_[1] for m_ in piece.marks if m_[0] in ("button", "buttonhole", "hook")]
    if len(closures) >= 3:                       # a button or hook line: the whole stand
        reg = reg.difference(MultiPoint(closures).convex_hull.buffer(MARGIN_CLOSURE))
    for p in closures:
        reg = reg.difference(Point(p).buffer(MARGIN_CLOSURE))
    folds = [LineString(q) for s, q in piece.lines if s == "fold" and len(q) >= 2]
    return reg, folds


def _fits(region, folds, g, whole):
    """The work lies inside the region and on one side of every fold line (MARGIN_FOLD clear of it), on the side
    that holds most of the piece (the other side is a facing or the inside of a folded band)."""
    if g.is_empty or g.area < 1e-6 or not region.buffer(1e-4).contains(g):
        return False
    for f in folds:
        if g.distance(f) < MARGIN_FOLD - 1e-6:
            return False
        parts = whole.difference(f.buffer(1e-3))
        sides = sorted(getattr(parts, "geoms", [parts]), key=lambda q: q.area, reverse=True)
        if len(sides) >= 2 and sides[1].area < 0.35 * whole.area and sides[1].buffer(1e-3).intersects(g):
            return False
    return True


def _fit_scale(shape, region, folds, whole, top_centre, s_max):
    from .placement import _place
    lo, hi = 0.3, s_max
    if _fits(region, folds, _place(shape, top_centre, hi), whole):
        return hi
    for _ in range(30):
        mid = (lo + hi) / 2
        if _fits(region, folds, _place(shape, top_centre, mid), whole):
            lo = mid
        else:
            hi = mid
    return lo


def _hidden(piece, ctx, g) -> bool:
    """True when the work lies below the waist of a blouse that is tucked into a skirt of the same outfit."""
    gd = ctx.garments.get(piece.code.split("-")[1])
    if gd is None or gd.kind != "blouse" or not any(o.kind == "skirt" for o in ctx.garments.values()):
        return False
    fr = gd.state.get("fr")
    if fr is None or "CW" not in getattr(fr, "pts", {}):
        return False
    return g.bounds[3] > fr.pts["CW"][1] + 0.1


def repeats(run_cm, period_cm):
    """(whole repeats, gap at each end in cm) of a band run: whole repeats centred on the run."""
    n = int(run_cm // period_cm) if period_cm > 0 else 0
    return n, (run_cm - n * period_cm) / 2.0


def place(emb: dict, ctx, design_id: str):
    """Every placement of an embroidery object on the drafted pieces of ctx: [(placement.Placement, [codes])]."""
    from .placement import Placement, _place, _seam_poly
    from .sizes import SIZES
    sz = ctx.sz
    ratio = sz.chest / SIZES["110"].chest
    P = {p.code: p for p in ctx.pieces}
    M = {m["key"]: m for m in emb["motifs"]}
    satin = {}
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
        names = {q.name for q in piece.edges}
        missing = [e for e in list(across) + list(pl.get("edges", [])) + _anchor_edges(pl) if e not in names]
        if missing:
            out.append((None, [T("emb.edge_missing", n=i, piece=code, edge=missing[0])]))
            continue
        region, folds = _region(piece, ctx, across)
        codes = []
        lay = pl["layout"]
        w_mm, h_mm = size_mm(m)
        h = h_mm / 10.0
        period = float(m.get("period_mm", w_mm)) / 10.0
        s = 1.0
        name = m.get("name") or m["key"]
        if lay == "single":
            shp = shape_cm(m)
            tc = _anchor_point(piece, pl["anchor"], pl.get("offset_mm"), sp)
            s_want = ratio if pl.get("scale") == "chest" else 1.0
            s = _fit_scale(shp, region, folds, sp, tc, s_want)
            g = _place(shp, tc, s)
            fits = _fits(region, folds, g, sp) and s >= 0.98 * min(s_want, 1.0)
            anchor = T("place.fmt_single", motif=name, x=tc[0], y=tc[1], w=(g.bounds[2] - g.bounds[0]),
                       h=(g.bounds[3] - g.bounds[1]))
            repeat = ""
        elif lay == "row":
            x0, y = _anchor_point(piece, pl["anchor"], pl.get("offset_mm"), sp)
            top = y - h / 2 if pl.get("align", "top") == "centre" else y
            to = pl["to"]
            if to.get("cross"):
                xe = _edge_x(piece, to["edge"], top + h / 2)
                if xe is None:
                    out.append((None, [T("emb.row_end", n=i, piece=code, edge=to["edge"])]))
                    continue
                dx, _ = pl.get("to_offset_mm") or (0.0, 0.0)
                x1 = xe + dx / 10.0
            else:
                x1, _ = _anchor_point(piece, to, pl.get("to_offset_mm"), sp)
            run = abs(x1 - x0)
            g = box(min(x0, x1), top, max(x0, x1), top + h)
            fits = _fits(region, folds, g, sp)
            if run < period - 1e-6:
                codes.append(T("emb.row_short", n=i, l=run, p=period))
            anchor = T("place.fmt_row", motif=name, x=min(x0, x1), y=top, l=run, h=h)
            a_edge = pl["anchor"].get("edge")
            if pl.get("mirror") and a_edge and piece.edge(a_edge).fold:     # the run starts on the fold
                n = max(0, int((run - period / 2.0) // period))
                repeat = T("place.fmt_repeat_fold", l=run, p=period, n=n, gap=run - period / 2.0 - n * period,
                           edge=edge_words(a_edge))
            else:
                n, gap = repeats(run, period)
                repeat = T("place.fmt_repeat", l=run, p=period, n=n, gap=gap)
        else:   # between two edges
            ea, eb = (piece.edge(n_) for n_ in pl["edges"])
            inset = float(pl.get("inset_mm", 0.0)) / 10.0
            g = sp
            if inset > 0:
                g = g.difference(LineString(ea.pts).buffer(inset, cap_style=3)).difference(LineString(eb.pts).buffer(inset, cap_style=3))
            width = LineString(ea.pts).distance(LineString(eb.pts)) - 2 * inset
            fits = _fits(region, folds, g, sp) and h <= width + 1e-6
            mid = _midline(ea.pts, eb.pts)
            run = LineString(mid).length
            anchor = T("place.fmt_between", motif=name, a=edge_words(pl["edges"][0]), b=edge_words(pl["edges"][1]),
                       d=inset, h=h)
            if across:                  # the band continues over the seams at its ends: whole repeats fill the run
                n = max(1, round(run / period))
                repeat = T("place.fmt_repeat_fill", l=run, p=period, n=n, q=run / n,
                           edges=", ".join(edge_words(x) for x in sorted(across)))
            else:
                n, gap = repeats(run, period)
                repeat = T("place.fmt_repeat", l=run, p=period, n=n, gap=gap)
            unit = motif(m)                        # a chart draws one element per run of cells
            n_el, n_pt = len(unit.elements), sum(len(e.pts) for e in unit.elements)
            if n * n_el > MAX_ALONG or n * n_pt > MAX_ALONG_PTS:
                codes.append(T("emb.along_large", motif=m["key"], piece=code, n=n, el=n_el, max=MAX_ALONG))
        if not fits:
            codes.append(T("emb.fit", motif=m["key"], piece=code, size=sz.code))
        if not g.is_empty and _hidden(piece, ctx, g):
            codes.append(T("emb.hidden", motif=m["key"], piece=code))
        pobj = Placement(design_id, sz.code, code, m["key"], lay, g, round(s, 2), bool(pl.get("mirror", False)),
                         repeat=repeat, anchor=anchor, fits=fits, note=pl.get("note", ""))
        codes += satin_codes(m, s, sz.code, satin)
        codes += contrast_codes(m, pl["ground"], i)
        out.append((pobj, codes))
    return out


def _midline(a, b):
    """The line half-way between two edges of a band, from the start of edge a."""
    la, lb = LineString(a), LineString(b)
    if Point(a[0]).distance(Point(b[0])) > Point(a[0]).distance(Point(b[-1])):
        lb = LineString(list(reversed(b)))
    pts = []
    for k in range(81):
        t = k / 80
        p, q = la.interpolate(t, normalized=True), lb.interpolate(t, normalized=True)
        pts.append(((p.x + q.x) / 2, (p.y + q.y) / 2))
    return pts


def band_along(m: dict, piece, edges, continuous=False, n=None) -> E.Motif:
    """A band motif laid along the strip between two edges of a piece, in the piece's frame (mm): whole repeats
    stretched to the run, less 10 mm at each end, or with `continuous` (the band runs on over the seams at its ends)
    filling the whole run (the curved transfer of a `between` placement). `n`: the repeat count of place(). Callers
    keep repeats x elements within MAX_ALONG and repeats x points within MAX_ALONG_PTS (place reports
    emb.along_large)."""
    mid = _midline(piece.edge(edges[0]).pts, piece.edge(edges[1]).pts)
    path = LineString([(x * 10.0, y * 10.0) for x, y in mid])
    unit = motif(m)
    w, h = size_mm(m)
    x0 = min(p[0] for e in unit.elements for p in e.pts)
    y0 = min(p[1] for e in unit.elements for p in e.pts)
    period = float(m.get("period_mm", w))
    free = 0.0 if continuous else 10.0
    L = path.length - 2 * free
    n = n or max(1, round(L / period))      # the count that place() reported and checked against the caps
    k = L / (n * period)
    out = E.Motif(f"{m.get('name') or m['key']} along {piece.code} ({n} repeats)", source=m.get("source", ""))

    def tf(x, y, r):
        d = free + (r * period + (x - x0)) * k
        d = min(max(d, 0.0), path.length)
        p = path.interpolate(d)
        q = path.interpolate(min(d + 0.5, path.length)) if d + 0.5 <= path.length else path.interpolate(d - 0.5)
        tx, ty = q.x - p.x, q.y - p.y
        if d + 0.5 > path.length:
            tx, ty = -tx, -ty
        ln = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / ln, tx / ln
        v = (y - y0) - h / 2
        return p.x + nx * v, p.y + ny * v

    for r in range(n):
        for e in unit.elements:
            out.add(E.El(e.kind, [tf(x, y, r) for x, y in e.pts], e.thread, e.stitch, e.angle, e.width, e.region))
    return out


def polyline_len(pts):
    return LineString(pts).length


def _anchor_edges(pl):
    return [a["edge"] for a in (pl.get("anchor"), pl.get("to")) if isinstance(a, dict) and "edge" in a]


def satin_lengths(elements) -> list:
    """Longest satin stitch of each element in mm (0 for other stitches): a satin line's width; for a fill, the
    longest chord of its visible part (its outline minus the fills of higher regions stitched over it) along its
    stitch direction. A fill with no set angle whose centre a higher region covers is a band of a shaded flower
    (Łowicz convention): its stitches point to the centre, so its stitch is its longest radial run."""
    from shapely.strtree import STRtree
    polys = [Polygon(e.pts).buffer(0) if e.kind == "fill" and len(e.pts) >= 3 else None for e in elements]
    upper = [i for i, e in enumerate(elements) if polys[i] is not None and e.region is not None]
    tree = STRtree([polys[i] for i in upper]) if upper else None
    out = []
    for i, e in enumerate(elements):
        if e.stitch != "satin" or e.kind not in ("fill", "line"):
            out.append(0.0)
        elif e.kind == "line":
            out.append(float(e.width))
        elif polys[i] is None or polys[i].is_empty:
            out.append(0.0)
        else:
            q = polys[i]
            over = []
            if tree is not None and e.region is not None:
                over = [polys[upper[j]] for j in tree.query(q) if upper[j] != i
                        and elements[upper[j]].region > e.region and polys[upper[j]].intersects(q)]
            top = unary_union(over) if over else None
            vis = q.difference(top) if top is not None else q
            band = top is not None and e.angle is None and top.contains(q.centroid)
            out.append(_radial(vis, q) if band else _chord(vis, e.angle if e.angle is not None else E._auto_angle(e)))
    return out


def _runs(shape, line) -> float:
    hit = shape.intersection(line)
    return max((g.length for g in getattr(hit, "geoms", [hit]) if g.geom_type == "LineString"), default=0.0)


def _radial(vis, whole) -> float:
    c = whole.centroid
    x0, y0, x1, y1 = whole.bounds
    R = math.hypot(x1 - x0, y1 - y0) + 1.0
    return max(_runs(vis, LineString([(c.x, c.y), (c.x + R * math.cos(a), c.y + R * math.sin(a))]))
               for a in (2 * math.pi * k / 72 for k in range(72))) if not vis.is_empty else 0.0


def _chord(vis, ang) -> float:
    q = rotate(vis, -ang, origin=(0, 0))
    if q.is_empty:
        return 0.0
    x0, y0, x1, y1 = q.bounds
    return max(_runs(q, LineString([(x0 - 1, y0 + (y1 - y0) * k / 96), (x1 + 1, y0 + (y1 - y0) * k / 96)]))
               for k in range(1, 96))


def satin_codes(m: dict, s: float, size: str, cache=None) -> list:
    if "chart" in m:
        return []
    key = m["key"]
    if cache is None or key not in cache:                # the lengths scale with s: measure each motif once
        L = satin_lengths(motif(m).elements)
        worst = max(L, default=0.0)
        val = (worst, sorted(L))
        if cache is not None:
            cache[key] = val
    else:
        val = cache[key]
    worst, L = val
    n = sum(1 for x in L if x * s > SATIN_MAX_MM + 1e-6)
    return [T("emb.satin_long", motif=key, n=n, mm=worst * s, max=SATIN_MAX_MM, size=size)] if n else []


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
        if pl is None or pl.geom.is_empty:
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
                sev = "error" if c.code in ERRORS else "warning"
                out.append(dict(size=sz.code, placement=i, severity=sev, text=c))
    return out

"""Outputs of any spec, with no designs.py entry (atelier-studio plan 10.4, E2 task 3).

From a spec (docs/spec.md), its embroidery in the embroidery format (docs/embroidery.md, optional), and its
design brief (optional), for one size:

- flat_front.svg/.png and flat_back.svg/.png: the technical flats drawn as sewn (flat.py), as line drawings or
  coloured with the brief's palette, with the embroidery outlines on the bodice, vest and huipil pieces;
- embroidery/: per motif a colour preview (SVG, PNG), a 1:1 transfer at the placement's scale for that size (SVG,
  and A4 PDF with the 100 mm test square), the symbol chart of a counted motif, the curved transfer of each band
  laid between two edges, and threads.csv (brand, code, colour, stitch, strands, and estimated skeins);
- render_prompts.md: front, back and twirl prompts written from the spec, the embroidery, the palette, and the
  wearer's colouring in the brief (render_prompt.py);
- booklet.pdf: flats, garments, fabric, notions, embroidery, pieces, assembly steps, and checks (spec_booklet.py).

    python -m dressgen.outputs spec.json [--embroidery embroidery.json] [--brief brief.md] [--size 110] --out DIR
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys

import cairosvg
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from . import api
from . import embfmt as F
from . import embroidery as E
from . import flat as FL
from . import spec as SP
from .sizes import SIZES, chart_size

INK = "#1f1b19"
STROKE = {"body": 0.12, "lace": 0.08, "seam": 0.06, "gather": 0.045, "fold": 0.045, "edge": 0.08}
DASH = {"seam": "0.6,0.35"}


def _d(pts, closed):
    return "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pts) + (" Z" if closed else "")


def _fabric_of(fl: dict, s: dict) -> str:
    return s.get("fabric") or fl.get("fabrics", {}).get(s["garment"], "")


def _colour_of(fl: dict, s: dict, colours: dict):
    """A shape in its own fabric takes that fabric's colour (from the palette, else from a colour word in its name);
    other shapes take their garment's."""
    c = colours or {}
    if s.get("fabric"):
        return c.get("fabric:" + s["fabric"]) or c.get("word:" + s["fabric"])
    fab = _fabric_of(fl, s)
    return c.get("fabric:" + fab) or c.get(s["garment"]) or c.get("word:" + fab)


def flat_svg(fl: dict, colours: dict = None, title: str = "", embroidery=()) -> str:
    """SVG of a flat dict (flat.flat). `colours` (palette_colours): "fabric:<fabric>" or garment code -> hex; without,
    a line drawing. A striped fabric is drawn with stripes. `embroidery`: [(pts in flat cm, closed)] outlines drawn
    in red. A legend under the drawing names each colour's fabric."""
    x0, y0, x1, y1 = fl["bounds"]
    pad = 4.0
    used = {}
    for s in fl["shapes"]:
        if s["kind"] == "body" and s["closed"]:
            hx = _colour_of(fl, s, colours)
            fab = _fabric_of(fl, s)
            word = hx and not (colours.get("fabric:" + fab) or (not s.get("fabric") and colours.get(s["garment"])))
            if hx:                                     # one entry per fabric, in its colour
                used.setdefault((hx, "stripe" in fab.lower(), fab),
                                fab + (" (colour from the fabric's name, not the palette)" if word else ""))
            elif colours and fab:                      # a fabric with no colour: white, named in the legend
                used.setdefault(("#ffffff", False, fab), fab + " (no colour in the palette)")
        elif s["kind"] == "lace" and s["closed"]:
            used.setdefault(("#ffffff", False, "lace"), "lace (white)")
    nlines = len({s["kind"] for s in fl["shapes"]} & {"seam", "fold", "gather"})
    leg_h = 2.6 * (len(used) + nlines) + (2.6 if embroidery else 0.0) + 2.5
    x0, y0, x1, y1 = x0 - pad, y0 - pad - 4.0, x1 + pad, y1 + pad + 2.0 + leg_h
    W, H = x1 - x0, y1 - y0
    defs, body = [], [f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{W:.2f}" height="{H:.2f}" fill="#ffffff"/>']

    def stripes(pts, n, fab="", base=""):
        """Stripes 0.5 cm wide every 1.2 cm over a striped fabric, clipped to its shape: in the fabric name's other
        colour (celeste on ivory for "stripe celeste/ivory"), else white."""
        other = next((COLOUR_WORDS[w] for w in fab.lower().replace("/", " ").replace(",", " ").split()
                      if w in COLOUR_WORDS and COLOUR_WORDS[w].lower() != base.lower()), None)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        cid = f"clip{n}"
        defs.append(f'<clipPath id="{cid}"><path d="{_d(pts, True)}"/></clipPath>')
        bars = "".join(f'<rect x="{x:.2f}" y="{min(ys):.2f}" width="0.5" height="{max(ys) - min(ys):.2f}"/>'
                       for x in [min(xs) + 1.2 * i for i in range(int((max(xs) - min(xs)) / 1.2) + 1)])
        return f'<g clip-path="url(#{cid})" fill="{other or "#ffffff"}" fill-opacity="{1.0 if other else 0.7}">{bars}</g>'

    top = [s for s in fl["shapes"] if s["part"] in ("knot", "tail")]      # a sash knot lies over the embroidery
    for s in [s for s in fl["shapes"] if s["part"] not in ("knot", "tail")] + [None] + top:
        if s is None:
            for pts, closed in embroidery:
                body.append(f'<path d="{_d(pts, closed)}" fill="#b3182a" fill-opacity="0.25" stroke="#b3182a" stroke-width="0.05"/>')
            continue
        k = s["kind"]
        pts = s["pts"]
        if k in ("button", "hook", "dot"):
            x, y = pts[0]
            r = {"button": 0.45, "hook": 0.25, "dot": 0.35}[k]
            body.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="#ffffff" stroke="{INK}" stroke-width="0.06"/>')
            continue
        if k in ("body", "lace") and s["closed"]:
            hx = _colour_of(fl, s, colours) if k == "body" else None
            striped = bool(hx) and "stripe" in _fabric_of(fl, s).lower()
            body.append(f'<path d="{_d(pts, True)}" fill="{hx or "#ffffff"}" stroke="none"/>')
            if striped:
                body.append(stripes(pts, len(defs), _fabric_of(fl, s), hx))
            body.append(f'<path d="{_d(pts, True)}" fill="none" stroke="{INK}" stroke-width="{STROKE[k]}" '
                        'stroke-linejoin="round"/>')
            continue
        dash = f' stroke-dasharray="{DASH[k]}"' if k in DASH else ""
        body.append(f'<path d="{_d(pts, s["closed"])}" fill="none" stroke="{INK}" stroke-width="{STROKE.get(k, 0.06)}" '
                    f'stroke-linecap="round"{dash}/>')
    yl = y1 - pad - leg_h + 2.5
    for i, ((hx, striped, fabric), fab) in enumerate(used.items()):
        y = yl + 2.6 * i
        sw = [(x0 + 2, y - 1.3), (x0 + 4.4, y - 1.3), (x0 + 4.4, y + 0.3), (x0 + 2, y + 0.3)]
        body.append(f'<path d="{_d(sw, True)}" fill="{hx}"/>' + (stripes(sw, len(defs), fabric, hx) if striped else "") +
                    f'<path d="{_d(sw, True)}" fill="none" stroke="{INK}" stroke-width="0.04"/><text x="{x0 + 5:.2f}" y="{y:.2f}" font-family="DejaVu Sans" '
                    f'font-size="1.6" fill="{INK}">{_esc(fab)}</text>')
    kinds = {s["kind"] for s in fl["shapes"]}
    lines = [(k, t) for k, t in (("seam", "dashed line: seam"), ("fold", "fine line: fold or drape of the cloth"),
                                 ("gather", "short strokes: gathers")) if k in kinds]
    for i, (k, t) in enumerate(lines):
        y = yl + 2.6 * (len(used) + (1 if embroidery else 0) + i)
        if k == "gather":
            sw = "".join(f'M{x0 + 2.2 + 0.5 * q:.2f},{y - 1.1:.2f} l0.2,0.9 ' for q in range(5))
        else:
            sw = f"M{x0 + 2:.2f},{y - 0.5:.2f} l2.4,0"
        dash = f' stroke-dasharray="{DASH[k]}"' if k in DASH else ""
        body.append(f'<path d="{sw}" stroke="{INK}" stroke-width="{STROKE[k]}"{dash}/>'
                    f'<text x="{x0 + 5:.2f}" y="{y:.2f}" font-family="DejaVu Sans" font-size="1.6" fill="{INK}">{t}</text>')
    if embroidery:
        y = yl + 2.6 * len(used)
        body.append(f'<rect x="{x0 + 2:.2f}" y="{y - 1.3:.2f}" width="2.4" height="1.6" fill="#b3182a" fill-opacity="0.25" '
                    f'stroke="#b3182a" stroke-width="0.05"/><text x="{x0 + 5:.2f}" y="{y:.2f}" font-family="DejaVu Sans" '
                    f'font-size="1.6" fill="{INK}">embroidery (outline of the work)</text>')
    body.append(f'<path d="M{x1 - 12:.2f},{y1 - 2:.2f} l10,0" stroke="{INK}" stroke-width="0.1"/>'
                f'<text x="{x1 - 12:.2f}" y="{y1 - 0.6:.2f}" font-family="DejaVu Sans" font-size="1.2" fill="{INK}">10 cm</text>')
    body.append(f'<text x="{x0 + 2:.2f}" y="{y0 + 3.0:.2f}" font-family="DejaVu Sans" font-size="2.0" font-weight="bold" '
                f'fill="{INK}">{_esc(title)}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W * 10:.0f}mm" height="{H * 10:.0f}mm" '
            f'viewBox="{x0:.2f} {y0:.2f} {W:.2f} {H:.2f}"><defs>{"".join(defs)}</defs>{"".join(body)}</svg>')


def _esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def embroidery_on_flat(ctx, fl: dict, pls) -> list:
    """Outlines of the placements on pieces that the flat draws in their own frame: the bodice front or back of a
    blouse or dress (-1 / -2), the vest pieces, and the huipil (front at y >= 0, back at y < 0, drawn flipped). Each
    comes with its mirror at the centre line."""
    back = fl["view"] == "back"
    own = {}
    for g in ctx.garments.values():
        if g.kind in ("blouse", "dress"):
            own[f"{g.prefix}-2" if back else f"{g.prefix}-1"] = 1.0
        elif g.kind == "vest":
            for n in ((3, 4) if back else (1, 2)):
                own[f"{g.prefix}-{n}"] = 1.0
        elif g.kind == "overblouse":
            own[f"{g.prefix}-1"] = -1.0 if back else 1.0
    out = []
    bands = {}                    # pieces the flat draws as a band shape: sleeve bands, and the bands over a skirt
    for g in ctx.garments.values():
        if g.kind in ("blouse", "dress"):
            bands[f"{g.prefix}-4"] = (g.code, "band")
        elif g.kind == "band":
            for p in g.pieces:
                bands[p.code] = (g.code, "band")
    for pl in pls:
        if pl.piece in bands and pl.piece not in own:
            gc, part = bands[pl.piece]
            over = unary_union([Polygon(sh["pts"]).buffer(0) for sh in fl["shapes"]       # the bodice covers the band's
                                if sh["garment"] == gc and sh["part"] == "bodice" and sh["kind"] == "body"])   # inner end
            h = float(getattr(pl.anchor, "values", {}).get("h", 0.0))
            for sh in fl["shapes"]:
                if sh["garment"] == gc and sh["part"] == part and sh["kind"] == "body":
                    band = Polygon(sh["pts"]).buffer(0)
                    width = 2 * band.area / band.length if band.length else 0.0     # a long strip: about its width
                    inset = max(0.35, (width - h) / 2) if h else 0.35               # the work at its own height
                    g = band.buffer(-inset).difference(over)
                    for q in getattr(g, "geoms", [g]):
                        if q.geom_type == "Polygon" and not q.is_empty:
                            out.append(([(round(x, 2), round(y, 2)) for x, y in q.exterior.coords], True))
            continue
        if pl.piece not in own:
            continue
        sy = own[pl.piece]
        for g in getattr(pl.geom, "geoms", [pl.geom]):
            if g.geom_type != "Polygon" or g.is_empty:
                continue
            pts = [(x, y * sy) for x, y in g.exterior.coords]
            if g.centroid.y * sy < 0:          # the other side of a huipil (front in the back view, or back in front)
                continue
            out.append(([(round(x, 2), round(y, 2)) for x, y in pts], True))
            out.append(([(round(-x, 2), round(y, 2)) for x, y in pts], True))
    return out


def _words(t: str) -> set:
    import re
    return set(re.findall(r"[a-ząćęłńóśźżñáéíóú]+", t.lower()))


COLOUR_WORDS = {   # plain colour words in fabric names, for pieces the palette does not colour (approximate, inferred)
    "red": "#b3182a", "cochineal": "#a4161a", "garnet": "#6e0f1a", "pink": "#e58fa8", "rose": "#d9667f",
    "orange": "#e3701f", "saffron": "#f0a020", "yellow": "#f2c230", "gold": "#c9a227", "green": "#2f7a3a",
    "emerald": "#1f7a4d", "olive": "#6b7a2a", "blue": "#2f4fa3", "cobalt": "#1f3f9a", "navy": "#1d2a57",
    "celeste": "#74acdf", "turquoise": "#2aa198", "purple": "#6a3d8f", "violet": "#7f4fb3", "brown": "#6b4226",
    "black": "#1f1b19", "grey": "#8a8a8a", "white": "#ffffff", "ivory": "#f2ead8", "cream": "#f3e9cf", "ecru": "#e6dcc3"}


def palette_colours(spec: dict, brief, fabrics=()) -> dict:
    """Colours from the brief's palette lines ("name, #hex, where"). Returns "fabric:<fabric>" -> hex for each fabric
    (of `fabrics`, the garments, and their bands, waistbands, plackets, and ruffles) whose words hold the colour's
    name as a whole word, and garment code -> hex where `where` names the garment's kind, code, or name, or where its
    fabric matched. Without a match, no colour (a line drawing)."""
    import re
    from .spec import KIND_NAMES
    out = {}
    if brief is None:
        return out
    cols = []
    for it in brief.items:
        if it.section == "Palette" and it.key == "colour":
            m = re.search(r"#[0-9a-fA-F]{6}", it.value)
            if m:
                parts = [p.strip().lower() for p in it.value.split(",")]
                cols.append((m.group(0), parts[0], " ".join(parts[2:]) if len(parts) > 2 else ""))
    fabs = set(fabrics)
    for g in spec["garments"]:
        fabs.add(g.get("fabric", ""))
        for c in g["components"]:
            for v in (c.get("params") or {}).values():
                if isinstance(v, list):
                    fabs |= {b.get("fabric", "") for b in v if isinstance(b, dict)}
            fabs.add((c.get("params") or {}).get("fabric", "") if isinstance((c.get("params") or {}).get("fabric"), str) else "")
    for fab in fabs - {""}:
        fw = _words(fab)
        for hx, name, _ in cols:
            nw = _words(name)
            if nw and (nw <= fw or (name.split() and name.split()[0] in fw)):
                out["fabric:" + fab] = hx
                break
        else:                     # no palette colour: a colour word in the fabric's name, marked as such
            word = next((w for w in reversed(fab.lower().replace("/", " ").replace(",", " ").split()) if w in COLOUR_WORDS), None)
            if word:
                out["word:" + fab] = COLOUR_WORDS[word]
    for g in spec["garments"]:
        words = _words(g["kind"]) | _words(KIND_NAMES[g["kind"]])
        hit = next((hx for hx, _, where in cols if words & _words(where)), None) or out.get("fabric:" + g.get("fabric", ""))
        if hit:
            out[g["code"]] = hit
    return out


def wearer_height(brief):
    """The wearer's height in cm from the brief (the first height_cm line that holds one number of 50 to 200), or
    None."""
    import re
    if brief is None:
        return None
    for it in brief.items:
        if it.section == "Wearer" and it.key == "height_cm":
            nums = re.findall(r"\d+(?:\.\d+)?", it.value)
            if len(nums) == 1 and 50.0 <= float(nums[0]) <= 200.0:
                return float(nums[0])
    return None


def outside_leg(height_cm) -> float:
    """Waist to floor (cm) of a wearer of this height: the chart rows, linear between them (clamped at the ends)."""
    from .sizes import CHART_ROWS
    rows = sorted(CHART_ROWS)
    h = min(max(float(height_cm), rows[0]), rows[-1])
    lo = max(r for r in rows if r <= h)
    hi = min(r for r in rows if r >= h)
    a, b = chart_size(lo).outside_leg, chart_size(hi).outside_leg
    return a if hi == lo else a + (b - a) * (h - lo) / (hi - lo)


def grows(height_cm, sz) -> bool:
    """True when the brief gives the wearer's height and the size is drafted for another height (room to grow)."""
    return height_cm is not None and abs(float(height_cm) - sz.height) >= 0.5


def wearer_hem(ctx, height_cm):
    """(clearance cm, ok, text code) of the lowest hem on a wearer of this height, or None (no skirt, no height)."""
    from .checks import HEM_CLEARANCE
    from .strings import T
    lowest = max((g.finished_length for g in ctx.garments.values() if g.finished_length is not None), default=None)
    if lowest is None or height_cm is None:
        return None
    clear = outside_leg(height_cm) - lowest
    ok = clear >= HEM_CLEARANCE - 1e-9
    if ok:
        return clear, ok, T("check.hem_wearer", h=float(height_cm), cm=clear, min=HEM_CLEARANCE)
    return clear, ok, T("check.hem_wearer_tuck", h=float(height_cm), cm=clear, min=HEM_CLEARANCE, up=HEM_CLEARANCE - clear)


def size_for(height_cm) -> str:
    """The chart row at or above a height (room to grow rather than too small), else the nearest; 110 without one."""
    from .sizes import CHART_ROWS
    if height_cm is None:
        return "110"
    rows = sorted(CHART_ROWS)
    up = [r for r in rows if r >= height_cm - 1e-9]
    return str(up[0] if up else rows[-1])


def size_of(s):
    """A size code of SIZES, or a height in cm: the chart row at or above it (size_for)."""
    if str(s) in SIZES:
        return SIZES[str(s)]
    try:
        h = float(s) if not isinstance(s, bool) else float("nan")
    except (TypeError, ValueError):
        h = float("nan")
    if not (50.0 <= h <= 200.0):
        raise KeyError(f"no size {s}: give a size code or a height of 50 to 200 cm")
    return chart_size(size_for(h))


def write_all(spec: dict, out_dir: str, emb: dict = None, brief_path: str = None, size=None) -> dict:
    """Write every output to out_dir. Returns {name: path}. Raises SP.SpecError when the spec is not valid in strict
    mode (a generated design is drafted strictly)."""
    from . import brief as BR
    from . import render_prompt as RP
    from . import spec_booklet as SB
    spec = dict(spec)
    if emb is not None:
        spec["placements"] = emb
    errs = SP.validate(spec, strict=True)
    if errs:
        raise SP.SpecError(errs)
    brief = BR.parse(brief_path) if brief_path else None
    if size is None:                       # the chart row for the wearer's height in the brief, else 110 cm
        size = size_for(wearer_height(brief))
    sz = size_of(size)
    ctx = SP.draft(spec, sz)
    emb = spec.get("placements") if isinstance(spec.get("placements"), dict) else None
    placed = F.place(emb, ctx, spec["id"]) if emb else []
    pls = [p for p, _ in placed if p is not None]
    if isinstance(spec.get("placements"), str):          # an example design's placement set (spec id = set name)
        from .placement import placements as set_placements
        pls = set_placements(spec["placements"], sz.code, ctx.pieces, sz)
    os.makedirs(out_dir, exist_ok=True)
    files = {}
    colours = palette_colours(spec, brief, {fab for v in ("front", "back") for fab in FL.flat(ctx, v)["fabrics"].values()})
    for view in ("front", "back"):
        fl = FL.flat(ctx, view)
        sv = flat_svg(fl, colours, f"{spec['id']} {spec.get('title', '')}: {view}, size {sz.code}, as sewn",
                      embroidery_on_flat(ctx, fl, pls))
        base = os.path.join(out_dir, f"flat_{view}")
        open(base + ".svg", "w", encoding="utf-8").write(sv)
        cairosvg.svg2png(bytestring=sv.encode(), write_to=base + ".png", output_width=1400)
        files[f"flat_{view}"] = base + ".png"
    if emb:
        files.update(write_embroidery(emb, ctx, placed, os.path.join(out_dir, "embroidery"), sz.code))
    pr = RP.prompts(spec, ctx, placed, brief)
    open(os.path.join(out_dir, "render_prompts.md"), "w", encoding="utf-8").write(RP.markdown(spec, pr))
    files["render_prompts"] = os.path.join(out_dir, "render_prompts.md")
    draft = api.draft(dict(spec=spec, size=sz.code, strict=True))
    files["booklet"] = SB.write(spec, draft, files, emb, os.path.join(out_dir, "booklet.pdf"), wearer_height(brief),
                                wearer_hem(ctx, wearer_height(brief)))
    return files


def _strands(fabric: str, stitch: str) -> int:
    """Strands in the needle: 3 on velvet and wool for the filling and outline stitches, else 2 (seamstress.skeins)."""
    f = fabric.lower()
    return 3 if (("velvet" in f or "wool" in f) and stitch in ("satin", "longshort", "chain", "stem")) else 2


def _copies(piece, g, mirror=False) -> int:
    """How often a placement is stitched: once per cut piece, twice on a fold piece when it is mirrored across the
    fold or stays off the fold."""
    n = piece.cut_rec.n
    if piece.cut_rec.fold and (mirror or (not g.is_empty and g.bounds[0] > 0.1)):
        n *= 2
    return n


def write_embroidery(emb: dict, ctx, placed, ed: str, size_code: str) -> dict:
    """Per motif: colour preview (SVG, PNG), straight transfer at the largest placement scale of this size (SVG, and
    an A4 PDF with the 100 mm test square), the symbol chart of a counted motif (SVG, PNG, A4 PDF), the curved
    transfer of each `between` placement along its piece (SVG, A4 PDF), and threads.csv with strands and skeins."""
    from . import charts as CH
    from . import seamstress as SM
    os.makedirs(ed, exist_ok=True)
    files = {}
    P = {p.code: p for p in ctx.pieces}
    M = {m["key"]: m for m in emb["motifs"]}
    scales, use = {}, {}
    for (p, _), pl in zip(placed, emb["placements"]):
        if p is None:
            continue
        scales[p.key] = max(scales.get(p.key, 0.0), p.scale)
        reps = int(getattr(p.repeat, "values", {}).get("n", 1) or 1) if p.repeat else 1
        use.setdefault(p.key, []).append((p, pl, reps * _copies(P[p.piece], p.geom, p.mirror)))
    rows, buy = [], {}
    for m in emb["motifs"]:
        key, th = m["key"], m["threads"]
        name = m.get("name") or key
        mo = F.motif(m)
        prev = _caption(E.preview_svg(mo, threads=th), m)
        _write(os.path.join(ed, f"{key}_preview"), prev, png=900)
        files[f"preview_{key}"] = os.path.join(ed, f"{key}_preview.png")
        s = scales.get(key, 1.0)
        if "chart" not in m:        # a counted motif is worked from its chart and the placement template, not traced
            tr = E.transfer_svg(mo.transformed(s=s) if s != 1.0 else mo, f"{name} (size {size_code}, x{s:.2f})", threads=th)
            _write(os.path.join(ed, f"{key}_transfer_{size_code}"), tr)
            files[f"transfer_{key}"] = a4_pdf(tr, os.path.join(ed, f"{key}_transfer_{size_code}_A4.pdf"), f"{name}, size {size_code}")
        for i, (p, pl, _) in enumerate(use.get(key, []), 1):
            if pl["layout"] == "between":
                continue
            sv = template_svg(P[p.piece], p, pl, m, f"{name} on {p.piece}, size {size_code}: placement")
            base = os.path.join(ed, f"{key}_place_{p.piece}_{size_code}")
            _write(base, sv)
            files[f"place_{key}_{i}"] = a4_pdf(sv, base + "_A4.pdf", f"{name} on {p.piece}, size {size_code}")
        if "chart" in m:
            c = m["chart"]
            cell = float(c["cell_mm"])
            count = 25.4 / cell
            ch = dict(name=name, grid=c["rows"], key={k: (v, "cross") for k, v in c["key"].items()}, source=m["source"],
                      note=f"1 square = 1 cross over {cell:.2f} mm ({count:.0f}-count waste canvas), 2 strands.")
            per = round(float(m["period_mm"]) / cell) if "period_mm" in m else None
            sv = CH.chart_svg(ch, cell=3.0, title=f"{name}: counted chart", threads=th, period=per)
            _write(os.path.join(ed, f"{key}_chart"), sv, png=1200)
            files[f"chart_{key}"] = os.path.join(ed, f"{key}_chart.png")
            files[f"chart_pdf_{key}"] = a4_pdf(sv, os.path.join(ed, f"{key}_chart_A4.pdf"), f"{name}: counted chart", scale_check=False)
        for i, (p, pl, _) in enumerate(use.get(key, []), 1):
            if pl["layout"] != "between":
                continue
            piece = P[p.piece]
            reps = int(getattr(p.repeat, "values", {}).get("n", 1) or 1)
            if reps * len(mo.elements) > F.MAX_ALONG or reps * sum(len(e.pts) for e in mo.elements) > F.MAX_ALONG_PTS:
                continue                  # too large to draw; the placement carries emb.along_large
            along = F.band_along(m, piece, pl["edges"], continuous=bool(pl.get("across")), n=reps)
            names = list(pl["edges"]) + [e for e in pl.get("across", []) if e not in pl["edges"]]
            guides = [[(x * 10.0, y * 10.0) for x, y in piece.edge(e).pts] for e in names]
            sv = E.transfer_svg(along, f"{name} along {p.piece} (size {size_code})", threads=th, guides=guides, key_top=True)
            base = os.path.join(ed, f"{key}_along_{p.piece}_{size_code}")
            _write(base, sv)
            nkeys = len({(e.thread, e.stitch) for e in along.elements})
            x0, y0, x1, _ = along.bounds()
            x0, y0 = min([x0] + [x for g in guides for x, _ in g]), min([y0] + [y for g in guides for _, y in g])
            head = box(x0 - 6, y0 - 20, x0 + 150, y0 + 14 + 4.2 * (nkeys + 2))          # title, scale bar, and key
            work = [box(min(x for x, _ in e.pts) - 6, min(y for _, y in e.pts) - 6,
                        max(x for x, _ in e.pts) + 6, max(y for _, y in e.pts) + 6) for e in along.elements] \
                + [LineString(g).buffer(1) for g in guides] + [head]
            files[f"along_{key}_{i}"] = a4_pdf(sv, base + "_A4.pdf", f"{name} along {p.piece}, size {size_code}", content=work)
        fabrics = [P[p.piece].fabric for p, _, _ in use.get(key, [])] or [""]
        areas = {}
        for p, _, n in use.get(key, []):
            for k, a in SM.motif_areas(mo).items():
                areas[k] = areas.get(k, 0.0) + a * p.scale ** 2 * n
        for code, thread, hx, stitch in E.thread_table(mo, threads=th):
            st = next(k for k, v in E.STITCH_LABEL.items() if v == stitch)
            strands = max(_strands(f, st) for f in fabrics)
            area = sum(a for (t, k), a in areas.items() if t == thread and k == st)
            sk = SM.skeins(area, st, "velvet" if strands == 3 else "") if area else 0.0
            rows.append([key, m["label"], thread, code, hx, stitch, strands, round(area), round(sk, 2)])
            buy[(code, thread, hx)] = buy.get((code, thread, hx), 0.0) + sk
    with open(os.path.join(ed, "threads.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["motif", "label", "thread", "code", "hex", "stitch", "strands", "area_mm2", "skeins_8m"])
        w.writerows([[_cell(c) for c in r] for r in rows])
    with open(os.path.join(ed, "threads_to_buy.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["code", "thread", "hex", "skeins_8m", "source"])
        for (code, thread, hx), sk in buy.items():
            w.writerow([_cell(code), _cell(thread), hx, max(1, math.ceil(sk)), SKEIN_SOURCE])
    files["threads"] = os.path.join(ed, "threads.csv")
    files["threads_to_buy"] = os.path.join(ed, "threads_to_buy.csv")
    return files


def template_svg(piece, p, pl, m, title) -> str:
    """Placement template at 1:1 (mm), the work and 4 cm around it: the piece's seam line (grey), its fold line, the
    outline of the work
    (red, dashed), and the start of each repeat (ticks), with where to start. A counted band is worked on waste canvas
    basted over this outline; a traced motif is traced at this position."""
    px0, py0, px1, py1 = piece.bounds(with_sa=False)
    gx0, gy0, gx1, gy1 = p.geom.bounds if not p.geom.is_empty else (px0, py0, px1, py1)
    x0, y0, x1, y1 = max(px0, gx0 - 4.0), max(py0, gy0 - 4.0), min(px1, gx1 + 4.0), min(py1, gy1 + 4.0)   # the work
    X = lambda v: v * 10.0          # noqa: E731 - cm to mm                                    # and 4 cm around it
    pad = 12.0
    vx, vy, vw, vh = X(x0) - pad, X(y0) - pad - 20, max(X(x1 - x0) + 2 * pad, 190.0), X(y1 - y0) + 2 * pad + 28
    body = [f'<rect x="{vx:.1f}" y="{vy:.1f}" width="{vw:.1f}" height="{vh:.1f}" fill="white"/>',
            f'<path d="{_d([(X(a), X(b)) for a, b in piece.outline()], True)}" fill="none" stroke="#888" stroke-width="0.4"/>']
    folds = [e.pts for e in piece.edges if e.fold] + [pts for k, pts in piece.lines if k == "fold"]
    for pts in folds:                 # the fold edge of a piece cut on the fold, and fold lines inside a piece
        body.append(f'<path d="{_d([(X(a), X(b)) for a, b in pts], False)}" stroke="#1d4e89" stroke-width="0.5" '
                    f'stroke-dasharray="4,2" fill="none"/>')
        mx, my = pts[len(pts) // 2]
        body.append(f'<text x="{X(mx) + 1.5:.1f}" y="{X(my) - 1:.1f}" font-family="DejaVu Sans" font-size="3" '
                    f'fill="#1d4e89">fold</text>')
    for g in getattr(p.geom, "geoms", [p.geom]):
        if g.geom_type == "Polygon" and not g.is_empty:
            body.append(f'<path d="{_d([(X(a), X(b)) for a, b in g.exterior.coords], True)}" fill="#b3182a" '
                        'fill-opacity="0.12" stroke="#b3182a" stroke-width="0.4" stroke-dasharray="2,1"/>')
    v = getattr(p.repeat, "values", {}) if p.repeat else {}
    gb = p.geom.bounds if not p.geom.is_empty else (0, 0, 0, 0)
    if p.kind == "row" and v.get("p"):
        per = float(v["p"])
        xs = []
        if p.repeat.code == "place.fmt_repeat_fold":
            xs = [gb[0]] + [gb[0] + per / 2.0 + k * per for k in range(int(v.get("n", 0)) + 1)]
        else:
            xs = [gb[0] + float(v.get("gap", 0.0)) + k * per for k in range(int(v.get("n", 0)) + 1)]
        for x in xs:
            body.append(f'<path d="M{X(x):.1f},{X(gb[1]) - 3:.1f} L{X(x):.1f},{X(gb[3]) + 3:.1f}" stroke="#b3182a" '
                        'stroke-width="0.4"/>')
        start = ("Start at the fold with the centre of a repeat; ticks mark where each repeat starts."
                 if p.repeat.code == "place.fmt_repeat_fold" else "Ticks mark where each repeat starts.")
    else:
        start = "Centre the motif on this outline."
    from .charts import _wrap
    lines = _wrap(title, 80) + _wrap(f"Grey: seam line. Red dashed: outline of the work. {start} " +
                                     ("A counted band: baste the waste canvas over the red outline, then work the chart."
                                      if "chart" in m else "Trace the transfer inside the red outline."), 100)
    body.append(f'<rect x="{vx:.1f}" y="{vy:.1f}" width="{vw:.1f}" height="{4 + 4.5 * len(lines):.1f}" fill="white"/>')
    for k, t in enumerate(lines):
        body.append(f'<text x="{vx + 3:.1f}" y="{vy + 5 + 4.5 * k:.1f}" font-family="DejaVu Sans" '
                    f'font-size="3">'
                    f'{_esc(t)}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{vw:.1f}mm" height="{vh:.1f}mm" '
            f'viewBox="{vx:.2f} {vy:.2f} {vw:.2f} {vh:.2f}">{"".join(body)}</svg>')


SKEIN_SOURCE = ("inferred: seamstress.skeins model (8 m skeins of 6 strands, 30 % for travel and waste), every placement "
                "of this size and every cut copy; buy one more of each colour")


def _cell(v):
    """A CSV cell that a spreadsheet does not read as a formula."""
    s = str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def _caption(svg: str, m: dict) -> str:
    """A preview with a caption under it: what it shows (one repeat or the motif), its size, and a 10 mm bar."""
    import re
    vb = re.search(r'viewBox="([-\d.]+) ([-\d.]+) ([\d.]+) ([\d.]+)"', svg)
    vx, vy, vw, vh = (float(v) for v in vb.groups())
    w, h = F.size_mm(m)
    what = "one repeat" if "period_mm" in m else "the motif"
    f = min(2.6, vw / 34.0)                  # the caption fits the preview's width
    extra = 4.0 * f + 2.0
    text = (f'<rect x="{vx:.2f}" y="{vy + vh:.2f}" width="{vw:.2f}" height="{extra}" fill="white"/>'
            f'<path d="M{vx + 2:.2f},{vy + vh + 1.2 * f:.2f} l10,0 M{vx + 2:.2f},{vy + vh + 0.8 * f:.2f} l0,{0.8 * f:.2f} '
            f'M{vx + 12:.2f},{vy + vh + 0.8 * f:.2f} l0,{0.8 * f:.2f}" stroke="{INK}" stroke-width="0.3"/>'
            f'<text x="{vx + 14:.2f}" y="{vy + vh + 1.5 * f:.2f}" font-family="DejaVu Sans" font-size="{f:.2f}" fill="{INK}">10 mm</text>'
            f'<text x="{vx + 2:.2f}" y="{vy + vh + 3.3 * f:.2f}" font-family="DejaVu Sans" font-size="{f:.2f}" fill="{INK}">'
            f'Preview of {what}: {w:.0f} × {h:.0f} mm at size 110.</text>')
    svg = svg.replace(vb.group(0), f'viewBox="{vx:.2f} {vy:.2f} {vw:.2f} {vh + extra:.2f}"', 1)
    svg = re.sub(r'height="([\d.]+)mm"', lambda q: f'height="{float(q.group(1)) + extra:.1f}mm"', svg, count=1)
    return svg[:svg.rindex("</svg>")] + text + "</svg>"


def _write(base, svg, png=None):
    open(base + ".svg", "w", encoding="utf-8").write(svg)
    if png:
        cairosvg.svg2png(bytestring=svg.encode(), write_to=base + ".png", output_width=png)


A4_W, A4_H, MARGIN, TOP, OVERLAP = 210.0, 297.0, 10.0, 20.0, 10.0


def _test_square(x, y):
    return (f'<rect x="{x}" y="{y}" width="100" height="100" fill="none" stroke="{INK}" stroke-width="0.3"/>'
            f'<text x="{x + 50}" y="{y + 48}" font-family="DejaVu Sans" font-size="4" text-anchor="middle">100 mm</text>'
            f'<text x="{x + 50}" y="{y + 56}" font-family="DejaVu Sans" font-size="3" text-anchor="middle">'
            'Measure this square. It must be 100 mm each way.</text>'
            f'<text x="{x + 50}" y="{y + 62}" font-family="DejaVu Sans" font-size="3" text-anchor="middle">'
            'If not, print again at 100 % (actual size, no fit to page).</text>')


def a4_pdf(svg: str, path: str, title: str, scale_check=True, content=None) -> str:
    """Print a 1:1 drawing (an SVG in mm) on A4 portrait pages: the drawing on one page with the 100 mm test square
    when both fit, else a test-square page and tiles with 10 mm overlap, each tile named by row and column. With
    `content` (shapely geometries in the drawing's mm), tiles that meet none of them are left out."""
    import io
    import re
    from pypdf import PdfReader, PdfWriter
    vb = re.search(r'viewBox="([-\d.]+) ([-\d.]+) ([\d.]+) ([\d.]+)"', svg)
    vx, vy, vw, vh = (float(v) for v in vb.groups())
    inner = svg[svg.index(">", svg.index("<svg")) + 1:svg.rindex("</svg>")]
    tw, th = A4_W - 2 * MARGIN, A4_H - TOP - MARGIN
    t = _esc(title)

    def page(body):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{A4_W}mm" height="{A4_H}mm" viewBox="0 0 {A4_W} {A4_H}">'
                f'<rect width="{A4_W}" height="{A4_H}" fill="white"/>{body}</svg>')

    def hdr(extra):
        """The title on one line and what to do on the next, both inside the top margin."""
        return (f'<text x="{MARGIN}" y="10" font-family="DejaVu Sans" font-size="3.2" font-weight="bold">{t}</text>'
                f'<text x="{MARGIN}" y="15.5" font-family="DejaVu Sans" font-size="3">{_esc(extra)}</text>')

    def window(x, y, w, h, ox, oy):
        return (f'<svg x="{x}" y="{y}" width="{w}" height="{h}" viewBox="{ox:.2f} {oy:.2f} {w} {h}" overflow="hidden">'
                f'{inner}</svg>')

    pages = []
    sq = 110.0 if scale_check else 0.0
    if vw <= tw and vh <= th - sq:
        body = hdr("Print at 100 %.") + window(MARGIN, TOP, vw, vh, vx, vy)
        if scale_check:
            body += _test_square(MARGIN, TOP + vh + 8)
        pages.append(page(body))
    elif vw <= tw and vh <= th:          # one page for the drawing: the square beside it, or on a page of its own
        body = hdr("Print at 100 %.") + window(MARGIN, TOP, vw, vh, vx, vy)
        if scale_check and vw <= tw - sq:
            body += _test_square(MARGIN + vw + 8, TOP)
        elif scale_check:
            pages.append(page(hdr("Page 1 of 2: the test square. Print both pages at 100 %.") + _test_square(55, 60)))
        pages.append(page(body))
    else:
        cols = max(1, math.ceil((vw - OVERLAP) / (tw - OVERLAP)))
        rows = max(1, math.ceil((vh - OVERLAP) / (th - OVERLAP)))
        marks = []                # registration crosses in the overlaps: line them up when taping the tiles
        for c in range(1, cols):
            x = vx + c * (tw - OVERLAP) + OVERLAP / 2
            marks += [(x, vy + r * (th - OVERLAP) + f * th) for r in range(rows) for f in (0.25, 0.75)]
        for r in range(1, rows):
            y = vy + r * (th - OVERLAP) + OVERLAP / 2
            marks += [(vx + c * (tw - OVERLAP) + f * tw, y) for c in range(cols) for f in (0.25, 0.75)]
        inner += "".join(f'<path d="M{x - 3:.1f},{y:.1f} L{x + 3:.1f},{y:.1f} M{x:.1f},{y - 3:.1f} L{x:.1f},{y + 3:.1f}" '
                         f'stroke="#000" stroke-width="0.25"/><circle cx="{x:.1f}" cy="{y:.1f}" r="1.5" fill="none" '
                         'stroke="#000" stroke-width="0.2"/>' for x, y in marks)
        if scale_check:
            pages.append(page(hdr(f"Print at 100 %. Check the square first. Tiles: {rows} rows × {cols} columns; a "
                                  "tile with nothing on it is left out.")
                              + f'<text x="{MARGIN}" y="21" font-family="DejaVu Sans" font-size="3">Tape the tiles in rows and '
                              f'columns: each overlaps the next by {OVERLAP:g} mm; line up the circled crosses.</text>'
                              + _test_square(55, 60)))
        for r in range(rows):
            for c in range(cols):
                ox, oy = vx + c * (tw - OVERLAP), vy + r * (th - OVERLAP)
                tile = box(ox, oy, ox + tw, oy + th)
                if content is not None and not any(g.intersects(tile) for g in content):
                    continue
                pages.append(page(hdr(f"Tile: row {r + 1}, column {c + 1} of {rows} × {cols}. Print at 100 %.")
                                  + window(MARGIN, TOP, tw, th, ox, oy)
                                  + f'<rect x="{MARGIN}" y="{TOP}" width="{tw}" height="{th}" fill="none" stroke="#999" '
                                    'stroke-width="0.2" stroke-dasharray="2,1"/>'))
    w = PdfWriter()
    for pg in pages:
        for q in PdfReader(io.BytesIO(cairosvg.svg2pdf(bytestring=pg.encode()))).pages:
            w.add_page(q)
    with open(path, "wb") as f:
        w.write(f)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("spec")
    ap.add_argument("--embroidery")
    ap.add_argument("--brief")
    ap.add_argument("--size", help="height in cm or a size code; default: the wearer's height in the brief, else 110")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    spec = json.load(open(a.spec, encoding="utf-8"))
    emb = json.load(open(a.embroidery, encoding="utf-8")) if a.embroidery else None
    try:
        files = write_all(spec, a.out, emb, a.brief, a.size)
    except SP.SpecError as e:
        for x in e.errs:
            print(x, file=sys.stderr)
        return 1
    for k, v in files.items():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

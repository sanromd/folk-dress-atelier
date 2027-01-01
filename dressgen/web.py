"""Pattern generation for atelier-studio and dressgen.custom (runs in the browser under Pyodide, and in CPython).

generate(design_id, measurements) -> JSON string with every pattern piece in cm (y down),
the embroidery placements, fit and safety checks, and a fabric estimate.
Only numpy and shapely are needed (no cairo, no reportlab).
"""
from __future__ import annotations

import json
import math

from . import checks as CK
from . import designs as DZ
from . import embroidery as E
from . import compositions as K
from . import layout as LY
from .geom import point_at, polylen, sa_summary
from .placement import placements
from .sizes import SIZES, MEASUREMENTS, chart_size, custom_size, check


def _r(v):
    return round(float(v), 3)


def _pts(pts):
    return [[_r(x), _r(y)] for x, y in pts]


def size_from(measurements):
    """A chart height ("110", or any row of sizes.CHART_ROWS) or a dict of measurements (cm)."""
    if isinstance(measurements, str):
        return SIZES.get(measurements) or chart_size(measurements)
    m = {k: v for k, v in measurements.items() if v not in (None, "", 0)}
    return custom_size(**m)


def piece_json(p):
    edges = []
    for e in p.edges:
        L = polylen(e.pts)
        notches = []
        for d in e.notches:
            q, tg = point_at(e.pts, min(max(d, 0), L))
            notches.append([_r(q[0]), _r(q[1]), _r(tg[1]), _r(-tg[0])])
        edges.append(dict(name=e.name, pts=_pts(e.pts), sa=e.sa, fold=e.fold, notches=notches))
    cut = p.cut_outline()
    xs, ys = [x for x, _ in cut], [y for _, y in cut]
    return dict(code=p.code, name=p.name, cut=p.cut, fabric=p.fabric, note=p.note, sa=sa_summary(p),
                bounds=[_r(min(xs)), _r(min(ys)), _r(max(xs)), _r(max(ys))], outline=_pts(cut), edges=edges,
                lines=[dict(style=s, pts=_pts(q)) for s, q in p.lines],
                grain=_pts(p.grain) if p.grain else None,
                marks=[dict(kind=m[0], x=_r(m[1][0]), y=_r(m[1][1]),
                            **({"diameter" if m[0] == "dot" else "length": _r(m[2])} if len(m) > 2 else {}))
                       for m in p.marks],
                labels=[dict(text=t, x=_r(q[0]), y=_r(q[1]), size=s) for t, q, s in p.labels])


MOTIFS = {"d1_skirt_band": "curved", "d2_sleeve_spray": K.d2_sleeve_spray, "d2_gorset_spray": K.d2_gorset_spray,
          "d3_huipil_field": K.d3_huipil_field, "d3_skirt_band": K.d3_skirt_band, "d3_holan_edge": K.d3_holan_edge,
          "d4_gorset_spray": K.d4_gorset_spray}


def transfer(key, scale=1.0, design_id=None, measurements=None):
    """1:1 transfer drawing (SVG, mm) of a motif at the given enlargement.
    The D1 band is drawn on the curve of this size's band quarter."""
    if key == "d1_skirt_band":
        sz = size_from(measurements or "110")
        band = [p for p in DZ.pieces("D1", sz) if p.code == "D1-E"][0]
        cm = K.d1_curved_band_for(band, f"size {sz.code}")
        return E.transfer_svg(cm, cm.name, key_top=True)
    f = MOTIFS.get(key)
    if f is None:
        return ""
    m = f()
    if abs(scale - 1.0) > 1e-3:
        m = m.transformed(s=scale)
        m.name = f"{m.name} — enlarged x{scale:.2f} for this size"
    return E.transfer_svg(m, m.name)


def generate(design_id, measurements="110"):
    sz = size_from(measurements)
    D = DZ.DESIGNS[design_id]
    ctx = DZ.draft(design_id, sz)
    ps = ctx.pieces
    pls = placements(design_id, sz.code, ps, sz)
    lay = LY.yardage(ps, {pl.piece for pl in pls}, D["fabrics"])
    meas = {}
    for k, label, req, how in MEASUREMENTS:
        v = getattr(sz, k, None) if k != "skirt_length" else None
        if k == "skirt_length":
            from .blocks import skirt_length
            v = skirt_length(sz)
        src = "measured" if (req or sz.measured(k)) else ("computed" if k == "skirt_length" else "estimated")
        if sz.code in SIZES:
            src = "size chart" if req else ("computed" if k == "skirt_length" else "estimated")
        meas[k] = dict(label=label, value=_r(v), measured=src in ("measured", "size chart"), source=src, how=how)
    return json.dumps(dict(
        design=design_id, title=D["title"], slug=D["slug"], countries=D["countries"], size=sz.code,
        measurements=meas, warnings=check(sz) if sz.code not in SIZES else [],
        checks=[dict(ok=bool(ok), text=t) for ok, t in CK.run(ctx)],
        pieces=[piece_json(p) for p in ps],
        placements=[dict(piece=pl.piece, key=pl.key, kind=pl.kind, scale=float(pl.scale), fits=bool(pl.fits),
                         anchor=pl.anchor, repeat=pl.repeat, transfer=bool(MOTIFS.get(pl.key))) for pl in pls],
        fabrics=[dict(fabric=f, width_cm=v["width_cm"], length_cm=v["length_cm"], buy_m=v["buy_m"]) for f, v in lay.items()],
        notions=DZ.notions(design_id, sz, ps),
    ))


ENGINE_FILES = ["__init__.py", "strings.py", "sizes.py", "geom.py", "blocks.py", "garments.py", "embroidery.py", "charts.py",
                "compositions.py", "placement.py", "designs.py", "layout.py", "checks.py", "seamstress.py", "sewing.py",
                "components.py", "spec.py", "steps.py", "tolerance.py", "flat.py", "notions.py", "embfmt.py", "api.py", "web.py",
                "specs/D1.json", "specs/D2.json", "specs/D3.json", "specs/D4.json"]

# Chart heights precomputed in the API format (data/api/): the heights that the golden-file regression
# covers and the rows between them (atelier-studio plan, section 5.5).
API_HEIGHTS = ["104", "110", "116", "122", "128", "134", "140", "146", "152"]


def write_api_data(out_dir=None):
    """Precompute chart sizes in the dressgen.api format, plus meta.json and the English table (strings_en.json).
    Writes to the atelier's data/api/ unless out_dir is given. atelier-studio copies this folder."""
    import os
    from . import api
    from .paths import ENGINE_ROOT  # not in ENGINE_FILES: the browser never calls this function
    out_dir = out_dir or os.path.join(ENGINE_ROOT, "data", "api")
    os.makedirs(out_dir, exist_ok=True)
    for did in DZ.DESIGNS:
        for h in API_HEIGHTS:
            d = api.draft(dict(design=did, size=h))
            open(os.path.join(out_dir, f"{did}_{h}.json"), "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
    m = api.meta()
    m["precomputed"] = API_HEIGHTS
    m["engine_files"] = ENGINE_FILES
    open(os.path.join(out_dir, "meta.json"), "w").write(json.dumps(m, indent=1, ensure_ascii=False))
    open(os.path.join(out_dir, "strings_en.json"), "w").write(json.dumps(api.strings_en(), indent=1, ensure_ascii=False))
    open(os.path.join(out_dir, "components.json"), "w").write(json.dumps(api.components(), indent=1, ensure_ascii=False))
    from .pack import engine_files
    os.makedirs(os.path.join(out_dir, "pack"), exist_ok=True)
    for name, data in engine_files().items():
        if name.startswith("catalogue/") and name.endswith(".json"):
            continue                           # components.json and strings_en.json are already in data/api/
        open(os.path.join(out_dir, "pack", os.path.basename(name)), "wb").write(data)
    from .schema import all_schemas
    os.makedirs(os.path.join(out_dir, "schema"), exist_ok=True)
    for name, sch in all_schemas().items():
        open(os.path.join(out_dir, "schema", name), "w").write(json.dumps(sch, indent=1, ensure_ascii=False) + "\n")
    return out_dir


if __name__ == "__main__":
    print("wrote", write_api_data())

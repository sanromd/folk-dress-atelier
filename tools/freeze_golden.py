"""Freeze the golden reference files for the engine regression rule (atelier-studio plan, section 8.3).

The files in tests/golden/ were written by this script from the engine at commit 937d298, before engine work E1.
They are the reference that later engine versions must match (tests/test_golden.py). Do not run this script again
unless the owner approves a change to the patterns: a fresh run hides any drift. An approved change replaces only
the pieces it changes (owner approval 30 Dec 2026: blouse fronts D1-A-1, D2-A-1, D4-A-1 and the D4 collar D4-A-6).

Run from the repository root:  python3 tools/freeze_golden.py
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dressgen import checks as CK  # noqa: E402
from dressgen import designs as DZ  # noqa: E402
from dressgen import layout as LY  # noqa: E402
from dressgen.geom import polylen, sa_summary  # noqa: E402
from dressgen.placement import placements  # noqa: E402
from dressgen.sizes import SIZES, custom_size, check  # noqa: E402

OUT = os.path.join(ROOT, "tests", "golden")

# Custom drafts at heights between the chart sizes: rows of the Ottobre charts (pre-schoolers 104 and 116,
# girls 128 and 140; verified, read 30 Dec 2026). Neck, upper arm, wrist, and head are left out, so the engine
# estimates them, as it does for a user who does not measure them.
CUSTOM = {
    "104": dict(height=104, chest=58, waist=55, hip=62, back_waist=25, arm=36, outside_leg=62, shoulder=8.8),
    "116": dict(height=116, chest=62, waist=57, hip=66, back_waist=28, arm=40, outside_leg=70, shoulder=9.6),
    "128": dict(height=128, chest=66, waist=59, hip=70, back_waist=31, arm=44, outside_leg=78, shoulder=10.4),
    "140": dict(height=140, chest=71, waist=63, hip=75, back_waist=34, arm=48, outside_leg=86, shoulder=11.2),
}


def r(v):
    return round(float(v), 4)


def pts(p):
    return [[r(x), r(y)] for x, y in p]


def piece_snapshot(p):
    edges = [dict(name=e.name, pts=pts(e.pts), sa=r(e.sa), fold=bool(e.fold), length=r(polylen(e.pts)),
                  notches=[r(d) for d in e.notches]) for e in p.edges]
    g = None
    ang = None
    if p.grain:
        (x0, y0), (x1, y1) = p.grain
        g = pts(p.grain)
        ang = r(math.degrees(math.atan2(y1 - y0, x1 - x0)))
    return dict(code=p.code, name=str(p.name), cut=str(p.cut), fabric=str(p.fabric), note=str(p.note),
                sa_summary=str(sa_summary(p)), edges=edges, sewing=pts(p.outline()), cutting=pts(p.cut_outline()),
                grain=g, grain_angle=ang, lines=[dict(style=s, pts=pts(q)) for s, q in p.lines],
                labels=[dict(text=str(t), pos=[r(q[0]), r(q[1])], size=r(s)) for t, q, s in p.labels],
                marks=[dict(kind=k, pos=[r(q[0]), r(q[1])]) for k, q in p.marks])


def snapshot(did, sz):
    ps = DZ.pieces(did, sz)
    pls = placements(did, sz.code, ps, sz)
    lay = LY.yardage(ps, {pl.piece for pl in pls}, DZ.DESIGNS[did]["fabrics"])
    return dict(design=did, size=sz.code, pieces=[piece_snapshot(p) for p in ps],
                checks=[dict(ok=bool(ok), text=str(t)) for ok, t in CK.run(did, sz, ps)],
                warnings=[str(w) for w in check(sz)] if sz.code not in SIZES else [],
                fabrics=[dict(fabric=f, width_cm=v["width_cm"], length_cm=v["length_cm"], buy_m=v["buy_m"])
                         for f, v in lay.items()])


def main():
    os.makedirs(OUT, exist_ok=True)
    n = 0
    for did in DZ.DESIGNS:
        for s in SIZES:
            json.dump(snapshot(did, SIZES[s]), open(os.path.join(OUT, f"{did}_{s}.json"), "w"), indent=0)
            n += 1
        for h, m in CUSTOM.items():
            sz = custom_size(code=f"custom{h}", label=f"custom {h}", **m)
            json.dump(snapshot(did, sz), open(os.path.join(OUT, f"{did}_custom{h}.json"), "w"), indent=0)
            n += 1
    json.dump(dict(engine_commit="937d298", custom=CUSTOM), open(os.path.join(OUT, "meta.json"), "w"), indent=1)
    print(f"wrote {n} golden files to {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()

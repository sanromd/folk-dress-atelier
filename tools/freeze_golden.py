"""Freeze the golden reference files for the engine regression rule (atelier-studio plan, section 8.3).

The files in tests/golden/ hold the approved patterns of D1 to D4. Every engine version must match them
(tests/test_golden.py). Do not run this script again unless the owner approves a change to the patterns: a fresh
run hides any drift. For an approved change, replace only the pieces that change.

Run from the repository root:  python3 tools/freeze_golden.py
Approved step wording:           python3 tools/freeze_golden.py --steps   (tests/golden/steps.json, size 110)
For an approved change:          python3 tools/freeze_golden.py --replace D1-S D3-H-1
    replaces those pieces in every golden file, with the checks and the fabric lines that change with them, and
    prints what changed.
Approved check wording:          python3 tools/freeze_golden.py --checks   (the checks of every golden file only;
    it prints each change and stops when a check starts failing or the number of checks changes, unless --force)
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
                marks=[dict(kind=m[0], pos=[r(m[1][0]), r(m[1][1])]) for m in p.marks])


def snapshot(did, sz):
    ctx = DZ.draft(did, sz)
    ps = ctx.pieces
    pls = placements(did, sz.code, ps, sz)
    lay = LY.yardage(ps, {pl.piece for pl in pls}, DZ.DESIGNS[did]["fabrics"])
    return dict(design=did, size=sz.code, pieces=[piece_snapshot(p) for p in ps],
                checks=[dict(ok=bool(ok), text=str(t)) for ok, t in CK.run(ctx)],
                warnings=[str(w) for w in check(sz)] if sz.code not in SIZES else [],
                fabrics=[dict(fabric=f, width_cm=v["width_cm"], length_cm=v["length_cm"], buy_m=v["buy_m"])
                         for f, v in lay.items()])


def cases():
    for did in DZ.DESIGNS:
        for s in SIZES:
            yield did, s, SIZES[s]
        for h, m in CUSTOM.items():
            yield did, f"custom{h}", custom_size(code=f"custom{h}", label=f"custom {h}", **m)


def replace(codes):
    """Replace the named pieces (an approved pattern change), with the checks and fabric lines that change."""
    for did, s, sz in cases():
        path = os.path.join(OUT, f"{did}_{s}.json")
        old = json.load(open(path))
        new = snapshot(did, sz)
        changed = []
        fabrics = set()
        for i, p in enumerate(old["pieces"]):
            if p["code"] in codes:
                q = next(x for x in new["pieces"] if x["code"] == p["code"])
                if q != p:
                    old["pieces"][i] = q
                    changed.append(p["code"])
                    fabrics |= {p["fabric"], q["fabric"]}     # a piece can move to another fabric
        if changed and old["checks"] != new["checks"]:
            old["checks"] = new["checks"]
            changed.append("checks")
        # fabric lines of the replaced pieces: updated, dropped when no piece uses the fabric now, or added
        new_f = {x["fabric"]: x for x in new["fabrics"]}
        kept = []
        for f in old["fabrics"]:
            if f["fabric"] not in fabrics:
                kept.append(f)
            elif f["fabric"] not in new_f:
                changed.append(f"fabric {f['fabric']} removed")
            else:
                kept.append(new_f[f["fabric"]])
                if new_f[f["fabric"]] != f:
                    changed.append(f"fabric {f['fabric']}")
        have = {f["fabric"] for f in kept}
        for name in fabrics:
            if name in new_f and name not in have:
                kept.append(new_f[name])
                changed.append(f"fabric {name} added")
        old["fabrics"] = kept
        if changed:
            json.dump(old, open(path, "w"), indent=0)
            print(f"{did}_{s}: {', '.join(changed)}")


def steps_snapshot():
    """The assembly steps of D1 to D4 at size 110, in English, grouped by title (the approved wording)."""
    from dressgen.booklet import construction
    return {did: [dict(title=t, steps=st) for t, st in construction(did)] for did in DZ.DESIGNS}


def main():
    if "--steps" in sys.argv:
        json.dump(steps_snapshot(), open(os.path.join(OUT, "steps.json"), "w"), indent=1, ensure_ascii=False)
        print("wrote tests/golden/steps.json")
        return
    if "--checks" in sys.argv:
        # wording only: a check that starts failing, or a check added or removed, is a pattern change (--force)
        force = "--force" in sys.argv
        for did, s, sz in cases():
            path = os.path.join(OUT, f"{did}_{s}.json")
            with open(path) as f:
                old = json.load(f)
            new = snapshot(did, sz)["checks"]
            if old["checks"] == new:
                continue
            same = len(old["checks"]) == len(new) and all(a["ok"] == b["ok"] or b["ok"] for a, b in zip(old["checks"], new))
            for a, b in zip(old["checks"], new):
                if a != b:
                    print(f"{did}_{s}: ok {a['ok']} -> {b['ok']}: {a['text']!r} -> {b['text']!r}")
            if not same and not force:
                sys.exit(f"{did}_{s}: a check fails now, or the number of checks changed; not written (--force)")
            old["checks"] = new
            with open(path, "w") as f:
                json.dump(old, f, indent=0)
        return
    if "--replace" in sys.argv:
        replace(set(sys.argv[sys.argv.index("--replace") + 1:]))
        return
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
    json.dump(dict(custom=CUSTOM), open(os.path.join(OUT, "meta.json"), "w"), indent=1)
    print(f"wrote {n} golden files to {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()

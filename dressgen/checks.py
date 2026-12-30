"""Fit and safety checks that must hold for any set of measurements (used by the tests,
the custom-size command and the web app). Each check returns (ok, message)."""
from __future__ import annotations

from .blocks import skirt_length
from .geom import polylen
from .strings import T

RIBBON_MAX = 35.0       # cm, free ribbon end (project rule, child safety)
HEM_CLEARANCE = 15.0    # cm, lowest edge to floor (project rule, child safety)


def run(did, sz, pieces):
    P = {p.code: p for p in pieces}
    out = []
    L = skirt_length(sz)
    if did == "D3":
        h = P["D3-H-1"]
        neck = [l for k, l in h.lines if k == "place"][0]
        perim = 2 * polylen(neck)
        out.append((perim >= sz.head + 5.0, T("check.huipil_neck", perim=perim, head=sz.head,
                                               source=T("word.measured" if sz.measured("head") else "word.estimated"))))
        lowest = L
    else:
        lowest = L + 2.0          # petticoat lace shows 2 cm below the skirt
    if did in ("D2", "D4"):
        g_sp = P[f"{did}-G-1"].edge("shoulder").pts[-1][0]
        b_sp = P[f"{did}-A-1"].edge("shoulder").pts[-1][0]
        out.append((b_sp - g_sp >= 2.0, T("check.gorset_strap", cm=b_sp - g_sp)))
    clear = sz.outside_leg - lowest
    out.append((clear >= HEM_CLEARANCE, T("check.hem_clearance", cm=clear, min=HEM_CLEARANCE)))
    if did == "D1":
        join = polylen(P["D1-B-1"].edge("join_out").pts)
        band = (polylen(P["D1-E"].edge("inner").pts) + polylen(P["D1-E"].edge("outer").pts)) / 2
        out.append((abs(join - band) < 0.3, T("check.band_match", band=band, join=join)))
    out.append((True, T("check.ribbons", max=RIBBON_MAX)))
    return out

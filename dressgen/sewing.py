"""Sewing data for a drafted design: seam joins, notch kinds and pairs, seam types per edge, and the ease table
(atelier-studio plan, sections 5.2 to 5.4).

Nothing here changes the geometry. Joins and seam types are read from the garment type of each piece
(Piece.garment) and its edge names, so every design that uses the garment functions gets them.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .garments import EASE
from .geom import point_at, polylen
from .strings import T

NOTCH_STEP = 1.0     # cm between the marks of a double or triple notch (engine convention)
KINDS = {1: "single", 2: "double", 3: "triple"}

# ---------------------------------------------------------------------------------------------- seam types
# type: (equipment that can make it, minimum seam allowance in cm or None, fallbacks in order)
# Equipment keys: machine, overlocker, coverstitch, hand. Minimum allowances are recalled home-sewing practice
# (plan section 5.3; medium confidence) and are checked only on edges that carry their own allowance.
SEAM_TYPES = {
    "fold": (None, None, []),
    "included": (None, None, []),
    "french": ({"machine", "hand"}, 1.0, []),
    "plain_overlocked": ({"overlocker"}, 0.6, ["plain_zigzag", "plain_hand"]),
    "plain_zigzag": ({"machine"}, 0.6, ["plain_hand"]),
    "plain_hand": ({"hand"}, 0.6, []),
    "plain_open_overlocked": ({"overlocker"}, 1.0, ["plain_open_pinked", "plain_hand"]),
    "plain_open_pinked": ({"machine"}, 1.0, ["plain_hand"]),
    "plain_enclosed": ({"machine", "hand"}, 0.6, []),
    "bias_bound": ({"machine", "hand"}, 0.6, []),
    "bagged": ({"machine", "hand"}, 0.6, []),
    "enclosed": ({"machine", "hand"}, 0.6, []),
    "facing_edge_overlocked": ({"overlocker"}, None, ["facing_edge_zigzag", "facing_edge_turned"]),
    "facing_edge_zigzag": ({"machine"}, None, ["facing_edge_turned"]),
    "facing_edge_turned": ({"machine", "hand"}, None, []),
    "hem_double": ({"machine", "hand"}, 1.0, []),
    "hem_rolled": ({"machine", "hand"}, 1.0, []),
    "hem_catch": ({"hand"}, 2.0, []),
    "hem_lined": ({"hand"}, 1.0, []),
    "turned_topstitched": ({"machine", "hand"}, 0.6, []),
    "gathered_overlocked": ({"overlocker"}, 1.0, ["gathered_zigzag", "plain_hand"]),
    "gathered_zigzag": ({"machine"}, 1.0, ["plain_hand"]),
    "casing": ({"machine", "hand"}, None, []),
    "scalloped": ({"machine", "hand"}, None, []),
    "lace_edge": ({"machine", "hand"}, None, []),
    "fringe": ({"hand"}, None, []),
}

DEFAULT_EQUIPMENT = {"machine": True, "overlocker": True, "coverstitch": False, "hand": True}

# (garment, piece name code or "*", edge) -> preferred seam type. The first match wins.
EDGE_TYPES = [
    ("blouse", "piece.flat_collar", "neck", "bias_bound"),
    ("blouse", "piece.flat_collar", "outer", "bagged"),
    ("blouse", "piece.flat_collar", "cb", "bagged"),
    ("blouse", "piece.sleeve_band", "*", "included"),
    ("blouse", "piece.neck_binding", "*", "included"),
    ("blouse", "piece.button_stand_interfacing", "*", "included"),
    ("blouse", "*", "neck", "bias_bound"),
    ("blouse", "*", "shoulder", "french"),
    ("blouse", "*", "side", "french"),
    ("blouse", "*", "armhole", "plain_overlocked"),
    ("blouse", "*", "cap_back", "plain_overlocked"),
    ("blouse", "*", "cap_front", "plain_overlocked"),
    ("blouse", "*", "seam_front", "french"),
    ("blouse", "*", "seam_back", "french"),
    ("blouse", "piece.puff_sleeve", "hem", "enclosed"),
    ("blouse", "piece.sleeve", "hem", "enclosed"),
    ("blouse", "*", "hem", "hem_double"),
    ("blouse", "*", "facing", "facing_edge_overlocked"),
    ("gorset", "piece.peplum_tab", "*", "included"),
    ("gorset", "*", "neck", "bagged"),
    ("gorset", "*", "armhole", "bagged"),
    ("gorset", "*", "cf", "bagged"),
    ("gorset", "*", "waist", "bagged"),
    ("gorset", "*", "shoulder", "plain_enclosed"),
    ("gorset", "*", "princess", "plain_enclosed"),
    ("gorset", "*", "side", "plain_enclosed"),
    ("huipil", "*", "hem_back", "hem_lined"),
    ("huipil", "*", "hem_front", "hem_lined"),
    ("huipil", "*", "side", "plain_enclosed"),
    ("circle_skirt", "*", "waist", "enclosed"),
    ("circle_skirt", "*", "hem", "hem_rolled"),
    ("circle_skirt", "*", "*", "plain_overlocked"),
    ("gathered_skirt", "*", "top", "enclosed"),
    ("gathered_skirt", "*", "bottom", "hem_catch"),
    ("gathered_skirt", "*", "*", "plain_open_overlocked"),
    ("gored_skirt", "*", "waist", "enclosed"),
    ("gored_skirt", "*", "hem", "gathered_overlocked"),
    ("gored_skirt", "*", "*", "plain_overlocked"),
    ("ruffle", "*", "top", "gathered_overlocked"),
    ("ruffle", "*", "bottom", "scalloped"),
    ("ruffle", "*", "*", "french"),
    ("petticoat", "*", "right", "french"),
    ("petticoat", "*", "left", "french"),
    ("petticoat", "piece.petticoat_tier", "top", None),     # decided per tier below
    ("petticoat", "*", "bottom", None),
    ("sash", "*", "left", "fringe"),
    ("sash", "*", "right", "fringe"),
    ("sash", "*", "*", "hem_double"),
    ("band", "*", "inner", "turned_topstitched"),
    ("band", "*", "outer", "turned_topstitched"),
    ("band", "*", "*", "plain_overlocked"),
    ("waistband", "*", "*", "included"),
    ("placket", "*", "*", "included"),
    ("apron", "*", "*", "included"),
]


def _tier(p):
    return p.name.values.get("n") if hasattr(p.name, "values") else None


def preferred_type(p, e) -> str:
    if e.fold:
        return "fold"
    code = getattr(p.name, "code", "")
    for g, pc, en, st in EDGE_TYPES:
        if g == p.garment and pc in ("*", code) and en in ("*", e.name):
            if st is None:      # petticoat tiers: tier 1 has the casing at the top, tier 2 the lace at the bottom
                tier = _tier(p)
                if e.name == "top":
                    return "casing" if tier == 1 else "gathered_overlocked"
                return "gathered_overlocked" if tier == 1 else "lace_edge"
            return st
    return "included" if e.sa <= 1e-9 else "plain_overlocked"


def seam_type(p, e, equipment) -> str:
    """Preferred type, or the first fallback that the user's equipment can make."""
    st = preferred_type(p, e)
    for cand in [st] + SEAM_TYPES[st][2]:
        need = SEAM_TYPES[cand][0]
        if need is None or any(equipment.get(k) for k in need):
            return cand
    return st


# ---------------------------------------------------------------------------------------------- notches
@dataclass
class NotchGroup:
    id: str
    kind: str
    pos: List[float]                 # arc-length positions of the marks from the edge start (cm)
    mate: Optional[str] = None


def notch_groups(piece_code, e) -> List[NotchGroup]:
    """Group the marks of an edge: marks NOTCH_STEP apart form one double or triple notch."""
    pos = sorted(e.notches)
    groups: List[List[float]] = []
    for d in pos:
        if groups and abs(d - groups[-1][-1] - NOTCH_STEP) < 0.05:
            groups[-1].append(d)
        else:
            groups.append([d])
    return [NotchGroup(f"{piece_code}.{e.name}.{i + 1}", KINDS.get(len(g), "multiple"), g) for i, g in enumerate(groups)]


# ---------------------------------------------------------------------------------------------- joins
@dataclass
class Join:
    kind: str                         # seam, eased, gathered, attached (no length check)
    a: List[tuple]                    # [(piece code, edge name, times)]
    b: List[tuple]
    reverse: bool = False             # edge b runs against edge a when the two are sewn


def _prefix(code):
    return code.rsplit("-", 1)[0] if re.search(r"-\d+$", code) else code


def joins(pieces) -> List[Join]:
    P = {p.code: p for p in pieces}
    out: List[Join] = []

    def has(code, edge):
        return code in P and any(e.name == edge for e in P[code].edges)

    def add(kind, a, b, rev=False):
        if all(has(c, e) for c, e, _ in a + b):
            out.append(Join(kind, a, b, rev))

    by_garment: Dict[str, List] = {}
    for p in pieces:
        by_garment.setdefault(p.garment, []).append(p)
    wb = next((p.code for p in pieces if p.garment == "waistband" and p.fabric_role == "main"), None)
    for g, ps in by_garment.items():
        prefixes = sorted({_prefix(p.code) for p in ps})
        for X in prefixes:
            if g == "blouse" and f"{X}-1" in P:
                add("seam", [(f"{X}-1", "side", 1)], [(f"{X}-2", "side", 1)])
                add("eased", [(f"{X}-1", "shoulder", 1)], [(f"{X}-2", "shoulder", 1)])
                add("gathered", [(f"{X}-3", "cap_front", 1)], [(f"{X}-1", "armhole", 1)])
                add("gathered", [(f"{X}-3", "cap_back", 1)], [(f"{X}-2", "armhole", 1)], rev=True)
                add("seam", [(f"{X}-3", "seam_front", 1)], [(f"{X}-3", "seam_back", 1)], rev=True)
                add("gathered", [(f"{X}-3", "hem", 1)], [(f"{X}-4", "top", 1)])
                add("attached", [(f"{X}-5", "top", 1)], [(f"{X}-1", "neck", 2), (f"{X}-2", "neck", 2)])
                add("attached", [(f"{X}-6", "neck", 2)], [(f"{X}-1", "neck", 2), (f"{X}-2", "neck", 2)])
            if g == "gorset" and f"{X}-1" in P:
                add("seam", [(f"{X}-1", "princess", 1)], [(f"{X}-2", "princess", 1)], rev=True)
                add("seam", [(f"{X}-3", "princess", 1)], [(f"{X}-4", "princess", 1)], rev=True)
                add("eased", [(f"{X}-1", "shoulder", 1)], [(f"{X}-3", "shoulder", 1)])
                add("seam", [(f"{X}-2", "side", 1)], [(f"{X}-4", "side", 1)])
        if g == "circle_skirt":
            qs = sorted(ps, key=lambda p: p.code)
            for i, q in enumerate(qs):
                add("seam", [(q.code, "seam_a", 1)], [(q.code, "seam_b", 1)], rev=True)
                if i + 1 < len(qs):
                    add("seam", [(q.code, "join_out", 1)], [(qs[i + 1].code, "join_in", 1)], rev=True)
            if wb:
                add("attached", [(qs[0].code, "waist", 4)], [(wb, "bottom", 1)])
        if g in ("gathered_skirt", "ruffle"):
            for p in ps:
                add("seam", [(p.code, "right", 1)], [(p.code, "left", 1)], rev=True)
                if g == "gathered_skirt" and wb:
                    add("gathered", [(p.code, "top", p.cut_rec.n)], [(wb, "bottom", 1)])
        if g == "gored_skirt":
            for p in ps:
                add("seam", [(p.code, "seam_r", 1)], [(p.code, "seam_l", 1)], rev=True)
                if wb:
                    add("attached", [(p.code, "waist", p.cut_rec.n)], [(wb, "bottom", 1)])
                for r in by_garment.get("ruffle", []):
                    add("gathered", [(r.code, "top", r.cut_rec.n)], [(p.code, "hem", p.cut_rec.n)])
        if g == "petticoat":
            t = {_tier(p): p for p in ps}
            for p in ps:
                add("seam", [(p.code, "right", 1)], [(p.code, "left", 1)], rev=True)
            if 1 in t and 2 in t:
                add("gathered", [(t[2].code, "top", t[2].cut_rec.n)], [(t[1].code, "bottom", t[1].cut_rec.n)])
        if g == "band":
            for p in ps:
                add("seam", [(p.code, "seam_a", 1)], [(p.code, "seam_b", 1)], rev=True)
    return out


SEAM_TOL = {"seam": 0.5, "eased": 0.6}     # cm; a larger difference raises a flag


def seams_and_notches(pieces):
    """Seam records, notch groups by (piece, edge), and flags."""
    P = {p.code: p for p in pieces}
    groups = {(p.code, e.name): notch_groups(p.code, e) for p in pieces for e in p.edges}
    seams, flags = [], []

    def length(side):
        return sum(polylen(P[c].edge(e).pts) * k for c, e, k in side)

    for j in joins(pieces):
        la, lb = length(j.a), length(j.b)
        rec = dict(kind=j.kind, a=[dict(piece=c, edge=e, times=k) for c, e, k in j.a],
                   b=[dict(piece=c, edge=e, times=k) for c, e, k in j.b], reverse=j.reverse,
                   length_a=la, length_b=lb, diff=la - lb)
        seams.append(rec)
        if j.kind in SEAM_TOL and abs(la - lb) > SEAM_TOL[j.kind] + 1e-9:
            flags.append(dict(severity="warning", text=T("flag.seam_length", a=f"{j.a[0][0]} {j.a[0][1]}",
                                                         b=f"{j.b[0][0]} {j.b[0][1]}", la=la, lb=lb, d=abs(la - lb))))
        if len(j.a) == 1 and len(j.b) == 1 and j.a[0][2] == 1 and j.b[0][2] == 1:
            ga = groups[(j.a[0][0], j.a[0][1])]
            gb = groups[(j.b[0][0], j.b[0][1])]
            if ga and len(ga) == len(gb):
                order = list(reversed(gb)) if j.reverse else gb
                for x, y in zip(ga, order):
                    if x.kind == y.kind:
                        x.mate, y.mate = y.id, x.id
    return seams, groups, flags


def notch_json(e, gs):
    L = polylen(e.pts)
    out = []
    for g in gs:
        marks = []
        for d in g.pos:
            q, tg = point_at(e.pts, min(max(d, 0), L))
            marks.append([q[0], q[1], tg[1], -tg[0]])
        out.append(dict(id=g.id, kind=g.kind, pos=g.pos, marks=marks, mate=g.mate))
    return out


# ---------------------------------------------------------------------------------------------- ease table
def ease_table(pieces, sz):
    by = {}
    for p in pieces:
        by.setdefault(p.garment, []).append(p)
    rows = []

    def row(garment, loc, measure, body, finished, ratio=None, **kw):
        r = dict(garment=garment, location=loc, measure=measure, body_cm=body, ease_cm=finished - body,
                 finished_cm=finished)
        if ratio is not None:
            r["ratio"] = ratio
        r.update(kw)
        rows.append(r)

    if "blouse" in by:
        row("blouse", "chest", "chest", sz.chest, sz.chest + EASE["blouse_chest"])
        P = {p.name.code: p for p in by["blouse"] if hasattr(p.name, "code")}
        f, b = P.get("piece.blouse_front"), P.get("piece.blouse_back")
        sl = P.get("piece.puff_sleeve") or P.get("piece.sleeve")
        if f and b and sl:
            ah = polylen(f.edge("armhole").pts) + polylen(b.edge("armhole").pts)
            cap = polylen(sl.edge("cap_front").pts) + polylen(sl.edge("cap_back").pts)
            row("blouse", "sleeve_cap", "armhole", ah, cap, ratio=cap / ah)
        band = P.get("piece.sleeve_band")
        if band:
            x0, _, x1, _ = band.bounds(with_sa=False)
            blen = (x1 - x0) - 2.0
            if abs(blen - sz.upper_arm - EASE["band_upper_arm"]) < 1e-6:
                row("blouse", "upper_arm", "upper_arm", sz.upper_arm, blen)
            else:
                row("blouse", "wrist", "wrist", sz.wrist, blen)
    if "gorset" in by:
        row("gorset", "chest", "chest", sz.chest, sz.chest + EASE["gorset_chest"])
        row("gorset", "waist", "waist", sz.waist, sz.waist + EASE["gorset_waist"])
    if "huipil" in by:
        h = by["huipil"][0]
        row("huipil", "chest", "chest", sz.chest, sz.chest + EASE["huipil_chest"])
        neck = [l for k, l in h.lines if k == "place"][0]
        row("huipil", "head", "head", sz.head, 2 * polylen(neck))
    if "waistband" in by:
        row("waistband", "waist", "waist", sz.waist, sz.waist + EASE["waistband_waist"])
    if "circle_skirt" in by:
        q = sorted(by["circle_skirt"], key=lambda p: p.code)[0]
        row("circle_skirt", "waist", "waist", sz.waist, 4 * polylen(q.edge("waist").pts))
    if "gathered_skirt" in by:
        p = by["gathered_skirt"][0]
        x0, _, x1, _ = p.bounds(with_sa=False)
        total = (x1 - x0 - 3.0) * p.cut_rec.n
        row("gathered_skirt", "gathers", "waist", sz.waist, total, ratio=total / (sz.waist + EASE["skirt_waist"]))
    if "gored_skirt" in by:
        p = by["gored_skirt"][0]
        x0, _, x1, _ = p.bounds(with_sa=False)
        row("gored_skirt", "waist", "waist", sz.waist, sz.waist + EASE["skirt_waist"])
    if "petticoat" in by:
        t1 = next(p for p in by["petticoat"] if _tier(p) == 1)
        x0, _, x1, _ = t1.bounds(with_sa=False)
        w1 = (x1 - x0 - 3.0) * t1.cut_rec.n
        row("petticoat", "hip", "hip", sz.hip, w1, ratio=w1 / (sz.hip + EASE["petticoat_hip"]))
    for r in rows:
        r["garment_text"] = T(f"garment.{r['garment']}")
        r["location_text"] = T(f"ease.{r['location']}")
    return rows


def seam_check_flags(pieces, types):
    """Flag an edge whose allowance is smaller than its seam type needs."""
    flags = []
    for p in pieces:
        for e in p.edges:
            st = types[(p.code, e.name)]
            mn = SEAM_TYPES[st][1]
            if mn and e.sa > 1e-9 and e.sa + 1e-9 < mn:
                flags.append(dict(severity="warning", text=T("flag.seam_allowance", edge=T(f"edge.{e.name}"), piece=p.code,
                                                             sa=e.sa, min=mn, seam=T(f"seam.{st}.name"))))
    return flags

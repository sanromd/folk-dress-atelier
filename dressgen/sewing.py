"""Sewing data for a drafted design: seam lengths of the joins, notch kinds and pairs, seam types per edge, and the
ease table (atelier-studio plan, sections 5.2 to 5.4).

Nothing here changes the geometry. The components declare the joins and the ease rows while they draft; a seam type
comes from the component (Edge.seam) or else from the garment type of the piece and its edge name (EDGE_TYPES).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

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
    "flat_felled": ({"machine"}, 1.5, ["french"]),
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

# Default seam allowance of each seam type (cm), used when the spec chooses a seam type for a joint
# (plan section 5.3; recalled home-sewing practice, medium confidence). None: the component's allowance stays.
DEFAULT_SA = {"french": 1.0, "flat_felled": 1.5, "plain_overlocked": 1.0, "plain_zigzag": 1.0, "plain_hand": 1.0,
              "plain_open_overlocked": 1.5, "plain_open_pinked": 1.5, "plain_enclosed": 1.0, "bias_bound": 0.6,
              "bagged": 0.6, "enclosed": 1.0, "hem_double": 2.0, "hem_rolled": 1.0, "hem_catch": 4.0, "hem_lined": 2.5,
              "turned_topstitched": 1.0, "gathered_overlocked": 1.0, "gathered_zigzag": 1.0}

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
    ("band", "*", "*", "plain_open_overlocked"),     # quarter seams, pressed open under the turned edges
    ("waistband", "*", "*", "included"),
    ("placket", "*", "*", "included"),
    ("apron", "*", "*", "included"),
]


def _tier(p):
    return p.name.values.get("n") if hasattr(p.name, "values") else None


def preferred_type(p, e) -> str:
    if e.fold:
        return "fold"
    if getattr(e, "seam", None):
        return e.seam
    code = getattr(p.name, "code", "")
    garments = (p.garment, "blouse") if p.garment == "dress" else (p.garment,)    # a dress bodice sews like a blouse
    for g, pc, en, st in EDGE_TYPES:
        if g in garments and pc in ("*", code) and en in ("*", e.name):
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
    outside_b: float = 0.0            # cm of side b that the seam does not cover (the back button facings beyond the
                                      # CB lines, under a collar that ends at CB)
    outside_a: float = 0.0            # cm of side a that is not sewn to side b (the end allowances of a frill strip)


SEAM_TOL = {"seam": 0.5, "eased": 0.6}     # cm; a larger difference raises a flag


def seams_and_notches(pieces, joins):
    """Seam records, notch groups by (piece, edge), and flags. `joins` come from the components (spec.draft)."""
    P = {p.code: p for p in pieces}
    groups = {(p.code, e.name): notch_groups(p.code, e) for p in pieces for e in p.edges}
    seams, flags = [], []

    def length(side):
        return sum(polylen(P[c].edge(e).pts) * k for c, e, k in side)

    for j in joins:
        la, lb = length(j.a) - j.outside_a, length(j.b) - j.outside_b
        rec = dict(kind=j.kind, a=[dict(piece=c, edge=e, times=k) for c, e, k in j.a],
                   b=[dict(piece=c, edge=e, times=k) for c, e, k in j.b], reverse=j.reverse,
                   length_a=la, length_b=lb, diff=la - lb, outside_b=j.outside_b,
                   outside_a=j.outside_a)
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
def ease_rows(ctx):
    """Ease rows of the components (body, ease, finished), with their texts."""
    rows = []
    for r in ctx.ease:
        r = dict(r)
        r["garment_text"] = T(f"garment.{r['garment']}")
        r["location_text"] = T(f"ease.{r['location']}")
        rows.append(r)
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

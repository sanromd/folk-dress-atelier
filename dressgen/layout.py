"""Cutting-layout estimate (fabric length per fabric), shared by the build and the web app.

Pieces are turned so their grain runs along the selvedge, bias strips are turned 45°, cut-on-fold
pieces are opened out, and embroidered pieces get a 5 cm frame margin (they are embroidered on an
uncut rectangle). Shelf packing gives an upper-bound estimate (computed, not cut).
"""
from __future__ import annotations

import math
import re
from collections import defaultdict

from shapely.affinity import rotate as srot, scale as sscale, translate as stranslate
from shapely.geometry import Polygon
from shapely.ops import unary_union


def copies(p) -> int:
    """Shell-fabric copies of a piece (its cut record)."""
    return p.cut_rec.n


def lining_copies(p) -> int:
    return p.cut_rec.lining


def unfold(p):
    poly = Polygon(p.cut_outline()).buffer(0)
    fold = [e for e in p.edges if e.fold]
    if fold and all(abs(x) < 1e-6 for x, _ in fold[0].pts):
        poly = unary_union([poly, sscale(poly, -1, 1, origin=(0, 0))])
    return poly


def on_grain(p, poly):
    """Rotate a piece so its grain line runs along the fabric length (selvedge = y axis)."""
    if p.grain:
        (x0, y0), (x1, y1) = p.grain
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
        poly = srot(poly, 90.0 - ang, origin="centroid")
    if p.cut_rec.bias:
        poly = srot(poly, 45.0, origin="centroid")
    return poly


def lining_fabric(design_fabrics, shell: str) -> str:
    for fab, use in design_fabrics:
        if "lining" in use.lower() and any(w in use.lower() for w in ("gorset", "huipil")):
            if ("gorset" in use.lower() and "velvet" in shell) or "huipil" in use.lower():
                return fab.lower()
    return shell        # e.g. the collar: lined with its own fabric


def groups(pieces, embroidered_codes, design_fabrics=(), interfacing_fabric=None):
    """{fabric: [polygons]} for one design and size. Interfacing layers of a cut record go to
    `interfacing_fabric` (the fabric of the design's interfacing pieces)."""
    out = defaultdict(list)
    for p in pieces:
        poly = on_grain(p, unfold(p))
        if p.code in embroidered_codes:
            poly = poly.envelope.buffer(5.0, join_style=2)
        out[p.fabric] += [poly] * copies(p)
        nl = lining_copies(p)
        if nl:
            lp = on_grain(p, unfold(p))
            out[lining_fabric(design_fabrics, p.fabric)] += [lp] * nl
        ni = p.cut_rec.interfacing
        if ni and interfacing_fabric:
            out[interfacing_fabric] += [on_grain(p, unfold(p))] * ni
    return out


def pack(polys, width):
    """Shelf pack along the fabric length. Returns (placed polygons, length cm)."""
    items = sorted(polys, key=lambda q: -(q.bounds[3] - q.bounds[1]))
    x = y = sh = 0.0
    placed = []
    for q in items:
        x0, y0, x1, y1 = q.bounds
        w, h = x1 - x0, y1 - y0
        if x + w > width - 1:
            x, y, sh = 0.0, y + sh + 1.0, 0.0
        placed.append(stranslate(q, x - x0 + 0.5, y - y0 + 0.5))
        x += w + 1.0
        sh = max(sh, h)
    return placed, y + sh + 1.0


def fabric_width(fab: str) -> float:
    """Width guessed from the fabric name when the user gives none (cm)."""
    return 150.0 if any(k in fab for k in ("linen", "wool")) else 140.0


CONTINGENCY = 0.10   # added to the layout length before rounding the buy length up to 0.1 m
GAP = 1.0            # layout margin between pieces (cm)
FRAME = 5.0          # cutting allowance round a piece that is embroidered before it is cut (cm)


def yardage(pieces, embroidered_codes, design_fabrics=(), fabrics=None, default_width=None):
    """{fabric: dict(width_cm, width_source, shrinkage_pct, length_cm, buy_m, placed)}

    fabrics: {fabric name: {"width_cm": float, "shrinkage_pct": float}} from the user. A fabric that is not
    pre-washed shrinks after it is cut: the layout uses the width after shrinkage, and the buy length is
    divided by (1 - shrinkage) so the cut length is still there after washing.
    default_width: width for every fabric the user did not give (cm); None = guess from the name."""
    fabrics = fabrics or {}
    inter = next((p.fabric for p in pieces if p.fabric_role == "interfacing"), None)
    res = {}
    for fab, polys in groups(pieces, embroidered_codes, design_fabrics, inter).items():
        given = fabrics.get(fab, {})
        if given.get("width_cm"):
            width, src = float(given["width_cm"]), "user"
        elif default_width:
            width, src = float(default_width), "user"
        else:
            width, src = fabric_width(fab), "guess"
        shrink = float(given.get("shrinkage_pct") or 0.0)
        placed, length = pack(polys, width * (1 - shrink / 100.0))
        buy = length * (1 + CONTINGENCY) / (1 - shrink / 100.0)
        res[fab] = dict(width_cm=width, width_source=src, shrinkage_pct=shrink, length_cm=round(length, 0),
                        buy_m=round(math.ceil(buy / 10) / 10, 1), placed=placed)
    return res

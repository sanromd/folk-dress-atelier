"""Live flat: a front or back technical flat of any spec, drawn from the drafted pieces (atelier-studio plan, phase 2).

The booklet flats of D1 to D4 (flats.py) are drawn by hand rules per design. This flat is generic: the bodice,
vest and huipil fronts are their own front pieces mirrored at CF; sleeves, collars, skirts, and ruffles are drawn
from their drafted sizes (sleeve length and hem width, collar shape, skirt length and fullness). Skirt fullness in a
front view is a drawing rule, not a measurement: the hem is drawn wider for more fullness (inferred factors below).

The back view (view="back") is drawn the same way from the back pieces, as sewn and worn: the back bodice without
its button extension, the closure at the centre back (buttons from the buttonhole marks, or the zip or placket
line), the back neck, the vest and huipil backs, and a sash knotted at the back with its free ends. Seen from the
back, the wearer's right is on the right of the drawing, so the drawing is not mirrored.

Output (cm, x from CF (CB in the back view) to the right, y down from the neck-point level): {"view": "front", "bounds": [x0, y0, x1, y1],
"shapes": [{"garment", "part", "kind", "pts", "closed"}]}. kind: body (filled with the garment's fabric), lace,
seam, gather, fold, button, hook, dot (padded embroidered dot), edge. The app colours a body by the garment's fabric (or the project palette).
"""
from __future__ import annotations

import math

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from .geom import bezier, polylen

ARM = math.radians(22.0)          # sleeve angle from the vertical in the flat (drawing convention)
FULLNESS = {"circle": 0.62, "gathered": 0.22, "gored": 0.16, "a_line": 0.12, "tiered": 0.10, "petticoat": 0.25}


def _r(v):
    return round(float(v), 2)


def _pts(pts):
    return [[_r(x), _r(y)] for x, y in pts]


def _mirror_full(half):
    """A half outline with x >= 0 (CF at x = 0) as the full outline."""
    pg = Polygon(half).buffer(0)
    full = unary_union([pg, Polygon([(-x, y) for x, y in pg.exterior.coords])]).buffer(0.01).buffer(-0.01)
    g = max(getattr(full, "geoms", [full]), key=lambda q: q.area)
    return list(g.exterior.coords)


def _both(pts):
    return [pts, [(-x, y) for x, y in pts]]


class _Flat:
    def __init__(self):
        self.shapes = []

    def add(self, garment, part, kind, pts, closed=False):
        if len(pts) >= 2:
            self.shapes.append(dict(garment=garment, part=part, kind=kind, pts=_pts(pts), closed=closed))

    def both(self, garment, part, kind, pts, closed=False):
        for q in _both(pts):
            self.add(garment, part, kind, q, closed)


def flat(ctx, view="front") -> dict:
    F = _Flat()
    sz = ctx.sz
    back = view == "back"
    waist_y = 1.6 + sz.back_waist          # natural waist level (blocks.bodice)
    order = sorted(ctx.garments.values(), key=lambda g: {"petticoat": 0, "blouse": 1, "dress": 1, "skirt": 2,
                                                          "sash": 3, "band": 3, "vest": 4, "overblouse": 4}[g.kind])
    skirt_hem = {}
    knots = []               # sashes tied at the back: the knot and free ends lie over everything else
    for g in order:
        if g.kind in ("blouse", "dress"):
            _top(F, ctx, g, waist_y, skirt_hem, back)
        elif g.kind == "skirt":
            _skirt(F, ctx, g, waist_y, g.state.get("skirt", {}), half_top=(sz.waist + 2.0) / 4.0, top_y=waist_y,
                   band=3.0, skirt_hem=skirt_hem)
            if back:
                _skirt_opening(F, ctx, g, waist_y)
        elif g.kind == "petticoat":
            L = g.finished_length
            hw0 = (sz.hip + 4.0) / 4.0
            hw1 = hw0 + L * FULLNESS["petticoat"]
            lace = g.comps["skirt"][1]["lace"]
            y1 = waist_y + L
            F.add(g.code, "lace", "lace", [(-hw1, y1 - lace), (hw1, y1 - lace), (hw1 * 1.01, y1), (-hw1 * 1.01, y1)], True)
        elif g.kind == "vest":
            _vest_back(F, g) if back else _vest(F, g)
        elif g.kind == "overblouse":
            _huipil(F, g, back)
        elif g.kind == "sash":
            hw = (sz.waist + 2.0) / 4.0 + 0.6
            F.add(g.code, "sash", "body", [(-hw, waist_y - 1.5), (hw, waist_y - 1.5), (hw, waist_y + 2.5), (-hw, waist_y + 2.5)], True)
            if back:
                knots.append(g)
        elif g.kind == "band":
            og = ctx.garments[g.comps["band"][1]["over"]]
            q = og.pieces[0]
            rin = math.hypot(*q.edge("join_in").pts[0]) if any(e.name == "join_in" for e in q.edges) else None
            r_join = math.hypot(*q.edge("join_out").pts[0])
            rw = math.hypot(*q.edge("waist").pts[0])
            depth = r_join - rw
            y = waist_y + 3.0 + depth
            hem = skirt_hem.get(og.code)
            if hem:
                hw0, hw1, L = hem
                hw = hw0 + (hw1 - hw0) * depth / L
                w = g.comps["band"][1]["width"]
                F.add(g.code, "band", "body", [(-hw, y - w / 2), (hw, y - w / 2), (hw * 1.02, y + w / 2), (-hw * 1.02, y + w / 2)], True)
    for g in knots:
        _sash_knot(F, ctx, g, waist_y)
    # the petticoat lace lies under the skirt: never wider than the widest skirt hem over it
    if skirt_hem:
        cap = max(h[1] for h in skirt_hem.values())
        for sh in F.shapes:
            if sh["part"] == "lace" and sh["kind"] == "lace":
                k = min(1.0, cap / max(abs(x) for x, _ in sh["pts"]))
                sh["pts"] = [[_r(x * k), y] for x, y in sh["pts"]]
    xs = [p[0] for s in F.shapes for p in s["pts"]]
    ys = [p[1] for s in F.shapes for p in s["pts"]]
    b = [_r(min(xs)), _r(min(ys)), _r(max(xs)), _r(max(ys))] if xs else [0, 0, 0, 0]
    fabrics = {g.code: g.fabric for g in ctx.garments.values()}
    for g in ctx.garments.values():
        for slot in ("waist", "closure", "hem"):
            c = g.comps.get(slot)
            if c and c[1].get("fabric") and c[1].get("code"):
                fabrics[c[1]["code"]] = c[1]["fabric"]
    return dict(view="back" if back else "front", bounds=b, shapes=F.shapes, fabrics=fabrics)


def _top(F, ctx, g, waist_y, skirt_hem, back=False):
    start = len(F.shapes)
    st = g.state
    fr = st["fr"]
    front = g.pieces[0]
    code = g.code
    # sleeves first, so the bodice covers their cap
    _sleeve(F, ctx, g)
    if back:
        front = next(p for p in g.pieces if p.code == f"{g.prefix}-2")      # the back bodice (same frame)
        half = Polygon(front.outline()).buffer(0).intersection(box(0.0, -200, 200, 200))   # without the extension
        body = _mirror_full(list(max(getattr(half, "geoms", [half]), key=lambda q: q.area).exterior.coords))
    else:
        body = _mirror_full(front.outline())
    if g.kind == "blouse" and any(o.kind == "skirt" for o in ctx.garments.values()):
        tucked = Polygon(body).intersection(box(-200, -50, 200, waist_y))   # tucked into the skirt
        body = list(max(getattr(tucked, "geoms", [tucked]), key=lambda q: q.area).exterior.coords)
    F.add(code, "bodice", "body", body, True)
    F.both(code, "bodice", "seam", fr.shoulder if not back else front.edge("shoulder").pts)
    if back:
        _back_closure(F, g, front)
    elif st["neck"]["shape"] == "keyhole":
        cny = fr.pts["CN"][1]
        F.add(code, "keyhole", "edge", [(0.0, cny), (0.0, cny + st["neck"]["slit"])])
        F.add(code, "keyhole", "button", [(0.0, cny + 0.4), (0.0, cny + 0.4)])
    if st.get("style") == "blouse" and not back:
        F.add(code, "waist", "fold", [(-fr.pts["SW"][0], fr.pts["CW"][1]), (fr.pts["SW"][0], fr.pts["CW"][1])])
    # collar
    col = g.comps.get("collar")
    if col and col[0].type == "flat":
        pc = next(p for p in g.pieces if p.code.endswith("-6"))
        cpoly = Polygon(pc.outline()).buffer(0).intersection(Polygon(front.outline()).buffer(0.3))
        for q in getattr(cpoly, "geoms", [cpoly]):
            if q.geom_type == "Polygon" and q.area > 0.5:
                F.both(code, "collar", "body", list(q.exterior.coords), True)
    elif col and col[0].type == "frill" and not back:
        depth = col[1]["depth"]
        neck = list(fr.neck)
        body = Polygon(front.outline()).buffer(0)
        (x0, y0), (x1, y1) = neck[0], neck[1]
        L0 = math.hypot(x1 - x0, y1 - y0) or 1.0
        left = (x0 - (y1 - y0) / L0 * 0.5, y0 + (x1 - x0) / L0 * 0.5)     # shapely: a positive offset is on the left
        sign = 1.0 if body.buffer(0.01).contains(Point(left)) else -1.0
        off = LineString(neck).offset_curve(sign * depth, join_style="round")
        if off.geom_type == "MultiLineString":
            off = max(off.geoms, key=lambda g: g.length)
        oc = list(off.coords)
        if math.hypot(oc[0][0] - neck[0][0], oc[0][1] - neck[0][1]) > math.hypot(oc[-1][0] - neck[0][0], oc[-1][1] - neck[0][1]):
            oc.reverse()
        outer = [(max(x, 0.0), y + 0.35 * math.sin(i * 1.7)) for i, (x, y) in enumerate(oc)]
        F.both(code, "collar", "lace", neck + list(reversed(outer)), True)
    if g.kind != "dress":
        return
    # waist treatment, skirt, hem
    j = st["join"]
    low = front.edge(st["low_name"]).pts
    top_y = max(y for _, y in low)
    hw = max(x for x, _ in low)
    w = st.get("waist", {})
    band = w["width"] if w.get("type") == "waistband" else 0.0
    sk = st.get("skirt", {})
    L = _length(ctx, g)
    under = _Flat()          # the skirt and the waist band go under the bodice
    if band:
        under.add(code, "waist", "body", [(-hw, top_y - 0.6), (hw, top_y - 0.6), (hw, top_y + band), (-hw, top_y + band)], True)
    _skirt(under, ctx, g, waist_y, sk, half_top=hw, top_y=top_y + band, band=0.0, skirt_hem=skirt_hem,
           length=L - j["level"])
    F.shapes[start:start] = under.shapes
    if w.get("type") == "elastic":
        F.add(code, "waist", "gather", [(-hw, top_y + 0.6), (hw, top_y + 0.6)])
    for t in ctx.ties:
        if t["piece"].startswith(g.prefix):
            F.add(code, "sash", "body", [(hw - 0.5, top_y - 1.5), (hw + 0.6, top_y - 1.5), (hw + 0.6, top_y + 1.5), (hw - 0.5, top_y + 1.5)], True)


def _length(ctx, g):
    from .blocks import skirt_length
    return skirt_length(ctx.sz, g.comps["skirt"][1].get("length", "midi"))


def _sleeve(F, ctx, g):
    st = g.state
    sl = st.get("sleeve")
    fr = st["fr"]
    SP, UA = fr.pts["SP"], fr.pts["UA"]
    code = g.code
    if not sl:
        return
    style = sl["style"]
    d = (math.sin(ARM), math.cos(ARM))
    n = (d[1], -d[0])          # outward normal of the sleeve axis
    if style == "flutter":
        depth = g.comps["sleeve"][1]["depth"]
        top = bezier(SP, (SP[0] + 1.5, SP[1] - 0.5), (SP[0] + depth * 0.9, SP[1] + 2.0), (SP[0] + depth * 0.8, SP[1] + depth), 12)
        inner = (SP[0] - 0.4 + (UA[0] - SP[0]) * 0.55, SP[1] + (UA[1] - SP[1]) * 0.55)
        hem = []
        for i in range(13):
            t = i / 12
            x = top[-1][0] + (inner[0] - top[-1][0]) * t
            y = top[-1][1] + (inner[1] - top[-1][1]) * t + 0.6 * math.sin(t * math.pi * 3)
            hem.append((x, y))
        arm = [q for q in reversed(fr.armhole)]
        k = max(1, int(len(arm) * 0.45))
        F.both(code, "sleeve", "body", top + hem + arm[k:], True)
        return
    slv = next(p for p in g.pieces if p.code.endswith("-3"))
    x0, y0, x1, y1 = slv.bounds(with_sa=False)
    L = (y1 - y0) - (UA[1] - SP[1]) * 0.35
    top_w = math.hypot(UA[0] - SP[0], UA[1] - SP[1])
    band = next((p for p in g.pieces if p.code.endswith("-4") and "band" in str(getattr(p.name, "code", "")) or
                 p.code.endswith("-4") and "cuff" in str(getattr(p.name, "code", ""))), None)
    if band is not None:
        bx0, by0, bx1, by1 = band.bounds(with_sa=False)
        hem_w = (bx1 - bx0 - 2.0) / 2.0
        band_h = (by1 - by0 - 2.0) / 2.0
    else:
        hem_w, band_h = (x1 - x0) / 2.0 * (0.92 if style == "cap" else 1.0), 0.0
    if style == "cap":
        L = max(L * 0.55, 3.0)
    a = SP
    b = (UA[0] - 0.2, UA[1])
    a2 = (a[0] + d[0] * L, a[1] + d[1] * L)
    b2 = (a2[0] - n[0] * hem_w, a2[1] - n[1] * hem_w)
    if sl.get("gathered"):
        bulge = 1.6
        outer = bezier(a, (a[0] + n[0] * bulge + d[0] * L * 0.2, a[1] + n[1] * bulge + d[1] * L * 0.2),
                       (a2[0] + n[0] * bulge, a2[1] + n[1] * bulge - L * 0.15), a2, 14)
        innr = bezier(b2, (b2[0] - n[0] * 0.8, b2[1] - n[1] * 0.8 - L * 0.1), (b[0] - 0.6, b[1] + 1.0), b, 10)
    else:
        outer, innr = [a, a2], [b2, b]
    hem = [a2, b2]
    arm = [q for q in reversed(fr.armhole)]        # underarm -> shoulder point, along the bodice armhole
    F.both(code, "sleeve", "body", outer + hem[1:] + innr[1:] + arm[1:], True)
    if band_h:
        c2 = (a2[0] + d[0] * band_h, a2[1] + d[1] * band_h)
        c3 = (b2[0] + d[0] * band_h, b2[1] + d[1] * band_h)
        F.both(code, "band", "body", [a2, c2, c3, b2], True)
        for i in range(1, 6):
            t = i / 6
            p = (a2[0] + (b2[0] - a2[0]) * t, a2[1] + (b2[1] - a2[1]) * t)
            F.both(code, "sleeve", "gather", [p, (p[0] - d[0] * 0.9, p[1] - d[1] * 0.9)])
    if sl.get("gathered"):
        for i in range(1, 5):
            t = i / 5
            p = (a[0] + (b[0] - a[0]) * t * 0.6 + n[0] * 0.3, a[1] + (b[1] - a[1]) * t * 0.6)
            F.both(code, "sleeve", "gather", [p, (p[0] + d[0] * 0.8, p[1] + d[1] * 0.8)])


def _skirt(F, ctx, g, waist_y, sk, half_top, top_y, band, skirt_hem, length=None):
    code = g.code
    typ = sk.get("type", "gathered")
    if length is None:
        length = g.finished_length
    k = FULLNESS.get(typ, 0.2)
    if typ == "circle":
        frac = g.comps["skirt"][1].get("fraction", 1.0)
        k *= frac
    elif typ == "gathered":
        k = 0.12 + 0.08 * (sk.get("ratio", 2.0) - 1.0)
    hem_y = waist_y + length if g.kind == "skirt" else top_y + length
    top = top_y
    hw1 = half_top + (hem_y - top) * k
    dip = (hem_y - top) * k * 0.12
    hem = bezier((hw1, hem_y), (hw1 * 0.5, hem_y + dip), (-hw1 * 0.5, hem_y + dip), (-hw1, hem_y), 16)
    body = [(-half_top, top), (half_top, top)] + hem
    rf = g.comps.get("hem")
    if rf and rf[0].type == "ruffle":
        hol = g.state["ruffle_depth"]
        yr = hem_y - hol
        hwr = half_top + (yr - top) * k
        body = [(-half_top, top), (half_top, top), (hwr, yr), (-hwr, yr)]
        F.add(code, "skirt", "body", body, True)
        wav = [(hwr * (1 - 2 * i / 30) * 1.02 + 0.0, yr + 0.0) for i in range(31)]
        bot = [((hw1 + 2.0) * (1 - 2 * i / 30), hem_y + 0.5 * math.sin(i * 1.3)) for i in range(31)]
        F.add(code, "ruffle", "lace" if rf[1].get("edge") == "scalloped" else "body", wav + list(reversed(bot)), True)
        for i in range(1, 10):
            x = hwr * (1 - 2 * i / 10)
            F.add(code, "ruffle", "gather", [(x, yr + 0.2), (x * 1.04, yr + 1.2)])
    else:
        F.add(code, "skirt", "body", body, True)
    if band:
        F.add(code, "waistband", "body", [(-half_top, top_y - band), (half_top, top_y - band), (half_top, top_y), (-half_top, top_y)], True)
    if typ in ("gathered", "tiered", "petticoat"):
        for i in range(1, 12):
            x = half_top * (1 - 2 * i / 12)
            F.add(code, "skirt", "gather", [(x, top + 0.3), (x * 1.05, top + 1.6)])
    if typ == "tiered":
        n = int(g.comps["skirt"][1].get("tiers", 3))
        fr_ = [0.28, 0.33, 0.39] if n == 3 else [0.45, 0.55]
        y = top
        for f in fr_[:-1]:
            y += (hem_y - top) * f
            hw = half_top + (y - top) * k
            F.add(code, "skirt", "seam", [(-hw, y), (hw, y)])
    if typ in ("circle", "gored", "a_line"):
        folds = 6 if typ == "circle" else (int(g.comps["skirt"][1].get("gores", 4)) // 2 if typ == "gored" else 2)
        for i in range(1, folds):
            t = i / folds
            xt = -half_top + 2 * half_top * t
            xb = -hw1 + 2 * hw1 * t
            F.add(code, "skirt", "fold" if typ == "circle" else "seam", [(xt * 0.9, top + 2.0), (xb, hem_y - 0.5)])
    skirt_hem[code] = (half_top, hw1, hem_y - top)


def _sewn(a, b):
    """Two panels joined at a princess seam, as sewn: the union with the waist-suppression wedge between them closed
    (a wedge narrower than 1.4 cm; the seam takes it in)."""
    body = unary_union([Polygon(a.outline()).buffer(0), Polygon(b.outline()).buffer(0)])
    body = body.buffer(0.7, join_style=2).buffer(-0.7, join_style=2)
    return max(getattr(body, "geoms", [body]), key=lambda q: q.area)


def _vest(F, g):
    fr, side = g.pieces[0], g.pieces[1]
    poly = _sewn(fr, side)
    F.both(g.code, "vest", "body", list(poly.exterior.coords), True)
    F.both(g.code, "vest", "seam", fr.edge("princess").pts)
    for m in fr.marks:
        k, (x, y) = m[0], m[1]
        if k in ("hook", "button", "dot"):      # hooks at CF; decorative buttons or padded dots (D4 trim)
            F.both(g.code, "vest", k, [(x, y), (x, y)])
    tabs = next((p for p in g.pieces if p.code.endswith("-5")), None)
    if tabs:
        yw = max(y for _, y in fr.edge("waist").pts)
        xmax = max(x for x, _ in side.edge("waist").pts)
        s = 2.5
        x = 0.0
        while x < xmax:
            F.both(g.code, "peplum", "body", [(x, yw), (x + s * 2, yw), (x + s, yw + s * 1.2)], True)
            x += s


def _huipil(F, g, back=False):
    h = g.pieces[0]
    hw = max(x for x, _ in h.outline())
    Lf = max(y for _, y in h.outline())
    if back:                     # the back half of the piece lies at negative y (fold at the shoulders)
        Lf = -min(y for _, y in h.outline())
    neck = [l for k, l in h.lines if k == "place"][0]
    nw = max(x for x, _ in neck)
    df = max(y for _, y in neck) if not back else -min(y for _, y in neck)
    body = [(0.0, df), (nw, df), (nw, 0.0), (hw, 0.0), (hw, Lf), (0.0, Lf)]
    F.add(g.code, "huipil", "body", _mirror_full(body), True)
    F.both(g.code, "huipil", "edge", [(0.0, df), (nw, df), (nw, 0.0)])


def _back_closure(F, g, bk):
    """The centre-back closure of a blouse or dress, as sewn: buttons at the buttonhole marks, or the zip line."""
    cb = g.state.get("cb") or {}
    y0 = min(y for _, y in bk.edge("neck").pts)
    y1 = max(y for x, y in bk.outline() if x >= 0)
    holes = [m[1][1] for m in bk.marks if m[0] == "buttonhole"]
    if cb.get("mode") == "buttons" or holes:
        F.add(g.code, "closure", "edge", [(0.0, y0), (0.0, y1)])
        for y in holes:
            F.add(g.code, "closure", "button", [(0.0, y), (0.0, y)])
    elif cb.get("mode") == "zip":
        F.add(g.code, "closure", "seam", [(0.0, y0), (0.0, y1)])
    else:
        F.add(g.code, "closure", "seam", [(0.0, y0), (0.0, y1)])


def _skirt_opening(F, ctx, g, waist_y):
    """A separate skirt from the back: the placket opening at the centre back and the waistband button."""
    c, v = g.comps.get("closure", (None, {}))
    if c is None:
        return
    opening = float(v.get("opening") or 12.0)
    F.add(g.code, "closure", "edge", [(0.0, waist_y), (0.0, waist_y + opening)])
    F.add(g.code, "closure", "button", [(0.0, waist_y - 1.5), (0.0, waist_y - 1.5)])


def _vest_back(F, g):
    bk = next(p for p in g.pieces if p.code == f"{g.prefix}-3")
    side = next(p for p in g.pieces if p.code == f"{g.prefix}-4")
    poly = _sewn(bk, side)
    F.add(g.code, "vest", "body", _mirror_full(list(poly.exterior.coords)), True)
    F.both(g.code, "vest", "seam", bk.edge("princess").pts)
    tabs = next((p for p in g.pieces if p.code.endswith("-5")), None)
    if tabs:
        yw = max(y for _, y in bk.edge("waist").pts)
        xmax = max(x for x, _ in side.edge("waist").pts)
        s = 2.5
        x = 0.0
        while x < xmax:
            F.both(g.code, "peplum", "body", [(x, yw), (x + s * 2, yw), (x + s, yw + s * 1.2)], True)
            x += s


def _sash_knot(F, ctx, g, waist_y):
    """A sash tied at the centre back: the knot and two free ends of the drafted free length."""
    free = max((t["free"] for t in ctx.ties if t["piece"].startswith(g.prefix)), default=20.0)
    F.add(g.code, "knot", "body", [(-2.5, waist_y - 2.5), (2.5, waist_y - 2.5), (2.5, waist_y + 3.0), (-2.5, waist_y + 3.0)], True)
    for sgn in (-1.0, 1.0):
        top = waist_y + 2.5
        F.add(g.code, "tail", "body", [(sgn * 1.0, top), (sgn * 4.0, top), (sgn * 5.5, top + free), (sgn * 2.0, top + free)], True)

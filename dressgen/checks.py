"""Fit and safety checks for a drafted outfit (components.Ctx), and the seam checks of plan section 8.2.

`run()` gives the fit and safety checks as (ok, text): head through a pulled-on neck opening, vest straps inside
the blouse shoulder, hem clearance, curved bands that match their join, and the free ends of ties and sashes.
`seam_checks()` compares the edges that components join: collar against neckline, sleeve cap against armhole, skirt
waist against bodice waist or waistband, and the openings that must pass over the head and the shoulders.
"""
from __future__ import annotations

from .components import HEAD_CLEARANCE, PULL_ON_EASE, TIE_MAX
from .garments import EASE
from .geom import polylen
from .strings import T

RIBBON_MAX = TIE_MAX     # cm, free ribbon or tie end (project rule, child safety)
HEM_CLEARANCE = 15.0     # cm, lowest edge to floor (project rule, child safety)

# Sleeve cap length over the armhole, per sleeve type (inferred ranges; plan 8.2). Set-in sleeves need 0.5 to 2 cm
# of ease on a child's armhole; puff caps are gathered.
CAP_RATIO = {"puff_short": (1.3, 2.2), "puff_34": (1.3, 2.2), "long_cuff": (1.0, 1.08), "cap": (1.0, 1.08)}
COLLAR_TOL = 0.3         # cm, collar neck edge against the neckline (plan 8.2, inferred)
WAIST_TOL = 0.6          # cm, eased waist seams (same as sewing.SEAM_TOL["eased"])
CIRCLE_EASE = (0.5, 2.5)  # cm the bias waist of a circle skirt may be eased in (inferred)


def run(ctx):
    """Fit and safety checks: [(ok, text)] in a fixed order."""
    sz = ctx.sz
    out = list(ctx.checks)
    # vest straps inside the shoulder of the blouse or dress under it, so the sleeve shows
    tops = [g for g in ctx.garments.values() if g.kind in ("blouse", "dress") and g.state.get("sleeve")]
    for v in (g for g in ctx.garments.values() if g.kind == "vest"):
        for t in tops:
            g_sp = v.pieces[0].edge("shoulder").pts[-1][0]
            b_sp = t.pieces[0].edge("shoulder").pts[-1][0]
            out.append((1, b_sp - g_sp >= 2.0, T("check.gorset_strap", cm=b_sp - g_sp)))
    lowest = max((g.finished_length for g in ctx.garments.values() if g.finished_length is not None), default=None)
    if lowest is not None:
        clear = sz.outside_leg - lowest
        out.append((2, clear >= HEM_CLEARANCE, T("check.hem_clearance", cm=clear, min=HEM_CLEARANCE)))
    out.append((4, all(t["free"] <= RIBBON_MAX + 1e-9 for t in ctx.ties), T("check.ribbons", max=RIBBON_MAX)))
    from .notions import checks as notion_checks
    out += [(5, ok, t) for ok, t in notion_checks(ctx.spec.get("notions"), sz, ctx)]
    out.sort(key=lambda c: c[0])
    return [(ok, t) for _, ok, t in out]


def _skirt_waistband(g, sz):
    """A separate skirt against its waistband (the band length without the underlap): gathers at least 1.3 : 1, a
    circle skirt CIRCLE_EASE shorter (its bias waist is eased out to the band), other skirts within WAIST_TOL."""
    sk = g.state.get("skirt") or {}
    top = sk.get("waist_len")
    if not g.state.get("waistband") or top is None:
        return []
    band = sz.waist + EASE["waistband_waist"]
    if sk["type"] in ("gathered", "tiered"):
        r = top / band
        return [dict(garment=g.code, ok=r >= 1.3, text=T("seamcheck.gathers_band", r=r, skirt=top, band=band))]
    d = band - top
    lo, hi = CIRCLE_EASE if sk["type"] == "circle" else (-WAIST_TOL, WAIST_TOL)
    return [dict(garment=g.code, ok=lo - 1e-9 <= d <= hi + 1e-9, text=T("seamcheck.waistband", skirt=top, band=band, d=d))]


def seam_checks(ctx):
    """Plan 8.2: [{ok, text, garment}]. Also records the head and pull-on openings for the tolerance stack-up."""
    out = []
    sz = ctx.sz
    for g in ctx.garments.values():
        st = g.state
        P = {p.code: p for p in g.pieces}
        if g.kind == "skirt":
            out += _skirt_waistband(g, sz)
        for o in (o for o in ctx.openings if o["garment"] == g.code and o.get("cut_opening")):
            out.append(dict(garment=g.code, ok=o["perimeter"] >= o["required"],
                            text=T("seamcheck.head_neck", perim=o["perimeter"], head=sz.head, req=o["required"],
                                   source=T("word.measured" if sz.measured("head") else "word.estimated"))))
        if g.kind not in ("blouse", "dress"):
            continue
        X = g.prefix
        sl = st.get("sleeve") or {}
        if sl.get("style") in CAP_RATIO:
            lo, hi = CAP_RATIO[sl["style"]]
            r = sl["cap"] / sl["armhole"]
            out.append(dict(garment=g.code, ok=lo <= r <= hi, text=T("seamcheck.sleeve_cap", cap=sl["cap"], ah=sl["armhole"],
                                                                     r=r, lo=lo, hi=hi)))
        if sl.get("style") == "flutter":
            out.append(dict(garment=g.code, ok=True, text=T("seamcheck.flutter", span=sl["span"])))
        pc = P.get(f"{X}-6")
        if pc is not None:
            if pc.name.code == "piece.flat_collar":
                c = 2 * polylen(pc.edge("neck").pts)
                n = st["neck_len"]
                out.append(dict(garment=g.code, ok=abs(c - n) <= COLLAR_TOL,
                                text=T("seamcheck.collar", collar=c, neck=n, d=abs(c - n), tol=COLLAR_TOL)))
            else:
                n = st["neck_len"]
                r = st["collar_len"] / n
                out.append(dict(garment=g.code, ok=1.4 <= r <= 2.6, text=T("seamcheck.frill", r=r)))
        # head through the neck opening plus any opening that starts at the neck
        cb = st["cb"]
        bk = st["bk"]
        neck = st["neck_len"]
        slit = 0.0
        if cb["mode"] in ("buttons", "zip"):
            slit = st["low_yb"] - bk.pts["CN"][1]
            if g.kind == "dress":
                slit += cb["below"]
        if st["neck"]["shape"] == "keyhole":
            slit = max(slit, st["neck"]["slit"])
        perim = neck + 2 * slit
        req = sz.head + HEAD_CLEARANCE
        ctx.openings.append(dict(garment=g.code, kind="head", perimeter=perim, crossing_seams=2, measure=sz.head,
                                 required=req, cut_opening=False))
        src = T("word.measured" if sz.measured("head") else "word.estimated")
        nk = st["neck"]
        if nk["shape"] == "keyhole" and cb["mode"] == "fold":
            # the keyhole is the only head opening: the neckline was widened and lowered to reach `need`
            short = nk.get("short", False)
            out.append(dict(garment=g.code, ok=perim >= req and not short,
                            text=T("seamcheck.head_keyhole_short" if short else "seamcheck.head_keyhole", perim=perim,
                                   head=sz.head, req=req, source=src, slit=nk["slit"], widen=nk["widen"],
                                   lower=nk["lower_front"], need=nk["need"])))
        else:
            out.append(dict(garment=g.code, ok=perim >= req, text=T("seamcheck.head", perim=perim, head=sz.head, req=req,
                                                                    source=src)))
        if g.kind == "dress":
            j = st["join"]
            sk = st.get("skirt") or {}
            w = st.get("waist") or {}
            # skirt top against the bodice (or the inset band)
            top = sk.get("waist_len")
            if top is not None:
                if sk["type"] in ("gathered", "tiered"):
                    r = top / j["girth"]
                    out.append(dict(garment=g.code, ok=r >= 1.3, text=T("seamcheck.gathers", r=r, skirt=top, bodice=j["girth"])))
                else:
                    d = j["girth"] - top
                    lo, hi = CIRCLE_EASE if sk["type"] == "circle" else (-WAIST_TOL, WAIST_TOL)
                    out.append(dict(garment=g.code, ok=lo - 1e-9 <= d <= hi + 1e-9,
                                    text=T("seamcheck.waist", skirt=top, bodice=j["girth"], d=d)))
            # the narrowest girth below the neck must pass over the shoulders, unless an opening crosses it
            need = sz.chest + PULL_ON_EASE
            if w.get("type") == "elastic":
                ok, girth = j["girth"] >= need, j["girth"]
            elif cb["mode"] in ("buttons", "zip"):
                girth = j["girth"] + 2 * slit
                ok = girth >= need
            elif cb.get("side"):
                # the side opening crosses the waist seam: it opens the ring by its longer part, above or below
                so = st["side_open"]
                girth = j["girth"] + 2 * max(so["above"], so["below"])
                ok = girth >= need
            else:
                girth = j["girth"]
                ok = girth >= need
            ctx.openings.append(dict(garment=g.code, kind="shoulders", perimeter=girth, crossing_seams=2, measure=sz.chest,
                                     required=need, cut_opening=False))
            out.append(dict(garment=g.code, ok=ok, text=T("seamcheck.pull_on", girth=girth, chest=sz.chest, need=need)))
    for t in ctx.ties:
        out.append(dict(garment="", ok=t["free"] <= RIBBON_MAX + 1e-9,
                        text=T("seamcheck.tie", piece=t["piece"], free=t["free"], max=RIBBON_MAX)))
    return out

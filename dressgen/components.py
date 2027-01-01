"""Component library (atelier-studio plan, section 8): parametric parts that a garment spec combines.

A component has a slot (bodice, neckline, collar, sleeve, waist, skirt, hem, closure, ...), a type, named
parameters with units, ranges and defaults, the seam interfaces it offers, and its own assembly steps. A garment
kind (dress, blouse, vest, overblouse, skirt, petticoat, sash, band) says which slots it has. `spec.draft()` runs
the components of every garment in a fixed order: first `configure` (a component sets values that others read,
for example the neckline shape or the closure at the centre back), then `draft` (the component adds its pieces,
joins, ease rows, checks, and steps).

Components join only at standard seams: neck, shoulder, armhole, side, waist (or yoke), centre back, and hem.
Units: cm. Drafting conventions as in blocks.py: x to the right, y down, centre line at x = 0.

Labels: the drafting rules of the D1 to D4 garments are the approved ones (golden files). Every new component is
my own drafting (inferred) and is marked so in the catalogue; the pilot toile checks it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from shapely.geometry import LineString, Point, Polygon

from . import garments as G
from .blocks import bodice as block_bodice, sleeve as block_sleeve, circle_radius, skirt_length
from .geom import Cut, Edge, Piece, arc, bezier, line, polylen, point_at, reverse, rect_piece, adjust_line
from .garments import EASE, INTERFACING, OPENING, SA
from .strings import T

TIE_MAX = 35.0          # cm, free end of a tie or sash, untied, from the tie point (project rule; EN 14682 gives 36 cm)
HEAD_CLEARANCE = 5.0    # cm over the head girth for an opening that passes over the head (project rule)
PULL_ON_EASE = 4.0      # cm over the chest for a girth that passes over the shoulders (inferred)
CIRCLE_STRETCH = 1.5    # cm the bias waist of a circle skirt grows when sewn (same rule as garments.circle_skirt_quarters)
BUTTON_EXT, BUTTON_FACING = 1.5, 4.0   # back button extension and fold-back facing (blouse rule)
STAND_PAST_CB = 1.0     # cm the button-stand interfacing reaches past the CB line into the back (step.interface_stand)
BUTTONHOLE = 1.2       # cm, horizontal buttonhole for the 10 mm back buttons (step.buttons_back)
BUTTON_SPACING = 7.0    # cm, largest spacing of the back buttons of a dress bodice (owner decision)
BUTTON_CLEAR = 1.5      # cm, lowest blouse button above the top of the skirt waistband (inferred)
SASH_CLEAR = 2.0        # cm, a tied sash end stops this far above an embroidered skirt band (inferred)
KNOT_TAKE = 12.0        # cm of each sash end used by a flat knot in a sash folded to SASH_BAND (inferred; tie a toile)
SASH_BAND = 7.0         # cm, worn width of a sash folded lengthwise round the waistband (inferred)
KNOT_X = 5.0            # cm, the sash knot sits this far beside the centre back, clear of the waistband button
ZIP_SA = 1.5            # centre-back seam allowance for a zip (inferred, home-sewing practice)
SKIRT_OPENING = OPENING  # opening below the waist seam (12 cm)
REBOZO_FRINGE = 6.0     # cm, fringe pulled from each end of the rebozo sash, inside the cut length
SLIT_MAX = 10.0         # cm, longest automatic keyhole slit: one button and loop hold it (owner decision)
SLIT_CLEAR = 2.0        # cm from the end of the keyhole slit to the lower seam of the front bodice (inferred)


# ================================================================================================ catalogue model
@dataclass
class Param:
    key: str
    unit: str                       # cm, ratio, fraction, count, choice, bool
    default: object
    min: Optional[float] = None
    max: Optional[float] = None
    step: Optional[float] = None
    choices: Optional[List[str]] = None

    def json(self):
        d = dict(key=self.key, unit=self.unit, default=self.default, label=T(f"param.{self.key}"))
        for k in ("min", "max", "step"):
            if getattr(self, k) is not None:
                d[k] = getattr(self, k)
        if self.choices:
            d["choices"] = [dict(key=c, label=T(f"choice.{self.key}.{c}")) for c in self.choices]
        return d


@dataclass
class Component:
    slot: str
    type: str
    kinds: tuple                    # garment kinds that offer it
    params: List[Param] = field(default_factory=list)
    interfaces: tuple = ()          # standard seams this component owns or joins
    configure: Optional[Callable] = None
    draft: Optional[Callable] = None
    source: str = "inferred"        # golden (approved D1-D4 drafting) or inferred (new, my drafting)
    excludes: Dict[str, tuple] = field(default_factory=dict)   # slot -> types that do not combine with it
    needs: Dict[str, tuple] = field(default_factory=dict)      # slot -> types it requires
    hidden: bool = False            # used by D1-D4 specs, not offered in the picker
    structured: List["Struct"] = field(default_factory=list)   # values that are not number or choice parameters

    def values(self, given):
        """Parameter values: the defaults with the given values on top, clamped to the ranges."""
        out = {}
        given = given or {}
        for p in self.params:
            v = given.get(p.key, p.default)
            if p.unit in ("cm", "ratio", "fraction", "count") and not (
                    isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)):
                v = p.default                     # not a number: the default (spec.validate(strict=True) names it)
            if p.unit in ("cm", "ratio", "fraction", "count") and v is not None:
                v = float(v)
                if p.min is not None:
                    v = max(v, p.min)
                if p.max is not None:
                    v = min(v, p.max)
                if p.unit == "count":
                    v = int(round(v))
            elif p.unit == "bool" and not isinstance(v, bool):
                v = p.default
            elif p.choices and v not in p.choices:
                v = p.default
            out[p.key] = v
        for k, v in given.items():      # structured values that are not catalogue parameters (bands, fabrics, codes)
            out.setdefault(k, v)
        return out

    def json(self):
        return dict(slot=self.slot, type=self.type, kinds=list(self.kinds), label=T(f"component.{self.slot}.{self.type}"),
                    params=[p.json() for p in self.params], structured=[v.json() for v in self.structured],
                    interfaces=list(self.interfaces), source=self.source,
                    excludes={k: list(v) for k, v in self.excludes.items()}, needs={k: list(v) for k, v in self.needs.items()})


@dataclass
class Struct:
    """A structured value of a component (spec `params`), outside the number and choice parameters of the picker:
    text (a fabric name), code (an own piece code), garment (the code of another garment of the spec), count, key
    (one of `choices`, a text key), or bands (a list of {ratio, fabric} whose ratios add up to 1)."""
    key: str
    type: str
    min: Optional[float] = None
    max: Optional[float] = None
    choices: Optional[List[str]] = None
    max_len: int = 120

    def json(self):
        d = dict(key=self.key, type=self.type, label=T(f"struct.{self.key}"))
        for k in ("min", "max", "choices"):
            if getattr(self, k) is not None:
                d[k] = getattr(self, k)
        if self.type in ("text", "bands"):
            d["max_len"] = self.max_len
        return d


REGISTRY: Dict[tuple, Component] = {}


def component(slot, type_, kinds, params=(), interfaces=(), source="inferred", excludes=None, needs=None, hidden=False):
    def wrap(fn):
        c = REGISTRY.setdefault((slot, type_), Component(slot, type_, tuple(kinds), list(params), tuple(interfaces),
                                                          source=source, excludes=excludes or {}, needs=needs or {},
                                                          hidden=hidden))
        if fn.__name__.startswith("configure"):
            c.configure = fn
        else:
            c.draft = fn
        return fn
    return wrap


def configure_for(slot, type_):
    def wrap(fn):
        REGISTRY[(slot, type_)].configure = fn
        return fn
    return wrap


# Garment kinds: slots in drafting order, and the slots a spec must fill.
KINDS = {
    "dress": dict(slots=["neckline", "closure", "sleeve", "bodice", "collar", "waist", "hem", "skirt"],
                  required=["bodice", "neckline", "sleeve", "waist", "skirt", "closure"]),
    "blouse": dict(slots=["neckline", "closure", "sleeve", "bodice", "collar"],
                   required=["bodice", "neckline", "sleeve", "closure"]),
    "vest": dict(slots=["bodice", "peplum"], required=["bodice"]),
    "overblouse": dict(slots=["bodice"], required=["bodice"]),
    "skirt": dict(slots=["hem", "skirt", "waist", "closure"], required=["skirt", "waist", "closure"]),
    "petticoat": dict(slots=["skirt"], required=["skirt"]),
    "sash": dict(slots=["sash"], required=["sash"]),
    "band": dict(slots=["band"], required=["band"]),
}
# The order in which the components of a garment add pieces (draft phase). Configure runs in KINDS order.
DRAFT_ORDER = {
    "dress": ["bodice", "closure", "sleeve", "neckline", "collar", "waist", "skirt", "hem"],
    "blouse": ["bodice", "closure", "sleeve", "neckline", "collar"],
    "vest": ["bodice", "peplum"],
    "overblouse": ["bodice"],
    "skirt": ["skirt", "hem", "waist", "closure"],
    "petticoat": ["skirt"],
    "sash": ["sash"],
    "band": ["band"],
}


# ================================================================================================ drafting context
@dataclass
class Step:
    key: str                         # step text code: step.<key>
    phase: float                     # order of work (plan section 6): stay-stitch 10 ... hem 95, buttons 98
    values: dict = field(default_factory=dict)
    pieces: List[str] = field(default_factory=list)
    joins: List[tuple] = field(default_factory=list)     # [(piece, edge), (piece, edge)] sewn together
    seam: Optional[str] = None       # seam type key of the joined edges (filled from the edge)
    press: Optional[str] = None      # press code: open, towards_a, towards_b, flat
    figure: bool = True              # False: the step has no useful figure (press, test, buttons)
    garment: str = ""


@dataclass
class GarmentDraft:
    code: str                        # garment code in the spec (A, B, G, ...)
    kind: str
    prefix: str                      # piece code prefix: <design>-<garment code>
    fabric: str
    comps: Dict[str, tuple]          # slot -> (Component, values)
    pieces: List[Piece] = field(default_factory=list)
    state: dict = field(default_factory=dict)
    finished_length: Optional[float] = None   # skirt-like garments: waist to lowest edge (cm)
    kind_name: str = ""              # Piece.garment of the pieces (blouse, gorset, huipil, dress, ...)


class Ctx:
    """Everything the components of one outfit share while drafting."""

    def __init__(self, sz, spec):
        self.sz = sz
        self.spec = spec
        self.design = spec["id"]
        self.garments: Dict[str, GarmentDraft] = {}
        self.pieces: List[Piece] = []
        self.joins: list = []
        self.ease: List[dict] = []
        self.checks: List[tuple] = []          # (order, ok, Txt): fit and safety checks
        self.seam_checks: List[dict] = []      # plan 8.2
        self.openings: List[dict] = []         # head and pull-on openings for the tolerance stack-up
        self.girths: List[dict] = []           # girths that must fit (chest, waist) for the stack-up
        self.ties: List[dict] = []             # free ends of ties and sashes
        self.steps: List[Step] = []
        self.g: Optional[GarmentDraft] = None   # garment being drafted
        self.skirt_length = skirt_length(sz, spec.get("length", "midi"))

    # ---- helpers for components
    def comp(self, slot):
        return self.g.comps.get(slot, (None, {}))

    def ctype(self, slot):
        c, _ = self.comp(slot)
        return c.type if c else None

    def code(self, n, own=None):
        """Piece code: <design>-<own code> for a component with its own code (waistband C), else <prefix>-<n>."""
        if own:
            return f"{self.design}-{own}"
        return f"{self.g.prefix}-{n}"

    def add(self, *pieces):
        for p in pieces:
            self.g.pieces.append(p)
            self.pieces.append(p)

    def join(self, kind, a, b, rev=False, outside_b=0.0, outside_a=0.0):
        from .sewing import Join
        self.joins.append(Join(kind, a, b, rev, outside_b, outside_a))

    def step(self, key, phase, **kw):
        values = kw.pop("values", {})
        self.steps.append(Step(key, phase, values=values, garment=self.g.code, **kw))

    def ease_row(self, location, measure, body, finished, ratio=None, garment=None):
        r = dict(garment=garment or self.g.kind_name, location=location, measure=measure, body_cm=body,
                 ease_cm=finished - body, finished_cm=finished)
        if ratio is not None:
            r["ratio"] = ratio
        self.ease.append(r)


# ================================================================================================ necklines
NECK_SHAPES = ("round", "square", "v", "boat", "keyhole", "sweetheart")
_NECK_COMMON = [Param("widen", "cm", 0.8, 0.0, 4.0, 0.1)]


def _neck_finish_default(shape):
    return "facing" if shape in ("square", "v", "sweetheart") else "binding"


@component("neckline", "round", ("dress", "blouse"), [*_NECK_COMMON, Param("lower_front", "cm", 0.6, 0.0, 6.0, 0.1),
                                                      Param("lower_back", "cm", 0.0, 0.0, 3.0, 0.1),
                                                      Param("finish", "choice", "binding", choices=["binding", "facing"])],
           interfaces=("neck",), source="golden")
def configure_round(ctx, p):
    ctx.g.state["neck"] = dict(shape="round", widen=p["widen"], lower_front=p["lower_front"], lower_back=p["lower_back"],
                               finish=p["finish"])


@component("neckline", "keyhole", ("dress", "blouse"), [*_NECK_COMMON, Param("lower_front", "cm", 0.6, 0.0, 4.0, 0.1),
                                                        Param("slit", "cm", 0.0, 0.0, 16.0, 0.5)],
           interfaces=("neck",))
def configure_keyhole(ctx, p):
    ctx.g.state["neck"] = dict(shape="keyhole", widen=p["widen"], lower_front=p["lower_front"], lower_back=0.0,
                               finish="binding", slit_set=p["slit"] or None, slit=None)


def keyhole_need(ctx):
    """Smallest opening over the head (cm) for a keyhole that is the only head opening: head + 5 cm plus the
    worst-case tolerance stack-up of the head check (tolerance.min_opening)."""
    from .tolerance import min_opening
    return min_opening(ctx.sz.head + HEAD_CLEARANCE, crossing_seams=2)


def keyhole_slit(ctx, neck_len, room):
    """Slit length (cm): the given value, or (0 = auto) the shortest slit whose opening passes the head
    (keyhole_need), at least 5 cm, at most SLIT_MAX and at most `room` - SLIT_CLEAR (room = CF length of the front
    bodice from the neck to its lower edge)."""
    n = ctx.g.state["neck"]
    if n["slit_set"]:
        return n["slit_set"]
    if ctx.g.state["cb"]["mode"] in ("buttons", "zip"):      # the back opening passes the head
        return 5.0
    want = max(5.0, math.ceil((keyhole_need(ctx) - neck_len) / 2.0 * 2.0) / 2.0)
    return min(want, SLIT_MAX, math.floor((room - SLIT_CLEAR) * 2.0) / 2.0)


@component("neckline", "square", ("dress", "blouse"), [Param("widen", "cm", 1.5, 0.5, 4.0, 0.1),
                                                       Param("depth", "cm", 7.0, 4.0, 12.0, 0.5),
                                                       Param("finish", "choice", "facing", choices=["facing"])],
           interfaces=("neck",))
def configure_square(ctx, p):
    ctx.g.state["neck"] = dict(shape="square", widen=p["widen"], lower_front=0.0, lower_back=0.5, depth=p["depth"],
                               finish="facing")


@component("neckline", "v", ("dress", "blouse"), [Param("widen", "cm", 1.0, 0.5, 4.0, 0.1),
                                                  Param("depth", "cm", 9.0, 5.0, 14.0, 0.5),
                                                  Param("finish", "choice", "facing", choices=["facing", "binding"])],
           interfaces=("neck",))
def configure_v(ctx, p):
    ctx.g.state["neck"] = dict(shape="v", widen=p["widen"], lower_front=0.0, lower_back=0.0, depth=p["depth"],
                               finish=p["finish"])


@component("neckline", "boat", ("dress", "blouse"), [Param("widen", "cm", 3.0, 2.0, 5.0, 0.1),
                                                     Param("lower_front", "cm", 0.0, 0.0, 2.0, 0.1),
                                                     Param("finish", "choice", "facing", choices=["facing", "binding"])],
           interfaces=("neck",))
def configure_boat(ctx, p):
    ctx.g.state["neck"] = dict(shape="boat", widen=p["widen"], lower_front=p["lower_front"], lower_back=0.0,
                               finish=p["finish"])


@component("neckline", "sweetheart", ("dress",), [Param("widen", "cm", 1.5, 0.5, 4.0, 0.1),
                                                  Param("depth", "cm", 8.0, 5.0, 12.0, 0.5),
                                                  Param("lobe", "cm", 2.0, 1.0, 3.5, 0.1),
                                                  Param("finish", "choice", "facing", choices=["facing"])],
           interfaces=("neck",))
def configure_sweetheart(ctx, p):
    ctx.g.state["neck"] = dict(shape="sweetheart", widen=p["widen"], lower_front=0.0, lower_back=0.5, depth=p["depth"],
                               lobe=p["lobe"], finish="facing")


def shape_necks(fr, bk, n):
    """Replace the block neck curves (centre -> neck point) with the chosen shape. The neck point stays."""
    NP = fr.pts["NP"]
    nx = NP[0]
    shape = n["shape"]
    if shape == "square":
        d, x = n["depth"], nx * 0.92
        fr.neck = line((0.0, d), (x, d), 8) + line((x, d), (x + (nx - x) * 0.6, d * 0.4), 6)[1:] + [NP]
        fr.pts["CN"] = (0.0, d)
    elif shape == "v":
        d = n["depth"]
        fr.neck = line((0.0, d), NP, 16)
        fr.pts["CN"] = (0.0, d)
    elif shape == "sweetheart":
        d, h = n["depth"], n["lobe"]
        crest = (nx * 0.5, d - h)
        fr.neck = bezier((0.0, d), (nx * 0.25, d - h * 0.6), (nx * 0.3, d - h), crest, 12) + \
            bezier(crest, (nx * 0.75, d - h), (nx * 0.95, d * 0.45), NP, 12)[1:]
        fr.pts["CN"] = (0.0, d)
    elif shape == "boat":
        nd = fr.pts["CN"][1]
        fr.neck = bezier((0.0, nd), (nx * 0.7, nd), (nx * 0.98, nd * 0.5), NP, 18)


def neck_lengths(fr, bk):
    return polylen(fr.neck), polylen(bk.neck)


# ================================================================================================ closures
@component("closure", "back_buttons", ("dress", "blouse"), [Param("buttons", "count", 0, 0, 12, 1)],
           interfaces=("cb",), source="golden")
def configure_back_buttons(ctx, p):
    ctx.g.state["cb"] = dict(mode="buttons", ext=BUTTON_EXT, fac=BUTTON_FACING, buttons=int(p["buttons"]))


@component("closure", "back_zip", ("dress",), [Param("into_skirt", "cm", SKIRT_OPENING, 8.0, 20.0, 1.0)],
           interfaces=("cb",))
def configure_back_zip(ctx, p):
    ctx.g.state["cb"] = dict(mode="zip", into_skirt=p["into_skirt"])


@component("closure", "side_placket", ("dress",), [Param("into_skirt", "cm", SKIRT_OPENING, 8.0, 16.0, 1.0)],
           interfaces=("side",), needs={"neckline": ("keyhole",)},
           excludes={"waist": ("sash", "elastic_casing"), "skirt": ("gored",), "bodice": ("yoke",)})
def configure_side_placket(ctx, p):
    ctx.g.state["cb"] = dict(mode="fold", side=p["into_skirt"])


@component("closure", "back_buttons", ("dress", "blouse"))
def draft_back_buttons(ctx, p):
    """Button-stand interfacing; for a dress, the opening goes on into the skirt with a placket."""
    st, cb = ctx.g.state, ctx.g.state["cb"]
    ext, fac = cb["ext"], cb["fac"]
    bk = st["bk"]
    # from the facing edge over the facing and the extension to STAND_PAST_CB past the CB line
    stand = rect_piece(T("piece.button_stand_interfacing"), ctx.code(7), ext + fac + STAND_PAST_CB,
                       st["low_yb"] - bk.pts["CN"][1], Cut(2), sa=0.0, fabric=INTERFACING,
                       note=T("note.button_stand", w=ext + fac + STAND_PAST_CB),
                       garment=ctx.g.kind_name, fabric_role="interfacing")
    ctx.add(stand)
    ctx.step("interface_stand", 15, pieces=[stand.code, f"{ctx.g.prefix}-2"], values=dict(piece=stand.code, past=STAND_PAST_CB))
    ctx.step("fold_facings", 35, pieces=[f"{ctx.g.prefix}-2"], figure=False)
    ctx.step("buttons_back", 98, figure=False, values=dict(n=st["n_buttons"]))
    if ctx.g.kind == "dress":
        cb["below"] = _opening_below(ctx, SKIRT_OPENING)
        _skirt_placket(ctx, "cb", cb["below"])


@component("closure", "back_zip", ("dress",))
def draft_back_zip(ctx, p):
    st = ctx.g.state
    cb = st["cb"]
    cb["below"] = below = _opening_below(ctx, p["into_skirt"])
    cb_len = st["low_yb"] - st["bk"].pts["CN"][1]
    zl = math.ceil((cb_len + below - 1.0) / 2.0) * 2.0
    st["zip_len"] = zl
    X = ctx.g.prefix
    cb_seams = [((c, "cb"), (c, "cb")) for j in ctx.joins for c, e, _ in j.a
                if e == "cb" and c.startswith(f"{X}-") and (c, e) in {(c2, e2) for c2, e2, _ in j.b}]
    ctx.step("zip_insert", 85, pieces=[f"{X}-2"] + [a[0] for a, _ in cb_seams if a[0] != f"{X}-2"],
             joins=cb_seams, values=dict(cm=zl, skirt=below))


@component("closure", "side_placket", ("dress",))
def draft_side_placket(ctx, p):
    """Left side opening: from 3 cm below the underarm (notch on the bodice side seam) to `into_skirt` cm below the
    waist seam, finished with a continuous lap placket and closed with flat buttons and thread loops."""
    st = ctx.g.state
    so = st["side_open"]
    so["below"] = st["cb"]["below"] = _opening_below(ctx, p["into_skirt"])
    opening = so["above"] + so["below"]
    X = ctx.g.prefix
    ctx.step("side_opening", 59, pieces=[f"{X}-1", f"{X}-2"], figure=False,
             values=dict(above=so["above"], below=so["below"]))
    _skirt_placket(ctx, "side", opening)
    n = max(2, math.ceil(opening / 7.0))
    ctx.step("side_placket_close", 98, figure=False, values=dict(n=n))


def _opening_below(ctx, want):
    """Length (cm) of an opening below the waist (or yoke) seam: `want`, shortened in a tiered skirt so that it ends
    at least 2 cm above the first tier seam (at least 6 cm)."""
    c, vals = ctx.comp("skirt")
    if ctx.g.kind != "dress" or c is None or c.type != "tiered":
        return want
    length = garment_length(ctx) - ctx.g.state["join"]["level"]
    tier1 = length * (0.28 if int(vals["tiers"]) == 3 else 0.45)
    return max(6.0, min(want, math.floor(tier1 - 2.0)))


def _skirt_placket(ctx, where, opening):
    pk = G.placket(ctx.code(21), ctx.g.fabric, opening=opening)
    pk.garment = ctx.g.kind_name
    if where == "side":
        pk.name = T("piece.side_placket")
    ctx.add(pk)
    # the opening is a slash only in a gathered skirt opened at CB (cut down the CB line of a panel); every other
    # opening is the top of a seam, and the placket is sewn on its seam line
    slash = where == "cb" and ctx.ctype("skirt") == "gathered"
    ctx.g.state["placket"] = dict(code=pk.code, where=where, slash=slash)
    # a CB opening is in the skirt only: its placket goes on before the skirt is sewn to the bodice (skirt_to_bodice,
    # phase 79), so the strip ends are caught in the waist seam; a side opening crosses the waist seam, so after it
    base = 82 if where == "side" else 74
    for k, ph in (("placket_stay", 0), ("placket_sew", 1), ("placket_fold", 2), ("placket_bartack", 2.5)):
        key = "placket_stay_seam" if k == "placket_stay" and not slash else k
        if k == "placket_bartack" and where == "cb":
            key = "placket_bartack_cb"             # both sides are backs: the left back (button side) is the underlap
        ctx.step(key, base + ph, pieces=[pk.code], figure=k == "placket_sew", values=dict(piece=pk.code, cm=opening))


# skirt garments (D1 to D4): continuous lap placket with its own code
@component("closure", "placket", ("skirt",), [Param("opening", "cm", OPENING, 10.0, 16.0, 1.0)], interfaces=("cb",),
           source="golden")
def draft_placket(ctx, p):
    pk = G.placket(ctx.code(9, p.get("code")), p.get("fabric") or ctx.g.fabric, opening=p["opening"])
    ctx.add(pk)
    ctx.g.state["placket"] = dict(code=pk.code, where="seam", slash=False)   # every skirt garment opens at a seam
    cb = ctx.g.state.get("opening_at", "cb") == "cb"     # a CB opening: the left back (button side) is the underlap
    for k, ph in (("placket_cut", 81), ("placket_stay_seam", 82), ("placket_sew", 83), ("placket_fold", 84),
                  ("placket_bartack", 84.5)):
        ctx.step("placket_bartack_cb" if k == "placket_bartack" and cb else k, ph, pieces=[pk.code], figure=k == "placket_sew", values=dict(piece=pk.code, cm=p["opening"]))


# ================================================================================================ bodices (dress, blouse)
_BODICE_EASE = [Param("ease_chest", "cm", 8.0, 6.0, 14.0, 0.5), Param("ease_waist", "cm", 4.0, 2.0, 10.0, 0.5)]


@component("bodice", "blouse", ("blouse",), [Param("ease_chest", "cm", EASE["blouse_chest"], 6.0, 14.0, 0.5),
                                             Param("length_below_waist", "cm", 8.0, 4.0, 15.0, 0.5),
                                             Param("flare", "cm", 1.5, 0.0, 4.0, 0.5)],
           interfaces=("neck", "shoulder", "armhole", "side", "hem", "cb"), source="golden")
def draft_blouse_bodice(ctx, p):
    _bodice(ctx, "blouse", p)


@component("bodice", "fitted", ("dress",), _BODICE_EASE, interfaces=("neck", "shoulder", "armhole", "side", "waist", "cb"))
def draft_fitted(ctx, p):
    _bodice(ctx, "fitted", p)


@component("bodice", "empire", ("dress",), [Param("ease_chest", "cm", 8.0, 6.0, 14.0, 0.5),
                                            Param("level", "fraction", 0.35, 0.2, 0.6, 0.05)],
           interfaces=("neck", "shoulder", "armhole", "side", "waist", "cb"))
def draft_empire(ctx, p):
    _bodice(ctx, "empire", p)


@component("bodice", "dropped_waist", ("dress",), [Param("ease_chest", "cm", 8.0, 6.0, 14.0, 0.5),
                                                   Param("ease_hip", "cm", 8.0, 4.0, 14.0, 0.5),
                                                   Param("drop", "cm", 10.0, 5.0, 16.0, 0.5)],
           interfaces=("neck", "shoulder", "armhole", "side", "waist", "cb"))
def draft_dropped(ctx, p):
    _bodice(ctx, "dropped_waist", p)


@component("bodice", "yoke", ("dress",), [Param("ease_chest", "cm", 8.0, 6.0, 14.0, 0.5)],
           interfaces=("neck", "shoulder", "armhole", "yoke", "cb"),
           excludes={"skirt": ("circle", "gored", "a_line"), "waist": ("inset_band", "elastic_casing")})
def draft_yoke(ctx, p):
    _bodice(ctx, "yoke", p)


def _front_cf_y(style, p, fr, bk, sz):
    """Level (cm, y) of the lower edge of the front bodice at CF, for each bodice style."""
    UAf, yw_f, yw_b = fr.pts["UA"], fr.pts["CW"][1], bk.pts["CW"][1]
    if style == "blouse":
        return yw_f + p["length_below_waist"]
    if style == "fitted":
        return yw_f
    if style == "empire":
        return UAf[1] + p["level"] * (yw_b - UAf[1])
    if style == "dropped_waist":
        return yw_b + p["drop"]
    return UAf[1]                                  # yoke


def _bodice(ctx, style, p):
    """Front (cut on fold) and back of a blouse or dress bodice: the block, the neckline shape, the closure at CB,
    and the lower edge of the style. The blouse branch is the approved D1 to D4 blouse (golden files)."""
    sz, st = ctx.sz, ctx.g.state
    n = st["neck"]
    cb = st["cb"]
    sl = ctx.ctype("sleeve")
    scye = 0.0
    ease_c = p["ease_chest"]
    ease_w = p.get("ease_waist") if style == "fitted" else None
    if style == "empire" and st.get("elastic"):
        from .tolerance import min_opening
        ease_c = max(ease_c, min_opening(sz.chest + PULL_ON_EASE, crossing_seams=2) - sz.chest + 0.5)
    if style == "fitted" and st.get("elastic"):
        # an elastic waist must pass over the shoulders: the bodice waist is at least chest + 4 cm after the
        # worst-case tolerance stack-up
        from .tolerance import min_opening
        ease_w = max(ease_w, min_opening(sz.chest + PULL_ON_EASE, crossing_seams=2) - sz.waist)
    # the block measures the shoulder from the widened neck point; a dress, and any neckline but the approved round
    # one, keeps the shoulder point of the round neckline (widen 0.8 cm) so the armhole stays on the shoulder
    def blocks(widen, lower_front):
        sh_f, sh_b = {}, {}
        if (ctx.g.kind == "dress" or n["shape"] != "round") and widen > 0.8:
            def keep(front):
                ref = block_bodice(sz, front=front, ease_chest=ease_c, ease_waist=ease_w, neck_widen=0.8)
                nx = ref.pts["NP"][0] + widen - 0.8
                sl = math.hypot(ref.pts["SP"][0] - nx, ref.pts["SP"][1]) - (0.0 if front else 0.4)   # block adds 0.4 at the back
                return dict(shoulder_len=sl)
            sh_f, sh_b = keep(True), keep(False)
        f = block_bodice(sz, front=True, ease_chest=ease_c, ease_waist=ease_w, scye_extra=scye, neck_widen=widen,
                         neck_lower=lower_front, **sh_f)
        b = block_bodice(sz, front=False, ease_chest=ease_c, ease_waist=ease_w, scye_extra=scye, neck_widen=widen,
                         **({"neck_lower": n["lower_back"]} if n["lower_back"] else {}), **sh_b)
        shape_necks(f, b, n)
        return f, b

    fr, bk = blocks(n["widen"], n["lower_front"])
    if n["shape"] == "keyhole":
        # a keyhole that is the only head opening (no back opening): the slit is at most SLIT_MAX, and the neckline
        # widens, and lowers at the front, in 0.1 cm steps (each within its range) until neck + 2 x slit passes the
        # head. Where the bodice limits the slit (room), lowering the front only shortens the slit: it widens only.
        rng = {q.key: q.max for q in REGISTRY[("neckline", "keyhole")].params}
        n["need"] = keyhole_need(ctx)
        while True:
            neck_len = 2 * (polylen(fr.neck) + polylen(bk.neck))
            room = _front_cf_y(style, p, fr, bk, sz) - fr.pts["CN"][1]
            n["slit"] = keyhole_slit(ctx, neck_len, room)
            if cb["mode"] != "fold" or neck_len + 2 * n["slit"] >= n["need"] - 1e-9:
                break
            lower = not n["slit_set"] and room - SLIT_CLEAR >= SLIT_MAX and n["lower_front"] < rng["lower_front"]
            if n["widen"] >= rng["widen"] and not lower:
                n["short"] = True          # the ranges cannot open the keyhole enough: the head check fails
                break
            n["widen"] = min(rng["widen"], round(n["widen"] + 0.1, 2))
            if lower:
                n["lower_front"] = min(rng["lower_front"], round(n["lower_front"] + 0.1, 2))
            fr, bk = blocks(n["widen"], n["lower_front"])
    st["fr"], st["bk"] = fr, bk
    UAf, UAb = fr.pts["UA"], bk.pts["UA"]
    yw_f, yw_b = fr.pts["CW"][1], bk.pts["CW"][1]
    kind = ctx.g.kind_name
    # ---- lower edge of the style: (front side, front lower, back side, back lower end y, lower name, cf from y)
    if style == "blouse":
        lbw, flare = p["length_below_waist"], p["flare"]
        hem_y, hem_yb = yw_f + lbw, yw_b + lbw
        xs = UAf[0] + flare
        f_side = [UAf, (xs, hem_yb)]
        f_low = bezier((xs, hem_yb), (xs * 0.6, hem_yb), (xs * 0.3, hem_y), (0.0, hem_y), 16)
        b_side = [UAb, (UAb[0] + flare, hem_yb)]
        b_low_start, low_name, cf_y, low_yb = (UAb[0] + flare, hem_yb), "hem", hem_y, hem_yb
    elif style == "fitted":
        f_side, f_low = fr.side, fr.waist
        b_side = bk.side
        b_low_start, low_name, cf_y, low_yb = bk.pts["SW"], "waist", fr.pts["CW"][1], yw_b
    elif style == "empire":
        ye = UAf[1] + p["level"] * (yw_b - UAf[1])
        f_side, f_low = [UAf, (UAf[0], ye)], line((UAf[0], ye), (0.0, ye), 8)
        b_side = [UAb, (UAb[0], ye)]
        b_low_start, low_name, cf_y, low_yb = (UAb[0], ye), "waist", ye, ye
    elif style == "dropped_waist":
        yd = yw_b + p["drop"]
        xf = max(UAf[0], (sz.hip + p["ease_hip"]) / 4.0 - 0.5)
        xb = max(UAb[0], (sz.hip + p["ease_hip"]) / 4.0 + 0.5)
        f_side, f_low = [UAf, (xf, yd)], line((xf, yd), (0.0, yd), 8)
        b_side = [UAb, (xb, yd)]
        b_low_start, low_name, cf_y, low_yb = (xb, yd), "waist", yd, yd
    elif style == "yoke":
        f_side, f_low = None, line(UAf, (0.0, UAf[1]), 8)
        b_side = None
        b_low_start, low_name, cf_y, low_yb = UAb, "yoke", UAf[1], UAb[1]
    st.update(style=style, low_name=low_name, low_yb=low_yb, cf_y=cf_y)
    # side seams: pressed open beside a side placket, overlocked where sash ties are sewn in; else the garment's type
    side_seam = "plain_open_overlocked" if cb.get("side") else ("plain_overlocked" if st.get("sash") else None)
    side_notch = [3.0] if cb.get("side") and f_side else []
    if cb.get("side"):
        st["side_open"] = dict(above=polylen(f_side) - 3.0, below=None)
    # ---- front
    sa_neck = 0.6
    edges = [Edge("neck", fr.neck, sa_neck), Edge("shoulder", fr.shoulder, SA, notches=[]),
             Edge("armhole", fr.armhole, SA, notches=[polylen(fr.armhole) * 0.55])]
    if f_side:
        edges.append(Edge("side", f_side, 1.5, seam=side_seam, notches=list(side_notch)))
    edges += [Edge(low_name, f_low, 2.0 if style == "blouse" else SA),
              Edge("cf", [(0.0, cf_y), fr.pts["CN"]], 0.0, fold=True)]
    gy0, gy1 = (8, cf_y - 6) if style == "blouse" else (fr.pts["SP"][1] + 3.0, cf_y - 2.0)
    front = Piece(T("piece.blouse_front") if style == "blouse" else T("piece.bodice_front"), ctx.code(1), edges,
                  cut=Cut(1, fold=True), fabric=ctx.g.fabric, garment=kind,
                  grain=((fr.pts["NP"][0] * 0.5 + 2, gy0), (fr.pts["NP"][0] * 0.5 + 2, gy1)))
    if style == "blouse":
        front.lines.append(("place", line((0, fr.pts["CW"][1]), (fr.pts["SW"][0], fr.pts["SW"][1]))))
        front.labels.append((T("label.waist"), (fr.pts["SW"][0] * 0.5, fr.pts["CW"][1] - 0.3), 0.35))
    elif style == "dropped_waist":
        front.lines.append(("place", line((0, fr.pts["CW"][1]), (UAf[0], fr.pts["CW"][1]))))
        front.labels.append((T("label.waist"), (UAf[0] * 0.5, fr.pts["CW"][1] - 0.3), 0.35))
    if side_notch:
        front.labels.append((T("label.left_side_opening"), (UAf[0] - 3.5, UAf[1] + 4.0), 0.3))
    if n["shape"] == "keyhole":
        slit = n["slit"]
        cny = fr.pts["CN"][1]
        front.lines.append(("place", [(0.0, cny), (0.0, cny + slit)]))
        front.labels.append((T("label.keyhole_slit", cm=slit), (1.2, cny + slit * 0.5), 0.3))
    ctx.add(front)
    # ---- back: centre back by the closure
    mode = cb["mode"]
    CNb = bk.pts["CN"]
    if mode == "buttons":
        ext, fac = cb["ext"], cb["fac"]
        bx = -(ext + fac)
        neck_b = [(bx, CNb[1])] + bk.neck
    else:
        bx = 0.0
        neck_b = bk.neck
    stand = None
    if style == "blouse":
        b_low = [b_low_start, (bx, low_yb)]
    else:
        # a dress back ends its waist edge at the button extension; the facing below it is turned in
        xe = -cb["ext"] if mode == "buttons" else 0.0
        b_low = (list(bk.waist) + ([(xe, low_yb)] if xe else [])) if style == "fitted" else line(b_low_start, (xe, low_yb), 8)
        if mode == "buttons":
            stand = Edge("facing_hem", [(xe, low_yb), (bx, low_yb)], SA, seam="enclosed")
    edges = [Edge("neck", neck_b, sa_neck), Edge("shoulder", bk.shoulder, SA),
             Edge("armhole", bk.armhole, SA, notches=[polylen(bk.armhole) * 0.5, polylen(bk.armhole) * 0.5 + 1.0])]
    if b_side:
        edges.append(Edge("side", b_side, 1.5, seam=side_seam, notches=list(side_notch)))
    edges.append(Edge(low_name, b_low, 2.0 if style == "blouse" else SA))
    if stand:
        edges.append(stand)
    if mode == "buttons":
        edges.append(Edge("facing", [(bx, low_yb), (bx, CNb[1])], 0.0))
        cut = Cut(2, mirror=True)
    elif mode == "zip":
        edges.append(Edge("cb", [(0.0, low_yb), CNb], ZIP_SA, seam="plain_open_overlocked"))
        cut = Cut(2, mirror=True)
    else:
        edges.append(Edge("cb", [(0.0, low_yb), CNb], 0.0, fold=True))
        cut = Cut(1, fold=True)
    gy0, gy1 = (8, low_yb - 6) if style == "blouse" else (bk.pts["SP"][1] + 3.0, low_yb - 2.0)
    back = Piece(T("piece.blouse_back") if style == "blouse" else T("piece.bodice_back"), ctx.code(2), edges, cut=cut,
                 fabric=ctx.g.fabric, garment=kind, grain=((UAb[0] * 0.55, gy0), (UAb[0] * 0.55, gy1)))
    n_btn = 0
    if mode == "buttons":
        back.lines.append(("fold", [(-ext, CNb[1]), (-ext, low_yb)]))
        back.lines.append(("place", [(0, CNb[1]), (0, low_yb)]))
        back.labels.append((T("label.cb"), (0.6, low_yb - 2), 0.4))
        if style == "blouse":
            n_btn = cb["buttons"] or (4 if sz.height < 140 else 5)
            # a blouse worn tucked into a skirt with a waistband: the lowest button sits BUTTON_CLEAR above the top
            # of the waistband, or of a sash worn over it (SASH_BAND wide, centred on the waistband), so no button is
            # hidden or pressed under it; else the lowest is 0.5 cm below the waist. Buttons at most BUTTON_SPACING
            # apart.
            w = skirt_waistband(ctx) or 0.0
            over = max(w, w / 2 + SASH_BAND / 2 if has_sash(ctx) else 0.0)
            span = max(bk.pts["CW"][1] - CNb[1] - (1.5 + over + BUTTON_CLEAR if over else 1.0), 2.0)
            n_btn = cb["buttons"] or max(n_btn, math.ceil(span / BUTTON_SPACING - 1e-9) + 1)
        else:
            # a dress: buttons at most BUTTON_SPACING apart over the back opening on the bodice, the first 1.5 cm
            # below the neck seam line, the last 1 cm above the waist seam line (clear of its allowance)
            n_btn = cb["buttons"] or max(4, math.ceil((low_yb - CNb[1]) / BUTTON_SPACING) + 1)
            span = low_yb - CNb[1] - 2.5
        n_btn = max(int(n_btn), 2)
        if span / (n_btn - 1) > BUTTON_SPACING + 1e-6:        # a count the user set, too far apart
            ctx.checks.append((1, False, T("check.button_spacing", cm=span / (n_btn - 1), max=BUTTON_SPACING)))
        for i in range(n_btn):
            y = CNb[1] + 1.5 + i * span / (n_btn - 1)
            # horizontal buttonhole, 12 mm: from 0.3 cm past the CB line (in the extension) into the body, so the
            # button sewn on the CB line of the other back sits at its outer end (recalled practice)
            back.marks.append(("buttonhole", (-0.3 + BUTTONHOLE / 2, y), BUTTONHOLE))
        back.note = T("note.blouse_back")
    st["n_buttons"] = n_btn
    ctx.add(back)
    if style in ("blouse", "fitted", "dropped_waist"):
        y_adj = (UAf[1] + fr.pts["CW"][1]) / 2
        adjust_line(front, y_adj)
        adjust_line(back, y_adj)
    # ---- joins, ease, girths, steps
    X = ctx.g.prefix
    if mode == "zip":
        ctx.join("seam", [(f"{X}-2", "cb", 1)], [(f"{X}-2", "cb", 1)])     # left back to right back
    if f_side:
        ctx.join("seam", [(f"{X}-1", "side", 1)], [(f"{X}-2", "side", 1)])
    ctx.join("eased", [(f"{X}-1", "shoulder", 1)], [(f"{X}-2", "shoulder", 1)])
    ctx.ease_row("chest", "chest", sz.chest, sz.chest + ease_c)
    seams_chest = (2 if f_side else 0) + (1 if mode != "fold" else 0)
    ctx.girths.append(dict(garment=ctx.g.code, measure="chest", body=sz.chest, finished=sz.chest + ease_c,
                           seams=seams_chest))
    if style != "blouse":
        low_f = polylen(f_low)
        low_b = polylen(b_low) - (cb["ext"] if mode == "buttons" else 0.0)
        girth = 2 * (low_f + low_b)      # CB to CB, without the button extensions
        st["join"] = dict(girth=girth, level=low_yb - yw_b, front=(f"{X}-1", low_name), back=(f"{X}-2", low_name))
        if style == "fitted":
            ctx.ease_row("waist", "waist", sz.waist, girth)
        elif style == "dropped_waist":
            ctx.ease_row("hip", "hip", sz.hip, girth)
        if style in ("fitted", "dropped_waist"):     # an empire or yoke seam is at chest level: the chest row covers it
            ctx.girths.append(dict(garment=ctx.g.code, measure="waist" if style == "fitted" else "hip",
                                   body=sz.waist if style == "fitted" else sz.hip, finished=girth, seams=seams_chest,
                                   check=True))
    ctx.step("stay_stitch_neck_fold" if mode == "fold" else "stay_stitch_neck", 10, pieces=[f"{X}-1", f"{X}-2"])
    ctx.step("shoulders", 30, pieces=[f"{X}-1", f"{X}-2"], joins=[((f"{X}-1", "shoulder"), (f"{X}-2", "shoulder"))])
    if style == "blouse":
        ctx.step("hem_blouse", 95, pieces=[f"{X}-1", f"{X}-2"], figure=False)


# ================================================================================================ sleeves
def _set_in(ctx, style, p):
    """Set-in sleeve with optional puff and band: the approved blouse sleeves, and the cap sleeve."""
    sz, st = ctx.sz, ctx.g.state
    fr, bk = st["fr"], st["bk"]
    X = ctx.g.prefix
    ah = polylen(fr.armhole) + polylen(bk.armhole)
    sd = block_sleeve(sz, ah, ease=EASE["blouse_sleeve_cap"], armhole_depth=fr.pts["UA"][1] - fr.pts["SP"][1])
    if style == "puff_short":
        length, puff_w, puff_h = 0.28 * sz.arm, 1.75, 3.0
    elif style == "puff_34":
        length, puff_w, puff_h = 0.72 * sz.arm, 1.6, 2.5
    elif style == "cap":
        length, puff_w, puff_h = max(0.12 * sz.arm, 4.0), 1.0, 0.0
    else:
        # long sleeve: cap top to cuff edge = arm length (shoulder point to wrist) + 1.5 cm to bend the elbow
        # (inferred); the hem line sits 0.85 cap height + length below the cap top
        length, puff_w, puff_h = sz.arm + 1.5 - p["band_w"] - 0.85 * sd.cap_h, 1.0, 0.0
    hw = sd.width * puff_w
    ch = sd.cap_h + puff_h
    top = (0.0, 0.0)
    capb = bezier((-hw, ch), (-hw * 0.6, ch * 0.9), (-hw * 0.4, -0.2), top, 22)
    capf = bezier(top, (hw * 0.4, -0.2), (hw * 0.6, ch * 0.9), (hw, ch), 22)
    yb = ch + length - (sd.cap_h * 0.15)
    if style == "cap":
        # the cap sleeve narrows a little to its hem and has a 1.5 cm double hem (no band)
        hwh = hw * 0.92
        hem_curve = bezier((hwh, yb), (hwh * 0.4, yb + 0.6), (-hwh * 0.4, yb + 0.6), (-hwh, yb), 16)
        sf, sbk = [(hw, ch), (hwh, yb)], [(-hwh, yb), (-hw, ch)]
    else:
        hem_curve = bezier((hw, yb), (hw * 0.4, yb + 1.2), (-hw * 0.4, yb + 1.2), (-hw, yb), 16)
        sf, sbk = [(hw, ch), (hw, yb)], [(-hw, yb), (-hw, ch)]
    slv = Piece(T("piece.puff_sleeve") if puff_w > 1 else (T("piece.cap_sleeve") if style == "cap" else T("piece.sleeve")),
                ctx.code(3), [
                    Edge("cap_back", capb, SA),
                    Edge("cap_front", capf, SA, notches=[polylen(capf) * 0.45]),
                    Edge("seam_front", sf, SA),
                    Edge("hem", hem_curve, 1.5 if style == "cap" else SA),
                    Edge("seam_back", sbk, SA),
                ], cut=Cut(2, mirror=True), fabric=ctx.g.fabric, garment=ctx.g.kind_name, grain=((0, ch * 0.4), (0, yb - 2)))
    slv.edges[0].notches = [polylen(capb) * 0.5, polylen(capb) * 0.5 + 1.0]
    if style == "cap":
        slv.edges[3].seam = "hem_double"
    side = next((e for e in ctx.g.pieces[0].edges if e.name == "side"), None)
    if side is not None and side.seam:          # the sleeve seam is sewn in one pass with the side seam
        slv.edges[2].seam = slv.edges[4].seam = side.seam
    if puff_w > 1:
        slv.lines.append(("gather", bezier((-hw * 0.72, ch * 0.62), (-hw * 0.3, -0.2), (hw * 0.3, -0.2), (hw * 0.72, ch * 0.62), 20)))
        slv.lines.append(("gather", line((-hw * 0.85, yb + 0.5), (hw * 0.85, yb + 0.5))))
        slv.note = T("note.puff_sleeve")
    if length > 15:
        adjust_line(slv, ch + (yb - ch) * 0.5)
    ctx.add(slv)
    kind = "gathered" if puff_w > 1 else "eased_cap"     # cap ease: seamcheck.sleeve_cap on the whole cap
    ctx.join(kind, [(f"{X}-3", "cap_front", 1)], [(f"{X}-1", "armhole", 1)])
    ctx.join(kind, [(f"{X}-3", "cap_back", 1)], [(f"{X}-2", "armhole", 1)], rev=True)
    ctx.join("seam", [(f"{X}-3", "seam_front", 1)], [(f"{X}-3", "seam_back", 1)], rev=True)
    cap = polylen(capf) + polylen(capb)
    ctx.ease_row("sleeve_cap", "armhole", ah, cap, ratio=cap / ah)
    st["sleeve"] = dict(style=style, cap=cap, armhole=ah, gathered=puff_w > 1)
    if puff_w > 1:
        ctx.step("gather_cap", 50, pieces=[f"{X}-3"])
    ctx.step("set_sleeve", 51, pieces=[f"{X}-3", f"{X}-1", f"{X}-2"],
             joins=[((f"{X}-3", "cap_front"), (f"{X}-1", "armhole")), ((f"{X}-3", "cap_back"), (f"{X}-2", "armhole"))])
    ctx.step("side_and_sleeve", 60, pieces=[f"{X}-1", f"{X}-2", f"{X}-3"],
             joins=[((f"{X}-1", "side"), (f"{X}-2", "side")), ((f"{X}-3", "seam_front"), (f"{X}-3", "seam_back"))]
             if "side" in [e.name for e in ctx.g.pieces[0].edges] else
             [((f"{X}-3", "seam_front"), (f"{X}-3", "seam_back"))])
    if style == "cap":
        ctx.step("hem_cap_sleeve", 66, pieces=[f"{X}-3"], figure=False)
        return
    # ---- band (finished band_w wide), lace sewn under the band
    band_w = p["band_w"]
    if style == "puff_short":
        band_len, loc = sz.upper_arm + EASE["band_upper_arm"], "upper_arm"
    else:
        band_len, loc = sz.wrist + EASE["band_wrist"], "wrist"
    band = rect_piece(T("piece.sleeve_band") if style != "long_cuff" else T("piece.cuff"), ctx.code(4), band_len + 2 * SA,
                      2 * band_w + 2 * SA, Cut(2), sa=0.0, fabric=ctx.g.fabric,
                      note=T("note.finished_size", l=band_len, w=band_w), grain="horizontal", garment=ctx.g.kind_name)
    band.lines.append(("fold", [(0, band_w + SA), (band_len + 2 * SA, band_w + SA)]))
    for e in band.edges:
        if e.name in ("left", "right"):      # the band ends are sewn into a ring; the folded band encloses the seam
            e.seam = "plain_enclosed"
    ctx.add(band)
    ctx.join("seam", [(band.code, "right", 1)], [(band.code, "left", 1)], rev=True)
    ctx.join("gathered", [(f"{X}-3", "hem", 1)], [(f"{X}-4", "top", 1)])
    ctx.ease_row(loc, loc, getattr(sz, loc), band_len)
    lace = "" if p.get("lace", True) else "_nolace"
    ctx.step("band_ring", 64.5, pieces=[band.code], joins=[((band.code, "right"), (band.code, "left"))])
    ctx.step("gather_sleeve_hem" + lace, 65, pieces=[f"{X}-3", band.code], joins=[((f"{X}-3", "hem"), (band.code, "top"))])
    ctx.step("sew_band" + lace, 66, pieces=[band.code], figure=False)


_BAND = Param("band_w", "cm", 2.0, 1.5, 4.0, 0.1)


@component("sleeve", "puff_short", ("dress", "blouse"), [_BAND, Param("lace", "bool", True)],
           interfaces=("armhole",), source="golden")
def draft_puff_short(ctx, p):
    _set_in(ctx, "puff_short", p)


@component("sleeve", "puff_34", ("dress", "blouse"), [_BAND, Param("lace", "bool", True)], interfaces=("armhole",),
           source="golden")
def draft_puff_34(ctx, p):
    _set_in(ctx, "puff_34", p)


@component("sleeve", "long_cuff", ("dress", "blouse"), [Param("band_w", "cm", 3.0, 2.0, 5.0, 0.1),
                                                         Param("lace", "bool", False)], interfaces=("armhole",))
def draft_long_cuff(ctx, p):
    _set_in(ctx, "long_cuff", p)


@component("sleeve", "cap", ("dress", "blouse"), [], interfaces=("armhole",))
def draft_cap(ctx, p):
    _set_in(ctx, "cap", p)


@component("sleeve", "sleeveless", ("dress",), [], interfaces=("armhole",))
def draft_sleeveless(ctx, p):
    _armhole_binding(ctx)
    X = ctx.g.prefix
    if ctx.g.state.get("style") != "yoke":
        ctx.step("side_seams", 60, pieces=[f"{X}-1", f"{X}-2"], joins=[((f"{X}-1", "side"), (f"{X}-2", "side"))])


@component("sleeve", "flutter", ("dress",), [Param("depth", "cm", 6.0, 3.0, 10.0, 0.5)], interfaces=("armhole",))
def draft_flutter(ctx, p):
    """Flutter: a half-annulus sewn over the upper armhole (front notch to back notch); the whole armhole is bound."""
    st = ctx.g.state
    fr, bk = st["fr"], st["bk"]
    X = ctx.g.prefix
    span = 0.55 * polylen(fr.armhole) + 0.5 * polylen(bk.armhole)
    r0 = span / math.pi
    r1 = r0 + p["depth"]
    inner = arc(0, 0, r0, math.pi, 2 * math.pi, 40)
    outer = arc(0, 0, r1, 2 * math.pi, math.pi, 60)
    fl = Piece(T("piece.flutter"), ctx.code(3), [
        Edge("inner", inner, 0.6, notches=[polylen(inner) / 2]),
        Edge("seam_a", [(r0, 0.0), (r1, 0.0)], 1.0),
        Edge("outer", outer, 1.0),
        Edge("seam_b", [(-r1, 0.0), (-r0, 0.0)], 1.0),
    ], cut=Cut(2), fabric=ctx.g.fabric, garment=ctx.g.kind_name, grain=((0.0, -r1 + 1.0), (0.0, -r0 - 0.5)))
    fl.edges[2].seam = "hem_rolled"
    fl.edges[1].seam = fl.edges[3].seam = "hem_rolled"
    fl.edges[0].seam = "bias_bound"
    fl.note = T("note.flutter", span=span)
    ctx.add(fl)
    st["sleeve"] = dict(style="flutter", span=span)
    ctx.join("attached", [(fl.code, "inner", 2)], [(f"{X}-1", "armhole", 2), (f"{X}-2", "armhole", 2)])
    ctx.step("flutter_hem", 48, pieces=[fl.code], figure=False)
    ctx.step("flutter_baste", 49, pieces=[fl.code, f"{X}-1", f"{X}-2"],
             joins=[((fl.code, "inner"), (f"{X}-1", "armhole"))])
    _armhole_binding(ctx)
    if st.get("style") != "yoke":
        ctx.step("side_seams", 60, pieces=[f"{X}-1", f"{X}-2"], joins=[((f"{X}-1", "side"), (f"{X}-2", "side"))])


def _armhole_binding(ctx):
    st = ctx.g.state
    fr, bk = st["fr"], st["bk"]
    L = polylen(fr.armhole) + polylen(bk.armhole) + 4.0
    ab = rect_piece(T("piece.armhole_binding"), ctx.code(10), L, 3.4, Cut(2, bias=True, text=T("cut.bias_n", n=2)), sa=0.0,
                    fabric=ctx.g.fabric, note=T("note.armhole_binding"), grain="horizontal", garment=ctx.g.kind_name)
    ctx.add(ab)
    X = ctx.g.prefix
    for e in ctx.g.pieces[0].edges + ctx.g.pieces[1].edges:
        if e.name == "armhole":
            e.seam = "bias_bound"
            e.sa = 0.6
    ctx.join("attached", [(ab.code, "top", 2)], [(f"{X}-1", "armhole", 2), (f"{X}-2", "armhole", 2)])
    ctx.step("bind_armholes", 62, pieces=[ab.code, f"{X}-1", f"{X}-2"], joins=[((ab.code, "top"), (f"{X}-1", "armhole"))])


# ================================================================================================ neckline finish and collars
@component("neckline", "round", ("dress", "blouse"))
def draft_round(ctx, p):
    _neck_finish(ctx)


@component("neckline", "keyhole", ("dress", "blouse"))
def draft_keyhole(ctx, p):
    X = ctx.g.prefix
    st = ctx.g.state
    slit = st["neck"]["slit"]
    fc = rect_piece(T("piece.keyhole_facing"), ctx.code(22), 6.0, slit + 3.0, Cut(1), sa=0.0, fabric=ctx.g.fabric,
                    note=T("note.keyhole_facing", cm=slit), garment=ctx.g.kind_name)
    fc.lines.append(("place", [(3.0, 0.0), (3.0, slit)]))
    ctx.add(fc)
    ctx.step("keyhole", 38, pieces=[fc.code, f"{X}-1"], values=dict(piece=fc.code))
    _neck_finish(ctx)
    ctx.step("keyhole_button", 98, figure=False)


@component("neckline", "square", ("dress", "blouse"))
def draft_square(ctx, p):
    _neck_finish(ctx)


@component("neckline", "v", ("dress", "blouse"))
def draft_v(ctx, p):
    _neck_finish(ctx)


@component("neckline", "boat", ("dress", "blouse"))
def draft_boat(ctx, p):
    _neck_finish(ctx)


@component("neckline", "sweetheart", ("dress",))
def draft_sweetheart(ctx, p):
    _neck_finish(ctx)


def _neck_finish(ctx):
    st = ctx.g.state
    n, cb = st["neck"], st["cb"]
    fr, bk = st["fr"], st["bk"]
    X = ctx.g.prefix
    lf, lb = neck_lengths(fr, bk)
    ends = 2 * (cb["ext"] + cb["fac"]) if cb["mode"] == "buttons" else (2 * ZIP_SA if cb["mode"] == "zip" else 0.0)
    if n["finish"] == "binding":
        neck_len = 2 * (lf + lb) + ends + 4
        nb = rect_piece(T("piece.neck_binding"), ctx.code(5), neck_len, 3.4, Cut(1, bias=True), sa=0.0,
                        fabric=ctx.g.fabric, note=T("note.neck_binding"), grain="horizontal", garment=ctx.g.kind_name)
        ctx.add(nb)
        ctx.join("attached", [(f"{X}-5", "top", 1)], [(f"{X}-1", "neck", 2), (f"{X}-2", "neck", 2)])
        key = {"flat": "bind_neck_collar", "frill": "bind_neck_frill"}.get(ctx.ctype("collar"), "bind_neck")
        if cb["mode"] != "buttons":
            key = "bind_neck_plain" if key == "bind_neck" else key + "_plain"
        ctx.step(key, 40 + _late(ctx), pieces=[nb.code, f"{X}-1", f"{X}-2"],
                 joins=[((nb.code, "top"), (f"{X}-1", "neck")), ((nb.code, "top"), (f"{X}-2", "neck"))])
    else:
        depth = min(_facing_depth(ctx.g.pieces[i], draft) for i, draft in enumerate((fr, bk)))
        for i, (draft, nm, code) in enumerate(((fr, "front", 8), (bk, "back", 9))):
            fc = _facing(ctx, ctx.g.pieces[i], draft, nm, ctx.code(code), back=i == 1, depth=depth)
            ctx.add(fc)
        for e in ctx.g.pieces[0].edges + ctx.g.pieces[1].edges:
            if e.name == "neck":
                e.seam = "bagged"
        ctx.join("seam", [(f"{X}-8", "shoulder", 1)], [(f"{X}-9", "shoulder", 1)])
        ctx.join("attached", [(f"{X}-8", "neck", 2), (f"{X}-9", "neck", 2)], [(f"{X}-1", "neck", 2), (f"{X}-2", "neck", 2)])
        ctx.step("facing_shoulders", 39 + _late(ctx), pieces=[f"{X}-8", f"{X}-9"],
                 joins=[((f"{X}-8", "shoulder"), (f"{X}-9", "shoulder"))])
        key = {"buttons": "face_neck_buttons", "zip": "face_neck_zip"}.get(cb["mode"], "face_neck")
        ctx.step(key, 40 + _late(ctx), pieces=[f"{X}-8", f"{X}-1"], joins=[((f"{X}-8", "neck"), (f"{X}-1", "neck"))],
                 values=dict(shape=n["shape"]))
    st["neck_len"] = 2 * (lf + lb)


def _late(ctx):
    """Phase offset of the collar and neckline steps: with a centre-back zip they come after the zip (phase 85),
    because the zip goes in before the neckline is finished."""
    return 50 if ctx.g.state["cb"]["mode"] == "zip" else 0


def _facing_depth(body, draft, depth=5.0):
    """Facing depth (cm): `depth`, less where the shoulder seam or the lower edge of the bodice piece is closer to the
    neckline (1 cm clear of the armhole end of the shoulder, 1.5 cm clear of the lower edges), at least 2 cm."""
    neck_ls = LineString(draft.neck)
    shoulder = polylen([draft.pts["NP"], draft.pts["SP"]])
    lower = [e for e in body.edges if e.name not in ("neck", "shoulder", "cf", "cb", "facing", "facing_hem")]
    room = min(neck_ls.distance(LineString(e.pts)) for e in lower) if lower else depth + 1.5
    return max(2.0, min(depth, shoulder - 1.0, room - 1.5))


def _facing(ctx, body, draft, nm, code, back=False, depth=5.0):
    """Shaped neck facing: the part of the bodice piece `body` within `depth` cm of the neckline (less where the
    shoulder or the lower edge is closer), from the centre line to the shoulder seam. Cut on the fold at the centre,
    or in two with a centre-back zip (seam allowance) or back buttons (raw edge under the button facing)."""
    from shapely.geometry import box
    cb = ctx.g.state["cb"]
    neck = list(draft.neck)                                    # centre -> neck point
    NP, SP = draft.pts["NP"], draft.pts["SP"]
    neck_ls = LineString(neck)
    outline = Polygon(body.outline()).buffer(0)
    shoulder = LineString([NP, SP])
    d = depth
    region = outline.intersection(neck_ls.buffer(d, join_style="round")).intersection(box(0.0, -100.0, 100.0, 100.0))
    if region.geom_type != "Polygon":
        region = max(region.geoms, key=lambda g: g.area)

    def reach(a, b):
        """The point on the segment a -> b at distance d from the neckline (bisection)."""
        lo, hi = 0.0, 1.0
        for _ in range(50):
            t = (lo + hi) / 2
            q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            lo, hi = (t, hi) if neck_ls.distance(Point(q)) < d else (lo, t)
        return (a[0] + (b[0] - a[0]) * lo, a[1] + (b[1] - a[1]) * lo)

    Q = reach(NP, SP)
    B = reach(neck[0], (0.0, neck[0][1] + d + 0.5))
    ring = list(region.exterior.coords)[:-1]

    def on_boundary(q):
        return (neck_ls.distance(Point(q)) < 1e-3 or abs(q[0]) < 1e-3 or shoulder.distance(Point(q)) < 1e-3)

    flags = [not on_boundary(q) for q in ring]
    k0 = next(i for i in range(len(ring)) if flags[i] and not flags[i - 1])    # start of the free (outer) run
    run = []
    i = k0
    while flags[i % len(ring)] and len(run) < len(ring):
        run.append(ring[i % len(ring)])
        i += 1
    if math.hypot(run[0][0] - Q[0], run[0][1] - Q[1]) > math.hypot(run[-1][0] - Q[0], run[-1][1] - Q[1]):
        run.reverse()
    outer = [tuple(Q)] + [tuple(q) for q in run] + [tuple(B)]
    zip_cb = back and cb["mode"] == "zip"
    btn_cb = back and cb["mode"] == "buttons"
    fold = not (zip_cb or btn_cb)
    centre_edge = Edge("cb" if back else "cf", [tuple(B), neck[0]], ZIP_SA if zip_cb else 0.0, fold=fold,
                       seam="enclosed" if zip_cb else ("facing_edge_overlocked" if btn_cb else None))
    edges = [centre_edge,
             Edge("neck", neck, 0.6, seam="bagged"),
             Edge("shoulder", [NP, tuple(Q)], SA, seam="plain_open_overlocked"),
             Edge("outer", outer, 0.0, seam="facing_edge_overlocked")]
    gx = min(1.5, NP[0] * 0.3)
    p = Piece(T(f"piece.neck_facing_{nm}"), code, edges,
              cut=Cut(1, fold=True) if fold else Cut(2, mirror=True), fabric=ctx.g.fabric, garment=ctx.g.kind_name,
              grain=((gx, neck[0][1] + 0.4), (gx, max(neck[0][1] + 1.0, B[1] - 0.4))))
    if btn_cb:
        p.note = T("note.neck_facing_buttons")
    return p


def _neck_beyond_cb(ctx):
    """Length (cm) of the two back neck edges beyond the CB lines: the button extensions and facings, which a collar
    that ends at CB does not cover."""
    cb = ctx.g.state["cb"]
    return 2 * (cb["ext"] + cb["fac"]) if cb["mode"] == "buttons" else 0.0


@component("collar", "none", ("dress", "blouse"), [], interfaces=("neck",), source="golden")
def draft_collar_none(ctx, p):
    pass


@component("collar", "flat", ("dress", "blouse"), [], interfaces=("neck",), source="golden",
           needs={"neckline": ("round", "keyhole")})
def draft_collar_flat(ctx, p):
    st = ctx.g.state
    X = ctx.g.prefix
    pc = G.flat_collar(ctx.sz, X, st["fr"], st["bk"])
    pc.garment = ctx.g.kind_name
    if ctx.g.kind == "dress":
        for e, t in zip(pc.edges, ("bias_bound", "bagged", "bagged")):
            e.seam = t
    ctx.add(pc)
    ctx.join("attached", [(f"{X}-6", "neck", 2)], [(f"{X}-1", "neck", 2), (f"{X}-2", "neck", 2)],
             outside_b=_neck_beyond_cb(ctx))
    late = _late(ctx)
    ctx.step("collar_make", 37 + late, pieces=[pc.code])
    place = ("collar_place_dress" if ctx.g.kind == "dress" else "collar_place") if st["cb"]["mode"] == "buttons" \
        else "collar_place_open"
    ctx.step(place, 38 + late,
             pieces=[pc.code, f"{X}-1", f"{X}-2"],
             joins=[((pc.code, "neck"), (f"{X}-1", "neck")), ((pc.code, "neck"), (f"{X}-2", "neck"))])
    ctx.step("collar_baste", 39 + late, pieces=[pc.code], figure=False)


@component("collar", "frill", ("dress", "blouse"), [Param("depth", "cm", 4.0, 2.5, 7.0, 0.5),
                                                     Param("ratio", "ratio", 1.8, 1.5, 2.5, 0.1)],
           interfaces=("neck",), needs={"neckline": ("round", "keyhole", "square", "v", "sweetheart")})
def draft_collar_frill(ctx, p):
    st = ctx.g.state
    X = ctx.g.prefix
    lf, lb = neck_lengths(st["fr"], st["bk"])
    L = 2 * (lf + lb) * p["ratio"]
    fr_ = G.ruffle(ctx.code(6), T("piece.frill_collar"), L, p["depth"], ctx.g.fabric, hem=1.0,
                   panels=max(1, math.ceil(L / 130.0)))
    fr_.garment = ctx.g.kind_name
    if fr_.cut_rec.n == 1:
        # notches at the shoulder seams and at the centre opposite the opening (CF, or CB for a keyhole)
        a, b = (lf, lb) if st["cb"]["mode"] == "fold" else (lb, lf)
        fr_.edges[0].notches = [SA + L * f for f in (a / (2 * (a + b)), 0.5, (a + 2 * b) / (2 * (a + b)))]
    fr_.edges[0].seam = "gathered_overlocked"
    fr_.edges[2].seam = "hem_rolled"
    ctx.add(fr_)
    # the strip's end and panel-join allowances are not gathered onto the neckline
    ends = fr_.cut_rec.n * polylen(fr_.edges[0].pts) - L
    ctx.join("gathered", [(fr_.code, "top", fr_.cut_rec.n)], [(f"{X}-1", "neck", 2), (f"{X}-2", "neck", 2)],
             outside_b=_neck_beyond_cb(ctx), outside_a=max(0.0, ends))
    ctx.step("frill_collar", 38 + _late(ctx), pieces=[fr_.code, f"{X}-1"], joins=[((fr_.code, "top"), (f"{X}-1", "neck"))],
             values=dict(ratio=p["ratio"]))
    st["collar_len"] = L


# ================================================================================================ waist treatments (dress)
@component("waist", "plain", ("dress",), [], interfaces=("waist",))
def draft_waist_plain(ctx, p):
    ctx.g.state["waist"] = dict(type="plain")


@component("waist", "inset_band", ("dress",), [Param("width", "cm", 3.0, 2.0, 6.0, 0.5)], interfaces=("waist",))
def draft_waist_band(ctx, p):
    st = ctx.g.state
    j = st["join"]
    cb = st["cb"]
    extra = 2 * cb["ext"] if cb["mode"] == "buttons" else 0.0
    L = j["girth"] + extra
    wb = rect_piece(T("piece.inset_band"), ctx.code(11), L, p["width"], Cut(2), sa=SA, fabric=ctx.g.fabric,
                    note=T("note.inset_band", l=L, w=p["width"]), grain="horizontal", garment=ctx.g.kind_name)
    # notches at the side seams and CF (from the CB end), or at CF, the right side seam and CB (from the left side)
    X = ctx.g.prefix
    lf = polylen(ctx.g.pieces[0].edge(j["front"][1]).pts)
    lb = polylen(ctx.g.pieces[1].edge(j["back"][1]).pts) - (cb["ext"] if cb["mode"] == "buttons" else 0.0)
    if cb["mode"] == "fold":
        pos = [lf, 2 * lf, 2 * lf + lb]
    else:
        e0 = extra / 2
        pos = [e0 + lb, e0 + lb + lf, e0 + lb + 2 * lf]
    wb.edges[0].notches = pos
    wb.edges[2].notches = [L - x for x in reversed(pos)]
    wb.edges[0].seam = wb.edges[2].seam = "plain_overlocked"
    wb.edges[1].seam = wb.edges[3].seam = "enclosed"      # the ends finish at the opening (CB, or the side placket)
    ctx.add(wb)
    st["waist"] = dict(type="waistband", code=wb.code, width=p["width"])
    ctx.join("seam", [(f"{X}-1", j["front"][1], 2), (f"{X}-2", j["back"][1], 2)], [(wb.code, "top", 1)])
    ctx.step("inset_band", 78, pieces=[wb.code, f"{X}-1"], joins=[((wb.code, "top"), (f"{X}-1", j["front"][1]))])
    ctx.step("inset_band_lining", 79.5, pieces=[wb.code], figure=False)


@component("waist", "sash", ("dress",), [Param("width", "cm", 6.0, 3.0, 10.0, 0.5),
                                         Param("free_end", "cm", 30.0, 15.0, TIE_MAX, 1.0)], interfaces=("side",))
def configure_waist_sash(ctx, p):
    ctx.g.state["sash"] = True


@component("waist", "sash", ("dress",))
def draft_waist_sash(ctx, p):
    """Two ties set into the side seams at the waist, tied in a bow at the centre back. The free end, untied and
    measured from the tie point (CB), is at most 35 cm."""
    st = ctx.g.state
    j = st["join"]
    back_half = j["girth"] / 4.0
    L = back_half + p["free_end"]
    tie = rect_piece(T("piece.sash_tie"), ctx.code(12), L + 2.0, 2 * p["width"] + 2 * SA, Cut(2), sa=0.0,
                     fabric=ctx.g.fabric, note=T("note.sash_tie", l=L, w=p["width"], free=p["free_end"]),
                     grain="horizontal", garment=ctx.g.kind_name)
    tie.lines.append(("fold", [(0.0, p["width"] + SA), (L + 2.0, p["width"] + SA)]))
    ctx.add(tie)
    ctx.ties.append(dict(piece=tie.code, free=p["free_end"]))
    st["waist"] = dict(type="plain")
    ctx.step("sash_ties", 59, pieces=[tie.code], values=dict(free=p["free_end"]))


@component("waist", "elastic_casing", ("dress",), [Param("elastic", "cm", 1.0, 0.6, 2.0, 0.1)], interfaces=("waist",),
           excludes={"closure": ("back_zip",), "bodice": ("dropped_waist",)})
def configure_waist_elastic(ctx, p):
    ctx.g.state["elastic"] = True


@component("waist", "elastic_casing", ("dress",))
def draft_waist_elastic(ctx, p):
    st = ctx.g.state
    j = st["join"]
    w = p["elastic"] + 0.6
    # elastic = body girth at the seam - 4 cm; an empire seam sits between chest and waist (inferred)
    sz = ctx.sz
    body = sz.waist
    if st["style"] == "empire":
        f = ctx.comp("bodice")[1]["level"]
        body = sz.chest + f * (sz.waist - sz.chest)
    el = float(round(body - 4.0))
    cs = rect_piece(T("piece.casing"), ctx.code(13), j["girth"] + 2.0, w + 2 * SA, Cut(1), sa=0.0, fabric=ctx.g.fabric,
                    note=T("note.casing", e=p["elastic"], l=el), grain="horizontal", garment=ctx.g.kind_name)
    ctx.add(cs)
    st["waist"] = dict(type="elastic", elastic=el)
    ctx.step("casing" if st["cb"]["mode"] == "fold" else "casing_open", 80, pieces=[cs.code],
             values=dict(e=p["elastic"] * 10, l=el))


# ================================================================================================ skirts
_LENGTH = Param("length", "choice", "midi", choices=["knee", "midi", "tea"])


def garment_length(ctx):
    """Finished length from the natural waist to the hem of the garment's skirt (cm)."""
    if ctx.g.kind == "skirt":
        return ctx.skirt_length
    return skirt_length(ctx.sz, ctx.comp("skirt")[1].get("length", "midi"))


def _dress_opening(ctx):
    """(where, cm) of the opening below the waist seam: cb_buttons, cb_zip, side (dress closures), or cb (the placket
    of a skirt garment)."""
    if ctx.g.kind == "skirt":
        c, v = ctx.comp("closure")
        return "cb", (v.get("opening") if c else None) or OPENING
    cb = ctx.g.state["cb"]
    return {"buttons": "cb_buttons", "zip": "cb_zip"}.get(cb["mode"], "side"), cb["below"]


def _skirt_target(ctx):
    """(join girth or None, length of the skirt piece from its top edge, finished length from the waist)."""
    st = ctx.g.state
    L = garment_length(ctx)
    hem = st.get("hem_cut", 0.0)
    if ctx.g.kind == "dress":
        j = st["join"]
        return j["girth"], L - j["level"] - hem, L
    return None, L - hem, L


def _dress_skirt_join(ctx, pieces_edges, kind):
    st = ctx.g.state
    X = ctx.g.prefix
    j = st["join"]
    w = st.get("waist", {})
    if st["cb"]["mode"] == "buttons" and kind == "seam":
        kind = "attached"         # the button extensions overlap above the skirt placket: seamcheck.waist compares
    if w.get("type") == "waistband":
        ctx.join(kind, pieces_edges, [(w["code"], "bottom", 1)])
        ctx.step("skirt_to_band", 79, pieces=[w["code"]] + [c for c, _, _ in pieces_edges],
                 joins=[((pieces_edges[0][0], pieces_edges[0][1]), (w["code"], "bottom"))])
    else:
        ctx.join(kind, pieces_edges, [(f"{X}-1", j["front"][1], 2), (f"{X}-2", j["back"][1], 2)])
        ctx.step("skirt_to_bodice", 79, pieces=[f"{X}-1"] + [c for c, _, _ in pieces_edges],
                 joins=[((pieces_edges[0][0], pieces_edges[0][1]), (f"{X}-1", j["front"][1]))])


@component("skirt", "circle", ("dress", "skirt"), [_LENGTH, Param("fraction", "fraction", 1.0, 0.25, 1.0, 0.25),
                                                   Param("hem", "cm", 1.0, 1.0, 3.0, 0.5)],
           interfaces=("waist", "hem"), source="golden")
def draft_circle(ctx, p):
    sz, st = ctx.sz, ctx.g.state
    girth, length, L = _skirt_target(ctx)
    if ctx.g.kind == "skirt":
        bands = [(round(L * b["ratio"], 1), b["fabric"]) for b in p["bands"]] if p.get("bands") else None
        ps = G.circle_skirt_quarters(sz, ctx.g.prefix, length, ctx.g.fabric, bands=bands, hem=p["hem"],
                                     fraction=p["fraction"])
    else:
        bands = None
        ps = G.circle_skirt_quarters(sz, f"{ctx.g.prefix}-S", length, ctx.g.fabric, hem=p["hem"],
                                     waist_len=girth - CIRCLE_STRETCH, fraction=p["fraction"])
    for q in ps:
        if ctx.g.kind == "dress":
            q.edges[0].seam = "plain_overlocked"          # seamed to the bodice, not enclosed in a waistband
        ctx.add(q)
    qs = ps
    for i, q in enumerate(qs):
        ctx.join("seam", [(q.code, "seam_a", 1)], [(q.code, "seam_b", 1)], rev=True)
        if i + 1 < len(qs):
            ctx.join("seam", [(q.code, "join_out", 1)], [(qs[i + 1].code, "join_in", 1)], rev=True)
    n = qs[0].cut_rec.n
    st["skirt"] = dict(type="circle", top=(qs[0].code, "waist", n), hem=(qs[-1].code, "hem", n),
                       waist_len=n * polylen(qs[0].edge("waist").pts), panels=n)
    ctx.g.finished_length = L
    if ctx.g.kind == "skirt":
        ctx.ease_row("waist", "waist", sz.waist, n * polylen(qs[0].edge("waist").pts), garment="circle_skirt")
    codes = [q.code for q in qs]
    ctx.step("circle_cut" if n == 4 else "circle_cut_n", 5, pieces=codes, figure=False, values=dict(n=n))
    ctx.step("circle_stay", 11, pieces=codes[:1])
    if len(qs) > 1:
        ctx.step("circle_bands", 69, pieces=codes,
                 joins=[((a.code, "join_out"), (b.code, "join_in")) for a, b in zip(qs, qs[1:])])
    key, cm = "circle_seams", OPENING
    if ctx.g.kind == "dress":
        where, cm = _dress_opening(ctx)
        key = {"cb_zip": "circle_seams_zip", "side": "circle_seams_side"}.get(where, key)
    if n != 4:                                            # a part circle: the seams are not at CF, CB and the sides
        key = {"circle_seams": "circle_seams_n", "circle_seams_zip": "circle_seams_n_zip",
               "circle_seams_side": "circle_seams_n_side"}[key]
    ctx.step(key, 70, pieces=codes, joins=[((q.code, "seam_a"), (q.code, "seam_b")) for q in qs], values=dict(cm=cm, n=n))
    ctx.step("circle_hang", 92, figure=False)
    ctx.step("circle_mark_hem", 93, figure=False)
    ctx.step("circle_hem", 95, pieces=[qs[-1].code], figure=False)
    if ctx.g.kind == "dress":
        _dress_skirt_join(ctx, [(qs[0].code, "waist", n)], "attached")   # bias eased in: seamcheck.waist


@component("skirt", "gathered", ("dress", "skirt"), [_LENGTH, Param("ratio", "ratio", 2.2, 1.5, 3.0, 0.1),
                                                     Param("hem", "cm", 4.0, 2.0, 6.0, 0.5)],
           interfaces=("waist", "hem"), source="golden")
def draft_gathered(ctx, p):
    sz, st = ctx.sz, ctx.g.state
    girth, length, L = _skirt_target(ctx)
    if ctx.g.kind == "skirt":
        name = T(f"piece.{p['name']}") if p.get("name") else None
        ps = G.gathered_skirt(sz, ctx.g.prefix, length, p["ratio"], ctx.g.fabric, hem=p["hem"], panels=int(p.get("panels", 2)),
                              name=name)
    else:
        total = p["ratio"] * girth
        panels = max(2, math.ceil(total / 137.0))
        ruffle = ctx.ctype("hem") == "ruffle"
        ps = G.gathered_skirt(sz, f"{ctx.g.prefix}-S", length, p["ratio"], ctx.g.fabric, hem=SA if ruffle else p["hem"],
                              panels=panels, waist_len=girth)
        if ruffle:
            ps[0].edges[2].seam = "plain_overlocked"
        # the opening of the dress: a seam at the left side, a slit at the CB notch (placket), or a CB seam (zip)
        where, cm = _dress_opening(ctx)
        pc0 = ps[0]
        h = polylen(pc0.edges[1].pts)
        pc0.labels = [lb for lb in pc0.labels if getattr(lb[0], "code", None) != "label.side_opening_notch"]
        xc = pc0.edges[0].notches[0]
        if where == "side":
            pc0.edges[1].notches = [SA + cm]
            pc0.edges[3].notches = [h - SA - cm]
            pc0.labels.insert(0, (T("label.side_opening_notch", cm=cm), (xc, SA + 3.0), 0.3))
        else:
            pc0.edges[1].notches = pc0.edges[3].notches = []
            depth = SA + cm if where == "cb_buttons" else h
            pc0.lines.append(("place", [(xc, 0.0), (xc, depth)]))
            pc0.labels.insert(0, (T("label.cb_slit" if where == "cb_buttons" else "label.cb_cut", cm=cm),
                                  (xc + 0.4, SA + 3.0), 0.3))
    pc = ps[0]
    if ctx.g.kind == "dress":
        pc.edges[0].seam = "gathered_overlocked"
    ctx.add(pc)
    ctx.join("seam", [(pc.code, "right", 1)], [(pc.code, "left", 1)], rev=True)
    n = pc.cut_rec.n
    st["skirt"] = dict(type="gathered", top=(pc.code, "top", n), hem=(pc.code, "bottom", n), panels=n,
                       waist_len=n * (pc.bounds(with_sa=False)[2] - pc.bounds(with_sa=False)[0] - 3.0), ratio=p["ratio"])
    ctx.g.finished_length = L
    if ctx.g.kind == "skirt":
        # two panels: the seams are at the sides (panel centres at CF and CB), and the placket is in one of them
        st["opening_at"] = "side" if n == 2 else "cb"
        x0, _, x1, _ = pc.bounds(with_sa=False)
        total = (x1 - x0 - 3.0) * n
        ctx.ease_row("gathers", "waist", sz.waist, total, ratio=total / (sz.waist + EASE["skirt_waist"]), garment="gathered_skirt")
    key, cm = ("gathered_seams" if n == 2 else "gathered_seams_n"), OPENING
    if ctx.g.kind == "dress":
        where, cm = _dress_opening(ctx)
        key = {"cb_buttons": "gathered_seams_cb_slit", "cb_zip": "gathered_seams_cb_zip"}.get(where, key)
    ctx.step(key, 70, pieces=[pc.code], joins=[((pc.code, "right"), (pc.code, "left"))], values=dict(cm=cm, n=n))
    if not (ctx.g.kind == "dress" and ctx.ctype("hem") == "ruffle"):     # a ruffle is sewn to the hem edge
        ctx.step("gathered_hem", 95 if ctx.g.kind == "dress" else 71, pieces=[pc.code], figure=False,
                 values=dict(cm=p["hem"]))
    ctx.step("gather_rows", 72, pieces=[pc.code], values=dict(ratio=p["ratio"]))
    if ctx.g.kind == "skirt":
        ctx.step("gathered_fullness", 87.5, pieces=[pc.code], figure=False)   # before waistband_sew (88)
    if ctx.g.kind == "dress":
        _dress_skirt_join(ctx, [(pc.code, "top", n)], "gathered")


@component("skirt", "gored", ("dress", "skirt"), [_LENGTH, Param("gores", "count", 6, 4, 12, 1),
                                                  Param("hem_flare", "ratio", 2.4, 1.5, 3.0, 0.1)],
           interfaces=("waist", "hem"), source="golden")
def draft_gored(ctx, p):
    sz, st = ctx.sz, ctx.g.state
    girth, length, L = _skirt_target(ctx)
    gores = int(p["gores"])
    if ctx.g.kind == "skirt":
        ps = G.gored_skirt(sz, ctx.g.prefix, length, gores, p["hem_flare"], ctx.g.fabric)
        wl = sz.waist + EASE["skirt_waist"]
    else:
        ps = G.gored_skirt(sz, f"{ctx.g.prefix}-S", length, gores, p["hem_flare"], ctx.g.fabric, waist_len=girth)
        wl = girth
    pc = ps[0]
    if ctx.g.kind == "dress":
        pc.edges[0].seam = "plain_overlocked"
    if ctx.ctype("hem") in (None, "plain"):
        pc.edges[2].seam = "hem_double"
    ctx.add(pc)
    ctx.join("seam", [(pc.code, "seam_r", 1)], [(pc.code, "seam_l", 1)], rev=True)
    st["skirt"] = dict(type="gored", top=(pc.code, "waist", gores), hem=(pc.code, "hem", gores), panels=gores,
                       hem_girth=wl * p["hem_flare"], waist_len=gores * polylen(pc.edge("waist").pts))
    ctx.g.finished_length = L
    if ctx.g.kind == "skirt":
        ctx.ease_row("waist", "waist", sz.waist, sz.waist + EASE["skirt_waist"], garment="gored_skirt")
    ctx.step("gored_seams", 70, pieces=[pc.code], joins=[((pc.code, "seam_r"), (pc.code, "seam_l"))],
             values=dict(n=gores, cm=_dress_opening(ctx)[1] if ctx.g.kind == "dress" else OPENING))
    if ctx.ctype("hem") in (None, "plain"):
        ctx.step("gored_hem", 95, pieces=[pc.code], figure=False)
    if ctx.g.kind == "dress":
        _dress_skirt_join(ctx, [(pc.code, "waist", gores)], "seam")


@component("skirt", "a_line", ("dress", "skirt"), [_LENGTH, Param("hem_flare", "ratio", 1.6, 1.2, 2.2, 0.1),
                                                   Param("hem", "cm", 2.0, 1.0, 4.0, 0.5)], interfaces=("waist", "hem"))
def draft_a_line(ctx, p):
    """A-line skirt in a front and a back panel; the back has a centre seam when the closure opens there. In a dress
    the front and back waist match the bodice front and back, so the side seams meet."""
    sz, st = ctx.sz, ctx.g.state
    girth, length, L = _skirt_target(ctx)
    where, cm = _dress_opening(ctx)
    cb_seam = where in ("cb_buttons", "cb_zip", "cb")
    if girth is None:
        girth = sz.waist + EASE["skirt_waist"]
        qs = (girth / 4.0, girth / 4.0)
    else:
        j, cb = st["join"], st["cb"]
        lf = polylen(ctx.g.pieces[0].edge(j["front"][1]).pts)
        lb = polylen(ctx.g.pieces[1].edge(j["back"][1]).pts) - (cb["ext"] if cb["mode"] == "buttons" else 0.0)
        qs = (lf * girth / (2 * (lf + lb)), lb * girth / (2 * (lf + lb)))
    out = []
    for i, (nm, code) in enumerate((("front", "S-1"), ("back", "S-2"))):
        q = qs[i]
        dx = q * (p["hem_flare"] - 1.0)
        hem_c = bezier((q + dx, length), ((q + dx) * 0.6, length + 0.6), ((q + dx) * 0.3, length + 0.8), (0.0, length + 0.8), 12)
        back_seam = i == 1 and cb_seam
        side = Edge("side", [(q, 0.4), (q + dx, length)], 1.5, seam="plain_open_overlocked")
        if where == "side":
            side.notches = [cm]
        edges = [Edge("waist", bezier((0.0, 0.0), (q * 0.4, 0.0), (q * 0.8, 0.05), (q, 0.4), 8), SA,
                      seam="plain_overlocked" if ctx.g.kind == "dress" else "enclosed"),
                 side,
                 Edge("hem", hem_c, p["hem"]),
                 Edge("cb" if i else "cf", [(0.0, length + 0.8), (0.0, 0.0)], 1.5 if back_seam else 0.0, fold=not back_seam,
                      seam="plain_open_overlocked" if back_seam else None)]
        pc = Piece(T(f"piece.a_line_{nm}"), f"{ctx.g.prefix}-{code}", edges,
                   cut=Cut(2, mirror=True) if back_seam else Cut(1, fold=True), fabric=ctx.g.fabric,
                   garment=ctx.g.kind_name, grain=((q * 0.4, 3.0), (q * 0.4, length - 3.0)))
        if back_seam:
            pc.edges[3].notches = [polylen(pc.edges[3].pts) - cm]
        pc.edges[2].seam = "hem_double"
        adjust_line(pc, length * 0.45)
        out.append(pc)
        ctx.add(pc)
    ctx.join("seam", [(out[0].code, "side", 1)], [(out[1].code, "side", 1)])
    if cb_seam:
        ctx.join("seam", [(out[1].code, "cb", 1)], [(out[1].code, "cb", 1)])
    hem_ruffle = ctx.ctype("hem") == "ruffle"
    if hem_ruffle:
        for pc in out:
            pc.edges[2].seam = "plain_overlocked"
            pc.edges[2].sa = SA
    st["skirt"] = dict(type="a_line", top=(out[0].code, "waist", 2), tops=[(pc.code, "waist", 2) for pc in out], hem=[(out[0].code, "hem", 2), (out[1].code, "hem", 2)], panels=2,
                       waist_len=2 * (polylen(out[0].edge("waist").pts) + polylen(out[1].edge("waist").pts)))
    ctx.g.finished_length = L
    ctx.step("a_line_seams" if cb_seam else ("a_line_seams_side" if where == "side" else "a_line_seams_fold"), 70,
             pieces=[out[0].code, out[1].code], values=dict(cm=cm),
             joins=[((out[0].code, "side"), (out[1].code, "side"))] + ([((out[1].code, "cb"), (out[1].code, "cb"))]
                                                                        if cb_seam else []))
    if not hem_ruffle:
        ctx.step("a_line_hem", 95, pieces=[out[0].code], figure=False, values=dict(cm=p["hem"]))
    if ctx.g.kind == "dress":
        _dress_skirt_join(ctx, [(out[0].code, "waist", 2), (out[1].code, "waist", 2)], "seam")


@component("skirt", "tiered", ("dress", "skirt"), [_LENGTH, Param("tiers", "count", 3, 2, 3, 1),
                                                   Param("ratio", "ratio", 1.5, 1.3, 2.0, 0.1),
                                                   Param("hem", "cm", 2.0, 1.0, 3.0, 0.5)], interfaces=("waist", "hem"))
def draft_tiered(ctx, p):
    """Tiered skirt: tier 1 is gathered to the waist (or yoke) by `ratio`, each next tier to the tier above by the
    same ratio. Tier depths grow down the skirt (0.28, 0.33, 0.39 of the length for three tiers). The opening runs
    into tier 1 at one of its seams (CB, or the left side)."""
    sz, st = ctx.sz, ctx.g.state
    girth, length, L = _skirt_target(ctx)
    if girth is None:
        girth = sz.waist + EASE["skirt_waist"]
    where, cm = _dress_opening(ctx)
    n = int(p["tiers"])
    fr_ = [0.28, 0.33, 0.39] if n == 3 else [0.45, 0.55]
    w = girth
    prev = None
    codes = []
    for i in range(n):
        w = w * p["ratio"]
        depth = length * fr_[i]
        panels = max(2, math.ceil(w / 137.0))
        last = i == n - 1
        h = depth + SA + (p["hem"] if last else SA)
        pc = rect_piece(T("piece.tier", n=i + 1), f"{ctx.g.prefix}-S-{i + 1}", w / panels + 2 * 1.5,
                        h, Cut(panels), sa=0.0, fabric=ctx.g.fabric,
                        note=T("note.tier", ratio=p["ratio"], l=w), garment=ctx.g.kind_name)
        pc.lines.append(("gather", [(1.5, SA + 0.6), (w / panels + 1.5, SA + 0.6)]))
        pc.edges[1].seam = pc.edges[3].seam = "plain_overlocked"
        pc.edges[0].seam = "gathered_overlocked"
        pc.edges[2].seam = "hem_double" if last else "gathered_overlocked"
        if i == 0:
            ctx.checks.append((3, depth - cm >= 2.0 - 1e-9, T("check.tier_opening", cm=cm, depth=depth)))
            pc.edges[1].notches = [SA + cm]                   # opening stop, on the open seam only
            pc.edges[3].notches = [h - SA - cm]
            pc.labels.append((T("label.opening_notch", cm=cm), (w / panels / 2, SA + 3.0), 0.3))
        ctx.add(pc)
        codes.append(pc.code)
        ctx.join("seam", [(pc.code, "right", 1)], [(pc.code, "left", 1)], rev=True)
        if prev is not None:
            ctx.join("gathered", [(pc.code, "top", panels)], [(prev.code, "bottom", prev.cut_rec.n)])
        prev = pc
    first = ctx.g.pieces[-n]
    st["skirt"] = dict(type="tiered", top=(first.code, "top", first.cut_rec.n), hem=(prev.code, "bottom", prev.cut_rec.n),
                       panels=first.cut_rec.n, waist_len=girth * p["ratio"], ratio=p["ratio"])
    ctx.g.finished_length = L
    ctx.step("tier_rings_side" if where == "side" else "tier_rings_cb", 70, pieces=codes,
             joins=[((c, "right"), (c, "left")) for c in codes], values=dict(cm=cm))
    ctx.step("tier_join", 71, pieces=codes, joins=[((b, "top"), (a, "bottom")) for a, b in zip(codes, codes[1:])],
             values=dict(ratio=p["ratio"]))
    ctx.step("tier_gather_top", 72, pieces=codes[:1], values=dict(ratio=p["ratio"]))
    ctx.step("tier_hem", 95, pieces=codes[-1:], figure=False, values=dict(cm=p["hem"]))
    if ctx.g.kind == "dress":
        _dress_skirt_join(ctx, [(first.code, "top", first.cut_rec.n)], "gathered")


# ================================================================================================ hems
@component("hem", "plain", ("dress", "skirt"), [], interfaces=("hem",), source="golden")
def configure_hem_plain(ctx, p):
    ctx.g.state["hem_cut"] = 0.0


@component("hem", "plain", ("dress", "skirt"))
def draft_hem_plain(ctx, p):
    pass


@component("hem", "ruffle", ("dress", "skirt"), [Param("depth", "fraction", 0.30, 0.15, 0.40, 0.01),
                                                 Param("ratio", "ratio", 2.5, 1.5, 3.0, 0.1),
                                                 Param("edge", "choice", "scalloped", choices=["scalloped", "hemmed"])],
           interfaces=("hem",), source="golden", needs={"skirt": ("gored", "a_line", "gathered")})
def configure_hem_ruffle(ctx, p):
    L = garment_length(ctx)
    hol = round(L * p["depth"], 1)
    ctx.g.state["hem_cut"] = hol - 1.0          # the ruffle overlaps the skirt by 1 cm
    ctx.g.state["ruffle_depth"] = hol


@component("hem", "ruffle", ("dress", "skirt"))
def draft_hem_ruffle(ctx, p):
    st = ctx.g.state
    sk = st["skirt"]
    hol = st["ruffle_depth"]
    if sk["type"] == "gored":
        hem_circ = sk["hem_girth"]
    elif sk["type"] == "a_line":
        hem_circ = 2 * (polylen(ctx.g.pieces[-2].edge("hem").pts) + polylen(ctx.g.pieces[-1].edge("hem").pts))
    else:
        hem_circ = sk["waist_len"]
    total = hem_circ * p["ratio"]
    hemmed = p["edge"] == "hemmed"
    name = T(f"piece.{p['name']}") if p.get("name") else T("piece.ruffle")
    rf = G.ruffle(ctx.code(20, p.get("code")), name, total, hol, p.get("fabric") or ctx.g.fabric, hem=1.0 if hemmed else 0.0,
                  panels=3 if total > 280 else 2)
    if ctx.g.kind == "dress":
        rf.garment = ctx.g.kind_name
        rf.edges[0].seam = "gathered_overlocked"
        rf.edges[2].seam = "hem_rolled" if hemmed else "scalloped"
        rf.edges[1].seam = rf.edges[3].seam = "french"
    ctx.add(rf)
    ctx.join("seam", [(rf.code, "right", 1)], [(rf.code, "left", 1)], rev=True)
    hems = sk["hem"] if isinstance(sk.get("hem"), list) else [sk["hem"]]
    ctx.join("gathered", [(rf.code, "top", rf.cut_rec.n)], hems)
    ctx.g.finished_length = garment_length(ctx)
    ctx.step("ruffle_edge_hemmed" if hemmed else "ruffle_edge", 73, pieces=[rf.code], figure=False)
    ctx.step("ruffle_ring", 74, pieces=[rf.code], joins=[((rf.code, "right"), (rf.code, "left"))],
             values=dict(ratio=p["ratio"]))
    ctx.step("ruffle_attach", 75, pieces=[rf.code] + [h[0] for h in hems], joins=[((rf.code, "top"), (hems[0][0], hems[0][1]))])


# ================================================================================================ waistband (skirt garments)
@component("waist", "waistband", ("skirt",), [Param("width", "cm", 3.0, 2.5, 5.0, 0.5)], interfaces=("waist",),
           source="golden")
def draft_skirt_waistband(ctx, p):
    sz, st = ctx.sz, ctx.g.state
    code = ctx.code(8, p.get("code"))
    at = st.get("opening_at", "cb")       # where the skirt opens (set by the skirt component)
    wb = G.waistband(sz, code, p.get("fabric") or ctx.g.fabric, width=p["width"], opening=at)
    wi = G.waistband_interfacing(sz, f"{code}-i", width=p["width"])
    ctx.add(wb, wi)
    sk = st["skirt"]
    # the skirt edges sewn to the band: the waist edge with its count, or the waist edge of each A-line panel
    tops = sk.get("tops") or [sk["top"]]
    ctx.join("gathered" if sk["type"] == "gathered" else "attached", tops, [(wb.code, "bottom", 1)])
    ctx.ease_row("waist", "waist", sz.waist, sz.waist + EASE["waistband_waist"], garment="waistband")
    ctx.girths.append(dict(garment=ctx.g.code, measure="waist", body=sz.waist, finished=sz.waist + EASE["waistband_waist"],
                           seams=1, check=True))
    for k, ph in (("waistband_interface", 86), ("waistband_match", 87), ("waistband_sew", 88), ("waistband_close", 89)):
        key = f"{k}_side" if at == "side" and k in ("waistband_match", "waistband_sew") else k
        ctx.step(key, ph, pieces=[wb.code, wi.code] if k == "waistband_interface" else [wb.code],
                 figure=k in ("waistband_sew",), joins=[((t[0], t[1]), (wb.code, "bottom")) for t in tops]
                 if k == "waistband_sew" else [], values=dict(piece=wi.code))
    ctx.step("waistband_button", 98, figure=False)
    st["waistband"] = wb.code


# ================================================================================================ vest, overblouse
@component("bodice", "princess_vest", ("vest",), [],
           interfaces=("neck", "shoulder", "armhole", "side", "waist", "cf"), source="golden")
def draft_vest(ctx, p):
    sz = ctx.sz
    ps = G.gorset(sz, ctx.g.prefix, fabric=ctx.g.fabric, tabs=False)
    ctx.add(*ps)
    X = ctx.g.prefix
    ctx.join("seam", [(f"{X}-1", "princess", 1)], [(f"{X}-2", "princess", 1)], rev=True)
    ctx.join("seam", [(f"{X}-3", "princess", 1)], [(f"{X}-4", "princess", 1)], rev=True)
    ctx.join("eased", [(f"{X}-1", "shoulder", 1)], [(f"{X}-3", "shoulder", 1)])
    ctx.join("seam", [(f"{X}-2", "side", 1)], [(f"{X}-4", "side", 1)])
    ctx.ease_row("chest", "chest", sz.chest, sz.chest + EASE["gorset_chest"])
    ctx.ease_row("waist", "waist", sz.waist, sz.waist + EASE["gorset_waist"])
    ctx.girths.append(dict(garment=ctx.g.code, measure="chest", body=sz.chest, finished=sz.chest + EASE["gorset_chest"], seams=6))
    ctx.girths.append(dict(garment=ctx.g.code, measure="waist", body=sz.waist, finished=sz.waist + EASE["gorset_waist"],
                           seams=6, check=True))
    ctx.g.state["front"] = f"{X}-1"
    codes = [f"{X}-{i}" for i in range(1, 5)]
    pile = "velvet" in ctx.g.fabric.lower()     # an iron crushes the pile: no fusing, seams pressed on a needle board
    ctx.step("vest_interface_pile" if pile else "vest_interface", 15, pieces=[f"{X}-1"])
    ctx.step("vest_princess", 30, pieces=codes, joins=[((f"{X}-1", "princess"), (f"{X}-2", "princess")),
                                                        ((f"{X}-3", "princess"), (f"{X}-4", "princess"))])
    ctx.step("vest_press_pile" if pile else "vest_press", 31, figure=False)
    ctx.step("vest_shoulders", 32, pieces=[f"{X}-1", f"{X}-3"], joins=[((f"{X}-1", "shoulder"), (f"{X}-3", "shoulder"))])
    ctx.step("vest_bag", 40, pieces=codes)
    ctx.step("vest_trim_turn", 41, figure=False)
    ctx.step("vest_sides", 60, pieces=[f"{X}-2", f"{X}-4"], joins=[((f"{X}-2", "side"), (f"{X}-4", "side"))])
    ctx.step("vest_understitch", 61, figure=False)
    ctx.step("vest_close_tabs" if ctx.ctype("peplum") == "tabs" else "vest_close_waist", 90, pieces=codes, figure=False)
    ctx.step("vest_hooks", 98, figure=False, values=dict(n=4 if sz.height < 140 else 5))


@component("peplum", "none", ("vest",), [], source="golden")
def draft_peplum_none(ctx, p):
    pass


@component("peplum", "tabs", ("vest",), [], interfaces=("waist",), source="golden")
def draft_peplum_tabs(ctx, p):
    """Folded tabs at the waist, cut from the vest fabric or from `fabric` (a pile fabric does not hold the folds)."""
    tab = G.peplum_tabs(ctx.sz, ctx.g.prefix, p.get("fabric") or ctx.g.fabric)
    ctx.add(tab)
    ctx.step("vest_tabs", 89, pieces=[tab.code], figure=False)
    ctx.step("vest_tabs_sew", 89.5, pieces=[tab.code] + [f"{ctx.g.prefix}-{i}" for i in range(1, 5)], figure=False)


@component("bodice", "huipil", ("overblouse",), [Param("ease_chest", "cm", EASE["huipil_chest"], 8.0, 14.0, 0.5)],
           interfaces=("neck", "side", "hem"), source="golden")
def draft_huipil(ctx, p):
    sz = ctx.sz
    h = G.huipil(sz, ctx.g.prefix, fabric=ctx.g.fabric)[0]
    ctx.add(h)
    neck = [l for k, l in h.lines if k == "place"][0]
    perim = 2 * polylen(neck)
    ctx.ease_row("chest", "chest", sz.chest, sz.chest + EASE["huipil_chest"])
    ctx.ease_row("head", "head", sz.head, perim)
    ctx.girths.append(dict(garment=ctx.g.code, measure="chest", body=sz.chest, finished=sz.chest + EASE["huipil_chest"], seams=2))
    ctx.openings.append(dict(garment=ctx.g.code, kind="head", perimeter=perim, crossing_seams=0, measure=sz.head,
                             required=sz.head + HEAD_CLEARANCE, cut_opening=True))
    ctx.checks.append((0, perim >= sz.head + HEAD_CLEARANCE,
                       T("check.huipil_neck", perim=perim, head=sz.head,
                         source=T("word.measured" if sz.measured("head") else "word.estimated"))))
    ctx.join("seam", [(h.code, "side", 1)], [(h.code, "side", 1)])     # the side edge is sewn to itself (fold at the shoulder)
    for i, (k, ph) in enumerate((("huipil_test_neck", 2), ("huipil_cut", 5), ("huipil_sides", 60),
                                 ("huipil_neck", 40), ("huipil_turn", 41), ("huipil_close", 90))):
        ctx.step(k, ph, pieces=[h.code], figure=k in ("huipil_sides", "huipil_neck"),
                 joins=[((h.code, "side"), (h.code, "side"))] if k == "huipil_sides" else [])


# ================================================================================================ petticoat, sash, band
@component("skirt", "petticoat", ("petticoat",), [Param("show", "cm", 2.0, -5.0, 3.0, 0.5),
                                                  Param("lace", "cm", 3.0, 0.0, 5.0, 0.5)],
           interfaces=("waist", "hem"), source="golden")
def draft_petticoat(ctx, p):
    L = ctx.skirt_length + p["show"]
    ps = G.petticoat(ctx.sz, ctx.g.prefix, L, lace_depth=p["lace"])
    ctx.add(*ps)
    t1, t2 = ps
    for q in ps:
        ctx.join("seam", [(q.code, "right", 1)], [(q.code, "left", 1)], rev=True)
    ctx.join("gathered", [(t2.code, "top", t2.cut_rec.n)], [(t1.code, "bottom", t1.cut_rec.n)])
    x0, _, x1, _ = t1.bounds(with_sa=False)
    w1 = (x1 - x0 - 3.0) * t1.cut_rec.n
    ctx.ease_row("hip", "hip", ctx.sz.hip, w1, ratio=w1 / (ctx.sz.hip + EASE["petticoat_hip"]), garment="petticoat")
    ctx.g.finished_length = L
    ctx.step("petticoat_rings", 70, pieces=[t1.code, t2.code],
             joins=[((t2.code, "right"), (t2.code, "left")), ((t1.code, "right"), (t1.code, "left"))])
    ctx.step("petticoat_tiers", 71, pieces=[t1.code, t2.code], joins=[((t2.code, "top"), (t1.code, "bottom"))])
    ctx.step("petticoat_lace" if p["show"] >= 0 else "petticoat_lace_hidden", 72, pieces=[t2.code], figure=False,
             values=dict(show=abs(p["show"])))
    ctx.step("petticoat_casing", 80, pieces=[t1.code], values=dict(l=ctx.sz.waist - 4.0))


def _spec_comps(ctx, kind=None):
    """(garment, component) pairs of the spec that a draft can read: dicts only, of the garment kind if given."""
    comps = ctx.spec.get("garments") if isinstance(ctx.spec, dict) else None
    for g in comps if isinstance(comps, list) else []:
        if isinstance(g, dict) and (kind is None or g.get("kind") == kind) and isinstance(g.get("components"), list):
            for c in g["components"]:
                if isinstance(c, dict) and (c.get("params") is None or isinstance(c.get("params"), dict)):
                    yield g, c


def _clamped(c, key):
    """A component's parameter as the draft uses it: the default for a wrong type, clamped to its range."""
    comp = REGISTRY.get((c.get("slot"), c.get("type")))
    return comp.values(c.get("params"))[key] if comp else None


def skirt_waistband(ctx):
    """Finished width of the waistband of the first skirt in the spec, or None (no skirt with a waistband)."""
    return next((_clamped(c, "width") for _, c in _spec_comps(ctx, "skirt")
                 if c.get("slot") == "waist" and c.get("type") == "waistband"), None)


def has_sash(ctx):
    return any(isinstance(g, dict) and g.get("kind") == "sash" for g in ctx.spec.get("garments") or [])


def band_hang(ctx):
    """How far a tied sash end may hang below its tie point before it reaches an embroidered ring band over a circle
    skirt: from the tie point (the middle of the waistband) to SASH_CLEAR above the band's top edge; None without a
    drafted band skirt (spec.validate puts the sash after that skirt)."""
    wbw = skirt_waistband(ctx) or 0.0
    for _, c in _spec_comps(ctx, "band"):
        if c.get("type") != "ring_band":
            continue
        sk = ctx.garments.get(c["params"].get("over")) if c.get("params") else None
        if sk is None or not sk.pieces or not {"join_out", "waist"} <= {e.name for e in sk.pieces[0].edges}:
            continue
        q = sk.pieces[0]
        depth = math.hypot(*q.edge("join_out").pts[0]) - math.hypot(*q.edge("waist").pts[0])
        return depth - _clamped(c, "width") / 2 + wbw / 2 - SASH_CLEAR
    return None


@component("sash", "rebozo", ("sash",), [Param("width", "cm", 25.0, 15.0, 35.0, 1.0),
                                         Param("free_end", "cm", TIE_MAX, 20.0, TIE_MAX, 1.0)], source="golden")
def draft_rebozo(ctx, p):
    """Rebozo sash: wraps the waistband once and is tied at the centre back. Each free end, untied and measured from
    the tie point to the tip of the fringe, is at most 35 cm (project rule, EN 14682 gives 36 cm), so length =
    waistband girth + 2 x free end. Over a circle skirt with an embroidered ring band, the free end is shorter, so,
    tied (the knot takes KNOT_TAKE of each end), the end stops SASH_CLEAR above the band. The 6 cm fringe is pulled from each end inside that length (no
    end allowance)."""
    sz = ctx.sz
    girth = sz.waist + EASE["waistband_waist"]
    hang = band_hang(ctx)                  # tied, the ends stop above an embroidered skirt band, so the fringe never rubs it
    free_end = p["free_end"]
    if hang is not None:
        lo = next(q.min for q in REGISTRY[("sash", "rebozo")].params if q.key == "free_end")
        if hang + KNOT_TAKE < lo:                       # too little room: keep a sash that ties, and say so
            ctx.checks.append((4, False, T("check.sash_band", need=lo - KNOT_TAKE, hang=hang)))
        free_end = max(min(free_end, hang + KNOT_TAKE), lo)
    L = float(math.floor(girth + 2 * free_end))   # whole cm, rounded down so the free ends stay within the limit
    w = p["width"] + (sz.height - 110) * 0.15
    free = (L - girth) / 2
    s = G.sash(ctx.g.prefix, T("piece.rebozo_sash"), L, w, ctx.g.fabric,
               note=T("note.rebozo_fringe", fringe=REBOZO_FRINGE, free=free))
    for e in s.edges:
        if e.name in ("left", "right"):     # the fringe is pulled from the cut length: no allowance at the ends
            e.sa = 0.0
    ctx.add(s)
    ctx.ties.append(dict(piece=s.code, free=free, band=hang is not None and free_end < p["free_end"]))
    wbw = skirt_waistband(ctx) or 3.0
    for k, ph in (("rebozo_hem", 1), ("rebozo_fringe", 2)):
        ctx.step(k, ph, pieces=[s.code], figure=False)
    ctx.step("rebozo_tie", 99, pieces=[s.code], figure=False, values=dict(w=wbw, chain=wbw + 2.0))


@component("band", "ring_band", ("band",), [Param("width", "cm", 5.0, 3.0, 8.0, 0.5)], source="golden")
def draft_ring_band(ctx, p):
    """Curved band over the join of two circle-skirt bands of another garment (p['over'] = garment code)."""
    og = ctx.garments[p["over"]]
    q = og.pieces[0]
    out = q.edge("join_out").pts
    r_join = math.hypot(*out[0])
    b = G.ring_band(ctx.sz, ctx.g.prefix, r_join, p["width"], ctx.g.fabric, name=T("piece.curved_band"))
    ctx.add(b)
    ctx.join("seam", [(b.code, "seam_a", 1)], [(b.code, "seam_b", 1)], rev=True)
    join = polylen(out)
    band = (polylen(b.edge("inner").pts) + polylen(b.edge("outer").pts)) / 2
    ctx.checks.append((3, abs(join - band) < 0.3, T("check.band_match", band=band, join=join)))
    # the quarters are joined into a ring first, then the edges are turned and topstitched over the join
    for k, ph in (("band_match", 76), ("band_turn", 77), ("band_topstitch", 78)):
        ctx.step(k, ph, pieces=[b.code], figure=k == "band_topstitch",
                 joins=[((b.code, "seam_a"), (b.code, "seam_b"))] if k == "band_match" else [])


# ================================================================================================ structured values
_FABRIC = Struct("fabric", "text")
_OWN_CODE = Struct("code", "code")
STRUCTURED = {
    ("skirt", "circle"): [Struct("bands", "bands", 2, 4)],
    ("skirt", "gathered"): [Struct("panels", "count", 1, 4), Struct("name", "key", choices=["gathered_skirt", "welniak_skirt"])],
    ("hem", "ruffle"): [_OWN_CODE, Struct("name", "key", choices=["ruffle", "holan"]), _FABRIC],
    ("waist", "waistband"): [_OWN_CODE, _FABRIC],
    ("closure", "placket"): [_OWN_CODE, _FABRIC],
    ("peplum", "tabs"): [_FABRIC],
    ("band", "ring_band"): [Struct("over", "garment")],
}
for _k, _v in STRUCTURED.items():
    REGISTRY[_k].structured = list(_v)

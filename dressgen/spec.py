"""Garment specs (atelier-studio plan, section 8): a design as data, drafted from the component library.

A spec is JSON (docs/spec.md):

    {"spec": 1, "id": "D1", "title": "Dos Chinas", "length": "midi", "placements": "D1",
     "garments": [
       {"code": "A", "kind": "blouse", "fabric": "cotton lawn, ivory",
        "components": [{"slot": "bodice", "type": "blouse"}, {"slot": "neckline", "type": "round"},
                       {"slot": "sleeve", "type": "puff_short", "params": {"band_w": 3.2}},
                       {"slot": "collar", "type": "none"}, {"slot": "closure", "type": "back_buttons"}]},
       ...]}

`load()` reads the specs of the example designs D1 to D4 (dressgen/specs/), `validate()` lists what is wrong with a
spec as text codes, and `draft()` returns the drafted outfit (components.Ctx): pieces, joins, ease rows, checks,
openings and girths for the tolerance stack-up, ties, and assembly steps.
"""
from __future__ import annotations

import json
import os
import re

from . import components as C
from .strings import T

SPEC_VERSION = 1
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "specs")
EXAMPLES = ("D1", "D2", "D3", "D4")
KIND_NAMES = {"blouse": "blouse", "vest": "gorset", "overblouse": "huipil", "dress": "dress", "skirt": "skirt",
              "petticoat": "petticoat", "sash": "sash", "band": "band"}


def load(design_id: str) -> dict:
    with open(os.path.join(HERE, f"{design_id}.json"), encoding="utf-8") as f:
        return json.load(f)


def validate(spec) -> list:
    """Problems with a spec, as text codes (empty when the spec can be drafted)."""
    errs = []
    if not isinstance(spec, dict) or spec.get("spec") != SPEC_VERSION:
        return [T("spec.version", v=SPEC_VERSION)]
    if not re.fullmatch(r"[A-Z][A-Z0-9]{0,3}", str(spec.get("id", ""))):
        errs.append(T("spec.id"))
    codes = set()
    for g in spec.get("garments") or []:
        kind = g.get("kind")
        code = str(g.get("code", ""))
        if not re.fullmatch(r"[A-Z][A-Z0-9]?", code) or code in codes:
            errs.append(T("spec.garment_code", code=code))
        codes.add(code)
        if kind not in C.KINDS:
            errs.append(T("spec.kind", kind=str(kind)))
            continue
        slots = {}
        for c in g.get("components") or []:
            key = (c.get("slot"), c.get("type"))
            comp = C.REGISTRY.get(key)
            if comp is None or kind not in comp.kinds:
                errs.append(T("spec.component", slot=str(key[0]), type=str(key[1]), kind=T(f"kind.{kind}")))
                continue
            if key[0] in slots:
                errs.append(T("spec.slot_twice", slot=T(f"slot.{key[0]}")))
            slots[key[0]] = key[1]
        for s in C.KINDS[kind]["required"]:
            if s not in slots:
                errs.append(T("spec.slot_missing", slot=T(f"slot.{s}"), kind=T(f"kind.{kind}")))
        errs += compatibility(slots)
        if kind == "band" and slots.get("band") == "ring_band":
            over = next((c.get("params", {}).get("over") for c in g["components"] if c.get("slot") == "band"), None)
            if over not in codes:
                errs.append(T("spec.band_over", garment=str(over)))
    if not spec.get("garments"):
        errs.append(T("spec.no_garments"))
    pl = spec.get("placements")
    if isinstance(pl, dict):
        from . import embfmt
        own = {str((c.get("params") or {}).get("code")) for g in spec.get("garments") or [] for c in g.get("components") or []
               if isinstance(c, dict) and (c.get("params") or {}).get("code")}
        errs += embfmt.validate(pl, codes | own)
    elif pl is not None and pl not in EXAMPLES:
        errs.append(T("spec.placements", sets=", ".join(EXAMPLES)))
    return errs


def compatibility(slots: dict) -> list:
    """Pairs of components that do not combine (component excludes and needs)."""
    errs = []
    for slot, typ in slots.items():
        comp = C.REGISTRY.get((slot, typ))
        if not comp:
            continue
        for s2, bad in comp.excludes.items():
            if slots.get(s2) in bad:
                errs.append(T("spec.excludes", a=T(f"component.{slot}.{typ}"), b=T(f"component.{s2}.{slots[s2]}")))
        for s2, ok in comp.needs.items():
            if s2 in slots and slots[s2] not in ok:
                errs.append(T("spec.needs", a=T(f"component.{slot}.{typ}"), b=T(f"component.{s2}.{slots[s2]}")))
    return errs


def draft(spec: dict, sz) -> "C.Ctx":
    """Draft every garment of the spec for one size. Raises ValueError with the first problem when the spec is not
    valid (api.draft turns it into an error code)."""
    errs = validate(spec)
    if errs:
        raise SpecError(errs)
    ctx = C.Ctx(sz, spec)
    for g in spec["garments"]:
        kind = g["kind"]
        comps = {}
        for c in g["components"]:
            comp = C.REGISTRY[(c["slot"], c["type"])]
            comps[c["slot"]] = (comp, comp.values(c.get("params")))
        gd = C.GarmentDraft(g["code"], kind, f"{spec['id']}-{g['code']}", g.get("fabric", "self"), comps,
                            kind_name=KIND_NAMES[kind])
        ctx.g = gd
        ctx.garments[g["code"]] = gd
        for slot in C.KINDS[kind]["slots"]:
            comp, vals = comps.get(slot, (None, None))
            if comp and comp.configure:
                comp.configure(ctx, vals)
        for slot in C.DRAFT_ORDER[kind]:
            comp, vals = comps.get(slot, (None, None))
            if comp and comp.draft:
                comp.draft(ctx, vals)
        _seam_overrides(ctx, gd, g.get("seams") or {})
    ctx.g = None
    if isinstance(spec.get("placements"), dict):
        from .embfmt import mark
        mark(spec["placements"], ctx, spec["id"])
    elif spec.get("placements"):
        from .designs import _mark_placements
        _mark_placements(spec["placements"], sz, ctx.pieces)
    return ctx


def _seam_overrides(ctx, gd, seams):
    """Seam choices per joint: {"<piece suffix>.<edge>": "<seam type>"}. The edge and the edge joined to it get the
    type and its default allowance (sewing.DEFAULT_SA), so the cutting outline, seam lengths, fabric requirement,
    and steps follow the seam type (plan section 5.3)."""
    from .sewing import DEFAULT_SA, SEAM_TYPES
    P = {p.code: p for p in gd.pieces}
    for key, st in seams.items():
        if st not in SEAM_TYPES:
            continue
        code, _, edge = key.rpartition(".")
        pc = P.get(f"{gd.prefix}-{code}")
        if not pc:
            continue
        targets = [(pc.code, edge)]
        for j in ctx.joins:
            sides = [(c, e) for c, e, _ in j.a + j.b]
            if (pc.code, edge) in sides:
                targets += sides
        for c, e in dict.fromkeys(targets):
            p = next((q for q in ctx.pieces if q.code == c), None)
            if p is None:
                continue
            ed = p.edge(e)
            if ed.fold:
                continue
            ed.seam = st
            if DEFAULT_SA.get(st) is not None:
                ed.sa = DEFAULT_SA[st]


class SpecError(ValueError):
    def __init__(self, errs):
        super().__init__(str(errs[0]))
        self.errs = errs


def catalogue() -> dict:
    """The component catalogue for the app: garment kinds with their slots, and every component."""
    return dict(
        spec=SPEC_VERSION,
        kinds=[dict(key=k, label=T(f"kind.{k}"), slots=[dict(key=s, label=T(f"slot.{s}"), required=s in v["required"])
                                                        for s in v["slots"]]) for k, v in C.KINDS.items()],
        components=[c.json() for (s, t), c in C.REGISTRY.items() if not c.hidden],
        limits=dict(tie_max_cm=C.TIE_MAX, head_clearance_cm=C.HEAD_CLEARANCE, pull_on_ease_cm=C.PULL_ON_EASE),
    )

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
import math
import os
import re

from . import components as C
from .strings import T
from .embfmt import whole

SPEC_VERSION = 1
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "specs")
EXAMPLES = ("D1", "D2", "D3", "D4")
KIND_NAMES = {"blouse": "blouse", "vest": "gorset", "overblouse": "huipil", "dress": "dress", "skirt": "skirt",
              "petticoat": "petticoat", "sash": "sash", "band": "band"}


def load(design_id: str) -> dict:
    with open(os.path.join(HERE, f"{design_id}.json"), encoding="utf-8") as f:
        return json.load(f)


TOP_KEYS = {"spec", "id", "title", "length", "garments", "fabrics", "before", "after", "notes", "placements", "notions"}
GARMENT_KEYS = {"code", "kind", "fabric", "components", "seams"}
COMPONENT_KEYS = {"slot", "type", "params"}
LENGTHS = ("knee", "midi", "tea")
CODE = re.compile(r"[A-Z][A-Z0-9]?")


def validate(spec, strict=False) -> list:
    """Problems with a spec, as text codes (empty when the spec can be drafted). With `strict`, also every value out
    of range, invalid choice, wrong type, and key outside the spec schema (docs/spec.md), which a draft would
    otherwise clamp, replace with the default, or ignore; and the notions as data (notions.py)."""
    errs = _validate(spec)
    if strict and isinstance(spec, dict) and spec.get("spec") == SPEC_VERSION:
        errs += strict_problems(spec)
    if isinstance(spec, dict) and spec.get("spec") == SPEC_VERSION:
        from . import notions as N
        gs = spec.get("garments") if isinstance(spec.get("garments"), list) else []
        codes = {g["code"] for g in gs if isinstance(g, dict) and isinstance(g.get("code"), str)}
        errs += N.validate(spec.get("notions"), codes, strict=strict)
    return errs


def _validate(spec) -> list:
    """Problems that stop a draft. Every value is type-checked first, so untrusted input gives codes, not an
    exception."""
    errs = []
    if not isinstance(spec, dict) or not whole(spec.get("spec")) or spec.get("spec") != SPEC_VERSION:
        return [T("spec.version", v=SPEC_VERSION)]
    if not isinstance(spec.get("id"), str) or not re.fullmatch(r"[A-Z][A-Z0-9]{0,3}", spec["id"]):
        errs.append(T("spec.id"))
    length = spec.get("length", "midi")
    if not isinstance(length, str) or length not in LENGTHS:   # a draft cannot use another length (blocks.skirt_length)
        errs.append(T("spec.choice", where="spec", key="length", value=_show(length), choices=", ".join(LENGTHS)))
    garments = spec.get("garments")
    if garments is not None and not isinstance(garments, list):
        return errs + [T("spec.value", where="spec", key="garments")]
    codes = {g["code"] for g in garments or [] if isinstance(g, dict) and isinstance(g.get("code"), str)}
    seen = set()
    for g in garments or []:
        if not isinstance(g, dict):
            errs.append(T("spec.value", where="spec", key="garments"))
            continue
        kind = g.get("kind")
        code = g.get("code")
        if not isinstance(code, str) or not re.fullmatch(r"[A-Z][A-Z0-9]?", code) or code in seen:
            errs.append(T("spec.garment_code", garment=_show(code)))
        seen.add(code if isinstance(code, str) else None)
        if not isinstance(kind, str) or kind not in C.KINDS:
            errs.append(T("spec.kind", kind=_show(kind)))
            continue
        if "fabric" in g and not _text(g["fabric"]):
            errs.append(T("spec.value", where=f"garment {_show(code)}", key="fabric"))
        comps = g.get("components")
        if comps is not None and not isinstance(comps, list):
            errs.append(T("spec.value", where=f"garment {_show(code)}", key="components"))
            continue
        slots = {}
        for c in comps or []:
            if not isinstance(c, dict) or not isinstance(c.get("slot"), str) or not isinstance(c.get("type"), str):
                errs.append(T("spec.value", where=f"garment {_show(code)}", key="components"))
                continue
            if "params" in c and not isinstance(c["params"], dict):
                errs.append(T("spec.value", where=f"garment {_show(code)} {c['slot']} {c['type']}", key="params"))
                continue
            key = (c["slot"], c["type"])
            comp = C.REGISTRY.get(key)
            if comp is None or kind not in comp.kinds:
                errs.append(T("spec.component", slot=_show(key[0]), type=_show(key[1]), kind=T(f"kind.{kind}")))
                continue
            for st in comp.structured:        # a draft reads these as text: any other type is an error
                v = (c.get("params") or {}).get(st.key)
                if v is not None and st.type in ("text", "code", "garment", "key") and not isinstance(v, str):
                    errs.append(T("spec.value", where=f"garment {_show(code)} {c['slot']} {c['type']}", key=st.key))
            if key[0] in slots:
                errs.append(T("spec.slot_twice", slot=T(f"slot.{key[0]}")))
            slots[key[0]] = key[1]
        for s in C.KINDS[kind]["required"]:
            if s not in slots:
                errs.append(T("spec.slot_missing", slot=T(f"slot.{s}"), kind=T(f"kind.{kind}")))
        errs += compatibility(slots)
        if kind == "band" and slots.get("band") == "ring_band":
            over = next(((c.get("params") or {}).get("over") for c in comps if isinstance(c, dict) and c.get("slot") == "band"), None)
            og = next((x for x in garments if isinstance(x, dict) and x.get("code") == over), None) if isinstance(over, str) else None
            circle = og is not None and og.get("kind") == "skirt" and any(
                isinstance(c, dict) and c.get("slot") == "skirt" and c.get("type") == "circle" for c in og.get("components") or [])
            if not isinstance(over, str) or over not in codes or over == code or over not in seen or not circle:
                errs.append(T("spec.band_over", garment=_show(over)))
            elif any(isinstance(x, dict) and x.get("kind") == "sash" for x in garments[:garments.index(og)]):
                errs.append(T("spec.sash_order", garment=_show(over)))
    from .seamstress import SEWING
    for key in ("before", "after"):
        v = spec.get(key, [])
        if not isinstance(v, list) or not all(isinstance(x, str) and x in SEWING for x in v):
            errs.append(T("spec.value", where="spec", key=key))
    notes = spec.get("notes", [])
    for n in notes if isinstance(notes, list) else [None]:
        if not (isinstance(n, dict) and set(n) <= {"garment", "group", "phase"} and isinstance(n.get("garment"), str)
                and n["garment"] in codes and isinstance(n.get("group"), str) and n["group"] in SEWING
                and _number(n.get("phase")) and 0 <= n["phase"] <= 200):
            errs.append(T("spec.value", where="spec", key="notes"))
    fab = spec.get("fabrics", [])
    if not isinstance(fab, list) or not all(isinstance(f, (list, tuple)) and len(f) == 2 and all(_text(x) for x in f) for f in fab):
        errs.append(T("spec.value", where="spec", key="fabrics"))
    if not spec.get("garments"):
        errs.append(T("spec.no_garments"))
    pl = spec.get("placements")
    if isinstance(pl, dict):
        from . import embfmt
        own = {c["params"]["code"] for g in garments or [] if isinstance(g, dict) and isinstance(g.get("components"), list)
               for c in g["components"] if isinstance(c, dict) and isinstance(c.get("params"), dict)
               and isinstance(c["params"].get("code"), str)}
        errs += embfmt.validate(pl, codes | own)
    elif pl is not None and (pl not in EXAMPLES or pl != spec.get("id")):    # a set places on its own design's pieces
        errs.append(T("spec.placements", sets=", ".join(EXAMPLES)))
    return errs


def _text(v, n=120):
    """Printable text of 1 to n characters that encodes as UTF-8 (no lone surrogate)."""
    if not (isinstance(v, str) and 0 < len(v.strip()) and len(v) <= n and v.isprintable()):
        return False
    try:
        v.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _number(v, lim=1e9):
    """A finite JSON number within +-lim (an integer too large for a float is not one)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    if isinstance(v, int):
        return -lim <= v <= lim
    return math.isfinite(v) and -lim <= v <= lim


def _show(v, n=40) -> str:
    """A short, printable rendering of an untrusted value for a text code."""
    if isinstance(v, str):
        s = v
    elif isinstance(v, (dict, list)):
        s = type(v).__name__
    else:
        s = repr(v)
    return s.encode("utf-8", "replace").decode("utf-8")[:n]


def _list(v) -> list:
    """A list value, or an empty list for anything else (untrusted input; the base checks report the wrong type)."""
    return v if isinstance(v, list) else []


def strict_problems(spec: dict) -> list:
    """The strict checks of validate(strict=True) (structure of the spec is already valid enough to walk)."""
    from .sewing import SEAM_TYPES
    errs = [T("spec.key", key=_show(k), where="spec") for k in sorted(set(spec) - TOP_KEYS)]
    if "title" in spec and not _text(spec["title"]):
        errs.append(T("spec.value", where="spec", key="title"))
    garments = [g for g in _list(spec.get("garments")) if isinstance(g, dict)]
    codes = {g["code"] for g in garments if isinstance(g.get("code"), str)}
    own = set()
    for g in garments:
        where = f"garment {g.get('code')}"
        errs += [T("spec.key", key=_show(k), where=where) for k in sorted(set(g) - GARMENT_KEYS)]
        if "fabric" in g and not _text(g["fabric"]):
            errs.append(T("spec.value", where=where, key="fabric"))
        comps = g.get("components")
        if not isinstance(comps, list):
            errs.append(T("spec.value", where=where, key="components"))
            continue
        for c in comps:
            if not isinstance(c, dict):
                errs.append(T("spec.value", where=where, key="components"))
                continue
            if not isinstance(c.get("slot"), str) or not isinstance(c.get("type"), str):
                continue                      # reported by _validate
            comp = C.REGISTRY.get((c["slot"], c["type"]))
            cw = f"{where} {c['slot']} {c['type']}"
            errs += [T("spec.key", key=_show(k), where=cw) for k in sorted(set(c) - COMPONENT_KEYS)]
            if comp is None:
                continue
            params = c.get("params", {})
            if not isinstance(params, dict):
                errs.append(T("spec.value", where=cw, key="params"))
                continue
            known = {p.key: p for p in comp.params}
            structs = {v.key: v for v in comp.structured}
            for k, v in params.items():
                if k in known:
                    errs += _param_problem(known[k], v, cw)
                elif k in structs:
                    errs += _struct_problem(structs[k], v, cw, codes, own)
                else:
                    errs.append(T("spec.key", key=_show(k), where=cw))
        seams = g.get("seams", {})
        if not isinstance(seams, dict):
            errs.append(T("spec.value", where=where, key="seams"))
        else:
            for k, v in seams.items():
                if not re.fullmatch(r"[A-Z0-9]{1,3}\.[a-z_]{1,30}", str(k)) and not re.fullmatch(r"[0-9]{1,2}\.[a-z_]{1,30}", str(k)):
                    errs.append(T("spec.value", where=where, key=f"seams {k}"))
                if v not in SEAM_TYPES:
                    errs.append(T("spec.choice", where=where, key=f"seams {k}", value=str(v), choices=", ".join(SEAM_TYPES)))
    sid = spec.get("id") if isinstance(spec.get("id"), str) else ""
    groups = [x for k in ("before", "after") for x in _list(spec.get(k)) if isinstance(x, str)]
    groups += [n["group"] for n in _list(spec.get("notes")) if isinstance(n, dict) and isinstance(n.get("group"), str)]
    for grp in dict.fromkeys(groups):   # an example design's own step groups, and the set transfer steps, belong to it
        own = re.match(r"(d[1-4])_", grp)
        if (own and own.group(1).upper() != sid) or (grp == "embroidery_transfer" and not isinstance(spec.get("placements"), str)):
            errs.append(T("spec.group_own", group=grp))
    return errs


def _param_problem(p, v, where) -> list:
    if p.unit in ("cm", "ratio", "fraction", "count"):
        if not _number(v):
            return [T("spec.value", where=where, key=p.key)]
        if p.unit == "count" and float(v) != int(v):
            return [T("spec.value", where=where, key=p.key)]
        if (p.min is not None and v < p.min - 1e-9) or (p.max is not None and v > p.max + 1e-9):
            return [T("spec.range", where=where, key=p.key, value=float(v), min=p.min, max=p.max)]
        return []
    if p.unit == "bool":
        return [] if isinstance(v, bool) else [T("spec.value", where=where, key=p.key)]
    if p.choices:
        return [] if v in p.choices else [T("spec.choice", where=where, key=p.key, value=str(v),
                                                  choices=", ".join(p.choices))]
    return []


def _struct_problem(st, v, where, codes, own) -> list:
    bad = [T("spec.value", where=where, key=st.key)]
    if st.type == "text":
        return [] if _text(v, st.max_len) else bad
    if st.type == "code":
        if not (isinstance(v, str) and CODE.fullmatch(v)) or v in codes or v in own:
            return [T("spec.own_code", where=where, piece=str(v))]
        own.add(v)
        return []
    if st.type == "garment":
        return [] if isinstance(v, str) and v in codes else bad
    if st.type == "count":
        if not whole(v):
            return bad
        return [] if st.min <= v <= st.max else [T("spec.range", where=where, key=st.key, value=float(v), min=st.min, max=st.max)]
    if st.type == "key":
        return [] if v in st.choices else [T("spec.choice", where=where, key=st.key, value=str(v), choices=", ".join(st.choices))]
    if st.type == "bands":
        if not (isinstance(v, list) and st.min <= len(v) <= st.max and all(
                isinstance(b, dict) and set(b) == {"ratio", "fabric"} and _number(b["ratio"]) and 0.1 <= b["ratio"] <= 0.9
                and _text(b["fabric"], st.max_len) for b in v)):
            return bad
        return [] if abs(sum(b["ratio"] for b in v) - 1.0) <= 0.01 else [T("spec.bands_sum", where=where)]
    return bad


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

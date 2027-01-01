"""JSON Schemas of the engine's data formats (data/api/schema/), written from the catalogue and the format modules.

- spec-1.json: a garment spec (docs/spec.md) with every component's parameters and structured values, their types
  and limits, and the notions as data. It matches spec.validate(strict=True) in structure; rules across fields (a
  band's ratios adding up to 1, a code used twice, a component that does not fit the garment kind, an example
  design's own step groups, a notion's garment that the spec does not have) stay in the engine.
- embroidery-1.json: the embroidery format (docs/embroidery.md), with the limits and the keys each layout takes.
  Rules across fields (a thread or motif that the motif or file does not define, a fill with no area, the total
  number of elements, points, and chart cells, rows of one length in a chart) stay in embfmt.validate, and so does the
  rule that text holds printable characters only. An integer may be written as 2 or 2.0 in both.
- pack-1.json, pack-request-1.json, and result-1.json: the design pack and the design result (dressgen/pack.py).
"""
from __future__ import annotations

from . import components as C
from . import embfmt as F
from . import notions as N
from .seamstress import SEWING
from .sewing import SEAM_TYPES
from .spec import EXAMPLES, LENGTHS, SPEC_VERSION

BASE = "https://github.com/sanromd/folk-dress-atelier/data/api/schema/"
TEXT = {"type": "string", "minLength": 1, "maxLength": 120, "pattern": "\\S"}   # not blank
NUM = {"type": "number"}
PT = {"type": "array", "items": NUM, "minItems": 2, "maxItems": 2}


def _param(p):
    if p.unit in ("cm", "ratio", "fraction"):
        d = dict(NUM)
    elif p.unit == "count":
        d = {"type": "integer"}
    elif p.unit == "bool":
        return {"type": "boolean"}
    elif p.choices:
        return {"enum": list(p.choices)}
    else:
        return {}
    if p.min is not None:
        d["minimum"] = p.min
    if p.max is not None:
        d["maximum"] = p.max
    return d


def _struct(v):
    if v.type == "text":
        return {"type": "string", "minLength": 1, "maxLength": v.max_len, "pattern": "\\S"}
    if v.type in ("code", "garment"):
        return {"type": "string", "pattern": "^[A-Z][A-Z0-9]?$"}
    if v.type == "count":
        return {"type": "integer", "minimum": v.min, "maximum": v.max}
    if v.type == "key":
        return {"enum": list(v.choices)}
    if v.type == "bands":
        return {"type": "array", "minItems": int(v.min), "maxItems": int(v.max), "items": {
            "type": "object", "additionalProperties": False, "required": ["ratio", "fabric"],
            "properties": {"ratio": {"type": "number", "minimum": 0.1, "maximum": 0.9},
                           "fabric": {"type": "string", "minLength": 1, "maxLength": v.max_len, "pattern": "\\S"}}}}
    raise ValueError(v.type)


def notion_schema():
    """A notion (notions.validate): a closure may leave its count to the draft, and names its garment and a closure
    kind; a length (ribbon, tie, cord, elastic, lace, trim, bias tape) gives its free end (0 when sewn down)."""
    return {"type": "object", "additionalProperties": False, "required": ["kind", "name", "hard", "use", "at"],
            "properties": {"kind": {"enum": list(N.KINDS)}, "name": TEXT,
                           "count": {"type": "integer", "minimum": 1, "maximum": 500}, "hard": {"type": "boolean"},
                           "use": {"enum": list(N.USES)}, "at": {"enum": list(N.PLACES)},
                           "size_mm": {"type": "number", "minimum": 0, "maximum": 2000},
                           "length_cm": {"type": "number", "minimum": 0, "maximum": 1000},
                           "free_end_cm": {"type": "number", "minimum": 0, "maximum": 1000},
                           "garment": {"type": "string", "pattern": "^[A-Z][A-Z0-9]?$"}},
            "allOf": [
                {"if": {"properties": {"use": {"const": "closure"}}, "required": ["use"]},
                 "then": {"required": ["garment"], "properties": {"kind": {"enum": list(N.CLOSURE_KINDS)}}},
                 "else": {"required": ["count"]}},
                {"if": {"properties": {"kind": {"enum": list(N.LENGTH_KINDS)}}, "required": ["kind"]},
                 "then": {"required": ["free_end_cm"]}}]}


def embroidery_schema():
    key = {"type": "string", "pattern": "^[a-z][a-z0-9_]{0,39}$"}
    text = lambda n: {"type": "string", "minLength": 1, "maxLength": n, "pattern": "\\S"}      # noqa: E731
    at = {"oneOf": [{"enum": list(F.ANCHOR_AT)}, {"type": "number", "minimum": 0, "maximum": 1}]}
    bbox = {"type": "object", "additionalProperties": False, "required": ["bbox"],
            "properties": {"bbox": {"type": "array", "minItems": 2, "maxItems": 2,
                                    "items": {"type": "number", "minimum": 0, "maximum": 1}}}}
    anchor = {"oneOf": [{"type": "object", "additionalProperties": False, "required": ["edge"],
                         "properties": {"edge": key, "at": at}}, bbox]}
    anchor_to = {"oneOf": [{"type": "object", "additionalProperties": False, "required": ["edge"],
                            "properties": {"edge": key, "at": at, "cross": {"type": "boolean"}}}, bbox]}
    pt = {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "number", "minimum": -2000, "maximum": 2000}}
    element = {"type": "object", "additionalProperties": False, "required": ["kind", "pts", "thread"],
               "properties": {"kind": {"enum": list(F.KINDS)}, "pts": {"type": "array", "minItems": 1, "items": pt},
                              "thread": key, "stitch": {"enum": list(F.STITCHES)},
                              "angle": {"type": ["number", "null"], "minimum": -360, "maximum": 360},
                              "width": {"type": "number", "minimum": 0.1, "maximum": 10},
                              "region": {"type": "integer", "minimum": 0, "maximum": 999}},
               "allOf": [{"if": {"properties": {"kind": {"const": k}}, "required": ["kind"]},
                          "then": {"properties": {"pts": {"minItems": n}}}} for k, n in (("fill", 3), ("line", 2), ("knot", 1))]}
    thread = {"type": "object", "additionalProperties": False, "required": ["hex", "brand", "code"],
              "properties": {"hex": {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"}, "brand": text(40), "code": text(40)}}
    motif = {"type": "object", "additionalProperties": False, "required": ["key", "label", "source", "threads"],
             "oneOf": [{"required": ["elements"]}, {"required": ["chart"]}],
             "properties": {"key": key, "name": TEXT, "label": {"enum": list(F.LABELS)}, "source": text(1000),
                            "threads": {"type": "object", "minProperties": 1, "maxProperties": 64, "propertyNames": key,
                                        "additionalProperties": thread},
                            "elements": {"type": "array", "minItems": 1, "maxItems": F.MAX_ELEMENTS, "items": element},
                            "chart": {"type": "object", "additionalProperties": False, "required": ["rows", "key", "cell_mm"],
                                      "properties": {"rows": {"type": "array", "minItems": 1, "maxItems": F.MAX_CHART_ROWS,
                                                              "items": {"type": "string", "minLength": 1,
                                                                        "maxLength": F.MAX_CHART_COLS}},
                                                     "key": {"type": "object", "propertyNames": {"pattern": "^[^.]$"},
                                                             "additionalProperties": key},
                                                     "cell_mm": {"type": "number", "minimum": 0.5, "maximum": 10}}},
                            "period_mm": {"type": "number", "minimum": 1, "maximum": 1000}}}
    fixed = {"enum": ["fixed"]}
    layouts = [
        {"if": {"properties": {"layout": {"const": "single"}}, "required": ["layout"]},
         "then": {"required": ["anchor"], "not": {"anyOf": [{"required": [k]} for k in ("to", "to_offset_mm", "align", "edges", "inset_mm")]}}},
        {"if": {"properties": {"layout": {"const": "row"}}, "required": ["layout"]},
         "then": {"required": ["anchor", "to"], "properties": {"scale": fixed},
                  "not": {"anyOf": [{"required": [k]} for k in ("edges", "inset_mm")]}}},
        {"if": {"properties": {"layout": {"const": "between"}}, "required": ["layout"]},
         "then": {"required": ["edges"], "properties": {"scale": fixed},
                  "not": {"anyOf": [{"required": [k]} for k in ("anchor", "offset_mm", "to", "to_offset_mm", "align")]}}}]
    placement = {"type": "object", "additionalProperties": False, "required": ["motif", "piece", "layout", "ground"],
                 "properties": {"motif": key, "piece": {"type": "string", "pattern": "^[A-Z][A-Z0-9]?(-[0-9]{1,2})?$"},
                                "layout": {"enum": list(F.LAYOUTS)}, "anchor": anchor, "to": anchor_to,
                                "offset_mm": pt, "to_offset_mm": pt, "align": {"enum": ["top", "centre"]},
                                "edges": {"type": "array", "minItems": 2, "maxItems": 2, "uniqueItems": True, "items": key},
                                "inset_mm": {"type": "number", "minimum": 0, "maximum": 100},
                                "scale": {"enum": list(F.SCALES)}, "mirror": {"type": "boolean"},
                                "across": {"type": "array", "maxItems": 20, "items": key},
                                "ground": {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"},
                                "note": text(500)},
                 "allOf": layouts}
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": BASE + "embroidery-1.json",
            "title": "Embroidery format 1 (docs/embroidery.md)", "type": "object", "additionalProperties": False,
            "required": ["embroidery", "motifs", "placements"],
            "properties": {"embroidery": {"type": "integer", "const": F.FORMAT},
                           "motifs": {"type": "array", "minItems": 1, "maxItems": F.MAX_MOTIFS, "items": motif},
                           "placements": {"type": "array", "minItems": 1, "maxItems": F.MAX_PLACEMENTS, "items": placement}}}


def spec_schema():
    comp_rules = []
    pairs = []
    for (slot, typ), c in C.REGISTRY.items():
        pairs.append({"properties": {"slot": {"const": slot}, "type": {"const": typ}}})
        props = {p.key: _param(p) for p in c.params}
        props.update({v.key: _struct(v) for v in c.structured})
        comp_rules.append({"if": {"properties": {"slot": {"const": slot}, "type": {"const": typ}}, "required": ["slot", "type"]},
                           "then": {"properties": {"params": {"type": "object", "additionalProperties": False,
                                                              "properties": props}}}})
    component = {"type": "object", "additionalProperties": False, "required": ["slot", "type"],
                 "properties": {"slot": {"type": "string"}, "type": {"type": "string"}, "params": {"type": "object"}},
                 "anyOf": pairs, "allOf": comp_rules}
    garment = {"type": "object", "additionalProperties": False, "required": ["code", "kind", "components"],
               "properties": {"code": {"type": "string", "pattern": "^[A-Z][A-Z0-9]?$"}, "kind": {"enum": list(C.KINDS)},
                              "fabric": TEXT, "components": {"type": "array", "minItems": 1, "items": component},
                              "seams": {"type": "object", "additionalProperties": {"enum": list(SEAM_TYPES)}}}}
    group = {"enum": sorted(SEWING)}
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": BASE + f"spec-{SPEC_VERSION}.json",
            "title": "Garment spec 1 (docs/spec.md)", "type": "object", "additionalProperties": False,
            "required": ["spec", "id", "garments"],
            "properties": {
                "spec": {"type": "integer", "const": SPEC_VERSION}, "id": {"type": "string", "pattern": "^[A-Z][A-Z0-9]{0,3}$"},
                "title": TEXT, "length": {"enum": list(LENGTHS)},
                "garments": {"type": "array", "minItems": 1, "items": garment},
                "fabrics": {"type": "array", "items": {"type": "array", "minItems": 2, "maxItems": 2, "items": TEXT}},
                "before": {"type": "array", "items": group}, "after": {"type": "array", "items": group},
                "notes": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                     "required": ["garment", "group", "phase"],
                                                     "properties": {"garment": {"type": "string"}, "group": group,
                                                                    "phase": {"type": "number", "minimum": 0, "maximum": 200}}}},
                "placements": {"oneOf": [{"enum": list(EXAMPLES)}, {"$ref": "embroidery-1.json"}]},
                "notions": {"type": "array", "maxItems": 100, "items": notion_schema()}}}


def all_schemas() -> dict:
    """File name -> schema, for data/api/schema/."""
    from .pack import schemas
    out = {f"spec-{SPEC_VERSION}.json": spec_schema(), f"embroidery-{F.FORMAT}.json": embroidery_schema()}
    out.update(schemas())
    return out

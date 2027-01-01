"""Strict spec validation, structured values, notions as data, and the spec schema (atelier-studio plan 10.4,
E2 task 2)."""
import copy
import json
import os

import jsonschema
import pytest
from referencing import Registry, Resource

from dressgen import api, spec as SP
from dressgen.components import REGISTRY

HERE = os.path.dirname(__file__)
SCHEMA_DIR = os.path.join(HERE, "..", "data", "api", "schema")


def codes(errs):
    return {e.code for e in errs}


def validator():
    S = {n: json.load(open(os.path.join(SCHEMA_DIR, n))) for n in os.listdir(SCHEMA_DIR)}
    reg = Registry().with_resources([(s["$id"], Resource.from_contents(s)) for s in S.values()])
    return jsonschema.Draft202012Validator(S["spec-1.json"], registry=reg)


def test_schema_files_are_current():
    from dressgen.schema import all_schemas
    for name, sch in all_schemas().items():
        assert json.load(open(os.path.join(SCHEMA_DIR, name))) == sch, name


@pytest.mark.parametrize("did", ["D1", "D2", "D3", "D4"])
def test_examples_pass_strict_and_schema(did):
    sp = SP.load(did)
    assert SP.validate(sp, strict=True) == []
    assert list(validator().iter_errors(sp)) == []


def test_catalogue_lists_structured_values():
    assert {v.key for v in REGISTRY[("skirt", "circle")].structured} == {"bands"}
    assert {v.key for v in REGISTRY[("hem", "ruffle")].structured} == {"code", "name", "fabric"}
    comp = next(c for c in api.components()["components"] if c["type"] == "waistband")
    assert [s["key"] for s in comp["structured"]] == ["code", "fabric"]


def broken():
    sp = copy.deepcopy(SP.load("D1"))
    sp["colour"] = "red"                                              # key outside the schema
    blouse = sp["garments"][0]["components"]
    blouse[2]["params"]["band_w"] = 99                                # out of range (clamped without strict)
    blouse[2]["params"]["lace"] = "yes"                               # bool of the wrong type
    blouse[2]["params"]["sparkle"] = 1                                # unknown parameter
    skirt = sp["garments"][1]["components"]
    skirt[0]["params"]["bands"][0]["ratio"] = 0.7                     # ratios add up to 1.15
    skirt[1]["params"]["code"] = "A"                                  # own code of a garment
    sp["garments"][2]["components"][0]["params"]["show"] = "a lot"
    sp["length"] = "ankle"                                            # invalid choice
    return sp


def test_strict_codes():
    got = codes(SP.validate(broken(), strict=True))
    assert {"spec.key", "spec.range", "spec.value", "spec.bands_sum", "spec.own_code", "spec.choice"} <= got
    assert codes(SP.validate(broken())) == {"spec.choice"}            # without strict only the length, which no draft can use
    ok = broken()
    del ok["length"]
    assert SP.validate(ok) == []                                      # ... and the draft clamps and ignores the rest


def test_api_strict():
    r = api.draft(dict(spec=broken(), size="110", strict=True))
    assert "error" in r and len(r["errors"]) >= 6
    ok = broken()
    del ok["length"]
    assert "error" not in api.draft(dict(spec=ok, size="110"))


def _with_notions(*ns):
    sp = copy.deepcopy(SP.load("D1"))
    sp["notions"] = list(ns)
    return sp


BUTTONS = {"kind": "button", "name": "shirt button", "count": 6, "size_mm": 10, "hard": True, "use": "closure", "at": "back",
           "garment": "A"}
BEADS = {"kind": "bead", "name": "seed beads", "count": 200, "size_mm": 2, "hard": True, "use": "decorative", "at": "front"}
RIBBON = {"kind": "ribbon", "name": "hair ribbon", "count": 2, "size_mm": 10, "hard": False, "use": "hair", "at": "hair",
          "length_cm": 30, "free_end_cm": 25}
NECK_TIE = {"kind": "tie", "name": "neck tie", "count": 1, "hard": False, "use": "decorative", "at": "neck",
            "free_end_cm": 12}


def _notion_checks(sp, size):
    r = api.draft(dict(spec=sp, size=size, strict=True))
    assert "error" not in r, r.get("errors")
    return {c["text"]["code"]: c["ok"] for c in r["checks"] if c["text"]["code"].startswith("notion.")}


def test_notions_validate():
    assert SP.validate(_with_notions(BUTTONS, BEADS, RIBBON, NECK_TIE), strict=True) == []
    bad = dict(RIBBON, colour="red")
    del bad["free_end_cm"]
    got = codes(SP.validate(_with_notions(bad, "6 buttons", dict(BUTTONS, use="closure", kind="bead")), strict=True))
    assert {"notion.key", "notion.free_end_missing", "notion.item", "notion.value"} <= got
    assert SP.validate(_with_notions("6 buttons")) == []               # a text line passes without strict
    r = api.draft(dict(spec=_with_notions("6 buttons"), size="110"))
    assert any(f["text"]["code"] == "flag.notions_text" for f in r["flags"]) and r["notions"] == ["6 buttons"]


def test_notion_safety():
    assert _notion_checks(_with_notions(BUTTONS), "110") == {}        # closures are allowed at every size
    assert _notion_checks(_with_notions(BUTTONS, BEADS), "110") == {"notion.hard_parts": False}
    assert _notion_checks(_with_notions(BEADS), "122") == {"notion.hard_parts": True}
    assert _notion_checks(_with_notions(RIBBON), "110") == {"notion.free_end": True}
    assert _notion_checks(_with_notions(dict(RIBBON, free_end_cm=40)), "152") == {"notion.free_end": False}
    got = _notion_checks(_with_notions(NECK_TIE), "128")
    assert got == {"notion.free_end": True, "notion.neck_cord": False}
    assert _notion_checks(_with_notions(NECK_TIE), "140") == {"notion.free_end": True}
    r = api.draft(dict(spec=_with_notions(BUTTONS), size="110"))
    assert r["notions"] == ["6 × shirt button, 10 mm (back)"] and r["notion_items"] == [BUTTONS]

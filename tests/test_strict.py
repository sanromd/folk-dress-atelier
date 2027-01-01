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


@pytest.mark.parametrize("bad", [{"garments": [{"code": "aa", "kind": "blouse", "components": []}]}, {"garments": [{}]},
                                 {"garments": True}, {"before": 1}, {"after": True}, {"notes": 7}, {"spec": 1.0}])
def test_untrusted_specs_give_codes(bad):
    sp = dict(copy.deepcopy(SP.load("D1")), **bad)
    for strict in (False, True):
        errs = SP.validate(sp, strict=strict)
        assert all(hasattr(e, "code") for e in errs)
    if bad == {"spec": 1.0}:
        assert SP.validate(sp, strict=True) == []                     # JSON does not tell 1 from 1.0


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


BUTTONS = {"kind": "button", "name": "shirt button", "count": 4, "size_mm": 10, "hard": True, "use": "closure", "at": "back",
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
    assert {"notion.key", "notion.free_end_missing", "notion.item", "notion.closure"} <= got
    v = validator()                                                   # the schema takes and refuses the same notions
    closure = {k: x for k, x in BUTTONS.items() if k != "count"}
    assert list(v.iter_errors(_with_notions(BUTTONS, BEADS, RIBBON, NECK_TIE, closure))) == []
    for n in (dict(RIBBON, colour="red"), {k: x for k, x in RIBBON.items() if k != "free_end_cm"},
              dict(BUTTONS, kind="bead"), {k: x for k, x in closure.items() if k != "garment"},
              {k: x for k, x in BEADS.items() if k != "count"}):
        assert SP.validate(_with_notions(n), strict=True) and list(v.iter_errors(_with_notions(n))), n
    assert SP.validate(_with_notions("6 buttons")) == []               # a text line passes without strict
    from dressgen.notions import checks
    from dressgen.sizes import SIZES
    assert checks([dict(RIBBON, free_end_cm="long", count="two")], SIZES["110"])     # unvalidated items never raise
    r = api.draft(dict(spec=_with_notions("6 buttons"), size="110"))
    assert any(f["text"]["code"] == "flag.notions_text" for f in r["flags"]) and r["notions"][0] == "6 buttons"


def test_notion_safety():
    assert _notion_checks(_with_notions(BUTTONS), "110") == {}        # closures are allowed at every size
    assert _notion_checks(_with_notions(BUTTONS, BEADS), "110") == {"notion.hard_parts": False}
    assert _notion_checks(_with_notions(BEADS), "122") == {"notion.hard_parts": True}
    assert _notion_checks(_with_notions(RIBBON), "110") == {"notion.free_end": False}          # hair: 14 cm to 134 cm
    assert _notion_checks(_with_notions(dict(RIBBON, free_end_cm=12)), "110") == {"notion.free_end": True}
    assert _notion_checks(_with_notions(RIBBON), "152") == {"notion.free_end": True}           # then the 35 cm rule
    assert _notion_checks(_with_notions(dict(RIBBON, free_end_cm=40)), "152") == {"notion.free_end": False}
    cord = dict(RIBBON, kind="cord", name="waist cord", use="decorative", at="waist", free_end_cm=20)
    assert _notion_checks(_with_notions(cord), "152") == {"notion.free_end": False}            # cords: 14 cm
    hem = dict(RIBBON, name="hem ribbon", use="decorative", at="hem", free_end_cm=5)
    assert _notion_checks(_with_notions(hem), "152") == {"notion.free_end": False}             # nothing free at the hem
    for size in ("128", "152"):                                                                 # no neck ties at any size
        assert _notion_checks(_with_notions(NECK_TIE), size) == {"notion.free_end": False, "notion.neck_cord": False}
    many = dict(BUTTONS, count=40, at="chest")                                                  # more than the marks:
    assert _notion_checks(_with_notions(many), "110") == {"notion.hard_parts": False}           # hard parts, not a closure
    tassel = {"kind": "other", "name": "tassel cord", "count": 1, "hard": False, "use": "decorative", "at": "neck",
              "free_end_cm": 30}                                                                # any kind with a free end
    assert _notion_checks(_with_notions(tassel), "152") == {"notion.free_end": False}
    hair = dict(RIBBON, at="other")                                                              # hair by use
    assert _notion_checks(_with_notions(hair), "110") == {"notion.free_end": False}
    pom = {"kind": "pompom", "name": "pompom string", "count": 2, "hard": False, "use": "decorative", "at": "waist",
           "free_end_cm": 10}                                                                   # a small part on a free end
    assert _notion_checks(_with_notions(pom), "128") == {"notion.hard_parts": True, "notion.free_end": False}
    few = dict(BUTTONS, count=2)
    assert _notion_checks(_with_notions(few), "110") == {"notion.count": False}                # the draft has more holes
    closure = {k: v for k, v in BUTTONS.items() if k != "count"}
    assert SP.validate(_with_notions(closure), strict=True) == []                               # count from the draft
    assert "notion.closure" in codes(SP.validate(_with_notions(dict(closure, garment=None)), strict=True) +
                                     SP.validate(_with_notions({k: v for k, v in closure.items() if k != "garment"}), strict=True))
    r = api.draft(dict(spec=_with_notions(BUTTONS), size="110"))
    assert r["notions"][0] == "4 × shirt button, 10 mm (back)" and r["notion_items"][0] == dict(BUTTONS, source="spec")
    drafted = {(n["kind"], n["garment"]) for n in r["notion_items"][1:]}       # the draft adds what its pieces need
    assert all(n["source"] == "draft" for n in r["notion_items"][1:]) and ("button", "A") not in drafted
    assert {("button", "B"), ("elastic", "P"), ("lace", "P")} <= drafted


def test_closures_are_counted_per_garment():
    four = dict(BUTTONS)                                       # D1 blouse A has 4 buttonholes at 110 cm
    assert _notion_checks(_with_notions(four), "110") == {}
    assert _notion_checks(_with_notions(*[dict(four, name=f"button {i}") for i in range(5)]), "110") == \
        {"notion.hard_parts": False}                           # 20 buttons in five notions: more than the marks
    zip_ = {"kind": "zip", "name": "zip", "count": 1, "hard": True, "use": "closure", "at": "back", "garment": "A"}
    assert _notion_checks(_with_notions(zip_), "110") == {"notion.hard_parts": False}   # A closes with buttons


@pytest.mark.parametrize("bad", [
    {"garments": [{"code": "A", "kind": "blouse", "fabric": 3, "components": []}]},
    {"title": "   "}])
def test_non_strict_draft_refuses_bad_types(bad):
    sp = dict(copy.deepcopy(SP.load("D1")), **bad)
    assert SP.validate(sp, strict=True)
    if "garments" in bad:
        assert SP.validate(sp)                                # refused before the draft, not a crash


def test_structured_values_of_the_wrong_type_are_refused():
    sp = copy.deepcopy(SP.load("D1"))
    sp["garments"][1]["components"][1]["params"]["fabric"] = ["linen"]
    assert "spec.value" in codes(SP.validate(sp))
    sp["garments"][1]["components"][1]["params"]["fabric"] = "  "
    assert SP.validate(sp, strict=True) and list(validator().iter_errors(sp))

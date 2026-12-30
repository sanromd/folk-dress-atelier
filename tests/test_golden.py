"""Golden-file regression (atelier-studio plan, section 8.3).

tests/golden/ holds the patterns of D1 to D4 frozen from the engine at commit 937d298, before engine work E1
(tools/freeze_golden.py), with two changes the owner approved on 30 Dec 2026: the blouse front (D1-A-1, D2-A-1,
D4-A-1, side seam trued to the back) and the D4 collar (D4-A-6, two halves finished at CB). The JSON API must give
the same patterns:
- symmetric Hausdorff distance at most 1 mm between old and new sewing outlines and cutting outlines;
- each edge (seam) length within 0.5 mm; notch positions within 1 mm; grain angle within 0.5 degrees;
- cut text, fold flags, and seam allowances identical; English texts identical.
"""
import json
import os
import re

import pytest
import shapely
from shapely.geometry import LineString

from dressgen import api

HERE = os.path.join(os.path.dirname(__file__), "golden")
META = json.load(open(os.path.join(HERE, "meta.json")))
CASES = [(d, s) for d in ("D1", "D2", "D3", "D4") for s in ("110", "122", "152")] + \
        [(d, f"custom{h}") for d in ("D1", "D2", "D3", "D4") for h in META["custom"]]

MM = 0.1   # cm


def _request(did, s):
    if s.startswith("custom"):
        return dict(design=did, measurements=META["custom"][s[6:]])
    return dict(design=did, size=s)


@pytest.fixture(scope="module")
def drafts():
    return {(d, s): api.draft(_request(d, s)) for d, s in CASES}


def _hausdorff(a, b):
    ra, rb = LineString(a + a[:1]), LineString(b + b[:1])
    return float(shapely.hausdorff_distance(ra, rb, densify=0.05))


def _regex_count(cut):
    m = re.search(r"Cut (\d+)", cut)
    return int(m.group(1)) if m else 1


@pytest.mark.parametrize("did,s", CASES)
def test_pieces_match_golden(drafts, did, s):
    old = json.load(open(os.path.join(HERE, f"{did}_{s}.json")))
    new = drafts[(did, s)]
    assert "error" not in new
    assert [p["code"] for p in new["pieces"]] == [p["code"] for p in old["pieces"]]
    for op, np_ in zip(old["pieces"], new["pieces"]):
        c = op["code"]
        assert _hausdorff(op["sewing"], np_["sewing"]) <= 1 * MM, c
        assert _hausdorff(op["cutting"], np_["cutting"]) <= 1 * MM, c
        assert [e["name"] for e in op["edges"]] == [e["name"] for e in np_["edges"]], c
        for oe, ne in zip(op["edges"], np_["edges"]):
            assert abs(oe["length"] - ne["length"]) <= 0.5 * MM, (c, oe["name"])
            assert oe["sa"] == ne["sa"] and oe["fold"] == ne["fold"], (c, oe["name"])
            pos = sorted(d for n in ne["notches"] for d in n["pos"])
            assert len(pos) == len(oe["notches"]), (c, oe["name"])
            assert all(abs(a - b) <= 1 * MM for a, b in zip(sorted(oe["notches"]), pos)), (c, oe["name"])
        if op["grain"] is None:
            assert np_["grain"] is None
        else:
            assert abs(op["grain_angle"] - np_["grain_angle"]) <= 0.5, c
        # text: the English rendering of each code is the old text
        assert api.render(np_["name"]) == op["name"], c
        assert api.render(np_["cut"]["text"]) == op["cut"], c
        assert api.render(np_["note"] or "") == op["note"], c
        assert api.render(np_["sa_summary"]) == op["sa_summary"], c
        assert [api.render(l["text"]) for l in np_["labels"]] == [l["text"] for l in op["labels"]], c
        assert np_["lines"] == [dict(style=l["style"], pts=l["pts"]) for l in op["lines"]], c
        # cut record against the counts the old engine read from the text (layout.copies)
        if "see table" not in op["cut"]:
            assert np_["cut"]["n"] == _regex_count(op["cut"]), c
        assert np_["cut"]["fold"] == ("on fold" in op["cut"]), c
        assert np_["cut"]["bias"] == ("bias" in op["cut"]), c


@pytest.mark.parametrize("did,s", CASES)
def test_checks_and_fabric_match_golden(drafts, did, s):
    old = json.load(open(os.path.join(HERE, f"{did}_{s}.json")))
    new = drafts[(did, s)]
    assert [(c["ok"], api.render(c["text"])) for c in new["checks"]] == [(c["ok"], c["text"]) for c in old["checks"]]
    assert [api.render(w) for w in new["warnings"]] == old["warnings"]
    got = {f["fabric"]: (f["width_cm"], f["length_cm"], f["buy_m"]) for f in new["fabric"]}
    want = {f["fabric"]: (f["width_cm"], f["length_cm"], f["buy_m"]) for f in old["fabrics"]}
    assert got == want


def _texts(obj, path=""):
    """Yield (path, value) for every plain string in the answer outside the design data."""
    plain = {"design", "notions", "fabric", "garment", "fabric_role", "code", "name_key", "kind", "style", "source",
             "seam", "id", "mate", "group", "key", "piece", "edge", "location", "measure", "layer", "width_source",
             "severity", "grain", "nap", "size", "engine", "mirror"}
    if isinstance(obj, dict):
        if "code" in obj and "values" in obj:
            return
        for k, v in obj.items():
            if k in plain or k == "name" and path.endswith("edges"):
                continue
            yield from _texts(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for v in obj:
            yield from _texts(v, path)
    elif isinstance(obj, str):
        yield path, obj


def test_answer_has_codes_not_prose(drafts):
    for key, d in drafts.items():
        bad = [p for p, v in _texts({k: v for k, v in d.items() if k not in ("design", "notions")})]
        assert not bad, (key, bad[:5])


def test_every_code_has_english():
    t = api.strings_en()
    codes = set()

    def walk(o):
        if isinstance(o, dict):
            if "code" in o and "values" in o:
                codes.add(o["code"])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for did in ("D1", "D2", "D3", "D4"):
        walk(api.draft(dict(design=did, size="110", equipment=dict(overlocker=False))))
    walk(api.meta())
    for c in codes:
        node = t
        for part in c.split("."):
            node = node[part]
        assert isinstance(node, str), c


def test_measurement_sources():
    d = api.draft(dict(design="D3", size="116", measurements=dict(head=53, chest=63)))
    m = d["measurements"]
    assert m["head"]["source"] == "user" and m["head"]["value"] == 53
    assert m["chest"]["source"] == "user" and m["chest"]["value"] == 63
    assert m["waist"]["source"] == "size_table" and m["waist"]["value"] == 57
    assert m["neck"]["source"] == "estimate"
    assert m["skirt_length"]["source"] == "default"
    own = api.draft(dict(design="D1", measurements=META["custom"]["128"]))
    assert all(own["measurements"][k]["source"] == "user" for k in META["custom"]["128"])


def test_errors_are_codes():
    assert api.draft(dict(design="D9"))["error"]["code"] == "flag.design_unknown"
    assert api.draft(dict(design="D1", size="111"))["error"]["code"] == "flag.size_unknown"
    assert api.draft(dict(design="D1", measurements=dict(height=110)))["error"]["code"] == "flag.missing_measurement"


def test_string_table_nests_for_i18next():
    from dressgen.strings import table
    t = api.strings_en()
    for code, tpl in table().items():
        node = t
        for part in code.split("."):
            node = node[part]
        assert node == tpl, code

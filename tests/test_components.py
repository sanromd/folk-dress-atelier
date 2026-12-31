"""Component library (atelier-studio plan, sections 6, 8.2 and 8.3 item 3).

Pairwise sampling: every pair of component types of a dress appears in at least one sampled spec (a greedy
covering array over the compatible combinations). Each sample is drafted on the size grid (104 to 140 cm in 6 cm
steps, plus the chart sizes 110, 122, and 152) and must pass the fit and safety checks, the seam checks, the
assembly checks, and the tolerance stack-up.
"""
import itertools
import random

import pytest

from dressgen import api
from dressgen import components as C
from dressgen import spec as SP
from dressgen.sizes import ORDER

SLOTS = ["bodice", "neckline", "collar", "sleeve", "waist", "skirt", "hem", "closure"]
GRID = [str(h) for h in range(104, 141, 6)] + ["152"]


def options(slot):
    return [t for (s, t), c in C.REGISTRY.items() if s == slot and "dress" in c.kinds]


def valid(combo):
    return not SP.compatibility(dict(zip(SLOTS, combo)))


def pairwise():
    """Greedy covering array: add the valid combination that covers the most uncovered pairs until all valid
    pairs are covered."""
    opts = [options(s) for s in SLOTS]
    allc = [c for c in itertools.product(*opts) if valid(c)]
    pairs = set()
    for c in allc:
        for i, j in itertools.combinations(range(len(SLOTS)), 2):
            pairs.add((i, c[i], j, c[j]))
    rng = random.Random(7)
    rng.shuffle(allc)
    chosen = []
    while pairs:
        best = max(allc, key=lambda c: sum((i, c[i], j, c[j]) in pairs for i, j in itertools.combinations(range(len(SLOTS)), 2)))
        chosen.append(best)
        pairs -= {(i, best[i], j, best[j]) for i, j in itertools.combinations(range(len(SLOTS)), 2)}
    return chosen


SAMPLES = pairwise()


def dress_spec(combo):
    return {"spec": 1, "id": "T", "title": "test", "garments": [
        {"code": "A", "kind": "dress", "fabric": "cotton lawn",
         "components": [{"slot": s, "type": t} for s, t in zip(SLOTS, combo)]}]}


def test_pairwise_sample_size():
    assert 30 <= len(SAMPLES) <= 60, len(SAMPLES)


@pytest.mark.parametrize("combo", SAMPLES, ids=["-".join(c) for c in SAMPLES])
def test_sampled_dress_passes_all_checks(combo):
    for size in GRID:
        d = api.draft(dict(spec=dress_spec(combo), size=size))
        assert "error" not in d, (size, d.get("error"))
        bad = [api.render(c["text"]) for c in d["checks"] + d["seam_checks"] + d["assembly_checks"] if not c["ok"]]
        bad += [api.render(t["text"]) for t in d["tolerances"] if not t["ok"]]
        bad += [api.render(f["text"]) for f in d["flags"] if f["severity"] == "warning"]
        assert not bad, (size, bad)
        assert d["flat"]["shapes"]


def test_examples_pass_assembly_checks():
    for did in ("D1", "D2", "D3", "D4"):
        for size in GRID:
            d = api.draft(dict(design=did, size=size))
            bad = [api.render(c["text"]) for c in d["seam_checks"] + d["assembly_checks"] if not c["ok"]]
            bad += [api.render(t["text"]) for t in d["tolerances"] if not t["ok"]]
            assert not bad, (did, size, bad)


def test_incompatible_pairs_are_errors():
    sp = dress_spec(("yoke", "round", "none", "puff_short", "plain", "circle", "plain", "back_buttons"))
    d = api.draft(dict(spec=sp, size="110"))
    assert d["error"]["code"] == "spec.excludes"
    sp = dress_spec(("fitted", "boat", "flat", "cap", "plain", "gathered", "plain", "back_buttons"))
    assert api.draft(dict(spec=sp, size="110"))["error"]["code"] == "spec.needs"


def test_validation_errors_are_codes():
    assert api.draft(dict(spec={"spec": 2}, size="110"))["error"]["code"] == "spec.version"
    sp = dress_spec(("fitted", "round", "none", "cap", "plain", "gathered", "plain", "back_buttons"))
    sp["garments"][0]["components"] = sp["garments"][0]["components"][:3]
    codes = {e["code"] for e in api.draft(dict(spec=sp, size="110"))["errors"]}
    assert codes == {"spec.slot_missing"}


def test_seam_choice_sets_the_allowance():
    sp = dress_spec(("fitted", "round", "none", "cap", "plain", "a_line", "plain", "back_zip"))
    sp["garments"][0]["seams"] = {"1.side": "flat_felled"}
    d = api.draft(dict(spec=sp, size="110"))
    P = {p["code"]: p for p in d["pieces"]}
    for code in ("T-A-1", "T-A-2"):
        e = next(e for e in P[code]["edges"] if e["name"] == "side")
        assert e["sa"] == 1.5 and e["seam"] == "flat_felled"


def test_equipment_changes_seam_types():
    no_ov = api.draft(dict(design="D1", size="110", equipment=dict(overlocker=False)))
    seams = {e["seam"] for p in no_ov["pieces"] for e in p["edges"]}
    assert "plain_overlocked" not in seams and "plain_zigzag" in seams


def test_catalogue_lists_every_dress_slot():
    cat = api.components()
    kinds = {k["key"]: [s["key"] for s in k["slots"]] for k in cat["kinds"]}
    assert set(kinds["dress"]) == set(SLOTS)
    for slot in SLOTS:
        assert any(c["slot"] == slot and "dress" in c["kinds"] for c in cat["components"]), slot


def test_tie_free_ends_are_capped():
    sp = dress_spec(("fitted", "round", "none", "cap", "sash", "gathered", "plain", "back_buttons"))
    sp["garments"][0]["components"][4]["params"] = {"free_end": 60}
    d = api.draft(dict(spec=sp, size="110"))
    tie = [c for c in d["seam_checks"] if c["text"]["code"] == "seamcheck.tie"][0]
    assert tie["ok"] and tie["text"]["values"]["free"] <= 35.0

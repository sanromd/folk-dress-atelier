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
        # the app draws each step figure from the step's joins: every edge that a seam joins is in a step
        drawn = {(x["piece"], x["edge"]) for st in d["assembly"] for j in st["joins"] for x in (j["a"], j["b"])}
        joined = {(x["piece"], x["edge"]) for sm in d["seams"] for x in sm["a"] + sm["b"]}
        assert not joined - drawn, (size, sorted(joined - drawn))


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


# ---- new components: construction rules (seamstress review)
def _draft(combo, size="110", params=None):
    sp = dress_spec(combo)
    for c in sp["garments"][0]["components"]:
        if params and c["slot"] in params:
            c["params"] = params[c["slot"]]
    d = api.draft(dict(spec=sp, size=size))
    assert "error" not in d, d.get("error")
    return d, {p["code"]: p for p in d["pieces"]}


def _ids(d):
    return [s["id"].split(".", 1)[1] for s in d["assembly"]]


@pytest.mark.parametrize("neck", ["square", "v", "boat", "sweetheart"])
@pytest.mark.parametrize("closure", ["back_buttons", "back_zip"])
@pytest.mark.parametrize("bodice", ["fitted", "empire", "yoke"])
def test_neck_facings_lie_inside_the_bodice(neck, closure, bodice):
    from shapely.geometry import Polygon
    skirt = "gathered" if bodice == "yoke" else "a_line"
    for size in ("104", "152"):
        d, P = _draft((bodice, neck, "none", "sleeveless", "plain", skirt, "plain", closure), size)
        for fc, body in (("T-A-8", "T-A-1"), ("T-A-9", "T-A-2")):
            f = Polygon(P[fc]["sewing"])
            assert f.is_valid and f.area > 10.0, (size, fc)
            assert f.difference(Polygon(P[body]["sewing"]).buffer(0.05)).area < 0.05, (size, fc)
        back = P["T-A-9"]["cut"]
        assert not back["fold"] and back["n"] == 2 and back["mirror"]


def test_sweetheart_dip_is_blunt():
    """The centre-front dip of the sweetheart neckline (angle between the two halves at CF) is about 90 to 120
    degrees, so it can be faced and does not spike the cutting line past the fold."""
    import math
    for size in GRID:
        _, P = _draft(("fitted", "sweetheart", "none", "cap", "plain", "a_line", "plain", "back_zip"), size)
        neck = [e for e in P["T-A-1"]["edges"] if e["name"] == "neck"][0]["pts"]
        a, b = (neck[0], neck[1]) if neck[0][0] < neck[-1][0] else (neck[-1], neck[-2])
        assert abs(a[0]) < 1e-9
        dip = 2 * math.degrees(math.atan2(b[0] - a[0], a[1] - b[1]))
        assert 90.0 <= dip <= 120.0, (size, dip)


@pytest.mark.parametrize("bodice", ["fitted", "empire", "dropped_waist", "yoke"])
def test_dress_back_buttons_follow_the_opening(bodice):
    """Dress bodice: n = max(4, ceil(opening / 7) + 1) buttons, the last one at the waist seam; the buttonhole marks
    and the step text give the same count."""
    import math
    skirt = "gathered" if bodice == "yoke" else "a_line"
    for size in GRID:
        d, P = _draft((bodice, "round", "none", "cap", "plain", skirt, "plain", "back_buttons"), size)
        back = P["T-A-2"]
        neck = [e for e in back["edges"] if e["name"] == "neck"][0]["pts"]
        fac = [e for e in back["edges"] if e["name"] == "facing"][0]["pts"]
        top, low = min(q[1] for q in fac), max(q[1] for q in fac)
        opening = low - top
        n = max(4, math.ceil(opening / C.BUTTON_SPACING) + 1)
        ys = sorted(m["y"] for m in back["marks"] if m["kind"] == "buttonhole")
        assert len(ys) == n, (size, len(ys), n)
        assert max(b - a for a, b in zip(ys, ys[1:])) <= C.BUTTON_SPACING + 1e-9, size
        assert abs(ys[-1] - (low - 1.0)) < 1e-6 and abs(ys[0] - (top + 1.5)) < 1e-6, size
        step = [s for s in d["assembly"] if s["id"].endswith("buttons_back")][0]
        assert step["text"]["values"]["n"] == n, size


def test_long_sleeve_ends_at_the_wrist():
    for size in ("104", "122", "152"):
        d, P = _draft(("fitted", "round", "none", "long_cuff", "plain", "gathered", "plain", "back_buttons"), size)
        arm = d["measurements"]["arm"]["value"]
        ys = [q[1] for q in P["T-A-3"]["sewing"]]
        band = [e for e in P["T-A-4"]["edges"] if e["name"] == "right"][0]["length"] / 2 - 1.0
        assert abs(max(ys) - min(ys) - 1.2 + band - (arm + 1.5)) < 0.5, size


def test_wide_necklines_keep_the_shoulder_point():
    _, R = _draft(("fitted", "round", "none", "cap", "plain", "gathered", "plain", "back_zip"))
    for neck in ("boat", "square", "sweetheart"):
        _, P = _draft(("fitted", neck, "none", "cap", "plain", "gathered", "plain", "back_zip"))
        for code in ("T-A-1", "T-A-2"):
            sp = [e for e in P[code]["edges"] if e["name"] == "shoulder"][0]["pts"][-1]
            sr = [e for e in R[code]["edges"] if e["name"] == "shoulder"][0]["pts"][-1]
            assert abs(sp[0] - sr[0]) < 0.05, (neck, code)


def test_side_placket_opens_the_bodice_and_skirt_and_closes():
    d, P = _draft(("fitted", "keyhole", "none", "cap", "plain", "a_line", "plain", "side_placket"))
    for code in ("T-A-1", "T-A-2"):
        side = [e for e in P[code]["edges"] if e["name"] == "side"][0]
        assert side["notches"] and side["seam"] == "plain_open_overlocked"
    for code in ("T-A-S-1", "T-A-S-2"):
        side = [e for e in P[code]["edges"] if e["name"] == "side"][0]
        assert side["notches"][0]["pos"] == [12.0]
    ids = _ids(d)
    assert "side_opening" in ids and "side_placket_close" in ids and "a_line_seams_side" in ids
    assert ids.index("side_opening") < ids.index("side_and_sleeve")
    for other in (("waist", "sash"), ("waist", "elastic_casing"), ("skirt", "gored")):
        assert SP.compatibility({"closure": "side_placket", other[0]: other[1]})


def test_zip_goes_in_before_the_neckline_is_finished():
    for neck, collar in (("square", "frill"), ("round", "flat"), ("v", "none")):
        d, _ = _draft(("fitted", neck, collar, "cap", "plain", "a_line", "plain", "back_zip"))
        ids = _ids(d)
        z = ids.index("zip_insert")
        for k in ("face_neck_zip", "bind_neck_collar_plain", "frill_collar", "collar_place_open"):
            if k in ids:
                assert ids.index(k) > z, (neck, k)


def test_inset_band_lining_is_closed_after_the_skirt():
    d, P = _draft(("fitted", "round", "none", "cap", "inset_band", "a_line", "plain", "back_zip"))
    ids = _ids(d)
    assert ids.index("skirt_to_band") < ids.index("inset_band_lining")
    assert len([e for e in P["T-A-11"]["edges"] if e["name"] == "top"][0]["notches"]) == 3


def test_tiered_opening_ends_above_the_first_tier_seam():
    for closure in ("back_zip", "back_buttons", "side_placket"):
        neck = "keyhole" if closure == "side_placket" else "round"
        d, P = _draft(("fitted", neck, "none", "cap", "plain", "tiered", "plain", closure), "104")
        right = [e for e in P["T-A-S-1"]["edges"] if e["name"] == "right"][0]
        stop = right["notches"][0]["pos"][0]
        assert right["length"] - 1.0 - stop >= 2.0 - 1e-9, closure


def test_elastic_waist_combinations():
    assert SP.compatibility({"waist": "elastic_casing", "bodice": "dropped_waist"})
    assert SP.compatibility({"waist": "elastic_casing", "closure": "back_zip"})
    d, _ = _draft(("empire", "round", "none", "cap", "elastic_casing", "gathered", "plain", "back_buttons"))
    casing = [s for s in d["assembly"] if s["id"].endswith("casing_open")][0]
    sz = d["measurements"]
    level = 0.35
    body = sz["chest"]["value"] + level * (sz["waist"]["value"] - sz["chest"]["value"])
    assert casing["text"]["values"]["l"] == round(body - 4.0)


def test_skirt_step_texts_match_the_seams():
    d, P = _draft(("fitted", "round", "none", "cap", "plain", "a_line", "plain", "back_zip"))
    for code in ("T-A-S-1", "T-A-S-2"):
        assert [e for e in P[code]["edges"] if e["name"] == "side"][0]["seam"] == "plain_open_overlocked"
    d, _ = _draft(("fitted", "round", "none", "cap", "plain", "gathered", "ruffle", "back_buttons"))
    assert "gathered_hem" not in _ids(d)
    d, _ = _draft(("fitted", "round", "none", "cap", "sash", "gathered", "plain", "back_buttons"))
    assert "side_and_sleeve" in _ids(d)
    sl = [s for s in d["assembly"] if s["id"].endswith("side_and_sleeve")][0]
    assert sl["seam"] == "plain_overlocked"


def test_keyhole_with_a_back_opening_is_short():
    _, P = _draft(("fitted", "keyhole", "none", "cap", "plain", "gathered", "plain", "back_zip"))
    assert P["T-A-22"]["note"]["values"]["cm"] == 5.0


@pytest.mark.parametrize("bodice", ["fitted", "empire", "dropped_waist"])
def test_keyhole_alone_is_short_and_opens_the_neckline(bodice):
    """A keyhole that is the only head opening: slit at most 10 cm, ending 2 cm above the lower seam; the neckline
    widens and lowers within its ranges until neck + 2 x slit meets head + 5 cm with the tolerances."""
    for size in ("104", "110", "122", "140", "152"):
        d, P = _draft((bodice, "keyhole", "none", "cap", "plain", "a_line", "plain", "side_placket"), size)
        slit = P["T-A-22"]["note"]["values"]["cm"]
        cf = [e for e in P["T-A-1"]["edges"] if e["name"] == "cf"][0]["length"]
        assert 5.0 <= slit <= C.SLIT_MAX and slit <= cf - C.SLIT_CLEAR, (size, slit, cf)
        head = [c for c in d["seam_checks"] if c["text"]["code"] == "seamcheck.head_keyhole"][0]
        v = head["text"]["values"]
        assert head["ok"] and v["perim"] >= v["need"] - 1e-9, size
        assert 0.8 < v["widen"] <= 4.0 and 0.6 <= v["lower"] <= 4.0, size
        tol = [t for t in d["tolerances"] if t["measure"] == "head"][0]
        assert tol["ok"], size


def test_keyhole_that_cannot_pass_the_head_fails_the_head_check():
    sp = dress_spec(("fitted", "keyhole", "none", "cap", "plain", "a_line", "plain", "side_placket"))
    d = api.draft(dict(spec=sp, size="104", measurements={"head": 62}))
    head = [c for c in d["seam_checks"] if c["text"]["code"].startswith("seamcheck.head")][0]
    assert not head["ok"] and head["text"]["code"] == "seamcheck.head_keyhole_short"
    assert head["text"]["values"]["widen"] == 4.0 and head["text"]["values"]["lower"] == 4.0
    assert SP.compatibility({"closure": "side_placket", "bodice": "yoke"})


@pytest.mark.parametrize("skirt", ["a_line", "tiered"])
def test_new_skirts_draft_as_skirt_garments(skirt):
    sp = {"spec": 1, "id": "T", "title": "t", "garments": [{"code": "B", "kind": "skirt", "fabric": "cotton", "components": [
        {"slot": "skirt", "type": skirt}, {"slot": "waist", "type": "waistband"}, {"slot": "closure", "type": "placket"}]}]}
    d = api.draft(dict(spec=sp, size="122"))
    assert "error" not in d
    assert all(c["ok"] for c in d["checks"] + d["seam_checks"] + d["assembly_checks"])
    if skirt == "tiered":
        assert "tier_gather_top" in _ids(d)


@pytest.mark.parametrize("sleeve", ["puff_short", "puff_34", "long_cuff"])
@pytest.mark.parametrize("kind", ["blouse", "dress"])
def test_sleeve_band_is_a_ring_before_it_is_sewn(kind, sleeve):
    """The sleeve hem is already a tube when the band is sewn to it: the band ends are joined into a ring first,
    and that seam is a join that the assembly checks count."""
    combo = ("fitted", "round", "none", sleeve, "plain", "gathered", "plain", "back_buttons")
    sp = dress_spec(combo)
    if kind == "blouse":
        sp["garments"][0]["kind"] = "blouse"
        sp["garments"][0]["components"] = [c for c in sp["garments"][0]["components"]
                                           if c["slot"] in ("bodice", "neckline", "collar", "sleeve", "closure")]
        sp["garments"][0]["components"][0]["type"] = "blouse"
    d = api.draft(dict(spec=sp, size="110"))
    assert "error" not in d, d.get("error")
    band = "T-A-4"
    ring = [s for s in d["seams"] if {(x["piece"], x["edge"]) for x in s["a"] + s["b"]} == {(band, "left"), (band, "right")}]
    assert len(ring) == 1 and ring[0]["kind"] == "seam" and abs(ring[0]["diff"]) < 1e-9
    P = {p["code"]: p for p in d["pieces"]}
    assert {e["seam"] for e in P[band]["edges"] if e["name"] in ("left", "right")} == {"plain_enclosed"}
    ids = [a["id"] for a in d["assembly"]]
    hem = next(i for i in ids if i.startswith("A.gather_sleeve_hem"))
    assert ids.index("A.band_ring") < ids.index(hem)
    assert all(c["ok"] for c in d["assembly_checks"])


def test_example_blouses_join_the_sleeve_band_ends():
    for did in ("D1", "D2", "D4"):
        d = api.draft(dict(design=did, size="110"))
        ids = [a["id"] for a in d["assembly"]]
        assert ids.index("A.band_ring") + 1 == ids.index("A.gather_sleeve_hem"), did


@pytest.mark.parametrize("skirt,closure,slash", [("gathered", "back_buttons", True), ("circle", "back_buttons", False),
                                                 ("a_line", "back_buttons", False), ("tiered", "back_buttons", False),
                                                 ("gathered", "side_placket", False), ("a_line", "side_placket", False),
                                                 ("tiered", "side_placket", False), ("circle", "side_placket", False)])
def test_placket_steps_follow_the_opening(skirt, closure, slash):
    """A placket in a seam is sewn on the seam line (allowance trimmed to 1 cm); only the CB slit of a gathered skirt
    is stay-stitched and clipped as a slash."""
    neck = "keyhole" if closure == "side_placket" else "round"
    d = api.draft(dict(spec=dress_spec(("fitted", neck, "none", "cap", "plain", skirt, "plain", closure)), size="110"))
    assert "error" not in d, d.get("error")
    ids = [a["id"] for a in d["assembly"]]
    assert ("A.placket_stay" in ids) == slash and ("A.placket_stay_seam" in ids) == (not slash)


def test_example_skirt_plackets_are_in_a_seam():
    for did in ("D1", "D2", "D3", "D4"):
        d = api.draft(dict(design=did, size="110"))
        step = next(a for a in d["assembly"] if a["id"].startswith("B.placket_stay"))
        assert step["id"] == "B.placket_stay_seam", did
        assert "Trim the allowance of the opening to 1 cm" in api.render(step["text"])


@pytest.mark.parametrize("closure", ["back_buttons", "back_zip"])
def test_collar_seam_record_covers_cb_to_cb(closure):
    """A collar ends at the CB line: its seam record leaves out the back button facings, so it compares the collar
    with the same CB-to-CB neckline as the seam check (flat collar within 0.3 cm). The frill is gathered to the same
    neckline."""
    recs = {}
    for collar in ("flat", "frill"):
        d = api.draft(dict(spec=dress_spec(("fitted", "round", collar, "cap", "plain", "a_line", "plain", closure)),
                           size="110"))
        assert "error" not in d, d.get("error")
        recs[collar] = next(r for r in d["seams"] if r["a"][0]["piece"] == "T-A-6")
        assert (recs[collar]["outside_b"] > 0) == (closure == "back_buttons")
        if collar == "flat":
            chk = next(c for c in d["seam_checks"] if c["text"]["code"] == "seamcheck.collar")
            assert abs(recs[collar]["length_b"] - chk["text"]["values"]["neck"]) < 1e-3
            assert abs(recs[collar]["diff"]) <= 0.3
    assert abs(recs["flat"]["length_b"] - recs["frill"]["length_b"]) < 1e-6


def test_frill_collar_seam_counts_only_the_gathered_length():
    """The frill strip's end allowances are not gathered onto the neckline: the seam record gives the set ratio."""
    d, _ = _draft(("fitted", "round", "frill", "cap", "plain", "gathered", "plain", "back_buttons"))
    sm = next(s for s in d["seams"] if s["a"][0]["piece"].endswith("-6"))
    assert sm["outside_a"] > 0
    assert abs(sm["length_a"] / sm["length_b"] - 1.8) < 0.01
def test_band_over_an_unknown_garment_is_an_error_code():
    spec = {"spec": 1, "id": "T", "title": "t", "garments": [
        {"code": "B", "kind": "skirt", "fabric": "linen", "components": [
            {"slot": "skirt", "type": "gathered"}, {"slot": "waist", "type": "waistband"},
            {"slot": "closure", "type": "placket"}]},
        {"code": "E", "kind": "band", "fabric": "linen", "components": [
            {"slot": "band", "type": "ring_band", "params": {"over": "Z"}}]}]}
    d = api.draft(dict(spec=spec, size="110"))
    codes = [e["code"] for e in d.get("errors") or [d.get("error")] if e]
    assert "spec.band_over" in codes, d.get("errors") or d.get("error")


def test_cb_placket_goes_on_before_the_skirt_is_sewn_to_the_bodice():
    """A back-button dress opens below the waist at CB, in the skirt only: its placket goes on before the waist
    seam (the strip ends are caught in it); a side placket crosses the waist seam, so it goes on after it."""
    for skirt in ("gathered", "circle", "a_line"):
        d, _ = _draft(("fitted", "round", "flat", "cap", "plain", skirt, "plain", "back_buttons"))
        ids = _ids(d)
        assert ids.index("placket_bartack_cb") < ids.index("skirt_to_bodice"), skirt
        assert "collar_place_dress" in ids and "collar_place" not in ids
    d, _ = _draft(("fitted", "keyhole", "none", "cap", "plain", "gathered", "plain", "side_placket"))
    ids = _ids(d)
    assert ids.index("skirt_to_bodice") < ids.index("placket_sew") and "placket_bartack" in ids

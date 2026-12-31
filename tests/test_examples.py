"""The example designs D1 to D4 as a pilot user opens them: data outside the golden comparison (figure data of the
steps, seam checks, marks) on the size grid 104 to 152 cm."""
import re

import pytest

from dressgen import api

SIZES = ("104", "110", "122", "140", "152")
CASES = [(d, s) for d in ("D1", "D2", "D3", "D4") for s in SIZES]


@pytest.fixture(scope="module")
def drafts():
    return {(d, s): api.draft(dict(design=d, size=s)) for d, s in CASES}


@pytest.mark.parametrize("did,s", CASES)
def test_every_joined_edge_is_in_a_step(drafts, did, s):
    """The app draws a step figure from the step's joins: every edge that a seam joins appears in a step."""
    d = drafts[(did, s)]
    drawn = {(x["piece"], x["edge"]) for st in d["assembly"] for j in st["joins"] for x in (j["a"], j["b"])}
    joined = {(x["piece"], x["edge"]) for sm in d["seams"] for x in sm["a"] + sm["b"]}
    assert not joined - drawn, sorted(joined - drawn)


@pytest.mark.parametrize("did,s", CASES)
def test_skirt_and_huipil_seam_checks(drafts, did, s):
    d = drafts[(did, s)]
    codes = {c["text"]["code"]: c for c in d["seam_checks"]}
    band = codes.get("seamcheck.waistband") or codes.get("seamcheck.gathers_band")
    assert band is not None and band["ok"], api.render(band["text"]) if band else "no waistband check"
    if did == "D3":
        assert codes["seamcheck.head_neck"]["ok"]
    assert all(c["ok"] for c in d["seam_checks"])


@pytest.mark.parametrize("did,s", CASES)
def test_waistband_button_and_buttonhole(drafts, did, s):
    """The button sits on the 3 cm underlap; the buttonhole is in the overlapping end, clear of the band end."""
    wb = next(p for p in drafts[(did, s)]["pieces"] if p["code"] == f"{did}-C")
    W = wb["bounds"][2] - wb["bounds"][0]
    button = [m for m in wb["marks"] if m["kind"] == "button"]
    holes = [m for m in wb["marks"] if m["kind"] == "buttonhole"]
    assert len(button) == 1 and len(holes) == 1
    assert 1.0 <= button[0]["x"] <= 4.0                      # underlap: from the 1 cm allowance to the first CB notch
    assert W - 1.0 - 1.7 / 2 - holes[0]["x"] >= 0.6         # 17 mm hole ends at least 0.6 cm from the finished end
    assert abs((W - 1.0 - holes[0]["x"]) - (button[0]["x"] - 1.0)) <= 1.0   # hole and button meet when lapped


@pytest.mark.parametrize("did,s", [c for c in CASES if c[0] != "D3"])
def test_back_buttonholes(drafts, did, s):
    """Horizontal 12 mm buttonholes start 0.3 cm past CB in the 1.5 cm extension: the 10 mm button on the CB line
    stays inside the finished edge. Their count is the count in the step."""
    d = drafts[(did, s)]
    back = next(p for p in d["pieces"] if p["code"] == f"{did}-A-2")
    holes = [m for m in back["marks"] if m["kind"] == "buttonhole"]
    for m in holes:
        outer = m["x"] - 0.6
        assert abs(outer + 0.3) < 1e-6
        assert outer - 0.5 >= -1.5                            # button rim inside the fold of the extension
    step = next(a for a in d["assembly"] if a["id"].endswith("buttons_back"))
    assert int(re.search(r"Make (\d+) ", api.render(step["text"])).group(1)) == len(holes)


def test_separate_skirts_take_a_waistband():
    """Every skirt type drafts as a separate skirt with the waistband, and its waist is sewn to the band."""
    for sk in ("circle", "gathered", "gored", "a_line", "tiered"):
        spec = {"spec": 1, "id": "T", "title": "t", "garments": [
            {"code": "B", "kind": "skirt", "fabric": "linen", "components": [
                {"slot": "skirt", "type": sk}, {"slot": "waist", "type": "waistband"},
                {"slot": "closure", "type": "placket"}, {"slot": "hem", "type": "plain"}]}]}
        d = api.draft(dict(spec=spec, size="110"))
        assert "error" not in d, sk
        band = [s for s in d["seams"] if s["b"][0]["piece"] == "T-B-8"]
        assert band and abs(band[0]["length_b"] - 63.0) < 0.01, sk
        assert all(c["ok"] for c in d["seam_checks"]), sk


@pytest.mark.parametrize("did,s", CASES)
def test_flat_petticoat_stays_under_the_skirt(drafts, did, s):
    """The petticoat lace in the front flat is never wider than the widest skirt hem over it."""
    shapes = drafts[(did, s)]["flat"]["shapes"]
    lace = [x for sh in shapes if sh["part"] == "lace" for x, _ in sh["pts"]]
    skirt = [x for sh in shapes if sh["part"] in ("skirt", "ruffle") and sh["kind"] in ("body", "lace") for x, _ in sh["pts"]]
    if lace and skirt:
        assert max(abs(x) for x in lace) <= max(abs(x) for x in skirt) + 0.01


@pytest.mark.parametrize("fraction,n", [(0.5, 2), (0.75, 3), (1.0, 4)])
def test_separate_circle_skirt_takes_its_fraction(fraction, n):
    """A separate circle skirt is cut in round(4 x fraction) quarter panels, all sewn to the waistband, and its
    seam step does not name CF and side seams that a part circle does not have."""
    spec = {"spec": 1, "id": "T", "title": "t", "garments": [
        {"code": "B", "kind": "skirt", "fabric": "linen", "components": [
            {"slot": "skirt", "type": "circle", "params": {"fraction": fraction}}, {"slot": "waist", "type": "waistband"},
            {"slot": "closure", "type": "placket"}, {"slot": "hem", "type": "plain"}]}]}
    d = api.draft(dict(spec=spec, size="110"))
    q = next(p for p in d["pieces"] if p["code"] == "T-B-1")
    assert q["cut"]["n"] == n
    assert all(c["ok"] for c in d["seam_checks"] + d["assembly_checks"])
    step = next(a for a in d["assembly"] if a["id"].startswith("B.circle_seams"))
    assert ("centre-front" in api.render(step["text"])) == (n == 4)


@pytest.mark.parametrize("s", SIZES)
def test_rebozo_fringe_inside_the_length(drafts, s):
    """The 6 cm fringe is pulled from each end inside the cut length: the ends have no allowance, so each free end,
    fringe included, is the tie check value and at most 35 cm."""
    d = drafts[("D1", s)]
    sash = next(p for p in d["pieces"] if p["code"] == "D1-S")
    ends = {e["name"]: e for e in sash["edges"] if e["name"] in ("left", "right")}
    assert all(e["sa"] == 0.0 for e in ends.values())
    length = sash["bounds"][2] - sash["bounds"][0]            # cut length = sewn length: no allowance at the ends
    tie = next(c for c in d["seam_checks"] if c["text"]["code"] == "seamcheck.tie")
    free = tie["text"]["values"]["free"]
    assert free <= 35.0 + 1e-9 and tie["ok"]
    assert abs(sash["note"]["values"]["free"] - free) < 1e-9
    assert sash["note"]["values"]["fringe"] == 6.0
    from dressgen.garments import EASE
    assert abs(length - (d["measurements"]["waist"]["value"] + EASE["waistband_waist"] + 2 * free)) < 1e-6
    step = next(a for a in d["assembly"] if a["id"] == "S.rebozo_fringe")
    assert "Pull out the cross threads for 6 cm" in api.render(step["text"])


@pytest.mark.parametrize("did,s", CASES)
def test_waistband_labels_follow_the_opening(drafts, did, s):
    """The D2 wełniak opens at the left side seam, the other skirts at CB: the waistband labels and the waistband
    steps name the opening the skirt has. The notches stay at the quarter points."""
    d = drafts[(did, s)]
    wb = next(p for p in d["pieces"] if p["code"] == f"{did}-C")
    names = [l["text"]["code"] for l in wb["labels"] if l["text"]["code"] in ("label.cb", "label.cf", "label.side")]
    side = did == "D2"
    want = ["side", "cf", "side", "cb", "side"] if side else ["cb", "side", "cf", "side", "cb"]
    assert names == [f"label.{t}" for t in want]
    steps = {a["id"]: api.render(a["text"]) for a in d["assembly"] if a["garment"] == "B"}
    match = steps.get("B.waistband_match_side" if side else "B.waistband_match")
    sew = steps.get("B.waistband_sew_side" if side else "B.waistband_sew")
    assert match and sew
    assert ("back of the left side seam" in match and "back of the left side seam" in sew) == side
    assert ("left back" in match) == (not side)


@pytest.mark.parametrize("skirt,at", [("gathered", "side"), ("circle", "cb"), ("gored", "cb"), ("a_line", "cb"),
                                      ("tiered", "cb")])
def test_separate_skirt_waistband_names_its_opening(skirt, at):
    spec = {"spec": 1, "id": "T", "title": "t", "garments": [
        {"code": "B", "kind": "skirt", "fabric": "linen", "components": [
            {"slot": "skirt", "type": skirt}, {"slot": "waist", "type": "waistband"},
            {"slot": "closure", "type": "placket"}, {"slot": "hem", "type": "plain"}]}]}
    d = api.draft(dict(spec=spec, size="110"))
    wb = next(p for p in d["pieces"] if p["code"] == "T-B-8")
    first = next(l["text"]["code"] for l in wb["labels"] if l["text"]["code"] in ("label.cb", "label.side"))
    assert first == f"label.{at}"
    assert any(a["id"] == ("B.waistband_match_side" if at == "side" else "B.waistband_match") for a in d["assembly"])


@pytest.mark.parametrize("s", SIZES)
def test_curved_band_is_a_ring_before_it_is_topstitched(drafts, s):
    """D1-E: the band quarters are joined into a ring (pressed open), then the edges are turned and topstitched."""
    d = drafts[("D1", s)]
    ids = [a["id"] for a in d["assembly"] if a["garment"] == "E"]
    assert ids == ["E.band_match", "E.band_turn", "E.band_topstitch"]
    match = next(a for a in d["assembly"] if a["id"] == "E.band_match")
    assert "into a ring" in api.render(match["text"])
    assert {j["a"]["seam"] for j in match["joins"]} == {"plain_open_overlocked"}


@pytest.mark.parametrize("did,s", [c for c in CASES if c[0] != "D3"])
def test_button_stand_interfacing_reaches_past_cb(drafts, did, s):
    """The step puts the interfacing from the given distance past the CB line to the facing edge; the drafted piece
    is exactly that wide (the facing edge is the lowest x of the back neck, CB is x = 0)."""
    d = drafts[(did, s)]
    P = {p["code"]: p for p in d["pieces"]}
    stand, back = P[f"{did}-A-7"], P[f"{did}-A-2"]
    facing_x = next(e for e in back["edges"] if e["name"] == "facing")["pts"][0][0]
    step = next(a for a in d["assembly"] if a["id"] == "A.interface_stand")
    past = step["text"]["values"]["past"]
    assert abs((stand["bounds"][2] - stand["bounds"][0]) - (past - facing_x)) < 1e-6
    assert f"from {past:g} cm past the CB line to the facing edge" in api.render(step["text"])


@pytest.mark.parametrize("fabric,key", [("cotton velvet, black", "G.vest_interface_pile"),
                                        ("linen, red", "G.vest_interface")])
def test_vest_interfacing_is_not_fused_on_velvet(fabric, key):
    spec = {"spec": 1, "id": "T", "title": "t", "garments": [
        {"code": "G", "kind": "vest", "fabric": fabric, "components": [{"slot": "bodice", "type": "princess_vest"}]}]}
    d = api.draft(dict(spec=spec, size="110"))
    step = next(a for a in d["assembly"] if a["id"].startswith("G.vest_interface"))
    assert step["id"] == key
    assert ("Do not fuse velvet" in api.render(step["text"])) == key.endswith("_pile")


@pytest.mark.parametrize("s", SIZES)
def test_collar_seam_record_matches_the_seam_check(drafts, s):
    """D4: the seams[] record of the flat collar compares it with the CB-to-CB neckline (the back button facings are
    outside the seam), and gives the same lengths as seamcheck.collar."""
    d = drafts[("D4", s)]
    rec = next(r for r in d["seams"] if r["a"][0]["piece"] == "D4-A-6" and r["a"][0]["edge"] == "neck")
    chk = next(c for c in d["seam_checks"] if c["text"]["code"] == "seamcheck.collar")
    v = chk["text"]["values"]
    assert rec["outside_b"] > 0
    assert abs(rec["length_a"] - v["collar"]) < 1e-3 and abs(rec["length_b"] - v["neck"]) < 1e-3
    assert abs(abs(rec["diff"]) - v["d"]) < 1e-3 and abs(rec["diff"]) <= 0.3


@pytest.mark.parametrize("did,s", CASES)
def test_buttonhole_marks_have_their_real_length(drafts, did, s):
    """Each buttonhole mark carries its length: 17 mm on the waistband (15 mm button), 12 mm on the blouse back
    (10 mm buttons), as the steps say; the pattern sheet draws it at that length."""
    from dressgen import designs as DZ, pattern_out as PO
    from dressgen.garments import WAISTBAND_BUTTONHOLE
    from dressgen.components import BUTTONHOLE
    d = drafts[(did, s)]
    P = {p["code"]: p for p in d["pieces"]}
    holes = [m for m in P[f"{did}-C"]["marks"] if m["kind"] == "buttonhole"]
    assert [m["length"] for m in holes] == [WAISTBAND_BUTTONHOLE] == [1.7]
    steps = {a["id"]: api.render(a["text"]) for a in d["assembly"]}
    assert "buttonhole 17 mm" in steps["B.waistband_button"]
    if did != "D3":
        back = [m for m in P[f"{did}-A-2"]["marks"] if m["kind"] == "buttonhole"]
        assert back and all(m["length"] == BUTTONHOLE == 1.2 for m in back)
        assert "buttonholes 12 mm" in steps["A.buttons_back"]
    if s == "110":
        from dressgen.sizes import SIZES as CHART
        wb = next(p for p in DZ.draft(did, CHART["110"]).pieces if p.code == f"{did}-C")
        svg = PO.piece_svg(wb, 0.0, 0.0, "110")
        (k, (x, y), length), = [m for m in wb.marks if m[0] == "buttonhole"]
        x0, x1 = (x - length / 2) * PO.MM, (x + length / 2) * PO.MM
        assert f"M{x0:.1f},{y * PO.MM:.1f} L{x1:.1f},{y * PO.MM:.1f}" in svg


@pytest.mark.parametrize("size,height,kind", [("104", None, "dot"), ("110", None, "dot"), ("116", None, "dot"),
                                              ("122", None, "button"), ("152", None, "button"),
                                              ("110", 119, "dot"), ("122", 121.5, "dot"), ("116", 122, "button")])
def test_d4_trim_has_no_small_hard_parts_below_122(size, height, kind):
    """D4 gorset trim: padded satin-stitch dots 11 mm below 122 cm (chart sizes and custom heights), covered
    buttons from 122 cm, in the marks, notions, flat, and steps alike."""
    d = api.draft(dict(design="D4", size=size, measurements={"height": height} if height else {}))
    assert "error" not in d
    fr = next(p for p in d["pieces"] if p["code"] == "D4-G-1")
    marks = [m for m in fr["marks"] if m["kind"] in ("dot", "button")]
    assert len(marks) == 5 and {m["kind"] for m in marks} == {kind}
    assert all(abs(m["x"] - 2.7) < 1e-9 for m in marks)
    if kind == "dot":
        assert all(m["diameter"] == 1.1 for m in marks)
    trim = [n for n in d["notions"] if "11 mm" in n and ("dot" in n or "covered" in n)]
    assert len(trim) == 1 and ("padded satin-stitch dots" in trim[0]) == (kind == "dot")
    assert ("covered" in trim[0]) == (kind == "button")
    flat = [s for s in d["flat"]["shapes"] if s["part"] == "vest" and s["kind"] in ("dot", "button")]
    assert len(flat) == 10 and {s["kind"] for s in flat} == {kind}
    steps = [s for s in d["assembly"] if s["group"].startswith("d4_gorset_trim")]
    grp = "d4_gorset_trim_dots" if kind == "dot" else "d4_gorset_trim"
    assert [s["id"] for s in steps] == [f"{grp}.{i}" for i in (1, 2, 3, 4)]
    text = " ".join(api.render(s["text"]) for s in steps)
    assert ("dot" in text) == (kind == "dot") and ("button" in text) == (kind == "button")


@pytest.mark.parametrize("s", SIZES)
def test_d4_trim_is_worked_flat_and_clears_the_collar(drafts, s):
    """D4 gorset trim: worked on the flat centre fronts (after the interfacing, before the princess seams, so the lining
    covers the back of the stitches); the cord is couched on each front and never crosses the opening; the first row is
    1.2 cm or more below the gorset neck and below the blouse collar edge that lies over the gorset."""
    from dressgen.designs import D4_TRIM_CLEAR, D4_TRIM_FROM_CF, D4_TRIM_MM
    d = drafts[("D4", s)]
    ids = [x["id"] for x in d["assembly"]]
    trim = [i for i, x in enumerate(ids) if x.startswith("d4_gorset_trim")]
    assert ids.index("G.vest_interface_pile") < trim[0] and trim[-1] < ids.index("G.vest_princess")
    text = " ".join(api.render(x["text"]) for x in d["assembly"] if x["id"].startswith("d4_gorset_trim"))
    assert "on each front separately" in text and "never crosses the opening" in text
    P = {p["code"]: p for p in d["pieces"]}
    y0 = min(m["y"] for m in P["D4-G-1"]["marks"] if m["kind"] in ("dot", "button"))
    out = next(e["pts"] for e in P["D4-A-6"]["edges"] if e["name"] == "outer")
    r = D4_TRIM_MM / 20.0
    edge = max(y for (x0, ya), (x1, yb) in zip(out, out[1:]) for t in [i / 50 for i in range(51)]
               for x, y in [(x0 + t * (x1 - x0), ya + t * (yb - ya))] if abs(x - D4_TRIM_FROM_CF) <= r)
    neck = next(e["pts"] for e in P["D4-G-1"]["edges"] if e["name"] == "cf")[-1][1]
    assert y0 - edge >= D4_TRIM_CLEAR - 0.05 and y0 - neck >= D4_TRIM_CLEAR - 1e-3
    # the last row clears the waist seam line at the trim by 1.2 cm (the presser foot passes the button or dot)
    y1 = max(m["y"] for m in P["D4-G-1"]["marks"] if m["kind"] in ("dot", "button"))
    (xa, ya), (xb, yb) = next(e["pts"] for e in P["D4-G-1"]["edges"] if e["name"] == "waist")
    waist = ya + (D4_TRIM_FROM_CF - xa) / (xb - xa) * (yb - ya)
    assert waist - y1 >= D4_TRIM_CLEAR - 1e-3
    # the trim line runs from the neck seam line to the waist seam line, as the ribbon does
    (tx0, ty0), (tx1, ty1) = next(l["pts"] for l in P["D4-G-1"]["lines"] if l["style"] == "place" and l["pts"][0][0] == 0.9)
    assert ty0 < neck and ty1 > waist


@pytest.mark.parametrize("did", ("D1", "D2", "D4"))
def test_skirt_steps_name_the_underlap_and_gather_before_the_band(drafts, did):
    """A CB skirt placket names the left-back side as the underlap; D2's gathering note comes before the waistband
    is sewn; the D1 fringe is stay-stitched before the threads are pulled."""
    d = drafts[(did, "110")]
    ids = [x["id"] for x in d["assembly"]]
    bart = [x for x in ids if x.startswith("B.placket_bartack")]
    if did in ("D1", "D4"):
        assert bart == ["B.placket_bartack_cb"]
    if "B.gathered_fullness" in ids:
        assert ids.index("B.gathered_fullness") < ids.index(next(x for x in ids if x.startswith("B.waistband_sew")))
    if did == "D1":
        fr = next(api.render(x["text"]) for x in d["assembly"] if x["id"].endswith("rebozo_fringe"))
        assert fr.index("short straight stitches") < fr.index("Pull out")


@pytest.mark.parametrize("s", SIZES)
def test_d4_peplum_tabs_are_cotton_sateen(drafts, s):
    """D4 peplum tabs: cobalt cotton sateen (velvet does not hold the two folds), bound in contrast (rosa) bias."""
    d = drafts[("D4", s)]
    tab = next(p for p in d["pieces"] if p["code"] == "D4-G-5")
    assert tab["fabric"].startswith("cotton sateen, cobalt") and "velvet" not in tab["fabric"]
    assert tab["cut"]["nap"] == "none"
    rows = [f for f in d["fabric"] if any(p["piece"] == "D4-G-5" for p in f["pieces"])]
    assert [f["fabric"] for f in rows] == [tab["fabric"]] and rows[0]["buy_m"] > 0
    velvet = next(f for f in d["fabric"] if f["fabric"] == "cotton velvet, cobalt")
    assert "D4-G-5" not in [p["piece"] for p in velvet["pieces"]]
    step = next(x for x in d["assembly"] if x["id"].endswith("vest_tabs"))
    assert "velvet" not in api.render(step["text"])


@pytest.mark.parametrize("did", ["D1", "D2", "D3", "D4"])
@pytest.mark.parametrize("s", SIZES)
def test_notions_give_counts_and_lengths_for_the_size(drafts, did, s):
    """The notions of one size give its own counts and lengths (no range, no placeholder); the blouse buttons and
    the gorset hooks match the marks on the pieces."""
    d = drafts[(did, s)]
    assert not [n for n in d["notions"] if "{" in n or "4-5" in n]
    P = {p["code"]: p for p in d["pieces"]}
    for code, kind, word in ((f"{did}-A-2", "buttonhole", "buttons 10 mm (blouse)"),
                             (f"{did}-G-1", "hook", "pairs hooks and eyes (gorset)")):
        if code in P:
            n = sum(1 for m in P[code]["marks"] if m["kind"] == kind)
            assert any(x.startswith(f"{n} ") and word in x for x in d["notions"]), (code, d["notions"])
    if did == "D4":
        for word in ("rosa cotton cord", "bias binding", "brown cotton cord"):
            assert any(word in x and (" cm" in x or " m " in x) for x in d["notions"]), word


def test_d4_flat_draws_the_lacing_as_a_zigzag():
    """The D4 lacing cord runs from row to row on alternate sides (a zigzag), not across each row (a ladder)."""
    from dressgen import designs as DZ
    pts = DZ.d4_cord_points(2.7, [10.0, 15.0, 20.0, 25.0, 30.0])
    assert all(a[1] < b[1] and a[0] == -b[0] for a, b in zip(pts, pts[1:]))


@pytest.mark.parametrize("size,kind", (("110", "tie"), ("122", "clip"), ("152", "clip")))
def test_d1_hair_bow_has_no_clip_below_122(size, kind):
    """D1 hair: the ribbon bow with a ceibo and a dahlia, as the pictures show. It goes on a covered clip from 122 cm and on
    a covered elastic hair tie below 122 cm (no small hard parts), and its materials are in the notions."""
    d = api.draft(dict(design="D1", size=size))
    steps = [s for s in d["assembly"] if s["group"].startswith("d1_bow")]
    assert steps and {s["group"] for s in steps} == {"d1_bow_tie" if kind == "tie" else "d1_bow"}
    text = " ".join(api.render(s["text"]) for s in steps)
    assert "ceibo" in text and "dahlia" in text and "headband" not in text
    assert ("hair clip" in text) == (kind == "clip")
    notions = " ".join(d["notions"])
    assert "ribbon 25 mm, 50 cm" in notions and ("Hair clip" in notions) == (kind == "clip")
    assert not any(s["group"] == "wianek" for s in d["assembly"])

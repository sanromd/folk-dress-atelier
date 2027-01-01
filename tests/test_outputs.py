"""Outputs of any spec with no designs.py entry: flats front and back, embroidery previews, transfers and thread
tables, render prompts, and the booklet (atelier-studio plan 10.4, E2 task 3)."""
import copy
import csv
import json
import os

import pytest
from pypdf import PdfReader

from dressgen import api, flat as FL, outputs as O, spec as SP
from dressgen.sizes import SIZES

HERE = os.path.dirname(__file__)
D1_EMB = json.load(open(os.path.join(HERE, "fixtures", "D1_embroidery.json"), encoding="utf-8"))

BRIEF = """# Design brief: test

## Freedom
- [client] level: guided

## Wearer
- [client] label: Wearer 1
- [client] height_cm: 110
- [client] colouring: skin warm olive, eyes brown, hair brown

## Palette
- [client] colour: cochineal red, #a4161a, skirt
- [client] colour: ivory, #f2ead8, blouse

## Must avoid
- [client] avoid: black
"""


def renamed(did="D1"):
    """An example spec under a new id, so no designs.py entry exists for it."""
    sp = copy.deepcopy(SP.load(did))
    sp["id"] = "X" + did[1]
    sp["title"] = "Test"
    sp.pop("placements", None)          # a placement set belongs to its example design
    mine = lambda g: not (g == "embroidery_transfer" or g[:3] in ("d1_", "d2_", "d3_", "d4_"))
    for k in ("before", "after"):       # so do its own step groups: a new design writes its own steps
        if k in sp:
            sp[k] = [g for g in sp[k] if mine(g)]
    if "notes" in sp:
        sp["notes"] = [n for n in sp["notes"] if mine(n.get("group", ""))]
    return sp


@pytest.mark.parametrize("did", ["D1", "D2", "D3", "D4"])
def test_back_flat(did):
    ctx = SP.draft(SP.load(did), SIZES["110"])
    b = FL.flat(ctx, "back")
    assert b["view"] == "back" and b["shapes"]
    kinds = {s["kind"] for s in b["shapes"]}
    assert "body" in kinds
    if did == "D1":       # blouse back buttons from the buttonhole marks, and the sash knot with its free ends
        back = next(p for p in ctx.pieces if p.code == "D1-A-2")
        holes = [m for m in back.marks if m[0] == "buttonhole"]
        assert sum(1 for s in b["shapes"] if s["kind"] == "button" and s["garment"] == "A") == len(holes)
        tails = [s for s in b["shapes"] if s["part"] == "tail"]
        assert len(tails) == 2 and b["shapes"][-1]["part"] == "tail"


def test_api_gives_both_flats():
    r = api.draft(dict(spec=renamed(), size="110"))
    assert r["flat"]["view"] == "front" and r["flat_back"]["view"] == "back"


def test_write_all(tmp_path):
    bp = tmp_path / "brief.md"
    bp.write_text(BRIEF, encoding="utf-8")
    out = tmp_path / "out"
    files = O.write_all(renamed(), str(out), D1_EMB, str(bp), "122")
    for k in ("flat_front", "flat_back", "threads", "render_prompts", "booklet"):
        assert os.path.getsize(files[k]) > 1000, k
    for m in ("poblana_band", "d1_skirt_band"):
        assert (out / "embroidery" / f"{m}_preview.png").exists()
    for f in ("d1_skirt_band_transfer_122_A4.pdf", "poblana_band_place_X1-A-1_122_A4.pdf", "poblana_band_place_X1-A-4_122_A4.pdf"):
        tr = PdfReader(str(out / "embroidery" / f))
        box = tr.pages[0].mediabox                                    # A4 portrait, 210 x 297 mm in points
        assert abs(float(box.width) - 595.3) < 1 and abs(float(box.height) - 841.9) < 1
        assert "100 mm" in tr.pages[-1].extract_text() or "100 mm" in tr.pages[0].extract_text()
    assert (out / "embroidery" / "poblana_band_chart_A4.pdf").exists()                 # counted motif: symbol chart
    along = PdfReader(files["along_d1_skirt_band_1"])                                   # curved transfer of the band
    assert "100 mm" in along.pages[0].extract_text() and len(along.pages) >= 2
    assert not (out / "embroidery" / "poblana_band_transfer_122_A4.pdf").exists()      # counted: chart + template
    rows = list(csv.DictReader(open(files["threads"], encoding="utf-8")))
    assert {r["motif"] for r in rows} == {"poblana_band", "d1_skirt_band"}
    assert all(r["code"].startswith("DMC ") and r["hex"].startswith("#") for r in rows)
    assert all(r["strands"] in ("2", "3") and float(r["skeins_8m"]) > 0 for r in rows)
    buy = list(csv.DictReader(open(files["threads_to_buy"], encoding="utf-8")))
    assert len({r["thread"] for r in buy}) == len(buy) and all(int(r["skeins_8m"]) >= 1 for r in buy)
    assert all(r["source"].startswith("inferred") for r in buy)
    pr = open(files["render_prompts"], encoding="utf-8").read()
    assert "exactly these pieces and nothing else" in pr
    assert "skin warm olive, eyes brown, hair brown" in pr and "#a4161a" in pr and "Also avoid: black" in pr
    assert "China Poblana bead bands" in pr and "cotton lawn, ivory" in pr
    assert "110 cm tall" in pr                           # the wearer in the brief, not the size drafted to grow into
    pdf = PdfReader(files["booklet"])
    text = " ".join(p.extract_text() for p in pdf.pages)
    assert len(pdf.pages) >= 3 and "Assembly" in text and "Embroidery" in text
    for words in ("Toile fitting checklist", "Finished measurements", "14-count", "Skeins", "open flames", "test square",
                  "drafted for 122 cm (room to grow)", "Order of work", "Other materials", "Calico", "Waste canvas", "Prewash", "Embroidery: "):
        assert words in text, words
    assert " she " not in pr and " her " not in pr


def test_write_all_refuses_a_spec_that_fails_strict(tmp_path):
    sp = renamed()
    sp["garments"][0]["components"][2]["params"]["band_w"] = 99
    with pytest.raises(SP.SpecError):
        O.write_all(sp, str(tmp_path))


def test_palette_colours_by_place():
    from dressgen import brief as BR
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(BRIEF)
    cols = O.palette_colours(renamed(), BR.parse(f.name))
    # by place (blouse A, skirt B), or by the colour name in the fabric (ivory linen band E, celeste/ivory sash S)
    assert {k: v for k, v in cols.items() if ":" not in k} == {"A": "#f2ead8", "B": "#a4161a", "E": "#f2ead8", "S": "#f2ead8"}
    # by the colour's name as a whole word in each fabric, the bands and waistband included
    assert cols["fabric:cotton-linen, cochineal"] == "#a4161a" and "fabric:cotton-linen, emerald" not in cols
    assert cols["fabric:cotton stripe celeste/ivory"] == "#f2ead8"
    assert cols["word:cotton-linen, emerald"] == O.COLOUR_WORDS["emerald"]      # no palette colour: the fabric's word


def test_wearer_height_and_size():
    from dressgen import brief as BR
    import tempfile
    for text, h, size in (("113", 113.0, "116"), ("about 4 years, 110", None, "110"), ("300", None, "110")):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(BRIEF.replace("height_cm: 110", f"height_cm: {text}"))
        b = BR.parse(f.name)
        assert O.wearer_height(b) == h and O.size_for(O.wearer_height(b)) == size
    assert O.size_of("113").height == 116 and O.size_of("122").height == 122


def test_hem_on_the_wearer(tmp_path):
    bp = tmp_path / "brief.md"
    bp.write_text(BRIEF, encoding="utf-8")
    sp = renamed()
    ctx = SP.draft(sp, SIZES["152"])
    clear, ok, text = O.wearer_hem(ctx, 110.0)                 # a 152 cm skirt on a 110 cm wearer
    assert not ok and text.code == "check.hem_wearer_tuck" and text.values["up"] > 0
    assert O.wearer_hem(SP.draft(sp, SIZES["110"]), 110.0)[2].code == "check.hem_wearer"
    files = O.write_all(sp, str(tmp_path / "out"), None, str(bp), "152")
    txt = " ".join(p.extract_text() for p in PdfReader(files["booklet"]).pages)
    assert "growth tuck" in txt
    assert "taken up with a growth tuck" in open(files["render_prompts"], encoding="utf-8").read()


def test_order_of_work_reads_no_prose(tmp_path):
    emb = copy.deepcopy(D1_EMB)
    emb["motifs"][1]["name"] = "Garland after assembly step two"
    files = O.write_all(renamed(), str(tmp_path / "out"), emb, None, "110")
    txt = " ".join(p.extract_text() for p in PdfReader(files["booklet"]).pages)
    assert "Order of work" in txt and "Embroidery: Garland after assembly step two" in txt


@pytest.mark.parametrize("bad", ["nan", "999", "-5", True, None, "abc"])
def test_size_of_refuses_bad_sizes(bad):
    with pytest.raises(KeyError):
        O.size_of(bad)


def test_prompt_and_flat_details(tmp_path):
    bp = tmp_path / "brief.md"
    bp.write_text(BRIEF, encoding="utf-8")
    files = O.write_all(renamed(), str(tmp_path / "out"), D1_EMB, str(bp), "122")
    pr = open(files["render_prompts"], encoding="utf-8").read()
    for words in ("five small buttons", "lace edge shows 2 cm", "stopping just above the skirt band", "growth tuck", "Mexican pink"):
        assert words in pr, words
    assert "#2f7a3a" not in pr and "CF fold" not in pr            # colours as words; no seamstress terms
    svg = open(tmp_path / "out" / "flat_front.svg", encoding="utf-8").read()
    assert O.COLOUR_WORDS["celeste"] in svg and "linen, ivory" in svg   # the stripe's second colour; every fabric

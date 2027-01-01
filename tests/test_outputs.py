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
        assert (out / "embroidery" / f"{m}_transfer_122.pdf").exists()
    rows = list(csv.DictReader(open(files["threads"], encoding="utf-8")))
    assert {r["motif"] for r in rows} == {"poblana_band", "d1_skirt_band"}
    assert all(r["code"].startswith("DMC ") and r["hex"].startswith("#") for r in rows)
    pr = open(files["render_prompts"], encoding="utf-8").read()
    assert "exactly these pieces and nothing else" in pr
    assert "skin warm olive, eyes brown, hair brown" in pr and "#a4161a" in pr and "Also avoid: black" in pr
    assert "Poblana bead band" in pr and "cotton lawn, ivory" in pr
    assert "122 cm tall" in pr
    pdf = PdfReader(files["booklet"])
    text = " ".join(p.extract_text() for p in pdf.pages)
    assert len(pdf.pages) >= 3 and "Assembly" in text and "Embroidery" in text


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
    assert cols == {"A": "#f2ead8", "B": "#a4161a", "E": "#f2ead8", "S": "#f2ead8"}

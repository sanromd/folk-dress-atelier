"""Embroidery format version 1 (docs/embroidery.md; atelier-studio plan 10.4, E2 task 1)."""
import copy
import json
import os

import pytest
import shapely

from dressgen import api, compositions as K, embfmt as F, spec as SP
from dressgen.placement import placements
from dressgen.sizes import SIZES

HERE = os.path.dirname(__file__)
D1_EMB = json.load(open(os.path.join(HERE, "fixtures", "D1_embroidery.json"), encoding="utf-8"))
GRID = [str(h) for h in range(104, 141, 6)] + ["152"]


def d1_spec(emb=None):
    sp = copy.deepcopy(SP.load("D1"))
    sp["placements"] = copy.deepcopy(emb or D1_EMB)
    return sp


def codes(errs):
    return {e.code for e in errs}


def test_fixture_is_current():
    import importlib.util
    spec = importlib.util.spec_from_file_location("export", os.path.join(HERE, "..", "tools", "export_embroidery.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert json.loads(json.dumps(mod.d1(), ensure_ascii=False)) == D1_EMB


def test_d1_fixture_validates_in_spec():
    assert SP.validate(d1_spec()) == []


@pytest.mark.parametrize("size", ["110", "122", "152"])
def test_d1_format_matches_placement_py(size):
    ctx = SP.draft(SP.load("D1"), SIZES[size])
    old = placements("D1", size, ctx.pieces)
    new = F.place(D1_EMB, ctx, "D1")
    assert len(old) == len(new)
    for o, (n, c) in zip(old, new):
        assert n.piece == o.piece
        assert shapely.hausdorff_distance(o.geom.boundary, n.geom.boundary, densify=0.05) <= 0.1   # 1 mm
        assert c == []


def test_d1_format_passes_every_check_on_the_grid():
    assert F.check(d1_spec(), GRID) == []


def test_api_draft_with_format():
    r = api.draft(dict(spec=d1_spec(), size="122"))
    assert "error" not in r
    assert [p["piece"] for p in r["placements"]] == ["D1-A-1", "D1-A-4", "D1-E"]
    assert all(p["fits"] and p["checks"] == [] and p["transfer"] for p in r["placements"])
    marked = {p["code"] for p in r["pieces"] if any(ln["style"] == "place" for ln in p["lines"])}
    assert {"D1-A-1", "D1-A-4", "D1-E"} <= marked


def test_validation_codes():
    e = copy.deepcopy(D1_EMB)
    e["extra"] = 1
    e["motifs"][0]["label"] = "traditional"
    del e["motifs"][1]["source"]
    e["motifs"][1]["elements"][0]["thread"] = "nope"
    e["motifs"][1]["elements"][1]["stitch"] = "tent"
    e["placements"][0]["layout"] = "spiral"
    e["placements"][1]["ground"] = "ivory"
    e["placements"][2]["piece"] = "Z-9"
    got = codes(SP.validate(d1_spec(e)))
    assert {"emb.key", "emb.label", "emb.source", "emb.thread_missing", "emb.stitch", "emb.layout", "emb.ground",
            "emb.placement_piece"} <= got
    assert codes(F.validate({"embroidery": 2})) == {"emb.version"}
    assert codes(SP.validate(dict(SP.load("D1"), placements="D9"))) == {"spec.placements"}


def _spray(scale="fixed", ground="#1d2f6f", offset=(0, 40)):
    m = F.from_motif("spray", K.d2_sleeve_spray(), "new", source="test")
    return {"embroidery": 1, "motifs": [m], "placements": [
        {"motif": "spray", "piece": "A-3", "layout": "single", "anchor": {"bbox": [0.5, 0]}, "offset_mm": list(offset),
         "scale": scale, "ground": ground}]}


def test_single_motif_checks():
    ctx = SP.draft(SP.load("D1"), SIZES["110"])
    (pl, c), = F.place(_spray(), ctx, "D1")
    assert pl.kind == "single"
    assert "emb.satin_long" in codes(c)        # the D2 spray has satin petals longer than 8 mm (found by this check)
    (pl, c), = F.place(_spray(ground="#e05a9c"), ctx, "D1")
    assert "emb.contrast_low" not in codes(c)
    low = _spray(ground="#1d2f6f")
    for t in low["motifs"][0]["threads"].values():
        t["hex"] = "#1d2f6f"
    (pl, c), = F.place(low, ctx, "D1")
    assert "emb.contrast_low" in codes(c)
    (pl, c), = F.place(_spray(offset=(0, 900)), ctx, "D1")
    assert not pl.fits and "emb.fit" in codes(c)

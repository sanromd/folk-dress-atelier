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
    assert "emb.satin_long" not in codes(c)    # the Łowicz rose bands are short radial satin
    long = _spray()
    long["motifs"][0]["elements"].append({"kind": "fill", "pts": [[0, 0], [20, 0], [20, 4], [0, 4]], "thread": "red",
                                          "stitch": "satin", "angle": 0})
    (pl, c), = F.place(long, ctx, "D1")
    assert "emb.satin_long" in codes(c)        # a 20 mm satin float
    (pl, c), = F.place(_spray(ground="#e05a9c"), ctx, "D1")
    assert "emb.contrast_low" not in codes(c)
    low = _spray(ground="#1d2f6f")
    for t in low["motifs"][0]["threads"].values():
        t["hex"] = "#1d2f6f"
    (pl, c), = F.place(low, ctx, "D1")
    assert "emb.contrast_low" in codes(c)
    (pl, c), = F.place(_spray(offset=(0, 900)), ctx, "D1")
    assert not pl.fits and "emb.fit" in codes(c)


def _emb_validator():
    import jsonschema
    from referencing import Registry, Resource
    from dressgen.schema import all_schemas
    S = all_schemas()
    reg = Registry().with_resources([(s["$id"], Resource.from_contents(s)) for s in S.values()])
    return jsonschema.Draft202012Validator(S["embroidery-1.json"], registry=reg)


def _broken_embroidery():
    """Documents that embfmt.validate refuses and the schema refuses too (the checks both sides make)."""
    def edit(f):
        d = copy.deepcopy(D1_EMB)
        f(d)
        return d
    pl = lambda d, n: d["placements"][n]          # noqa: E731
    yield "version", edit(lambda d: d.update(embroidery=1.0 + 1))
    yield "extra key", edit(lambda d: d.update(colour="red"))
    yield "motif key", edit(lambda d: d["motifs"][0].update(key="Bad Key"))
    yield "label", edit(lambda d: d["motifs"][0].update(label="traditional"))
    yield "name too long", edit(lambda d: d["motifs"][0].update(name="x" * 121))
    yield "thread hex", edit(lambda d: next(iter(d["motifs"][0]["threads"].values())).update(hex="red"))
    yield "thread code too long", edit(lambda d: next(iter(d["motifs"][0]["threads"].values())).update(code="9" * 41))
    yield "chart cell size", edit(lambda d: d["motifs"][0]["chart"].update(cell_mm=20))
    yield "chart too many rows", edit(lambda d: d["motifs"][0]["chart"].update(rows=["." * 3 + "g"] * 401))
    yield "fill with two points", edit(lambda d: d["motifs"][1]["elements"][0].update(kind="fill", pts=[[0, 0], [1, 1]]))
    yield "point out of range", edit(lambda d: d["motifs"][1]["elements"][0]["pts"].__setitem__(0, [0, 1e6]))
    yield "layout", edit(lambda d: pl(d, 0).update(layout="scatter"))
    yield "row without to", edit(lambda d: pl(d, 0).pop("to"))
    yield "cross on anchor", edit(lambda d: pl(d, 0)["anchor"].update(cross=True))
    yield "row with edges", edit(lambda d: pl(d, 0).update(edges=["a", "b"]))
    yield "row with chest scale", edit(lambda d: pl(d, 0).update(scale="chest"))
    yield "between with anchor", edit(lambda d: pl(d, 2).update(anchor={"edge": "inner"}))
    yield "between same edges", edit(lambda d: pl(d, 2).update(edges=["inner", "inner"]))
    yield "mirror not bool", edit(lambda d: pl(d, 0).update(mirror="yes"))
    yield "ground", edit(lambda d: pl(d, 0).update(ground="ivory"))
    yield "piece", edit(lambda d: pl(d, 0).update(piece="A-1-2"))
    yield "note too long", edit(lambda d: pl(d, 0).update(note="x" * 501))
    yield "too many across", edit(lambda d: pl(d, 0).update(across=["a"] * 21))
    yield "blank name", edit(lambda d: d["motifs"][0].update(name="   "))
    yield "blank source", edit(lambda d: d["motifs"][0].update(source=" "))


def test_schema_and_validator_agree():
    v = _emb_validator()
    assert F.validate(D1_EMB) == [] and list(v.iter_errors(D1_EMB)) == []
    for name, doc in _broken_embroidery():
        assert F.validate(doc), name
        assert list(v.iter_errors(doc)), name


def test_repeats_start_on_the_fold_and_fill_across_seams():
    ctx = SP.draft(d1_spec(), SIZES["122"])
    got = {p.piece: p for p, _ in F.place(D1_EMB, ctx, "D1") if p is not None}
    cf = got["D1-A-1"].repeat                          # a mirrored row from the CF fold: half a repeat on the fold
    assert cf.code == "place.fmt_repeat_fold" and cf.values["gap"] < cf.values["p"]
    ring = got["D1-E"].repeat                          # a band across the quarter seams: no gap, repeats stretched
    assert ring.code == "place.fmt_repeat_fill" and abs(ring.values["q"] * ring.values["n"] - ring.values["l"]) < 1e-6


def test_size_limits_keep_outputs_small():
    d = copy.deepcopy(D1_EMB)
    band = next(m for m in d["motifs"] if m["key"] == "d1_skirt_band")
    band["period_mm"] = 1                              # thousands of repeats along the band
    ctx = SP.draft(d1_spec(d), SIZES["110"])
    assert "emb.along_large" in codes(c for _, cs in F.place(d, ctx, "D1") for c in cs)
    chart_along = copy.deepcopy(D1_EMB)                  # a chart laid along the band counts its runs
    chart_along["motifs"][0]["period_mm"] = 1
    chart_along["placements"][2]["motif"] = "poblana_band"
    ctx = SP.draft(d1_spec(chart_along), SIZES["110"])
    assert "emb.along_large" in codes(c for _, cs in F.place(chart_along, ctx, "D1") for c in cs)
    pts = copy.deepcopy(D1_EMB)                          # few elements with many points: the point cap
    band = next(m for m in pts["motifs"] if m["key"] == "d1_skirt_band")
    import math as _m
    band["elements"] = [{"kind": "line", "thread": band["elements"][0]["thread"], "stitch": "stem",
                         "pts": [[i * 0.02, 5 + _m.sin(i / 10)] for i in range(5000)]}]
    band["period_mm"] = 2
    ctx = SP.draft(d1_spec(pts), SIZES["110"])
    assert "emb.along_large" in codes(c for _, cs in F.place(pts, ctx, "D1") for c in cs)
    big = copy.deepcopy(D1_EMB)
    big["motifs"][0]["chart"]["rows"] = ["g" * 200] * 101     # more cells than MAX_CELLS
    assert "emb.too_large" in codes(F.validate(big))
    chart = F.motif(D1_EMB["motifs"][0])               # a chart is drawn as runs, not one element per cell
    cells = sum(len(r) - r.count(".") for r in D1_EMB["motifs"][0]["chart"]["rows"])
    assert len(chart.elements) < cells


def test_csv_cells_are_not_formulas(tmp_path):
    from dressgen import outputs as O
    assert O._cell("=HYPERLINK(1)") == "'=HYPERLINK(1)" and O._cell("DMC 321") == "DMC 321"


def test_example_satin_stitches_within_limit_at_every_size():
    """No satin stitch of the D1 to D4 transfers passes 8 mm at any chart size or custom height (the transfer is
    enlarged for larger sizes)."""
    import sys
    from dressgen import designs as DZ, placement as PL, web
    from dressgen.embroidery import SATIN_MAX_MM
    sys.path.insert(0, "tools")
    from freeze_golden import cases
    worst = {k: max(F.satin_lengths(f().elements)) for k, f in web.MOTIFS.items() if callable(f)}
    for did, s, sz in cases():
        for p in PL.placements(did, s, DZ.pieces(did, sz), sz):
            if p.key in worst:
                assert worst[p.key] * p.scale <= SATIN_MAX_MM + 1e-6, (did, s, p.key, worst[p.key] * p.scale)

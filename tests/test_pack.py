"""Design pack and design result, version 1 (atelier-studio plan 10.4, E2 task 5): schemas, check, open, result,
and the fixture results D1 to D4 (D1 with its embroidery in the embroidery format)."""
import copy
import json
import os
import shutil
import struct
import zipfile
import zlib

import pytest
from PIL import Image

from dressgen import pack as PK, spec as SP

HERE = os.path.dirname(__file__)
FIX = os.path.join(HERE, "fixtures")
D1_EMB = json.load(open(os.path.join(FIX, "D1_embroidery.json"), encoding="utf-8"))
PACK_ID = "test-pack-0001"


def codes(errs):
    return {e.code for e in errs}


def make_pack(tmp, edit=None):
    d = tmp / "pack_src"
    shutil.copytree(os.path.join(FIX, "pack"), d)
    (d / "brief").mkdir()
    Image.new("RGB", (64, 48), (164, 22, 26)).save(d / "brief" / "swatch-01.png")
    for name, data in PK.engine_files().items():
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_bytes(data)
    if edit:
        edit(d)
    z = tmp / "pack.zip"
    errs = PK.write_pack(str(d), str(z), PACK_ID, "2027-01-01", "0.9.0", "0123456")
    return z, errs


def result_folder(tmp, variants, name="res"):
    """variants: [(spec, embroidery or None)]."""
    d = tmp / name
    (d / "variants").mkdir(parents=True)
    brief = open(os.path.join(FIX, "pack", "brief.md"), encoding="utf-8").read()
    (d / "brief.md").write_text(brief + "\n## Open questions\n- [proposal] question: which lace edge for the petticoat?\n", encoding="utf-8")
    (d / "references.md").write_text("# References\n\n- docs/research/references.md of folk-dress-atelier\n", encoding="utf-8")
    for n, (sp, emb) in enumerate(variants, 1):
        v = d / "variants" / str(n)
        v.mkdir()
        (v / "spec.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
        if emb is not None:
            (v / "embroidery.json").write_text(json.dumps(emb, ensure_ascii=False), encoding="utf-8")
        (v / "design.md").write_text(f"# Variant {n}\n\nTest fixture built from the example spec {sp['id']}.\n", encoding="utf-8")
        (v / "review.md").write_text("# Reviews\n\n## seamstress-consultant\n\n## design-critic\n", encoding="utf-8")
    return d


def fixture_variant(did):
    sp = copy.deepcopy(SP.load(did))
    if did == "D1":
        sp.pop("placements")
        for k in ("before", "after"):        # the set transfer steps belong to the placement set
            sp[k] = [g for g in sp.get(k, []) if g != "embroidery_transfer"]
        return sp, copy.deepcopy(D1_EMB)
    return sp, None


@pytest.fixture(scope="module")
def pack_zip(tmp_path_factory):
    z, errs = make_pack(tmp_path_factory.mktemp("p"))
    assert errs == []
    return z


def test_schema_files():
    for name, sch in PK.schemas().items():
        assert json.load(open(os.path.join(HERE, "..", "data", "api", "schema", name))) == sch


def test_pack_checks(pack_zip, tmp_path):
    assert PK.check(str(pack_zip)) == []
    assert PK.catalogue_matches(PK.Archive(str(pack_zip)))
    # a changed file, a file not in the manifest, a bad request, an unsafe path
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(pack_zip) as src, zipfile.ZipFile(bad, "w") as z:
        for i in src.infolist():
            data = src.read(i)
            if i.filename == "brief.md":
                data += b"\n- [client] note: added later\n"
            if i.filename == "request.json":
                r = json.loads(data)
                r["variants"] = 5
                r["renders"] = "yes"
                data = json.dumps(r).encode()
            z.writestr(i, data)
        z.writestr("notes.txt", "hello")
        z.writestr("../evil.md", "x")
    got = codes(PK.check(str(bad)))
    assert {"pack.hash", "pack.unlisted", "pack.path", "pack.schema"} <= got


@pytest.mark.parametrize("did", ["D1", "D2", "D3", "D4"])
def test_fixture_results_pass_on_the_grid(pack_zip, tmp_path, did):
    folder = result_folder(tmp_path, [fixture_variant(did)])
    out = tmp_path / "result.zip"
    assert PK.write_result(str(folder), str(pack_zip), "test fixture", str(out)) == []
    assert PK.check(str(out), str(pack_zip), grid=True) == []
    man = json.loads(zipfile.ZipFile(out).read("manifest.json"))
    assert man["variants"] == [{"n": 1, "reviews": {"seamstress_consultant": "not_done", "design_critic": "not_done"}}]


def _write(tmp, variants, pack_zip, edit=None, name="res"):
    folder = result_folder(tmp, variants, name)
    if edit:
        edit(folder)
    out = tmp / f"{name}.zip"
    return PK.write_result(str(folder), str(pack_zip), "test fixture", str(out)), out


def test_broken_results(pack_zip, tmp_path):
    d1 = fixture_variant("D1")
    cases = {}

    def spec_edit(fn):
        sp, emb = copy.deepcopy(d1)
        fn(sp)
        return [(sp, emb)]

    cases["unknown component"] = (spec_edit(lambda s: s["garments"][0]["components"].append({"slot": "cape", "type": "long"})),
                                  None, "pack.variant")
    cases["out of range"] = (spec_edit(lambda s: s["garments"][0]["components"][2]["params"].update(band_w=40)), None, "pack.variant")
    cases["invalid choice"] = (spec_edit(lambda s: s.update(length="floor")), None, "pack.variant")
    cases["unknown key"] = (spec_edit(lambda s: s["garments"][0].update(trim="gold")), None, "pack.variant")
    cases["missing slot"] = (spec_edit(lambda s: s["garments"][0]["components"].pop(0)), None, "pack.variant")
    cases["three variants, two asked"] = ([d1, d1, d1], None, "pack.too_many_variants")
    cases["svg"] = ([d1], lambda f: (f / "variants" / "1" / "renders").mkdir() or (f / "variants" / "1" / "renders" / "a.svg").write_text("<svg/>"),
                    "pack.path")
    cases["client item changed"] = ([d1], lambda f: (f / "brief.md").write_text(
        (f / "brief.md").read_text(encoding="utf-8").replace("the red skirt", "a blue skirt"), encoding="utf-8"), "pack.client_item")
    for name, (variants, edit, code) in cases.items():
        errs, out = _write(tmp_path, variants, pack_zip, edit, name.replace(" ", "_").replace(",", ""))
        assert code in codes(errs), name


def test_broken_manifests(pack_zip, tmp_path):
    errs, out = _write(tmp_path, [fixture_variant("D1")], pack_zip)
    assert errs == []

    def rewrite(name, fn_man=None, extra=None):
        bad = tmp_path / name
        with zipfile.ZipFile(out) as src, zipfile.ZipFile(bad, "w") as z:
            for i in src.infolist():
                data = src.read(i)
                if i.filename == "manifest.json" and fn_man:
                    m = json.loads(data)
                    fn_man(m)
                    data = json.dumps(m).encode()
                if i.filename == "variants/1/design.md" and name == "hash.zip":
                    data += b"changed"
                z.writestr(i, data)
            for p, d in (extra or {}).items():
                z.writestr(p, d)
        return codes(PK.check(str(bad), str(pack_zip)))

    assert "pack.pack_id" in rewrite("id.zip", lambda m: m.update(pack_id="another-pack-1"))
    assert "pack.hash" in rewrite("hash.zip")
    assert "pack.hash" in rewrite("pmh.zip", lambda m: m.update(pack_manifest_sha256="0" * 64))
    assert "pack.version" in rewrite("ver.zip", lambda m: m.update(result_version=2))
    assert "pack.review" in rewrite("rev.zip", lambda m: m["variants"][0]["reviews"].update(design_critic="done"))
    assert "pack.path" in rewrite("path.zip", extra={"variants/1/page.html": "<p>"})
    big = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">IIBBBBB", 9000, 9000, 8, 2, 0, 0, 0)
    big += struct.pack(">I", zlib.crc32(big[12:29]))
    assert "pack.pixels" in rewrite("px.zip", extra={"variants/1/renders/front.png": big})
    assert "pack.format" in codes(PK.check_pack(str(out)))


def test_review_done_with_entries(pack_zip, tmp_path):
    def reviewed(f):
        (f / "variants" / "1" / "review.md").write_text(
            "# Reviews\n\n## seamstress-consultant\n\n- Fixture entry: nothing to fix.\n\n## design-critic\n\n- Fixture entry: nothing to fix.\n",
            encoding="utf-8")
    errs, out = _write(tmp_path, [fixture_variant("D2")], pack_zip, reviewed)
    assert errs == []
    man = json.loads(zipfile.ZipFile(out).read("manifest.json"))
    assert man["variants"][0]["reviews"] == {"seamstress_consultant": "done", "design_critic": "done"}


def test_file_limit(pack_zip, tmp_path, monkeypatch):
    errs, out = _write(tmp_path, [fixture_variant("D2")], pack_zip)
    monkeypatch.setattr(PK, "MAX_FILE", 1000)
    assert "pack.file_size" in codes(PK.check(str(out), str(pack_zip)))


def test_open_pack(pack_zip, tmp_path):
    out, notes = PK.open_pack(str(pack_zip), "test-dress", str(tmp_path))
    assert notes == [] and os.path.exists(os.path.join(out, "brief.md"))
    assert os.path.exists(os.path.join(out, "brief", "swatch-01.png"))
    assert os.path.exists(os.path.join(out, "pack", "AGENT.md"))
    from dressgen import brief as BR
    assert BR.check(BR.parse(os.path.join(out, "brief.md"))) == []
    again, errs = PK.open_pack(str(pack_zip), "test-dress", str(tmp_path))
    assert again is None and codes(errs) == {"pack.exists"}

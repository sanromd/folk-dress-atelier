"""Design brief and tracing (numpy and Pillow only)."""
import os
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw

ENGINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run(args, project):
    env = dict(os.environ, DRESSGEN_PROJECT=str(project), PYTHONPATH=ENGINE)
    return subprocess.run([sys.executable, "-m", "dressgen.brief", *args], cwd=ENGINE, env=env,
                          capture_output=True, text=True)


def test_template_parses_and_is_tagged():
    from dressgen import brief as B
    b = B.parse(B.TEMPLATE)
    assert b.freedom == "guided"
    assert not b.unknown_sections
    assert all(i.tag != "untagged" for i in b.items)
    assert b.measurements()["chest"] == 60 and b.measurements()["height"] == 110


def test_new_and_check_flag_safety(tmp_path):
    r = _run(["new", "dx-test", "--title", "Test dress"], tmp_path)
    assert r.returncode == 0, r.stderr
    path = tmp_path / "designs" / "dx-test" / "brief.md"
    assert path.exists() and (tmp_path / "designs" / "dx-test" / "brief").is_dir()
    text = path.read_text().replace("## Must keep",
        "- [client, chat 2026-12-29] garment: wianek with ribbons 60 cm long\n"
        "- [client] garment: blouse with a drawstring neck\n"
        "- [client] trim: glass beads on the yoke\n\n## Must keep")
    path.write_text(text)
    r = _run(["check", "dx-test"], tmp_path)
    assert r.returncode == 0, r.stderr
    out = r.stdout
    assert "ribbon 60 cm" in out and "EN 14682" in out and "small hard parts" in out
    assert "file brief/rose_band.png not found" in out       # template example file is missing
    assert "file brief/inspiration/01-photo.jpg not found" in out
    assert _run(["check", "dx-test", "--strict"], tmp_path).returncode == 1
    assert _run(["new", "dx-test"], tmp_path).returncode != 0  # never overwrites a brief


def test_strict_check_passes_a_complete_brief(tmp_path):
    d = tmp_path / "designs" / "dx-ok"
    (d / "brief" / "inspiration").mkdir(parents=True)
    (d / "brief" / "inspiration" / "01-photo.jpg").write_bytes(b"jpg")
    (d / "brief.md").write_text(
        "# Design brief: ok\n\n## Freedom\n- [client] level: open\n\n## Wearer\n- [client] height_cm: 116\n\n"
        "## Inspiration\n- [client] image: brief/inspiration/01-photo.jpg, photo, note: sleeves\n"
        "- [client] note: swing\n\n## Palette\n- [client] colour: red, #a4161a, skirt\n")
    r = _run(["check", "dx-ok", "--strict"], tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Flags: 0" in r.stdout


def test_client_items_win_over_proposals_in_parse(tmp_path):
    from dressgen import brief as B
    p = tmp_path / "brief.md"
    p.write_text("# Design brief: x\n\n## Palette\n- [client] colour: red, #a4161a, skirt\n- [proposal] colour: blue, #1f4e9a, skirt\n- colour: no tag\n")
    b = B.parse(str(p))
    assert [i.is_client for i in b.get("Palette")] == [True, False, False]
    flags = B.check(b)
    assert any("no source tag" in f.finding for f in flags)


@pytest.fixture
def motif_png(tmp_path):
    im = Image.new("RGB", (400, 200), "white")
    d = ImageDraw.Draw(im)
    d.ellipse((20, 20, 180, 180), fill=(180, 20, 30))
    d.ellipse((70, 70, 130, 130), fill="white")
    d.rectangle((240, 40, 360, 160), fill=(30, 120, 70))
    p = tmp_path / "motif.png"
    im.save(p)
    return p


def test_trace_areas_and_threads(motif_png):
    from dressgen import trace as T
    layers, size_px, mmpp, bg = T.motif_layers(str(motif_png), 80, n_colours=2)
    assert size_px == (400, 200) and abs(mmpp - 0.2) < 1e-9
    by = {L[2]: L for L in layers}
    assert set(by) == {"321", "699"}                       # red and green threads (recalled DMC numbers)
    ring = sum(T.area(lp) for lp in by["321"][4]) * mmpp ** 2   # outer minus hole
    square = sum(T.area(lp) for lp in by["699"][4]) * mmpp ** 2
    assert abs(ring - np.pi * (80 ** 2 - 30 ** 2) * 0.04) / ring < 0.03
    assert abs(square - 120 ** 2 * 0.04) / square < 0.03


def test_transfers_scale_with_chest(motif_png, tmp_path):
    from dressgen import trace as T
    from dressgen.sizes import SIZES
    files = T.motif_transfers(str(motif_png), "m", 80, str(tmp_path / "out"))
    assert [os.path.basename(f) for f in files] == ["m_transfer_110.svg", "m_transfer_122.svg", "m_transfer_152.svg"]
    txt = open(files[2]).read()
    assert f"({80 * SIZES['152'].chest / SIZES['110'].chest:.0f} mm wide)" in txt
    assert "10 mm test square" in txt and T.WARNING in txt


def test_brief_trace_and_palette(motif_png, tmp_path):
    proj = tmp_path / "proj"
    assert _run(["new", "dy"], proj).returncode == 0
    d = proj / "designs" / "dy"
    Image.open(motif_png).save(d / "brief" / "rose_band.png")
    Image.open(motif_png).save(d / "brief" / "sketch_front.jpg")
    Image.open(motif_png).save(d / "brief" / "palette.jpg")
    r = _run(["trace", "dy"], proj)
    assert r.returncode == 0, r.stderr
    traced = sorted(os.listdir(d / "brief" / "traced"))
    assert traced == ["rose_band_transfer_110.svg", "rose_band_transfer_122.svg", "rose_band_transfer_152.svg", "sketch_front_traced.svg"]
    r = _run(["palette", "dy", "-k", "3"], proj)
    assert "[proposal] colour: sampled from brief/palette.jpg" in r.stdout

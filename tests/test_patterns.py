"""Seam-matching checks for the generated patterns (run: python -m pytest -q tests)."""
import math

import pytest

from dressgen import designs as DZ
from dressgen.blocks import bodice, sleeve
from dressgen.geom import polylen
from dressgen.sizes import SIZES, ORDER

pieces = DZ.pieces


def seams(did, s):
    return {p.code: p for p in DZ.pieces(did, SIZES[s])}


@pytest.mark.parametrize("s", ORDER)
def test_gorset_princess_seams_match(s):
    for did in ("D2", "D4"):
        P = seams(did, s)
        for c, sd in (("1", "2"), ("3", "4")):
            a = polylen(P[f"{did}-G-{c}"].edge("princess").pts)
            b = polylen(P[f"{did}-G-{sd}"].edge("princess").pts)
            assert abs(a - b) < 0.3, (did, s, c, a, b)


@pytest.mark.parametrize("s", ORDER)
def test_gorset_side_and_shoulder(s):
    P = seams("D4", s)
    fs = polylen(P["D4-G-2"].edge("side").pts)
    bs = polylen(P["D4-G-4"].edge("side").pts)
    assert abs(fs - bs) < 0.5, (fs, bs)
    f = polylen(P["D4-G-1"].edge("shoulder").pts)
    b = polylen(P["D4-G-3"].edge("shoulder").pts)
    assert 0.0 <= b - f <= 0.6, (f, b)   # back shoulder carries up to 0.6 cm ease


@pytest.mark.parametrize("s", ORDER)
def test_blouse_side_seams_match(s):
    P = seams("D4", s)
    f = polylen(P["D4-A-1"].edge("side").pts)
    b = polylen(P["D4-A-2"].edge("side").pts)
    assert abs(f - b) < 0.05, (f, b)   # front side seam trued to the back


@pytest.mark.parametrize("s", ORDER)
def test_set_in_sleeve_cap_ease(s):
    sz = SIZES[s]
    fr = bodice(sz, True, ease_chest=10)
    bk = bodice(sz, False, ease_chest=10)
    ah = polylen(fr.armhole) + polylen(bk.armhole)
    sd = sleeve(sz, ah, ease=1.0, armhole_depth=fr.pts["UA"][1] - fr.pts["SP"][1])
    cap = polylen(sd.cap_back) + polylen(sd.cap_front)
    assert abs(cap - ah - 1.0) < 0.1


@pytest.mark.parametrize("s", ORDER)
def test_waistband_fits_skirt(s):
    sz = SIZES[s]
    for did in DZ.DESIGNS:
        P = seams(did, s)
        wb = [p for p in P.values() if p.name == "Waistband"][0]
        x0, y0, x1, y1 = wb.bounds(with_sa=False)
        assert abs((x1 - x0) - (sz.waist + 2 + 3 + 2)) < 0.01


def test_circle_skirt_waist_length():
    sz = SIZES["110"]
    P = seams("D4", "110")
    q = P["D4-B-1"]
    w = polylen(q.edge("waist").pts) * 4
    # drafted 1.5 cm under the waistband length: the bias edge stretches when sewn
    assert abs(w - (sz.waist + 0.5)) < 0.2


def test_huipil_goes_over_the_head():
    for code, sz in SIZES.items():
        h = [p for p in pieces("D3", sz) if p.code == "D3-H-1"][0]
        neck = [l for k, l in h.lines if k == "place"][0]   # CF -> corner -> corner -> CB (half)
        perim = 2 * polylen(neck)
        assert perim >= sz.head + 5.0, (code, perim, sz.head)


def test_gorset_strap_inside_blouse_shoulder():
    for code, sz in SIZES.items():
        P = {p.code: p for p in pieces("D4", sz)}
        g_sp = P["D4-G-1"].edge("shoulder").pts[-1][0]
        b_sp = P["D4-A-1"].edge("shoulder").pts[-1][0]
        assert b_sp - g_sp >= 2.0, (code, g_sp, b_sp)


def test_petticoat_lace_shows_2cm():
    from dressgen.blocks import skirt_length
    sz = SIZES["110"]
    P = {p.code: p for p in pieces("D1", sz)}
    t1 = P["D1-P-1"].bounds()[3] - P["D1-P-1"].bounds()[1] - 3.0 - 1.0   # minus casing, SA
    t2 = P["D1-P-2"].bounds()[3] - P["D1-P-2"].bounds()[1] - 1.0 - 1.0   # minus SA, lace seam
    assert abs(t1 + t2 + 3.0 - (skirt_length(sz) + 2.0)) < 0.3


def test_d1_band_matches_join():
    import math
    sz = SIZES["110"]
    P = {p.code: p for p in pieces("D1", sz)}
    join = polylen(P["D1-B-1"].edge("join_out").pts)
    band_mid = (polylen(P["D1-E"].edge("inner").pts) + polylen(P["D1-E"].edge("outer").pts)) / 2
    assert abs(join - band_mid) < 0.3


# ---------------------------------------------------------------- custom measurements and the JSON API
def _interp(h):
    """Measurements between the chart sizes (linear in height), as a seamstress would measure them."""
    from dressgen.sizes import SIZES as S
    a, b = (S["110"], S["122"]) if h <= 122 else (S["122"], S["152"])
    t = (h - a.height) / (b.height - a.height)
    keys = ("height", "chest", "waist", "hip", "back_waist", "arm", "outside_leg", "shoulder")
    return {k: round(getattr(a, k) + t * (getattr(b, k) - getattr(a, k)), 1) for k in keys}


def test_custom_size_equals_chart_size():
    from dressgen.sizes import custom_size
    m = {k: getattr(SIZES["110"], k) for k in ("height", "chest", "waist", "hip", "back_waist", "arm", "outside_leg", "shoulder")}
    sz = custom_size(code="110", **m)
    for did in ("D1", "D2", "D3", "D4"):
        a = {p.code: p.cut_outline() for p in pieces(did, SIZES["110"])}
        b = {p.code: p.cut_outline() for p in pieces(did, sz)}
        assert a.keys() == b.keys()
        for k in a:
            assert len(a[k]) == len(b[k]) and max(abs(x - u) + abs(y - w) for (x, y), (u, w) in zip(a[k], b[k])) < 1e-9


def test_custom_sizes_pass_all_checks():
    from dressgen import checks
    from dressgen.sizes import custom_size
    for h in (104, 110, 116, 128, 140):
        sz = custom_size(**_interp(h))
        for did in ("D1", "D2", "D3", "D4"):
            from dressgen.designs import draft
            bad = [t for ok, t in checks.run(draft(did, sz)) if not ok]
            assert not bad, (h, did, bad)


def test_web_generate_json():
    import json
    from dressgen import web
    d = json.loads(web.generate("D2", dict(_interp(116), head=52, neck=27.5)))
    assert d["size"] == "custom" and len(d["pieces"]) >= 15 and all(c["ok"] for c in d["checks"])
    assert d["measurements"]["head"]["source"] == "measured" and d["measurements"]["wrist"]["source"] == "estimated"
    assert all(len(p["outline"]) >= 4 for p in d["pieces"])


def test_every_skirt_has_placket_and_notches():
    for did in ("D1", "D2", "D3", "D4"):
        ps = {p.code: p for p in pieces(did, SIZES["110"])}
        assert f"{did}-K" in ps and f"{did}-C-i" in ps
        assert sum(len(e.notches) for e in ps[f"{did}-C"].edges) >= 10


def _same_api_value(a, b, tol=1.5e-3):
    """Equal JSON values; numbers may differ by 1.5e-3 (CPU-specific numpy paths in the 3-decimal exports; flat
    shapes are rounded to 2 decimals from inputs snapped to a 0.001 cm grid where they feed unions)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same_api_value(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same_api_value(x, y, tol) for x, y in zip(a, b))
    return a == b


def _first_difference(a, b, path="", tol=1.5e-3):
    """Where two JSON values first differ beyond the rounding tolerance, for the failure message."""
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            return f"{path}: keys {sorted(set(a) ^ set(b))}"
        return next((d for k in a if (d := _first_difference(a[k], b[k], f"{path}/{k}", tol))), None)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f"{path}: length {len(a)} != {len(b)}"
        return next((d for i, (x, y) in enumerate(zip(a, b)) if (d := _first_difference(x, y, f"{path}/{i}", tol))), None)
    return None if _same_api_value(a, b, tol) else f"{path}: {a!r} != {b!r}"


def test_api_data_is_current(tmp_path):
    """data/api/ (copied by atelier-studio) matches a fresh export: run `python -m dressgen.web` after a change."""
    import json
    import pathlib
    from dressgen import web
    out = pathlib.Path(web.write_api_data(str(tmp_path)))
    kept = pathlib.Path(__file__).resolve().parents[1] / "data" / "api"
    files = sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())
    assert files == sorted(str(p.relative_to(kept)) for p in kept.rglob("*") if p.is_file())
    stale = [n for n in files if (out / n).read_bytes() != (kept / n).read_bytes()
             and not (n.endswith(".json") and _same_api_value(json.loads((out / n).read_bytes()), json.loads((kept / n).read_bytes())))]
    where = [_first_difference(json.loads((out / n).read_bytes()), json.loads((kept / n).read_bytes()))
             for n in stale[:5] if n.endswith(".json")]
    assert not stale, f"data/api is out of date: {stale[:5]} {where}"


def test_engine_files_are_enough_for_the_browser(tmp_path):
    """meta.json engine_files (what atelier-studio copies into Pyodide) holds every module that the browser worker imports (dressgen.api and dressgen.web):
    a copy with only those files drafts a chart size and an own-measurements design."""
    import pathlib
    import shutil
    import subprocess
    import sys
    from dressgen.web import ENGINE_FILES
    src = pathlib.Path(__file__).resolve().parents[1] / "dressgen"
    for f in ENGINE_FILES:
        (tmp_path / "dressgen" / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src / f, tmp_path / "dressgen" / f)
    code = ("import sys; sys.path.insert(0, sys.argv[1]); from dressgen import api, web, spec as SP, sizes; "
            "api.components(); SP.draft(SP.load('D1'), sizes.SIZES['110']); print('ok')")
    r = subprocess.run([sys.executable, "-I", "-c", code, str(tmp_path)], capture_output=True, text=True, timeout=300)
    assert r.stdout.strip().endswith("ok"), r.stderr[-2000:]

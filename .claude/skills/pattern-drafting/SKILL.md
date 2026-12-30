---
name: pattern-drafting
description: Draft, grade, check and export children's sewing patterns with the dressgen pattern engine (bodice, sleeve, gorset, huipil, circle/gathered/gored skirts, ruffles, waistbands). Use when adding a garment type, changing fit or ease, adding a size, or exporting SVG/A4/plotter files.
---

# Pattern drafting with dressgen

Read the design brief first (`designs/<slug>/brief.md`, see the design-brief skill). Client items win over research defaults; safety rules win over client items, with a flag and the reason.

## Model
- Units: cm. x right, y down. Bodice halves: centre line at x = 0, neck-point level at y = 0.
- `dressgen/sizes.py`: every row of the Ottobre charts (`CHART_ROWS`, verified; `chart_size(height)`) plus derived neck/upper arm/wrist/head (inferred). `SIZES` and `ORDER` are the three graded sizes of the booklets.
- `dressgen/blocks.py`: `bodice(sz, front, ease_chest, ease_waist, scye_extra, neck_widen, neck_lower)`, `sleeve(sz, armhole_total, ease)` (solves the cap width so cap = armhole + ease), `skirt_length(sz, kind)`.
- `dressgen/geom.py`: `Piece` = ordered `Edge`s; each edge has its own seam allowance (`sa`), `fold`, `notches`. `cut_outline()` offsets edges and mitres corners.
- `dressgen/garments.py`: garment generators returning `Piece` lists. Ease values are in `EASE`.
- `dressgen/strings.py`: text codes. Every name, note, label, check, and warning is `T("code", **values)`, a `str` with the English text that also carries the code for apps. Add the English template to `EN` for each new code.
- `Piece(cut=Cut(n, mirror, fold, bias, lining, interfacing))`: structured cut record; its text comes from the record unless `text=T(...)` is given. Set `garment=` on each piece so `dressgen/sewing.py` finds its joins, notch pairs, and seam types.
- `dressgen/api.py`: JSON entry point (docs/api.md). `tests/test_golden.py` must stay green: patterns of D1 to D4 may not drift from `tests/golden/` without the owner's approval.

## Adding a garment
1. Build the sewing-line outline as edges in order around the piece (closed loop). Start and end points must meet.
2. Give each edge its allowance: 0.6 neck/armhole, 1.0 general, 1.5 side/CB (growth), hems 2-4, 0 on fold.
3. Add notches at match points (arc length from edge start), grainline, placement lines (`place`), gather zones (`gather`), fold lines.
4. Write a test in `tests/test_patterns.py` for every seam pair that must match (length difference < 0.3-0.8 cm, or a stated ease).

## Checks before export
- `python -m pytest -q tests` (seam matching, cap ease, waistband length).
- Open `patterns/<size>/*_preview.png` and the nested grade `patterns/*_nested_all_sizes_preview.png`: curves smooth, no crossings, grades nest without crossing.
- Toile at the base size on the child. Record fit changes in `docs/decisions.md`.

## Export
`python -m dressgen.build Dn` writes per size: full-scale SVG (mm, Inkscape-editable), A4 tiled PDF (1 cm overlap, test square), full-size plotter PDF, preview PNG, cutting layouts (estimates) and `build_report.json`.

## Grading note
Sizes are drafted from each size's measurements (not by scaling), so proportions follow the chart. 152 cm uses a pre-pubertal chart; add bust shaping only if the wearer needs it.

## Second-pass checks (29 Dec 2026)
- A pull-over neck must be at least head girth + 5 cm (test `test_huipil_goes_over_the_head`).
- An overlayer strap ends inside the shoulder point of the garment under it.
- Draft a circle-skirt waist at waist + 0.5 cm (bias stretch). Put the grain on the CF/CB edge.
- Measure petticoat length to the lace edge.
- Layouts rotate each piece to its grain, keep one nap direction, and reserve 5 cm round embroidered pieces.

## Own measurements and the web app (29 Dec 2026)
- Build a size from measurements with `sizes.custom_size(...)`; measured neck, upper arm, wrist and head replace the estimates. `sizes.check()` flags implausible values.
- Run `checks.run(did, sz, pieces)` for every new size: huipil neck, gorset strap, hem clearance, band match.
- Export one child's pattern with `python -m dressgen.custom`. Rebuild the web app data with `python -m dressgen.web` after any pattern change.
- Every piece needs: grain, notches at match points, seam allowances (printed on the label), lengthen/shorten line where length can change, cutting quantity and fabric.
- Keep `dressgen/web.py` ENGINE_FILES in step with the modules that the pattern needs; the browser loads only those (numpy and shapely, no cairo).

# NOTES

## Handoff
- Goal: keep one standalone toolkit for folk-dress design: dressgen engine, web app, Blender scene, tests, skills and agents.
- Status: engine work E1 for atelier-studio is in review: JSON API (`dressgen.api`), text codes, structured cut records, notch kinds and pairs, seam types per edge from the equipment, ease table, fabric requirement from the user's fabric width, measurement sources, and every row of the Ottobre charts.
- Evidence: 94 tests pass, including the golden-file regression (28 files, D1 to D4 at 7 heights). The D2 pattern SVGs from `dressgen.build` are byte-identical to the ones in multicultural-dress-designs; the D2 booklet text is unchanged.
- Open issues: DMC thread numbers are recalled; projector accuracy is untested on hardware; the web app's custom-measurement path is untested in a real browser with shapely; the blouse side seams differ by 0.6 cm (front longer, belly allowance), now reported as a flag; the D4 collar is cut with the centre back on the fold although the blouse opens at the back.
- Assumptions: Ottobre body charts; measurement ranges in dressgen/sizes.py RANGES; EN 14682 recalled; minimum allowance per seam type recalled (dressgen/sewing.py).
- Next steps: owner review of the E1 PR; then atelier-studio moves its submodule to it; component library (atelier-studio plan, phase 2).

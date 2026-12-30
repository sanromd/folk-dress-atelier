# NOTES

## Handoff
- Goal: keep one standalone toolkit for folk-dress design: dressgen engine, web app, Blender scene, tests, skills and agents.
- Status: the JSON API (`dressgen.api`, docs/api.md) serves atelier-studio: text codes with an English table, structured cut records, notch kinds and pairs, seam types per edge from the equipment, ease table, fabric requirement from the user's fabric width, measurement sources, and every row of the Ottobre charts.
- Evidence: `python -m pytest -q tests` passes, including the golden-file regression against the approved patterns in tests/golden/ (D1 to D4 at 7 heights).
- Open issues: DMC thread numbers are recalled; projector accuracy is untested on hardware; the web app's custom-measurement path is untested in a real browser with shapely; the Blender model and STL are not rebuilt from the current patterns.
- Assumptions: Ottobre body charts; measurement ranges in dressgen/sizes.py RANGES; EN 14682 recalled; minimum allowance per seam type recalled (dressgen/sewing.py).
- Next steps: component library (atelier-studio plan, phase 2).

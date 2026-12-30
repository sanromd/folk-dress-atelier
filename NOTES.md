# NOTES

## Handoff
- Goal: keep one standalone toolkit for folk-dress design: dressgen engine and its JSON API, Blender scene, tests, skills and agents. The web app is atelier-studio (separate repository).
- Status: the JSON API (`dressgen.api`, docs/api.md) serves atelier-studio: text codes with an English table, structured cut records, notch kinds and pairs, seam types per edge from the equipment, ease table, fabric requirement from the user's fabric width, measurement sources, and every row of the Ottobre charts. `data/api/` holds the precomputed chart drafts that atelier-studio copies. The design brief has an "Inspiration" section, which atelier-studio writes when it exports a project.
- Evidence: `python -m pytest -q tests` passes, including the golden-file regression against the approved patterns in tests/golden/ (D1 to D4 at 7 heights).
- Open issues: DMC thread numbers are recalled; the Blender model and STL are not rebuilt from the current patterns.
- Assumptions: Ottobre body charts; measurement ranges in dressgen/sizes.py RANGES; EN 14682 recalled; minimum allowance per seam type recalled (dressgen/sewing.py).
- Next steps: component library (atelier-studio plan, phase 2).

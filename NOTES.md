# NOTES

## Handoff
- Goal: keep one standalone toolkit for folk-dress design: dressgen engine and its JSON API, Blender scene, tests, skills and agents. The web app is atelier-studio (separate repository).
- Status: the component library and spec format are in place (docs/spec.md). Every design is a spec; D1 to D4 are specs in dressgen/specs/ and draft the approved golden patterns. A draft returns seam checks, a tolerance stack-up, ordered assembly steps with figure data and assembly checks, and a front flat. The JSON API (docs/api.md) serves atelier-studio with text codes and an English table; `data/api/` holds the precomputed chart drafts and the component catalogue.
- Evidence: `python -m pytest -q tests` passes: golden regression of D1 to D4 at 7 heights, step wording against tests/golden/steps.json, and a pairwise sample of dress combinations on the size grid 104 to 152 cm with every check passing.
- Open issues: the D1 sash (128 cm at 110) and the D3 huipil neck (58.5 cm at 110) changed for safety and wait for the owner's approval of the golden files. The new components (source "inferred" in the catalogue) are drafted and checked but not sewn as toiles. The flat shows the front only. DMC thread numbers are recalled. The Blender model, STL, and booklet PDFs are not rebuilt from the current patterns.
- Assumptions: Ottobre body charts; measurement ranges in dressgen/sizes.py RANGES; EN 14682 tie lengths from the Danish Business Authority guidance (docs/research/references.md); minimum allowance per seam type and the tolerance values in dressgen/tolerance.py are recalled or inferred; flat fullness factors are inferred.
- Next steps: toile the first inferred components; add a back view to the flat; rebuild the booklets, Blender model, and STL.

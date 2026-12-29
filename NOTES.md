# NOTES

## Handoff
- Goal: keep one standalone toolkit for folk-dress design: dressgen engine, web app, Blender scene, tests, skills and agents.
- Status: first version, copied from sanromd/multicultural-dress-designs main at commit 62e5945 (after PR #5). It waits for the user's review as a pull request.
- Completed work (evidence): engine, Blender scene, web app, tests, 6 skills and 5 agents copied; paths made generic; the wearer's name removed; licences added (MIT for code, CC BY 4.0 for patterns, charts, documents, skills and agents).
- Left out on purpose: generated outputs in designs/<slug>/ (about 230 MB, rebuilt by `make all`); the four style reference images (origin and rights unknown); the review documents and the illustrations of the four dresses (they stay in multicultural-dress-designs).
- Open issues: DMC thread numbers are recalled; projector accuracy is untested on hardware; the web app's custom-measurement path is untested in a real browser with shapely.
- Assumptions: Ottobre body charts; plausible measurement ranges in dressgen/sizes.py RANGES; EN 14682 recalled.
- Next steps: merge the submodule support (DRESSGEN_PROJECT, ?designs=); then multicultural-dress-designs uses this repository as a git submodule.

## Journal
- 2026-12-29: Repository created from multicultural-dress-designs (origin repo, commit 62e5945).
- 2026-12-29: PR #1 merged. Added dressgen/paths.py: DRESSGEN_PROJECT sets where designs/<slug>/ outputs go (submodule use); blender scripts follow it; web app takes ?designs=. Test tests/test_paths.py (2 pass).

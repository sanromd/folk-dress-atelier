# NOTES

## Handoff
- Goal: keep one standalone toolkit for folk-dress design: dressgen engine, web app, Blender scene, tests, skills and agents.
- Status: first version, copied from sanromd/multicultural-dress-designs main at commit 62e5945 (after PR #5). It waits for the user's review as a pull request.
- Completed work (evidence): engine, Blender scene, web app, tests, 6 skills and 5 agents copied; paths made generic; the wearer's name removed; licences added (MIT for code, CC BY 4.0 for patterns, charts, documents, skills and agents).
- Left out on purpose: generated outputs in designs/<slug>/ (about 230 MB, rebuilt by `make all`); the four style reference images (origin and rights unknown); the review documents and the illustrations of the four dresses (they stay in multicultural-dress-designs).
- Open issues: DMC thread numbers are recalled; projector accuracy is untested on hardware; the web app's custom-measurement path is untested in a real browser with shapely.
- Assumptions: Ottobre body charts; plausible measurement ranges in dressgen/sizes.py RANGES; EN 14682 recalled.
- Next steps: user review and merge; then use this repository as a git submodule in multicultural-dress-designs.

## Journal
- 2026-12-29: Repository created from multicultural-dress-designs (origin repo, commit 62e5945).

# NOTES

## Handoff
- Goal: keep one standalone toolkit for folk-dress design: dressgen engine, web app, Blender scene, tests, skills and agents.
- Status: PR #1 (standalone copy) and PR #2 (submodule support) merged; multicultural-dress-designs uses this repository as a submodule. Design-brief PR waits for the user's review.
- Completed work (evidence): engine, Blender scene, web app, tests, 6 skills and 5 agents copied; paths made generic; the wearer's name removed; licences added (MIT for code, CC BY 4.0 for patterns, charts, documents, skills and agents).
- Left out on purpose: generated outputs in designs/<slug>/ (about 230 MB, rebuilt by `make all`); the four style reference images (origin and rights unknown); the review documents and the illustrations of the four dresses (they stay in multicultural-dress-designs).
- Open issues: DMC thread numbers are recalled; projector accuracy is untested on hardware; the web app's custom-measurement path is untested in a real browser with shapely.
- Assumptions: Ottobre body charts; plausible measurement ranges in dressgen/sizes.py RANGES; EN 14682 recalled.
- Next steps: user review of the design-brief PR; try the tracer on the client's real photos and sketches; add briefs for D1 to D4 in multicultural-dress-designs if the user wants them.

## Journal
- 2026-12-29: Repository created from multicultural-dress-designs (origin repo, commit 62e5945).
- 2026-12-29: PR #1 merged. Added dressgen/paths.py: DRESSGEN_PROJECT sets where designs/<slug>/ outputs go (submodule use); blender scripts follow it; web app takes ?designs=. Test tests/test_paths.py (2 pass).
- 2026-12-29: Design brief (user's idea, his yes 21:36 UTC): templates/brief.md, dressgen/brief.py (new, check, trace, palette), dressgen/trace.py (k-means colours, marching squares, Douglas-Peucker, transfers per size by chest ratio), design-brief skill, brief-first rule in all skills and agents, tests/test_brief.py (6 pass). Trace of the D2 gorset spray at 6 colours merged the yellow bud into green and lost the purple centres; default raised to 8 colours.

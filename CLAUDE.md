# Project rules — folk-dress-atelier

- Read NOTES.md first (handoff state), then docs/decisions.md.
- Keep only current, correct values and decisions in files, docs, comments, golden data, and PR descriptions. Remove a superseded value, a fixed fault, or an old decision when it changes; do not log history or keep a journal. Git history keeps the past.
- Fix every fault that the seamstress-consultant agent, the design-critic agent, or any review finds; do not leave it as a flagged note. Ask the client only about a client item or a choice between designs.
- Keep no lessons-learned notebook or other working notes about Claude's process in this repository.
- This repository is a toolkit: the dressgen engine with its JSON API, skills and agents. The web app is atelier-studio, which uses this repository as a submodule. Keep the outputs of a real design in that design's own repository, not here.
- Units: cm in pattern code, mm in embroidery and SVG output, metres in Blender. SI only. A4 paper.
- Every paragraph in markdown is one line (no hard wrap).
- Label claims: verified (source read or computed), recalled, or inferred. Record sources in docs/research/references.md.
- Embroidery must be original drawing on documented conventions; never copy designer pieces; never call an invented motif traditional.
- Child safety: EN 14682 (no neck cords under 7), no small hard parts at size 110, ribbons <= 35 cm, hem clearance >= 15 cm.
- Fibres: cotton, linen, wool, silk; list exceptions.
- Done means: `make test` (`python -m pytest -q tests`) passes here and in CI, you inspected the preview PNGs after any visual change, and the seamstress-consultant agent reviewed every pattern, embroidery, or booklet change and fixed what it found.
- Higgsfield generation spends paid credits: run Higgsfield's estimate tool, show the owner the credit cost, and generate only after the owner's yes. `.claude/settings.json` asks before each paid Higgsfield call.
- Do not hand-edit tests/golden/; regenerate it with tools/freeze_golden.py only after the owner approves the new patterns. `.claude/settings.json` denies edits to tests/golden/, .github/workflows/, and .claude/settings*.json.
- Read the design brief (designs/<slug>/brief.md) before any design work. Client items win over research defaults; safety rules win over client items, with a flag and the reason. Never delete a client item.
- Use the skills in .claude/skills and agents in .claude/agents.
- Licences: code under MIT (LICENSE), patterns, charts, documents, skills and agents under CC BY 4.0 (LICENSE-CC-BY-4.0.txt). See README.md.

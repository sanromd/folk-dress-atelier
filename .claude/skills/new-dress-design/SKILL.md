---
name: new-dress-design
description: End-to-end workflow to design a new multicultural child's festival dress with the folk-dress-atelier engine (research, concept, palette, spec from the component library, embroidery in the embroidery format, flats, prompts, booklet). Use when asked for a new dress, a new country combination, a design from a design pack, or a full revision pass of an existing design.
---

# New dress design

Goal: a seamstress-ready package (spec, embroidery file, flats, embroidery transfers and thread tables, booklet, render prompts) that combines real garment traditions without faking them. A new design follows the spec route: it is data (a spec and an embroidery file) and needs no Python code. Only the example designs D1 to D4 have `designs.py` entries, Python compositions, Blender branches, and their own booklets.

## Rules
0. Brief first. Start or read `designs/<slug>/brief.md` (design-brief skill). Write the client's input from files and chat into it, tagged as theirs. Client items win over research defaults and your choices; safety rules win over client items, with a flag and the reason; the freedom level says how much you may fill in.
1. Research before drawing. Find at least one museum or institutional reference per tradition used. Record each in `docs/research/references.md` with URL, what it shows, and what you took from it. Prefer Google Arts & Culture museum assets, national museum pages, peer-reviewed or heritage-body pages.
2. Never present an invented motif as traditional. Label every element: documented (with source), adapted (documented convention + original drawing), or new idea.
3. Never copy a copyrighted designer piece. Draw motifs from structure (how the tradition builds a rose, a border, a stepped cross), not by tracing a photo.
4. Child safety first: no free cords at the neck (EN 14682), no small hard parts at size 110, ribbons ≤ 35 cm, skirt hem ≥ 15 cm above floor.
5. Organic fibres (cotton, linen, wool, silk) unless the user says otherwise; list every exception.
6. Colour for the wearer: ask for or record the wearer's colouring (skin, eyes, hair) and choose the palette for it. Write the choice in `docs/decisions.md` → palette notes. The example designs show one case: olive skin, brown eyes and brown hair → warm saturated tones, warm ivory, deepened celeste.
7. Flag every judgement call in the design's notes (`designs/<slug>/design.md`) and under "Flags" in the brief. Do not stop to ask unless the user asked for questions or the freedom level keeps the choice for the client.
8. Notions are data in the spec (`notions`, docs/spec.md), so the safety checks read them. Never leave a hard part, a tie, or a cord as plain text.

## Steps
0. Brief: `python -m dressgen.brief new <slug>` (or read the existing brief, or open a design pack with `python -m dressgen.pack open`), fill it from the client's files and chat, run `python -m dressgen.brief check <slug>` and `trace <slug>`, and ask the open questions.
1. Research: run the `costume-researcher` agent (or do it yourself) for each country/region. Look at images with the remote browser on museum pages; zoom in on embroidery and construction.
2. Concept: write `designs/<slug>/design.md`: the story, the palette with hex values and where each colour goes, the garments and fabrics, every element with its label (documented, adapted, new, client) and source, and the open questions.
3. Spec: write `designs/<slug>/spec.json` from the component library (`docs/spec.md`; `python -m dressgen.api --components` or `data/api/components.json` lists the components, parameters, structured values, and limits). Keep every value inside its range: `dressgen.spec.validate(spec, strict=True)` must return nothing. Put the notions in as data. A shape that no component can make is a new component in `dressgen/components.py` (pattern-drafting skill), with its own PR and the owner's review; until then name the nearest component and what differs in `design.md`.
4. Draft and fix: draft at the wearer's measurements and on the size grid (104 to 140 cm in 6 cm steps, plus 152 cm) with `dressgen.api.draft({"spec": spec, "size": ..., "strict": true})`, and fix every failing check, seam check, tolerance row, and assembly check. `dressgen.pack.grid_problems(spec)` lists them all.
5. Embroidery: write `designs/<slug>/embroidery.json` in the embroidery format (folk-embroidery-charting skill, `docs/embroidery.md`), put it in the spec's `placements` to draft, and fix every `emb.*` code on the grid.
6. Outputs: `python -m dressgen.outputs designs/<slug>/spec.json --embroidery designs/<slug>/embroidery.json --brief designs/<slug>/brief.md --size <height> --out designs/<slug>/out` writes the flats front and back, the embroidery previews, transfers, and thread table, the render prompts, and the booklet. Look at every PNG at full size.
7. Review loop: run the `seamstress-consultant` agent (its five tasks) and fix every finding; then the `design-critic` agent for the second opinion, and fix its findings. Draft again after each fix. A fix that changes the look goes to the client as a question.
8. Renders (only when the client asks): the `dress-rendering` skill with the prompts from step 6; estimate the credit cost, show it, and generate only after the client's yes.
9. Tests: `python -m pytest -q tests`. Commit with a clear message.

The example designs D1 to D4 keep their own route: `python -m dressgen.build Dn`, `textures`, `flats`, `prompts`, `booklet`, and the Blender scene (`blender/scene.py`) for renders and the print mesh.

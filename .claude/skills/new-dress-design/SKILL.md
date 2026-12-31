---
name: new-dress-design
description: End-to-end workflow to design a new multicultural child's festival dress with the folk-dress-atelier engine (research, concept, palette, patterns, embroidery, renders, print mesh, booklet). Use when asked for a new dress, a new country combination, or a full revision pass of an existing design.
---

# New dress design

Goal: a seamstress-ready package (booklet PDF, vector patterns for 3 sizes, embroidery transfers and charts, renders, printable figurine) that combines real garment traditions without faking them.

## Rules
0. Brief first. Start or read `designs/<slug>/brief.md` (design-brief skill). Write the client's input from files and chat into it, tagged as theirs. Client items win over research defaults and your choices; safety rules win over client items, with a flag and the reason; the freedom level says how much you may fill in.
1. Research before drawing. Find at least one museum or institutional reference per tradition used. Record each in `docs/research/references.md` with URL, what it shows, and what you took from it. Prefer Google Arts & Culture museum assets, national museum pages, peer-reviewed or heritage-body pages.
2. Never present an invented motif as traditional. Label every element: documented (with source), adapted (documented convention + original drawing), or new idea.
3. Never copy a copyrighted designer piece. Draw motifs from structure (how the tradition builds a rose, a border, a stepped cross), not by tracing a photo.
4. Child safety first: no free cords at the neck (EN 14682), no small hard parts at size 110, ribbons ≤ 35 cm, skirt hem ≥ 15 cm above floor.
5. Organic fibres (cotton, linen, wool, silk) unless the user says otherwise; list every exception.
6. Colour for the wearer: ask for or record the wearer's colouring (skin, eyes, hair) and choose the palette for it. Write the choice in `docs/decisions.md` → palette notes. The example designs show one case: olive skin, brown eyes and brown hair → warm saturated tones, warm ivory, deepened celeste.
7. Flag every judgement call in the booklet (`DESIGN_FLAGS` in `dressgen/booklet.py`) and in `docs/decisions.md`. Do not stop to ask unless the user asked for questions.

## Steps
0. Brief: `python -m dressgen.brief new <slug>` (or read the existing brief), fill it from the client's files and chat, run `python -m dressgen.brief check <slug>` and `trace <slug>`, and ask the open questions.
1. Research: run the `costume-researcher` agent (or do it yourself) for each country/region. Look at images with the remote browser on museum pages; zoom in on embroidery and construction.
2. Concept: add an entry to `DESIGNS` in `dressgen/designs.py` (copy an existing one). Fill story, palette, garments, fabrics, notions, embroidery keys, render recipe.
3. Patterns: write the design's spec in `dressgen/specs/<id>.json` from the component library (`docs/spec.md`; `python -m dressgen.api --components` lists the components). A new garment shape is a new component in `dressgen/components.py` (see `pattern-drafting` skill). Run the draft and fix every failing check, seam check, tolerance row, and assembly check.
4. Embroidery: add compositions in `dressgen/compositions.py` from motifs in `dressgen/embroidery.py` / charts in `dressgen/charts.py` (see `folk-embroidery-charting`).
5. Build: `python -m dressgen.build Dn && python -m dressgen.textures Dn && python -m dressgen.flats Dn && python -m dressgen.prompts`.
6. Render: `python blender/scene.py Dn` in the Python 3.11 environment that has bpy (see `dress-rendering`). Add a `dress()` branch for the new design.
7. Print mesh: produced by the same command; then `python -m dressgen.printclean Dn`.
8. Booklet: `python -m dressgen.booklet Dn`.
9. Review loop: run the `design-critic` agent. Zoom into renders, charts and flats; compare with the references; fix; repeat at least once.
10. Tests: `python -m pytest -q tests`. Commit with a clear message.

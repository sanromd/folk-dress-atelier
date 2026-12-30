---
name: design-brief
description: Capture and keep the client's own input for a dress design (wearer, occasion, traditions, palette, own embroidery motifs, hand-drawn sketches, placements, must-keep, must-avoid, designer freedom) in one brief per design, from a markdown file or the chat, and turn attached images into traced vector transfers and sketches. Use when a client gives ideas, files or preferences for a design, when a design starts, and before any skill or agent changes a design.
---

# Design brief

One brief per design: `designs/<slug>/brief.md`, with the client's files in `designs/<slug>/brief/`. Every skill and agent reads the brief before it does anything else, and nothing removes a client item from it.

## Start a brief

- `python -m dressgen.brief new <slug> --title "<title>"` copies `templates/brief.md` and makes the `brief/` folder. In a design repository with the atelier as a submodule, run it with `DRESSGEN_PROJECT=$PWD PYTHONPATH=atelier`.
- If the client already wrote a markdown file, keep their words: move each item under the matching template section and tag it `[client]`. Do not reword it.
- A brief exported from atelier-studio (a `.zip` with `brief.md`, `brief/` and `project.json`) is a complete design folder: unzip it into `designs/<slug>/`. Its "Inspiration" section lists the board's images and notes; each marked region is a line in the section of its element type, ending with "from <file> region <n>". Keep `project.json` so the client can import the project back into the app.

## Input from the chat

- Write what the client says in the chat into the brief, in the same turn, under the matching section, tagged `[client, chat YYYY-MM-DD]`. Quote their words; add the units and the hex code only where they gave them.
- An attachment in the chat goes into `brief/` with a plain name (`motif_rose.png`, `sketch_front.jpg`, `palette.jpg`), and its item line names that file.
- Your own suggestions go in as `[proposal]`. A proposal binds only after the client confirms it; then change the tag to `[client]`.
- Add a line to "Change log" for each change: date, what changed, who asked.

## Who wins

1. Safety rules (CLAUDE.md: no cords at the neck under 7 years, no small hard parts at 110 cm, ribbons 35 cm or shorter, hem at least 15 cm above the floor, pull-over neck at least head + 5 cm). When a client item breaks one, apply the smallest fix that keeps the item's intent, and write a `[flag: safety]` line with the finding, the fix and the reason. Tell the client.
2. Client items. They win over research defaults, documented conventions and your preferences. Keep them as written.
3. Documented conventions from the research (docs/research/references.md).
4. Your design choices, within the freedom level: `strict` (use only the brief; ask for every gap), `guided` (fill gaps from conventions; ask before changing a client item), `open` (propose freely; keep every client item).

Flags never override:
- The costume-researcher writes `[flag: research]` when a client item misnames or mixes up a tradition (for example a motif called Łowicz that follows Kurpie rules). It explains and suggests; the client decides.
- The seamstress-consultant writes `[flag: sewing]` when a client item cannot be sewn as described (for example dense satin on voile). It gives a fix; the client decides.
- A flag that needs the client's decision also goes under "Open questions". Ask it in the chat, one question at a time.

## Check the brief

`python -m dressgen.brief check <slug>` lists the items, the measurements and the flags it finds: missing tags, missing height, colours without a hex code, missing files, motifs without a width, and the safety rules above. `--strict` exits with code 1 when there is any flag (atelier-studio's CI uses it on its exported brief). Copy the flags you confirm into the "Flags" section with a status (fixed, open, asked).

## Turn images into files

- `python -m dressgen.brief trace <slug>` traces every motif image into `brief/traced/<key>_transfer_<size>.svg`: one 1:1 transfer per size, scaled with chest girth from the base size (as `dressgen.placement` scales motifs), with a 10 mm test square, a thread key with the nearest DMC numbers (recalled; check on a card) and a "traced" warning. `colours N` in the motif line sets the number of thread colours (default 8).
- Each sketch image becomes `brief/traced/<name>_traced.svg`, the ink as filled outlines at the drawn height. It is a reference, not a pattern.
- `python -m dressgen.brief palette <slug>` samples each swatch photo and prints `[proposal]` colour lines with the nearest thread.
- Tracing is never exact: thin lines merge or break, colours shift with light and camera, details under about 1 mm are dropped, and colours in the same family can merge. Open each traced file next to the original, at 100 %. Report every difference to the client and mark the file for their check. Redraw a motif as an `embroidery.Motif` (folk-embroidery-charting) when it must become a stitched preview, a transfer with numbered areas or a machine file.
- Use the client's motif as theirs: credit them in the booklet, and do not call it traditional unless they or a source say so.

## Hand-over to the other skills

- new-dress-design: the brief is step 0; the concept in `dressgen/designs.py` follows it.
- pattern-drafting: measurements from the brief go through `sizes.custom_size`; the garments and silhouette come from the brief.
- folk-embroidery-charting: client motifs and placements first; researched motifs fill only what the brief leaves open.
- dress-rendering and the render prompts: the palette, colouring and must-avoid list come from the brief.
- seamstress-booklet: a "Client brief" list (client items and their status) and every open flag.

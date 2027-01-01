# folk-dress-atelier

A toolkit to design children's festival dresses that combine folk-dress traditions, and to hand them to a seamstress: a parametric pattern engine (`dressgen`), folk embroidery charting, seamstress booklets, the JSON API that the atelier-studio web app uses, and Claude Code skills and agents that run the whole workflow.

It was extracted from [multicultural-dress-designs](https://github.com/sanromd/multicultural-dress-designs), where it built four dresses that combine Polish, Mexican and Argentine dress. Those four designs stay in the engine as worked examples (D1 to D4).

## What is inside

| Path | What it is |
|---|---|
| `dressgen/` | Pattern engine (cm): body sizes and custom measurements, blocks, garments, the component library and garment specs, grading, embroidery motifs and counted charts, placement, layouts, flats, booklets, image prompts, web-app data. The four example designs are specs in `dressgen/specs/`, with their story and embroidery in `designs.py`, `compositions.py` and `text.py`. |
| `dressgen/components.py`, `dressgen/spec.py` | Component library (bodices, necklines, collars, sleeves, waists, skirts, hems, closures, and the D1 to D4 garments) and the spec format that combines them. See `docs/spec.md`. |
| `blender/` | Blender scene (bpy 5.0.1, Python 3.11): procedural child mannequin, garment shells, renders and a watertight STL figurine. |
| `dressgen/api.py` | JSON entry point for apps: `python -m dressgen.api < request.json`. Drafts an example design or any spec (with `"strict": true`, every value out of range is an error). Returns pieces, seams, notch pairs, seam types, ease table, fabric requirement, checks, seam checks, tolerance stack-up, assembly steps with figure data, and front and back flats, with every text as a code (English table: `python -m dressgen.api --strings`). See `docs/api.md`. |
| `dressgen/embfmt.py`, `dressgen/notions.py` | Embroidery as data (`docs/embroidery.md`) and notions as data with their safety checks (`docs/spec.md`). |
| `dressgen/outputs.py` | Flats front and back, embroidery previews, transfers and thread table, render prompts, and booklet of any spec: `python -m dressgen.outputs`. |
| `dressgen/pack.py` | Design pack and design result for generative design with atelier-studio: `python -m dressgen.pack check`, `open`, `result`. See `docs/pack.md`. |
| `data/api/` | Precomputed drafts of D1 to D4 at chart heights 104 to 152 cm in the `dressgen.api` format, with `meta.json`, the component catalogue, the English text table, the JSON Schemas (`schema/`), and the documents the app copies into a design pack (`pack/`). The web app, [atelier-studio](https://github.com/sanromd/atelier-studio), copies this folder. See `docs/api.md`. |
| `tests/` | Seam-matching, fit and safety tests (pytest), the golden-file regression against the approved patterns in `tests/golden/`, and the projector geometry test (Node). |
| `.claude/skills/` | `design-brief`, `new-dress-design`, `generative-design`, `pattern-drafting`, `folk-embroidery-charting`, `dress-rendering`, `seamstress-booklet`, `seamstress-consultant`. |
| `.claude/agents/` | `costume-researcher`, `pattern-drafter`, `embroidery-designer`, `render-artist`, `design-critic`. |
| `templates/brief.md` | Design brief template: the client's own input for one design (see below). |
| `docs/decisions.md` | Judgement calls behind the engine defaults and the example designs. |
| `docs/research/references.md` | Museum and heritage sources for the traditions in the motif library. |
| `docs/render_prompt_template.md` | Prompt template for watercolour fashion-plate illustrations. |
| `docs/references/style/` | Empty: put your own style reference images here. |
| `designs/` | Build output, one folder per design (not tracked). |

## Build

```bash
micromamba create -n dress -c conda-forge python=3.12 -y && micromamba activate dress
pip install -r requirements.txt
python -m dressgen.build            # patterns + embroidery for D1-D4 (or: python -m dressgen.build D2)
python -m dressgen.textures         # render textures
python -m dressgen.flats            # technical flats
python -m dressgen.prompts          # illustration prompts (designs/<slug>/render_prompts.md)
python -m dressgen.booklet          # seamstress booklets (illustrations are optional)
python -m dressgen.web              # data/api/ for atelier-studio
python -m pytest -q tests           # tests
```

Renders and the print mesh need bpy, which needs Python 3.11:

```bash
micromamba create -n dressrender -c conda-forge python=3.11 -y && micromamba activate dressrender
pip install bpy==5.0.1 numpy pillow scipy trimesh
python blender/scene.py D1          # renders to designs/<slug>/renders/blender/ and STL; RES_PCT=40 for quick tests
python -m dressgen.printclean D1    # remove debris and voids from the STL
```

Or `make all`. Patterns for one child's own measurements: `python -m dressgen.custom D3 --height 116 --chest 62 ... --out out/child_d3`. The web app with print and projector output is atelier-studio, which uses this repository as its `engine/` submodule.

## Your own input: the design brief

Each design has one brief, `designs/<slug>/brief.md`, with the client's files in `designs/<slug>/brief/`. It holds the wearer and measurements, occasion, traditions, palette (hex codes or a swatch photo), the client's own embroidery motifs, hand-drawn sketches and placements, what must be kept or avoided, and how much freedom the designer has. Input given in the chat is written into the same brief, tagged as the client's. Every skill and agent reads the brief first. Client items win over research defaults; safety rules win over client items, with a flag and the reason. The researcher and the seamstress consultant flag problems in client items but do not change them.

```bash
python -m dressgen.brief new d5-my-dress --title "My dress"   # brief.md + brief/ from templates/brief.md
python -m dressgen.brief check d5-my-dress                    # items, measurements, flags (safety, missing files, tags)
python -m dressgen.brief trace d5-my-dress                    # motif images -> 1:1 transfers per size; sketches -> SVG
python -m dressgen.brief palette d5-my-dress                  # swatch photo -> proposed colours with nearest threads
```

Traced files are approximations of the client's images (colours merge, fine lines break, details under about 1 mm drop out). Each carries a warning and needs the client's check against the original. Thread numbers are the nearest recalled DMC colours; check them on a colour card.

## Use as a submodule in a design repository

A design repository can keep the atelier as a git submodule and its own outputs beside it:

```bash
git submodule add https://github.com/sanromd/folk-dress-atelier atelier
DRESSGEN_PROJECT=$PWD PYTHONPATH=atelier python -m dressgen.build D1   # writes ./designs/<slug>/
```

`DRESSGEN_PROJECT` names the folder that holds `designs/<slug>/`; without it, outputs go to the atelier's own `designs/`. The Blender scripts read the same variable. Claude Code loads skills and agents only from the project's own `.claude/`, so link them, for example `ln -s ../atelier/.claude/skills .claude/skills` (same for agents).

## Use with Claude Code

Open this repository (or a design repository that contains it) in Claude Code. The skills and agents load from `.claude/`. Start a new design with the `new-dress-design` skill, design from an atelier-studio design pack with the `generative-design` skill, and review a finished package with the `seamstress-consultant` skill and the `design-critic` agent, and fix every fault they find. The rules for every session are in `CLAUDE.md`.

## Licences

This repository has two licences.

- **MIT** (`LICENSE`) covers the code: `dressgen/`, `blender/`, `tests/`, the `Makefile`, `requirements.txt` and `environment.yml`.
- **CC BY 4.0** (`LICENSE-CC-BY-4.0.txt`) covers the patterns, embroidery charts, transfers and documents: everything in `docs/`, the skills and agents in `.claude/`, this README and the other markdown files, the pattern data in `data/`, and the patterns, charts, transfers, flats and booklets that the engine generates for the example designs D1 to D4. Attribute as: "folk-dress-atelier by Damian San Roman Alerigi, CC BY 4.0", with a link to this repository.

Notes on these licences (not legal advice):

- Traditional motifs, stitches and garment forms (for example Łowicz flowers, Tehuana roses, the guarda pampa or the china poblana skirt) belong to the communities that made them and are not owned by this project. The licences cover only the original drawings, charts, patterns, code and text made here, not the traditions they draw on. Credit the tradition and its makers when you use them.
- Illustrations made with an image-generation model may not be protected by copyright in every country, because some laws protect only works with a human author. This repository contains no generated illustrations. If you add some, say how they were made and do not rely on copyright in them.
- The outputs that you generate for your own designs are yours. These licences do not claim them.

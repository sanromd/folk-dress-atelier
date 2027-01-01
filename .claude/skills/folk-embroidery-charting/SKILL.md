---
name: folk-embroidery-charting
description: Design and chart folk embroidery (Polish Łowicz/Kraków, Mexican Tehuana/poblana, Argentine guarda pampa/randa/ceibo and others) as vector motifs, counted charts, transfer drawings and machine files with dressgen. Use when creating or reviewing embroidery for a garment.
---

# Folk embroidery charting

Read the design brief first (`designs/<slug>/brief.md`, see the design-brief skill). Client items win over research defaults; safety rules win over client items, with a flag and the reason.

## Principles (authenticity)
- Client motifs, charts and placements from the brief come first. Trace their images with `python -m dressgen.brief trace <slug>`, compare each trace with the original, and redraw as an `embroidery.Motif` when a stitched preview or numbered transfer is needed. Credit the client; never call their motif traditional unless they or a source say so.
- Start from documented conventions, then draw original motifs. Write the source in `Motif.source` and the booklet.
- Respect each tradition's structure:
  - Łowicz late period: large flowers in flat satin, shaded in tonal bands dark (centre) → light (edge); leaves split along the midrib in two greens. Earlier: tiny geometric cross stitch (polskie szycie), then small floral cross stitch (ruskie szycie).
  - Kraków: gorsets with sequins/beads, sawtooth ribbons, covered buttons, folded tabs; white openwork (eyelet) on aprons and skirts.
  - Tehuana (Isthmus): dense large cabbage roses and leaves on dark velvet; chain stitch (hand or machine 'cadenilla'), silk/perlé/mercerised cotton; white starched lace holán.
  - China poblana: bead bands (geometric + floral) on a white blouse; sequinned skirt.
  - Guarda pampa: stepped diamonds/crosses, cream on dark, thin red edge lines (woven ikat on ponchos; chart as counted stitch).
  - Randa (Tucumán): needle lace on knotted mesh; prefer commissioning from El Cercado randeras. The chart here is a filet simplification.
- Botanical motifs must look like the plant: ceibo = boat-shaped standard petal, small keel, bell calyx, trifoliate leaves, crimson.

## Format
A new design's embroidery is data in the embroidery format (`docs/embroidery.md`, `dressgen/embfmt.py`): motifs (elements in mm at 1:1 for size 110, or a counted chart) with a label (documented, adapted, new, client), a source, and a thread table, and placements on the pieces (single, row, or between two edges; anchor, offset, scale fixed or by chest). Write it to `designs/<slug>/embroidery.json` and put it in the spec's `placements` to draft. Build motifs with the primitives below and write them out with `embfmt.from_motif(key, motif, label, source=...)` or `embfmt.from_chart(key, chart, label)`; the stitch direction of every satin area is written out. `dressgen.embfmt.check(spec, sizes)` returns every code on the size grid: `emb.fit` (inside the seam line less the margin), `emb.satin_long` (satin stitches over 8 mm), and `emb.contrast_low` (against the ground). Fix them all. `python -m dressgen.outputs` writes the previews, the 1:1 transfers for a size, and `threads.csv`.

The example designs D1 to D4 keep their Python compositions (`compositions.py`) and placement sets (`placement.py`); `tests/fixtures/D1_embroidery.json` is D1 written in the format.

## Tools
- `dressgen/embroidery.py`: primitives (`petal`, `scallop_circle`, `shaded_leaf`, `bud`), flowers (`lowicz_rose`, `ceibo_flower`, `ceibo_spray`, `dahlia`, `cempasuchil`, `poppy`, `cornflower`, `tehuana_rose`, `tehuana_leaf`), renderers (`preview_svg`, `transfer_svg`, `thread_table`).
- `dressgen/charts.py`: counted charts (`guarda_pampa`, `poblana_band`, `randa_collar_chart`), `chart_svg`, `chart_to_machine` (DST/PES via pyembroidery), cut-work appliqué (`cutwork_flag`, `cutwork_svg`).
- `dressgen/compositions.py`: placed compositions of the example designs.
- `dressgen/embfmt.py`: the embroidery format (validate, place, check, convert).

## Workflow
1. Sketch the composition at 1:1 mm for the base size. Keep density true to the tradition.
2. Render the preview on the real ground colour; zoom in (scale 8). Compare with the reference photo side by side. Fix shapes, density, colour order.
3. Export transfer (numbered areas + key) and thread table. DMC codes in `THREADS` are recalled: confirm on a DMC card.
4. Only counted charts get machine files automatically. Satin/chain flowers need a human digitiser for machine work.

## Stitch previews and placement
- Render stitch-level previews with `dressgen/stitchart.py` (satin, radial Łowicz bands, long-and-short, chain rows, stem, knots, cross, darn). A flat colour fill is not an embroidery preview.
- Place every motif with a placement in the embroidery format (`placement.py` holds only the example designs' sets). The fit check keeps 1.2 cm inside a seam line that joins another piece, 0.5 cm inside a finished edge, and no margin at a fold or an edge the band crosses, at every size. Record the scale per size.
- Mark satin direction on transfers. Split satin areas longer than 8 mm (recalled practice).
- A band over a circle-skirt seam must be cut and drawn on the curve (`compositions.warp_to_arc`, `garments.ring_band`).

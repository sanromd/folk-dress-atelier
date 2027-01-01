# Embroidery format, version 1

Embroidery as data: motifs and their placements on the pattern pieces. A design made outside this repository (atelier-studio plan, section 10.4) brings its embroidery in this format; the engine places it, checks it at every size, and draws it. Code: `dressgen/embfmt.py`. Example: `tests/fixtures/D1_embroidery.json`, the D1 embroidery written in the format (it gives the same placements as `placement.py` within 1 mm at 110, 122, and 152 cm).

The object goes in the spec's `placements` field, in place of a placement set name (`"D1"` to `"D4"`). In a design result (`variants/<n>/embroidery.json`) it is a file of its own; `dressgen.pack` puts it into the spec's `placements` before drafting. Units: mm in motifs and offsets, cm on the pieces.

## Top level

```json
{"embroidery": 1, "motifs": [ ... ], "placements": [ ... ]}
```

No other keys. At most 64 motifs, 4000 elements, and 200 000 points in all.

## Motifs

| Field | Content |
|---|---|
| `key` | 1 to 40 lower-case letters, digits, or underscores, starting with a letter; unique. |
| `name` | Name for the booklet and the thread table (optional; the key when missing). |
| `label` | `documented` (a documented motif, redrawn), `adapted` (a documented motif changed), `new` (original drawing on documented conventions), or `client` (the client's own motif). Never call a new motif traditional. |
| `source` | Where the motif or its convention comes from (a reference in docs/research/references.md, or the client item). Required. No motif is traced or copied from a third-party image. |
| `threads` | Thread table: thread key → `{"hex": "#rrggbb", "brand": "DMC", "code": "321"}`. Every thread an element or chart cell uses is in it. |
| `elements` | The drawing at 1:1 for size 110, in mm (x right, y down). Fields of `embroidery.El`, below. |
| `chart` | A counted band in place of `elements`: `rows` (strings of equal length, one character per cell, `.` = ground), `key` (cell character → thread key), `cell_mm` (0.5 to 10; 14-count fabric = 1.814). Every cell is a cross stitch. |
| `period_mm` | Length of one repeat of a band motif (optional; the motif width when missing). |

An element:

| Field | Content |
|---|---|
| `kind` | `fill` (closed area, at least 3 points), `line` (open line, at least 2), `knot` (one French knot per point). |
| `pts` | Points `[x, y]` in mm. |
| `thread` | A key of the thread table. |
| `stitch` | `satin` (default), `longshort`, `chain`, `stem`, `knot`, `cross`. |
| `angle` | Stitch direction of a fill in degrees (0 = along x). Write it out: the engine's automatic direction is for its own motifs. Leave it out only for a band of a shaded flower (a fill whose centre a higher `region` covers): its stitches point to the centre. |
| `width` | Line width in mm (0.1 to 10). |
| `region` | Number of the area on the transfer drawing (0 to 999). A fill of a higher region is stitched over the fills of lower regions that it overlaps, so only their visible parts are worked. |

## Placements

| Field | Content |
|---|---|
| `motif` | A motif key. |
| `piece` | The piece: garment code and piece number of this spec (`A-3`), or an own piece code (`C` for a waistband, `E` for a band garment). |
| `layout` | `single` (one motif), `row` (a straight band, repeated along a run), or `between` (a band filling the strip between two edges, for example a curved band). |
| `anchor` | `single` and `row`: `{"edge": "<edge>", "at": "start" \| "mid" \| "end" \| 0..1}` (a point along an edge of the seam line) or `{"bbox": [fx, fy]}` (a point of the seam line's bounding box, 0..1). |
| `offset_mm` | `[dx, dy]` from the anchor. `single`: the motif's top centre goes there. `row`: the start of the band (its top edge, or its centre line with `"align": "centre"`). |
| `to`, `to_offset_mm` | `row`: the end of the band, an anchor as above, or `{"edge": "<edge>", "cross": true}` (where that edge crosses the band's centre line). |
| `edges`, `inset_mm` | `between`: the two edges and the distance of the work from each. |
| `scale` | `fixed` (1:1 at every size) or `chest` (single only: enlarged by the chest ratio to size 110, as the D2 and D4 sprays are; the engine shrinks it to fit and reports when it shrinks more than 2 %). |
| `mirror` | A mirrored copy goes on the second piece of the pair (or across the fold). |
| `across` | Edges the work runs across (a band that continues over a seam); they get no margin. |
| `ground` | The fabric colour under the work, `#rrggbb`. |
| `note` | A note for the seamstress (at most 500 characters). |

## Checks

`embfmt.check(spec, sizes)` places the embroidery on every size and returns text codes. The API returns the same codes with each placement (`placements[].checks`).

| Code | Severity | Rule |
|---|---|---|
| `emb.fit` | error | The work lies inside the seam line less its margin (table below), clear of fold lines inside the piece by 0.3 cm, and touches no side shorter than 35 % of the piece. A `between` band must also fit its strip. |
| `emb.piece_missing`, `emb.edge_missing` | error | The piece or an edge the placement names is not in the draft. |
| `emb.row_end`, `emb.row_short` | error | A row's end edge does not cross the row's line, or the row is shorter than one repeat. |
| `emb.along_large` | error | A band laid between two edges makes more than 20 000 elements or 400 000 points (repeats × the motif's elements, a chart counted as its runs of equal cells), so its outputs would be too large. |
| `emb.hidden` | warning | The work lies on a part of the piece that another garment covers when worn (a blouse tucked into a skirt). |
| `emb.satin_long` | warning | A satin fill with stitches longer than 8 mm at that size (recalled practice: longer floats snag). Only the visible part of a fill counts: a fill with no `angle` whose centre a higher `region` covers is a band of a shaded flower, with stitches pointing to the centre, so its stitch is its longest radial run. Split the area or work it in long-and-short. |
| `emb.contrast_low` | warning | The motif's strongest thread has a contrast ratio below 1.5 : 1 against the ground (WCAG formula; inferred threshold). |

Repeats: a row lays whole repeats centred on its run; a mirrored row anchored on a fold edge starts with half a repeat on the fold and leaves its gap at the far end only; a `between` band with `across` edges fills its run with whole repeats, stretched, so the band continues over those seams.

Margins of `emb.fit` (all inferred except the seam margin, a project rule):

| Edge | Margin |
|---|---|
| Seam that joins another piece | 1.2 cm |
| Gathered side of a gathered join | 3.0 cm (the gathers bunch the cloth) |
| Finished edge that joins no piece | 0.5 cm beyond its turn-up (0.5 cm only on an applied band; the approved D1 band has 0.6 cm) |
| Fold, or an edge in `across` | none |
| Button, buttonhole, or hook, and the stand of three or more | 1.0 cm around them |

Validation (`embfmt.validate`, also run by `spec.validate`) returns `emb.*` codes for a wrong structure, an unknown key, a missing label or source, a thread missing from the table, and values out of range.

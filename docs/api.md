# Engine API (`dressgen.api`)

One JSON entry point for apps (the atelier-studio worker under Pyodide, a later HTTP service, and the command line). Units: cm, x to the right, y down. API version 1, engine 0.3.0.

## Calls

- `api.draft(request) -> dict`, or `python -m dressgen.api < request.json`.
- `api.meta() -> dict`, or `python -m dressgen.api --meta`: designs, measurement fields with ranges, every row of the size charts with the engine's estimates of neck, upper arm, wrist, and head, equipment options, seam types, and seam finishes per garment.
- `api.strings_en() -> dict`, or `python -m dressgen.api --strings`: the English text table as an i18next namespace (nested keys).
- `api.components() -> dict`, or `python -m dressgen.api --components`: the component catalogue (garment kinds, slots, components with parameters and ranges). The spec format is in `docs/spec.md`.
- `python -m dressgen.web` writes `data/api/`: drafts for D1 to D4 at chart heights 104 to 152 cm, `meta.json`, `components.json`, and `strings_en.json`.

## Request

```json
{"design": "D1",
 "spec": {...},                      instead of "design": a spec (docs/spec.md)
 "size": "110",
 "measurements": {"head": 52},
 "equipment": {"machine": true, "overlocker": true, "coverstitch": false, "hand": true},
 "fabrics": {"linen, saffron": {"width_cm": 150, "shrinkage_pct": 3}},
 "default_fabric_width_cm": 140,
 "output": "print",                  or "projector": the scale tolerance of the stack-up
 "strict": true}                     with "spec": a code for every value out of range, invalid choice, and unknown key
```

- `size`: a chart height (92 to 170 cm in 6 cm steps). Values in `measurements` replace the chart values. Without `size`, `measurements` must hold every required field (`meta.measurements[].required`).
- `strict`: with a `spec`, validate it strictly (docs/spec.md, Strict validation) and return every problem in `errors[]` instead of clamping. A design result is drafted in strict mode.
- `equipment`: default is machine, overlocker, and hand sewing.
- `fabrics`: keyed by the fabric name in the draft (`pieces[].fabric`). Without a width, the engine guesses 150 cm for linen and wool and 140 cm for other fabrics, and adds an info flag.

## Answer

| Field | Content |
|---|---|
| `measurements` | Every field with `value`, `source` (`user`, `size_table`, `estimate`, or `default`), `label`, and `how`. |
| `pieces[]` | `code`, `name`, `garment`, `fabric`, `fabric_role`, `cut` (structured record), `note`, `sa_summary`, `bounds`, `sewing` (outline), `cutting` (outline with seam allowance), `grain` and `grain_angle`, `edges[]`, `lines[]`, `marks[]`, and `labels[]`. |
| `pieces[].cut` | `n`, `mirror`, `fold`, `bias`, `lining`, `interfacing`, `grain` (straight or bias), `nap` (one way for velvet, inferred rule), and `text`. |
| `pieces[].marks[]` | `kind` (button, buttonhole, hook, or dot: a padded embroidered dot), `x` and `y` (the centre, cm), for a buttonhole its `length` (cm, horizontal), and for a dot its `diameter` (cm). |
| `pieces[].edges[]` | `name`, `pts`, `sa`, `fold`, `length`, `seam` (seam type for the equipment), and `notches[]` with `id`, `kind` (single, double, or triple), `pos` (arc lengths of the marks), `marks` ([x, y, nx, ny] each), and `mate` (the id of the matching notch group on the joined edge, or null). |
| `seams[]` | Joined edges: `kind` (seam, eased, gathered, or attached), `a` and `b` (piece, edge, times), `reverse`, `length_a`, `length_b` (the part of side b that the seam covers), `outside_b` (the part it does not cover, for example the back button facings beyond the CB lines under a collar), `length_a` without `outside_a` (the part of side a that is not sewn to side b, for example the end allowances of a frill strip), and `diff`. |
| `ease[]` | `garment`, `location`, `measure`, `body_cm`, `ease_cm`, `finished_cm`, and `ratio` for gathers and sleeve caps. |
| `fabric[]` | Per fabric: `width_cm`, `width_source` (user or guess), `shrinkage_pct`, `length_cm`, `buy_m`, `contingency` (0.10), `gap_cm` (1), `frame_cm` (5, round embroidered pieces), and `pieces[]` (piece, layer, copies). |
| `checks[]`, `warnings[]`, `flags[]` | Fit and safety checks (`ok`, `text`); measurement warnings; flags with `severity` (warning or info): seam lengths, small allowances, guessed fabric widths, estimated measurements. |
| `seam_checks[]` | Seam checks of plan 8.2 (`garment`, `ok`, `text`): sleeve cap, collar, skirt waist against the bodice or the waistband, opening over the head, waist over the shoulders, tie ends. |
| `tolerances[]` | Tolerance stack-up per girth and opening: `measure`, `basis` (rss or worst), `nominal_cm`, `required_cm`, `margin_cm`, `worst_cm`, `rss_cm`, `ok`, `terms[]` (step, count, each_cm), and `text`. |
| `flat`, `flat_back` | Front and back flats as sewn (`dressgen/flat.py`): `view`, `bounds`, `shapes[]` (`garment`, `part`, `kind`, `pts`, `closed`, and `fabric` for a piece in another fabric than its garment: a skirt band, ruffle, or waistband), and `fabrics` (garment or component code to fabric). Princess seams are drawn closed. The petticoat lace follows the lowest hem and shows by the petticoat's `show`; a band over a skirt join follows the skirt's curve at the join. The back view shows the centre-back closure, the back neck, and a sash knotted at the back with its free ends. |
| `spec` | The spec that was drafted. |
| `placements[]` | Embroidery placement per piece, with `anchor`, `repeat`, `note`, and `transfer` (true when `web.transfer()` draws a 1:1 transfer for any size, and for every placement in the embroidery format). A spec whose `placements` is an embroidery object (docs/embroidery.md) adds `checks[]` per placement (`severity`, `text`: `emb.fit`, `emb.satin_long`, `emb.contrast_low`); a placement whose piece or edge is missing goes to `flags` as an error. |
| `assembly[]` | Ordered steps: `n`, `id`, `garment` (null for design steps before cutting or after the garments), `group`, `phase`, `text`, `pieces[]`, `joins[]` (`a` and `b` with piece, edge, seam, sa, and length; `notches[]` with id, kind, and mate), `seam`, and `figure`. |
| `assembly_checks[]` | Assembly checks of plan section 6 (`ok`, `text`). |
| `design`, `notions` | Design data, as plain text. The notions of an example design give the counts and lengths of the drafted size (buttons, hooks, cords, bias); a spec's notions come as one English line each. |
| `notion_items[]` | A spec's notions and the notions that its draft needs (buttons, hooks, petticoat elastic and lace, sleeve lace), as data with `source` (spec or draft; docs/spec.md, Notions); empty for an example design. Their safety checks are in `checks[]` (`notion.*`). |

Every text outside `design` and `notions` is `{"code": "...", "values": {...}}`. A value can be a number, a plain string, another text object, or a list (joined with ", ", or with "; " where the template says `semicolons`). Templates use i18next interpolation, `{{name}}` or `{{name, format}}`; the formats are `f0`, `f1`, `f2` (fixed decimals) and `g` (shortest form of the number). An error comes back as `{"api": 1, "error": {"code": "flag.size_unknown", ...}}`.

## Seam types

Each edge gets a preferred seam type from its component (`Edge.seam`) or else from its garment and edge name (`dressgen/sewing.py`, `EDGE_TYPES`). When the equipment cannot make it, the first fallback that it can make is used (for example overlocked edges become zigzagged without an overlocker). Seam allowances stay as drafted, and an edge with less allowance than its type needs raises a flag. A spec that chooses the seam type of a joint (`seams`) also sets the allowance of that type on the joined edges.

## Regression

`tests/test_golden.py` compares every draft with the golden files in `tests/golden/` (D1 to D4 at 110, 122, and 152 cm and custom drafts at 104, 116, 128, and 140 cm): Hausdorff distance at most 1 mm for sewing and cutting outlines, edge lengths within 0.5 mm, notches within 1 mm, grain within 0.5°, and identical cut records, fold flags, seam allowances, and English texts.

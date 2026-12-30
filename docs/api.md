# Engine API (`dressgen.api`)

One JSON entry point for apps (the atelier-studio worker under Pyodide, a later HTTP service, and the command line). Units: cm, x to the right, y down. API version 1, engine 0.2.0.

## Calls

- `api.draft(request) -> dict`, or `python -m dressgen.api < request.json`.
- `api.meta() -> dict`, or `python -m dressgen.api --meta`: designs, measurement fields with ranges, every row of the size charts with the engine's estimates of neck, upper arm, wrist, and head, equipment options, seam types, and seam finishes per garment.
- `api.strings_en() -> dict`, or `python -m dressgen.api --strings`: the English text table as an i18next namespace (nested keys).
- `python -m dressgen.web` also writes `webapp/data/api/`: drafts for D1 to D4 at chart heights 104 to 152 cm, `meta.json`, and `strings_en.json`.

## Request

```json
{"design": "D1",
 "size": "110",
 "measurements": {"head": 52},
 "equipment": {"machine": true, "overlocker": true, "coverstitch": false, "hand": true},
 "fabrics": {"linen, saffron": {"width_cm": 150, "shrinkage_pct": 3}},
 "default_fabric_width_cm": 140}
```

- `size`: a chart height (92 to 170 cm in 6 cm steps). Values in `measurements` replace the chart values. Without `size`, `measurements` must hold every required field (`meta.measurements[].required`).
- `equipment`: default is machine, overlocker, and hand sewing.
- `fabrics`: keyed by the fabric name in the draft (`pieces[].fabric`). Without a width, the engine guesses 150 cm for linen and wool and 140 cm for other fabrics, and adds an info flag.

## Answer

| Field | Content |
|---|---|
| `measurements` | Every field with `value`, `source` (`user`, `size_table`, `estimate`, or `default`), `label`, and `how`. |
| `pieces[]` | `code`, `name`, `garment`, `fabric`, `fabric_role`, `cut` (structured record), `note`, `sa_summary`, `bounds`, `sewing` (outline), `cutting` (outline with seam allowance), `grain` and `grain_angle`, `edges[]`, `lines[]`, `marks[]`, and `labels[]`. |
| `pieces[].cut` | `n`, `mirror`, `fold`, `bias`, `lining`, `interfacing`, `grain` (straight or bias), `nap` (one way for velvet, inferred rule), and `text`. |
| `pieces[].edges[]` | `name`, `pts`, `sa`, `fold`, `length`, `seam` (seam type for the equipment), and `notches[]` with `id`, `kind` (single, double, or triple), `pos` (arc lengths of the marks), `marks` ([x, y, nx, ny] each), and `mate` (the id of the matching notch group on the joined edge, or null). |
| `seams[]` | Joined edges: `kind` (seam, eased, gathered, or attached), `a` and `b` (piece, edge, times), `reverse`, `length_a`, `length_b`, and `diff`. |
| `ease[]` | `garment`, `location`, `measure`, `body_cm`, `ease_cm`, `finished_cm`, and `ratio` for gathers and sleeve caps. |
| `fabric[]` | Per fabric: `width_cm`, `width_source` (user or guess), `shrinkage_pct`, `length_cm`, `buy_m`, `contingency` (0.10), `gap_cm` (1), `frame_cm` (5, round embroidered pieces), and `pieces[]` (piece, layer, copies). |
| `checks[]`, `warnings[]`, `flags[]` | Fit and safety checks (`ok`, `text`); measurement warnings; flags with `severity` (warning or info): seam lengths, small allowances, guessed fabric widths, estimated measurements. |
| `placements[]` | Embroidery placement per piece, with `anchor`, `repeat`, `note`, and `transfer` (true when `web.transfer()` draws a 1:1 transfer for any size). |
| `assembly[]` | Construction step groups for the design: `group`, `title`, and `steps[]`. |
| `design`, `notions` | Design data, as plain text. |

Every text outside `design` and `notions` is `{"code": "...", "values": {...}}`. A value can be a number, a plain string, another text object, or a list (joined with ", ", or with "; " where the template says `semicolons`). Templates use i18next interpolation, `{{name}}` or `{{name, format}}`; the formats are `f0`, `f1`, `f2` (fixed decimals) and `g` (shortest form of the number). An error comes back as `{"api": 1, "error": {"code": "flag.size_unknown", ...}}`.

## Seam types

Each edge gets a preferred seam type from its garment and edge name (`dressgen/sewing.py`, `EDGE_TYPES`). When the equipment cannot make it, the first fallback that it can make is used (for example overlocked edges become zigzagged without an overlocker). Seam allowances stay as drafted; an edge with less allowance than its type needs raises a flag. Seam allowances that follow the seam type come with the component library (atelier-studio plan, phase 2).

## Regression

`tests/test_golden.py` compares every draft with the golden files in `tests/golden/` (D1 to D4 at 110, 122, and 152 cm and custom drafts at 104, 116, 128, and 140 cm, frozen at commit 937d298): Hausdorff distance at most 1 mm for sewing and cutting outlines, edge lengths within 0.5 mm, notches within 1 mm, grain within 0.5°, and identical cut records, fold flags, seam allowances, and English texts.

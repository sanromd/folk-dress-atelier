# Garment specs and the component library

A design is a spec: JSON that names its garments and the component in each slot. The engine drafts a spec for any size (`dressgen/spec.py`, `dressgen/components.py`). The example designs D1 to D4 are specs in `dressgen/specs/`. Units: cm.

## Format (spec version 1)

```json
{"spec": 1, "id": "X1", "title": "Summer dress", "length": "midi",
 "garments": [
   {"code": "A", "kind": "dress", "fabric": "cotton lawn, celeste",
    "components": [
      {"slot": "bodice", "type": "fitted", "params": {"ease_chest": 8}},
      {"slot": "neckline", "type": "round"},
      {"slot": "collar", "type": "flat"},
      {"slot": "sleeve", "type": "puff_short", "params": {"band_w": 2.5}},
      {"slot": "waist", "type": "sash", "params": {"free_end": 30}},
      {"slot": "skirt", "type": "gathered", "params": {"ratio": 2.2, "length": "midi"}},
      {"slot": "hem", "type": "plain"},
      {"slot": "closure", "type": "back_buttons"}],
    "seams": {"1.side": "flat_felled"}}],
 "fabrics": [["cotton lawn, celeste", "dress"]]}
```

| Field | Content |
|---|---|
| `spec` | Format version, 1. |
| `id` | 1 to 4 capital letters or digits, starting with a letter. Piece codes start with it: `X1-A-1`. |
| `title`, `length` | Title, and the skirt length of separate skirts and petticoats (`knee`, `midi`, `tea`; default midi). |
| `garments[]` | `code` (1 or 2 capital letters or digits), `kind`, `fabric`, `components[]`, and optional `seams`. |
| `components[]` | `slot`, `type`, and `params`: the component's parameters and its structured values (below). A draft clamps a value outside a parameter's range, replaces an invalid choice or a value of the wrong type with the default, and ignores an unknown key; strict validation returns a code for each instead (below). |
| `seams` | Seam type per joint: `"<piece number>.<edge>": "<seam type>"`. The edge and the edges sewn to it get the type and its default allowance (`sewing.DEFAULT_SA`). |
| `before`, `after`, `notes` | Design steps from `seamstress.SEWING`: groups before cutting, after the garments, or inside a garment at a phase (`{"garment": "B", "group": "d2_skirt", "phase": 4}`). |
| `placements` | Embroidery: a placement set of the example designs (`D1` to `D4`; placement.py), or an embroidery object in the embroidery format (docs/embroidery.md). |
| `fabrics` | `[name, use]` pairs for the fabric table (lining and interfacing lookups). |
| `notions` | Notions as data, with safety checks (below). |

## Structured values

Some components take values that are not number or choice parameters. The catalogue lists them per component as `structured[]` (`key`, `type`, limits); `data/api/schema/spec-1.json` has them too.

| Component | Key | Type and limits |
|---|---|---|
| skirt circle | `bands` | 2 to 4 objects `{"ratio": 0.1..0.9, "fabric": text}` from the waist down; the ratios add up to 1 (within 0.01). Used on a skirt garment. |
| skirt gathered | `panels` | Count, 1 to 4 (default 2). |
| skirt gathered | `name` | Piece name key: `gathered_skirt` or `welniak_skirt`. |
| hem ruffle | `code`, `name`, `fabric` | Own piece code; piece name key `ruffle` or `holan`; fabric. |
| waist waistband, closure placket | `code`, `fabric` | Own piece code (for example `C`, `K`); fabric. |
| peplum tabs | `fabric` | Fabric of the tabs. |
| band ring_band | `over` | Code of the skirt garment whose band join it covers. |

An own piece code is 1 or 2 capital letters or digits that no garment and no other component uses. A fabric is text of 1 to 120 characters.

## Strict validation

`spec.validate(spec, strict=True)`, and the API request option `"strict": true`, return a text code for every problem that a draft would otherwise repair or ignore: `spec.key` (a key outside the format, at any level, including an unknown parameter), `spec.range` (a number outside its range), `spec.choice` (a value that is not one of the choices), `spec.value` (a wrong type or form, including a seam joint or a design step group that does not exist), `spec.own_code` (an own code that is malformed or used twice), and `spec.bands_sum`, plus the notion codes. The example specs D1 to D4 pass strict validation. A design result is drafted in strict mode (atelier-studio plan, section 10.4). Without strict, only an invalid `length` is an error, because no draft can use it.

## Notions

`notions` is a list of objects (`dressgen/notions.py`):

| Field | Content |
|---|---|
| `kind` | `button`, `hook_eye`, `snap`, `zip`, `elastic`, `ribbon`, `tie`, `cord`, `drawstring`, `lace`, `trim`, `bias_tape`, `interfacing`, `thread`, `bead`, `sequin`, `bell`, `pompom`, `clip`, or `other`. |
| `name`, `count` | Name (1 to 120 characters), and count (1 to 500). |
| `size_mm` | Diameter or width (optional). |
| `hard` | True for a hard part. Buttons, hooks and eyes, snaps, zips, beads, sequins, bells, and clips count as hard whatever this says. |
| `use` | `closure` (only for a button, hook and eye, snap, or zip that closes the garment), `decorative`, `hair`, or `support`. |
| `at` | Where it sits: `neck`, `hood`, `shoulder`, `chest`, `front`, `back`, `waist`, `hip`, `sleeve`, `wrist`, `hem`, `hair`, or `other`. |
| `length_cm` | Length to buy (optional). |
| `free_end_cm` | Required for a ribbon, tie, cord, drawstring, or elastic: its longest end that hangs free when worn, measured untied from the tie point (0 when it is sewn down). |
| `garment` | The garment code (optional). |

Safety checks per size, in the draft's `checks[]`: `notion.hard_parts` (no hard part other than a closure below 122 cm, the engine's rule `sizes.hard_parts_ok`, which the D1 hair clip and the D4 covered buttons follow), `notion.free_end` (no free end longer than 35 cm), and `notion.neck_cord` (no cord, tie, ribbon, or drawstring with a free end at the neck or hood up to 134 cm: EN 14682 protects children up to 7 years; the 134 cm limit is recalled). A notion given as plain text still drafts without strict, with the flag `flag.notions_text`, because the checks cannot read it. The API returns the notions as English lines in `notions[]` and as data in `notion_items[]`.

## Garment kinds and slots

| Kind | Slots (required in bold) |
|---|---|
| dress | **bodice**, **neckline**, collar, **sleeve**, **waist**, **skirt**, hem, **closure** |
| blouse | **bodice**, **neckline**, collar, **sleeve**, **closure** |
| vest | **bodice**, peplum |
| overblouse | **bodice** |
| skirt | **skirt**, hem, **waist**, **closure** |
| petticoat | **skirt** |
| sash | **sash** |
| band | **band** (`params.over` = code of the skirt garment whose band join it covers) |

`python -m dressgen.api --components` (or `data/api/components.json`) lists every component with its parameters (unit, default, range, step, choices), the seam interfaces it owns, whether it is the approved D1 to D4 drafting (`source: golden`) or new (`source: inferred`), and the combinations it does not allow (`excludes`, `needs`).

## What a draft adds

- **Seam checks** (`seam_checks[]`, plan 8.2): sleeve cap over the armhole (ratio range per sleeve type), collar neck edge against the neckline (within 0.3 cm), skirt waist against the bodice or, for a separate skirt, against the waistband without its underlap (gathers at least 1.3 : 1; a circle skirt 0.5 to 2.5 cm eased in; other skirts within 0.6 cm), the opening over the head (head + 5 cm; for a cut neck opening such as the huipil, the opening alone), the waist over the shoulders (chest + 4 cm), and the free end of every tie (35 cm).
- **Tolerance stack-up** (`tolerances[]`, plan 5.4; `dressgen/tolerance.py`): for each girth (chest, waist, hip) the root-sum-square against the ease, and for each opening the worst case against its margin. The request field `output` (`print` or `projector`) sets the scale tolerance.
- **Assembly** (`assembly[]`, plan 6; `dressgen/steps.py`): ordered steps, each with its text code, garment, pieces, the edges it sews (with seam type, allowance, length, and notch ids with their mates), and whether a figure helps. `assembly_checks[]`: every piece in a step, every joining edge sewn exactly once, every notch on a one-to-one join paired, joined edges with the same seam type.
- **Flats** (`flat`, `flat_back`; `dressgen/flat.py`): front and back flats in cm, drawn as sewn (shapes of kind body, lace, seam, gather, fold, edge, button, hook), for the live flat in atelier-studio.

## Outputs from a spec

`python -m dressgen.outputs spec.json [--embroidery embroidery.json] [--brief brief.md] [--size 110] --out DIR` writes, for any spec with no `designs.py` entry: the front and back flats as sewn (SVG, PNG; coloured from the brief's palette lines whose place names the garment, with the embroidery outlines on the bodice, vest, and huipil pieces), per motif a colour preview and a 1:1 transfer at the placement's scale for that size, `embroidery/threads.csv`, `render_prompts.md` (`dressgen/render_prompt.py`: written from the spec, the embroidery, the palette, the wearer's height and colouring, and the brief's Must avoid items), and `booklet.pdf` (`dressgen/spec_booklet.py`: flats, garments, fabric, notions, embroidery, pieces, assembly steps, checks). The spec must pass strict validation. The pattern pieces print from atelier-studio. The example designs keep their own booklets, flats, and hand-written prompts.

## Regression

`tests/test_golden.py` drafts D1 to D4 from their specs against the approved golden files. `tests/test_steps.py` checks the step wording against `tests/golden/steps.json`. `tests/test_components.py` drafts a pairwise sample of dress combinations (every compatible pair of component types at least once) on the size grid 104 to 140 cm in 6 cm steps plus 152 cm, and requires every check to pass.

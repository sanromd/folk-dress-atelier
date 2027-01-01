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
| `name` | Name, 1 to 120 printable characters. |
| `count` | 1 to 500. A closure may leave it out: the draft counts its closure marks. |
| `size_mm` | Diameter or width (optional). |
| `hard` | True for a hard part. Buttons, hooks and eyes, snaps, zips, beads, sequins, bells, clips, and pompoms count as hard or small parts whatever this says. |
| `use` | `closure`, `decorative`, `hair`, or `support`. A closure is a button, hook and eye, snap, or zip, and names its `garment`. |
| `at` | Where it sits: `neck`, `hood`, `shoulder`, `chest`, `front`, `back`, `waist`, `hip`, `sleeve`, `wrist`, `hem`, `hair`, or `other`. |
| `length_cm` | Length to buy (optional). |
| `free_end_cm` | Required for a ribbon, tie, cord, drawstring, elastic, lace, trim, or bias tape: its longest end that hangs free when worn, measured untied from the tie point (0 when it is sewn down). |
| `garment` | The garment code (required for a closure). |

The draft adds the notions that its own pieces and steps need, with `"source": "draft"`: the buttons at the buttonhole marks (button = hole length less 2 mm), the hooks and eyes, the petticoat's casing elastic and hem lace, and the lace of sleeve bands with lace. A spec's notion of the same kind on the same garment replaces the drafted one; a closure without a count takes the draft's count.

Safety checks per size, in the draft's `checks[]`:

| Code | Rule |
|---|---|
| `notion.hard_parts` | No hard or small part below 122 cm (`sizes.hard_parts_ok`), except a closure that the draft has: buttons or hooks up to the number of the draft's marks of that kind on that garment, or one zip or at most 12 snaps on a garment with a closure component (12 is inferred). More of them count as hard parts. The D1 hair clip and the D4 covered buttons follow the same rule. |
| `notion.free_end` | A sash, tie, or ribbon: at most 35 cm (project rule inside EN 14682's 36 cm, verified in the Danish Business Authority guidance). A cord, drawstring, elastic, or any notion of kind `other` with a free end: at most 14 cm (the guidance's limit for decorative cords at the waist; functional waist cords may have 20 cm, and the engine keeps the lower value). A hair ribbon (`at` or `use` hair): at most 14 cm up to 134 cm (inferred: the same limit as a cord near the head). Every notion with a free end is checked, whatever its kind. Nothing hangs free at the hem, neck, hood, or shoulder, and no hard or small part sits on a free end. |
| `notion.neck_cord` | No cord, drawstring, or tie at the neck, hood, or shoulder at any size. EN 14682 bars them up to 7 years (recalled; 134 cm); the engine applies the rule to every size. |
| `notion.count` | A closure in the spec counts at least as many as the draft's marks. |

A notion given as plain text still drafts without strict, with the flag `flag.notions_text`, because the checks cannot read it. The API returns the notions as English lines in `notions[]` and as data in `notion_items[]` (the spec's and the draft's, each with its source).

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

`python -m dressgen.outputs spec.json [--embroidery embroidery.json] [--brief brief.md] [--size 110] --out DIR` writes, for any spec with no `designs.py` entry:

- the front and back flats as sewn (SVG, PNG): each piece in its fabric's colour from the brief's palette (a colour whose name is a whole word of the fabric, or whose place names the garment), stripes on a striped fabric, a legend of the fabrics, and the embroidery outlines on the bodice, vest, huipil, sleeve-band, and skirt-band pieces;
- per motif a colour preview with its size and a 10 mm bar; a 1:1 transfer at the placement's scale for that size as SVG and as an A4 PDF with the 100 mm test square (tiled with 10 mm overlap and registration crosses when larger; numbers where each fill shows); a placement template per row or single placement (the work's outline on the piece, with the seam and fold lines and the start of each repeat); for a counted motif the symbol chart (one symbol per thread, centre arrows, repeat lines) in place of a transfer; and the curved transfer of each band laid between two edges, with the piece's seam lines;
- `embroidery/threads.csv` (thread, code, colour, stitch, strands, stitched area, and estimated skeins per motif) and `embroidery/threads_to_buy.csv` (skeins per thread for every placement and cut copy; inferred model in `seamstress.skeins`);
- `render_prompts.md` (`dressgen/render_prompt.py`: written from the spec, the fabrics of the pieces, the embroidery with its size and place in body words, the palette, the wearer's height and colouring, the hem's height above the floor, the back view's closures and embroidery, the twirl view's rings from the centre out, and the brief's Must avoid items);
- `booklet.pdf` (`dressgen/spec_booklet.py`: flats, garments with every fabric, measurements with their source, finished measurements, a toile fitting checklist, fabric, notions with their source, other materials (calico, thread, waste canvas, backing), embroidery with work notes, charts, strands, skeins, and the order of work, pieces, assembly steps with the embroidery worked after a seam placed after that step, checks, care, and safety).

The size defaults to the chart row at or above the wearer's height in the brief (`height_cm`), else 110 cm. When the size is drafted for another height than the wearer's (room to grow), the booklet says so and checks the hem on the wearer: below 15 cm it asks for a growth tuck of the missing depth (`check.hem_wearer_tuck`), and the render prompts describe the child at the wearer's height with the hem taken up. The spec must pass strict validation. The pattern pieces print from atelier-studio. The example designs keep their own booklets, flats, and hand-written prompts.

## Regression

`tests/test_golden.py` drafts D1 to D4 from their specs against the approved golden files. `tests/test_steps.py` checks the step wording against `tests/golden/steps.json`. `tests/test_components.py` drafts a pairwise sample of dress combinations (every compatible pair of component types at least once) on the size grid 104 to 140 cm in 6 cm steps plus 152 cm, and requires every check to pass.

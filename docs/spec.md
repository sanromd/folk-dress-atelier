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
| `components[]` | `slot`, `type`, and `params` (values outside a parameter's range are clamped to it). Some components also take `code` (own piece code, for example the waistband `C`), `fabric`, and `name`. |
| `seams` | Seam type per joint: `"<piece number>.<edge>": "<seam type>"`. The edge and the edges sewn to it get the type and its default allowance (`sewing.DEFAULT_SA`). |
| `before`, `after`, `notes` | Design steps from `seamstress.SEWING`: groups before cutting, after the garments, or inside a garment at a phase (`{"garment": "B", "group": "d2_skirt", "phase": 4}`). |
| `placements` | Embroidery: a placement set of the example designs (`D1` to `D4`; placement.py), or an embroidery object in the embroidery format (docs/embroidery.md). |
| `fabrics` | `[name, use]` pairs for the fabric table (lining and interfacing lookups). |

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
- **Flat** (`flat`; `dressgen/flat.py`): a front flat in cm (shapes of kind body, lace, seam, gather, fold, edge, button, hook), for the live flat in atelier-studio.

## Regression

`tests/test_golden.py` drafts D1 to D4 from their specs against the approved golden files. `tests/test_steps.py` checks the step wording against `tests/golden/steps.json`. `tests/test_components.py` drafts a pairwise sample of dress combinations (every compatible pair of component types at least once) on the size grid 104 to 140 cm in 6 cm steps plus 152 cm, and requires every check to pass.

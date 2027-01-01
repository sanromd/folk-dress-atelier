# Design pack and design result, version 1

The hand-off between atelier-studio and an agent that designs with the atelier (atelier-studio plan, section 10.4). The app writes a design pack (`.zip`); the agent writes a design result (`.zip`); the app imports the result and drafts each variant again with its own engine in strict mode. Code: `dressgen/pack.py`. JSON Schemas: `data/api/schema/pack-1.json` (pack manifest), `pack-request-1.json` (request), `result-1.json` (result manifest). The agent's instructions are `templates/pack/AGENT.md`, and the licence note is `templates/pack/LICENCES.md`; `python -m dressgen.web` copies both, with `docs/spec.md` and `docs/embroidery.md`, into `data/api/pack/` for the app.

## Design pack (written by the app)

| Path | Content |
|---|---|
| `manifest.json` | `format` `atelier-design-pack`, `pack_version` 1, `pack_id`, `created`, `app_version`, `engine_commit`, `spec_version` 1, `embroidery_version` 1, `catalogue_sha256` (of `catalogue/components.json`), and `files[]` (`path`, `sha256`, `media_type`, `bytes`) for every other file. |
| `request.json` | `garment_kinds`, `variants` (1 to 3), `wearer` (`label` "Wearer 1", `chart_height_cm`, `measurements` with `value`, `source`, and `status` each), `embroidery` (`none`, `hand`, `machine`), `renders` and `repository_images` (booleans; the app's default is false), `description`. |
| `brief.md`, `brief/` | The design brief (brief template) and its images, PNG only. |
| `project.json` | The project, as the app writes it. |
| `catalogue/` | `components.json`, `strings_en.json`, `spec.md`, `embroidery.md` of the pinned engine. |
| `AGENT.md`, `LICENCES.md` | Copied from the engine. |

## Design result (written by the agent)

The layout and its rules are in `templates/pack/AGENT.md` (Result format). `python -m dressgen.pack result <folder> --pack pack.zip --agent <name> --out result.zip` writes the manifest: every file with its hash, and each variant's status per review. Each review counts as done only when `review.md` has at least one entry (a `- ` line) under its own heading: `## seamstress-consultant` for the seamstress review, `## design-critic` for the design review. In a result, `spec.json` holds no embroidery; the engine and the app put `embroidery.json` into the spec's `placements` before drafting.

## Checks

`python -m dressgen.pack check <zip or folder> [--pack pack.zip] [--grid]` reads the manifest's format and returns text codes:

- Both: `pack.not_zip`, `pack.path` (a path outside the layout, absolute, with `..`, or a link; a result also refuses SVG, HTML, and every other type), `pack.too_many` (200 files), `pack.file_size` (25 MB), `pack.total_size` (200 MB unpacked), `pack.image` (not a PNG or JPEG of the type its name says), `pack.pixels` (40 megapixels, read from the header before decoding), `pack.text`, `pack.schema`, `pack.format`, `pack.version` (a newer format version), `pack.missing`, `pack.unlisted`, `pack.hash`, `pack.media`.
- Result: `pack.variants` (folders and manifest disagree), `pack.review` (done without an entry), `pack.variant` (the variant's spec and embroidery fail strict validation). With `--pack`: `pack.pack_id`, `pack.hash` of the pack's manifest, `pack.too_many_variants` (more than the request asks for, at most 3), and `pack.client_item` (a `[client]` line of the pack's brief that the result's brief changes or removes). With `--grid`: `pack.grid` for every failing check, seam check, assembly check, tolerance, and embroidery check of each variant on the size grid 104 to 140 cm in 6 cm steps plus 152 cm.

`python -m dressgen.pack open <pack.zip> [--slug name]` checks the pack, unpacks it into `designs/<slug>/` of the project (`brief.md`, `brief/`, `request.json`, `project.json`, `pack-manifest.json`, and `pack/` with the catalogue and the two documents), reports `pack.catalogue` when the pack's catalogue differs from this engine's, and runs the brief check. It writes nothing when the pack has an error, and never over an existing folder.

## Tests

`tests/test_pack.py` builds a pack from `tests/fixtures/pack/` (a made-up brief, with no real person or image) and the fixture results D1 to D4 from their specs, D1 with its embroidery in the embroidery format (`tests/fixtures/D1_embroidery.json`). Every fixture result passes `check --grid`; each broken case gives its code.

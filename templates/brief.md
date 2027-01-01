# Design brief: <title>

<!-- One brief per design: designs/<slug>/brief.md, with attachments in designs/<slug>/brief/. Create it with `python -m dressgen.brief new <slug>`. Check it with `python -m dressgen.brief check <slug>`.
Every item is one line that starts with "- " and a source tag:
  [client]            written by the client (the person who orders the dress).
  [client, chat DATE] said by the client in a chat; Claude wrote it here, in the client's words.
  [proposal]          a suggestion by Claude or an agent; it binds only after the client confirms it (then change the tag to [client]).
Client items win over research defaults. Safety rules win over client items: a conflict is flagged, fixed, and the reason is written under "Flags". Keep each item on one line. Delete the example lines you do not need. -->

## Freedom
- [client] level: guided
<!-- strict: use only what this brief gives and ask for every gap. guided: fill gaps with documented conventions, ask before changing a client item. open: propose freely, but keep every client item. -->

## Wearer
- [client] label: <first name or "the wearer"; leave out a child's name if the repository is public>
- [client] height_cm: 110
- [client] measurements_cm: chest 60, waist 56, hip 64, back_waist 26.5, arm 38, outside_leg 66, shoulder 9.2, head 51, neck 27
- [client] colouring: skin <...>, eyes <...>, hair <...>
- [client] movement: <how the wearer moves at the event: parade, dancing, sitting on the floor>

## Occasion
- [client] event: <name, date, place, indoor or outdoor, weather>
- [client] wear_time_h: 3

## Traditions
- [client] tradition: <country or region, garment or technique, e.g. Łowicz wełniak>
<!-- The costume-researcher checks each tradition and writes its findings under "Flags" as research notes; it does not change client items. -->

## Inspiration
- [client] image: brief/inspiration/01-photo.jpg, photo, note: the square neckline and the wide sleeve band
- [client] note: the skirt should swing when the wearer turns
<!-- An image is "file, kind (photo, sketch or swatch), note: the client's note". A note is free text from the client's board. Marked regions of an image go to the section of their element type (Garments, Motifs, Palette), each with "from <file> region <n>". atelier-studio writes this section when it exports a project. -->

## Palette
- [client] colour: cochineal red, #a4161a, skirt upper part
- [client] swatch: brief/palette.jpg
<!-- A colour is "name, #hex, where". A swatch photo is sampled with `python -m dressgen.brief palette <slug>`; the sampled colours are written as [proposal] lines for the client's check. -->

## Garments
- [client] garment: blouse, ivory cotton lawn, round neck, short puff sleeves
- [client] silhouette: full circle skirt, just below the knee

## Motifs
- [client] motif: rose_band, brief/rose_band.png, width_mm 80 at size 110, satin stitch, colours from the image
<!-- A motif is "key, image file, width_mm W at size S, stitch, colours". `python -m dressgen.brief trace <slug>` traces each image into a vector transfer at 1:1 for every size (scaled with chest girth) with a thread key. Tracing is never exact: each traced file is marked for the client's check. -->

## Sketches
- [client] sketch: brief/sketch_front.jpg, front, height_mm 200
<!-- A sketch is "image file, view, drawn height in mm". It is traced into an SVG for reference. The pattern pieces stay the construction reference. -->

## Placements
- [client] place: rose_band, skirt, 5 cm above the hem, centred at CF, repeat all round
<!-- A placement is "motif key, piece, position from a reference line, alignment". The engine keeps a 1.2 cm margin inside the seam line and reports any placement that does not fit. -->

## Must keep
- [client] keep: <what must not change, e.g. the red over green skirt>

## Must avoid
- [client] avoid: <what must not appear, e.g. sequins, black>

## Fabrics and fibres
- [client] fibres: cotton, linen, wool, silk

## Flags
<!-- Written by Claude and the agents, never by deleting a client item. One line each: "- [flag: safety|research|sewing|fit] item: finding; fix or question; status (fixed, open, asked)". -->

## Open questions

## Change log
<!-- One line per change: "- YYYY-MM-DD: what changed, who asked". -->

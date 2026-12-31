# Design decisions

Judgement calls behind the engine defaults and the four example designs (D1 to D4). Each item: what was decided, why, and how to change it. A new design adds its own section at the end.

- **Sizes.** The brief says a 4-year-old and lists 5T (110 cm), 7T and 12T. I based the fit on 110 cm (the wearer's height) and graded the same blocks to 122 cm (7T) and 152 cm (12). The 12 size uses a pre-pubertal girls' chart (Ottobre), so it suits a slim 11-12-year-old and needs a fitting.
- **Measurements.** Chest, waist, hip, back-waist, arm, outside leg and shoulder come from the Ottobre charts (verified). Neck, upper arm, wrist and head are inferred from chest or height. Measure the child before cutting; the toile step is in every booklet.
- **Regional choices.** Poland: Łowicz (striped wełniak, flat shaded flowers, black gorset) and Kraków (bodice cut, sawtooth ribbons, tabs, wianek with ribbons, eyelet embroidery). Mexico: Tehuana (huipil, enagua, holán) and china poblana (two-colour skirt, bead bands, rebozo). Argentina: paisana/china (shared blouse-skirt-petticoat), guarda pampa from the Pampean poncho, randa lace of Tucumán, ceibo flower, celeste. I left out ñandutí (mainly Paraguayan) and Andean aguayo (shared with Bolivia/Peru) to keep Argentine elements clearly Argentine.
- **Embroidery authenticity.** All embroidery is original drawing built on documented conventions: Łowicz shading in tonal bands, Tehuana cabbage roses in chain stitch on velvet, stepped-cross guarda pampa, bead-band geometry of the poblana blouse, filet-grid randa. No designer piece was copied. The randa chart is a filet simplification; real randa uses many needle-woven fills. I recommend commissioning the collar and cuff lace from El Cercado randeras.
- **Thread numbers.** DMC numbers are recalled from the DMC range, not checked against a physical card. Confirm every colour on a DMC card before buying.
- **Renders.** Booklet illustrations are watercolour fashion plates from an image-generation model, made from designs/<dress>/render_prompts.md. The example illustrations and style references are in multicultural-dress-designs. In a design, the illustrations go in designs/<slug>/renders/ and the booklet shows them when present. Image models move or invent details, so each image is checked against the flats and its known mismatches are listed in render_prompts.md; the flats, patterns and embroidery files stay the construction reference. The Blender pipeline is kept for the STL figurine and writes any renders to renders/blender/.
- **Fibres.** All main fabrics are cotton, linen or wool. Exceptions: elastic (natural rubber core), fusible web for the appliqué (polyamide/cotton blends exist), and optional sequins. Interfacing can be cotton or silk organza.
- **Machine embroidery.** DST and PES files are provided only for the counted cross-stitch bands (guarda pampa, poblana band). The satin and chain-stitch flowers are hand-embroidery drawings; a digitiser should convert them if machine work is wanted.

## D1

- The china poblana skirt is usually red over green (recalled from museum pieces and folkloric dance dress); the castor wool and sequins are replaced here by cotton-linen and embroidery to keep organic fibres and a child-safe surface.
- The rebozo is a sash, not a shawl, so a 4-year-old can run in it. A real rebozo from Santa María del Río (blue-and-white ikat) could replace the striped cotton. Its length is the waistband girth plus two free ends of 35 cm (128 cm at 110), so each end, untied and measured from the tie point at the centre back to the tip of the fringe, stays within the 35 cm rule (EN 14682 allows 36 cm for waist ties; verified on the Danish Business Authority guidance, see references). The 6 cm fringe is pulled from each end inside that length, so the ends have no seam allowance.
- The poblana band is counted cross stitch instead of glass beads (choking hazard at 110). It runs straight across the front yoke, because a counted band cannot follow a round neckline. For 152 beads are possible.
- The ivory band over the skirt join is cut as curved quarters, because a straight tape cannot lie flat on a circle skirt. Circle-skirt quarters are cut with the grain along CF and CB.

## D2

- The stripe sequence is original: Łowicz green ground (1930s) with Argentine celeste and ivory. Woven pasiak is ideal; a digitally printed wool challis is the practical fallback (file: renders/tex/stripes.png, 62 mm repeat).
- Łowicz gorsets are usually black velvet with flat floral embroidery or beading; the ceibo among the roses is the Argentine addition.
- The guarda pampa band replaces the embroidered ribbon at the Łowicz hem. It can also be a woven jacquard ribbon if one is available.

## D3

- Tehuana huipils are densely embroidered front and back; the huipil has the same field on both sides, scaled to fit between neck and hem.
- Kraków eyelet (haft dziurkowy) on the holán is drawn from memory of the technique, not from a dated museum piece. Ready-made cotton broderie anglaise is an acceptable substitute.
- The huipil is cut with +10 cm ease and ends at the waist; Isthmus huipils vary in length and are often boxier. The square neck opening is at least head + 5 cm after the worst-case tolerances of tracing and stitching the neck edge (dressgen/tolerance.py), so at small sizes it is about 0.5 cm larger than head + 5 cm.

## D4

- The gorset follows the Przewóz bodice (Kraków, 1933): sawtooth ribbons, covered buttons, folded tabs. Real Kraków gorsets are often beaded and sequined; here embroidery replaces beads for safety. From 122 cm the trim has 10 decorative covered buttons 11 mm, sewn flat, 2.7 cm from each centre-front edge; below 122 cm (chart sizes and custom heights alike; `sizes.HARD_PARTS_MIN_HEIGHT`) padded satin-stitch dots of the same size replace them, because the rule allows no small hard parts at size 110 (owner decision). The gorset front piece marks each button or dot.
- The peplum tabs are cut from cobalt cotton sateen (the same cobalt as the gorset), bound in rosa mexicano: each tab is a square folded twice, and the tabs overlap by half, so velvet would stack up to 8 pile layers at the waist and would not hold the folds (owner decision).
- The cut-work flags are an original design. Papel picado is Mexican tissue-paper cutting; wycinanki is Polish paper cutting. The joint motif is a new idea, not a historical tradition.
- The three-nation spray sits on the side-front panels; the centre-front panel has no room for it beside the Kraków trim.
- Decorative lacing is stitched down; the real closure is hooks and eyes (EN 14682).

## Palette and the wearer

- Choose the palette for the wearer's colouring and record it here. Example designs, for olive skin, brown eyes and brown hair: I used warm saturated tones (cochineal, emerald, marigold, garnet, cobalt, rosa mexicano) and warm ivory instead of optical white. Argentine celeste is one step deeper (#6fa8dc) than the pale flag tone so it does not wash out next to the skin. Inferred from common colour-analysis practice, not a measured skin colour.

## Fit and movement

- Skirt length = 0.68 x outside leg (45 cm at 110), mid-calf, ~20 cm floor clearance. Inferred as a safe parade length.
- Movement: D1 and D4 full circle skirts (D4 = best twirl), D2 gathered 2.2:1 wool, D3 gored skirt with 2.5:1 holán; ribbons and sash add motion.
- Ease: blouse +10 cm chest, gorset +7 cm chest and +3 cm waist over the blouse, huipil +10 cm chest (boxy). The full table is `EASE` in dressgen/garments.py. Make a toile.

## Component library

- **Spec format.** A design is a spec (`dressgen/specs/<id>.json`, format in docs/spec.md): an outfit of garments, each a set of components in slots. D1 to D4 are specs; their patterns match the approved golden files. The construction steps come from the components; design-only steps (embroidery, decoration, accessories) stay in `seamstress.SEWING` and the spec places them.
- **First component set (inferred, for the pilot user to extend).** Dress bodice: fitted, empire, dropped waist, yoke. Neckline: round, square, V, boat, keyhole, sweetheart. Collar: none, flat, frill. Sleeve: sleeveless, cap, flutter, short puff, three-quarter puff, long with cuff. Waist: plain, inset band, sash ties, elastic casing. Skirt: circle (part circles in quarter panels), gathered, gored, A-line, tiered. Hem: plain or ruffle. Closure: back buttons, back zip, side placket. The blouse, vest, huipil, skirt, petticoat, sash, and band components draft D1 to D4.
- **Compatibility.** A yoke takes a gathered or tiered skirt and a plain or sash waist. A flat collar needs a round or keyhole neckline; a frill collar does not go on a boat neck. A ruffle hem goes on gored, A-line, and gathered skirts. A side placket needs a keyhole, because no other neckline passes over the head without a back opening (checked: the opening must be head + 5 cm after the worst-case tolerance stack-up). A side placket does not combine with sash ties (the left tie would sit in the opening), an elastic casing, a gored skirt (no seam at the side), or a yoke bodice (the yoke is too short for a keyhole slit that passes the head). An elastic casing does not combine with a dropped waist (the elastic would ride up from the hip to the waist) or a back zip (the zip would cross the gathered casing). Inferred.
- **Opening rules.** An opening that passes over the head is at least head + 5 cm, and a waist that passes over the shoulders is at least chest + 4 cm (inferred), both after the worst-case tolerance stack-up. An elastic waist is drafted to meet them. A keyhole that is the only head opening (side placket) has a slit of at most 10 cm, so one button and loop hold it (owner decision), ending at least 2 cm above the lower seam of the front bodice (inferred); the engine widens the neckline, and lowers it at the front, in 0.1 cm steps within their ranges until the neckline plus twice the slit meets the head opening; where the bodice limits the slit it only widens. When the ranges cannot meet it, the head check fails and says so. A side placket opens the left side seam from 3 cm below the underarm to its length below the waist seam, and the waist ring then opens by its longer part. An opening below the waist of a tiered dress ends at least 2 cm above the first tier seam. With a back zip, the zip goes in before the collar and the neckline finish. Back buttons on a dress bodice: n = max(4, ceil(opening / 7) + 1) over the back opening on the bodice, so they are at most 7 cm apart, the first 1.5 cm below the neck seam line and the last 1 cm above the waist seam line (owner decision); the blouses keep 4 buttons below 140 cm and 5 from 140 cm.
- **Tolerances (plan 5.4, inferred values).** Drafting 0.1 mm, print scale 0.5 mm per 100 mm, projector 1 mm per 100 mm, cutting 2 mm, stitching 3 mm. Girths use the root-sum-square against the ease; openings use the worst case against their margin.
- **Seam choices.** A spec can choose the seam type of a joint; the joined edges then get the default allowance of that type (`sewing.DEFAULT_SA`, recalled home-sewing practice): French 1.0 cm, flat-felled 1.5 cm, pressed-open seams 1.5 cm, overlocked 1.0 cm, bound and faced edges 0.6 cm.
- **Live flat.** `dressgen/flat.py` draws a front flat of any spec from its pieces. Skirt fullness in the flat is a drawing rule (factors in the file), not a measurement. The booklet flats of D1 to D4 stay hand-ruled (`flats.py`).

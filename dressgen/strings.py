"""Text codes: the engine returns codes with values, never prose (atelier-studio plan, section 4.1).

A `Txt` is a code plus values. It is also a `str` that holds the English text, so the booklets, the SVG
sheets, and the command line keep working unchanged. `to_json()` turns every `Txt` into
{"code": ..., "values": {...}} for the app, which renders it with i18next.

Template syntax (the same as i18next interpolation): {{name}} or {{name, format}}.
Formats: f0, f1, f2 (fixed decimals), g (shortest form of the number, Python "g"). A value can be a number,
a plain string, a nested `Txt`, or a list; a list is joined with ", " (format "semicolons" joins with "; ").

`table()` gives the whole English table: the entries below plus the construction steps, which keep their
English source in seamstress.py and get generated codes (sew.<group>.<n>).
"""
from __future__ import annotations

import re

EN = {
    # ---------------------------------------------------------------- piece names
    "piece.blouse_front": "Blouse front",
    "piece.blouse_back": "Blouse back",
    "piece.button_stand_interfacing": "Button-stand interfacing",
    "piece.puff_sleeve": "Puff sleeve",
    "piece.sleeve": "Sleeve",
    "piece.sleeve_band": "Sleeve band",
    "piece.neck_binding": "Neck binding (bias)",
    "piece.flat_collar": "Flat collar (randa lace or self + lace edge)",
    "piece.gorset_front": "Gorset front",
    "piece.gorset_back": "Gorset back",
    "piece.gorset_side_front": "Gorset side front",
    "piece.gorset_side_back": "Gorset side back",
    "piece.peplum_tab": "Peplum tab (fold to triangle)",
    "piece.huipil": "Huipil (front + back in one, fold at shoulders)",
    "piece.waistband": "Waistband",
    "piece.waistband_interfacing": "Waistband interfacing",
    "piece.skirt_placket": "Skirt placket (continuous lap)",
    "piece.circle_quarter": "Circle skirt quarter",
    "piece.circle_quarter_band": "Circle skirt quarter band {{n}}",
    "piece.gathered_panel": "{{skirt}} panel",
    "piece.gathered_skirt": "Gathered skirt",
    "piece.welniak_skirt": "Wełniak skirt",
    "piece.gored_panel": "Gored skirt panel (enagua)",
    "piece.holan": "Holán (white ruffle)",
    "piece.ruffle": "Ruffle",
    "piece.petticoat_tier": "Petticoat tier {{n}}",
    "piece.apron": "Apron (zapaska)",
    "piece.rebozo_sash": "Rebozo sash (adapted)",
    "piece.sash": "Sash",
    "piece.embroidered_band": "Embroidered band",
    "piece.curved_band": "Embroidered band (curved, over the join)",
    # ---------------------------------------------------------------- cut text (structured record in geom.Cut)
    "cut.n": "Cut {{n}}",
    "cut.mirror": "Cut {{n}} (mirror)",
    "cut.on_fold": "Cut 1 on fold",
    "cut.bias": "Cut 1 on the bias",
    "cut.quarters": "Cut 4 (one per quarter)",
    "cut.interface_half": "Cut 1 (interface half)",
    "cut.collar": "Cut 2 self + 2 lining, mirror pairs (or 2 in randa lace)",
    "cut.gorset_front": "Cut 2 self + 2 lining + 2 interfacing",
    "cut.gorset_back": "Cut 1 on fold self + 1 lining",
    "cut.self_lining": "Cut {{n}} self + {{n}} lining",
    "cut.see_table": "Cut see table",
    "cut.huipil": "Cut 1 on fold (fold = CF/CB); lining the same in cotton voile",
    # ---------------------------------------------------------------- piece notes
    "note.blouse_back": "Fold facing on blue line. Buttons 10 mm, sewn flat (no shank loops).",
    "note.button_stand": "{{w, f1}} cm wide; baste to the wrong side of the facing area before folding",
    "note.puff_sleeve": "Gather cap between green marks; gather hem into band",
    "note.finished_size": "finished {{l, f1}} x {{w, f1}} cm",
    "note.neck_binding": "45° bias strip, finished 0.8 cm",
    "note.collar": "collar depth {{depth, f1}} cm; two halves, finished at CB",
    "note.tab_square": "square {{s, f0}} cm, no SA",
    "note.huipil": "finished width {{w, f1}} cm, length {{l, f1}} cm front and back; neck {{nw, f1}} x {{nh, f1}} cm (opening {{opening, f1}} cm)",
    "note.waistband": "finished {{l, f1}} x {{w, f1}} cm; 3 cm underlap; 1 button 15 mm",
    "note.waistband_interfacing": "baste to the half of the waistband that is sewn to the skirt",
    "note.placket": "for a {{opening, f0}} cm opening; 1 cm seams; fold in half lengthwise",
    "note.circle_quarter": "inner radius {{r0, f2}} cm, outer {{r1, f2}} cm; grain parallel to the CF/CB edge",
    "note.gathered_panel": "gather ratio {{ratio, f1}}:1; hem {{hem, f0}} cm included",
    "note.ruffle": "total length {{l, f0}} cm before gathering",
    "note.petticoat_casing": "top 3 cm = elastic casing (20 mm elastic)",
    "note.petticoat_lace": "lace {{lace, f0}} cm deep sewn to hem, {{l, f0}} cm long",
    "note.apron": "gather top into the waistband front; side hems 1.5 cm",
    "note.rebozo_fringe": "{{fringe, f0}} cm fringe pulled from each end, inside the length; each free end {{free, f1}} cm with the fringe, untied",
    "note.curved_band": "finished width {{w, f1}} cm on radius {{r, f1}} cm; embroider before cutting out",
    # ---------------------------------------------------------------- labels printed on pieces
    "label.waist": "waist",
    "label.cb": "CB",
    "label.cf": "CF",
    "label.side": "side",
    "label.underlap": "underlap",
    "label.adjust": "lengthen or shorten here",
    "label.trim_line": "trim line (sawtooth ribbon)",
    "label.huipil_neck": "cut neck opening after embroidery (face with lining)",
    "label.shoulder_fold": "SHOULDER FOLD",
    "label.arm_opening": "arm opening",
    "label.front_field": "front embroidery field",
    "label.placket_centre": "centre = bottom of the opening",
    "label.cb_opening_notch": "CB only: opening {{cm, f0}} cm to the notch",
    "label.circle_hem_adjust": "lengthen or shorten at the hem: change the outer radius",
    "label.hang_24h": "Hang 24 h before levelling the hem (bias drop)",
    "label.side_opening_notch": "one side seam: opening {{cm, f0}} cm to the notch",
    "label.hem_adjust": "lengthen or shorten at the hem",
    "label.cb_opening": "CB seam only: opening {{cm, f0}} cm",
    "label.casing_fold": "casing fold",
    "label.embroidery": "embroidery {{key}}",
    "label.embroidery_scaled": "embroidery {{key}} (x{{scale, f2}})",
    # ---------------------------------------------------------------- seam-allowance summary
    "sa.summary": "{{parts, semicolons}}",
    "sa.main": "SA {{cm, g}} cm",
    "sa.edges": "{{edges}} {{cm, g}}",
    "sa.edges_none": "{{edges}} none",
    "sa.included": "Allowances included in the rectangle (1 cm unless the note says otherwise)",
    # ---------------------------------------------------------------- checks
    "word.measured": "measured",
    "word.estimated": "estimated",
    "word.height": "height",
    "word.chest": "chest",
    "check.huipil_neck": "Huipil neck opening {{perim, f1}} cm; head {{head, f1}} cm ({{source}}); needs head + 5 cm to pass over the head.",
    "check.gorset_strap": "Gorset strap ends {{cm, f1}} cm inside the blouse shoulder point (at least 2 cm so the puff sleeve shows).",
    "check.hem_wearer": "On the wearer ({{h, g}} cm tall), the lowest hem is {{cm, f1}} cm above the floor (at least {{min, f0}} cm).",
    "check.hem_wearer_tuck": "On the wearer ({{h, g}} cm tall), the lowest hem is {{cm, f1}} cm above the floor, less than {{min, f0}} cm. Take the hem up by at least {{up, f1}} cm for now with a growth tuck, and let it down as the wearer grows.",
    "check.hem_clearance": "Lowest hem is {{cm, f1}} cm above the floor (at least {{min, f0}} cm so the wearer does not step on it).",
    "check.band_match": "Curved band quarter {{band, f1}} cm matches the skirt join {{join, f1}} cm.",
    "check.ribbons": "Ribbons: each free end {{max, f0}} cm or shorter; nothing tied round the neck (EN 14682, recalled).",
    # ---------------------------------------------------------------- measurement warnings
    "warn.range": "{{key}} = {{v, f1}} cm is outside {{lo, g}}-{{hi, g}} cm: check the measurement.",
    "warn.waist_chest": "Waist is larger than chest: check both. The bodice blocks assume waist <= chest.",
    "warn.hip_waist": "Hip is smaller than waist: check both.",
    "warn.back_waist": "Back waist length is unusual for this height: measure again from C7 to the waist.",
    "warn.estimated": "{{key}} is estimated from the {{from}} ({{v, f1}} cm): measure it for a better fit.",
    # ---------------------------------------------------------------- embroidery placements
    "place.poblana_front_repeat": "{{l, f1}} cm across the front (fold to fold, mirrored); 2.2 cm per repeat",
    "place.poblana_front_anchor": "top edge {{d, f1}} cm below the CF neck seam point; ends 2.0 cm before the armhole seams",
    "place.poblana_band_repeat": "full band length, centred on the outer half",
    "place.poblana_band_anchor": "centred on the outer half of the band ({{w, f1}} cm finished)",
    "place.d1_band_repeat": "garland repeat 12 cm along the curve; {{l, f1}} cm per quarter ({{n, f1}} repeats)",
    "place.d1_band_anchor": "centred between the two fold lines; follow the curve (use the curved transfer for this size)",
    "place.d2_sleeve_anchor": "on the sleeve centre (grain) line; top 4.0 cm below the top of the cap",
    "place.mirror_second_sleeve": "mirror for the second sleeve",
    "place.d2_gorset_anchor": "centred between CF and the princess seam; top 2.0 cm below the CF neck point",
    "place.d4_gorset_anchor": "side-front panel: centred between the princess and side seams, top 1.0 cm above the underarm point",
    "place.guarda_repeat": "full panel width; 3.6 cm per repeat; match the repeat across the side seams",
    "place.guarda_anchor": "lower edge of the band 4.7 cm above the finished hem; band {{h, f1}} cm high",
    "place.huipil_front_anchor": "front: centred on the CF fold, top 1.5 cm below the neck opening; the same field on the back, top 1.5 cm below the back neck opening",
    "place.huipil_half_note": "half of the field is on this half pattern; the transfer is the full field",
    "place.huipil_back_anchor": "back field (rotated 180° on the pattern)",
    "place.d3_band_repeat": "worked across the joined gores as one continuous band; 34 cm per repeat",
    "place.d3_band_anchor": "lower edge 3.0 cm above the holán seam; band {{h, f1}} cm high",
    "place.holan_repeat": "24 cm per repeat along the whole lower edge",
    "place.holan_anchor": "scallops on the lower edge (cut along the buttonhole-stitched scallops after stitching)",
    "place.flags_repeat": "{{n}} flags per quarter, {{total}} in all; colours in order emerald, rosa, cobalt, orange",
    "place.flags_anchor": "lower point of each flag 6.0 cm above the finished hem; flags hang square to the hem; cord line 0.5 cm above the flag tops",
    # ---------------------------------------------------------------- seam and finish types (plan section 5.3)
    "seam.fold.name": "Fold (no seam)",
    "seam.included.name": "Allowance included in the rectangle",
    "seam.french.name": "French seam",
    "seam.flat_felled.name": "Flat-felled seam",
    "seam.plain_overlocked.name": "Plain seam, edges overlocked",
    "seam.plain_zigzag.name": "Plain seam, edges zigzagged",
    "seam.plain_hand.name": "Plain seam, edges overcast by hand",
    "seam.plain_open_overlocked.name": "Plain seam, pressed open, edges overlocked",
    "seam.plain_open_pinked.name": "Plain seam, pressed open, edges pinked or zigzagged",
    "seam.plain_enclosed.name": "Plain seam inside a lining (no finish)",
    "seam.bias_bound.name": "Bias-bound edge",
    "seam.bagged.name": "Faced or lined (bagged) edge",
    "seam.enclosed.name": "Enclosed in a waistband or band",
    "seam.facing_edge_overlocked.name": "Facing edge, overlocked",
    "seam.facing_edge_zigzag.name": "Facing edge, zigzagged",
    "seam.facing_edge_turned.name": "Facing edge, turned under and stitched",
    "seam.hem_double.name": "Hem, double fold",
    "seam.hem_rolled.name": "Hem, narrow rolled",
    "seam.hem_catch.name": "Hem, turned up and catch-stitched by hand",
    "seam.hem_lined.name": "Hem, turned in with the lining and slip-stitched",
    "seam.turned_topstitched.name": "Edge turned under and topstitched",
    "seam.gathered_overlocked.name": "Gathered seam, overlocked",
    "seam.gathered_zigzag.name": "Gathered seam, zigzagged",
    "seam.casing.name": "Casing for elastic",
    "seam.scalloped.name": "Buttonhole-stitched scallop edge",
    "seam.lace_edge.name": "Lace topstitched to the edge",
    "seam.fringe.name": "Knotted fringe",
    # ---------------------------------------------------------------- equipment
    "equipment.machine": "Sewing machine (straight and zigzag)",
    "equipment.overlocker": "Overlocker",
    "equipment.coverstitch": "Coverstitch machine",
    "equipment.hand": "Hand sewing",
    # ---------------------------------------------------------------- ease table
    "garment.blouse": "Blouse",
    "garment.gorset": "Gorset",
    "garment.huipil": "Huipil",
    "garment.circle_skirt": "Circle skirt",
    "garment.gathered_skirt": "Gathered skirt",
    "garment.gored_skirt": "Gored skirt",
    "garment.waistband": "Waistband",
    "garment.petticoat": "Petticoat",
    "ease.chest": "Chest",
    "ease.waist": "Waist",
    "ease.hip": "Hip",
    "ease.upper_arm": "Upper arm (sleeve band)",
    "ease.wrist": "Wrist (sleeve band)",
    "ease.sleeve_cap": "Sleeve cap over the armhole",
    "ease.head": "Neck opening over the head",
    "ease.gathers": "Gathered fullness",
    # ---------------------------------------------------------------- flags from the API
    "flag.seam_length": "Seam {{a}} to {{b}}: lengths {{la, f1}} and {{lb, f1}} cm differ by {{d, f1}} cm.",
    "flag.seam_allowance": "Edge {{edge}} on {{piece}}: allowance {{sa, g}} cm is less than the {{min, g}} cm that a {{seam}} needs.",
    "flag.notions_text": "Some notions are plain text: the safety checks read only notions as data (kind, hard, use, free end, place).",
    "flag.fabric_width_guess": "Fabric width for {{fabric}} is a guess ({{w, f0}} cm): enter the width of your fabric.",
    "flag.measurement_estimate": "{{key}} is an estimate ({{v, f1}} cm), not a measurement.",
    "flag.size_unknown": "Size {{size}} is not in the size table.",
    "flag.design_unknown": "Design {{design}} is not known.",
    "flag.missing_measurement": "Measurement missing: {{key}}.",
    # ---------------------------------------------------------------- measurement sources
    "source.user": "your measurement",
    "source.size_table": "size table",
    "source.estimate": "estimate",
    "source.default": "default rule",
}

_FIELD = re.compile(r"\{\{\s*(\w+)\s*(?:,\s*(\w+)\s*)?\}\}")

# ---------------------------------------------------------------------------------------------- component library
COMPONENTS_EN = {
    # pieces of the new components
    "piece.bodice_front": "Bodice front",
    "piece.bodice_back": "Bodice back",
    "piece.cap_sleeve": "Cap sleeve",
    "piece.cuff": "Cuff",
    "piece.flutter": "Flutter sleeve",
    "piece.armhole_binding": "Armhole binding (bias)",
    "piece.keyhole_facing": "Keyhole facing",
    "piece.neck_facing_front": "Neck facing, front",
    "piece.neck_facing_back": "Neck facing, back",
    "piece.frill_collar": "Frill collar",
    "piece.inset_band": "Inset waistband",
    "piece.sash_tie": "Sash tie",
    "piece.casing": "Elastic casing strip",
    "piece.a_line_front": "A-line skirt front",
    "piece.a_line_back": "A-line skirt back",
    "piece.tier": "Skirt tier {{n}}",
    "cut.bias_n": "Cut {{n}} on the bias",
    "label.left_side_opening": "left side only: opening from the notch",
    "label.cb_slit": "one panel only: CB slit {{cm, f0}} cm",
    "label.cb_cut": "one panel only: cut in two on this line (CB seam)",
    "label.opening_notch": "tier 1, open seam only: opening {{cm, f0}} cm to the notch",
    "piece.side_placket": "Side placket (continuous lap)",
    "label.keyhole_slit": "keyhole slit {{cm, f1}} cm",
    "note.flutter": "half circle; inner edge {{span, f1}} cm from the front notch over the shoulder to the back notches",
    "note.armhole_binding": "45° bias strip, one per armhole, finished 0.8 cm",
    "note.keyhole_facing": "centre line = slit line, {{cm, f1}} cm",
    "note.neck_facing_buttons": "at the back the facing ends at the button facing fold",
    "note.inset_band": "finished {{l, f1}} x {{w, f1}} cm; cut 2 (outer and lining)",
    "note.sash_tie": "finished {{l, f1}} x {{w, f1}} cm; free end {{free, f0}} cm or shorter, untied",
    "note.casing": "{{e, g}} cm elastic, {{l, f0}} cm long",
    "note.tier": "gather ratio {{ratio, f1}}:1; total length {{l, f0}} cm before gathering",
    # garment kinds and slots
    "kind.dress": "Dress",
    "kind.blouse": "Blouse",
    "kind.vest": "Vest (gorset)",
    "kind.overblouse": "Overblouse (huipil)",
    "kind.skirt": "Skirt",
    "kind.petticoat": "Petticoat",
    "kind.sash": "Sash",
    "kind.band": "Band",
    "slot.bodice": "Bodice",
    "slot.neckline": "Neckline",
    "slot.collar": "Collar",
    "slot.sleeve": "Sleeve",
    "slot.waist": "Waist",
    "slot.skirt": "Skirt",
    "slot.hem": "Hem",
    "slot.closure": "Closure",
    "slot.peplum": "Peplum",
    "slot.sash": "Sash",
    "slot.band": "Band",
    "garment.dress": "Dress",
    "garment.skirt": "Skirt",
    # components
    "component.bodice.blouse": "Blouse bodice (below the waist)",
    "component.bodice.fitted": "Fitted bodice",
    "component.bodice.empire": "Empire bodice",
    "component.bodice.dropped_waist": "Dropped-waist bodice",
    "component.bodice.yoke": "Yoke (gathered body)",
    "component.bodice.princess_vest": "Princess-seam vest (gorset)",
    "component.bodice.huipil": "Huipil (rectangle, fold at the shoulders)",
    "component.neckline.round": "Round",
    "component.neckline.square": "Square",
    "component.neckline.v": "V",
    "component.neckline.boat": "Boat",
    "component.neckline.keyhole": "Keyhole (button and loop)",
    "component.neckline.sweetheart": "Sweetheart",
    "component.collar.none": "No collar",
    "component.collar.flat": "Flat collar (Peter Pan)",
    "component.collar.frill": "Frill collar",
    "component.sleeve.sleeveless": "Sleeveless",
    "component.sleeve.cap": "Cap sleeve",
    "component.sleeve.flutter": "Flutter sleeve",
    "component.sleeve.puff_short": "Short puff sleeve",
    "component.sleeve.puff_34": "Three-quarter puff sleeve",
    "component.sleeve.long_cuff": "Long sleeve with cuff",
    "component.waist.plain": "Plain waist seam",
    "component.waist.inset_band": "Inset waistband",
    "component.waist.sash": "Sash ties",
    "component.waist.elastic_casing": "Elastic casing",
    "component.waist.waistband": "Waistband with button",
    "component.skirt.circle": "Circle skirt",
    "component.skirt.gathered": "Gathered skirt",
    "component.skirt.gored": "Gored skirt",
    "component.skirt.a_line": "A-line skirt",
    "component.skirt.tiered": "Tiered skirt",
    "component.skirt.petticoat": "Two-tier petticoat",
    "component.hem.plain": "Plain hem",
    "component.hem.ruffle": "Ruffle (holán)",
    "component.closure.back_buttons": "Back buttons",
    "component.closure.back_zip": "Back zip",
    "component.closure.side_placket": "Side placket",
    "component.closure.placket": "Placket (continuous lap)",
    "component.peplum.none": "No peplum",
    "component.peplum.tabs": "Peplum tabs",
    "component.sash.rebozo": "Rebozo sash",
    "component.band.ring_band": "Curved band over a skirt join",
    # parameters
    "param.widen": "Neck width added",
    "param.lower_front": "Front neck lowered",
    "param.lower_back": "Back neck lowered",
    "param.finish": "Neck finish",
    "param.slit": "Slit length",
    "param.depth": "Depth",
    "param.lobe": "Lobe height",
    "param.buttons": "Buttons (0 = by size)",
    "param.into_skirt": "Opening below the waist seam",
    "param.opening": "Opening",
    "param.ease_chest": "Chest ease",
    "param.ease_waist": "Waist ease",
    "param.ease_hip": "Hip ease",
    "param.length_below_waist": "Length below the waist",
    "param.flare": "Side flare",
    "param.level": "Seam level (underarm to waist)",
    "param.drop": "Waist drop",
    "param.band_w": "Band width",
    "param.lace": "Lace edge",
    "param.width": "Width",
    "param.free_end": "Free end (untied)",
    "param.elastic": "Elastic width",
    "param.length": "Length",
    "param.fraction": "Part of a full circle",
    "param.hem": "Hem allowance",
    "param.ratio": "Gather ratio",
    "param.gores": "Gores",
    "param.hem_flare": "Hem width / waist",
    "param.tiers": "Tiers",
    "param.edge": "Lower edge",
    "param.show": "Shows below the skirt",
    "choice.finish.binding": "Bias binding",
    "choice.finish.facing": "Facing",
    "choice.length.knee": "Knee",
    "choice.length.midi": "Mid-calf",
    "choice.length.tea": "Tea length",
    "choice.edge.scalloped": "Eyelet scallops",
    "choice.edge.hemmed": "Rolled hem",
    # spec problems
    "spec.version": "The spec must have \"spec\": {{v}}.",
    "spec.id": "The spec id must be 1 to 4 capital letters or digits, starting with a letter.",
    "spec.garment_code": "Garment code {{garment}} is missing, not 1 or 2 capital letters or digits, or used twice.",
    "spec.kind": "Garment kind {{kind}} is not known.",
    "spec.component": "{{slot}} {{type}} is not a component of a {{kind}}.",
    "spec.slot_twice": "Slot {{slot}} is filled twice.",
    "spec.slot_missing": "A {{kind}} needs a component in the slot {{slot}}.",
    "spec.band_over": "The band must name a circle skirt listed before it, the garment it goes over (code {{garment}} is not one).",
    "spec.sash_order": "List the sash after the skirt {{garment}} that carries the embroidered band, so its ends can be drafted to stop above the band.",
    "check.sash_band": "The sash ends reach the embroidered skirt band: a tied end needs {{need, f1}} cm, and the band starts {{hang, f1}} cm below the tie point. Lower the band or narrow the waistband.",
    "check.button_spacing": "Back buttons are {{cm, f1}} cm apart (at most {{max, f0}} cm, so no gap opens between them): add buttons.",
    "spec.no_garments": "The spec has no garments.",
    "spec.excludes": "{{a}} does not combine with {{b}}.",
    "spec.needs": "{{a}} does not combine with {{b}}.",
    "spec.key": "{{where}}: the key {{key}} is not part of the spec format.",
    "spec.value": "{{where}}: {{key}} has the wrong type or form.",
    "spec.range": "{{where}}: {{key}} = {{value, g}} is outside {{min, g}} to {{max, g}}.",
    "spec.choice": "{{where}}: {{key}} = {{value}} is not one of {{choices}}.",
    "spec.own_code": "{{where}}: own piece code {{piece}} must be 1 or 2 capital letters or digits, and no garment or other piece may use it.",
    "spec.group_own": "The step group {{group}} belongs to an example design (or to its placement set): a new design writes its own steps.",
    "spec.bands_sum": "{{where}}: the band ratios must add up to 1.",
    "spec.placements": "placements must be an embroidery object (docs/embroidery.md), or the set of the example design with the same id ({{sets}}).",
    # seam checks (plan 8.2)
    "check.tier_opening": "The opening ({{cm, f0}} cm) ends at least 2 cm above the first tier seam ({{depth, f1}} cm below the waist).",
    "seamcheck.sleeve_cap": "Sleeve cap {{cap, f1}} cm over the armhole {{ah, f1}} cm: ratio {{r, f2}} (range {{lo, f2}} to {{hi, f2}}).",
    "seamcheck.flutter": "Flutter edge {{span, f1}} cm matches the upper armhole between the notches.",
    "seamcheck.collar": "Collar neck edge {{collar, f1}} cm against the neckline {{neck, f1}} cm: difference {{d, f2}} cm (at most {{tol, g}} cm).",
    "seamcheck.frill": "Frill collar gathered {{r, f1}} : 1 to the neckline (1.4 to 2.6).",
    "seamcheck.head": "Opening over the head {{perim, f1}} cm (neckline and the opening below it); head {{head, f1}} cm ({{source}}) + 5 cm = {{req, f1}} cm.",
    "seamcheck.gathers": "Skirt top {{skirt, f1}} cm gathered {{r, f1}} : 1 to the bodice {{bodice, f1}} cm (at least 1.3 : 1).",
    "seamcheck.waist": "Skirt waist {{skirt, f1}} cm against the bodice {{bodice, f1}} cm: the bodice is {{d, f1}} cm longer.",
    "seamcheck.waistband": "Skirt waist {{skirt, f1}} cm against the waistband {{band, f1}} cm (without the underlap): waistband minus skirt {{d, f1}} cm.",
    "seamcheck.gathers_band": "Skirt top {{skirt, f1}} cm gathered {{r, f1}} : 1 to the waistband {{band, f1}} cm (at least 1.3 : 1).",
    "seamcheck.head_keyhole": "Opening over the head {{perim, f1}} cm (neckline and keyhole slit {{slit, f1}} cm; neckline widened {{widen, f1}} cm, front lowered {{lower, f1}} cm); head {{head, f1}} cm ({{source}}) + 5 cm = {{req, f1}} cm, {{need, f1}} cm with the tolerances.",
    "seamcheck.head_keyhole_short": "Opening over the head {{perim, f1}} cm is too small: the keyhole cannot reach {{need, f1}} cm (head {{head, f1}} cm ({{source}}) + 5 cm = {{req, f1}} cm, with the tolerances) at the widest and lowest neckline its ranges allow (widened {{widen, f1}} cm, front lowered {{lower, f1}} cm, slit {{slit, f1}} cm). Choose a back opening.",
    "seamcheck.head_neck": "Neck opening {{perim, f1}} cm over the head; head {{head, f1}} cm ({{source}}) + 5 cm = {{req, f1}} cm.",
    "seamcheck.pull_on": "The waist opens to {{girth, f1}} cm to pass over the shoulders; chest {{chest, f1}} cm + 4 cm = {{need, f1}} cm.",
    "seamcheck.tie": "Free end of {{piece}}: {{free, f1}} cm untied, from the tie point (at most {{max, f0}} cm).",
    # tolerance stack-up (plan 5.4)
    "tolerance.girth": "{{measure}}: ease {{margin, f1}} cm against a stack-up of {{rss, f1}} cm (root-sum-square; worst case {{worst, f1}} cm).",
    "tolerance.head": "Head opening: {{margin, f1}} cm over head + 5 cm ({{req, f1}} cm) against a worst-case stack-up of {{worst, f1}} cm.",
    "tolerance.shoulders": "Waist opening over the shoulders: {{margin, f1}} cm over {{req, f1}} cm against a worst-case stack-up of {{worst, f1}} cm.",
    "tolerance.step.drafting": "Drafting",
    "tolerance.step.print": "Print scale",
    "tolerance.step.projector": "Projector scale",
    "tolerance.step.cutting": "Cutting",
    "tolerance.step.stitching": "Stitching",
    "tolerance.step.stitching_seams": "Seams across the opening",
    # assembly checks (plan 6)
    "assembly.pieces": "Every piece is used in a step. Missing: {{missing}}.",
    "assembly.unjoined": "Every seam edge is sewn to another edge. Not sewn: {{edges}}.",
    "assembly.twice": "No seam edge is sewn twice. Sewn twice: {{edges}}.",
    "assembly.notches": "Every notch on a sewn edge has its mate. Without a mate: {{ids}}.",
    "assembly.seam_types": "Joined edges have the same seam type. Different: {{pairs}}.",
    # notions as data (notions.py)
    "notion.list": "notions must be a list of at most 100 notions.",
    "notion.item": "Notion {{n}} must be an object (kind, name, count, hard, use, at, ...).",
    "notion.key": "Notion {{n}}: the key {{key}} is not part of the notion format.",
    "notion.kind": "Notion {{n}}: kind must be one of {{kinds}}.",
    "notion.value": "Notion {{n}}: {{key}} is missing, out of range, or of the wrong type.",
    "notion.free_end_missing": "Notion {{n}}: a ribbon, tie, cord, drawstring, elastic, lace, trim or bias tape needs free_end_cm (0 when it is sewn down).",
    "notion.closure": "Notion {{n}}: a closure is a button, hook and eye, snap or zip, and names its garment.",
    "notion.count": "{{name}}: {{n}} in the notions, but the draft has {{need}} closure marks.",
    "notion.hard_parts": "Hard parts other than closures ({{names}}) at height {{h, g}} cm: allowed from {{min, g}} cm only (no small hard parts for the youngest).",
    "notion.free_end": "Notions: the longest free end is {{cm, g}} cm. Too long or not allowed: {{names}} (cords and elastic at most 14 cm, hair ribbons at most 14 cm up to 134 cm, other ties at most 35 cm, nothing free at the hem, neck, hood or shoulder, no hard part on a free end).",
    "notion.neck_cord": "Cord, drawstring or tie at the neck, hood or shoulder ({{names}}): none at any size (EN 14682).",
    "notion.line": "{{text}} ({{at}})",
    "notion.at.neck": "neck",
    "notion.at.hood": "hood",
    "notion.at.shoulder": "shoulder",
    "notion.at.chest": "chest",
    "notion.at.front": "front",
    "notion.at.back": "back",
    "notion.at.waist": "waist",
    "notion.at.hip": "hip",
    "notion.at.sleeve": "sleeve",
    "notion.at.wrist": "wrist",
    "notion.at.hem": "hem",
    "notion.at.hair": "hair",
    "notion.at.other": "other",
    "struct.bands": "Bands (ratio and fabric)",
    "struct.panels": "Panels",
    "struct.name": "Piece name",
    "struct.code": "Own piece code",
    "struct.fabric": "Fabric",
    "struct.over": "Garment it covers",
    # design pack and design result (pack.py, docs/pack.md)
    "pack.not_zip": "The file is not a zip archive.",
    "pack.path": "{{path}} is not a path of the layout, or it is unsafe (absolute, \"..\", or a link).",
    "pack.too_many": "More than {{max}} files.",
    "pack.file_size": "{{path}} is larger than {{mb, f0}} MB.",
    "pack.total_size": "The archive unpacks to more than {{mb, f0}} MB.",
    "pack.missing": "{{path}} is missing.",
    "pack.text": "{{path}} is not valid UTF-8 text or JSON.",
    "pack.image": "{{path}} is not a PNG or JPEG image of the type its name says.",
    "pack.pixels": "{{path}} has more than {{mp, f0}} megapixels.",
    "pack.unlisted": "{{path}} is not listed in the manifest.",
    "pack.hash": "{{path}} does not match its SHA-256 in the manifest.",
    "pack.media": "{{path}} has the wrong media type in the manifest.",
    "pack.schema": "{{file}}: {{detail}}",
    "pack.format": "This is a {{got}}, not a {{want}}.",
    "pack.version": "Format version {{got}} is not known (this engine reads version {{v}}).",
    "pack.variants": "The variants folders ({{got}}) do not match the manifest ({{declared}}), or they are not numbered from 1.",
    "pack.too_many_variants": "{{n}} variants; the request allows {{max}}.",
    "pack.pack_id": "The result answers pack {{got}}, not pack {{want}}.",
    "pack.client_item": "The result's brief changes or removes a client item: {{line}}",
    "pack.review": "Variant {{n}}: the {{review}} review is reported as done, but review.md has no entry under its heading.",
    "pack.variant": "Variant {{n}}: {{text}}",
    "pack.grid": "Size {{size}}: {{text}}",
    "pack.grid_warning": "Size {{size}} (warning, for the user): {{text}}",
    "pack.duplicate": "{{path}} is in the archive more than once.",
    "pack.bad_pack": "The pack given with the result is not valid: {{text}}",
    "pack.slug": "The design folder name {{slug}} must be lower-case letters, digits, hyphens, or underscores.",
    "pack.exists": "{{path}} exists already; choose another name.",
    "pack.catalogue": "The pack's component catalogue differs from this engine's: work at the engine commit that the manifest names, or check that every component and limit in the spec exists here.",
    # embroidery format (embfmt.py, docs/embroidery.md)
    "emb.version": "The embroidery must have \"embroidery\": {{v}}.",
    "emb.key": "{{where}}: the key {{key}} is not part of the embroidery format.",
    "emb.motifs": "The embroidery needs 1 to {{max}} motifs.",
    "emb.motif_key": "Motif key {{key}} is missing, not 1 to 40 lower-case letters, digits or underscores, or used twice.",
    "emb.label": "Motif {{motif}} needs a label: {{labels}}.",
    "emb.source": "Motif {{motif}} needs a source.",
    "emb.threads": "Motif {{motif}} needs a thread table.",
    "emb.thread": "Motif {{motif}}: thread {{thread}} needs a hex colour, a brand and a code.",
    "emb.thread_missing": "Motif {{motif}}, element {{n}}: thread {{thread}} is not in the thread table.",
    "emb.body": "Motif {{motif}} needs either elements or a chart.",
    "emb.element": "Motif {{motif}}, element {{n}}: kind fill, line or knot with enough points in mm.",
    "emb.stitch": "Motif {{motif}}, element {{n}}: stitch must be one of {{stitches}}.",
    "emb.value": "{{motif}}: {{key}} is out of range or of the wrong type.",
    "emb.chart": "Motif {{motif}}: the chart needs rows of equal length, a key, and a cell size of 0.5 to 10 mm.",
    "emb.chart_cell": "Motif {{motif}}: chart cell {{cell}} is not in the key.",
    "emb.too_large": "The embroidery is too large (at most {{el}} elements, {{pts}} points, and {{cells}} chart cells).",
    "emb.placements": "The embroidery needs 1 to {{max}} placements.",
    "emb.placement": "Placement {{n}} is not an object.",
    "emb.placement_motif": "Placement {{n}}: motif {{motif}} is not in the motifs.",
    "emb.placement_piece": "Placement {{n}}: piece {{piece}} must be a garment code and piece number of this spec (A-3), or an own piece code (C).",
    "emb.layout": "Placement {{n}}: layout must be one of {{layouts}}.",
    "emb.anchor": "Placement {{n}}: {{key}} must name an edge (and where on it) or a point of the bounding box.",
    "emb.scale": "Placement {{n}}: scale must be fixed or chest, and a band is fixed.",
    "emb.ground": "Placement {{n}}: the ground colour must be a hex colour (#rrggbb).",
    "emb.piece_missing": "Placement {{n}}: piece {{piece}} is not in the draft.",
    "emb.edge_missing": "Placement {{n}}: piece {{piece}} has no edge {{edge}}.",
    "emb.along_large": "{{motif}} on {{piece}}: {{n}} repeats of {{el}} elements make more than {{max}} elements. Use a longer repeat or fewer elements.",
    "emb.row_end": "Placement {{n}}: the edge {{edge}} of {{piece}} does not cross the band's centre line, so the band has no end.",
    "emb.row_short": "Placement {{n}}: the band runs {{l, f1}} cm, shorter than one repeat of {{p, f1}} cm.",
    "emb.hidden": "Embroidery {{motif}} on {{piece}} lies below the waist of a blouse that is tucked into the skirt, where nobody sees it.",
    "emb.fit": "Embroidery {{motif}} does not fit inside the seam line of {{piece}} with its margin at size {{size}}.",
    "emb.satin_long": "Embroidery {{motif}}: {{n}} satin areas have stitches up to {{mm, f1}} mm at size {{size}} (at most {{max, f0}} mm): split them or work them in long-and-short.",
    "emb.contrast_low": "Embroidery {{motif}}: its strongest thread has a contrast of {{r, f2}} : 1 against the ground {{ground}} (at least {{min, f1}} : 1 to read).",
    "place.fmt_single": "{{motif}}, {{w, f1}} x {{h, f1}} cm: top centre at x {{x, f1}} cm, y {{y, f1}} cm from the piece's origin (the centre line at the neck-point level, or the piece's own corner)",
    "place.fmt_row": "{{motif}}: band {{h, f1}} cm high and {{l, f1}} cm long, from x {{x, f1}} cm with its top at y {{y, f1}} cm from the piece's origin (the centre line at the neck-point level, or the piece's own corner)",
    "place.fmt_between": "{{motif}}: a band {{h, f1}} cm high centred between the edges {{a}} and {{b}}, at least {{d, f1}} cm inside each (curved transfer for the size)",
    "place.fmt_repeat_fold": "{{l, f1}} cm run from the {{edge}} fold: half a repeat on the fold (the other half is on the mirrored side), then {{n}} whole repeats of {{p, f1}} cm, {{gap, f1}} cm free at the far end",
    "place.fmt_repeat_fill": "{{l, f1}} cm run: {{n}} repeats stretched to {{q, f1}} cm each (drawn at {{p, f1}} cm), with no gap: the band continues across the {{edges}}",
    "place.fmt_repeat": "{{l, f1}} cm run: {{n}} whole repeats of {{p, f1}} cm, centred, {{gap, f1}} cm free at each end",
}


def _fmt(v, f=None):
    if isinstance(v, (list, tuple)):
        sep = "; " if f == "semicolons" else ", "
        return sep.join(_fmt(x) for x in v)
    if isinstance(v, Txt):
        return str(v)
    if isinstance(v, bool) or v is None:
        return str(v)
    if isinstance(v, (int, float)):
        if f in ("f0", "f1", "f2"):
            return f"{float(v):.{f[1]}f}"
        if f == "g":
            return f"{float(v):g}"
        return f"{v}"
    return str(v)


def render(code, values=None, table=None):
    tpl = (table or EN).get(code)
    if tpl is None:
        tpl = _lazy_table().get(code)
    if tpl is None:
        raise KeyError(f"unknown text code: {code}")
    values = values or {}
    return _FIELD.sub(lambda m: _fmt(values[m.group(1)], m.group(2)), tpl)


class Txt(str):
    """A text code with values; the str value is the English text."""

    def __new__(cls, code, **values):
        s = str.__new__(cls, render(code, values))
        s.code = code
        s.values = values
        return s

    def __reduce__(self):
        return (_make, (self.code, self.values))

    def json(self):
        return {"code": self.code, "values": to_json(self.values)}


def _make(code, values):
    return Txt(code, **values)


T = Txt


def to_json(obj):
    """Turn every Txt in a structure into {"code", "values"} (dicts, lists, and tuples are walked)."""
    if isinstance(obj, Txt):
        return obj.json()
    if isinstance(obj, dict):
        return {k: to_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_json(v) for v in obj]
    return obj


_TABLE = None


def _lazy_table():
    global _TABLE
    if _TABLE is None:
        _TABLE = table()
    return _TABLE


def edge_codes(names):
    return {f"edge.{n}": n.replace("_", " ") for n in names}


EDGE_NAMES = ["neck", "shoulder", "armhole", "side", "hem", "cf", "cb", "facing", "cap_back", "cap_front", "seam_front",
              "seam_back", "top", "right", "bottom", "left", "outer", "princess", "waist", "hem_back", "hem_front", "cb_fold",
              "seam_a", "seam_b", "join_in", "join_out", "seam_r", "seam_l", "inner", "yoke", "facing_hem"]


def table():
    """The whole English table: code -> template."""
    from . import seamstress as S
    from . import steps as ST
    from .sizes import MEASUREMENTS
    t = dict(EN)
    t.update(COMPONENTS_EN)
    t.update(ST.table())
    t.update(edge_codes(EDGE_NAMES))
    for k, label, _, how in MEASUREMENTS:
        t[f"measure.{k}.label"] = label
        t[f"measure.{k}.how"] = how
    for g, steps in S.SEWING.items():
        t[f"sew.{g}.title"] = S.STEP_TITLES.get(g, g)
        for i, s in enumerate(steps, 1):
            t[f"sew.{g}.{i}"] = s
    for i, (g, f) in enumerate(S.SEAM_FINISH, 1):
        t[f"finish.{i}.garment"] = g
        t[f"finish.{i}.text"] = f
    return t


def i18next(tbl=None):
    """The table as nested JSON for an i18next namespace ("piece.blouse_front" -> {"piece": {"blouse_front": ...}})."""
    out = {}
    for code, tpl in sorted((tbl or table()).items()):
        node = out
        parts = code.split(".")
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = tpl
    return out

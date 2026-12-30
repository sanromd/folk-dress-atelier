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
    "piece.rebozo_sash": "Rebozo sash",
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
    "note.huipil": "finished width {{w, f1}} cm, length {{l, f1}} cm front and back; neck {{nw, f1}} x {{nh, f1}} cm (opening {{opening, f0}} cm)",
    "note.waistband": "finished {{l, f1}} x {{w, f1}} cm; 3 cm underlap; 1 button 15 mm",
    "note.waistband_interfacing": "baste to the half of the waistband that is sewn to the skirt",
    "note.placket": "for a {{opening, f0}} cm opening; 1 cm seams; fold in half lengthwise",
    "note.circle_quarter": "inner radius {{r0, f2}} cm, outer {{r1, f2}} cm; grain parallel to the CF/CB edge",
    "note.gathered_panel": "gather ratio {{ratio, f1}}:1; hem {{hem, f0}} cm included",
    "note.ruffle": "total length {{l, f0}} cm before gathering",
    "note.petticoat_casing": "top 3 cm = elastic casing (20 mm elastic)",
    "note.petticoat_lace": "lace {{lace, f0}} cm deep sewn to hem, {{l, f0}} cm long",
    "note.apron": "gather top into the waistband front; side hems 1.5 cm",
    "note.rebozo_fringe": "fringe 6 cm knotted, not in the size",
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
    "check.hem_clearance": "Lowest hem is {{cm, f1}} cm above the floor (at least {{min, f0}} cm so she does not step on it).",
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
              "seam_a", "seam_b", "join_in", "join_out", "seam_r", "seam_l", "inner"]


def table():
    """The whole English table: code -> template."""
    from . import seamstress as S
    from .sizes import MEASUREMENTS
    t = dict(EN)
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

"""Assembly steps (atelier-studio plan, section 6).

Each component adds its own steps while it drafts (components.Ctx.step): a text code, a phase for the order of
work, the pieces in the step, the edges it sews together, and whether a figure helps. `assembly()` orders the steps
of an outfit (garment by garment, then by phase: stay-stitch 10, interfacing 15, shoulders 30, facings 35, collar 38,
neckline 40, sleeves 50, side seams 60, skirt seams 70, waist 80, closure 85, waistband 88, hem 95, buttons 98),
adds the design's own steps from the spec, and fills in the seam type, allowance, notches and lengths of every
joined edge, so the app can draw a figure from the real piece geometry. `checks()` runs the assembly checks.

The English of the steps of the D1 to D4 garments is the approved wording (seamstress.py before the component
library); tests/test_steps.py lists every change.
"""
from __future__ import annotations

from .geom import polylen
from .strings import T

STEPS = {
    # ---- bodice and blouse
    "stay_stitch_neck": "Stay-stitch the necklines of the front and the backs, 0.5 cm from the edge.",
    "stay_stitch_neck_fold": "Stay-stitch the necklines of the front and the back, 0.5 cm from the edge.",
    "interface_stand": "Baste the button-stand interfacing (piece {{piece}}) to the wrong side of each back. Put it from {{past, g}} cm past the CB line to the facing edge.",
    "shoulders": "Sew the shoulder seams ({{seam}}).",
    "shoulders_french": "Sew the shoulder seams with a French seam (0.4 cm, then 0.6 cm).",
    "fold_facings": "Fold the back facings to the inside on the fold line. Press.",
    "bind_neck": "Bind the neckline with the bias strip, finished 0.8 cm. Fold the strip ends over the facing edges. Do not add ties or cords.",
    "bind_neck_collar": "Bind the neckline over the collar edge with the bias strip, finished 0.8 cm. Fold the strip ends over the facing edges. Do not add ties or cords.",
    "bind_neck_plain": "Bind the neckline with the bias strip, finished 0.8 cm. Turn in the strip ends at the opening. Do not add ties or cords.",
    "bind_neck_collar_plain": "Bind the neckline over the collar edge with the bias strip, finished 0.8 cm. Turn in the strip ends at the opening. Do not add ties or cords.",
    "bind_neck_frill": "Bind the neckline over the frill edge with the bias strip, finished 0.8 cm. Fold the strip ends over the facing edges. Do not add ties or cords.",
    "bind_neck_frill_plain": "Bind the neckline over the frill edge with the bias strip, finished 0.8 cm. Turn in the strip ends at the opening. Do not add ties or cords.",
    "facing_shoulders": "Sew the shoulder seams of the neck facings. Press them open. Finish the outer edge of the facing (overlock or zigzag).",
    "face_neck": "Put the facing on the neckline, right sides together. Match the shoulder seams. Sew on the seam line. Trim to 0.3 cm, clip the curves and the corners to 2 mm, turn the facing to the inside, understitch, and press.",
    "face_neck_zip": "Put the facing on the neckline, right sides together. Match the shoulder seams. At the centre back, fold each facing end back 1.5 cm over the zip tape. Sew on the seam line. Trim to 0.3 cm, clip the curves and the corners to 2 mm, turn the facing to the inside, understitch, and press. Slip-stitch the facing ends to the zip tape.",
    "face_neck_buttons": "Fold each back facing on its fold line to the right side, over the end of the neck facing. Put the neck facing on the neckline, right sides together. Match the shoulder seams. Sew on the seam line from fold to fold. Trim to 0.3 cm, clip the curves and the corners to 2 mm, turn the facings to the inside, understitch, and press.",
    "keyhole": "Finish the outer edges of the keyhole facing (piece {{piece}}) with overlock or zigzag. Put it on the front, right sides together, centred on the slit line. Sew 0.3 cm each side of the line and across the end. Cut down the line to 0.5 cm from the end. Clip into both corners to 2 mm from the stitches. Turn the facing to the inside and press.",
    "keyhole_button": "Sew one flat 10 mm button at the top of the keyhole. Make a thread loop on the other side. Do not use ties or cords.",
    "gather_cap": "Sew two rows of long stitches on the sleeve cap between the gather marks. Pull the threads to fit the armhole.",
    "set_sleeve": "Sew the sleeve to the armhole flat (before the side seam). Match the single notch (front) and the double notch (back). Finish the seam with overlock or a bias binding.",
    "side_and_sleeve": "Sew the side seam and the sleeve seam in one pass ({{seam}}).",
    "side_and_sleeve_french": "Sew the side seam and the sleeve seam in one pass with a French seam.",
    "side_seams": "Sew the side seams ({{seam}}).",
    "side_seams_french": "Sew the side seams with a French seam (0.4 cm, then 0.6 cm).",
    "band_ring": "Sew the ends of each band together, right sides together, 1 cm. Press the seam open.",
    "gather_sleeve_hem": "Gather the sleeve hem to the band length. Baste the lace edge (cotton lace, or randa: the needle lace of Tucumán, Argentina, worked on a knotted mesh) to the right side of the sleeve hem.",
    "gather_sleeve_hem_nolace": "Gather the sleeve hem to the band length.",
    "sew_band": "Sew the band over the lace. Fold the band to the inside. Slip-stitch it on the seam line.",
    "sew_band_nolace": "Sew the band to the sleeve hem. Fold the band to the inside. Slip-stitch it on the seam line.",
    "hem_cap_sleeve": "Hem the cap sleeves: turn 0.5 cm, then 1 cm. Stitch at 2 mm from the fold.",
    "flutter_hem": "Hem the outer edge and the two ends of each flutter with a narrow rolled hem (0.5 cm, then 0.5 cm).",
    "flutter_baste": "Baste each flutter to the armhole between the front notch and the back notches, right side up. Match the centre notch to the shoulder seam.",
    "bind_armholes": "Bind each armhole with a bias strip, finished 0.8 cm, over the flutter edge if there is one. Start at the underarm: turn in 1 cm at the start of the strip and overlap the end over it.",
    "hem_blouse": "Hem the blouse: turn 1 cm, then 1 cm. Stitch at 2 mm from the fold.",
    "buttons_back": "Make {{n}} horizontal buttonholes 12 mm on the right back. Sew flat 10 mm buttons on the left back. Sew each button on with doubled thread: make 6 to 8 passes through each pair of holes over a toothpick laid across the button. Remove the toothpick. Pull the button up to the top of the stitches, so a 2 to 3 mm thread shank forms. Wind the thread round the shank 3 times and fasten off on the wrong side.",
    # ---- collars
    "collar_make": "Put each upper collar on its under collar, right sides together. Sew the outer edge and the CB end. Trim to 0.3 cm, clip the curve, turn, and press.",
    "collar_place_open": "Put the two collars on the neckline, under collar on the right side of the dress. Match CF. Put the end of each collar on the edge of the opening, so the two ends meet when the opening is closed.",
    "collar_place": "Put the two collars on the neckline, under collar on the right side of the blouse. Match CF. Put the CB end of each collar on the CB line, so the two ends meet when the blouse is buttoned.",
    "collar_place_dress": "Put the two collars on the neckline, under collar on the right side of the dress. Match CF. Put the CB end of each collar on the CB line, so the two ends meet when the dress is buttoned.",
    "collar_baste": "Baste the collar on.",
    "frill_collar": "Hem the outer edge of the frill. Gather the frill {{ratio, f1}} : 1 to the neckline. Match the notches to the shoulder seams and the centre. Baste it to the right side of the neckline, ends at the opening.",
    # ---- vest (gorset)
    "vest_interface": "Fuse or baste the interfacing (cotton or silk organza) to the centre-front pieces.",
    "vest_interface_pile": "Baste the interfacing (cotton or silk organza) to the wrong side of the centre-front pieces. Do not fuse velvet.",
    "vest_princess": "Sew the princess seams of the outer fabric. Match the notch. Clip the curve every 1 cm to 2 mm from the stitch line.",
    "vest_press": "Press the princess seams open from the wrong side.",
    "vest_press_pile": "Press the seams open from the wrong side on a needle board or a thick towel. Do not press the pile.",
    "vest_shoulders": "Sew the shoulder seams of the outer fabric. Sew the shoulder seams of the lining. Do not sew the side seams yet.",
    "vest_bag": "Put the lining on the outer fabric, right sides together. Sew the neckline, the centre-front edges and the armholes. Leave the side seams and the waist open.",
    "vest_trim_turn": "Trim the seams to 0.5 cm. Clip the curves. Turn the bodice through the side openings.",
    "vest_sides": "Sew the side seams in one pass: outer fabric to outer fabric, then on through the lining to lining. Press.",
    "vest_understitch": "Understitch the lining along the neckline where you can reach.",
    "vest_tabs": "Fold the tabs. Fold each square on the diagonal, then fold again to a triangle. Bind the two folded edges with contrast bias. Overlap each tab by half. Baste the tabs to the waist edge of the outer fabric, points up.",
    "vest_close_waist": "Close the waist edge: turn the lining under and slip-stitch it over the seam allowance of the outer fabric.",
    "vest_tabs_sew": "Fold the lining away from the waist edge. Sew the tabs to the waist edge of the outer fabric only, 1 cm from the edge. Turn the tabs down. Press the seam allowance up from the wrong side.",
    "vest_close_tabs": "Close the waist edge: turn the lining under and slip-stitch it over the tab seam.",
    "vest_hooks": "Sew {{n}} hook-and-eye pairs on the inside of the centre-front edges. The edges must meet, not overlap.",
    # ---- huipil
    "huipil_test_neck": "Test the neck opening on the toile. The child's head must pass through without force.",
    "huipil_cut": "Cut the rectangle on the fold. Cut the lining the same. Do not cut the neck opening yet.",
    "huipil_sides": "Sew the side seams of the outer fabric from the hem up to the arm-opening notch. Do the same on the lining. Press open.",
    "huipil_neck": "Put the lining in the outer fabric, right sides together. Stitch round the square neck on the marked line. Cut the opening 1 cm inside the stitch line. Clip into each corner to 2 mm.",
    "huipil_turn": "Turn the lining to the inside. Press the neck edge from the lining side.",
    "huipil_close": "Turn in the outer fabric and the lining at the arm openings and at the hem. Slip-stitch them together.",
    # ---- circle skirt and curved band
    "circle_cut": "Cut the four quarters with the grain line parallel to the selvedge.",
    "circle_cut_n": "Cut the {{n}} quarters with the grain line parallel to the selvedge.",
    "circle_stay": "Stay-stitch the waist edge 0.8 cm from the edge immediately after you cut it. The bias stretches.",
    "circle_bands": "Sew each upper band quarter to its lower band quarter along the join curve. Press the seam towards the upper band.",
    "circle_seams_zip": "Sew the side seams and the centre-front seam. Leave {{cm, f0}} cm open at the top of the centre-back seam for the zip. Finish with overlock.",
    "circle_seams_side": "Sew the centre-front, the centre-back and the right side seam. Sew the left side seam only below {{cm, f0}} cm from the top (the opening). Finish with overlock.",
    "circle_seams": "Sew the side seams and the centre-front seam. Leave {{cm, f0}} cm open at the top of the centre-back seam for the placket. Finish with overlock.",
    "circle_seams_n": "Sew the {{n}} panels edge to edge into a ring. Put one seam at the centre back and leave {{cm, f0}} cm open at its top for the placket. Finish with overlock.",
    "circle_seams_n_zip": "Sew the {{n}} panels edge to edge into a ring. Put one seam at the centre back and leave {{cm, f0}} cm open at its top for the zip. Finish with overlock.",
    "circle_seams_n_side": "Sew the {{n}} panels edge to edge into a ring. Put one seam at the left side and leave {{cm, f0}} cm open at its top for the placket. Finish with overlock.",
    "circle_hang": "Hang the skirt from the waist for 24 h. The bias areas drop.",
    "circle_mark_hem": "Put the skirt on the child or on a form. Mark the hem at an even height from the floor. Trim.",
    "circle_hem": "Finish the hem with a narrow rolled hem (0.5 cm, then 0.5 cm) or with a 1 cm bias facing.",
    "band_match": "Join the band quarters into a ring with 1 cm seams. Press open. Match each seam to a skirt seam.",
    "band_turn": "Stay-stitch both curved edges of the band ring 0.9 cm from the edge. Clip the inner (shorter) edge to 2 mm from the stay-stitching every 1 cm. Turn under 1 cm on both edges along the stay-stitching, easing the outer edge. Press with steam to the curve.",
    "band_topstitch": "Pin the band over the join, centred on the seam. Topstitch both edges at 2 mm.",
    # ---- gathered, gored, A-line, tiered skirts
    "gathered_seams": "Sew the two panels together on one side. Leave {{cm, f0}} cm open at the top of the second seam for the placket. Press the seams open. Finish with overlock or pinking.",
    "gathered_seams_n": "Join the {{n}} panels into a ring. Leave {{cm, f0}} cm open at the top of the last seam for the opening. Press the seams open. Finish with overlock or pinking.",
    "gathered_seams_cb_slit": "Join the {{n}} panels into a ring. Press the seams open. Finish with overlock or pinking. Cut a slit {{cm, f0}} cm long down the CB line of one panel for the placket.",
    "gathered_seams_cb_zip": "Cut one panel in two on the CB line. Join the panels into a ring with 1.5 cm seams. Leave {{cm, f0}} cm open at the top of the CB seam for the zip. Press the seams open. Finish with overlock or pinking.",
    "gathered_hem": "Turn up the {{cm, f0}} cm hem. Catch-stitch it by hand. Keep the stitches invisible on the right side.",
    "gather_rows": "Sew three rows of long stitches at the top, 0.5, 1.0 and 1.5 cm from the edge. Gather {{ratio, f1}} : 1.",
    "gathered_fullness": "Put slightly more fullness at the back when you sew the skirt to the waistband.",
    "gored_seams": "Sew the {{n}} gores together. Leave {{cm, f0}} cm open at the top of the centre-back seam. Finish with overlock.",
    "gored_hem": "Hem the skirt: turn 0.5 cm, then 0.5 cm. Stitch at 2 mm from the fold.",
    "a_line_seams": "Sew the side seams, and the centre-back seam below the notch ({{cm, f0}} cm opening). Finish with overlock or zigzag. Press open.",
    "a_line_seams_fold": "Sew the side seams. Finish with overlock or zigzag. Press open.",
    "a_line_seams_side": "Sew the right side seam, and the left side seam below the notch ({{cm, f0}} cm opening). Finish with overlock or zigzag. Press open.",
    "a_line_hem": "Turn up the {{cm, f0}} cm hem: turn 1 cm, then the rest. Stitch at 2 mm from the fold.",
    "tier_rings_cb": "Join the panels of each tier into a ring. Finish the seams with overlock or zigzag. In tier 1, put one seam at the centre back and leave it open above the notch ({{cm, f0}} cm) for the opening.",
    "tier_rings_side": "Join the panels of each tier into a ring. Finish the seams with overlock or zigzag. In tier 1, put one seam at the left side and leave it open above the notch ({{cm, f0}} cm) for the opening.",
    "tier_join": "Gather the top of each lower tier {{ratio, f1}} : 1 to the tier above. Sew, finish the seam, and press it up.",
    "tier_gather_top": "Sew two rows of long stitches at the top of tier 1, 0.5 and 1.0 cm from the edge. Gather it {{ratio, f1}} : 1 to the waist edge.",
    "tier_hem": "Hem the lowest tier: turn up {{cm, g}} cm, turn 1 cm under, then the rest. Stitch at 2 mm from the fold.",
    "ruffle_edge": "Embroider or buy the eyelet edge of the ruffle. Cut away the fabric outside the buttonhole-stitched scallops after washing out the stabiliser.",
    "ruffle_edge_hemmed": "Hem the lower edge of the ruffle with a narrow rolled hem.",
    "ruffle_ring": "Join the ruffle panels into a ring with French seams. Gather the top {{ratio, f1}} : 1.",
    "ruffle_attach": "Sew the ruffle to the hem of the skirt. Overlock the seam. Press the seam up, from the wrong side.",
    # ---- dress waist
    "skirt_to_bodice": "Sew the skirt to the bodice at the waist seam, right sides together. Match CF, CB and the side seams. Finish the seam and press it towards the bodice.",
    "skirt_to_band": "Sew the skirt to the lower edge of the inset band. Match CF, CB and the side seams.",
    "inset_band": "Sew the outer inset band to the lower edge of the bodice, right sides together. Match the notches to CF and the side seams (and CB). Press the seam towards the band.",
    "inset_band_lining": "Put the band lining on the inside. Turn in 1 cm on its long edges and its ends. Slip-stitch it over both seams and at the opening.",
    "sash_ties": "Fold each tie in half lengthwise, right sides together. Sew the long edge and one end. Turn and press. Baste the open end into the side seam at the waist. Each free end is {{free, f0}} cm or shorter when untied.",
    "casing": "Sew the casing strip over the waist seam on the inside. Insert {{e, f0}} mm elastic, {{l, f0}} cm long. Overlap the ends 2 cm and stitch a box. Close the casing.",
    "casing_open": "Sew the casing strip over the waist seam on the inside, from one edge of the opening to the other. Turn in its ends 1 cm. Insert {{e, f0}} mm elastic, {{l, f0}} cm long. Stitch each end of the elastic across the casing end. Close the casing.",
    # ---- closures
    "side_opening": "Leave the left side seam open from the notch ({{above, f1}} cm above the waist seam) to the waist seam. The skirt stays open {{below, f0}} cm below the waist seam at the left side.",
    "side_placket_close": "Sew {{n}} flat 10 mm buttons on the underlap of the side placket: one at the waist seam, the others evenly spaced. Make a thread loop for each on the edge of the overlap (the front). Sew each button on with doubled thread: make 6 to 8 passes through each pair of holes over a toothpick laid across the button. Remove the toothpick. Pull the button up to the top of the stitches, so a 2 to 3 mm thread shank forms. Wind the thread round the shank 3 times and fasten off on the wrong side. Do not use ties.",
    "zip_insert": "Insert a {{cm, f0}} cm invisible zip in the centre-back seam, from the neck to {{skirt, f0}} cm below the waist seam. Sew the rest of the seam below it.",
    "placket_cut": "Use the placket strip (piece {{piece}}): 2 x opening + 2 cm long, 4 cm wide. The opening is {{cm, f0}} cm, at the notches.",
    "placket_stay": "Stay-stitch round the opening 0.5 cm from the edges. Clip to the stitch at the bottom of the opening.",
    "placket_stay_seam": "Trim the allowance of the opening to 1 cm down to the notch. Clip to the seam stitching at the bottom of the opening.",
    "placket_sew": "Spread the opening into a straight line. Sew the strip to it, right sides together, with a 1 cm seam. Match the strip centre notch to the bottom of the opening.",
    "placket_fold": "Fold the strip in half lengthwise. Turn in 1 cm. Slip-stitch it over the seam on the wrong side.",
    "placket_bartack": "Fold the back side of the placket to the inside (the underlap). Bar-tack the fold at the bottom of the opening.",
    "placket_bartack_cb": "Fold the left-back side of the placket (the button side) to the inside as the underlap. Bar-tack the fold at the bottom of the opening.",
    # ---- waistband
    "waistband_interface": "Baste the waistband interfacing (piece {{piece}}) to the half of the waistband that is sewn to the skirt.",
    "waistband_match": "Match the waistband notches: CB, side, CF, side, CB. The 3 cm underlap is at the left back.",
    "waistband_match_side": "Match the waistband notches: side, CF, side, CB, side. The 3 cm underlap is at the back of the left side seam.",
    "waistband_sew": "Sew the interfaced half to the skirt waist. Leave the 3 cm underlap at the left back.",
    "waistband_sew_side": "Sew the interfaced half to the skirt waist. Leave the 3 cm underlap at the back of the left side seam.",
    "waistband_close": "Fold the band on the fold line. Close the ends. Slip-stitch the inside edge on the seam line.",
    "waistband_button": "Make one buttonhole 17 mm. Sew one flat 15 mm button on the underlap with doubled thread: make 6 to 8 passes through each pair of holes over a toothpick laid across the button. Remove the toothpick. Pull the button up to the top of the stitches, so a 2 to 3 mm thread shank forms. Wind the thread round the shank 3 times and fasten off on the wrong side.",
    # ---- petticoat, sash
    "petticoat_rings": "Join the tier-2 pieces into a ring with French seams. Do the same for tier 1.",
    "petticoat_tiers": "Gather tier 2 (2 : 1) and sew it to tier 1. Overlock the seam.",
    "petticoat_lace": "Sew the lace to the hem of tier 2. Check on the child: the lace must show {{show, g}} cm below the skirt.",
    "petticoat_lace_hidden": "Sew the lace to the hem of tier 2. Check on the child: the lace must stay {{show, g}} cm above the skirt hem.",
    "petticoat_casing": "Fold the top 3 cm to make a casing. Insert the 20 mm elastic (waist minus 4 cm). Overlap the ends 2 cm. Stitch a box. Close the casing.",
    "rebozo_hem": "Hem the long edges 0.5 cm, double fold. Stop 6 cm from each end, where the fringe starts.",
    "rebozo_fringe": "Sew a line of short straight stitches (1.5 mm) across each end, 6 cm from the end, before you pull the threads. Pull out the cross threads for 6 cm at each end. Knot the fringe in groups of 6 to 8 threads.",
    "rebozo_tie": "At each side seam, work a thread loop: a chain {{chain, g}} cm long in doubled thread, with its ends anchored at the top and bottom edges of the waistband, {{w, g}} cm apart, so the loop stands away from the band. Fold the sash lengthwise into a soft band about 7 cm wide. Pass it through the thread loops. Tie it in a flat knot at the back, 5 cm to the right of the centre back (the wearer's right), clear of the waistband button. Do not tack the knot: untie it to open the skirt.",
    # ---- design steps that depend on the outfit
    "prep_toile": "Make a toile in calico of each fitted garment: {{garments}}. Fit it on the child (see Fitting).",
    # ---- groups and checks
    "group.garment": "{{garment}} ({{piece}})",
    "group.before": "Before you cut",
    "group.after": "Finishing",
}

# Seam types that join two pieces: an edge with one of these types must be sewn to another edge exactly once.
JOINING = {"french", "flat_felled", "plain_overlocked", "plain_zigzag", "plain_hand", "plain_open_overlocked",
           "plain_open_pinked", "plain_enclosed", "gathered_overlocked", "gathered_zigzag"}


def table():
    return {f"step.{k}": v for k, v in STEPS.items()}


def _text(step, seam):
    key = f"{step.key}_{seam}" if seam and f"{step.key}_{seam}" in STEPS else step.key
    values = dict(step.values)
    if "{{seam}}" in STEPS[key] and seam:
        values["seam"] = T(f"seam.{seam}.name")
    return T(f"step.{key}", **values)


# Steps of the "prep" group (seamstress.SEWING) that hold only for some outfits: index -> fabric words that must
# appear in a fabric of the outfit. Step 5 (the toile) names the fitted garments of the outfit instead.
PREP_FABRIC = {2: ("velvet", "wool"), 7: ("velvet",)}
PREP_TOILE = 5
FITTED = ("dress", "blouse", "vest", "overblouse")


def _outfit_fabrics(ctx):
    out = []
    for g in ctx.spec.get("garments", []):
        out.append(g.get("fabric", ""))
        out += [c.get("fabric", "") for c in g.get("components", [])]
    return " ".join(out).lower()


def _design_steps(ctx, grp):
    """(index, text) of a design step group; the prep group is fitted to the outfit's fabrics and garments."""
    from . import seamstress as SM
    items = []
    fabrics = _outfit_fabrics(ctx)
    for i, _ in enumerate(SM.SEWING[grp], 1):
        if grp == "prep" and i in PREP_FABRIC and not any(w in fabrics for w in PREP_FABRIC[i]):
            continue
        if grp == "prep" and i == PREP_TOILE:
            fitted = [g for g in ctx.garments.values() if g.kind in FITTED]
            if not fitted:
                continue
            items.append((i, T("step.prep_toile", garments=[T(f"garment.{g.kind_name}") for g in fitted])))
            continue
        items.append((i, T(f"sew.{grp}.{i}")))
    return items


def _whole_joins(ctx, pairs):
    """The step's pairs of joined edges, widened to every edge of each seam they name: a step that sews the front
    edge of a seam also shows the back edge sewn to the same piece, so the figure holds the whole seam."""
    out = list(pairs)
    have = set(out) | {(b, a) for a, b in out}
    for a, b in pairs:
        for j in ctx.joins:
            sa = {(c, e) for c, e, _ in j.a}
            sb = {(c, e) for c, e, _ in j.b}
            if not ((a in sa and b in sb) or (a in sb and b in sa)):
                continue
            for x in sorted(sa):
                for y in sorted(sb):
                    if (x, y) not in have and x != y:
                        out.append((x, y))
                        have |= {(x, y), (y, x)}
    return out


def assembly(ctx, types, groups=None, seams=None):
    """Ordered steps of the outfit with their figure data. `types` maps (piece, edge) to the seam type;
    `groups` maps (piece, edge) to its notch groups (sewing.notch_groups)."""
    from . import seamstress as SM
    P = {p.code: p for p in ctx.pieces}
    order = {code: i for i, code in enumerate(ctx.garments)}
    notes = ctx.spec.get("notes") or []
    out = []
    # design steps before cutting (prep, embroidery transfer, ...)
    for grp in ctx.spec.get("before") or []:
        for i, text in _design_steps(ctx, grp):
            out.append(dict(id=f"{grp}.{i}", garment=None, group=grp, phase=0, text=text, pieces=[],
                            joins=[], figure=False))
    steps = sorted(((order.get(s.garment, 99), s.phase, i, s) for i, s in enumerate(ctx.steps)), key=lambda t: t[:3])
    by_garment = {}
    for go, ph, i, s in steps:
        by_garment.setdefault(s.garment, []).append(s)
    for gcode, gd in ctx.garments.items():
        ss = list(by_garment.get(gcode, []))
        rows = []
        for s in ss:
            seam = None
            joins = []
            for (pa, ea), (pb, eb) in _whole_joins(ctx, s.joins):
                if pa not in P or pb not in P:
                    continue
                ta, tb = types.get((pa, ea)), types.get((pb, eb))
                seam = seam or ta
                ga = groups.get((pa, ea), []) if groups else []
                joins.append(dict(a=dict(piece=pa, edge=ea, seam=ta, sa=P[pa].edge(ea).sa,
                                         length=round(polylen(P[pa].edge(ea).pts), 4)),
                                  b=dict(piece=pb, edge=eb, seam=tb, sa=P[pb].edge(eb).sa,
                                         length=round(polylen(P[pb].edge(eb).pts), 4)),
                                  notches=[dict(id=g.id, kind=g.kind, mate=g.mate) for g in ga]))
            rows.append(dict(id=f"{gcode}.{s.key}", garment=gcode, group=gd.kind_name, phase=s.phase, text=_text(s, seam),
                             pieces=[c for c in s.pieces if c in P], joins=joins, seam=seam, figure=bool(s.figure and s.pieces)))
        for n in notes:                                   # design steps inside a garment, by phase
            if n.get("garment") == gcode:
                grp = SM.group_for(n["group"], ctx.sz)
                for i, _ in enumerate(SM.SEWING[grp], 1):
                    rows.append(dict(id=f"{grp}.{i}", garment=gcode, group=grp, phase=n["phase"] + i * 1e-3,
                                     text=T(f"sew.{grp}.{i}"), pieces=[], joins=[], seam=None, figure=False))
        rows.sort(key=lambda r: r["phase"])
        out += rows
    for grp in ctx.spec.get("after") or []:
        grp = SM.group_for(grp, ctx.sz)
        for i, _ in enumerate(SM.SEWING[grp], 1):
            out.append(dict(id=f"{grp}.{i}", garment=None, group=grp, phase=100, text=T(f"sew.{grp}.{i}"), pieces=[],
                            joins=[], figure=False))
    for i, r in enumerate(out, 1):
        r["n"] = i
    return out


def checks(ctx, types, steps):
    """Plan section 6: every piece is in a step; every joining edge is sewn exactly once; every notch on a joined
    edge has its mate; the seam types of two joined edges agree. Returns [{ok, text}]."""
    out = []
    in_steps = {c for s in steps for c in s["pieces"]}
    missing = [p.code for p in ctx.pieces if p.code not in in_steps]
    out.append(dict(ok=not missing, text=T("assembly.pieces", missing=missing or "-")))
    count = {}
    for j in ctx.joins:
        for c, e, _ in j.a + j.b:
            count[(c, e)] = count.get((c, e), 0) + 1
        if j.a == j.b:                                    # a self-join (huipil side) counts once
            for c, e, _ in j.a:
                count[(c, e)] -= 1
    unjoined, twice = [], []
    for p in ctx.pieces:
        for e in p.edges:
            if types.get((p.code, e.name)) in JOINING:
                n = count.get((p.code, e.name), 0)
                if n == 0:
                    unjoined.append(f"{p.code} {e.name}")
                elif n > 1:
                    twice.append(f"{p.code} {e.name}")
    out.append(dict(ok=not unjoined, text=T("assembly.unjoined", edges=unjoined or "-")))
    out.append(dict(ok=not twice, text=T("assembly.twice", edges=twice or "-")))
    lone = []
    agree = []
    one_to_one = {((j.a[0][0], j.a[0][1]), (j.b[0][0], j.b[0][1])) for j in ctx.joins
                  if len(j.a) == 1 and len(j.b) == 1 and j.a[0][2] == 1 and j.b[0][2] == 1}
    for s in steps:
        for j in s["joins"]:
            pair = ((j["a"]["piece"], j["a"]["edge"]), (j["b"]["piece"], j["b"]["edge"]))
            if pair not in one_to_one and pair[::-1] not in one_to_one:
                continue
            for nt in j["notches"]:
                if nt["mate"] is None and j["a"]["piece"] != j["b"]["piece"] and _edge_has_notches(ctx, j["b"]):
                    lone.append(nt["id"])
            ta, tb = j["a"]["seam"], j["b"]["seam"]
            if ta and tb and ta != tb and not ({ta, tb} & {"included", "fold", "enclosed", "bias_bound", "bagged",
                                                          "casing", "hem_rolled", "lace_edge", "scalloped"}) \
                    and not _gather_pair(ta, tb):
                agree.append(f"{j['a']['piece']} {j['a']['edge']} / {j['b']['piece']} {j['b']['edge']}")
    out.append(dict(ok=not lone, text=T("assembly.notches", ids=sorted(set(lone)) or "-")))
    out.append(dict(ok=not agree, text=T("assembly.seam_types", pairs=sorted(set(agree)) or "-")))
    return out


def _gather_pair(a, b):
    """A gathered edge may be sewn to an edge with a plain seam type of the same finish family."""
    return a.startswith("gathered") or b.startswith("gathered")


def _edge_has_notches(ctx, side):
    p = next(q for q in ctx.pieces if q.code == side["piece"])
    return bool(p.edge(side["edge"]).notches)

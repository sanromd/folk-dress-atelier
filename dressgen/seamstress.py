"""Seamstress content: construction procedures (Simplified Technical English),
fabric and machine settings, seam finishes, fitting, embroidery technique and thread
estimates.

Sources: standard dressmaking practice (recalled, not re-read: lined-vest "bagging"
order, velvet nap and pressing, French seams on lawn, waste-canvas cross stitch,
stabiliser and topping on pile fabrics). Each item that comes from practice and not
from a measurement is marked as recalled in the booklet's "How sure" column.
"""
from __future__ import annotations

import math

# --------------------------------------------------------------------------- procedures
# Steps that belong to a design, not to a component: preparation, embroidery, accessories, and the decoration of
# D1 to D4. The construction steps of the garments come from the components (dressgen/steps.py); a spec places
# these groups before cutting, after the garments, or inside a garment at a phase ("before", "after", "notes").
SEWING = {
    "prep": [
        'Wash and dry the cotton, linen and voile before you cut. Linen can shrink 3-5 %.',
        'Do not wash the velvet or the wool. Steam the wool from 2 cm above the surface.',
        'Print the A4 tiles at 100 %. Measure the 10 cm test square on tile A1. It must measure 10.0 cm.',
        'Tape the tiles together. Overlap each tile 1 cm along the grey dashed line.',
        'Make a toile of the blouse, the gorset and the huipil in calico. Fit it on the child (see Fitting).',
        'Transfer the embroidery placement to the fabric before you cut. Embroider the uncut fabric in a frame. Then cut.',
        'Cut velvet in one layer, pile side down. Lay all pieces in one direction, with the pile running up towards the neck (the colour looks deeper). The cutting layouts keep one direction.',
    ],
    "embroidery_transfer": [
        'Print the 1 : 1 transfer drawing. Check the 10 mm scale bar.',
        'Light fabrics (lawn, linen, batiste): trace with a water-soluble pen on a light box.',
        'Dark fabrics (velvet, black, garnet, cobalt): trace onto water-soluble stabiliser. Baste it on the fabric. Stitch through it. Wash it away after the embroidery.',
        'Work satin and long-and-short with 2 strands on cotton and linen, 3 strands on velvet. Keep each satin stitch 8 mm or shorter; split longer areas.',
        'Work stem stitch with 3 strands. Work chain stitch with perlé no. 8 or 3 strands.',
        'Shade the Łowicz flowers in bands. The numbers on the drawing give the order: 1 = outer (light), highest number = centre (dark). Stitches point to the flower centre.',
        'Cross-stitch bands: use 14-count waste canvas. Use 2 strands over one canvas square. Make all top stitches lie in the same direction. Dampen the canvas and pull its threads out one by one.',
    ],
    "wianek": [
        'Cover a 15 mm headband with green cotton bias.',
        'Make the fabric flowers from felted wool or stiffened cotton. Use the flower drawings on the embroidery pages. Embroider the centres.',
        'Sew the flowers to the band, the largest at the front.',
        'Sew the ribbons to a short tab at the back. Each free ribbon end is 35 cm or shorter. Never tie ribbons round the neck.',
    ],
    # D1 hair bow: sizes of the flowers are the bounds of compositions.wianek_flowers("d1") at 100 %.
    "d1_bow": [
        'Cut the ivory cotton ribbon, 25 mm wide: one piece 22 cm long for the loops, one 16 cm long for the tails, and one 6 cm long for the knot. Seal the ends of the 22 cm and 6 cm pieces with a drop of fray stop. Let it dry.',
        'Make the loops: lap the ends of the 22 cm piece 1 cm to make a ring. Flatten the ring with the lap at the centre back. Sew two rows of running stitches across the centre and pull them tight. The bow is now about 10 cm wide.',
        'Fold the 16 cm piece at its middle into an upside-down V. Put the fold under the centre of the loops. Tack it to the loops with 3 stitches. Cut each tail end on the diagonal. Seal the tail ends with a drop of fray stop. Each tail is about 7 cm long.',
        'Open the hair clip. Put its top arm across the back of the bow, under the tails. Wrap the 6 cm piece round the centre and the top arm as the knot. Pull it snug. Cut the end to leave a 1 cm lap at the back. Slip-stitch the lap.',
        'Print the flower drawing hair_flowers_d1_transfer_1to1.pdf at 100 %. Check the 10 mm scale bar. Trace the ceibo on the red felted wool or stiffened cotton. Trace the dahlia on the pink.',
        'Embroider each flower in a frame with the threads and stitches on the drawing. Then cut each flower on its outer line, in one layer. The ceibo is about 39 x 23 mm. The dahlia is about 32 mm across.',
        'Sew the dahlia over the knot. Sew the ceibo above the dahlia, with its tip pointing up and out. Sew each flower on with 8 small stitches through the knot or the loop: 4 round its centre, and 4 near its outer edge so no petal can catch or pull. Keep the stitches clear of the clip.',
        'Close the clip. Make sure that it opens and closes freely. Wear the bow on one side of the low bun.',
    ],
    "d1_bow_tie": [
        'Cut the ivory cotton ribbon, 25 mm wide: one piece 22 cm long for the loops, one 16 cm long for the tails, and one 6 cm long for the knot. Seal the ends of the 22 cm and 6 cm pieces with a drop of fray stop. Let it dry.',
        'Make the loops: lap the ends of the 22 cm piece 1 cm to make a ring. Flatten the ring with the lap at the centre back. Sew two rows of running stitches across the centre and pull them tight. The bow is now about 10 cm wide.',
        'Fold the 16 cm piece at its middle into an upside-down V. Put the fold under the centre of the loops. Tack it to the loops with 3 stitches. Cut each tail end on the diagonal. Seal the tail ends with a drop of fray stop. Each tail is about 7 cm long.',
        'Do not use a clip: it is a small hard part at this size. Put the hair tie across the back of the bow, under the tails. Wrap the 6 cm piece round the centre and the tie as the knot. Pull it snug. Cut the end to leave a 1 cm lap at the back. Slip-stitch the lap.',
        'Print the flower drawing hair_flowers_d1_transfer_1to1.pdf at 100 %. Check the 10 mm scale bar. Trace the ceibo on the red felted wool or stiffened cotton. Trace the dahlia on the pink.',
        'Embroider each flower in a frame with the threads and stitches on the drawing. Then cut each flower on its outer line, in one layer. The ceibo is about 39 x 23 mm. The dahlia is about 32 mm across.',
        'Sew the dahlia over the knot. Sew the ceibo above the dahlia, with its tip pointing up and out. Sew each flower on with 8 small stitches through the knot or the loop: 4 round its centre, and 4 near its outer edge so no petal can catch or pull. Do not sew through the hair tie.',
        'Put the tie round the low bun, with the bow on one side.',
    ],
    "applique": [
        'Iron fusible web (cotton-compatible) to the back of the flag fabrics.',
        'Trace the flag template. Cut the outer shape and the cut-outs with small sharp scissors or a craft cutter.',
        'Join the skirt quarters first. Mark the cord line on the skirt with the placement table for the size.',
        'Couch the brown cord on the cord line. Stitch it down along its full length.',
        'Fuse the flags 2.5 cm apart below the cord. Edge each flag and each cut-out with a 1.5 mm satin stitch or a blanket stitch.',
    ],
    "d1_band": [
        'Embroider the curved ivory band quarters before you cut them. Use the curved transfer for the size.',
    ],
    "d2_gorset": [
        'Embroider the fronts before you cut them. Use a frame, tear-away stabiliser below and water-soluble topping above.',
    ],
    "d2_skirt": [
        'Check the stripe direction: the stripes run from the waist to the hem.',
        'Stitch the guarda pampa band on each panel before you join the panels. Use waste canvas or the machine file. Start the repeat at the same stripe on both panels.',
    ],
    "d3_huipil": [
        'Embroider the front and the back fields on the uncut velvet in a large frame. Use tear-away stabiliser below and water-soluble topping above.',
    ],
    "d3_huipil_trim": [
        'Stitch the green sawtooth ribbon round the neck and along the hem.',
    ],
    "d3_skirt": [
        'Embroider the floral band across the joined gores, 3 cm above the holán line. Use a frame and topping on the velvet.',
    ],
    "d3_starch": [
        'Starch the holán lightly before a parade (Tehuana practice for the lace olán).',
    ],
    "d4_collar": [
        'Randa lace: do not cut the lace mesh. Ask the randera for a collar with a finished neck edge.',
    ],
    "d4_gorset": [
        'Embroider the side fronts before you cut them. Use a frame, tear-away stabiliser below and water-soluble topping above.',
    ],
    "d4_gorset_trim": [
        "Work the trim on each centre-front piece before you sew the princess seams.",
        "Put the inner points of the 12 mm teal sawtooth ribbon on the trim line, 0.9 cm from the centre-front seam line. Run the ribbon from the neck cut edge to the waist cut edge, so the seams catch its ends. Stitch it down its centre.",
        "Couch the rosa cord on each front separately. Row 1 is at the neck. On the front that is on your left in the front view (the wearer's right front), the cord touches the button marks of rows 1, 3 and 5. On the other front, it touches the button marks of rows 2 and 4. Between two rows, the cord meets the centre-front seam line halfway between them, as the front view shows. Start the cord under the row-1 mark and stop it under the row-5 mark. Take each cord end at the seam line 0.5 cm into the seam allowance, so the edge seam catches it. The cord never crosses the opening. Stitch the cord down along its full length.",
        "Sew the 11 mm covered buttons flat on the button marks, 2.7 cm from the seam line, over the cord corners and ends. Sew each through its shank with 6 to 8 passes of doubled thread and fasten off on the wrong side.",
    ],
    "d4_gorset_trim_dots": [
        "Work the trim on each centre-front piece before you sew the princess seams.",
        "Put the inner points of the 12 mm teal sawtooth ribbon on the trim line, 0.9 cm from the centre-front seam line. Run the ribbon from the neck cut edge to the waist cut edge, so the seams catch its ends. Stitch it down its centre.",
        "Couch the rosa cord on each front separately. Row 1 is at the neck. On the front that is on your left in the front view (the wearer's right front), the cord touches the dot marks of rows 1, 3 and 5. On the other front, it touches the dot marks of rows 2 and 4. Between two rows, the cord meets the centre-front seam line halfway between them, as the front view shows. Start the cord under the row-1 mark and stop it under the row-5 mark. Take each cord end at the seam line 0.5 cm into the seam allowance, so the edge seam catches it. The cord never crosses the opening. Stitch the cord down along its full length.",
        "Baste the centre-front piece onto tear-away stabiliser held in a frame. Do not frame the velvet. Embroider a padded dot 11 mm across on each dot mark, 2.7 cm from the seam line, over the cord corners and ends. Use rosa with 3 strands and water-soluble topping. Outline the dot in split stitch. Fill it with seed stitches as padding. Cover it with satin stitch in two halves that meet on a centre line, so no stitch is longer than 6 mm.",
    ],
}

# Design step groups that hold small hard parts: below sizes.HARD_PARTS_MIN_HEIGHT the second group replaces the first.
HARD_PARTS_GROUPS = {"d4_gorset_trim": "d4_gorset_trim_dots", "d1_bow": "d1_bow_tie"}


def group_for(grp, sz):
    """The design step group to use at this size (embroidery instead of small hard parts below 122 cm)."""
    from .sizes import hard_parts_ok
    return grp if hard_parts_ok(sz) else HARD_PARTS_GROUPS.get(grp, grp)

STEP_TITLES = {"prep": "Before you cut", "embroidery_transfer": "Embroidery: transfer, threads, stitches",
               "wianek": "Wianek and hair flowers", "d1_bow": "Hair bow (D1)", "d1_bow_tie": "Hair bow (D1)", "applique": "Appliqué flags", "d1_band": "Curved band (D1)",
               "d2_gorset": "Gorset embroidery (D2)", "d2_skirt": "Wełniak stripes and band (D2)",
               "d3_huipil": "Huipil embroidery (D3)", "d3_huipil_trim": "Huipil trim (D3)", "d3_skirt": "Enagua band (D3)",
               "d3_starch": "Holán (D3)", "d4_collar": "Randa collar (D4)", "d4_gorset": "Gorset embroidery (D4)",
               "d4_gorset_trim": "Gorset trim (D4)", "d4_gorset_trim_dots": "Gorset trim (D4)"}


# --------------------------------------------------------------------------- fabric specs
# fabric keyword -> (weight g/m², width cm, needle, stitch length mm, press, how sure)
FABRIC_SPECS = [
    ("cotton lawn / batiste", "70-90", "140-150", "70/10 microtex", "2.0", "cotton setting, steam", "recalled"),
    ("cotton voile (petticoat)", "60-80", "140-150", "70/10 microtex", "2.0", "cotton setting, steam", "recalled"),
    ("linen (blouse)", "140-160", "140-150", "80/12 universal", "2.5", "linen setting, steam, damp cloth", "recalled"),
    ("linen / cotton-linen (skirt)", "180-220", "140-150", "80/12 universal", "2.5", "linen setting, steam", "recalled"),
    ("cotton velvet / velveteen", "250-320", "140", "80/12 or 90/14 universal, walking foot", "3.0", "from the wrong side on a needle board or towel; never on the pile", "recalled"),
    ("cotton sateen (D4 peplum tabs)", "120-160", "140-150", "80/12 microtex", "2.5", "cotton setting, from the wrong side (the face shines)", "recalled"),
    ("wool challis", "140-170", "140-150", "80/12 universal", "2.5", "wool setting, press cloth, steam", "recalled"),
    ("cotton poplin (flags)", "110-130", "110-150", "80/12 universal", "satin 1.5 mm wide", "cotton setting", "recalled"),
]
THREAD_SPEC = ("Sewing thread: mercerised cotton 50 wt in each fabric colour (organic-fibre rule). Embroidery: DMC mouliné 6-strand "
               "cotton (8 m skeins), DMC perlé no. 8 for chain stitch. Topstitching: same as sewing thread, stitch 3.0 mm.")

SEAM_FINISH = [
    ("Blouse", "French seams on shoulders and side/sleeve; armhole overlocked or bias-bound; neckline bias-bound 0.8 cm; hem 1 + 1 cm"),
    ("Gorset", "Fully lined (bagged), seams pressed open and clipped; no raw edges"),
    ("Huipil", "Fully lined; side seams pressed open; neck faced by the lining; sawtooth ribbon on neck and hem"),
    ("Circle skirt", "Seams overlocked; waist stay-stitched; hem rolled 0.5 + 0.5 cm or 1 cm bias facing"),
    ("Gathered wool skirt", "Seams pressed open and pinked or overlocked; 4 cm hem, hand catch-stitch"),
    ("Gored velvet skirt + holán", "Gores overlocked; holán joined with French seams; holán seam overlocked, pressed up"),
    ("Petticoat", "French seams; lace topstitched to the hem; elastic casing 3 cm"),
]

FITTING = [
    ("Blouse neck", "Lies flat without gaping; 1 finger fits under the binding at the front"),
    ("Blouse shoulder point", "Sits on the shoulder bone; the puff sleeve starts there"),
    ("Gorset strap", "Ends at least 2 cm inside the blouse shoulder point so the puff shows"),
    ("Gorset fronts", "The CF edges meet without strain; 1 finger of ease at the chest over the blouse"),
    ("Armholes", "1.5-2 cm below the armpit; she can lift both arms to shoulder height"),
    ("Waistline", "Gorset and waistband at the natural waist; the blouse stays tucked when she raises her arms"),
    ("Huipil", "Goes over the head without force; the hem reaches 1 cm below the waistband"),
    ("Skirt length", "Hem at mid-calf with her parade shoes on; at least 15 cm clearance to the floor"),
    ("Petticoat", "Lace shows 2 cm (D1, D2, D4) or is hidden (D3)"),
    ("Growth", "1.5 cm side-seam allowance on blouse and gorset can be let out; the 4 cm wool hem can be let down"),
]

ADJUST = [
    "Bodice length: lengthen or shorten blouse, gorset and huipil halfway between armhole and waist. Change all pieces by the same amount.",
    "Chest: add or take a quarter of the change at each side seam (blouse, huipil) or split it over side and princess seams (gorset).",
    "Skirt length: change the hem only. For the circle skirt keep the waist radius and change the outer radius.",
    "Waist: recalculate the circle-skirt waist radius as (waist + 0.5 cm) / 2π for a full circle cut in four quarters.",
]

EMBROIDERY_TECH = [
    ("Frame", "Hoop 15-20 cm for linen and lawn. Velvet: slate or scroll frame, never a hoop (the hoop crushes the pile)."),
    ("Needles", "Crewel no. 7-9 for mouliné; chenille no. 22 for perlé; tapestry no. 24 for waste-canvas cross stitch."),
    ("Stabiliser", "Lawn and linen: light tear-away below. Velvet: tear-away below and water-soluble topping above, so the stitches stay on top of the pile."),
    ("Strands", "Satin and long-and-short: 2 strands (cotton, linen), 3 strands (velvet). Stem: 3 strands. Chain: perlé no. 8 or 3 strands. Cross stitch: 2 strands."),
    ("Stitch length", "Satin 8 mm or shorter; split longer areas into staggered rows (the stitch art shows where)."),
    ("Direction", "Łowicz flowers: stitches point to the flower centre. Leaves: herringbone from the vein. Tehuana flowers: rows of chain stitch follow the petal outline inwards."),
    ("Finishing", "Press face down on a towel. Velvet: steam from the back, do not press."),
]


def skeins(area_mm2: float, stitch: str, fabric: str) -> float:
    """Estimated DMC 8 m skeins for an area (inferred model, not measured).

    Satin at 0.38 mm spacing uses about 2 x 1/0.38 = 5.3 mm of strand per mm² (front +
    back). A skein gives 8 m x 6 strands; with 2 strands per needle that is 24 m of
    working thread (16 m with 3 strands). 30 % is added for travel, ends and waste."""
    strands = 3 if ("velvet" in fabric and stitch in ("satin", "longshort", "chain", "stem")) else 2
    per_mm2 = {"satin": 5.3, "longshort": 4.8, "chain": 4.2, "stem": 3.0, "cross": 4.4}.get(stitch, 5.0)
    working_m = 8.0 * 6 / strands
    need_m = area_mm2 * per_mm2 / 1000.0 * strands / strands
    return need_m * 1.3 / working_m


def motif_areas(m) -> dict:
    """Visible stitched area per (thread, stitch) in mm² (fills minus what covers them;
    lines as length x width; knots as 2 mm² each)."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    out = {}
    covered = None
    for e in reversed(m.elements):
        if e.kind == "fill" and len(e.pts) >= 3:
            p = Polygon(e.pts)
            p = p if p.is_valid else p.buffer(0)
            vis = p if covered is None else p.difference(covered)
            covered = p if covered is None else unary_union([covered, p])
            a = vis.area
        elif e.kind == "line":
            a = LineString(e.pts).length * max(e.width, 0.8)
        else:
            a = 2.0 * len(e.pts)
        k = (e.thread, e.stitch)
        out[k] = out.get(k, 0.0) + a
    return out

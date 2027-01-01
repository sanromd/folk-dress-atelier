"""The four dress designs: concept, palette, garments, fabrics, embroidery, notions.

Each design is plain data plus a `pieces(size)` function, so new designs can be
added by copying one entry (see .claude/skills/new-dress-design).
"""
from __future__ import annotations

from . import garments as g
from . import compositions as K
from . import charts as C
from .sizes import Size
from .strings import T

PALETTE = {
    # name: (hex, note)
    "cochineal": ("#a4161a", "Mexican cochineal red"),
    "emerald": ("#1e7b4a", "Łowicz 1930s green / Mexican jade"),
    "grass": ("#4c9a2a", "Łowicz pasiak light green"),
    "ivory": ("#f2ead8", "warm ivory instead of optical white (kinder to olive skin)"),
    "celeste": ("#6fa8dc", "Argentine celeste, one step deeper than the flag tone"),
    "marigold": ("#f2961e", "cempasúchil / Łowicz orange"),
    "saffron": ("#e9a23b", "skirt base of D4"),
    "rosa": ("#c8186f", "rosa mexicano"),
    "garnet": ("#5a1022", "Tehuana-style velvet ground"),
    "black": ("#161616", "Łowicz gorset velvet"),
    "cobalt": ("#22408f", "Kraków-style gorset velvet / talavera blue"),
    "teal": ("#13706e", "Kraków sawtooth ribbon"),
    "pampa_brown": ("#3b2416", "guarda pampa ground"),
    "cream": ("#e8dcc4", "undyed wool (guarda pampa figures)"),
}

# Łowicz-style stripe sequence for D2 (widths in mm, repeat ~ 62 mm). Original sequence:
# green-dominant ground of the 1930s Łowicz pasiak with Argentine celeste and white stripes.
D2_STRIPES = [("emerald", 14), ("black", 2), ("grass", 8), ("celeste", 5), ("ivory", 2), ("celeste", 5),
              ("grass", 8), ("black", 2), ("marigold", 4), ("teal", 6), ("marigold", 2), ("black", 2), ("emerald", 2)]


D4_TRIM_PER_SIDE = 5      # decorative buttons or dots on each side of the gorset front opening
D4_TRIM_FROM_CF = 2.7     # cm from the centre-front edge to the centre of each button or dot
D4_TRIM_MM = 11           # mm, diameter of the covered buttons and of the padded dots
# D4 gorset trim notion for every size (booklet); designs.notions() gives the one for a size
STABILISER_NOTION = "Water-soluble stabiliser (transfer and topping on velvet) and light tear-away stabiliser"
D4_TRIM_NOTION = (f"{2 * D4_TRIM_PER_SIDE} fabric-covered buttons {D4_TRIM_MM} mm, decorative, sewn flat (122 cm and up); "
                  f"below 122 cm, rosa embroidery cotton for {2 * D4_TRIM_PER_SIDE} padded satin-stitch dots {D4_TRIM_MM} mm "
                  "instead (no small hard parts)")

# D1 hair bow notion for every size (booklet); designs.notions() gives the one for a size
D1_HAIR_NOTION = ("Hair clip, single-prong alligator clip 6 cm; the knot covers its top arm (122 cm and up); below 122 cm an elastic "
                  "hair tie covered in cotton, with no metal join, instead (no small hard parts)")

DESIGNS = {
    "D1": dict(
        id="D1", slug="d1-dos-chinas", title="Dos Chinas", countries=["Argentina", "Mexico"],
        tagline="The Argentine 'china' and the china poblana share a name, a white blouse, a full skirt and a lace-edged petticoat.",
        story=("Two nineteenth-century figures carry the same word: the china poblana of central Mexico and the "
               "'china' or paisana, companion of the Argentine gaucho. Both wear a white blouse, a full skirt over a "
               "white petticoat whose lace shows at the hem, and a shawl. This dress keeps that shared skeleton. "
               "From Mexico come the two-colour skirt (cochineal red over green), the bead-band embroidery of the "
               "poblana blouse (charted here as counted stitches) and the rebozo, adapted here as a sash; from Argentina come the ceibo flower "
               "in the skirt band, the randa-style lace at the sleeves and the celeste-and-white of the rebozo sash, "
               "a nod to the blue-and-white rebozos of Santa María del Río and to the Argentine flag at the same time."),
        palette=["cochineal", "emerald", "ivory", "celeste", "marigold", "rosa"],
        garments=[
            ("Blouse", "Ivory cotton lawn, short puff sleeves, round neck, back buttons. Poblana bead band (counted cross stitch, 2.5 cm high) straight across the front yoke 2 cm below the neck, and on the 3.2 cm sleeve bands. Narrow cotton or randa lace under the sleeve bands."),
            ("Circle skirt", "Full circle in mid-weight cotton-linen: upper 55 % cochineal red, lower 45 % emerald. The join is covered by a curved 5 cm ivory linen band (four quarters cut on the curve) embroidered with ceibo, dahlia and cempasúchil."),
            ("Petticoat", "White cotton voile, two tiers, 3 cm cotton lace showing 2 cm below the skirt."),
            ("Rebozo sash", "Celeste-and-ivory striped cotton, 25 cm wide, cut length from the chart; knotted fringe (rapacejo) 6 cm pulled from each end inside the length. Folded to about 7 cm, worn through thread loops at the side seams and tied at the back, knot not tacked. Each free end is at most 35 cm with the fringe, untied, and, tied, stops 2 cm above the ivory skirt band."),
            ("Hair", "Ivory ribbon bow with one fabric ceibo flower and one dahlia, on a hair clip from 122 cm (the knot covers its top arm) and on a covered elastic hair tie below 122 cm (no small hard parts)."),
        ],
        fabrics=[("Cotton lawn, ivory", "blouse"), ("Cotton-linen 55/45 or linen, cochineal red, 180-220 g/m²", "skirt top band"),
                 ("Cotton-linen, emerald", "skirt lower band"), ("Linen tape or strip, ivory, 5 cm", "embroidered band"),
                 ("Cotton voile, white", "petticoat"), ("Cotton, celeste/ivory stripe (or hand-dyed)", "rebozo sash")],
        notions=["{blouse_buttons} shell or wooden buttons 10 mm (blouse)", "1 button 15 mm (waistband)", "20 mm elastic (petticoat), natural rubber core",
                 "Cotton lace 3 cm x hem length (petticoat)", "Cotton or randa lace 1.5 cm x 2 band lengths (sleeves)",
                 "DMC mouliné cotton per thread key", "Waste canvas 14-count for the counted band", "Ivory cotton ribbon 25 mm, 50 cm (hair bow)", "Felted wool or stiffened cotton, red and pink, 15 x 15 cm each (hair flowers; fits a 10 cm frame)", "Fray stop liquid, clear (bow ribbon ends)", D1_HAIR_NOTION],
        embroidery=["d1_skirt_band", "poblana_band", "randa_collar_chart"],
        machine=["poblana_band"],
        renders=dict(skirt="circle_two_band", top="blouse", gorset=None),
    ),
    "D2": dict(
        id="D2", slug="d2-pampa-i-lowicz", title="Pampa i Łowicz", countries=["Argentina", "Poland"],
        tagline="A Łowicz striped wełniak meets the guarda pampa of the Argentine poncho.",
        story=("The striped woollen skirt of Łowicz (pasiak) changed colour over time: red until about 1914, orange "
               "until the late 1920s, then green, blue and violet once aniline dyes arrived (State Ethnographic Museum, "
               "Warsaw). This design takes the green-dominant 1930s ground and threads Argentine celeste and white "
               "through the stripe sequence. Where a Łowicz skirt has an embroidered ribbon at the hem, this one has the "
               "guarda pampa: the stepped crosses of the Pampean poncho, cream on dark brown between thin red lines. "
               "The black velvet gorset and the blouse sleeves carry Łowicz flat shaded flowers — roses and cornflowers — "
               "with the ceibo of Argentina among them."),
        palette=["emerald", "grass", "celeste", "ivory", "marigold", "black", "pampa_brown", "cream"],
        garments=[
            ("Blouse", "Ivory linen, three-quarter puff sleeves gathered into a band with a cotton lace frill; Łowicz-style sprays on the upper sleeves."),
            ("Gorset", "Black cotton velvet, princess seams, narrow straps so the puff sleeves show, scooped neck, edge-to-edge front with hidden hooks; Łowicz rose, ceibo and cornflower sprays on both fronts."),
            ("Wełniak skirt", "Striped wool challis or fine wool flannel (stripe sequence in the booklet), gathered 2.2:1 into a black velvet waistband; guarda pampa band 4.7 cm above the hem."),
            ("Petticoat", "White cotton voile, two tiers, lace hem (adds swing for parades)."),
            ("Wianek", "Headband with fabric poppy, cornflower, ceibo and Łowicz rose; ribbons in celeste, ivory, emerald and orange, 35 cm long."),
        ],
        fabrics=[("Linen, ivory, 140-160 g/m²", "blouse"), ("Cotton velvet / velveteen, black", "gorset"),
                 ("Wool challis or fine wool flannel, woven or printed stripes", "skirt"), ("Cotton voile, white", "petticoat"),
                 ("Cotton lawn, black", "gorset lining")],
        notions=["{blouse_buttons} buttons 10 mm (blouse)", "{hooks} pairs hooks and eyes (gorset)", "1 button 15 mm (waistband)", "20 mm elastic (petticoat)",
                 "Cotton lace frill 4 cm x 2 cuff lengths", "Satin or grosgrain ribbons 15 mm (cotton or silk), 4 colours x 35 cm", "Covered headband 15 mm",
                 "DMC mouliné cotton per thread key; waste canvas 14-count", STABILISER_NOTION],
        embroidery=["d2_sleeve_spray", "d2_gorset_spray", "guarda_pampa"],
        machine=["guarda_pampa"],
        renders=dict(skirt="gathered_striped", top="blouse34", gorset="lowicz"),
    ),
    "D3": dict(
        id="D3", slug="d3-wianek-tehuano", title="Wianek Tehuano", countries=["Poland", "Mexico"],
        tagline="A Tehuana huipil and enagua with Polish flowers, finished with a Kraków eyelet holán and a ribboned wianek.",
        story=("The gala dress of the Isthmus of Tehuantepec is a short huipil and an enagua of velvet, densely "
               "embroidered with flowers and finished at the hem with a starched lace olán. Kraków has its own white "
               "openwork (eyelet) embroidery and the wianek, a wreath of flowers with long ribbons. Here the huipil "
               "field mixes Tehuana cabbage roses with the poppy and the cornflower of Polish meadows; the white holán "
               "is cut with Kraków-style eyelet scallops; the head carries a wianek whose ribbons fly in a parade. "
               "Garnet velvet, magenta and marigold suit olive skin and brown hair."),
        palette=["garnet", "rosa", "marigold", "emerald", "celeste", "ivory"],
        garments=[
            ("Huipil", "Garnet cotton velvet, short and boxy (rectangular construction, fold at the shoulders), square neck large enough to pass over the head, lined in cotton voile; front and back fields of Tehuana roses with poppies and cornflowers in chain stitch; neck and hem edged with a green sawtooth ribbon (Kraków ząbki)."),
            ("Enagua", "Six-gore A-line skirt in garnet cotton velvet or cotton sateen, floral band above the holán."),
            ("Holán", "White cotton batiste, depth 30 % of skirt length, gathered 2.5:1, lower edge in Kraków eyelet scallops (or ready-made cotton broderie anglaise)."),
            ("Petticoat", "White cotton voile, one tier is enough under the holán."),
            ("Wianek", "Wreath of fabric Tehuana rose, poppies and cornflowers with ribbons 35 cm in rosa, marigold, emerald, celeste, red."),
        ],
        fabrics=[("Cotton velvet, garnet", "huipil and enagua"), ("Cotton lawn, garnet", "skirt placket (velvet is too thick)"), ("Cotton voile, ivory", "huipil lining"),
                 ("Cotton batiste, white", "holán"), ("Cotton voile, white", "petticoat")],
        notions=["Sawtooth (ric-rac or folded-point) ribbon 12 mm, green, 2 x neck + 2 x hem length", "1 button 15 mm (waistband)",
                 "Ready-made cotton broderie anglaise 8-10 cm (if the eyelet edge is not embroidered)", "Ribbons 15 mm x 5 colours x 35 cm",
                 "DMC perlé no. 5 or mouliné cotton for chain stitch (or machine chain)", STABILISER_NOTION,
                 "Headband 15 mm and green cotton bias to cover it (wianek)"],
        embroidery=["d3_huipil_field", "d3_skirt_band", "d3_holan_edge"],
        machine=[],
        renders=dict(skirt="gored_holan", top="huipil", gorset=None),
    ),
    "D4": dict(
        id="D4", slug="d4-tres-patrias", title="Tres Patrias · Trzy Ojczyzny", countries=["Argentina", "Poland", "Mexico"],
        tagline="A Kraków gorset with three nations' flowers, a randa collar, and a twirling skirt bordered with papel picado and wycinanki.",
        story=("The gorset follows the cut of a Kraków bodice from Przewóz (Ethnographic Museum in Kraków, bought in "
               "1933): sleeveless, edge-to-edge front, sawtooth ribbons beside the opening, covered buttons and a "
               "peplum of folded tabs; here padded embroidered dots replace the buttons below 122 cm. On cobalt velvet it carries the flowers of all three homelands: poppy and "
               "cornflower (Poland), dahlia and cempasúchil (Mexico), ceibo (Argentina). The blouse collar is a "
               "randa-style lace from Tucumán. The saffron circle skirt — the best twirl of the four — is bordered "
               "with appliqué flags that are at once Mexican papel picado and Polish wycinanki paper cuts."),
        palette=["cobalt", "saffron", "ivory", "teal", "rosa", "emerald", "cochineal", "celeste"],
        garments=[
            ("Blouse", "Ivory cotton batiste, short puff sleeves, flat collar in randa lace (commissioned) or batiste edged with lace."),
            ("Gorset", "Cobalt cotton velvet, Kraków cut: princess seams, narrow straps, edge-to-edge front with hidden hooks and stitched-down decorative lacing, teal sawtooth ribbon beside the opening, covered buttons (padded satin-stitch dots below 122 cm), peplum of folded cobalt cotton-sateen tabs bound in rosa; three-nation flower spray on each side-front panel."),
            ("Circle skirt", "Full circle in saffron linen or cotton-linen; appliqué border of cut-work flags (papel picado x wycinanki: 32 at size 110, 36 at 122, 44 at 152) in emerald, rosa, cobalt and orange hanging from a brown cord, 6 cm above the hem."),
            ("Petticoat", "White cotton voile, two tiers, lace hem."),
            ("Wianek", "Wreath with poppy, cornflower, dahlia, cempasúchil and ceibo; ribbons in three pairs of flag colours: white-red, green-white-red, celeste-white."),
        ],
        fabrics=[("Cotton batiste, ivory", "blouse"), ("Cotton velvet / velveteen, cobalt", "gorset"), ("Cotton sateen, cobalt (same cobalt as the gorset)", "peplum tabs"),
                 ("Cotton lawn, ivory", "gorset lining"),
                 ("Linen or cotton-linen, saffron", "skirt"), ("Cotton poplin in 4 colours (fat quarters)", "appliqué flags"),
                 ("Cotton voile, white", "petticoat")],
        notions=["Randa lace collar (commission) or 2 cm cotton lace", "{blouse_buttons} buttons 10 mm (blouse)",
                 "{hooks} pairs hooks and eyes (gorset)",
                 "Teal sawtooth ribbon 12 mm, 2 x front length", D4_TRIM_NOTION,
                 "Narrow rosa cotton cord, {lacing_cm} cm, stitched down in a zigzag (decorative lacing)",
                 "Narrow rosa cotton bias binding (finished 3-5 mm), {tab_bias_m} m (peplum tabs)",
                 "Narrow brown cotton cord, {flag_cord_m} m (flag border)", "Fusible web (cotton-compatible) for appliqué",
                 "DMC mouliné cotton per thread key", STABILISER_NOTION,
                 "Headband 15 mm and green cotton bias to cover it (wianek)",
                 "Ribbons 15 mm, 6 colours x 35 cm", "1 button 15 mm (waistband)", "20 mm elastic (petticoat)"],
        embroidery=["d4_gorset_spray", "cutwork_flags", "randa_collar_chart"],
        machine=[],
        renders=dict(skirt="circle_cutwork", top="blouse", gorset="krakow"),
    ),
}


_INTERFACING_USE = {"D1": "sew-in interfacing: waistband, blouse button stand",
                    "D2": "sew-in interfacing: waistband, blouse button stand, gorset fronts",
                    "D3": "sew-in interfacing: waistband",
                    "D4": "sew-in interfacing: waistband, blouse button stand, gorset fronts"}
for _k, _u in _INTERFACING_USE.items():
    DESIGNS[_k]["fabrics"].append(("Silk organza or cotton organdy, white", _u))


def pieces(design_id: str, sz: Size):
    """The pieces of an example design for one size, drafted from its spec (dressgen/specs/<id>.json)."""
    return draft(design_id, sz).pieces


def draft(design_id: str, sz: Size):
    """The drafted outfit (components.Ctx) of an example design."""
    from . import spec as SP
    return SP.draft(SP.load(design_id), sz)


def trim_kind(sz) -> str:
    """D4 gorset trim: covered buttons ("button") from 122 cm, padded satin-stitch dots ("dot") below."""
    from .sizes import hard_parts_ok
    return "button" if hard_parts_ok(sz) else "dot"


D4_TRIM_CLEAR = 1.2       # cm from the gorset neck edge, or from the blouse collar edge over it, to the first row;
                          # and from the waist seam line, at the trim, to the last row (the presser foot clears the trim)


def _y_at(pts, x):
    """y of the polyline `pts` where it crosses the vertical line at `x` (the deepest crossing)."""
    ys = [y0 + (x - x0) / (x1 - x0) * (y1 - y0) for (x0, y0), (x1, y1) in zip(pts, pts[1:])
          if x1 != x0 and min(x0, x1) <= x <= max(x0, x1)]
    return max(ys)


def trim_rows(P):
    """Levels (cm, y) of the D4 trim rows on the gorset front (`P`: drafted pieces by code). The first row is 1.2 cm
    below the gorset neck edge and 1.2 cm below the edge of the blouse collar that lies over it (the blouse and the
    gorset share body coordinates: x from CF, y down from the neck-point level); the last row is 1.2 cm above the
    waist seam line, measured at the trim (the waist rises from CF to the princess seam)."""
    cf = P["D4-G-1"].edge("cf").pts
    top = cf[-1][1]
    if "D4-A-6" in P:
        r = D4_TRIM_MM / 20.0
        lo, hi = D4_TRIM_FROM_CF - r, D4_TRIM_FROM_CF + r
        out = P["D4-A-6"].edge("outer").pts
        for (x0, y0), (x1, y1) in zip(out, out[1:]):
            for t in [i / 20 for i in range(21)]:
                x, y = x0 + t * (x1 - x0), y0 + t * (y1 - y0)
                if lo <= x <= hi:
                    top = max(top, y)
    first = top + D4_TRIM_CLEAR
    last = _y_at(P["D4-G-1"].edge("waist").pts, D4_TRIM_FROM_CF) - D4_TRIM_CLEAR
    n = D4_TRIM_PER_SIDE
    return [first + i * (last - first) / (n - 1) for i in range(n)]


def d4_cord_points(xt, ys):
    """The D4 lacing cord as worn: one zigzag from row to row, its corners on the trim of alternate sides (x = -xt,
    +xt). It is couched on each front separately and stops at the CF edge, so the two halves meet when the gorset is
    hooked and the cord never closes the opening."""
    return [(-xt if i % 2 == 0 else xt, y) for i, y in enumerate(ys)]


def _notion_values(design_id, sz, pieces=None):
    """Counts and lengths of the notions of an example design at one size (cm or m, rounded up)."""
    import math
    P = {p.code: p for p in (pieces if pieces is not None else draft(design_id, sz).pieces)}

    def marks(code, kind):
        return sum(1 for m in P[code].marks if m[0] == kind) if code in P else 0
    v = dict(blouse_buttons=marks(f"{design_id}-A-2", "buttonhole"), hooks=marks(f"{design_id}-G-1", "hook"))
    if design_id == "D4":
        ys = trim_rows(P)
        pts = d4_cord_points(D4_TRIM_FROM_CF, ys)
        zig = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        # cut in one run per front and row: 2 (len(ys) - 1) ends go 0.5 cm into the CF seam allowance, the two ends
        # under the first and last button or dot 1 cm; + 2 cm, to the next 5 cm
        v["lacing_cm"] = int(math.ceil((zig + (len(ys) - 1) + 4.0) / 5.0) * 5)
        tab = P["D4-G-5"]
        s = math.dist(tab.edge("top").pts[0], tab.edge("top").pts[-1])     # side of the tab square
        # each tab: its two folded edges (s / sqrt 2 each) plus 1 cm, + 10 %
        v["tab_bias_m"] = math.ceil(tab.cut_rec.n * (math.sqrt(2) * s + 1.0) * 1.1 / 10.0) / 10.0
        r_out = max(math.hypot(x, y) for x, y in P["D4-B-1"].edge("hem").pts)
        # cord line 0.5 cm above the 7 cm flags, whose lower points are 6 cm above the hem; + 10 cm for the join
        v["flag_cord_m"] = math.ceil((2 * math.pi * (r_out - 13.5) + 10.0) / 10.0) / 10.0
    return v


def notions(design_id: str, sz: Size = None, pieces=None):
    """The notions of an example design. With a size: its counts and lengths (`pieces`, the drafted pieces of that
    size, saves a draft). Without a size: the range over the booklet sizes 110 to 152 cm."""
    from .sizes import SIZES
    if sz is None:
        lo, hi = _notion_values(design_id, SIZES["110"]), _notion_values(design_id, SIZES["152"])
        vals = {k: (f"{lo[k]:g}" if lo[k] == hi[k] else f"{lo[k]:g}-{hi[k]:g}") for k in lo}
    else:
        vals = {k: f"{x:g}" for k, x in _notion_values(design_id, sz, pieces).items()}
    out = []
    for n in DESIGNS[design_id]["notions"]:
        if n is D1_HAIR_NOTION and sz is not None:
            from .sizes import hard_parts_ok
            n = ("Hair clip, single-prong alligator clip 6 cm; the knot covers its top arm" if hard_parts_ok(sz) else
                 "Elastic hair tie covered in cotton, with no metal join (no clip: no small hard parts)")
        if n is D4_TRIM_NOTION and sz is not None:
            n = (f"{2 * D4_TRIM_PER_SIDE} fabric-covered buttons {D4_TRIM_MM} mm (decorative, sewn flat)"
                 if trim_kind(sz) == "button" else
                 f"Rosa embroidery cotton for {2 * D4_TRIM_PER_SIDE} padded satin-stitch dots {D4_TRIM_MM} mm (decorative)")
        out.append(n.format(**vals) if "{" in n else n)
    return out


def _mark_trim(design_id, sz, out):
    """D4: mark the centres of the decorative buttons or dots on the gorset front (left front as drafted)."""
    if design_id != "D4":
        return
    fr = next((p for p in out if p.code == "D4-G-1"), None)
    if fr is None:
        return
    # the trim line (inner points of the sawtooth ribbon) runs from the neck seam line to the waist seam line, as the
    # ribbon does: its ends go into both seam allowances
    x = 0.9
    fr.lines.insert(0, ("place", [(x, _y_at(fr.edge("neck").pts, x)), (x, _y_at(fr.edge("waist").pts, x))]))
    fr.labels.append((T("label.trim_line"), (2.2, fr.edge("cf").pts[-1][1] + 4), 0.3))
    k = trim_kind(sz)
    for y in trim_rows({p.code: p for p in out}):
        at = (D4_TRIM_FROM_CF, y)
        fr.marks.append((k, at) if k == "button" else (k, at, D4_TRIM_MM / 10.0))   # a dot carries its diameter (cm)


def _mark_placements(design_id, sz, out):
    """Draw each embroidery placement on its pattern piece (outline + label), and the D4 trim marks."""
    from .placement import placements
    _mark_trim(design_id, sz, out)
    P = {p.code: p for p in out}
    for pl in placements(design_id, sz.code, out, sz):
        pc = P[pl.piece]
        for g in getattr(pl.geom, "geoms", [pl.geom]):
            if g.geom_type != "Polygon" or g.is_empty:
                continue
            g = g.simplify(0.08)
            pc.lines.append(("place", [tuple(map(float, c)) for c in g.exterior.coords]))
        c = pl.geom.representative_point()
        txt = T("label.embroidery_scaled", key=pl.key, scale=pl.scale) if pl.scale != 1.0 else T("label.embroidery", key=pl.key)
        pc.labels.append((txt,
                          (float(c.x), float(pl.geom.bounds[3]) + 0.8), 0.3))


def embroidery_assets(design_id: str):
    """Return [(key, kind, object)] where kind is 'motif', 'chart' or 'cutwork'."""
    d = DESIGNS[design_id]
    out = []
    for k in d["embroidery"]:
        if k == "guarda_pampa":
            out.append((k, "chart", C.guarda_pampa(6)))
        elif k == "poblana_band":
            out.append((k, "chart", C.poblana_band(8)))
        elif k == "randa_collar_chart":
            out.append((k, "chart", C.randa_collar_chart()))
        elif k == "cutwork_flags":
            out.append((k, "cutwork", None))
        else:
            out.append((k, "motif", getattr(K, k)()))
    key = "hair_flowers_d1" if design_id == "D1" else f"wianek_{design_id.lower()}"   # D1 wears a bow, not a wianek
    out.append((key, "motif", K.wianek_flowers(design_id.lower())))
    return out

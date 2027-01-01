"""Render prompts written from a spec (atelier-studio plan 10.4, E2 task 3; docs/render_prompt_template.md).

The prompts of the example designs (prompts.py) are hand-written per design, with one fixed wearer. This writer
fills the template's slots from data: the garments and components of the spec, the fabrics, the embroidery
placements with their size at the drafted size, stitches and thread colours, the brief's palette, the wearer's
height and colouring from the brief, and the brief's "Must avoid" items. Renders are illustrations only, never a
sewing reference; each one is compared with the flats afterwards (dress-rendering skill).
"""
from __future__ import annotations

import re

from . import embroidery as E
from .spec import KIND_NAMES
from .strings import T

STYLE = ("Hand-painted watercolour and gouache fashion illustration, the look of a museum costume plate: soft natural "
         "daylight from the upper left, gentle shading, fine pencil under-drawing at the edges, visible fabric weave and "
         "texture, embroidery drawn stitch by stitch, plain pure white background, full figure head to toe with a little "
         "space around it, centred, no text, no logo, no frame.")
AVOID = ("Avoid: adult body or adult face, make-up, earrings, necklaces, neck cords, sequins, glitter, synthetic sheen, "
         "extra garments not listed, text, watermark, cropped feet, distorted hands, extra fingers.")
TWIRL = {"circle": "opens into an almost flat disc around the child (a circle skirt)",
         "gathered": "flares into a wide bell, not a flat disc (a gathered skirt)",
         "gored": "flares into a bell with the gore seams as spokes, not a flat disc (a gored skirt)",
         "a_line": "flares gently into a cone, not a disc (an A-line skirt)",
         "tiered": "flares in tiers into a bell, not a flat disc (a tiered skirt)"}
ORDER = {"petticoat": 0, "blouse": 1, "dress": 1, "overblouse": 2, "vest": 3, "skirt": 4, "band": 5, "sash": 6}
SLOT_WORDS = {"neck": "neckline", "sleeve": "sleeves", "closure": "closure", "collar": "collar", "waist": "waist",
              "hem": "hem", "bodice": "bodice", "skirt": "skirt", "peplum": "peplum", "band": "band", "sash": "sash",
              "yoke": "yoke", "front": "front"}


def heads(height_cm: float) -> float:
    """Body height in head lengths: about 5 at 110 cm and 6.5 at 152 cm (recalled from figure-drawing proportion
    charts for children; linear between and clamped)."""
    return round(min(7.0, max(4.5, 5.0 + (height_cm - 110.0) * 1.5 / 42.0)), 1)


def _brief_values(brief, section, key=None):
    if brief is None:
        return []
    return [it.value for it in brief.items if it.section == section and (key is None or it.key == key)]


def wearer(brief, sz) -> str:
    """The [CHILD] slot: height from the brief (else the draft), colouring from the brief (as written there), no age
    guess. A size drafted larger than the wearer (room to grow) is described by the outfit's hem and lengths."""
    col = "; ".join(_brief_values(brief, "Wearer", "colouring"))
    col = re.sub(r"<[^>]*>", "", col).strip(" ,;")
    from .outputs import wearer_height
    h = float(wearer_height(brief) or sz.height)        # the wearer as the brief gives them, not the drafted size
    parts = [f"A child {h:g} cm tall, child proportions (the body about {heads(h):g} head lengths tall)"]
    parts.append(f"colouring as the client describes it: {col}" if col else "colouring not given in the brief: keep it neutral")
    parts.append("natural friendly smile, no make-up, no jewellery, simple leather shoes")
    return ", ".join(parts) + "."


def _component_words(g) -> str:
    bits = []
    for slot, (comp, vals) in g.comps.items():
        if comp.type == "none":
            continue
        w = re.sub(r"\s*\([^)]*\)", "", str(T(f"component.{slot}.{comp.type}")).lower()).strip()
        word = SLOT_WORDS.get(slot, slot.replace("_", " "))
        if slot == "skirt" and isinstance(vals.get("bands"), list) and len(vals["bands"]) > 1:
            n = len(vals["bands"])
            names = ["upper", "lower"] if n == 2 else ["top", "middle", "bottom"] if n == 3 else [f"band {i + 1}" for i in range(n)]
            w += " in bands from the waist down: " + ", ".join(f"{a} band {b.get('fabric', '')}".strip()
                                                           for a, b in zip(names, vals["bands"]) if isinstance(b, dict))
        bits.append(w if (word in w or slot in ("skirt", "bodice", "band", "sash")) else f"{word}: {w}")
    return "; ".join(bits)


def _fabric_words(g) -> str:
    """The garment's fabric, or each piece's fabric where the pieces differ (skirt bands, tiers, contrast pieces)."""
    sk = g.comps.get("skirt")
    if sk and isinstance(sk[1].get("bands"), list) and len(sk[1]["bands"]) > 1:
        return g.fabric                  # the bands and their fabrics are named with the skirt component
    by = {}
    for p in g.pieces:
        if "interfacing" not in p.fabric.lower():
            by.setdefault(p.fabric, []).append(str(p.name).lower())
    if len(by) <= 1:
        return next(iter(by), g.fabric)
    main = max(by, key=lambda f: len(by[f]))
    rest = [f"{' and '.join(dict.fromkeys(n))} in {f}" for f, n in by.items() if f != main]
    return "; ".join([main] + rest)


def _where(piece, geom) -> str:
    """Body words for a placement: the piece's name and the part of it (upper, middle, lower)."""
    _, y0, _, y1 = piece.bounds(with_sa=False)
    cy = geom.centroid.y if not geom.is_empty else (y0 + y1) / 2
    t = (cy - y0) / ((y1 - y0) or 1.0)
    part = "upper part" if t < 0.34 else ("middle" if t < 0.67 else "lower part")
    return f"the {part} of the {str(piece.name).lower()}"


def _colour_words(m) -> str:
    seen = {}
    for e in m["elements"] if "elements" in m else [{"thread": t} for t in m["chart"]["key"].values()]:
        seen[e["thread"]] = m["threads"][e["thread"]]["hex"]
    return ", ".join(f"{E.thread_words(k)} ({v})" for k, v in seen.items())


def _stitch_words(m) -> str:
    if "chart" in m:
        return "counted cross stitch"
    st = sorted({e.get("stitch", "satin") for e in m["elements"]})
    return ", ".join(str(E.STITCH_LABEL[s]) for s in st)


def embroidery_lines(spec, placed, ctx=None, back=False) -> dict:
    """Garment code -> [sentence] for each placement (front pieces, or with `back` the pieces named back)."""
    if not isinstance(spec.get("placements"), dict):
        return {}
    M = {m["key"]: m for m in spec["placements"]["motifs"]}
    P = {q.code: q for q in ctx.pieces} if ctx is not None else {}
    out = {}
    for p, _ in placed:
        if p is None:
            continue
        piece = P.get(p.piece)
        g_code = p.piece.split("-")[1]
        ring = (p.piece.endswith("-4") and ctx is not None and g_code in ctx.garments and
                ctx.garments[g_code].kind in ("blouse", "dress")) or \
            (ctx is not None and g_code in ctx.garments and ctx.garments[g_code].kind == "band")
        on_back = piece is not None and "back" in str(piece.name).lower()
        if not ring and on_back != back:      # a band round the sleeve or the skirt shows in both views
            continue
        m = M[p.key]
        v = getattr(p.anchor, "values", {})
        r = getattr(p.repeat, "values", {}) if p.repeat else {}
        if p.kind == "single":
            size = f"a motif about {v.get('w', 0):.1f} x {v.get('h', 0):.1f} cm"
        elif p.kind == "row":
            size = f"a straight band {v.get('h', 0):.1f} cm high and {v.get('l', 0):.1f} cm long"
        else:
            size = f"a band {v.get('h', 0):.1f} cm high following the curve of the piece for {r.get('l', 0):.1f} cm"
        where = _where(piece, p.geom) if piece is not None else f"piece {p.piece}"
        s = (f"{size}, {m.get('name') or m['key']}, on {where}{' (mirrored on the other side)' if p.mirror else ''}, "
             f"{_stitch_words(m)} in {_colour_words(m)}")
        if p.note:
            s += f" ({p.note})"
        out.setdefault(p.piece.split("-")[1], []).append(s)
    return out


def _closure_back(g) -> str:
    c = g.comps.get("closure")
    if not c:
        return ""
    t = c[0].type
    return {"back_buttons": "a row of small buttons at the centre back", "zip": "an invisible zip at the centre back",
            "placket": "a placket opening and one button at the centre back of the waistband"}.get(t, str(T(f"component.closure.{t}")).lower())


def _hem_words(ctx, brief=None) -> str:
    """The lowest hem's height above the floor on the wearer (the brief's height, else the drafted size)."""
    from .outputs import outside_leg, wearer_height
    lowest = max((g.finished_length for g in ctx.garments.values() if g.finished_length is not None), default=None)
    if lowest is None:
        return ""
    from .checks import HEM_CLEARANCE
    h = wearer_height(brief)
    clear = (outside_leg(h) if h is not None else ctx.sz.outside_leg) - lowest
    if clear < HEM_CLEARANCE:                   # the booklet has the hem taken up with a growth tuck
        return f" The lowest hem is {HEM_CLEARANCE:.0f} cm above the floor (taken up with a growth tuck)."
    return f" The lowest hem is {clear:.0f} cm above the floor (from the draft)."


def _twirl_rings(gs) -> str:
    """What the overhead view shows from the centre out."""
    rings = []
    for g in gs:
        if g.kind in ("blouse", "dress", "overblouse", "vest"):
            rings.append(f"the {KIND_NAMES[g.kind]}")
    bands = {}
    for g in gs:
        rb = g.comps.get("band")
        if g.kind == "band" and rb and isinstance(rb[1].get("over"), str):
            bands.setdefault(rb[1]["over"], []).append(g)
    for g in gs:
        if g.kind not in ("skirt", "dress"):
            continue
        sk = g.comps.get("skirt")
        parts = sk[1].get("bands") if sk and sk[0].type == "circle" else None
        over = [f"the embroidered band in {b.fabric} over the join" for b in bands.get(g.code, [])]
        if isinstance(parts, list) and len(parts) > 1:
            fabs = [f"the skirt band in {b.get('fabric') or g.fabric}" for b in parts]
            rings += fabs[:1] + over + fabs[1:]
        else:
            rings += [f"the {KIND_NAMES[g.kind]} ({_fabric_words(g)})"] + over
    for g in gs:
        if g.kind == "petticoat":
            show = float(g.comps["skirt"][1].get("show", 0.0))
            if show > 0:
                rings.append(f"the petticoat lace showing {show:g} cm beyond the hem at the outer edge")
    return " From the centre out: " + ", then ".join(dict.fromkeys(rings)) + "." if rings else ""


def prompts(spec, ctx, placed, brief) -> dict:
    sz = ctx.sz
    emb = embroidery_lines(spec, placed, ctx)
    emb_back = embroidery_lines(spec, placed, ctx, back=True)
    items = []
    back_bits = []
    skirt_types = []
    gs = sorted(ctx.garments.values(), key=lambda g: ORDER[g.kind])
    for i, g in enumerate(gs, 1):
        name = KIND_NAMES[g.kind]
        s = f"{i}) {name.capitalize()}: {_fabric_words(g)}"
        words = _component_words(g)
        if words:
            s += f"; {words}"
        if g.code in emb:
            s += ". Embroidery: " + "; ".join(emb[g.code])
        else:
            s += ". No embroidery"
        items.append(s + ".")
        cb = _closure_back(g)
        if cb:
            back_bits.append(f"{name}: {cb}")
        if g.code in emb_back:
            back_bits.append(f"{name} embroidery: " + "; ".join(emb_back[g.code]))
        sk = g.state.get("skirt", {}).get("type") if g.kind in ("dress", "skirt") else None
        if sk:
            skirt_types.append(sk)
        if g.kind == "sash":
            back_bits.append("sash tied at the centre back with its free ends hanging down")
    palette = _brief_values(brief, "Palette", "colour")
    outfit = "Outfit, exactly these pieces and nothing else. " + " ".join(items) + _hem_words(ctx, brief)
    if palette:
        outfit += " Colours from the client's palette: " + "; ".join(palette) + "."
    avoid = AVOID
    extra = [re.sub(r"<[^>]*>", "", v).strip() for v in _brief_values(brief, "Must avoid")]
    extra = [v for v in dict.fromkeys(extra) if v and v.lower() not in AVOID.lower()]
    if extra:
        avoid += " Also avoid: " + "; ".join(extra) + "."
    tw = TWIRL.get(skirt_types[0], "flares out") if skirt_types else "moves with the child"
    child = wearer(brief, sz)
    hair = "Hair: simple and tidy, with no headpiece unless the outfit lists one; any ribbon 35 cm or shorter."
    front = "Front view, standing, facing the viewer, arms relaxed slightly away from the body, one hand lightly lifting the skirt edge."
    back = ("Back view, standing, facing away, head turned fully away so only the back of the head shows. Show at the back: "
            + ("; ".join(back_bits) if back_bits else "the plain backs of the garments") + "."
            + ("" if emb_back else " No embroidery on the back."))
    twirl = ("Overhead view from directly above, the camera looking straight down, the child spinning with arms out; the skirt "
             f"{tw}." + _twirl_rings(gs))
    body = [STYLE, child, hair, outfit]
    return dict(style=STYLE, child=child, hair=hair, outfit=outfit, avoid=avoid,
                front=" ".join(body + [front, avoid]), back=" ".join(body + [back, avoid]),
                twirl=" ".join(body + [twirl, avoid]))


def markdown(spec, pr) -> str:
    out = [f"# Render prompts: {spec['id']} {spec.get('title', '')}", "",
           "Written by dressgen.render_prompt from the spec, the embroidery, the palette, and the wearer's colouring in the brief. "
           "Renders are indicative illustrations, never a sewing reference. Attach the front and back flats and the embroidery "
           "previews as reference images. Estimate the credit cost, show it, and generate only after the owner's yes. Compare "
           "each image with the flats and list every difference under Known mismatches.", ""]
    for v in ("front", "back", "twirl"):
        out += [f"## {v.capitalize()}", "", "```text", pr[v], "```", ""]
    out += ["## Known mismatches", "", "- (none yet: fill in after each render)", ""]
    return "\n".join(out)

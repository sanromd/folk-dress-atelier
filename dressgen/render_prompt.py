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
LENGTH_WORDS = {"knee": "at the knee", "midi": "just below the knee, mid-calf on an adult scale", "tea": "above the ankle"}
TWIRL = {"circle": "opens into an almost flat disc around her (a circle skirt)",
         "gathered": "flares into a wide bell, not a flat disc (a gathered skirt)",
         "gored": "flares into a bell with the gore seams as spokes, not a flat disc (a gored skirt)",
         "a_line": "flares gently into a cone, not a disc (an A-line skirt)",
         "tiered": "flares in tiers into a bell, not a flat disc (a tiered skirt)"}
ORDER = {"petticoat": 0, "blouse": 1, "dress": 1, "overblouse": 2, "vest": 3, "skirt": 4, "band": 5, "sash": 6}


def _brief_values(brief, section, key=None):
    if brief is None:
        return []
    return [it.value for it in brief.items if it.section == section and (key is None or it.key == key)]


def wearer(brief, sz) -> str:
    """The [CHILD] slot: height from the draft, colouring from the brief (as written there), no age guess."""
    col = "; ".join(_brief_values(brief, "Wearer", "colouring"))
    col = re.sub(r"<[^>]*>", "", col).strip(" ,;")
    parts = [f"A child {sz.height:g} cm tall, child proportions (head about one fifth of the height)"]
    parts.append(f"colouring as the client describes it: {col}" if col else "colouring not given in the brief: keep it neutral")
    parts.append("natural friendly smile, no make-up, no jewellery, simple leather shoes")
    return ", ".join(parts) + "."


def _component_words(g) -> str:
    bits = []
    for slot, (comp, vals) in g.comps.items():
        if comp.type == "none":
            continue
        w = str(T(f"component.{slot}.{comp.type}")).lower()
        if slot == "skirt" and vals.get("length"):
            w += f", hem {LENGTH_WORDS.get(vals['length'], vals['length'])}"
        bits.append(w)
    return "; ".join(bits)


def _colour_words(m) -> str:
    seen = {}
    for e in m["elements"] if "elements" in m else [{"thread": t} for t in m["chart"]["key"].values()]:
        seen[e["thread"]] = m["threads"][e["thread"]]["hex"]
    return ", ".join(f"{k.replace('_', ' ')} ({v})" for k, v in seen.items())


def _stitch_words(m) -> str:
    if "chart" in m:
        return "counted cross stitch"
    st = sorted({e.get("stitch", "satin") for e in m["elements"]})
    return ", ".join(str(E.STITCH_LABEL[s]) for s in st)


def embroidery_lines(spec, placed) -> dict:
    """Garment code -> [sentence] for each placement."""
    if not isinstance(spec.get("placements"), dict):
        return {}
    M = {m["key"]: m for m in spec["placements"]["motifs"]}
    out = {}
    for p, _ in placed:
        if p is None:
            continue
        m = M[p.key]
        x0, y0, x1, y1 = p.geom.bounds
        g = p.piece.split("-")[1]
        where = {"single": "a motif", "row": "a straight band", "between": "a band following the curve of the piece"}[p.kind]
        s = (f"{where}, {m.get('name') or m['key']}, about {x1 - x0:.0f} x {y1 - y0:.0f} cm on piece {p.piece}"
             f"{' (mirrored on the other side)' if p.mirror else ''}, {_stitch_words(m)} in {_colour_words(m)}")
        out.setdefault(g, []).append(s)
    return out


def _closure_back(g) -> str:
    c = g.comps.get("closure")
    if not c:
        return ""
    t = c[0].type
    return {"back_buttons": "a row of small buttons at the centre back", "zip": "an invisible zip at the centre back",
            "placket": "a placket opening and one button at the centre back of the waistband"}.get(t, str(T(f"component.closure.{t}")).lower())


def prompts(spec, ctx, placed, brief) -> dict:
    sz = ctx.sz
    emb = embroidery_lines(spec, placed)
    items = []
    back_bits = []
    skirt_types = []
    gs = sorted(ctx.garments.values(), key=lambda g: ORDER[g.kind])
    for i, g in enumerate(gs, 1):
        name = KIND_NAMES[g.kind]
        s = f"{i}) {name.capitalize()}: {g.fabric}"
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
        sk = g.state.get("skirt", {}).get("type") if g.kind in ("dress", "skirt") else None
        if sk:
            skirt_types.append(sk)
        if g.kind == "sash":
            back_bits.append("sash tied at the centre back with its free ends hanging down")
    palette = _brief_values(brief, "Palette", "colour")
    outfit = "Outfit, exactly these pieces and nothing else. " + " ".join(items)
    if palette:
        outfit += " Colours from the client's palette: " + "; ".join(palette) + "."
    avoid = AVOID
    extra = [re.sub(r"<[^>]*>", "", v).strip() for v in _brief_values(brief, "Must avoid")]
    extra = [v for v in extra if v]
    if extra:
        avoid += " Also avoid: " + "; ".join(extra) + "."
    tw = TWIRL.get(skirt_types[0], "flares out") if skirt_types else "moves with her"
    child = wearer(brief, sz)
    hair = "Hair: simple and tidy, with no headpiece unless the outfit lists one; any ribbon 35 cm or shorter."
    front = "Front view, standing, facing the viewer, arms relaxed slightly away from the body, one hand lightly lifting the skirt edge."
    back = ("Back view, standing, facing away, head turned fully away so only the back of the head shows. Show at the back: "
            + ("; ".join(back_bits) if back_bits else "the plain backs of the garments") + ". Embroidery on the back only where the outfit lists a back piece.")
    twirl = ("Overhead view from directly above, the camera looking straight down, the child spinning with arms out; the skirt "
             f"{tw}.")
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

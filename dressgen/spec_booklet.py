"""Booklet of any spec, with no designs.py entry (atelier-studio plan 10.4, E2 task 3).

A4 PDF for the seamstress, written from an API draft of the spec (strict mode) and the files of outputs.py: the
flats front and back as sewn, the garments and their components, fabric requirement, notions, embroidery (preview,
placement, thread table, and check codes), the pieces with their cutting counts, the assembly steps in order, and
every check. The pattern pieces themselves are printed from the app or the pattern files (A4 tiles, plotter,
projector); this booklet lists them. The example designs keep their own booklets (booklet.py).
"""
from __future__ import annotations

import os

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

from .booklet import BODY, H1, H2, H3, SMALL, TINY, tbl
from .components import REGISTRY
from .strings import T


def _t(obj) -> str:
    """English text of an API value ({"code", "values"} or plain text), escaped for a Paragraph."""
    if isinstance(obj, dict) and "code" in obj:
        from .api import render as api_render
        s = api_render(obj)
    else:
        s = str(obj)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _img(path, w_mm, h_max_mm):
    im = Image(path)
    k = min(w_mm * mm / im.imageWidth, h_max_mm * mm / im.imageHeight)
    im.drawWidth, im.drawHeight = im.imageWidth * k, im.imageHeight * k
    return im


FITTING = [   # (check, pass when, garment kinds or component types it applies to; empty: always)
    ("Neck", "Lies flat without gaping; one finger fits under the neck edge at the front.", ()),
    ("Over the head", "A pull-on garment goes over the head without force.", ("overblouse",)),
    ("Shoulder point", "Sits on the shoulder bone; a puff sleeve starts there.", ("sleeve",)),
    ("Armholes", "1.5 to 2 cm below the armpit; the wearer can lift both arms to shoulder height.", ("sleeve", "vest")),
    ("Closures", "Close without strain; no gap opens when the wearer sits down or raises the arms.", ()),
    ("Waistline", "At the natural waist; a tucked blouse stays in when the wearer raises the arms.", ("skirt", "petticoat")),
    ("Skirt length", "Measure with the wearer's shoes on: at least 15 cm from the hem to the floor.", ("skirt", "dress")),
    ("Petticoat", "The lace shows as much as the spec says, or stays hidden.", ("petticoat",)),
    ("Sash", "Each free end, untied, is 35 cm or shorter from the tie point; the knot sits flat over the waistband with no button under it.", ("sash",)),
    ("Growth", "Note where a seam allowance or hem can be let out later.", ()),
]

CARE = [   # (fibre word in a fabric name, line)
    (("cotton", "linen", "lawn", "batiste", "voile"), "Cotton and linen: hand-wash or gentle 30 °C, inside out. Dry flat. Iron on the reverse over a towel to protect the embroidery."),
    (("velvet",), "Velvet: spot-clean or hand-wash cold. Do not press the pile; steam it from the back."),
    (("wool", "flannel", "felt"), "Wool: air between uses; spot-clean; hand-wash cold with wool detergent, or dry-clean."),
    (("silk",), "Silk: hand-wash cold or dry-clean; do not wring; iron on low heat on the reverse."),
]
PREWASH = ("Prewash each fabric on its own before cutting. Test each dark or bright fabric for colour fastness: wash a "
           "scrap with a white scrap and look for staining. When dark and light pieces are sewn together, wash cold with a "
           "colour-catcher sheet (recalled general practice).")
FLAME = ("Keep the outfit away from candles, lanterns, and open flames. Cotton, linen, and silk catch fire easily; wool is "
         "slower to ignite (recalled, general textile guidance; no test was done on these fabrics).")
THREAD_CARE = "Test each embroidery thread for colour fastness on a scrap before the first wash."
PRINT = ("Print the pattern pieces from atelier-studio or from the pattern files: A4 tiles at 100 % (measure the 10 cm test "
         "square on tile A1 first), the full-size plotter file, or the projector (calibrate it with the 100 mm grid first).")
SOURCES = {"size_table": "size table", "estimate": "estimate: measure the wearer", "default": "default",
           "tape": "tape measure", "input": "tape measure"}


def _label(c) -> str:
    return str(T(f"component.{c['slot']}.{c['type']}")).lower()


def _applies(kinds, spec):
    if not kinds:
        return True
    have = {g["kind"] for g in spec["garments"]} | {c["slot"] for g in spec["garments"] for c in g["components"]
                                                     if c.get("type") != "none"}
    return any(k in have for k in kinds)


def write(spec: dict, draft: dict, files: dict, emb, path: str, wearer_cm=None, wearer_hem=None) -> str:
    P = lambda s, st=SMALL: Paragraph(s, st)   # noqa: E731
    h = draft["measurements"]["height"]["value"]
    grow = ""
    if wearer_cm is not None and abs(float(wearer_cm) - h) >= 0.5:
        grow = (f" The brief's wearer is {float(wearer_cm):g} cm tall; this booklet is drafted for {h:g} cm "
                f"({'room to grow' if h > float(wearer_cm) else 'smaller than the wearer: check the size'}).")
    S = [Paragraph(_t(f"{spec['id']} {spec.get('title', '')}"), H1),
         P(_t(f"Size {draft['size']}. Drafted by the atelier engine {draft['engine']} from the spec in strict mode.{grow} "
              "Units: cm on the pieces, mm in the embroidery. " + PRINT), BODY),
         Spacer(1, 4 * mm)]
    if "flat_front" in files:
        S.append(Table([[_img(files["flat_front"], 85, 120), _img(files["flat_back"], 85, 120)],
                        [P("Front, as sewn"), P("Back, as sewn")]], colWidths=[90 * mm, 90 * mm]))
    S += [Paragraph("Garments", H2)]
    rows = [["Garment", "Fabric", "Components"]]
    for g in spec["garments"]:
        comps = ", ".join(str(T(f"component.{c['slot']}.{c['type']}")) for c in g["components"] if c["type"] != "none"
                          and (c["slot"], c["type"]) in REGISTRY)
        fabs = [g.get("fabric", "")]
        for c in g["components"]:                   # bands, waistbands, plackets, and ruffles in their own fabrics
            pr = c.get("params") or {}
            fabs += [b.get("fabric", "") for b in pr.get("bands", []) if isinstance(b, dict)]
            if isinstance(pr.get("fabric"), str):
                fabs.append(f"{pr['fabric']} ({_label(c)})")
        fabs = [f for f in dict.fromkeys(fabs) if f]
        rows.append([P(f"<b>{g['code']}</b> {_t(T('kind.' + g['kind']))}"), P(_t("; ".join(fabs))), P(_t(comps))])
    S.append(tbl(rows, [32, 50, 98]))

    # ---- sizes and fitting
    S += [PageBreak(), Paragraph("Measurements and fitting", H2),
          P("Measure the wearer before you cut and compare with this table. An estimate is not a measurement.", BODY)]
    rows = [["Measurement", "cm", "From", "How to measure"]]
    for k, v in draft["measurements"].items():
        rows.append([P(_t(v["label"])), f"{v['value']:g}", P(_t(SOURCES.get(v["source"], v["source"]))), P(_t(v["how"]), TINY)])
    S.append(tbl(rows, [38, 14, 36, 92]))
    S += [Spacer(1, 2 * mm), Paragraph("Finished measurements", H3)]
    rows = [[P("<b>Garment</b>"), P("<b>Where</b>"), P("<b>Body cm</b> (armhole for a sleeve cap)"), P("<b>Ease cm</b>"),
             P("<b>Finished cm</b> (cap for a sleeve cap)")]]
    for e in draft["ease"]:
        extra = ""
        if e.get("ratio"):
            extra = (f" (cap is {e['ratio']:.2f} × the armhole)" if e["location"] == "sleeve_cap"
                     else f" ({e['ratio']:.2f} × the {e['measure'].replace('_', ' ')}, gathered)")
        rows.append([P(_t(e["garment_text"])), P(_t(e["location_text"]) + _t(extra)),
                     f"{e['body_cm']:.1f}", f"{e['ease_cm']:.1f}", f"{e['finished_cm']:.1f}"])
    S.append(tbl(rows, [32, 58, 32, 24, 34]))
    S += [Spacer(1, 2 * mm), Paragraph("Toile fitting checklist", H3)]
    S.append(tbl([["Check", "Pass when"]] + [[P(f"<b>{a}</b>"), P(b)] for a, b, k in FITTING if _applies(k, spec)], [40, 140]))

    # ---- fabric and notions
    S += [Paragraph("Fabric", H2)]
    rows = [["Fabric", "Width cm", "Buy m"]] + [[P(_t(f["fabric"])), f"{f['width_cm']:g}", f"{f['buy_m']:g}"] for f in draft["fabric"]]
    S.append(tbl(rows, [120, 30, 30]))
    items = draft.get("notion_items") or []
    if items:
        from .notions import line
        rows = [["Notion", "From"]] + [[P(_t(line(n))), "spec" if n.get("source") == "spec" else "pattern"] for n in items]
        rows += [[P(_t(n)), "spec"] for n in draft["notions"] if n not in {line(x) for x in items}]
        S.append(KeepTogether([Paragraph("Notions", H2), tbl(rows, [150, 30])]))
    else:
        S += [Paragraph("Notions", H2)] + [P("• " + _t(n)) for n in draft["notions"] or ["none listed in the spec"]]
    S.append(KeepTogether([Paragraph("Other materials", H3)] + [P("• " + _t(x)) for x in materials(spec, draft, emb)]))

    if emb:
        S += _embroidery(spec, draft, files, emb, P)
    S += [Paragraph("Pieces", H2)]
    rows = [["Piece", "Name", "Fabric", "Cut"]] + [[p["code"], P(_t(p["name"])), P(_t(p["fabric"])), P(_t(p["cut"]["text"]))]
                                                   for p in draft["pieces"]]
    S.append(tbl(rows, [24, 56, 50, 50]))
    S += [Paragraph("Assembly", H2)]
    late = {}
    if emb:                                # embroidery worked after a seam: its line follows that step
        M = {m["key"]: m for m in emb["motifs"]}
        for n, line in _order(draft, emb, M):
            late.setdefault(n, []).append(line)
    for i, st in enumerate(draft["assembly"], 1):
        S.append(P(f"<b>{i}.</b> {_t(st['text'])}"))
        for k, line in enumerate(late.get(st.get("n", i), [])):
            S.append(P(f"<b>{i}{'abcdefghij'[k % 10]}.</b> Embroidery: {_t(line)}"))
    S += [Paragraph("Checks", H2)]
    rows = [["", "Check"]]
    for c in draft["checks"] + draft["seam_checks"] + draft["assembly_checks"]:
        rows.append(["pass" if c["ok"] else "FAIL", P(_t(c["text"]))])
    if wearer_hem is not None and grow:           # the size is drafted to grow into (outputs.grows): the hem now
        rows.append(["pass" if wearer_hem[1] else "FAIL", P(_t(wearer_hem[2]))])
    for f in draft["flags"]:
        rows.append([f["severity"], P(_t(f["text"]))])
    S.append(tbl(rows, [16, 164]))
    fabrics = " ".join(g.get("fabric", "") for g in spec["garments"]).lower()
    S += [Paragraph("Care and safety", H2)]
    S += [P("• " + PREWASH)] + [P("• " + line) for words, line in CARE if any(w in fabrics for w in words)]
    if emb:
        S.append(P("• " + THREAD_CARE))
    S.append(P("• " + FLAME))
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
                            title=f"{spec['id']} {spec.get('title', '')}")
    doc.build(S)
    return path


def materials(spec, draft, emb) -> list:
    """What the seamstress needs besides the fabrics and notions: calico for the toile, thread per fabric colour,
    waste canvas for counted bands, and backing for satin work on light fabrics (quantities inferred)."""
    fits = [g for g in spec["garments"] if g["kind"] in ("blouse", "dress", "vest", "overblouse")]
    buy = {f["fabric"]: f["buy_m"] for f in draft["fabric"]}
    out = []
    if fits:
        m = sum(buy.get(g.get("fabric", ""), 0.0) for g in fits) or 1.0
        out.append(f"Calico for the toile of the fitted garments ({', '.join(g['code'] for g in fits)}): about {m:.1f} m.")
    out.append("Sewing thread: one spool of polyester-cotton or cotton thread for each fabric colour: "
               + "; ".join(f["fabric"] for f in draft["fabric"] if "interfacing" not in f["fabric"].lower()) + ".")
    if emb:
        for m in emb["motifs"]:
            if "chart" in m:
                runs = [p for p in draft["placements"] if p["key"] == m["key"]]
                cell = float(m["chart"]["cell_mm"])
                out.append(f"Waste canvas, {25.4 / cell:.0f}-count, for {m.get('name') or m['key']}: one piece 4 cm longer "
                           f"and 4 cm wider than each red outline on its placement templates ({len(runs)} placements; "
                           "double it where a band is mirrored across a fold).")
        if any("elements" in m and any(e.get("stitch", "satin") in ("satin", "longshort") for e in m["elements"])
               for m in emb["motifs"]):
            out.append("Backing for satin and long-and-short work on light fabrics: fine cotton batiste or a tear-away "
                       "stabiliser, 5 cm larger than the work on every side.")
    return out


def _seam_words(edges) -> str:
    from .embfmt import edge_words
    e = set(edges)
    if e == {"left", "right"}:
        return "both ends (where the band is joined into a ring)"
    if e == {"seam_a", "seam_b"}:
        return "both side seams"
    return " and ".join(edge_words(x) for x in edges)


def _order(draft, emb, M):
    """(step, line) per placement that is worked after sewing (it runs across seams): after which assembly step
    (0 when no step sews those seams)."""
    out = []
    for pl in emb["placements"]:
        if not pl.get("across"):
            continue
        code = next((p["piece"] for p in draft["placements"] if p["key"] == pl["motif"] and
                     p["piece"].endswith("-" + pl["piece"])), None)
        step = None
        for st in draft["assembly"]:
            for j in st["joins"]:
                for side in (j["a"], j["b"]):
                    if side["piece"] == code and side["edge"] in pl["across"]:
                        step = st["n"]
        name = M[pl["motif"]].get("name") or pl["motif"]
        when = f"after assembly step {step}" if step else "after those seams are sewn"
        out.append((step or 0, f"{name} on {pl['piece']}: this band runs across seams, so cut this piece and embroider "
                                f"it {when}, once the seams at {_seam_words(pl['across'])} are sewn and pressed open; "
                                "stitch across the pressed seams."))
    return out


def _embroidery(spec, draft, files, emb, P):
    import csv
    from .embroidery import STITCH_LABEL, thread_words
    S = [Paragraph("Embroidery", H2),
         P("Each motif carries its label (documented, adapted, new, or client) and its source. The embroidery folder holds, "
           "for this size: the A4 transfers (<b>*_transfer_*_A4.pdf</b>, with the 100 mm test square), the curved transfers "
           "of bands laid between two seams (<b>*_along_*_A4.pdf</b>), the counted charts (<b>*_chart_A4.pdf</b>), and "
           "<b>threads_to_buy.csv</b>. Embroider the uncut fabric in a frame, then cut.", BODY)]
    buy = {}
    if files.get("threads_to_buy") and os.path.exists(files["threads_to_buy"]):
        for r in csv.DictReader(open(files["threads_to_buy"], encoding="utf-8")):
            buy[r["thread"]] = r["skeins_8m"]
    strands = {}
    if files.get("threads") and os.path.exists(files["threads"]):
        for r in csv.DictReader(open(files["threads"], encoding="utf-8")):
            strands[(r["motif"], r["thread"])] = r["strands"]
    M = {m["key"]: m for m in emb["motifs"]}
    for m in emb["motifs"]:
        S.append(Paragraph(_t(f"{m.get('name') or m['key']} ({m['label']})"), H3))
        S.append(P(_t("Source: " + m["source"]), TINY))
        pv = files.get(f"preview_{m['key']}")
        if pv and os.path.exists(pv):
            S.append(_img(pv, 120, 70))
        if "chart" in m:
            cell = float(m["chart"]["cell_mm"])
            S.append(P(_t(f"Counted cross stitch: one square = one cross over {cell:.2f} mm, so use {25.4 / cell:.0f}-count "
                          "waste canvas. Work each cross with 2 strands over one canvas square; all top stitches lie the "
                          "same way. Dampen the canvas and pull its threads out one by one.")))
            ch = files.get(f"chart_{m['key']}")
            if ch and os.path.exists(ch):
                S.append(_img(ch, 110, 110))
        else:
            used = sorted({STITCH_LABEL[e["stitch"]] for e in m.get("elements", []) if e.get("stitch") in STITCH_LABEL})
            S.append(P(_t("Stitches: " + ", ".join(used) + ". Keep each satin stitch 8 mm or shorter; split longer "
                          "areas. Follow the numbers on the transfer for thread and stitch.")))
        thr = [["Thread", "Code", "Colour", "Strands", "Skeins (8 m)"]]
        for k, v in m["threads"].items():
            thr.append([P(_t(thread_words(k))), P(_t(f"{v['brand']} {v['code']}")), v["hex"], strands.get((m["key"], k), "2"), buy.get(k, "")])
        S.append(tbl(thr, [44, 44, 28, 24, 40]))
    S.append(P("Skeins: estimate for every placement of this size and every cut copy, with 30 % for travel and waste "
               "(inferred model, not measured). Buy one more of each colour. A thread used in two motifs is counted once.", TINY))
    S += [Paragraph("Placement", H3)]
    rows = [["Piece", "Motif", "Where", "Repeat and note", "Checks"]]
    for p in draft["placements"]:
        checks = "; ".join(_t(c["text"]) for c in p.get("checks", [])) or "all pass"
        rep = "; ".join(_t(x) for x in (p.get("repeat"), p.get("note")) if x)
        rows.append([p["piece"], P(_t(M[p["key"]].get("name") or p["key"]) if p["key"] in M else _t(p["key"])),
                     P(_t(p["anchor"] or "")), P(rep), P(checks)])
    S.append(tbl(rows, [18, 30, 52, 40, 40]))
    from .embfmt import edge_words
    notes = [t for _, t in _order(draft, emb, M)]
    for pl in emb["placements"]:
        name = M[pl["motif"]].get("name") or pl["motif"]
        if pl["layout"] == "between":
            d = float(pl.get("inset_mm", 0.0))
            notes.append(f"{name} on {pl['piece']}: lay the curved transfer between the {edge_words(pl['edges'][0])} and "
                         f"the {edge_words(pl['edges'][1])}" + (f", {d:g} mm inside each seam line. Sew those two seams "
                                                                "later with an edge-stitch foot or along a marked line, so "
                                                                "the stitching stays clear of the band." if d else "."))
    S += [Paragraph("Order of work", H3), P("Work the embroidery on the uncut fabric in a frame, then cut, except:")
          if notes else P("Work all the embroidery on the uncut fabric in a frame, then cut.")]
    S += [P("• " + _t(n)) for n in dict.fromkeys(notes)]
    return S

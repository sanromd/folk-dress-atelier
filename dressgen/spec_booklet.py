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
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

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


def write(spec: dict, draft: dict, files: dict, emb, path: str) -> str:
    P = lambda s, st=SMALL: Paragraph(s, st)   # noqa: E731
    S = [Paragraph(_t(f"{spec['id']} {spec.get('title', '')}"), H1),
         P(_t(f"Size {draft['size']}. Drafted by the atelier engine {draft['engine']} from the spec in strict mode. "
              "Units: cm on the pieces, mm in the embroidery. Print the pattern pieces at 100 % and check the 10 cm test square."), BODY),
         Spacer(1, 4 * mm)]
    if "flat_front" in files:
        S.append(Table([[_img(files["flat_front"], 85, 120), _img(files["flat_back"], 85, 120)],
                        [P("Front, as sewn"), P("Back, as sewn")]], colWidths=[90 * mm, 90 * mm]))
    S += [Paragraph("Garments", H2)]
    rows = [["Garment", "Fabric", "Components"]]
    for g in spec["garments"]:
        comps = ", ".join(str(T(f"component.{c['slot']}.{c['type']}")) for c in g["components"] if c["type"] != "none"
                          and (c["slot"], c["type"]) in REGISTRY)
        rows.append([P(f"<b>{g['code']}</b> {_t(T('kind.' + g['kind']))}"), P(_t(g.get("fabric", ""))), P(_t(comps))])
    S.append(tbl(rows, [32, 50, 98]))
    S += [Paragraph("Fabric", H2)]
    rows = [["Fabric", "Width cm", "Buy m"]] + [[P(_t(f["fabric"])), f"{f['width_cm']:g}", f"{f['buy_m']:g}"] for f in draft["fabric"]]
    S.append(tbl(rows, [120, 30, 30]))
    S += [Paragraph("Notions", H2)] + [P("• " + _t(n)) for n in draft["notions"] or ["none listed in the spec"]]
    if emb:
        S += [PageBreak(), Paragraph("Embroidery", H2),
              P("Each motif carries its label (documented, adapted, new, or client) and its source. Transfers at 1:1 for this "
                "size are in the embroidery folder.", BODY)]
        M = {m["key"]: m for m in emb["motifs"]}
        for m in emb["motifs"]:
            S.append(Paragraph(_t(f"{m.get('name') or m['key']} ({m['label']})"), H3))
            S.append(P(_t("Source: " + m["source"]), TINY))
            pv = files.get(f"preview_{m['key']}")
            if pv and os.path.exists(pv):
                S.append(_img(pv, 120, 70))
            thr = [["Thread", "Code", "Colour"]] + [[P(_t(k)), P(_t(f"{v['brand']} {v['code']}")), v["hex"]]
                                                   for k, v in m["threads"].items()]
            S.append(tbl(thr, [60, 60, 40]))
        rows = [["Piece", "Motif", "Where", "Checks"]]
        for p in draft["placements"]:
            checks = "; ".join(_t(c["text"]) for c in p.get("checks", [])) or "all pass"
            rows.append([p["piece"], P(_t(M[p["key"]].get("name") or p["key"]) if p["key"] in M else _t(p["key"])),
                         P(_t(p["anchor"] or "")), P(checks)])
        S.append(Spacer(1, 2 * mm))
        S.append(tbl(rows, [22, 40, 66, 52]))
    S += [PageBreak(), Paragraph("Pieces", H2)]
    rows = [["Piece", "Name", "Fabric", "Cut"]] + [[p["code"], P(_t(p["name"])), P(_t(p["fabric"])), P(_t(p["cut"]["text"]))]
                                                   for p in draft["pieces"]]
    S.append(tbl(rows, [24, 56, 50, 50]))
    S += [Paragraph("Assembly", H2)]
    for i, st in enumerate(draft["assembly"], 1):
        S.append(P(f"<b>{i}.</b> {_t(st['text'])}"))
    S += [Paragraph("Checks", H2)]
    rows = [["", "Check"]]
    for c in draft["checks"] + draft["seam_checks"] + draft["assembly_checks"]:
        rows.append(["pass" if c["ok"] else "FAIL", P(_t(c["text"]))])
    for f in draft["flags"]:
        rows.append([f["severity"], P(_t(f["text"]))])
    S.append(tbl(rows, [16, 164]))
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
                            title=f"{spec['id']} {spec.get('title', '')}")
    doc.build(S)
    return path

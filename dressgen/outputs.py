"""Outputs of any spec, with no designs.py entry (atelier-studio plan 10.4, E2 task 3).

From a spec (docs/spec.md), its embroidery in the embroidery format (docs/embroidery.md, optional), and its
design brief (optional), for one size:

- flat_front.svg/.png and flat_back.svg/.png: the technical flats drawn as sewn (flat.py), as line drawings or
  coloured with the brief's palette, with the embroidery outlines on the bodice, vest and huipil pieces;
- embroidery/: per motif a colour preview (SVG, PNG), a 1:1 transfer at the placement's scale for that size (SVG,
  PDF), and threads.csv (thread table of every motif with brand, code, colour, and stitch);
- render_prompts.md: front, back and twirl prompts written from the spec, the embroidery, the palette, and the
  wearer's colouring in the brief (render_prompt.py);
- booklet.pdf: flats, garments, fabric, notions, embroidery, pieces, assembly steps, and checks (spec_booklet.py).

    python -m dressgen.outputs spec.json [--embroidery embroidery.json] [--brief brief.md] [--size 110] --out DIR
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

import cairosvg

from . import api
from . import embfmt as F
from . import embroidery as E
from . import flat as FL
from . import spec as SP
from .sizes import SIZES, chart_size

INK = "#1f1b19"
STROKE = {"body": 0.12, "lace": 0.08, "seam": 0.06, "gather": 0.045, "fold": 0.045, "edge": 0.08}
DASH = {"seam": "0.35,0.2"}


def _d(pts, closed):
    return "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pts) + (" Z" if closed else "")


def flat_svg(fl: dict, colours: dict = None, title: str = "", embroidery=()) -> str:
    """SVG of a flat dict (flat.flat). `colours`: garment code (or own piece code) -> hex; without, a line drawing.
    `embroidery`: [(pts in flat cm, closed)] outlines drawn in red."""
    x0, y0, x1, y1 = fl["bounds"]
    pad = 4.0
    x0, y0, x1, y1 = x0 - pad, y0 - pad - 3.0, x1 + pad, y1 + pad + 2.0
    W, H = x1 - x0, y1 - y0
    body = [f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{W:.2f}" height="{H:.2f}" fill="#ffffff"/>']
    for s in fl["shapes"]:
        k = s["kind"]
        pts = s["pts"]
        if k in ("button", "hook", "dot"):
            x, y = pts[0]
            r = {"button": 0.45, "hook": 0.25, "dot": 0.35}[k]
            body.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="#ffffff" stroke="{INK}" stroke-width="0.06"/>')
            continue
        if k in ("body", "lace") and s["closed"]:
            fill = (colours or {}).get(s["garment"], "#ffffff")
            if k == "lace":
                fill = "#ffffff"
            body.append(f'<path d="{_d(pts, True)}" fill="{fill}" stroke="{INK}" stroke-width="{STROKE[k]}" '
                        f'stroke-linejoin="round"{" stroke-dasharray=" + chr(34) + "0.2,0.12" + chr(34) if k == "lace" else ""}/>')
            continue
        dash = f' stroke-dasharray="{DASH[k]}"' if k in DASH else ""
        body.append(f'<path d="{_d(pts, s["closed"])}" fill="none" stroke="{INK}" stroke-width="{STROKE.get(k, 0.06)}" '
                    f'stroke-linecap="round"{dash}/>')
    for pts, closed in embroidery:
        body.append(f'<path d="{_d(pts, closed)}" fill="#b3182a" fill-opacity="0.25" stroke="#b3182a" stroke-width="0.05"/>')
    body.append(f'<path d="M{x0 + 2:.2f},{y1 - 2:.2f} l10,0" stroke="{INK}" stroke-width="0.1"/>'
                f'<text x="{x0 + 2:.2f}" y="{y1 - 0.6:.2f}" font-family="DejaVu Sans" font-size="1.0" fill="{INK}">10 cm</text>')
    body.append(f'<text x="{x0 + 2:.2f}" y="{y0 + 2.2:.2f}" font-family="DejaVu Sans" font-size="1.4" font-weight="bold" '
                f'fill="{INK}">{_esc(title)}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W * 10:.0f}mm" height="{H * 10:.0f}mm" '
            f'viewBox="{x0:.2f} {y0:.2f} {W:.2f} {H:.2f}">{"".join(body)}</svg>')


def _esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def embroidery_on_flat(ctx, fl: dict, pls) -> list:
    """Outlines of the placements on pieces that the flat draws in their own frame: the bodice front or back of a
    blouse or dress (-1 / -2), the vest pieces, and the huipil (front at y >= 0, back at y < 0, drawn flipped). Each
    comes with its mirror at the centre line."""
    back = fl["view"] == "back"
    own = {}
    for g in ctx.garments.values():
        if g.kind in ("blouse", "dress"):
            own[f"{g.prefix}-2" if back else f"{g.prefix}-1"] = 1.0
        elif g.kind == "vest":
            for n in ((3, 4) if back else (1, 2)):
                own[f"{g.prefix}-{n}"] = 1.0
        elif g.kind == "overblouse":
            own[f"{g.prefix}-1"] = -1.0 if back else 1.0
    out = []
    for pl in pls:
        if pl.piece not in own:
            continue
        sy = own[pl.piece]
        for g in getattr(pl.geom, "geoms", [pl.geom]):
            if g.geom_type != "Polygon" or g.is_empty:
                continue
            pts = [(x, y * sy) for x, y in g.exterior.coords]
            if g.centroid.y * sy < 0:          # the other side of a huipil (front in the back view, or back in front)
                continue
            out.append(([(round(x, 2), round(y, 2)) for x, y in pts], True))
            out.append(([(round(-x, 2), round(y, 2)) for x, y in pts], True))
    return out


def palette_colours(spec: dict, brief) -> dict:
    """Garment code -> hex from the brief's palette lines ("name, #hex, where"): a colour whose `where` names the
    garment's kind, code, or fabric word. Without a match, no colour (line drawing)."""
    import re
    from .spec import KIND_NAMES
    out = {}
    if brief is None:
        return out
    cols = []
    for it in brief.items:
        if it.section == "Palette" and it.key == "colour":
            m = re.search(r"#[0-9a-fA-F]{6}", it.value)
            if m:
                parts = [p.strip().lower() for p in it.value.split(",")]
                cols.append((m.group(0), parts[0], " ".join(parts[2:]) if len(parts) > 2 else ""))
    for g in spec["garments"]:
        words = {g["kind"], KIND_NAMES[g["kind"]], g["code"].lower()}
        fab = g.get("fabric", "").lower()
        for hx, name, where in cols:
            if any(w and w in where.split() for w in words) or (name and name in fab):
                out[g["code"]] = hx
                break
    return out


def size_of(s):
    return SIZES.get(str(s)) or chart_size(s)


def write_all(spec: dict, out_dir: str, emb: dict = None, brief_path: str = None, size="110") -> dict:
    """Write every output to out_dir. Returns {name: path}. Raises SP.SpecError when the spec is not valid in strict
    mode (a generated design is drafted strictly)."""
    from . import brief as BR
    from . import render_prompt as RP
    from . import spec_booklet as SB
    spec = dict(spec)
    if emb is not None:
        spec["placements"] = emb
    errs = SP.validate(spec, strict=True)
    if errs:
        raise SP.SpecError(errs)
    brief = BR.parse(brief_path) if brief_path else None
    sz = size_of(size)
    ctx = SP.draft(spec, sz)
    emb = spec.get("placements") if isinstance(spec.get("placements"), dict) else None
    placed = F.place(emb, ctx, spec["id"]) if emb else []
    pls = [p for p, _ in placed if p is not None]
    os.makedirs(out_dir, exist_ok=True)
    files = {}
    colours = palette_colours(spec, brief)
    for view in ("front", "back"):
        fl = FL.flat(ctx, view)
        sv = flat_svg(fl, colours, f"{spec['id']} {spec.get('title', '')}: {view}, size {sz.code}, as sewn",
                      embroidery_on_flat(ctx, fl, pls))
        base = os.path.join(out_dir, f"flat_{view}")
        open(base + ".svg", "w", encoding="utf-8").write(sv)
        cairosvg.svg2png(bytestring=sv.encode(), write_to=base + ".png", output_width=1400)
        files[f"flat_{view}"] = base + ".png"
    if emb:
        ed = os.path.join(out_dir, "embroidery")
        os.makedirs(ed, exist_ok=True)
        rows = []
        scales = {}
        for p, _ in placed:
            if p is not None:
                scales[p.key] = max(scales.get(p.key, 0.0), p.scale)
        for m in emb["motifs"]:
            mo = F.motif(m)
            th = m["threads"]
            prev = E.preview_svg(mo, threads=th)
            open(os.path.join(ed, f"{m['key']}_preview.svg"), "w", encoding="utf-8").write(prev)
            cairosvg.svg2png(bytestring=prev.encode(), write_to=os.path.join(ed, f"{m['key']}_preview.png"), output_width=900)
            s = scales.get(m["key"], 1.0)
            tr = E.transfer_svg(mo.transformed(s=s) if s != 1.0 else mo,
                                f"{m.get('name') or m['key']} (size {sz.code}, x{s:.2f})", threads=th)
            open(os.path.join(ed, f"{m['key']}_transfer_{sz.code}.svg"), "w", encoding="utf-8").write(tr)
            cairosvg.svg2pdf(bytestring=tr.encode(), write_to=os.path.join(ed, f"{m['key']}_transfer_{sz.code}.pdf"))
            for code, key, hx, stitch in E.thread_table(mo, threads=th):
                rows.append([m["key"], m["label"], key, code, hx, stitch])
            files[f"preview_{m['key']}"] = os.path.join(ed, f"{m['key']}_preview.png")
        with open(os.path.join(ed, "threads.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["motif", "label", "thread", "code", "hex", "stitch"])
            w.writerows(rows)
        files["threads"] = os.path.join(ed, "threads.csv")
    pr = RP.prompts(spec, ctx, placed, brief)
    open(os.path.join(out_dir, "render_prompts.md"), "w", encoding="utf-8").write(RP.markdown(spec, pr))
    files["render_prompts"] = os.path.join(out_dir, "render_prompts.md")
    draft = api.draft(dict(spec=spec, size=sz.code, strict=True))
    files["booklet"] = SB.write(spec, draft, files, emb, os.path.join(out_dir, "booklet.pdf"))
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("spec")
    ap.add_argument("--embroidery")
    ap.add_argument("--brief")
    ap.add_argument("--size", default="110")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    spec = json.load(open(a.spec, encoding="utf-8"))
    emb = json.load(open(a.embroidery, encoding="utf-8")) if a.embroidery else None
    try:
        files = write_all(spec, a.out, emb, a.brief, a.size)
    except SP.SpecError as e:
        for x in e.errs:
            print(x, file=sys.stderr)
        return 1
    for k, v in files.items():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

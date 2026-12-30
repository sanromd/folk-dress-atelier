"""Design brief: the client's own input for one design (designs/<slug>/brief.md + brief/).

The brief is the first file every skill and agent reads. It holds the wearer, occasion,
traditions, palette, garments, the client's own motifs, sketches and placements, what must be
kept or avoided, and how much freedom the designer has. Items carry a source tag:
[client], [client, chat DATE] or [proposal]. Client items win over research defaults;
safety rules win over client items (flagged, fixed, reason written under "Flags").

Commands (run from the project root; see dressgen/paths.py for DRESSGEN_PROJECT):
  python -m dressgen.brief new <slug> [--title T]   create designs/<slug>/brief.md and brief/
  python -m dressgen.brief check <slug> [--strict]  parse, list items, report flags (--strict: exit 1 on any flag)
  python -m dressgen.brief trace <slug>             trace every motif and sketch image
  python -m dressgen.brief palette <slug> [-k 6]    sample colours from each swatch photo

Only the standard library is needed for new and check; trace and palette need numpy and Pillow.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .paths import ENGINE_ROOT, PROJECT_ROOT

TEMPLATE = os.path.join(ENGINE_ROOT, "templates", "brief.md")
SECTIONS = ["Freedom", "Wearer", "Occasion", "Traditions", "Inspiration", "Palette", "Garments", "Motifs", "Sketches",
            "Placements", "Must keep", "Must avoid", "Fabrics and fibres", "Flags", "Open questions", "Change log"]
FREEDOM = ("strict", "guided", "open")
TAG_RE = re.compile(r"^-\s*\[(?P<tag>[^\]]+)\]\s*(?P<body>.*)$")
HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b")

# Safety rules (CLAUDE.md, EN 14682 recalled). Each check returns (rule, finding, fix).
RIBBON_MAX_CM = 35.0
HEM_CLEARANCE_MIN_CM = 15.0
SMALL_PART_MAX_HEIGHT_CM = 116.0   # "no small hard parts at size 110": applied up to 116 cm (inferred margin)


@dataclass
class Item:
    section: str
    tag: str            # "client", "client, chat 2026-12-29", "proposal", "flag: safety", ...
    key: str            # text before the first ":" in the body ("motif", "colour", ...)
    value: str          # text after it
    line: int           # 1-based line number in brief.md

    @property
    def is_client(self) -> bool:
        return self.tag.startswith("client")

    @property
    def is_proposal(self) -> bool:
        return self.tag.startswith("proposal")


@dataclass
class Brief:
    path: str
    title: str = ""
    items: List[Item] = field(default_factory=list)
    unknown_sections: List[str] = field(default_factory=list)

    @property
    def folder(self) -> str:
        return os.path.join(os.path.dirname(self.path), "brief")

    def get(self, section: str, key: Optional[str] = None) -> List[Item]:
        return [i for i in self.items if i.section == section and (key is None or i.key == key)]

    def first(self, section: str, key: str, default: str = "") -> str:
        got = self.get(section, key)
        return got[0].value if got else default

    @property
    def freedom(self) -> str:
        return self.first("Freedom", "level", "guided").split()[0].strip().lower() if self.get("Freedom", "level") else "guided"

    def measurements(self) -> Dict[str, float]:
        """height_cm and measurements_cm as a dict of floats (cm)."""
        out: Dict[str, float] = {}
        h = self.first("Wearer", "height_cm")
        if _num(h) is not None:
            out["height"] = _num(h)
        for part in self.first("Wearer", "measurements_cm").split(","):
            m = re.match(r"\s*([a-z_]+)\s+([0-9.]+)", part)
            if m:
                out[m.group(1)] = float(m.group(2))
        return out


def _num(s: str) -> Optional[float]:
    m = re.search(r"-?[0-9]+(?:\.[0-9]+)?", s or "")
    return float(m.group(0)) if m else None


def _strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)


def parse(path: str) -> Brief:
    text = _strip_comments(open(path, encoding="utf-8").read())
    b = Brief(path=path)
    section = ""
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith("# ") and not b.title:
            b.title = line[2:].replace("Design brief:", "").strip()
        elif line.startswith("## "):
            section = line[3:].strip()
            if section not in SECTIONS:
                b.unknown_sections.append(section)
        elif line.startswith("- ") and section:
            m = TAG_RE.match(line)
            tag, body = (m.group("tag").strip(), m.group("body").strip()) if m else ("untagged", line[2:].strip())
            key, _, value = body.partition(":")
            if not _:
                key, value = "", body
            b.items.append(Item(section, tag, key.strip().lower(), value.strip(), n))
    return b


def brief_path(slug: str) -> str:
    return os.path.join(PROJECT_ROOT, "designs", slug, "brief.md")


def new(slug: str, title: str = "") -> str:
    path = brief_path(slug)
    if os.path.exists(path):
        raise FileExistsError(f"{path} exists; edit it instead")
    os.makedirs(os.path.join(os.path.dirname(path), "brief"), exist_ok=True)
    text = open(TEMPLATE, encoding="utf-8").read().replace("<title>", title or slug, 1)
    open(path, "w", encoding="utf-8").write(text)
    return path


# ------------------------------------------------------------------ checks
@dataclass
class Flag:
    kind: str      # safety, brief, file
    item: str      # what it is about (section and line)
    finding: str
    fix: str

    def md(self) -> str:
        return f"- [flag: {self.kind}] {self.item}: {self.finding}; {self.fix}; status open"


def check(b: Brief) -> List[Flag]:
    flags: List[Flag] = []
    where = lambda i: f"{i.section} line {i.line}"
    # brief structure
    for s in b.unknown_sections:
        flags.append(Flag("brief", f"section '{s}'", "not a template section", "move its items to a template section or keep it as notes"))
    if b.freedom not in FREEDOM:
        flags.append(Flag("brief", "Freedom", f"level '{b.freedom}' unknown", "use strict, guided or open"))
    for i in b.items:
        if i.tag == "untagged" and i.section not in ("Flags", "Open questions", "Change log"):
            flags.append(Flag("brief", where(i), "item has no source tag", "start it with [client], [client, chat DATE] or [proposal]"))
    meas = b.measurements()
    if "height" not in meas:
        flags.append(Flag("brief", "Wearer", "no height_cm", "add the wearer's height, or a chart size, before drafting"))
    # colours
    for i in b.get("Palette", "colour"):
        if not HEX_RE.search(i.value):
            flags.append(Flag("brief", where(i), "colour has no #hex code", "add a hex code, or a swatch photo to sample"))
    # attached files
    base = os.path.dirname(b.path)
    for i in (b.get("Inspiration", "image") + b.get("Palette", "swatch") + b.get("Motifs", "motif")
              + b.get("Sketches", "sketch")):
        f = _file_in(i.value)
        if f and not os.path.exists(os.path.join(base, f)):
            flags.append(Flag("file", where(i), f"file {f} not found", f"put it in designs/<slug>/{f}"))
    for i in b.get("Motifs", "motif"):
        if _after(i.value, "width_mm") is None:
            flags.append(Flag("brief", where(i), "motif has no width_mm", "give the motif width in mm at the base size"))
    # safety (client items and proposals alike)
    height = meas.get("height", 110.0)
    for i in b.items:
        if i.section in ("Flags", "Change log", "Must avoid"):
            continue
        low = i.value.lower() + " " + i.key
        if "ribbon" in low:
            for v, unit in re.findall(r"([0-9]+(?:\.[0-9]+)?)\s*(cm|mm)\b", low):
                cm = float(v) / (10.0 if unit == "mm" else 1.0)
                if cm > RIBBON_MAX_CM:
                    flags.append(Flag("safety", where(i), f"ribbon {cm:g} cm is longer than {RIBBON_MAX_CM:g} cm",
                                      f"shorten to {RIBBON_MAX_CM:g} cm or less, or stitch it down along its length"))
        if re.search(r"\b(cord|drawstring|tie|ties|string)\b", low) and re.search(r"\b(neck|hood|collar|neckline)\b", low):
            flags.append(Flag("safety", where(i), "cord or tie at the neck (EN 14682, under 7 years: none)",
                              "replace with buttons, a placket or hook and eye"))
        if height <= SMALL_PART_MAX_HEIGHT_CM and re.search(r"\b(bead|beads|sequin|sequins|rhinestone|pompom|bell|bells)\b", low):
            flags.append(Flag("safety", where(i), f"small hard parts at height {height:g} cm",
                              "use embroidery in their place (counted stitch for bead bands), or sew each part on and pull-test it"))
        m = re.search(r"hem[_ ]clearance[_ a-z]*\s*([0-9.]+)\s*cm", low)
        if m and float(m.group(1)) < HEM_CLEARANCE_MIN_CM:
            flags.append(Flag("safety", where(i), f"hem {m.group(1)} cm above the floor (trip risk)",
                              f"shorten so the hem clears the floor by {HEM_CLEARANCE_MIN_CM:g} cm or more"))
    return flags


def _file_in(value: str) -> Optional[str]:
    m = re.search(r"(brief/[^\s,;]+\.[A-Za-z0-9]{2,5})", value)
    return m.group(1) if m else None


def _after(value: str, key: str) -> Optional[float]:
    m = re.search(key + r"\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)", value)
    return float(m.group(1)) if m else None


def _size_after(value: str) -> Optional[str]:
    m = re.search(r"at size\s*([0-9]+)", value)
    return m.group(1) if m else None


def report(b: Brief, flags: List[Flag]) -> str:
    client = sum(i.is_client for i in b.items)
    prop = sum(i.is_proposal for i in b.items)
    lines = [f"Brief: {b.title or os.path.basename(os.path.dirname(b.path))}", f"Freedom: {b.freedom}",
             f"Items: {len(b.items)} ({client} client, {prop} proposals not yet confirmed)"]
    meas = b.measurements()
    if meas:
        lines.append("Measurements (cm): " + ", ".join(f"{k} {v:g}" for k, v in meas.items()))
    for s in ("Palette", "Motifs", "Sketches", "Placements", "Must keep", "Must avoid"):
        got = b.get(s)
        if got:
            lines.append(f"{s}: {len(got)}")
    lines.append(f"Flags: {len(flags)}")
    lines += [f.md() for f in flags]
    return "\n".join(lines)


# ------------------------------------------------------------------ trace and palette
def trace_all(b: Brief, sizes=None) -> List[str]:
    from . import trace as T
    from .sizes import ORDER
    sizes = sizes or ORDER
    base = os.path.dirname(b.path)
    out_dir = os.path.join(base, "brief", "traced")
    written = []
    for i in b.get("Motifs", "motif"):
        f, w = _file_in(i.value), _after(i.value, "width_mm")
        if not f or w is None or not os.path.exists(os.path.join(base, f)):
            continue
        key = i.value.split(",")[0].strip() or os.path.splitext(os.path.basename(f))[0]
        k = int(_after(i.value, "colours") or 0) or None
        written += T.motif_transfers(os.path.join(base, f), key, w, out_dir, base_size=_size_after(i.value) or "110",
                                     sizes=sizes, n_colours=k)
    for i in b.get("Sketches", "sketch"):
        f, h = _file_in(i.value), _after(i.value, "height_mm")
        if not f or not os.path.exists(os.path.join(base, f)):
            continue
        name = os.path.splitext(os.path.basename(f))[0]
        written.append(T.sketch_svg(os.path.join(base, f), os.path.join(out_dir, f"{name}_traced.svg"), height_mm=h or 200.0))
    return written


def palette_lines(b: Brief, k: int = 6) -> List[str]:
    from . import trace as T
    base = os.path.dirname(b.path)
    lines = []
    for i in b.get("Palette", "swatch"):
        f = _file_in(i.value)
        if f and os.path.exists(os.path.join(base, f)):
            for hexv, share, thread in T.sample_palette(os.path.join(base, f), k):
                lines.append(f"- [proposal] colour: sampled from {f}, {hexv}, {share:.0%} of the photo, nearest thread {thread} (recalled DMC number, check on a card)")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m dressgen.brief", description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=["new", "check", "trace", "palette"])
    ap.add_argument("slug")
    ap.add_argument("--title", default="")
    ap.add_argument("-k", type=int, default=6, help="colours to sample from a swatch (palette)")
    ap.add_argument("--strict", action="store_true", help="check: exit 1 when the brief has any flag")
    a = ap.parse_args(argv)
    if a.command == "new":
        print("wrote", new(a.slug, a.title))
        return 0
    path = brief_path(a.slug)
    if not os.path.exists(path):
        print(f"no brief at {path}; run: python -m dressgen.brief new {a.slug}", file=sys.stderr)
        return 1
    b = parse(path)
    if a.command == "check":
        flags = check(b)
        print(report(b, flags))
        return 1 if a.strict and flags else 0
    if a.command == "trace":
        for f in trace_all(b):
            print("wrote", f)
        print("Traced files are approximations of the client's images: compare each with the original before use.")
        return 0
    if a.command == "palette":
        print("\n".join(palette_lines(b, a.k)) or "no swatch photo found")
        print("Add the lines you agree with to the Palette section; the client confirms them by changing [proposal] to [client].")
        return 0


if __name__ == "__main__":
    sys.exit(main())

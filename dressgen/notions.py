"""Notions as data, with the child-safety checks (atelier-studio plan 10.4, E2 task 2; CLAUDE.md safety rules).

A spec's `notions` is a list of objects (docs/spec.md):

    {"kind": "button", "name": "shirt button", "count": 6, "size_mm": 10, "hard": true, "use": "closure",
     "at": "back", "garment": "A"}

    {"kind": "ribbon", "name": "velvet ribbon", "count": 2, "size_mm": 10, "hard": false, "use": "decorative",
     "length_cm": 30, "free_end_cm": 25, "at": "hair"}

Checks, per size:
- no hard part except a sewn-on closure below HARD_PARTS_MIN_HEIGHT (no small hard parts at size 110; the engine's
  rule in sizes.hard_parts_ok, which the D1 hair clip and the D4 covered buttons follow). Buttons, hooks and eyes,
  snaps, and zips that close the garment are allowed, as on D1 to D4;
- no free end of a ribbon, tie, cord, or elastic longer than TIE_MAX (35 cm);
- no cord, tie, ribbon, or drawstring with a free end at the neck for a child up to 7 years (EN 14682), applied up
  to NECK_CORD_MAX_HEIGHT.
"""
from __future__ import annotations

import math

from .components import TIE_MAX
from .sizes import HARD_PARTS_MIN_HEIGHT, hard_parts_ok
from .strings import T

KINDS = ("button", "hook_eye", "snap", "zip", "elastic", "ribbon", "tie", "cord", "drawstring", "lace", "trim",
         "bias_tape", "interfacing", "thread", "bead", "sequin", "bell", "pompom", "clip", "other")
HARD_KINDS = ("button", "hook_eye", "snap", "zip", "bead", "sequin", "bell", "clip")   # hard whatever "hard" says
CLOSURE_KINDS = ("button", "hook_eye", "snap", "zip")
TIE_KINDS = ("ribbon", "tie", "cord", "drawstring", "elastic")
USES = ("closure", "decorative", "hair", "support")
PLACES = ("neck", "hood", "shoulder", "chest", "front", "back", "waist", "hip", "sleeve", "wrist", "hem", "hair",
          "other")
NECK = ("neck", "hood")
NECK_CORD_MAX_HEIGHT = 134.0   # cm: EN 14682 "young children" up to 7 years, up to 134 cm (recalled)
FIELDS = {"kind", "name", "count", "size_mm", "hard", "use", "length_cm", "free_end_cm", "at", "garment"}


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi


def validate(notions, garments=(), strict=True) -> list:
    """Problems with a spec's notions, as text codes. Without `strict`, a plain text line is kept (older specs)."""
    if notions is None:
        return []
    if not isinstance(notions, list) or len(notions) > 100:
        return [T("notion.list")]
    errs = []
    for i, n in enumerate(notions, 1):
        if isinstance(n, str) and not strict:
            continue
        if not isinstance(n, dict):
            errs.append(T("notion.item", n=i))
            continue
        for k in sorted(set(n) - FIELDS):
            errs.append(T("notion.key", n=i, key=str(k)))
        if n.get("kind") not in KINDS:
            errs.append(T("notion.kind", n=i, kinds=", ".join(KINDS)))
        if not isinstance(n.get("name"), str) or not 0 < len(n["name"]) <= 120:
            errs.append(T("notion.value", n=i, key="name"))
        if not (isinstance(n.get("count"), int) and not isinstance(n.get("count"), bool) and 1 <= n["count"] <= 500):
            errs.append(T("notion.value", n=i, key="count"))
        if not isinstance(n.get("hard"), bool):
            errs.append(T("notion.value", n=i, key="hard"))
        if n.get("use") not in USES:
            errs.append(T("notion.value", n=i, key="use"))
        if n.get("at") not in PLACES:
            errs.append(T("notion.value", n=i, key="at"))
        for key, hi in (("size_mm", 2000.0), ("length_cm", 1000.0), ("free_end_cm", 1000.0)):
            if key in n and not _num(n[key], 0.0, hi):
                errs.append(T("notion.value", n=i, key=key))
        if n.get("kind") in TIE_KINDS and "free_end_cm" not in n:
            errs.append(T("notion.free_end_missing", n=i))
        if "garment" in n and n["garment"] not in garments:
            errs.append(T("notion.value", n=i, key="garment"))
        if n.get("use") == "closure" and n.get("kind") not in CLOSURE_KINDS:
            errs.append(T("notion.value", n=i, key="use"))
    return errs


def is_hard(n) -> bool:
    return bool(n.get("hard")) or n.get("kind") in HARD_KINDS


def checks(notions, sz) -> list:
    """Safety checks of structured notions at one size: [(ok, text)], one line per rule that a notion touches."""
    items = [n for n in notions or [] if isinstance(n, dict)]
    if not items:
        return []
    out = []
    hard = [n for n in items if is_hard(n) and not (n.get("use") == "closure" and n.get("kind") in CLOSURE_KINDS)]
    if hard:
        ok = hard_parts_ok(sz)
        out.append((ok, T("notion.hard_parts", names=", ".join(n["name"] for n in hard), h=sz.height,
                          min=HARD_PARTS_MIN_HEIGHT)))
    ties = [n for n in items if n.get("kind") in TIE_KINDS]
    if ties:
        worst = max(float(n.get("free_end_cm", 0.0)) for n in ties)
        out.append((worst <= TIE_MAX + 1e-9, T("notion.free_end", cm=worst, max=TIE_MAX)))
    neck = [n for n in ties if n.get("at") in NECK and float(n.get("free_end_cm", 0.0)) > 0.0]
    if neck and sz.height <= NECK_CORD_MAX_HEIGHT:
        out.append((False, T("notion.neck_cord", names=", ".join(n["name"] for n in neck), h=NECK_CORD_MAX_HEIGHT)))
    return out


def line(n) -> str:
    """One English line for the notions list of the API (atelier-studio shows strings)."""
    if isinstance(n, str):
        return n
    parts = [f"{n['count']} × {n['name']}"]
    if n.get("size_mm"):
        parts.append(f"{float(n['size_mm']):g} mm")
    if n.get("length_cm"):
        parts.append(f"{float(n['length_cm']):g} cm")
    return str(T("notion.line", text=", ".join(parts), at=T(f"notion.at.{n['at']}")))

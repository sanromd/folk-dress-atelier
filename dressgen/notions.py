"""Notions as data, with the child-safety checks (atelier-studio plan 10.4, E2 task 2; CLAUDE.md safety rules).

A spec's `notions` is a list of objects (docs/spec.md, Notions):

    {"kind": "button", "name": "shirt button", "size_mm": 10, "hard": true, "use": "closure", "at": "back",
     "garment": "A"}                                      a closure's count may be left out: the draft gives it

    {"kind": "ribbon", "name": "hair ribbon", "count": 1, "size_mm": 15, "hard": false, "use": "hair",
     "length_cm": 30, "free_end_cm": 12, "at": "hair"}

The draft adds the notions its own pieces and steps need (`derived`): buttons and hooks from the closure marks of
each size, the petticoat elastic, and the lace of the petticoat hem and of sleeves with lace. Checks per size
(`checks`), on the spec's notions and the derived ones:
- hard parts: none below HARD_PARTS_MIN_HEIGHT except a closure that the draft has (sizes.hard_parts_ok, the rule
  the D1 hair clip and the D4 covered buttons follow); small parts (beads, sequins, bells, clips, pompoms) count as
  hard parts whatever `hard` says;
- free ends, measured untied from the tie point: a sash, tie, or ribbon at the waist, back, front, or hip at most
  TIE_MAX (35 cm, project rule inside EN 14682's 36 cm); a cord, drawstring, or elastic at most CORD_MAX (14 cm,
  EN 14682 decorative cords in the waist area, Danish Business Authority guidance); hair ribbons at most CORD_MAX up
  to NECK_CORD_MAX_HEIGHT; nothing hangs free at the hem, the neck, the hood, or the shoulder; no hard part on a
  free end;
- neck, hood, and shoulder: no cord, drawstring, or tie at any size (EN 14682 bars them up to 7 years; the engine
  applies it at every size);
- closure counts: a closure in the spec counts at least as many as the draft's marks; a closure counts as a closure
  (and not as a hard part) only up to the draft's marks of its kind on its garment, or one zip or SNAP_MAX snaps on
  a garment with a closure component;
- any notion with a free end is checked, whatever its kind; a kind `other` with a free end follows the cord limit.
"""
from __future__ import annotations

import math

from .components import TIE_MAX
from .sizes import HARD_PARTS_MIN_HEIGHT, hard_parts_ok
from .strings import T
from .embfmt import whole

KINDS = ("button", "hook_eye", "snap", "zip", "elastic", "ribbon", "tie", "cord", "drawstring", "lace", "trim",
         "bias_tape", "interfacing", "thread", "bead", "sequin", "bell", "pompom", "clip", "other")
HARD_KINDS = ("button", "hook_eye", "snap", "zip", "bead", "sequin", "bell", "clip", "pompom")   # hard or small parts
CLOSURE_KINDS = ("button", "hook_eye", "snap", "zip")
TIE_KINDS = ("ribbon", "tie", "cord", "drawstring", "elastic")
CORD_KINDS = ("cord", "drawstring", "elastic")
LENGTH_KINDS = TIE_KINDS + ("lace", "trim", "bias_tape")   # need free_end_cm (0 when sewn down)
USES = ("closure", "decorative", "hair", "support")
PLACES = ("neck", "hood", "shoulder", "chest", "front", "back", "waist", "hip", "sleeve", "wrist", "hem", "hair",
          "other")
NECK = ("neck", "hood", "shoulder")
CORD_MAX = 14.0               # cm (EN 14682 via the Danish Business Authority guidance, docs/research/references.md)
NECK_CORD_MAX_HEIGHT = 134.0  # cm: EN 14682 "young children" up to 7 years, up to 134 cm (recalled); hair ends
FIELDS = {"kind", "name", "count", "size_mm", "hard", "use", "length_cm", "free_end_cm", "at", "garment"}


def _num(v, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    if isinstance(v, float) and not math.isfinite(v):
        return False
    return lo <= v <= hi


def _text(v, n=120):
    if not (isinstance(v, str) and 0 < len(v.strip()) and len(v) <= n and v.isprintable()):
        return False
    try:
        v.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _in(v, options):
    return isinstance(v, str) and v in options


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
            errs.append(T("notion.key", n=i, key=str(k)[:40]))
        kind = n.get("kind")
        if not _in(kind, KINDS):
            errs.append(T("notion.kind", n=i, kinds=", ".join(KINDS)))
        if not _text(n.get("name")):
            errs.append(T("notion.value", n=i, key="name"))
        closure = n.get("use") == "closure"
        if ("count" in n or not closure) and not (whole(n.get("count")) and 1 <= n["count"] <= 500):
            errs.append(T("notion.value", n=i, key="count"))
        if type(n.get("hard")) is not bool:
            errs.append(T("notion.value", n=i, key="hard"))
        if not _in(n.get("use"), USES):
            errs.append(T("notion.value", n=i, key="use"))
        if not _in(n.get("at"), PLACES):
            errs.append(T("notion.value", n=i, key="at"))
        for key, hi in (("size_mm", 2000.0), ("length_cm", 1000.0), ("free_end_cm", 1000.0)):
            if key in n and not _num(n[key], 0.0, hi):
                errs.append(T("notion.value", n=i, key=key))
        if _in(kind, LENGTH_KINDS) and "free_end_cm" not in n:
            errs.append(T("notion.free_end_missing", n=i))
        if "garment" in n and not (isinstance(n["garment"], str) and n["garment"] in garments):
            errs.append(T("notion.value", n=i, key="garment"))
        if closure and (not _in(kind, CLOSURE_KINDS) or "garment" not in n):
            errs.append(T("notion.closure", n=i))
    return errs


def is_hard(n) -> bool:
    return n.get("hard") is True or n.get("kind") in HARD_KINDS


def derived(ctx) -> list:
    """The notions that the drafted pieces and steps need, for this size (counts and lengths from the draft)."""
    from .geom import polylen
    out = []
    for g in ctx.garments.values():
        pieces = g.pieces
        by_size = {}
        for p in pieces:
            for m in p.marks:
                if m[0] == "buttonhole":
                    mm = int(round(float(m[2]) * 10 - 2)) if len(m) > 2 else 10      # button = hole length - 2 mm
                    by_size[mm] = by_size.get(mm, 0) + 1
        for mm, cnt in sorted(by_size.items()):
            out.append(dict(kind="button", name="flat button", count=cnt, size_mm=mm, hard=True, use="closure",
                            at="waist" if g.kind == "skirt" else "back", garment=g.code, source="draft"))
        hooks = sum(1 for p in pieces for m in p.marks if m[0] == "hook")
        if hooks:
            out.append(dict(kind="hook_eye", name="hook and eye", count=hooks, hard=True, use="closure", at="front",
                            garment=g.code, source="draft"))
        if g.kind == "petticoat":
            out.append(dict(kind="elastic", name="elastic for the casing", count=1, size_mm=20, hard=False,
                            use="support", at="waist", length_cm=round(ctx.sz.waist - 4.0 + 2.0, 1), free_end_cm=0,
                            garment=g.code, source="draft"))
            lace = g.comps["skirt"][1].get("lace")
            hem = next((p for p in pieces if p.code.endswith("-2")), None)
            if lace and hem is not None and any(e.name == "bottom" for e in hem.edges):
                L = polylen(hem.edge("bottom").pts) * hem.cut_rec.n
                out.append(dict(kind="lace", name="lace for the petticoat hem", count=1,
                                size_mm=float(lace) * 10, hard=False, use="decorative", at="hem",
                                length_cm=round(L + 4.0), free_end_cm=0, garment=g.code, source="draft"))
        sl = g.comps.get("sleeve")
        band = next((p for p in pieces if p.code.endswith("-4")), None)
        if sl and sl[1].get("lace") is True and band is not None and any(e.name == "top" for e in band.edges):
            L = 2 * polylen(band.edge("top").pts)          # two sleeves; the seam allowances are the overlap
            out.append(dict(kind="lace", name="lace edge for the sleeve bands", count=1, hard=False, use="decorative",
                            at="sleeve", length_cm=round(L + 4.0), free_end_cm=0, garment=g.code, source="draft"))
    return out


SNAP_MAX = 12        # snaps on one garment that count as its closure when the draft has no snap marks (inferred)


def _need(draft_items, n) -> int:
    """How many of this closure the draft has on that garment (from its marks)."""
    return sum(int(d["count"]) for d in draft_items if d["garment"] == n.get("garment") and d["kind"] == n.get("kind"))


def _closure_ok(n, items, draft_items, ctx) -> bool:
    """A closure in the spec that the draft has. Counted over every closure of the spec on that garment and of that
    kind: no more than the draft's marks of that kind; or, on a garment with a closure component and no closure
    marks, one zip or at most SNAP_MAX snaps in all. Any other hard part is a hard part for the size rule."""
    if ctx is None or n.get("use") != "closure" or n.get("kind") not in CLOSURE_KINDS:
        return False
    g = ctx.garments.get(n.get("garment"))
    if g is None:
        return False
    same = [x for x in items if x.get("use") == "closure" and x.get("garment") == n.get("garment") and x.get("kind") == n["kind"]]
    need = _need(draft_items, n)
    total = sum(int(x["count"]) if whole(x.get("count")) and 1 <= x["count"] <= 500 else need or 1 for x in same)
    if need:
        return total <= need
    if any(d["garment"] == g.code and d.get("use") == "closure" for d in draft_items):
        return False                  # the garment closes with its own marks (buttons, hooks): no zip or snaps too
    c = g.comps.get("closure")
    if not (c and c[0].type != "none"):
        return False
    return (n["kind"] == "zip" and total <= 1) or (n["kind"] == "snap" and total <= SNAP_MAX)


def _free(n) -> float:
    v = n.get("free_end_cm", 0.0)
    return float(v) if _num(v, 0.0, 1e6) else 0.0


def checks(notions, sz, ctx=None) -> list:
    """Safety checks at one size: [(ok, text)], one line per rule that a notion touches. With ctx, the draft's own
    notions are checked too, and each closure of the spec against the draft's count. Items that fail validation
    (a count or a free end of the wrong type) are read as zero, so the checks never raise."""
    items = [n for n in notions or [] if isinstance(n, dict) and isinstance(n.get("name"), str)]
    draft_items = derived(ctx) if ctx is not None else []
    if not items:
        return []            # the draft's own notions pass by construction (the golden checks of D1 to D4 stay)
    out = []
    allitems = items + draft_items
    hard = [n for n in items if is_hard(n) and not _closure_ok(n, items, draft_items, ctx)]
    if hard:
        out.append((hard_parts_ok(sz), T("notion.hard_parts", names=", ".join(n["name"] for n in hard), h=sz.height,
                                          min=HARD_PARTS_MIN_HEIGHT)))
    ties = [n for n in items if n.get("kind") in LENGTH_KINDS or _free(n) > 0]   # the draft's own are sewn down
    bad = []
    for n in ties:
        free = _free(n)
        at = n.get("at")
        if free <= 0:
            continue
        hair = at == "hair" or n.get("use") == "hair"
        if at in NECK or at == "hem" or is_hard(n):
            bad.append((n, 0.0))
        elif n.get("kind") in CORD_KINDS or n.get("kind") == "other" or (hair and sz.height <= NECK_CORD_MAX_HEIGHT):
            if free > CORD_MAX + 1e-9:
                bad.append((n, CORD_MAX))
        elif free > TIE_MAX + 1e-9:
            bad.append((n, TIE_MAX))
    if ties:
        worst = max(_free(n) for n in ties)
        names = ", ".join(f"{n['name']} (at most {lim:g} cm)" for n, lim in bad)
        out.append((not bad, T("notion.free_end", cm=worst, names=names or "none")))
    neck = [n for n in allitems if n.get("at") in NECK and n.get("kind") in ("cord", "drawstring", "tie")]
    if neck:
        out.append((False, T("notion.neck_cord", names=", ".join(n["name"] for n in neck))))
    for n in items:
        if n.get("use") == "closure" and whole(n.get("count")) and ctx is not None:
            need = _need(draft_items, n)
            if need and int(n["count"]) < need:
                out.append((False, T("notion.count", name=n["name"], n=int(n["count"]), need=need)))
    return out


def items_for(spec_notions, ctx) -> list:
    """The notions of a draft: the spec's (a closure without a count takes the draft's count), then the draft's own
    that no closure of the spec names (same kind and garment). Each carries "source": spec or draft."""
    draft_items = derived(ctx)
    out = []
    for n in spec_notions if isinstance(spec_notions, list) else []:
        if not isinstance(n, dict):
            continue
        n = dict(n, source="spec")
        if whole(n.get("count")):
            n["count"] = int(n["count"])
        elif n.get("use") == "closure":
            n["count"] = _need(draft_items, n) or 1
        out.append(n)
    named = {(n.get("kind"), n.get("garment")) for n in out if n.get("use") == "closure"}
    out += [d for d in draft_items if (d["kind"], d["garment"]) not in named]
    return out


def line(n) -> str:
    """One English line for the notions list of the API (atelier-studio shows strings)."""
    if isinstance(n, str):
        return n
    parts = [f"{int(n['count'])} × {n['name']}" if whole(n.get("count")) else n["name"]]
    if n.get("size_mm"):
        parts.append(f"{float(n['size_mm']):g} mm")
    if n.get("length_cm"):
        parts.append(f"{float(n['length_cm']):g} cm")
    if n.get("free_end_cm"):
        parts.append(f"free end {float(n['free_end_cm']):g} cm")
    return str(T("notion.line", text=", ".join(parts), at=T(f"notion.at.{n['at']}")))

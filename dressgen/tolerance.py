"""Tolerance stack-up (atelier-studio plan, section 5.4).

Each process step has a stated tolerance. For every measure that must fit, the engine adds up the steps that can
change it and compares the sum with the margin the design leaves:

- girths that must fit (chest, waist, hip): each seam that crosses the girth moves both pieces, so it changes the
  girth by twice the stitching error (one term per seam); each seam has two cut edges (one cutting term each); the
  print or projector scale changes the whole girth. Basis: root-sum-square (independent errors), compared with the
  ease (finished minus body).
- openings that pass over the head or the shoulders: an offset d of the opening edge changes its perimeter by about
  2 pi d (cutting and stitching of the finished edge), each seam that crosses the opening adds twice the stitching
  error, and the scale changes the perimeter. Basis: worst case (the plan's rule for the head), compared with the
  margin over the requirement (head + 5 cm, or chest + 4 cm).

Proposed tolerances (inferred, plan 5.4): drafting 0.1 mm, print scale 0.5 mm per 100 mm, projector 1 mm per
100 mm, cutting 2 mm, stitching 3 mm.
"""
from __future__ import annotations

import math

from .strings import T

STEPS = {"drafting": 0.01, "print": 0.005, "projector": 0.01, "cutting": 0.2, "stitching": 0.3}   # cm, or cm per cm


def _terms(kind, size_cm, seams, output, cut_opening=False):
    t = [("drafting", 1, STEPS["drafting"])]
    t.append((output, 1, size_cm * STEPS[output]))
    if kind == "girth":
        if seams:
            t.append(("cutting", 2 * seams, STEPS["cutting"]))
            t.append(("stitching", seams, 2 * STEPS["stitching"]))
    else:
        if not cut_opening:      # an opening that is stitched first and cut after (huipil) has no cutting error
            t.append(("cutting", 1, 2 * math.pi * STEPS["cutting"]))
        t.append(("stitching", 1, 2 * math.pi * STEPS["stitching"]))
        if seams:
            t.append(("stitching_seams", seams, 2 * STEPS["stitching"]))
    return t


def min_opening(required, crossing_seams=0, cut_opening=False):
    """Smallest opening perimeter whose worst-case stack-up still leaves `required` (cm), for print or projector
    output (the larger scale tolerance), so a drafted opening passes the stack-up whatever the output."""
    terms = _terms("opening", 0.0, crossing_seams, "projector", cut_opening)
    a = sum(n * e for _, n, e in terms)
    return (required + a) / (1.0 - STEPS["projector"])


def stack(ctx, output="print"):
    """Rows for every girth and opening of the outfit."""
    rows = []
    for gth in ctx.girths:
        terms = _terms("girth", gth["finished"], gth["seams"], output)
        worst = sum(n * e for _, n, e in terms)
        rss = math.sqrt(sum(n * e * e for _, n, e in terms))
        margin = gth["finished"] - gth["body"]
        rows.append(dict(garment=gth["garment"], measure=gth["measure"], basis="rss", nominal_cm=gth["finished"],
                         required_cm=gth["body"], margin_cm=margin, worst_cm=worst, rss_cm=rss, ok=margin >= rss,
                         terms=[dict(step=s, count=n, each_cm=e) for s, n, e in terms],
                         text=T("tolerance.girth", measure=T(f"ease.{gth['measure']}"), margin=margin, rss=rss, worst=worst)))
    for op in ctx.openings:
        terms = _terms("opening", op["perimeter"], op["crossing_seams"], output, op.get("cut_opening", False))
        worst = sum(n * e for _, n, e in terms)
        rss = math.sqrt(sum(n * e * e for _, n, e in terms))
        margin = op["perimeter"] - op["required"]
        rows.append(dict(garment=op["garment"], measure=op["kind"], basis="worst", nominal_cm=op["perimeter"],
                         required_cm=op["required"], margin_cm=margin, worst_cm=worst, rss_cm=rss, ok=margin >= worst,
                         terms=[dict(step=s, count=n, each_cm=e) for s, n, e in terms],
                         text=T(f"tolerance.{op['kind']}", margin=margin, worst=worst, req=op["required"])))
    return rows

"""JSON entry point of the engine (atelier-studio plan, section 4.4).

One function takes a JSON request and returns a JSON draft, so the browser worker (Pyodide), a later HTTP
service, and the command line call the same code:

    python -m dressgen.api < request.json > draft.json
    python -m dressgen.api --meta > meta.json

Request (all lengths in cm):
    {"design": "D1",
     "size": "110",                      optional: a chart height (sizes.CHART_ROWS); omit it for own measurements
     "measurements": {"chest": 61, ...}, optional with a size (values replace the chart values), required without
     "equipment": {"machine": true, "overlocker": true, "coverstitch": false, "hand": true},
     "fabrics": {"<fabric name>": {"width_cm": 150, "shrinkage_pct": 3}},
     "default_fabric_width_cm": 140,     optional: width for every fabric not listed in "fabrics"
     "strict": true}                     optional with "spec": a code for every value out of range, invalid choice,
                                         and unknown key, in place of clamping (spec.validate)

Every text in the answer is {"code": ..., "values": {...}}; strings_en() gives the English table. Errors come
back as {"api": 1, "error": {"code": ..., "values": ...}}, never as an exception.
"""
from __future__ import annotations

import json
import math
import sys

from . import checks as CK
from . import designs as DZ
from . import layout as LY
from . import sewing as SW
from .blocks import skirt_length
from .geom import polylen, sa_summary
from .placement import placements
from . import flat as FL
from . import notions as NO
from . import spec as SP
from . import steps as ST
from . import tolerance as TL
from .seamstress import SEAM_FINISH
from .sizes import CHART_ROWS, MEASUREMENTS, RANGES, SIZES, Size, chart_size, check, custom_size
from .strings import T, i18next, to_json, table
from .web import MOTIFS     # motifs with a 1:1 transfer for any size (web.transfer)

API_VERSION = 1
ENGINE_VERSION = "0.3.0"
OPTIONAL = ("neck", "upper_arm", "wrist", "head", "skirt_length")
REQUIRED = [k for k, _, req, _ in MEASUREMENTS if req]


def _r(v, n=4):
    return round(float(v), n)


def _pts(pts):
    return [[_r(x), _r(y)] for x, y in pts]


def _error(code, **values):
    return {"api": API_VERSION, "error": to_json(T(code, **values))}


def _size(req):
    """(Size, {key: source}) from the request, or raises KeyError / ValueError with a text code."""
    given = {k: float(v) for k, v in (req.get("measurements") or {}).items() if v not in (None, "", 0)}
    size = req.get("size")
    src = {}
    if size is not None:
        sz = chart_size(size, extra={k: v for k, v in given.items() if k in OPTIONAL})
        base = {k: getattr(sz, k) for k in REQUIRED}
        base.update({k: v for k, v in given.items() if k in REQUIRED})
        sz = Size(sz.code if not any(k in given for k in REQUIRED) else "custom", sz.us_label,
                  *[base[k] for k in ("height", "chest", "waist", "hip", "back_waist", "arm", "outside_leg", "shoulder")],
                  extra=sz.extra)
        for k in REQUIRED:
            src[k] = "user" if k in given else "size_table"
    else:
        missing = [k for k in REQUIRED if k not in given]
        if missing:
            raise ValueError(missing[0])
        sz = custom_size(**given)
        for k in REQUIRED:
            src[k] = "user"
    for k in OPTIONAL:
        src[k] = "user" if k in given else ("default" if k == "skirt_length" else "estimate")
    return sz, src


def measurement_report(sz, src):
    out = {}
    for k, _, req, _ in MEASUREMENTS:
        v = skirt_length(sz) if k == "skirt_length" else getattr(sz, k)
        out[k] = dict(value=_r(v, 3), source=src[k], required=req, label=T(f"measure.{k}.label"),
                      how=T(f"measure.{k}.how"))
    return out


def piece_json(p, groups, types):
    edges = []
    for e in p.edges:
        edges.append(dict(name=e.name, label=T(f"edge.{e.name}"), pts=_pts(e.pts), sa=e.sa, fold=e.fold,
                          length=_r(polylen(e.pts)), seam=types[(p.code, e.name)],
                          notches=[dict(n, pos=[_r(d) for d in n["pos"]], marks=[[_r(c) for c in m] for m in n["marks"]])
                                   for n in SW.notch_json(e, groups[(p.code, e.name)])]))
    cut = p.cut_outline()
    xs, ys = [x for x, _ in cut], [y for _, y in cut]
    g = ang = None
    if p.grain:
        (x0, y0), (x1, y1) = p.grain
        g, ang = _pts(p.grain), _r(math.degrees(math.atan2(y1 - y0, x1 - x0)))
    nap = "one_way" if "velvet" in p.fabric.lower() else "none"   # inferred rule: pile fabrics are cut one way
    return dict(code=p.code, name=p.name, garment=p.garment, fabric=p.fabric, fabric_role=p.fabric_role,
                cut=dict(p.cut_rec.json(), nap=nap, text=p.cut), note=p.note or None, sa_summary=sa_summary(p),
                bounds=[_r(min(xs)), _r(min(ys)), _r(max(xs)), _r(max(ys))], sewing=_pts(p.outline()),
                cutting=_pts(cut), grain=g, grain_angle=ang, edges=edges,
                lines=[dict(style=s, pts=_pts(q)) for s, q in p.lines],
                marks=[dict(kind=m[0], x=_r(m[1][0]), y=_r(m[1][1]),
                            **({"diameter" if m[0] == "dot" else "length": _r(m[2])} if len(m) > 2 else {}))
                       for m in p.marks],
                labels=[dict(text=t, x=_r(q[0]), y=_r(q[1]), size=s) for t, q, s in p.labels])


def draft(req: dict) -> dict:
    """Draft an example design (`design`) or a spec (`spec`) for a size or for own measurements. Returns a
    JSON-ready dict."""
    spec_in = req.get("spec")
    did = req.get("design")
    if spec_in is None:
        if did not in DZ.DESIGNS:
            return _error("flag.design_unknown", design=str(did))
        sp = SP.load(did)
    else:
        sp = spec_in
        errs = SP.validate(sp, strict=bool(req.get("strict")))
        if errs:
            return {"api": API_VERSION, "error": to_json(errs[0]), "errors": to_json(errs)}
        did = sp["id"]
    try:
        sz, src = _size(req)
    except KeyError:
        return _error("flag.size_unknown", size=str(req.get("size")))
    except ValueError as e:
        return _error("flag.missing_measurement", key=str(e))
    eq = dict(SW.DEFAULT_EQUIPMENT)
    eq.update({k: bool(v) for k, v in (req.get("equipment") or {}).items()})
    D = DZ.DESIGNS.get(did) if spec_in is None else None
    ctx = SP.draft(sp, sz)
    ps = ctx.pieces
    flags = []
    pl_codes = {}
    from . import embfmt
    if isinstance(sp.get("placements"), dict):
        pls = []
        for pl, codes in embfmt.place(sp["placements"], ctx, did):
            if pl is not None:
                pls.append(pl)
                pl_codes[id(pl)] = codes
            else:
                flags += [dict(severity="error", text=c) for c in codes]
    else:
        pls = placements(sp["placements"], sz.code, ps, sz) if sp.get("placements") else []
    seams, groups, seam_flags = SW.seams_and_notches(ps, ctx.joins)
    types = {(p.code, e.name): SW.seam_type(p, e, eq) for p in ps for e in p.edges}
    design_fabrics = D["fabrics"] if D else [tuple(f) for f in sp.get("fabrics", [])]
    lay = LY.yardage(ps, {pl.piece for pl in pls}, design_fabrics, fabrics=req.get("fabrics"),
                     default_width=req.get("default_fabric_width_cm"))
    flags = list(seam_flags) + SW.seam_check_flags(ps, types) + flags
    for f, v in lay.items():
        if v["width_source"] == "guess":
            flags.append(dict(severity="info", text=T("flag.fabric_width_guess", fabric=f, w=v["width_cm"])))
    if not D and any(isinstance(n, str) for n in sp.get("notions", [])):
        flags.append(dict(severity="warning", text=T("flag.notions_text")))
    for k, s in src.items():
        if s == "estimate":
            flags.append(dict(severity="info", text=T("flag.measurement_estimate", key=T(f"measure.{k}.label"),
                                                      v=getattr(sz, k))))
    counts = {}
    for p in ps:
        counts.setdefault(p.fabric, []).append(dict(piece=p.code, layer="self", copies=p.cut_rec.n))
        if p.cut_rec.lining:
            counts.setdefault(LY.lining_fabric(design_fabrics, p.fabric), []).append(
                dict(piece=p.code, layer="lining", copies=p.cut_rec.lining))
        if p.cut_rec.interfacing:
            inter = next((q.fabric for q in ps if q.fabric_role == "interfacing"), None)
            if inter:
                counts.setdefault(inter, []).append(dict(piece=p.code, layer="interfacing", copies=p.cut_rec.interfacing))
    seam_checks = CK.seam_checks(ctx)
    steps = ST.assembly(ctx, types, groups)
    output = req.get("output") if req.get("output") in ("print", "projector") else "print"
    meta_d = dict(id=did, title=sp.get("title", did), slug=(D or {}).get("slug", ""), countries=(D or {}).get("countries", []))
    out = dict(
        api=API_VERSION, engine=ENGINE_VERSION,
        design=meta_d,
        spec=sp,
        size=sz.code, equipment=eq,
        measurements=measurement_report(sz, src),
        warnings=check(sz) if sz.code not in SIZES else [],
        checks=[dict(ok=bool(ok), text=t) for ok, t in CK.run(ctx)],
        seam_checks=seam_checks,
        flags=flags,
        pieces=[piece_json(p, groups, types) for p in ps],
        seams=[dict(s, length_a=_r(s["length_a"]), length_b=_r(s["length_b"]), diff=_r(s["diff"])) for s in seams],
        ease=[{k: (_r(v, 3) if isinstance(v, float) else v) for k, v in r.items()} for r in SW.ease_rows(ctx)],
        tolerances=[{k: (_r(v, 3) if isinstance(v, float) else v) for k, v in r.items()}
                    for r in TL.stack(ctx, output)],
        fabric=[dict(fabric=f, width_cm=v["width_cm"], width_source=v["width_source"], shrinkage_pct=v["shrinkage_pct"],
                     length_cm=v["length_cm"], buy_m=v["buy_m"], contingency=LY.CONTINGENCY, gap_cm=LY.GAP,
                     frame_cm=LY.FRAME, pieces=counts.get(f, [])) for f, v in lay.items()],
        placements=[dict(piece=pl.piece, key=pl.key, kind=pl.kind, scale=float(pl.scale), fits=bool(pl.fits),
                         mirror=bool(pl.mirror), anchor=pl.anchor or None, repeat=pl.repeat or None, note=pl.note or None,
                         transfer=pl.key in MOTIFS or id(pl) in pl_codes,
                         **({"checks": [dict(severity="error" if c.code in embfmt.ERRORS else "warning", text=c)
                                        for c in pl_codes[id(pl)]]} if id(pl) in pl_codes else {}))
                    for pl in pls],
        assembly=steps,
        assembly_checks=ST.checks(ctx, types, steps),
        flat=FL.flat(ctx),
        flat_back=FL.flat(ctx, "back"),
        notions=DZ.notions(did, sz, ps) if D else [NO.line(n) for n in (
            [n for n in sp.get("notions") or [] if isinstance(n, str)] + NO.items_for(sp.get("notions") or [], ctx))],
        notion_items=[] if D else NO.items_for(sp.get("notions") or [], ctx),
    )
    return to_json(out)


def components() -> dict:
    """The component catalogue (garment kinds, slots, components with parameters and ranges)."""
    return to_json(SP.catalogue())


def example_spec(design_id: str) -> dict:
    """The spec of an example design (D1 to D4), to start a new design from."""
    return SP.load(design_id)


def meta() -> dict:
    """What the app needs before it drafts: designs, measurement fields, chart rows, equipment, seam types."""
    return to_json(dict(
        api=API_VERSION, engine=ENGINE_VERSION,
        designs=[dict(id=k, title=v["title"], countries=v["countries"], slug=v["slug"]) for k, v in DZ.DESIGNS.items()],
        measurements=[dict(key=k, required=r, label=T(f"measure.{k}.label"), how=T(f"measure.{k}.how"),
                           range=list(RANGES.get(k, ()))) for k, _, r, _ in MEASUREMENTS],
        chart=dict(source="Ottobre design size charts (pre-schoolers 92-122 cm, girls 128-170 cm)",
                   columns=["chest", "waist", "hip", "back_waist", "arm", "outside_leg", "shoulder"],
                   rows={str(h): list(v) for h, v in CHART_ROWS.items()},
                   # engine estimates for the measurements that are not in the charts (inferred formulas, sizes.Size)
                   estimates={str(h): {k: getattr(chart_size(h), k) for k in ("neck", "upper_arm", "wrist", "head")}
                              for h in CHART_ROWS}),
        sizes=list(SIZES),
        equipment=[dict(key=k, default=v, label=T(f"equipment.{k}")) for k, v in SW.DEFAULT_EQUIPMENT.items()],
        seam_types=[dict(key=k, needs=sorted(v[0]) if v[0] else [], min_sa_cm=v[1], fallbacks=v[2],
                         name=T(f"seam.{k}.name")) for k, v in SW.SEAM_TYPES.items()],
        seam_finishes=[dict(garment=T(f"finish.{i}.garment"), text=T(f"finish.{i}.text"))
                       for i in range(1, len(SEAM_FINISH) + 1)],
    ))


def strings_en() -> dict:
    """The English table as an i18next namespace (nested keys)."""
    return i18next(table())


def render(obj):
    """English text of a {"code", "values"} object from the API (for tests and the command line)."""
    from .strings import render as _render
    if isinstance(obj, dict) and "code" in obj and "values" in obj:
        return _render(obj["code"], {k: _value(v) for k, v in obj["values"].items()})
    return obj


def _value(v):
    if isinstance(v, dict) and "code" in v:
        return render(v)
    if isinstance(v, list):
        return [_value(x) for x in v]
    return v


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--meta" in argv:
        out = meta()
    elif "--strings" in argv:
        out = strings_en()
    elif "--components" in argv:
        out = components()
    else:
        out = draft(json.load(sys.stdin))
    json.dump(out, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")
    return 1 if "error" in out else 0


if __name__ == "__main__":
    sys.exit(main())

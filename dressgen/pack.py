"""Design pack and design result, version 1 (atelier-studio plan 10.4; docs/pack.md).

The app writes a design pack (.zip) from a project; an agent with the atelier designs from it and writes a design
result (.zip); the app imports the result and drafts it with its own engine in strict mode. Both archives are
untrusted input: this module accepts only the layout below, the listed media types, and files whose SHA-256 match
the manifest, within size limits.

    python -m dressgen.pack check <pack.zip | result.zip | folder> [--pack pack.zip] [--grid]
    python -m dressgen.pack open <pack.zip> [--slug SLUG]          unpack into designs/<slug>/ and check the brief
    python -m dressgen.pack result <folder> --pack pack.zip --agent NAME --out result.zip

`check` returns every problem as a text code (exit 1 when any is an error). With `--pack`, a result is checked
against its pack (id, manifest hash, number of variants, client items of the brief). With `--grid`, every variant
is drafted in strict mode on the size grid and every failing check and embroidery check is an error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
import zipfile

from .strings import T

PACK_FORMAT, RESULT_FORMAT = "atelier-design-pack", "atelier-design-result"
VERSION = 1
MAX_FILES, MAX_FILE, MAX_TOTAL, MAX_PIXELS = 200, 25 * 2 ** 20, 200 * 2 ** 20, 40_000_000
MAX_VARIANTS = 3
GRID = [str(h) for h in range(104, 141, 6)] + ["152"]
MEDIA = {".json": "application/json", ".md": "text/markdown", ".png": "image/png", ".jpg": "image/jpeg",
         ".jpeg": "image/jpeg"}
NAME = r"[a-z0-9][a-z0-9_-]{0,63}"
PACK_PATHS = [r"request\.json", r"brief\.md", rf"brief/(?:{NAME}/)*{NAME}\.png", r"project\.json",
              r"catalogue/(components\.json|spec\.md|embroidery\.md|strings_en\.json)", r"LICENCES\.md", r"AGENT\.md"]
RESULT_PATHS = [r"brief\.md", r"references\.md", r"variants/[1-3]/(spec\.json|embroidery\.json|design\.md|review\.md)",
                rf"variants/[1-3]/renders/(?:{NAME}\.(png|jpg|jpeg)|differences\.md)"]
PACK_NEEDS = ["request.json", "brief.md", "project.json", "catalogue/components.json", "catalogue/spec.md",
              "catalogue/embroidery.md", "catalogue/strings_en.json", "LICENCES.md", "AGENT.md"]
VARIANT_NEEDS = ["spec.json", "design.md", "review.md"]
REVIEWS = ("seamstress_consultant", "design_critic")
REVIEW_HEADINGS = {"seamstress_consultant": "seamstress-consultant", "design_critic": "design-critic"}
KINDS = ("dress", "blouse", "vest", "overblouse", "skirt", "petticoat", "sash", "band")
HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(os.path.dirname(HERE), "templates", "pack")


# ================================================================================================ schemas
def _files_schema():
    return {"type": "array", "minItems": 1, "maxItems": MAX_FILES, "items": {
        "type": "object", "additionalProperties": False, "required": ["path", "sha256", "media_type", "bytes"],
        "properties": {"path": {"type": "string", "maxLength": 200}, "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                       "media_type": {"enum": sorted(set(MEDIA.values()))},
                       "bytes": {"type": "integer", "minimum": 0, "maximum": MAX_FILE}}}}


def schemas() -> dict:
    base = "https://github.com/sanromd/folk-dress-atelier/data/api/schema/"
    commit = {"type": "string", "pattern": "^[0-9a-f]{7,40}$"}
    pack = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": base + "pack-1.json",
            "title": "Design pack 1: manifest.json (docs/pack.md)", "type": "object", "additionalProperties": False,
            "required": ["format", "pack_version", "pack_id", "created", "app_version", "engine_commit", "spec_version",
                         "embroidery_version", "catalogue_sha256", "files"],
            "properties": {"format": {"const": PACK_FORMAT}, "pack_version": {"const": VERSION},
                           "pack_id": {"type": "string", "pattern": "^[A-Za-z0-9-]{8,64}$"},
                           "created": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}(T[0-9:.]+Z?)?$"},
                           "app_version": {"type": "string", "maxLength": 40}, "engine_commit": commit,
                           "spec_version": {"const": 1}, "embroidery_version": {"const": 1},
                           "catalogue_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"}, "files": _files_schema()}}
    meas = {"type": "object", "additionalProperties": False, "required": ["value", "source", "status"],
            "properties": {"value": {"type": "number", "minimum": 10, "maximum": 250},
                           "source": {"enum": ["tape", "chart", "estimate", "scan"]},
                           "status": {"enum": ["confirmed", "not_confirmed"]}}}
    request = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": base + "pack-request-1.json",
               "title": "Design pack 1: request.json (docs/pack.md)", "type": "object", "additionalProperties": False,
               "required": ["garment_kinds", "variants", "wearer", "embroidery", "renders", "repository_images"],
               "properties": {"garment_kinds": {"type": "array", "minItems": 1, "items": {"enum": list(KINDS)}},
                              "variants": {"type": "integer", "minimum": 1, "maximum": MAX_VARIANTS},
                              "wearer": {"type": "object", "additionalProperties": False, "required": ["label"],
                                         "properties": {"label": {"const": "Wearer 1"},
                                                        "chart_height_cm": {"type": "integer", "minimum": 92, "maximum": 170},
                                                        "measurements": {"type": "object", "additionalProperties": meas}}},
                              "embroidery": {"enum": ["none", "hand", "machine"]},
                              "renders": {"type": "boolean"}, "repository_images": {"type": "boolean"},
                              "description": {"type": "string", "maxLength": 4000}}}
    result = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": base + "result-1.json",
              "title": "Design result 1: manifest.json (docs/pack.md)", "type": "object", "additionalProperties": False,
              "required": ["format", "result_version", "pack_id", "pack_manifest_sha256", "engine_commit", "agent",
                           "variants", "files"],
              "properties": {"format": {"const": RESULT_FORMAT}, "result_version": {"const": VERSION},
                             "pack_id": {"type": "string", "pattern": "^[A-Za-z0-9-]{8,64}$"},
                             "pack_manifest_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                             "engine_commit": commit, "agent": {"type": "string", "minLength": 1, "maxLength": 80},
                             "variants": {"type": "array", "minItems": 1, "maxItems": MAX_VARIANTS, "items": {
                                 "type": "object", "additionalProperties": False, "required": ["n", "reviews"],
                                 "properties": {"n": {"type": "integer", "minimum": 1, "maximum": MAX_VARIANTS},
                                                "reviews": {"type": "object", "additionalProperties": False,
                                                            "required": list(REVIEWS),
                                                            "properties": {r: {"enum": ["done", "not_done"]} for r in REVIEWS}}}}},
                             "files": _files_schema()}}
    return {"pack-1.json": pack, "pack-request-1.json": request, "result-1.json": result}


def _validator(name):
    import jsonschema
    return jsonschema.Draft202012Validator(schemas()[name])


def _schema_codes(obj, name, where) -> list:
    return [T("pack.schema", file=where, detail=_short(e)) for e in _validator(name).iter_errors(obj)]


def _short(e):
    path = "/".join(str(p) for p in e.absolute_path)
    return (f"{path}: " if path else "") + e.message[:160]


# ================================================================================================ reading
class Archive:
    """The files of a pack or result, from a .zip or a folder, as {path: bytes}. Refuses an unsafe path, a link, too
    many files, or too many bytes (codes in .errors)."""

    def __init__(self, src):
        self.files, self.errors = {}, []
        if os.path.isdir(src):
            for root, dirs, names in os.walk(src):
                for n in names:
                    full = os.path.join(root, n)
                    rel = os.path.relpath(full, src).replace(os.sep, "/")
                    if os.path.islink(full):
                        self.errors.append(T("pack.path", path=rel))
                        continue
                    self._add(rel, os.path.getsize(full), lambda f=full: open(f, "rb").read())
        else:
            try:
                z = zipfile.ZipFile(src)
            except (zipfile.BadZipFile, OSError):
                self.errors.append(T("pack.not_zip"))
                return
            with z:
                infos = z.infolist()
                if len(infos) > MAX_FILES + 50:          # directories count too; refuse before reading anything
                    self.errors.append(T("pack.too_many", max=MAX_FILES))
                    return
                names = [i.filename for i in infos]
                for n in sorted({n for n in names if names.count(n) > 1}):
                    self.errors.append(T("pack.duplicate", path=n))
                if len(set(names)) != len(names):
                    return
                for info in infos:
                    if info.is_dir():
                        continue
                    if (info.external_attr >> 16) & 0o170000 == 0o120000:     # a symbolic link
                        self.errors.append(T("pack.path", path=info.filename))
                        continue
                    self._add(info.filename, info.file_size, lambda i=info: z.read(i))

    def _add(self, path, size, read):
        if any(e.code in ("pack.too_many", "pack.total_size") for e in self.errors):
            return
        if len(self.files) >= MAX_FILES:
            if not any(e.code == "pack.too_many" for e in self.errors):
                self.errors.append(T("pack.too_many", max=MAX_FILES))
            return
        if path.startswith("/") or ".." in path.split("/") or "\\" in path or not path.isprintable():
            self.errors.append(T("pack.path", path=path))
            return
        if size > MAX_FILE:
            self.errors.append(T("pack.file_size", path=path, mb=MAX_FILE / 2 ** 20))
            return
        if sum(len(b) for b in self.files.values()) + size > MAX_TOTAL:
            self.errors.append(T("pack.total_size", mb=MAX_TOTAL / 2 ** 20))
            return
        data = read()
        if len(data) != size or len(data) > MAX_FILE:
            self.errors.append(T("pack.file_size", path=path, mb=MAX_FILE / 2 ** 20))
            return
        self.files[path] = data

    def json(self, path):
        """The JSON of a file; raises ValueError for text that is not JSON, too deeply nested, or not UTF-8."""
        try:
            return json.loads(self.files[path].decode("utf-8"))
        except (RecursionError, UnicodeDecodeError) as e:
            raise ValueError(str(e)[:80])


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def image_size(data: bytes):
    """(width, height) from a PNG or JPEG header, without decoding the image; None when the header is not one."""
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                return None
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            step = struct.unpack(">H", data[i + 2:i + 4])[0]
            if step < 2:
                return None
            i += 2 + step
    return None


def _layout_codes(arc: Archive, patterns) -> list:
    errs = []
    rx = [re.compile(p) for p in patterns]
    for p, data in arc.files.items():
        if p == "manifest.json":
            continue
        if not any(r.fullmatch(p) for r in rx):
            errs.append(T("pack.path", path=p))
            continue
        ext = os.path.splitext(p)[1].lower()
        if ext in (".png", ".jpg", ".jpeg"):
            wh = image_size(data)
            if wh is None or (ext == ".png") != (data[:4] == b"\x89PNG"):
                errs.append(T("pack.image", path=p))
            elif wh[0] * wh[1] > MAX_PIXELS:
                errs.append(T("pack.pixels", path=p, mp=MAX_PIXELS / 1e6))
        elif ext in (".json", ".md"):
            try:
                text = data.decode("utf-8")
                if ext == ".json":
                    json.loads(text)
            except (UnicodeDecodeError, ValueError, RecursionError):
                errs.append(T("pack.text", path=p))
    return errs


def _manifest_codes(arc: Archive, man: dict) -> list:
    errs = []
    listed = {}
    for f in man.get("files", []):
        listed[f["path"]] = f
    for p in sorted(set(arc.files) - {"manifest.json"} - set(listed)):
        errs.append(T("pack.unlisted", path=p))
    for p, f in listed.items():
        data = arc.files.get(p)
        if data is None:
            errs.append(T("pack.missing", path=p))
            continue
        if sha256(data) != f["sha256"] or len(data) != f["bytes"]:
            errs.append(T("pack.hash", path=p))
        if MEDIA.get(os.path.splitext(p)[1].lower()) != f["media_type"]:
            errs.append(T("pack.media", path=p))
    return errs


# ================================================================================================ checks
def check_pack(src) -> list:
    """Problems of a design pack, as text codes (errors; an info code only for a catalogue that differs)."""
    arc = src if isinstance(src, Archive) else Archive(src)
    errs = list(arc.errors)
    if "manifest.json" not in arc.files:
        return errs + [T("pack.missing", path="manifest.json")]
    try:
        man = arc.json("manifest.json")
    except ValueError:
        return errs + [T("pack.text", path="manifest.json")]
    if isinstance(man, dict) and man.get("format") == RESULT_FORMAT:
        return errs + [T("pack.format", want=PACK_FORMAT, got=RESULT_FORMAT)]
    if isinstance(man, dict) and man.get("format") == PACK_FORMAT and man.get("pack_version") != VERSION:
        return errs + [T("pack.version", v=VERSION, got=str(man.get("pack_version")))]
    sc = _schema_codes(man, "pack-1.json", "manifest.json")
    if sc:
        return errs + sc
    errs += _layout_codes(arc, PACK_PATHS) + _manifest_codes(arc, man)
    for p in PACK_NEEDS:
        if p not in arc.files:
            errs.append(T("pack.missing", path=p))
    if "request.json" in arc.files:
        try:
            errs += _schema_codes(arc.json("request.json"), "pack-request-1.json", "request.json")
        except ValueError:
            pass
    if "catalogue/components.json" in arc.files and sha256(arc.files["catalogue/components.json"]) != man["catalogue_sha256"]:
        errs.append(T("pack.hash", path="catalogue/components.json"))
    return errs


def catalogue_matches(arc: Archive) -> bool:
    """True when the pack's catalogue is this engine's catalogue (same components, parameters, and limits)."""
    from . import api
    try:
        return arc.json("catalogue/components.json") == json.loads(json.dumps(api.components()))
    except (KeyError, ValueError):
        return False


def _client_lines(md: str) -> list:
    return [ln.strip() for ln in md.splitlines() if re.match(r"^\s*-\s*\[client", ln)]


def _review_done(md: str, heading: str) -> bool:
    """True when review.md has a section '## <heading>' with at least one entry ('- ' line)."""
    m = re.search(rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^##\s|\Z)", md, re.M | re.S | re.I)
    return bool(m and re.search(r"^\s*-\s+\S", m.group(1), re.M))


def check_result(src, pack=None, grid=False) -> list:
    """Problems of a design result, as text codes. `pack`: the pack it answers (path or Archive)."""
    from . import spec as SP
    arc = src if isinstance(src, Archive) else Archive(src)
    errs = list(arc.errors)
    if "manifest.json" not in arc.files:
        return errs + [T("pack.missing", path="manifest.json")]
    try:
        man = arc.json("manifest.json")
    except ValueError:
        return errs + [T("pack.text", path="manifest.json")]
    if isinstance(man, dict) and man.get("format") == PACK_FORMAT:
        return errs + [T("pack.format", want=RESULT_FORMAT, got=PACK_FORMAT)]
    if isinstance(man, dict) and man.get("format") == RESULT_FORMAT and man.get("result_version") != VERSION:
        return errs + [T("pack.version", v=VERSION, got=str(man.get("result_version")))]
    sc = _schema_codes(man, "result-1.json", "manifest.json")
    if sc:
        return errs + sc
    errs += _layout_codes(arc, RESULT_PATHS) + _manifest_codes(arc, man)
    for p in ("brief.md", "references.md"):
        if p not in arc.files:
            errs.append(T("pack.missing", path=p))
    ns = sorted({int(p.split("/")[1]) for p in arc.files if re.match(r"variants/[1-3]/", p)})
    declared = sorted(v["n"] for v in man["variants"])
    if ns != declared or ns != list(range(1, len(ns) + 1)):
        errs.append(T("pack.variants", got=", ".join(map(str, ns)) or "none", declared=", ".join(map(str, declared))))
    limit = MAX_VARIANTS
    if pack is not None:
        parc = pack if isinstance(pack, Archive) else Archive(pack)
        p_errs = check_pack(parc)
        if p_errs:
            return errs + [T("pack.bad_pack", text=e) for e in p_errs]
        pman = parc.json("manifest.json")
        if man["pack_id"] != pman["pack_id"]:
            errs.append(T("pack.pack_id", got=man["pack_id"], want=pman["pack_id"]))
        if man["pack_manifest_sha256"] != sha256(parc.files["manifest.json"]):
            errs.append(T("pack.hash", path="pack manifest.json"))
        limit = min(limit, parc.json("request.json")["variants"])
        if "brief.md" in arc.files:
            new = set(_client_lines(arc.files["brief.md"].decode("utf-8", "replace")))
            for ln in _client_lines(parc.files["brief.md"].decode("utf-8", "replace")):
                if ln not in new:
                    errs.append(T("pack.client_item", line=ln[:200]))
    if len(ns) > limit:
        errs.append(T("pack.too_many_variants", n=len(ns), max=limit))
    status = {v["n"]: v["reviews"] for v in man["variants"]}
    for n in ns:
        d = f"variants/{n}/"
        for f in VARIANT_NEEDS:
            if d + f not in arc.files:
                errs.append(T("pack.missing", path=d + f))
        rev = arc.files.get(d + "review.md", b"").decode("utf-8", "replace")
        for r in REVIEWS:
            if status.get(n, {}).get(r) == "done" and not _review_done(rev, REVIEW_HEADINGS[r]):
                errs.append(T("pack.review", n=n, review=REVIEW_HEADINGS[r]))
        if any(p.startswith(d + "renders/") and not p.endswith(".md") for p in arc.files) and \
                d + "renders/differences.md" not in arc.files:
            errs.append(T("pack.missing", path=d + "renders/differences.md"))
        if d + "spec.json" not in arc.files:
            continue
        try:
            spec = arc.json(d + "spec.json")
            emb = arc.json(d + "embroidery.json") if d + "embroidery.json" in arc.files else None
        except ValueError:
            continue
        spec = variant_spec(spec, emb)
        sp_errs = SP.validate(spec, strict=True)
        errs += [T("pack.variant", n=n, text=e) for e in sp_errs]
        if grid and not sp_errs:
            errs += [T("pack.variant", n=n, text=e) for e in grid_problems(spec)]
    return errs


def errors_only(codes) -> list:
    """The codes that make a pack or result fail (pack.grid_warning codes are information for the user)."""
    return [c for c in codes if not (c.code == "pack.variant" and c.values["text"].code == "pack.grid_warning")]


def variant_spec(spec, emb):
    """A variant's spec with its embroidery file in `placements` (how the app and the engine draft a result)."""
    if emb is None or not isinstance(spec, dict):
        return spec
    spec = dict(spec)
    spec["placements"] = emb
    return spec


def grid_problems(spec, sizes=GRID) -> list:
    """Every failing check of a spec on the size grid, and every embroidery check: [Txt] (pack.grid codes)."""
    from . import api
    from .embfmt import check as emb_check
    out = []
    for s in sizes:
        r = api.draft(dict(spec=spec, size=s, strict=True))
        if "error" in r:
            out.append(T("pack.grid", size=s, text=api.render(r["error"])))
            continue
        for key in ("checks", "seam_checks", "assembly_checks"):
            for c in r[key]:
                if not c["ok"]:
                    out.append(T("pack.grid", size=s, text=api.render(c["text"])))
        for t in r["tolerances"]:
            if not t["ok"]:
                out.append(T("pack.grid", size=s, text=api.render(t["text"])))
    for c in emb_check(spec, sizes):
        code = "pack.grid" if c["severity"] == "error" else "pack.grid_warning"
        out.append(T(code, size=c["size"], text=str(c["text"])))
    return out


def check(src, pack=None, grid=False) -> list:
    """check_pack or check_result, by the manifest's format."""
    arc = Archive(src)
    try:
        fmt = arc.json("manifest.json").get("format")
    except (KeyError, ValueError, AttributeError):
        fmt = None
    if fmt == RESULT_FORMAT:
        return check_result(arc, pack, grid)
    return check_pack(arc)


# ================================================================================================ open and result
def open_pack(src, slug, project_root=None) -> tuple:
    """Check a pack and unpack it into designs/<slug>/ of the project (brief.md, brief/, request.json, project.json,
    pack-manifest.json). Returns (folder, [codes]); nothing is written when the pack has an error."""
    from .paths import PROJECT_ROOT
    arc = Archive(src)
    errs = check_pack(arc)
    if errs:
        return None, errs
    if not isinstance(slug, str) or not re.fullmatch(NAME, slug):
        return None, [T("pack.slug", slug=slug)]
    out = os.path.join(project_root or PROJECT_ROOT, "designs", slug)
    if os.path.exists(out):
        return None, [T("pack.exists", path=out)]
    for p, data in arc.files.items():
        if p.startswith("catalogue/") or p in ("AGENT.md", "LICENCES.md"):
            dest = os.path.join(out, "pack", p)
        elif p == "manifest.json":
            dest = os.path.join(out, "pack-manifest.json")
        else:
            dest = os.path.join(out, p)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(data)
    notes = [] if catalogue_matches(arc) else [T("pack.catalogue")]
    return out, notes


def write_result(folder, pack_src, agent, out_zip, engine_commit=None) -> list:
    """Write result.zip from a folder that holds brief.md, references.md, and variants/<n>/ (the result layout).
    The manifest lists every file with its hash; each review counts as done when review.md has an entry under its
    heading. Returns the codes of check_result on the written zip (empty when it passes)."""
    arc = Archive(folder)
    errs = arc.errors + _layout_codes(arc, RESULT_PATHS)
    if errs:
        return errs
    parc = Archive(pack_src)
    p_errs = check_pack(parc)
    if p_errs:
        return [T("pack.bad_pack", text=e) for e in p_errs]
    pman = parc.json("manifest.json")
    files = []
    for p in sorted(arc.files):
        if p == "manifest.json":
            continue
        files.append(dict(path=p, sha256=sha256(arc.files[p]), media_type=MEDIA.get(os.path.splitext(p)[1].lower(), "?"),
                          bytes=len(arc.files[p])))
    ns = sorted({int(p.split("/")[1]) for p in arc.files if re.match(r"variants/[1-3]/", p)})
    variants = []
    for n in ns:
        rev = arc.files.get(f"variants/{n}/review.md", b"").decode("utf-8", "replace")
        variants.append(dict(n=n, reviews={r: "done" if _review_done(rev, REVIEW_HEADINGS[r]) else "not_done" for r in REVIEWS}))
    man = dict(format=RESULT_FORMAT, result_version=VERSION, pack_id=pman["pack_id"],
               pack_manifest_sha256=sha256(parc.files["manifest.json"]),
               engine_commit=engine_commit or pman["engine_commit"], agent=agent, variants=variants, files=files)
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(man, indent=1, ensure_ascii=False))
        for p in sorted(arc.files):
            if p != "manifest.json":
                z.writestr(p, arc.files[p])
    return errors_only(check_result(out_zip, parc))


def write_pack(folder, out_zip, pack_id, created, app_version, engine_commit) -> list:
    """Write pack.zip from a folder in the pack layout (used by tests and by a user without the app). Returns the
    codes of check_pack on the written zip."""
    arc = Archive(folder)
    errs = arc.errors + _layout_codes(arc, PACK_PATHS)
    if errs:
        return errs
    files = [dict(path=p, sha256=sha256(d), media_type=MEDIA.get(os.path.splitext(p)[1].lower(), "?"), bytes=len(d))
             for p, d in sorted(arc.files.items()) if p != "manifest.json"]
    man = dict(format=PACK_FORMAT, pack_version=VERSION, pack_id=pack_id, created=created, app_version=app_version,
               engine_commit=engine_commit, spec_version=1, embroidery_version=1,
               catalogue_sha256=sha256(arc.files.get("catalogue/components.json", b"")), files=files)
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(man, indent=1, ensure_ascii=False))
        for p, d in sorted(arc.files.items()):
            if p != "manifest.json":
                z.writestr(p, d)
    return check_pack(out_zip)


def engine_files() -> dict:
    """The engine content that the app copies into every pack: catalogue/ and the two documents (data/api/pack/)."""
    from . import api
    root = os.path.dirname(HERE)
    out = {"catalogue/components.json": (json.dumps(api.components(), indent=1, ensure_ascii=False) + "\n").encode(),
           "catalogue/strings_en.json": (json.dumps(api.strings_en(), indent=1, ensure_ascii=False) + "\n").encode()}
    for name, path in (("catalogue/spec.md", "docs/spec.md"), ("catalogue/embroidery.md", "docs/embroidery.md"),
                       ("AGENT.md", "templates/pack/AGENT.md"), ("LICENCES.md", "templates/pack/LICENCES.md")):
        out[name] = open(os.path.join(root, path), "rb").read()
    return out


# ================================================================================================ command line
def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m dressgen.pack", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("src")
    c.add_argument("--pack")
    c.add_argument("--grid", action="store_true")
    o = sub.add_parser("open")
    o.add_argument("src")
    o.add_argument("--slug")
    r = sub.add_parser("result")
    r.add_argument("folder")
    r.add_argument("--pack", required=True)
    r.add_argument("--agent", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--engine-commit", help="the engine commit used (default: the pack's)")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        codes = check(a.src, a.pack, a.grid)
        errs = errors_only(codes)
        for e in codes:
            print(e)
        print("pass" if not errs else f"{len(errs)} problems")
        return 1 if errs else 0
    if a.cmd == "open":
        slug = a.slug
        if not slug:
            try:
                slug = "pack-" + str(Archive(a.src).json("manifest.json").get("pack_id", ""))[:8].lower()
            except (KeyError, ValueError, AttributeError):
                slug = "pack"
        out, codes = open_pack(a.src, slug)
        for e in codes:
            print(e)
        if out is None:
            return 1
        print(f"unpacked into {out}")
        from . import brief as BR
        b = BR.parse(os.path.join(out, "brief.md"))
        flags = BR.check(b)
        print(BR.report(b, flags))
        return 1 if flags else 0
    errs = errors_only(write_result(a.folder, a.pack, a.agent, a.out, a.engine_commit))
    for e in errs:
        print(e)
    print(f"wrote {a.out}" + ("" if not errs else f" with {len(errs)} problems"))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())

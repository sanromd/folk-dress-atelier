"""Turn the client's images into vector files: motif transfers, sketch traces and palettes.

- motif_transfers(image, key, width_mm, ...): an embroidery image (photo, scan or drawing) is
  reduced to a few thread colours (k-means), each colour is traced (marching squares,
  Douglas-Peucker), and one 1:1 SVG transfer per size is written, scaled with chest girth from
  the base size as the engine's own placements are. Each file has a 10 mm test square, a
  thread key with the nearest DMC numbers (recalled, check on a card) and a "traced" warning.
- sketch_svg(image, out, height_mm): the ink of a hand-drawn sketch, traced as filled outlines.
  It is a reference drawing, not a pattern: the pattern pieces stay the construction reference.
- sample_palette(image, k): the main colours of a swatch photo with their share and nearest thread.

Needs numpy and Pillow only. Tracing is approximate: thin lines can merge or break, colours
shift with light and camera, and small details below about 1 mm at print size are dropped.
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

from .embroidery import THREADS
from .sizes import SIZES

MAX_PX = 900            # longest side used for tracing (px)
WARNING = "TRACED from the client's image: an approximation. Compare with the original before use."


# ------------------------------------------------------------------ image helpers
def load_rgb(path: str, max_px: int = MAX_PX) -> np.ndarray:
    im = Image.open(path)
    im = im.convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))   # transparent -> white
    im = Image.alpha_composite(bg, im).convert("RGB")
    s = max_px / max(im.size)
    if s < 1:
        im = im.resize((max(1, round(im.size[0] * s)), max(1, round(im.size[1] * s))), Image.LANCZOS)
    return np.asarray(im, dtype=np.float64)


def otsu(gray: np.ndarray) -> float:
    hist, edges = np.histogram(gray, bins=256, range=(0, 256))
    p = hist / max(hist.sum(), 1)
    w = np.cumsum(p)
    mu = np.cumsum(p * np.arange(256))
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (mu[-1] * w - mu) ** 2 / (w * (1 - w))
    return float(np.nanargmax(between))


def _srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def _hex(rgb) -> str:
    return "#" + "".join(f"{int(round(v)):02x}" for v in rgb)


def _rgb(hexv: str) -> np.ndarray:
    return np.array([int(hexv[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float64)


def nearest_thread(rgb) -> Tuple[str, str, float]:
    """(thread name, DMC code, Delta E 1976) of the closest colour in embroidery.THREADS."""
    names = list(THREADS)
    lab = _srgb_to_lab(np.array([_rgb(THREADS[n][0]) for n in names]))
    d = np.linalg.norm(lab - _srgb_to_lab(np.asarray(rgb, dtype=np.float64)), axis=1)
    j = int(np.argmin(d))
    return names[j], THREADS[names[j]][1], float(d[j])


def kmeans(pixels: np.ndarray, k: int, iters: int = 25, seed: int = 1) -> Tuple[np.ndarray, np.ndarray]:
    """Colour clusters in Lab space. Returns (centres as RGB, labels)."""
    lab = _srgb_to_lab(pixels)
    rng = np.random.default_rng(seed)
    # k-means++ start
    c = [lab[rng.integers(len(lab))]]
    for _ in range(1, k):
        d = np.min(np.linalg.norm(lab[:, None, :] - np.array(c)[None], axis=2), axis=1) ** 2
        c.append(lab[rng.choice(len(lab), p=d / d.sum())] if d.sum() > 0 else lab[rng.integers(len(lab))])
    c = np.array(c)
    for _ in range(iters):
        lbl = np.argmin(np.linalg.norm(lab[:, None, :] - c[None], axis=2), axis=1)
        new = np.array([lab[lbl == j].mean(axis=0) if np.any(lbl == j) else c[j] for j in range(k)])
        if np.allclose(new, c, atol=0.05):
            break
        c = new
    rgb_c = np.array([pixels[lbl == j].mean(axis=0) if np.any(lbl == j) else [255, 255, 255] for j in range(k)])
    return rgb_c, lbl


# ------------------------------------------------------------------ contour tracing
# Marching squares on a binary mask. Corner bits: tl=8, tr=4, br=2, bl=1. Edge midpoints on a
# doubled grid: top (2r, 2c+1), right (2r+1, 2c+2), bottom (2r+2, 2c+1), left (2r+1, 2c).
_EDGES = {
    1: [("l", "b")], 2: [("b", "r")], 3: [("l", "r")], 4: [("r", "t")], 5: [("l", "t"), ("r", "b")],
    6: [("b", "t")], 7: [("l", "t")], 8: [("t", "l")], 9: [("t", "b")], 10: [("t", "r"), ("b", "l")],
    11: [("t", "r")], 12: [("r", "l")], 13: [("r", "b")], 14: [("b", "l")],
}


def _pt(r: int, c: int, e: str) -> Tuple[int, int]:
    return {"t": (2 * r, 2 * c + 1), "r": (2 * r + 1, 2 * c + 2), "b": (2 * r + 2, 2 * c + 1), "l": (2 * r + 1, 2 * c)}[e]


def contours(mask: np.ndarray) -> List[np.ndarray]:
    """Closed outlines of the True regions, as arrays of (x, y) in pixel units."""
    m = np.pad(mask.astype(np.uint8), 1)
    code = (m[:-1, :-1] << 3) | (m[:-1, 1:] << 2) | (m[1:, 1:] << 1) | m[1:, :-1]
    nxt: Dict[Tuple[int, int], Tuple[int, int]] = {}
    for r, c in zip(*np.nonzero((code > 0) & (code < 15))):
        for a, b in _EDGES[int(code[r, c])]:
            nxt[_pt(r, c, a)] = _pt(r, c, b)
    loops = []
    while nxt:
        start, cur = next(iter(nxt.items()))
        pts = [start]
        del nxt[start]
        while cur != start and cur in nxt:
            pts.append(cur)
            cur = nxt.pop(cur)
        if len(pts) >= 3:
            a = np.array(pts, dtype=np.float64)
            loops.append(np.stack([a[:, 1] / 2.0 - 0.5, a[:, 0] / 2.0 - 0.5], axis=1))   # back to pixel (x, y)
    return loops


def simplify(pts: np.ndarray, tol: float) -> np.ndarray:
    """Douglas-Peucker on a closed loop (tolerance in the same units as pts)."""
    n = len(pts)
    if n < 4:
        return pts
    i1 = int(np.argmax(np.linalg.norm(pts - pts[0], axis=1)))
    ring = np.vstack([pts, pts[:1]])          # index n is pts[0] again
    keep = np.zeros(n + 1, bool)
    keep[[0, i1, n]] = True
    stack = [(0, i1), (i1, n)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        p, q = ring[a], ring[b]
        seg = ring[a + 1: b]
        d = q - p
        ln = float(np.hypot(*d))
        if ln > 0:
            dist = np.abs(d[0] * (seg[:, 1] - p[1]) - d[1] * (seg[:, 0] - p[0])) / ln
        else:
            dist = np.linalg.norm(seg - p, axis=1)
        j = int(np.argmax(dist))
        if dist[j] > tol:
            keep[a + 1 + j] = True
            stack += [(a, a + 1 + j), (a + 1 + j, b)]
    return ring[:n][keep[:n]]


def area(pts: np.ndarray) -> float:
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _path_d(loops: Sequence[np.ndarray], s: float, ox: float = 0.0, oy: float = 0.0) -> str:
    return " ".join("M" + " L".join(f"{ox + x * s:.2f},{oy + y * s:.2f}" for x, y in lp) + " Z" for lp in loops)


def trace_mask(mask: np.ndarray, mm_per_px: float, min_area_mm2: float = 0.8, tol_mm: float = 0.15) -> List[np.ndarray]:
    out = []
    for lp in contours(mask):
        sp = simplify(lp, tol_mm / mm_per_px)
        if len(sp) >= 3 and abs(area(sp)) * mm_per_px ** 2 >= min_area_mm2:
            out.append(sp)
    return out


# ------------------------------------------------------------------ motif transfers
def _background(img: np.ndarray, centres: np.ndarray, lbl: np.ndarray) -> int:
    h, w = img.shape[:2]
    lab2 = lbl.reshape(h, w)
    border = np.concatenate([lab2[0], lab2[-1], lab2[:, 0], lab2[:, -1]])
    return int(np.bincount(border, minlength=len(centres)).argmax())


def motif_layers(path: str, width_mm: float, n_colours: Optional[int] = None):
    """Trace a motif image. Returns (layers, size_px, mm_per_px, background RGB);
    layers = [(rgb, thread name, DMC, deltaE, loops in px, share)]."""
    img = load_rgb(path)
    h, w = img.shape[:2]
    k = (n_colours or 8) + 1                     # + background
    centres, lbl = kmeans(img.reshape(-1, 3)[:: max(1, (h * w) // 60000)], k)
    lab_c = _srgb_to_lab(centres)
    full = np.argmin(np.linalg.norm(_srgb_to_lab(img.reshape(-1, 3))[:, None, :] - lab_c[None], axis=2), axis=1)
    bg = _background(img, centres, full)
    mm_per_px = width_mm / w
    layers = []
    for j in range(k):
        if j == bg:
            continue
        mask = (full == j).reshape(h, w)
        share = float(mask.mean())
        if share < 0.002:
            continue
        name, dmc, de = nearest_thread(centres[j])
        layers.append((centres[j], name, dmc, de, trace_mask(mask, mm_per_px), share))
    layers.sort(key=lambda L: -L[5])
    return layers, (w, h), mm_per_px, centres[bg]


def transfer_svg(layers, size_px, mm_per_px, scale: float, title: str) -> str:
    w_mm, h_mm = size_px[0] * mm_per_px * scale, size_px[1] * mm_per_px * scale
    m, key_h = 10.0, 8.0 + 5.0 * len(layers)
    W, H = w_mm + 2 * m, h_mm + 2 * m + 14 + key_h
    s = mm_per_px * scale
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}mm" height="{H:.1f}mm" viewBox="0 0 {W:.2f} {H:.2f}">',
           f'<title>{title}</title>',
           f'<text x="{m}" y="6" font-family="DejaVu Sans" font-size="3.2">{title}</text>',
           f'<text x="{m}" y="{m + h_mm + 6:.1f}" font-family="DejaVu Sans" font-size="2.6" fill="#b00">{WARNING}</text>',
           f'<rect x="{m}" y="{m}" width="{w_mm:.2f}" height="{h_mm:.2f}" fill="none" stroke="#999" stroke-width="0.15" stroke-dasharray="1 1"/>']
    for i, (rgb, name, dmc, de, loops, share) in enumerate(layers):
        out.append(f'<path d="{_path_d(loops, s, m, m)}" fill="{_hex(rgb)}" fill-opacity="0.35" fill-rule="evenodd" '
                   f'stroke="#222" stroke-width="0.2"><title>{i + 1} DMC {dmc}</title></path>')
    y = m + h_mm + 12
    out.append(f'<rect x="{m}" y="{y:.1f}" width="10" height="10" fill="none" stroke="#000" stroke-width="0.2"/>'
               f'<text x="{m + 12}" y="{y + 6:.1f}" font-family="DejaVu Sans" font-size="2.6">10 mm test square: measure after printing at 100 %</text>')
    y += 16
    for i, (rgb, name, dmc, de, loops, share) in enumerate(layers):
        out.append(f'<rect x="{m}" y="{y - 3:.1f}" width="4" height="4" fill="{_hex(rgb)}" stroke="#000" stroke-width="0.15"/>'
                   f'<text x="{m + 6}" y="{y:.1f}" font-family="DejaVu Sans" font-size="2.6">{i + 1}  {_hex(rgb)}  nearest DMC {dmc} ({name.replace("_", " ")}), '
                   f'Delta E {de:.0f}, {share:.0%} of image</text>')
        y += 5
    out.append("</svg>")
    return "\n".join(out)


def size_scale(size: str, base: str = "110", chest: Optional[float] = None) -> float:
    """Scale of a motif at `size` relative to `base`, by chest girth (as dressgen.placement does)."""
    c = chest if chest is not None else SIZES[size].chest
    return c / SIZES[base].chest


def motif_transfers(path: str, key: str, width_mm: float, out_dir: str, base_size: str = "110",
                    sizes: Sequence[str] = ("110", "122", "152"), n_colours: Optional[int] = None) -> List[str]:
    os.makedirs(out_dir, exist_ok=True)
    layers, size_px, mmpp, _ = motif_layers(path, width_mm, n_colours)
    written = []
    for s in sizes:
        sc = size_scale(s, base_size)
        title = f"{key}: transfer at 1:1 for size {s} ({width_mm * sc:.0f} mm wide), traced from {os.path.basename(path)}"
        f = os.path.join(out_dir, f"{key}_transfer_{s}.svg")
        open(f, "w", encoding="utf-8").write(transfer_svg(layers, size_px, mmpp, sc, title))
        written.append(f)
    return written


# ------------------------------------------------------------------ sketches and palettes
def sketch_svg(path: str, out: str, height_mm: float = 200.0) -> str:
    img = load_rgb(path)
    gray = img @ np.array([0.299, 0.587, 0.114])
    t = otsu(gray)
    ink = gray < min(t, 200.0)
    h, w = ink.shape
    mmpp = height_mm / h
    loops = trace_mask(ink, mmpp, min_area_mm2=0.3, tol_mm=0.2)
    W, H = w * mmpp + 20, h * mmpp + 26
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}mm" height="{H:.1f}mm" viewBox="0 0 {W:.2f} {H:.2f}">',
           f'<title>Sketch traced from {os.path.basename(path)}</title>',
           f'<path d="{_path_d(loops, mmpp, 10, 10)}" fill="#222" fill-rule="evenodd"/>',
           f'<text x="10" y="{h * mmpp + 17:.1f}" font-family="DejaVu Sans" font-size="2.6" fill="#b00">{WARNING} Reference only: the pattern pieces are the construction reference.</text>',
           "</svg>"]
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    open(out, "w", encoding="utf-8").write("\n".join(svg))
    return out


def sample_palette(path: str, k: int = 6) -> List[Tuple[str, float, str]]:
    """[(hex, share, 'DMC code (name)')] for the k main colours of a swatch photo, largest first."""
    img = load_rgb(path, 300).reshape(-1, 3)
    centres, lbl = kmeans(img, k)
    shares = np.bincount(lbl, minlength=k) / len(lbl)
    out = []
    for j in np.argsort(-shares):
        if shares[j] < 0.01:
            continue
        name, dmc, _ = nearest_thread(centres[j])
        out.append((_hex(centres[j]), float(shares[j]), f"{dmc} ({name.replace('_', ' ')})"))
    return out

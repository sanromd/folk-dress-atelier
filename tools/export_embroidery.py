"""Write the D1 embroidery in the embroidery format (docs/embroidery.md) as a test fixture.

    python tools/export_embroidery.py > tests/fixtures/D1_embroidery.json

The motifs come from charts.py and compositions.py, the placements restate placement.py for D1 as data.
tests/test_embfmt.py checks that the two give the same placements within 1 mm.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dressgen import charts as C, compositions as K, embfmt as F  # noqa: E402

IVORY = "#f2ead8"   # ivory cotton lawn and ivory linen (embroidery.THREADS ivory)


def d1() -> dict:
    band = F.from_motif("d1_skirt_band", K.d1_skirt_band(120.0, 120.0), "new", period_mm=120.0,
                        name="D1 skirt garland (one repeat)",
                        source="Original garland drawn for this design, not a documented folk motif: ceibo (national flower "
                               "of Argentina, Decree 13.847, argentina.gob.ar), dahlia (national flower of Mexico, recalled), "
                               "and cempasúchil; satin and long-and-short on the conventions of floral embroidery "
                               "(docs/research/references.md)")
    poblana = F.from_chart("poblana_band", C.poblana_band(2), "new", period_cells=24)
    poblana.update(name="Cross-stitch band in the style of China Poblana bead bands (no beads)",
                   source="Original chart in the style of the geometric beadwork of China Poblana blouses "
                          "(en.wikipedia.org/wiki/China_poblana, docs/research/references.md); charted as cross stitch "
                          "with no beads (no small hard parts for the youngest sizes)")
    return {"embroidery": 1, "motifs": [poblana, band], "placements": [
        {"motif": "poblana_band", "piece": "A-1", "layout": "row", "anchor": {"edge": "cf", "at": "end"},
         "offset_mm": [0, 20], "to": {"edge": "armhole", "cross": True}, "to_offset_mm": [-20, 0], "align": "top",
         "mirror": True, "ground": IVORY, "note": "Mirrored across the CF fold."},
        {"motif": "poblana_band", "piece": "A-4", "layout": "row", "anchor": {"bbox": [0, 0.25]}, "offset_mm": [10, 5],
         "to": {"bbox": [1, 0.25]}, "to_offset_mm": [-10, 5], "align": "centre", "across": ["left", "right"],
         "ground": IVORY, "note": "On the outer half of the sleeve band, between the seam margin and the fold line."},
        {"motif": "d1_skirt_band", "piece": "E", "layout": "between", "edges": ["inner", "outer"], "inset_mm": 6,
         "across": ["seam_a", "seam_b"], "ground": IVORY, "note": "Garland along the curved band over the skirt join."}]}


if __name__ == "__main__":
    json.dump(d1(), sys.stdout, ensure_ascii=False, indent=1)
    sys.stdout.write("\n")

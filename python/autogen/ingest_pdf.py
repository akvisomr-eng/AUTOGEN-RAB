"""
autogen.ingest_pdf
------------------
PDF vektor (hasil export CAD/PDF printer) -> draft spec.

PDF menyimpan koordinat dalam satuan titik (1 pt = 1/72 inci) pada kertas, jadi
ukuran nyata bergantung pada skala plot gambar tersebut. Dua cara kalibrasi:

  --plot-scale 100   gambar dicetak 1:100 (paling umum untuk denah)
  --scale 3.5        langsung: 1 satuan PDF = 3.5 mm nyata

Kalau PDF-nya hasil scan (bukan vektor), pakai jalur raster:
`autogen ingest --input denah.pdf --render-pdf` akan merender halaman ke PNG
lalu menjalankan pipeline image-ingest (lebih rendah akurasinya, tapi jalan).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF

from . import geometry as G
from . import ingest_common as IC

PT_TO_MM = 25.4 / 72.0


def _items_to_segments(page, scale: float) -> Tuple[List[Tuple[float, float, float, float]], List[Dict], int]:
    segments: List[Tuple[float, float, float, float]] = []
    rects: List[Dict] = []
    n_shapes = 0
    for drawing in page.get_drawings():
        n_shapes += 1
        for item in drawing["items"]:
            kind = item[0]
            if kind == "l":
                p1, p2 = item[1], item[2]
                segments.append((p1.x * scale, p1.y * scale, p2.x * scale, p2.y * scale))
            elif kind == "re":
                r = item[1]
                w, h = (r.x1 - r.x0) * scale, (r.y1 - r.y0) * scale
                if min(w, h) <= 0:
                    continue
                if min(w, h) <= 400 < max(w, h):
                    if w >= h:
                        cy = (r.y0 + r.y1) / 2 * scale
                        rects.append({"a": [r.x0 * scale, cy], "b": [r.x1 * scale, cy],
                                      "thickness": h})
                    else:
                        cx = (r.x0 + r.x1) / 2 * scale
                        rects.append({"a": [cx, r.y0 * scale], "b": [cx, r.y1 * scale],
                                      "thickness": w})
                else:
                    # rectangle besar = batas ruang / bingkai -> masukkan sebagai 4 garis
                    pts = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)]
                    for i in range(4):
                        x1, y1 = pts[i]
                        x2, y2 = pts[(i + 1) % 4]
                        segments.append((x1 * scale, y1 * scale, x2 * scale, y2 * scale))
            elif kind == "qu":
                q = item[1]
                pts = [q.ul, q.ur, q.lr, q.ll]
                for i in range(4):
                    p1, p2 = pts[i], pts[(i + 1) % 4]
                    segments.append((p1.x * scale, p1.y * scale, p2.x * scale, p2.y * scale))
    return segments, rects, n_shapes


def ingest(path: str, *, plot_scale: float = 100.0, scale: Optional[float] = None,
           page_no: int = 0, preview_path: Optional[str] = None,
           min_len_mm: float = 400.0) -> Dict:
    doc = fitz.open(path)
    if page_no >= doc.page_count:
        raise ValueError(f"PDF hanya punya {doc.page_count} halaman.")
    page = doc[page_no]

    mm_per_pt = scale if scale else PT_TO_MM * plot_scale
    segments, rects, n_shapes = _items_to_segments(page, mm_per_pt)

    paired, stats = IC.segments_to_walls(segments, min_len=min_len_mm, offset_tol=25.0,
                                         angle_tol=1.5, merge_gap=200.0)
    walls = paired + rects
    walls = IC.merge_walls_and_gaps(walls, gap_tol=1400.0, offset_tol=45.0)

    mask, offset = IC.rasterize_walls(walls, scale=10.0, margin=400.0) if walls else (None, None)
    rooms = IC.mask_to_rooms(mask, 10.0, offset, min_area_m2=2.0, simplify_mm=80.0) if walls else []

    report = {
        "source": path, "page": page_no, "shapes": n_shapes,
        "mm_per_pt": round(mm_per_pt, 3), "plot_scale": plot_scale,
        "segments": len(segments), "rect_walls": len(rects),
        "candidates": stats["candidates"], "paired": stats["paired"],
        "walls": len(walls), "rooms": len(rooms),
    }

    if preview_path and walls:
        from .ingest_dxf import _preview
        _preview(walls, rooms, preview_path, scale=10.0)

    return {"walls": walls, "rooms": rooms, "report": report, "scale": 10.0}


def render_page_to_png(path: str, out_png: str, page_no: int = 0, dpi: int = 300) -> str:
    """Untuk PDF hasil scan: render halaman ke PNG agar bisa diproses jalur raster."""
    doc = fitz.open(path)
    page = doc[page_no]
    pix = page.get_pixmap(dpi=dpi)
    pix.save(out_png)
    return out_png

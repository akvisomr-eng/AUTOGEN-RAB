"""
autogen.ingest_raster
---------------------
JPG/PNG/scan -> draft spec.

Strategi (sengaja dipilih yang tahan banting, bukan yang paling "pintar"):
  1. binarisasi  : dinding = tinta gelap
  2. ekstraksi   : morphological opening dengan kernel panjang horizontal &
                   vertikal -> hanya elemen memanjang (dinding) yang tersisa,
                   teks/furnitur/hatch kecil hilang
  3. vektorisasi : bounding box tiap komponen -> centerline + ketebalan
  4. ruang       : flood fill area kosong -> poligon ruang
  5. draft spec  : dinding + ruang + finishing default, plus laporan keyakinan
     dan gambar overlay (hijau = dinding terdeteksi, biru = ruang) untuk diperiksa.

Kalibrasi skala WAJIB diketahui. Pilihan:
  --scale 20              -> 20 mm per piksel
  --known-len 400:8000    -> sebuah garis sepanjang 400 px sebenarnya 8000 mm
  --calibrate-width 8000  -> lebar total gambar dianggap 8000 mm (paling kasar)
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from . import geometry as G
from . import ingest_common as IC


def _extract_walls(mask: np.ndarray, scale: float, min_len_mm: float = 500.0,
                   thickness_range: Tuple[float, float] = (60.0, 350.0)) -> List[Dict]:
    """Ekstraksi dinding dari mask tinta (dinding = putih)."""
    min_len_px = max(6, int(min_len_mm / scale))
    walls: List[Dict] = []

    kernels = {
        "h": cv2.getStructuringElement(cv2.MORPH_RECT, (min_len_px, 1)),
        "v": cv2.getStructuringElement(cv2.MORPH_RECT, (1, min_len_px)),
    }
    for orient, kernel in kernels.items():
        band = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        band = cv2.morphologyEx(band, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        n, labels, stats, _ = cv2.connectedComponentsWithStats(band, connectivity=8)
        for i in range(1, n):
            x, y, w, h, area = (stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_TOP],
                                stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT],
                                stats[i, cv2.CC_STAT_AREA])
            if orient == "h":
                length_px, thick_px = w, h
            else:
                length_px, thick_px = h, w
            length_mm, thick_mm = length_px * scale, thick_px * scale
            if length_mm < min_len_mm:
                continue
            if not (thickness_range[0] <= thick_mm <= thickness_range[1]):
                continue
            # isi komponen harus mendekati solid (bukan teks/gambar acak)
            fill_ratio = area / float(max(1, w * h))
            if fill_ratio < 0.55:
                continue

            if orient == "h":
                cy = (y + h / 2.0) * scale
                x1, x2 = x * scale, (x + w) * scale
                walls.append({"a": [x1, cy], "b": [x2, cy], "thickness": thick_mm})
            else:
                cx = (x + w / 2.0) * scale
                y1, y2 = y * scale, (y + h) * scale
                walls.append({"a": [cx, y1], "b": [cx, y2], "thickness": thick_mm})

    return IC.merge_walls_and_gaps(walls, gap_tol=1200.0, offset_tol=60.0)


def ingest(path: str, *, scale: Optional[float] = None, known_len: Optional[Tuple[float, float]] = None,
           calibrate_width: Optional[float] = None, preview_path: Optional[str] = None,
           min_len_mm: float = 500.0) -> Dict:
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Gambar tidak bisa dibaca: {path}")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # dinding = tinta; adaptif agar foto/scan miring tetap jalan
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    _, ink = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8), iterations=1)

    if scale is None:
        if known_len:
            px, mm = known_len
            scale = mm / float(px)
        elif calibrate_width:
            scale = calibrate_width / float(img.shape[1])
        else:
            raise ValueError(
                "Skala belum diketahui. Pakai --scale <mm/px>, atau --known-len <px:mm>, "
                "atau --calibrate-width <mm> (paling kasar)."
            )

    walls = _extract_walls(ink, scale, min_len_mm=min_len_mm)

    # gambar: Y ke bawah; spec/denah: Y ke atas -> balik agar orientasi benar
    height_mm = img.shape[0] * scale
    for w in walls:
        w["a"][1] = round(height_mm - w["a"][1], 1)
        w["b"][1] = round(height_mm - w["b"][1], 1)

    # rasterisasi ulang dinding hasil deteksi (garis lurus, bebas noise)
    mask, offset = IC.rasterize_walls(walls, scale=max(scale, 1.0), margin=300.0)
    rooms = IC.mask_to_rooms(mask, max(scale, 1.0), offset, min_area_m2=2.0, simplify_mm=80.0)

    report = {"source": path, "scale_mm_per_px": scale, "walls": len(walls),
              "rooms": len(rooms), "ink_px": int(np.count_nonzero(ink))}

    if preview_path:
        prev = img.copy()
        for w in walls:
            t = max(1, int(w["thickness"] / scale))
            cv2.line(prev, (int(w["a"][0] / scale), int(w["a"][1] / scale)),
                     (int(w["b"][0] / scale), int(w["b"][1] / scale)), (40, 180, 40), t)
        for room in rooms:
            pts = np.array([[int(p[0] / scale), int(p[1] / scale)] for p in room["polygon"]], np.int32)
            cv2.polylines(prev, [pts], True, (220, 120, 40), 2)
            cx, cy = [int(v / scale) for v in room["centroid"]]
            cv2.putText(prev, f"{room['id']} {room['area_m2']:.1f}m2", (cx - 30, cy),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (30, 60, 200), 1, cv2.LINE_AA)
        cv2.imwrite(preview_path, prev)
        report["preview"] = preview_path

    return {"walls": walls, "rooms": rooms, "report": report, "scale": scale}

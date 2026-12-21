"""
autogen.ingest_dxf
------------------
DXF/DWG (hasil export CAD) -> draft spec.

Ini jalur PALING AKURAT karena geometri sudah vektor. Dua pola yang ditangani:
  * dinding digambar sebagai rectangle/hatch tertutup  -> langsung dibaca
    (centerline = sumbu panjang, ketebalan = sisi pendek)
  * dinding digambar sebagai double-line               -> dipasangkan oleh
    `ingest_common.segments_to_walls`
Layer teks/dimensi/furnitur diabaikan lewat filter nama layer.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

import ezdxf
from ezdxf.math import Vec2

from . import geometry as G
from . import ingest_common as IC

EXCLUDE_LAYER_RE = re.compile(
    r"(text|teks|dim|dimens|anno|nota|label|furn|mobil|hatch|arsir|pola|defpoints|"
    r"view|judul|frame|title|legend|tabel|table|grid|axis|as$)", re.I)


def _rect_to_wall(pts: List[Tuple[float, float]]) -> Optional[Dict]:
    """Persegi panjang tipis -> dinding (centerline + ketebalan)."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    if min(w, h) <= 0:
        return None
    if w >= h:
        if h > 400:            # bukan pita dinding
            return None
        cy = (min(ys) + max(ys)) / 2.0
        return {"a": [min(xs), cy], "b": [max(xs), cy], "thickness": h}
    if w > 400:
        return None
    cx = (min(xs) + max(xs)) / 2.0
    return {"a": [cx, min(ys)], "b": [cx, max(ys)], "thickness": w}


def _dedupe(walls: List[Dict], pos_tol: float = 45.0, len_tol: float = 60.0) -> List[Dict]:
    out: List[Dict] = []
    for w in sorted(walls, key=lambda x: -(G.dist(tuple(x["a"]), tuple(x["b"])))):
        dup = False
        for o in out:
            if abs(float(w["thickness"]) - float(o["thickness"])) > 40:
                continue
            u1 = G.unit(tuple(w["a"]), tuple(w["b"]))
            u2 = G.unit(tuple(o["a"]), tuple(o["b"]))
            if abs(u1[0] * u2[1] - u1[1] * u2[0]) > 0.05:   # tidak sejajar
                continue
            # jarak titik tengah ke garis o
            mid = ((w["a"][0] + w["b"][0]) / 2, (w["a"][1] + w["b"][1]) / 2)
            ax, ay = o["a"]
            bx, by = o["b"]
            L = max(1e-6, G.dist((ax, ay), (bx, by)))
            d = abs((bx - ax) * (ay - mid[1]) - (ax - mid[0]) * (by - ay)) / L
            if d < pos_tol:
                # cek tumpang tindih panjang
                if _overlap_len(w, o) > len_tol:
                    dup = True
                    break
        if not dup:
            out.append(w)
    return out


def _overlap_len(w1: Dict, w2: Dict) -> float:
    axis = 0 if abs(w1["b"][0] - w1["a"][0]) >= abs(w1["b"][1] - w1["a"][1]) else 1
    a1, b1 = sorted((w1["a"][axis], w1["b"][axis]))
    a2, b2 = sorted((w2["a"][axis], w2["b"][axis]))
    return max(0.0, min(b1, b2) - max(a1, a2))


def ingest(path: str, *, scale_factor: float = 1.0, layer_include: Optional[str] = None,
           exclude_unclosed: bool = True, preview_path: Optional[str] = None,
           min_len_mm: float = 400.0) -> Dict:
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()

    # deteksi satuan
    unit_note = "mm (diasumsikan)"
    span = _drawing_span(msp)
    if scale_factor == 1.0 and span < 120:
        scale_factor = 1000.0
        unit_note = "gambar dalam meter -> dikonversi x1000"
    elif scale_factor == 1.0 and span < 2000:
        unit_note = "span gambar kecil - cek satuan (mm/cm/m)"

    include_re = re.compile(layer_include, re.I) if layer_include else None

    def layer_ok(name: str) -> bool:
        if include_re is not None:
            return bool(include_re.search(name or ""))
        return not EXCLUDE_LAYER_RE.search(name or "")

    rect_walls: List[Dict] = []
    segments: List[Tuple[float, float, float, float]] = []

    for e in msp:
        layer = getattr(e.dxf, "layer", "0")
        if not layer_ok(layer):
            continue
        t = e.dxftype()
        if t == "LINE":
            p1, p2 = e.dxf.start, e.dxf.end
            segments.append((p1.x * scale_factor, p1.y * scale_factor,
                             p2.x * scale_factor, p2.y * scale_factor))
        elif t == "LWPOLYLINE":
            pts = [(p[0] * scale_factor, p[1] * scale_factor) for p in e.get_points("xy")]
            if len(pts) == 4 and e.closed:
                w = _rect_to_wall(pts)
                if w:
                    rect_walls.append(w)
                    continue
            for i in range(len(pts) - 1):
                segments.append((*pts[i], *pts[i + 1]))
        elif t == "POLYLINE" and not e.is_3d_polyline:
            pts = [(v.dxf.location.x * scale_factor, v.dxf.location.y * scale_factor)
                   for v in e.vertices]
            if len(pts) == 4 and e.is_closed:
                w = _rect_to_wall(pts)
                if w:
                    rect_walls.append(w)
                    continue
            for i in range(len(pts) - 1):
                segments.append((*pts[i], *pts[i + 1]))

    paired_walls, stats = IC.segments_to_walls(segments, min_len=min_len_mm)
    walls = _dedupe(rect_walls + paired_walls)
    walls = IC.merge_walls_and_gaps(walls, gap_tol=1400.0, offset_tol=45.0)

    mask, offset = IC.rasterize_walls(walls, scale=10.0, margin=400.0)
    rooms = IC.mask_to_rooms(mask, 10.0, offset, min_area_m2=2.0, simplify_mm=80.0)

    report = {
        "source": path, "unit_note": unit_note,
        "segments": len(segments), "rect_walls": len(rect_walls),
        "candidates": stats["candidates"], "paired": stats["paired"],
        "walls": len(walls), "rooms": len(rooms),
        "shape_count": len(list(msp)),
    }

    if preview_path:
        _preview(walls, rooms, preview_path, scale=10.0)

    return {"walls": walls, "rooms": rooms, "report": report, "scale": 10.0}


def _drawing_span(msp) -> float:
    xs, ys = [], []
    for e in msp:
        t = e.dxftype()
        if t == "LINE":
            xs += [e.dxf.start.x, e.dxf.end.x]
            ys += [e.dxf.start.y, e.dxf.end.y]
        elif t == "LWPOLYLINE":
            for p in e.get_points("xy"):
                xs.append(p[0])
                ys.append(p[1])
    if not xs:
        return 0.0
    return max(max(xs) - min(xs), max(ys) - min(ys))


def _preview(walls, rooms, path, scale=10.0):
    import cv2
    import numpy as np
    mask, offset = IC.rasterize_walls(walls, scale=scale, margin=600.0)
    img = cv2.cvtColor(255 - mask, cv2.COLOR_GRAY2BGR)
    for room in rooms:
        pts = np.array([[int((p[0] - offset[0]) / scale), int((p[1] - offset[1]) / scale)]
                        for p in room["polygon"]], np.int32)
        cv2.polylines(img, [pts], True, (200, 120, 40), 2)
        cx = int((room["centroid"][0] - offset[0]) / scale)
        cy = int((room["centroid"][1] - offset[1]) / scale)
        cv2.putText(img, f"{room['id']} {room['area_m2']:.1f}m2", (cx - 40, cy),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (30, 60, 200), 1, cv2.LINE_AA)
    cv2.imwrite(path, img)

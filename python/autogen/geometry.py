"""
autogen.geometry
----------------
Matematika geometri 2D minimum yang dipakai bersama oleh:
  * engine takeoff (quantity)
  * generator gambar DXF
  * renderer PNG (preview / feed untuk modul image-ingest)
  * modul ingestion (DXF / PDF / raster) -> spec

Konvensi penting (HARUS sama dengan ekstensi Ruby di SketchUp):
  * satuan spec  = milimeter, sumbu XY, Z ke atas
  * dinding      = segmen centerline A->B + thickness
  * opening      = offset diukur dari A sepanjang centerline,
                   posisi tengah opening = offset + width/2
  * normal kiri  = (-uy, ux)  -> sisi "kiri" terhadap arah A->B
"""

from __future__ import annotations

import math
from typing import Dict, Iterable, List, Sequence, Tuple

Point = Tuple[float, float]

MM2_TO_M2 = 1e-6
MM_TO_M = 1e-3


# ---------------------------------------------------------------- poligon ----

def poly_area_mm2(poly: Sequence[Sequence[float]]) -> float:
    """Luas poligon (shoelace), selalu positif."""
    s = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i][0], poly[i][1]
        x2, y2 = poly[(i + 1) % len(poly)][0], poly[(i + 1) % len(poly)][1]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def poly_area_m2(poly) -> float:
    return poly_area_mm2(poly) * MM2_TO_M2


def poly_edges(poly) -> List[Tuple[Point, Point]]:
    n = len(poly)
    return [((poly[i][0], poly[i][1]), (poly[(i + 1) % n][0], poly[(i + 1) % n][1]))
            for i in range(n)]


def poly_perimeter_mm(poly) -> float:
    return sum(dist(a, b) for a, b in poly_edges(poly))


def poly_perimeter_m(poly) -> float:
    return poly_perimeter_mm(poly) * MM_TO_M


def poly_centroid(poly) -> Point:
    """Centroid area poligon (bukan rata-rata vertex) - lebih baik untuk label."""
    a = poly_area_mm2(poly)
    if a < 1e-9:
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        return (sum(xs) / len(xs), sum(ys) / len(ys))
    cx = cy = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i][0], poly[i][1]
        x2, y2 = poly[(i + 1) % len(poly)][0], poly[(i + 1) % len(poly)][1]
        cr = x1 * y2 - x2 * y1
        cx += (x1 + x2) * cr
        cy += (y1 + y2) * cr
    return (cx / (6 * a), cy / (6 * a))


def poly_bbox(poly) -> Tuple[float, float, float, float]:
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def poly_sample_grid(poly, spacing_mm: float) -> List[Point]:
    """Titik grid di dalam poligon - dipakai untuk menata downlight otomatis."""
    x0, y0, x1, y1 = poly_bbox(poly)
    pts: List[Point] = []
    nx = max(1, int((x1 - x0) // spacing_mm))
    ny = max(1, int((y1 - y0) // spacing_mm))
    for i in range(nx):
        for j in range(ny):
            x = x0 + spacing_mm * (i + 0.5)
            y = y0 + spacing_mm * (j + 0.5)
            if point_in_poly((x, y), poly):
                pts.append((x, y))
    return pts


def point_in_poly(pt: Point, poly) -> bool:
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i][0], poly[i][1]
        x2, y2 = poly[(i + 1) % n][0], poly[(i + 1) % n][1]
        if (y1 > y) != (y2 > y):
            xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xin:
                inside = not inside
    return inside


# ------------------------------------------------------------------ dasar ----

def dist(a: Point, b: Point) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def unit(a: Point, b: Point) -> Point:
    d = dist(a, b)
    if d == 0:
        return (1.0, 0.0)
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def left_normal(u: Point) -> Point:
    return (-u[1], u[0])


def offset_segment(a: Point, b: Point, offset: float) -> Tuple[Point, Point]:
    """Geser segmen sejauh `offset` ke arah normal kiri."""
    u = unit(a, b)
    nx, ny = left_normal(u)
    return ((a[0] + nx * offset, a[1] + ny * offset),
            (b[0] + nx * offset, b[1] + ny * offset))


def angle_deg(u: Point) -> float:
    return math.degrees(math.atan2(u[1], u[0]))


# --------------------------------------------------------------- dinding -----

def wall_vector(wall: Dict) -> Tuple[Point, Point, Point, float]:
    """Kembalikan (a, b, unit_vector, length_mm)."""
    a = (float(wall["a"][0]), float(wall["a"][1]))
    b = (float(wall["b"][0]), float(wall["b"][1]))
    u = unit(a, b)
    return a, b, u, dist(a, b)


def wall_faces(wall: Dict) -> Tuple[Tuple[Point, Point], Tuple[Point, Point], Tuple[Point, Point]]:
    """(centerline, face_kiri, face_kanan)."""
    a, b, u, _ = wall_vector(wall)
    t = float(wall.get("thickness", 100))
    return ((a, b), offset_segment(a, b, t / 2.0), offset_segment(a, b, -t / 2.0))


def opening_center(wall: Dict, opening: Dict) -> Point:
    a, b, u, _ = wall_vector(wall)
    c = float(opening["offset"]) + float(opening["width"]) / 2.0
    return (a[0] + u[0] * c, a[1] + u[1] * c)


def opening_jambs(wall: Dict, opening: Dict) -> Tuple[Point, Point]:
    """Dua titik tengah garis jagaan (jamb) di centerline."""
    a, _, u, _ = wall_vector(wall)
    o = float(opening["offset"])
    w = float(opening["width"])
    return ((a[0] + u[0] * o, a[1] + u[1] * o),
            (a[0] + u[0] * (o + w), a[1] + u[1] * (o + w)))


def opening_overlap_in_band(opening: Dict, band_z0: float, band_z1: float) -> float:
    """Tinggi overlap vertikal opening terhadap pita (band) tinggi dinding."""
    sill = float(opening.get("sill", 0))
    top = sill + float(opening.get("height", 0))
    return max(0.0, min(top, band_z1) - max(sill, band_z0))


def opening_area_m2(opening: Dict) -> float:
    return float(opening["width"]) * float(opening["height"]) * MM2_TO_M2


# ------------------------------------------------------------- utilitas ----

def parse_polygon(poly: Iterable[Sequence[float]]) -> List[Point]:
    pts = [(float(p[0]), float(p[1])) for p in poly]
    if len(pts) > 2 and pts[0] == pts[-1]:
        pts = pts[:-1]
    return pts


def snap(value: float, grid: float) -> float:
    return round(value / grid) * grid


def fmt_m2(v: float) -> str:
    return f"{v:,.2f}".replace(",", ".")

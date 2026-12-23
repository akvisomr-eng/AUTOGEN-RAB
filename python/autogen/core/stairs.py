"""
autogen.core.stairs
-------------------
Geometri tangga parametrik + pelat lantai untuk spec multi-lantai
(roadmap Fase 1.1: tangga, pelat lantai, dan cek benturan void).

Satu tangga lurus didefinisikan di spec interior sebagai:

    {"id": "TG-01", "from_level": "L1", "to_level": "L2",
     "start": [500, 850],          # titik awal (mm, centerline)
     "bearing_deg": 0,             # arah naik dari +X, berlawanan jarum jam
     "width_mm": 900,
     "riser_mm": 170,              # target; aktual = tinggi lantai / n_riser
     "tread_mm": 250,
     "slab_thickness_mm": 120,     # pelat miring tangga
     "boq_item": "AHSP-BETON-STR", "bekisting_item": "AHSP-BEKI-STR"}

Pelat lantai didefinisikan per level:

    {"id": "L2", "elevation": 3320, "wall_height": 3200,
     "slab_thickness_mm": 120,
     "slab_polygon": [[0,0],[6000,0],[6000,4500],[0,4500]],   (opsional)
     "slab_void":   [[350,250],[5450,250],[5450,1450],[350,1450]]}

Tanpa `slab_polygon`, luas pelat = jumlah luas ruang di level itu.
`slab_void` adalah lubang pelat untuk tangga — validator menolak tangga
yang jejaknya menembus pelat di luar void (cek benturan ringan).

Volume beton tangga dihitung sebagai pelat miring (lebar x panjang miring
x tebal) + segitiga anak tangga di atasnya (n_tread x lebar x tread x
riser / 2) — aproksimasi standar pekerjaan, dinyatakan apa adanya.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence

from .. import geometry as G


class StairError(ValueError):
    pass


def level_elevation(level: Dict, levels: Sequence[Dict]) -> float:
    """Elevasi level (mm). Level tanpa `elevation` mengikuti level sebelumnya
    ditambah tinggi dindingnya (L1 selalu 0)."""
    if level.get("elevation") is not None:
        return float(level["elevation"])
    idx = [lv.get("id") for lv in levels].index(level.get("id"))
    if idx <= 0:
        return 0.0
    prev = levels[idx - 1]
    return level_elevation(prev, levels) + float(prev.get("wall_height", 3200) or 3200)


def compute_stair(stair: Dict, levels: Sequence[Dict]) -> Dict:
    """Geometri + kuantitas satu tangga. Melempar StairError bila cacat."""
    by_id = {lv.get("id"): lv for lv in levels}
    sid = stair.get("id", "?")
    fr, to = stair.get("from_level"), stair.get("to_level")
    if fr not in by_id:
        raise StairError(f"Tangga {sid}: from_level '{fr}' tidak dikenal.")
    if to not in by_id:
        raise StairError(f"Tangga {sid}: to_level '{to}' tidak dikenal.")
    if fr == to:
        raise StairError(f"Tangga {sid}: from_level dan to_level sama ('{fr}').")
    z_from = level_elevation(by_id[fr], levels)
    z_to = level_elevation(by_id[to], levels)
    height = z_to - z_from
    if height <= 0:
        raise StairError(
            f"Tangga {sid}: elevasi tujuan ({z_to:.0f}) tidak di atas asal ({z_from:.0f}).")

    width = float(stair.get("width_mm", 900) or 0)
    if width <= 0:
        raise StairError(f"Tangga {sid}: width_mm harus > 0.")
    riser_target = float(stair.get("riser_mm", 170) or 170)
    tread = float(stair.get("tread_mm", 250) or 250)
    if riser_target <= 0 or tread <= 0:
        raise StairError(f"Tangga {sid}: riser_mm/tread_mm harus > 0.")

    n_risers = max(2, int(round(height / riser_target)))
    riser = height / n_risers
    n_treads = n_risers - 1
    run = n_treads * tread

    start = stair.get("start") or [0, 0]
    sx, sy = float(start[0]), float(start[1])
    ang = math.radians(float(stair.get("bearing_deg", 0) or 0))
    ux, uy = math.cos(ang), math.sin(ang)          # arah naik
    px, py = -uy, ux                                # tegak lurus (lebar)

    def pt(along: float, side: float):
        return (sx + ux * along + px * side, sy + uy * along + py * side)

    steps = []
    for i in range(n_treads):
        d0, d1 = i * tread, (i + 1) * tread
        corners = [pt(d0, -width / 2), pt(d1, -width / 2),
                   pt(d1, width / 2), pt(d0, width / 2)]
        steps.append({"index": i + 1, "corners": corners,
                      "z_top_mm": z_from + (i + 1) * riser,
                      "z_base_mm": z_from})
    footprint = [pt(0, -width / 2), pt(run, -width / 2),
                 pt(run, width / 2), pt(0, width / 2)]

    slope_len = math.hypot(run, height)
    t_slab = float(stair.get("slab_thickness_mm", 120) or 0) / 1000.0
    w_m = width / 1000.0
    vol_beton = w_m * ((slope_len / 1000.0) * t_slab
                       + n_treads * (tread / 1000.0) * (riser / 1000.0) / 2.0)
    bekisting = w_m * (slope_len / 1000.0) + n_risers * w_m * (riser / 1000.0)

    return {
        "id": sid, "from_level": fr, "to_level": to,
        "height_mm": height, "z_from_mm": z_from, "z_to_mm": z_to,
        "n_risers": n_risers, "riser_mm": riser, "n_treads": n_treads,
        "tread_mm": tread, "run_mm": run, "width_mm": width,
        "start": (sx, sy), "bearing_deg": float(stair.get("bearing_deg", 0) or 0),
        "footprint": footprint, "steps": steps,
        "vol_beton_m3": vol_beton, "bekisting_m2": bekisting,
        "slope_len_mm": slope_len,
    }


def slab_quantities(level: Dict, rooms: Sequence[Dict]) -> Dict:
    """Kuantitas pelat satu level: luas bersih (poligon/void), volume, bekisting."""
    t_mm = float(level.get("slab_thickness_mm", 0) or 0)
    poly = level.get("slab_polygon") or []
    if len(poly) >= 3:
        area = G.poly_area_m2(G.parse_polygon(poly))
    else:
        area = sum(float(r.get("_area_m2", 0.0)) for r in rooms
                   if r.get("level") == level.get("id"))
    void = level.get("slab_void") or []
    void_area = G.poly_area_m2(G.parse_polygon(void)) if len(void) >= 3 else 0.0
    void_perim = G.poly_perimeter_m(G.parse_polygon(void)) if len(void) >= 3 else 0.0
    net = max(0.0, area - void_area)
    t_m = t_mm / 1000.0
    return {
        "level": level.get("id"), "thickness_mm": t_mm,
        "area_m2": area, "void_m2": void_area, "net_m2": net,
        "vol_beton_m3": net * t_m,
        "bekisting_m2": net + void_perim * t_m,
        "has_void": len(void) >= 3,
    }

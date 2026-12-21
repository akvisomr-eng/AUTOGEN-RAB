"""
autogen.ingest_common
---------------------
Inti pipeline "gambar 2D -> spec" yang dipakai bersama oleh tiga sumber:

    DXF/DWG (vektor)   -> segmen garis -> dinding
    PDF vektor         -> segmen garis -> dinding
    Raster (JPG/PNG)   -> deteksi tepi -> segmen garis -> dinding

Setelah dinding terbentuk, dinding dirasterisasi untuk menemukan ruang tertutup
(flood fill), lalu semuanya dikonversi ke `draft.spec.json` yang siap
diperiksa manusia. Tidak ada klaim "100% otomatis": tujuannya menghasilkan draft
terukur + laporan keyakinan, bukan menggantikan verifikasi drafter.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np

from . import geometry as G

Seg = Tuple[float, float, float, float]   # x1, y1, x2, y2 (mm)


# ------------------------------------------------------- segmen -> dinding ----

def _orient(seg: Seg, tol_deg: float = 2.0) -> Optional[str]:
    x1, y1, x2, y2 = seg
    ang = math.degrees(math.atan2(y2 - y1, x2 - x1)) % 180.0
    if min(ang, 180 - ang) <= tol_deg:
        return "h"
    if abs(ang - 90) <= tol_deg:
        return "v"
    return None


def _merge_1d(intervals: List[Tuple[float, float]], gap: float) -> List[Tuple[float, float]]:
    if not intervals:
        return []
    intervals = sorted(intervals)
    out = [list(intervals[0])]
    for s, e in intervals[1:]:
        if s <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(s, e) for s, e in out]


def segments_to_walls(segments: Sequence[Seg], *, min_len: float = 400.0,
                      thickness_range: Tuple[float, float] = (60.0, 350.0),
                      offset_tol: float = 35.0, angle_tol: float = 2.0,
                      merge_gap: float = 250.0) -> Tuple[List[Dict], Dict]:
    """
    Pasangkan garis paralel berdekatan menjadi dinding double-line.

    Mengembalikan (walls, stats). Setiap wall: {a, b, thickness, type} dalam mm.
    """
    stats = {"segments_in": len(segments), "candidates": 0, "paired": 0,
             "unpaired": 0, "walls": 0}

    # kelompokkan berdasarkan orientasi + posisi garis (offset tegak lurus)
    groups: Dict[Tuple[str, int], List[Tuple[float, float, float]]] = {}
    for seg in segments:
        o = _orient(seg, angle_tol)
        if o is None:
            continue
        x1, y1, x2, y2 = seg
        if max(abs(x2 - x1), abs(y2 - y1)) < min_len:
            continue
        stats["candidates"] += 1
        if o == "h":
            pos = (y1 + y2) / 2.0
            s, e = sorted((x1, x2))
        else:
            pos = (x1 + x2) / 2.0
            s, e = sorted((y1, y2))
        key = (o, int(round(pos / offset_tol)))
        groups.setdefault(key, []).append((pos, s, e))

    walls: List[Dict] = []
    for (o, _), items in groups.items():
        # gabungkan garis dengan posisi sama
        by_pos: Dict[int, List[Tuple[float, float]]] = {}
        for pos, s, e in items:
            by_pos.setdefault(int(round(pos / offset_tol)), []).append((s, e))
        merged = {k: _merge_1d(v, merge_gap) for k, v in by_pos.items()}
        positions = sorted(merged.keys())

        # pasangkan garis yang bersebelahan (jarak = ketebalan dinding)
        used = set()
        for i in range(len(positions) - 1):
            if positions[i] in used:
                continue
            p1, p2 = positions[i], positions[i + 1]
            sep = abs(p2 - p1) * offset_tol
            if not (thickness_range[0] <= sep <= thickness_range[1]):
                continue
            for seg1 in merged[p1]:
                best = None
                for seg2 in merged[p2]:
                    ov = min(seg1[1], seg2[1]) - max(seg1[0], seg2[0])
                    if ov > min_len * 0.5 and (best is None or ov > best[0]):
                        best = (ov, seg2)
                if best is None:
                    continue
                seg2 = best[1]
                s = max(seg1[0], seg2[0])
                e = min(seg1[1], seg2[1])
                c = (p1 + p2) / 2.0 * offset_tol
                if o == "h":
                    walls.append({"a": [s, c], "b": [e, c], "thickness": round(sep, 1)})
                else:
                    walls.append({"a": [c, s], "b": [c, e], "thickness": round(sep, 1)})
                used.add(p1)
                used.add(p2)
                stats["paired"] += 1
        stats["unpaired"] += len(positions) - len(used)

    walls = _merge_collinear(walls, gap_tol=150.0, offset_tol=offset_tol)
    stats["walls"] = len(walls)
    return walls, stats


def _merge_collinear(walls: List[Dict], gap_tol: float = 150.0, offset_tol: float = 35.0) -> List[Dict]:
    """Gabungkan dinding segaris yang bersambung (mis. akibat pintu terputus)."""
    buckets: Dict[Tuple[str, int, int], List[Dict]] = {}
    for w in walls:
        o = _orient((w["a"][0], w["a"][1], w["b"][0], w["b"][1]))
        if o == "h":
            key = (o, int(round(w["a"][1] / offset_tol)), int(round(w["thickness"] / 10)))
        elif o == "v":
            key = (o, int(round(w["a"][0] / offset_tol)), int(round(w["thickness"] / 10)))
        else:
            key = ("x", 0, 0)
        buckets.setdefault(key, []).append(w)

    result: List[Dict] = []
    for key, group in buckets.items():
        o = key[0]
        if o == "x":
            result.extend(group)
            continue
        axis = 0 if o == "h" else 1
        group.sort(key=lambda w: min(w["a"][axis], w["b"][axis]))
        cur = dict(group[0])
        for w in group[1:]:
            cs = min(cur["a"][axis], cur["b"][axis])
            ce = max(cur["a"][axis], cur["b"][axis])
            ws = min(w["a"][axis], w["b"][axis])
            we = max(w["a"][axis], w["b"][axis])
            if ws <= ce + gap_tol:
                new_end = max(ce, we)
                if axis == 0:
                    cur["a"] = [cs, cur["a"][1]]
                    cur["b"] = [new_end, cur["a"][1]]
                else:
                    cur["a"] = [cur["a"][0], cs]
                    cur["b"] = [cur["a"][0], new_end]
            else:
                result.append(cur)
                cur = dict(w)
        result.append(cur)
    return result


# -------------------------------------------------- dinding -> mask -> ruang ---


def merge_walls_and_gaps(walls: List[Dict], gap_tol: float = 1200.0,
                         offset_tol: float = 50.0) -> List[Dict]:
    """
    Gabungkan dinding segaris menjadi satu, DAN catat celah di antaranya.

    Celah pada gambar denah hampir selalu berarti bukaan (pintu). Jadi selain
    dinding utuh, fungsi ini mengembalikan `_gaps` per dinding yang dipakai
    `build_draft_spec` untuk membuat object opening otomatis (bertanda "perlu
    diperiksa").
    """
    buckets: Dict[Tuple[str, int, int], List[Dict]] = {}
    for w in walls:
        o = _orient((w["a"][0], w["a"][1], w["b"][0], w["b"][1]))
        if o is None:
            continue
        pos = w["a"][1] if o == "h" else w["a"][0]
        key = (o, int(round(pos / max(1.0, offset_tol))), int(round(float(w.get("thickness", 100)) / 60)))
        buckets.setdefault(key, []).append(w)

    out: List[Dict] = []
    for (o, _, _), group in buckets.items():
        axis = 0 if o == "h" else 1
        group.sort(key=lambda w: min(w["a"][axis], w["b"][axis]))
        cur = None
        for w in group:
            ws, we = sorted((w["a"][axis], w["b"][axis]))
            if cur is None:
                cur = {"a": list(w["a"]), "b": list(w["b"]),
                       "thickness": float(w.get("thickness", 100)), "_gaps": []}
                cs, ce = sorted((cur["a"][axis], cur["b"][axis]))
                continue
            cs, ce = sorted((cur["a"][axis], cur["b"][axis]))
            if ws <= ce + gap_tol:
                if ws > ce + 60:
                    cur["_gaps"].append((round(ce, 1), round(ws, 1)))
                new_end = max(ce, we)
                if axis == 0:
                    cur["a"] = [cs, cur["a"][1]]
                    cur["b"] = [new_end, cur["a"][1]]
                else:
                    cur["a"] = [cur["a"][0], cs]
                    cur["b"] = [cur["a"][0], new_end]
            else:
                out.append(cur)
                cur = {"a": list(w["a"]), "b": list(w["b"]),
                       "thickness": float(w.get("thickness", 100)), "_gaps": []}
        if cur is not None:
            out.append(cur)
    return out


def rasterize_walls(walls: List[Dict], scale: float, margin: float = 600.0):
    """
    Gambar dinding ke mask biner (255 = dinding). Skala mm per piksel.
    Mengembalikan (mask, (offset_x, offset_y)) dalam mm.
    """
    xs = [c for w in walls for c in (w["a"][0], w["b"][0])]
    ys = [c for w in walls for c in (w["a"][1], w["b"][1])]
    if not xs:
        raise ValueError("Tidak ada dinding untuk dirasterisasi.")
    x0, x1 = min(xs) - margin, max(xs) + margin
    y0, y1 = min(ys) - margin, max(ys) + margin
    w_px = int(math.ceil((x1 - x0) / scale))
    h_px = int(math.ceil((y1 - y0) / scale))
    mask = np.zeros((h_px, w_px), np.uint8)

    def to_px(p):
        return (int(round((p[0] - x0) / scale)), int(round((p[1] - y0) / scale)))

    for w in walls:
        t = max(1, int(round(w.get("thickness", 100) / scale)))
        cv2.line(mask, to_px(w["a"]), to_px(w["b"]), 255, thickness=t)
    return mask, (x0, y0)


def mask_to_rooms(mask: np.ndarray, scale: float, offset: Tuple[float, float],
                  min_area_m2: float = 2.0, simplify_mm: float = 60.0) -> List[Dict]:
    """Cari ruang tertutup dari mask dinding -> poligon dalam mm."""
    free = cv2.bitwise_not(mask)
    # tutup celah kecil (pintu yang belum tergambar) agar ruang tetap terdeteksi
    kernel = np.ones((3, 3), np.uint8)
    free = cv2.morphologyEx(free, cv2.MORPH_OPEN, kernel, iterations=1)

    n, labels, stats, centroids = cv2.connectedComponentsWithStats(free, connectivity=4)
    rooms: List[Dict] = []
    ox, oy = offset
    for i in range(1, n):
        area_px = stats[i, cv2.CC_STAT_AREA]
        area_m2 = area_px * (scale ** 2) / 1e6
        if area_m2 < min_area_m2:
            continue
        x, y, w, h = stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_TOP], \
            stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT]
        # ruang yang menyentuh tepi gambar = luar bangunan, abaikan
        if x <= 1 or y <= 1 or x + w >= mask.shape[1] - 1 or y + h >= mask.shape[0] - 1:
            continue
        comp = (labels[y:y + h, x:x + w] == i).astype(np.uint8) * 255
        contours, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        cnt = max(contours, key=cv2.contourArea)
        approx = cv2.approxPolyDP(cnt, simplify_mm / scale, True)
        poly = [[round((int(px) + x) * scale + ox, 1), round((int(py) + y) * scale + oy, 1)]
                for px, py in (p[0] for p in approx)]
        if len(poly) < 3:
            continue
        rooms.append({
            "polygon": poly,
            "area_m2": round(G.poly_area_m2(poly), 2),
            "centroid": [round((centroids[i][0]) * scale + ox, 1),
                         round((centroids[i][1]) * scale + oy, 1)],
        })
    rooms.sort(key=lambda r: -r["area_m2"])
    for idx, room in enumerate(rooms, start=1):
        room["id"] = f"R{idx:02d}"
        room["name"] = f"Ruang {idx}"
    return rooms


# ------------------------------------------------------------- draft spec -----

DEFAULT_FINISHES = {
    "TL-6060": {"name": "Keramik lantai 60x60 matte", "boq_item": "AHSP-FLR-600", "unit": "m2", "waste_pct": 5},
    "TL-3030": {"name": "Keramik lantai 30x30 anti-slip", "boq_item": "AHSP-FLR-303", "unit": "m2", "waste_pct": 5},
    "SKT-10": {"name": "Skirting keramik h=100 mm", "boq_item": "AHSP-FLR-SKT", "unit": "m1", "waste_pct": 3},
    "CAT-INT": {"name": "Cat interior emulsion 2 lapis", "boq_item": "AHSP-WAL-PNT", "unit": "m2", "waste_pct": 0},
    "TIL-3060": {"name": "Keramik dinding 30x60", "boq_item": "AHSP-WAL-TIL", "unit": "m2", "waste_pct": 6},
    "GYP-9": {"name": "Plafon gypsum 9 mm flat", "boq_item": "AHSP-CLG-GYP", "unit": "m2", "waste_pct": 4},
    "LIST-GYP": {"name": "List profil gypsum", "boq_item": "AHSP-CLG-LIST", "unit": "m1", "waste_pct": 3},
    "CAT-PLH": {"name": "Cat plafon 2 lapis", "boq_item": "AHSP-CLG-PNT", "unit": "m2", "waste_pct": 0},
}


def build_draft_spec(walls: List[Dict], rooms: List[Dict], *, source: str, scale_mm_per_px: float,
                     project_name: str = "Draft Otomatis", report: Optional[Dict] = None) -> Dict:
    """Susun draft spec siap-diperiksa (semua finishing diisi default konservatif)."""
    wall_rows = []
    opening_rows = []
    for idx, w in enumerate(walls, start=1):
        wid = f"W{idx:02d}"
        wall_rows.append({
            "id": wid,
            "level": "L1",
            "a": [round(w["a"][0], 1), round(w["a"][1], 1)],
            "b": [round(w["b"][0], 1), round(w["b"][1], 1)],
            "thickness": round(float(w.get("thickness", 100))),
            "height": 3200,
            "type": "exterior" if float(w.get("thickness", 100)) >= 140 else "interior",
            "ifc_class": "IfcWallStandardCase",
        })
        # celah pada dinding -> dugaan pintu/bukaan
        axis = 0 if abs(w["b"][0] - w["a"][0]) >= abs(w["b"][1] - w["a"][1]) else 1
        origin = min(w["a"][axis], w["b"][axis])
        for gs, ge in w.get("_gaps", []):
            width = ge - gs
            if width < 500 or width > 3000:
                continue
            opening_rows.append({
                "id": f"OPD-{len(opening_rows) + 1:02d}",
                "level": "L1", "wall": wid, "room": None,
                "kind": "door", "type": "dugaan_otomatis",
                "offset": round(gs - origin, 1),
                "width": round(width, 1),
                "height": 2100, "sill": 0, "leaf": "single",
                "boq_item": "AHSP-DR-PNL",
                "_auto": True,
                "_note": "Terdeteksi dari celah dinding - verifikasi manual",
            })

    room_rows = []
    for room in rooms:
        room_rows.append({
            "id": room["id"], "level": "L1", "name": room.get("name", room["id"]),
            "function": "unknown",
            "polygon": room["polygon"],
            "floor_finish": "TL-6060", "wall_finish": "CAT-INT", "skirting_finish": "SKT-10",
            "ceiling": {"type": "flat", "finish": "GYP-9", "height": 2800,
                        "paint": "CAT-PLH", "list": "LIST-GYP"},
            "extras": [],
            "_detected_area_m2": room["area_m2"],
        })

    return {
        "meta": {
            "spec_version": "1.0",
            "id": "DRAFT-AUTO",
            "name": project_name,
            "client": "-",
            "location": "-",
            "discipline": "Interior Fit-Out",
            "unit": "mm",
            "currency": "IDR",
            "date": "",
            "rate_file": "spec/rates/ahsp-interior.json",
            "source": source,
            "scale_mm_per_px": scale_mm_per_px,
            "note": "DRAFT hasil ekstraksi otomatis. WAJIB diperiksa: nama ruang, ketebalan dinding, "
                    "pintu/jendela, dan finishing belum diisi.",
        },
        "conventions": {
            "wall_input": "centerline",
            "wall_height_default": 3200,
            "opening_offset_origin": "titik A dinding (centerline), diukur ke arah titik B",
            "opening_position": "center opening = offset + width/2",
            "ceiling_drop_default": 400,
            "skirting_height": 100,
        },
        "cost_policy": {"overhead_pct": 8.0, "contingency_pct": 5.0, "ppn_pct": 11.0, "rounding": 1000},
        "finishes": DEFAULT_FINISHES,
        "levels": [{"id": "L1", "name": "Lantai 1", "elevation": 0, "wall_height": 3200}],
        "walls": wall_rows,
        "openings": opening_rows,
        "rooms": room_rows,
        "furniture": [],
        "project_extras": [],
        "_ingest_report": report or {},
    }


def confidence(report: Dict, rooms: List[Dict]) -> Dict:
    """Skor keyakinan kasar + daftar hal yang WAJIB diperiksa manusia."""
    notes: List[str] = []
    walls = int(report.get("walls", 0))
    score = 0.0

    if walls >= 4:
        score += 0.30
    else:
        notes.append("Dinding terdeteksi sangat sedikit (<4). Periksa skala atau kontras gambar.")

    area = sum(float(r.get("area_m2", 0)) for r in rooms)
    if rooms:
        score += 0.45
        if len(rooms) >= 3:
            score += 0.10
        if area < 8:
            notes.append("Total luas ruang < 8 m2 - kemungkinan skala gambar salah (cek satuan mm/m).")
    else:
        notes.append("Tidak ada ruang tertutup: dinding terputus, atau gambar bukan denah tertutup.")

    cand = int(report.get("candidates", 0))
    paired = int(report.get("paired", 0))
    if int(report.get("rect_walls", 0)) > 0 and paired == 0:
        # dinding dibaca langsung sebagai pita tertutup (paling akurat) - tidak butuh pairing
        score += 0.15
    elif cand:
        ratio = paired / max(1, cand)
        score += 0.15 * min(1.0, ratio / 0.75)
        if ratio < 0.5 and int(report.get("rect_walls", 0)) == 0:
            notes.append("Kurang dari separuh garis berpasangan menjadi dinding: kemungkinan furniture/"
                         "hatch ikut terbaca, atau ada layer yang perlu dikecualikan.")
    else:
        score += 0.10

    if report.get("source", "").lower().endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp")):
        notes.append("Jalur raster: bukaan hanya dideteksi dari celah dinding. Pintu/jendela pada "
                     "dinding yang digambar utuh tidak akan terdeteksi.")
        notes.append(f"Luas total terdeteksi {area:.1f} m2 - hasil rasterisasi biasanya 3-6% lebih "
                     "kecil dari ukuran sebenarnya.")
    if report.get("rect_walls") and report.get("rect_walls", 0) == 0 and cand > 0 and paired == 0:
        notes.append("Tidak ada dinding berbentuk pita tertutup: dinding kemungkinan digambar single-line.")

    return {"score": round(min(1.0, score), 2), "notes": notes,
            "walls": walls, "rooms": len(rooms), "area_m2": round(area, 2)}

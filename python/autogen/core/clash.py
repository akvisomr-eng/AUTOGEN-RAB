"""
autogen.core.clash
------------------
Clash check ringan dari spec saja (roadmap Fase 2.3) — tanpa SketchUp.

Yang diperiksa (semua hanya PERINGATAN, tidak pernah menggagalkan validasi):

  * ``window_blocked``     — furnitur berdiri di depan jendela ruangnya dan
                             tingginya melewati ambang bawah jendela
                             (mis. wardrobe 2,4 m menutupi jendela).
  * ``door_blocked``       — furnitur menutupi bentang pintu pada garis
                             dinding ruangnya.
  * ``outside_room``       — sudut footprint furnitur berada di luar poligon
                             ruangnya (mis. item bergeser menembus dinding).
  * ``furniture_overlap``  — footprint dua furnitur dalam satu ruang saling
                             tumpang tindih.

Bukti geometri 2D murni dari spec: footprint furnitur = persegi berputar
(position/dims/rotation, sama seperti scene3d), bentang bukaan = patch
setebal dinding dari ``geometry.opening_jambs``. Overlap dua poligon konveks
diuji dengan Separating Axis Theorem (SAT); "bersinggungan" sampai 5 mm
dianggap bukan clash agar peringatan tidak berisik karena pembulatan.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from .. import geometry as G

Point = Tuple[float, float]

TOL_MM = 5.0        # kedalaman tumpang tindih minimum (mm) agar dihitung clash
OUTSIDE_TOL_MM = 10.0   # sudut harus > 10 mm di luar poligon agar diperingatkan


def footprint(fur: Dict) -> Optional[List[Point]]:
    """Sudut footprint furnitur (persegi berputar) atau None bila tak lengkap."""
    pos = fur.get("position")
    dims = fur.get("dims") or []
    if not pos or len(pos) < 2 or len(dims) < 3:
        return None
    try:
        cx, cy = float(pos[0]), float(pos[1])
        hw, hd = float(dims[0]) / 2.0, float(dims[1]) / 2.0
    except (TypeError, ValueError):
        return None
    if hw <= 0 or hd <= 0:
        return None
    rot = math.radians(float(fur.get("rotation", 0) or 0))
    ca, sa = math.cos(rot), math.sin(rot)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca)
            for x, y in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd))]


def _axes(poly: Sequence[Point]) -> List[Point]:
    axes = []
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        ex, ey = x2 - x1, y2 - y1
        ln = math.hypot(ex, ey)
        if ln > 1e-9:
            axes.append((-ey / ln, ex / ln))
    return axes


def overlap_depth(a: Sequence[Point], b: Sequence[Point]) -> float:
    """Kedalaman tumpang tindih minimum dua poligon konveks (SAT), mm.

    0 bila terpisah pada satu sumbu. Untuk poligon konveks nilai minimum
    antar-sumbu adalah kedalaman penetrasi terbersih.
    """
    best: Optional[float] = None
    for ax, ay in _axes(a) + _axes(b):
        pa = [x * ax + y * ay for x, y in a]
        pb = [x * ax + y * ay for x, y in b]
        ov = min(max(pa), max(pb)) - max(min(pa), min(pb))
        if ov <= 0:
            return 0.0
        best = ov if best is None else min(best, ov)
    return best or 0.0


def _opening_patch(wall: Dict, op: Dict) -> List[Point]:
    """Persegi bentang bukaan setebal dinding pada centerline dinding."""
    p1, p2 = G.opening_jambs(wall, op)
    n = G.left_normal(G.unit(p1, p2))
    half = float(wall.get("thickness", 150) or 150) / 2.0
    return [(p1[0] + n[0] * half, p1[1] + n[1] * half),
            (p2[0] + n[0] * half, p2[1] + n[1] * half),
            (p2[0] - n[0] * half, p2[1] - n[1] * half),
            (p1[0] - n[0] * half, p1[1] - n[1] * half)]


def _point_edge_dist(pt: Point, poly: Sequence[Sequence[float]]) -> float:
    best = float("inf")
    for (ax, ay), (bx, by) in G.poly_edges(poly):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((pt[0] - ax) * dx + (pt[1] - ay) * dy) / l2))
        best = min(best, math.hypot(pt[0] - (ax + dx * t), pt[1] - (ay + dy * t)))
    return best


def check_clashes(rooms: Sequence[Dict], walls: Sequence[Dict],
                  openings: Sequence[Dict], furniture: Sequence[Dict]) -> List[Dict]:
    """Periksa clash furnitur dari dict spec mentah. Mengembalikan daftar
    peringatan terstruktur {kind, message, furniture_id, other_id, room}."""
    room_by_id = {r.get("id"): r for r in rooms}
    wall_by_id = {w.get("id"): w for w in walls}
    out: List[Dict] = []

    def _warn(kind, msg, fid, other, rid):
        out.append({"kind": kind, "message": msg, "furniture_id": fid,
                    "other_id": other, "room": rid})

    # patch bukaan + resolusi ruang pemiliknya (dari field room, atau dari
    # poligon yang memuat titik tengah bukaan)
    patches = []
    for op in openings:
        wall = wall_by_id.get(op.get("wall"))
        if wall is None:
            continue
        try:
            patch = _opening_patch(wall, op)
            center = G.opening_center(wall, op)
        except Exception:                                    # noqa: BLE001
            continue
        rid = op.get("room")
        if rid not in room_by_id:
            rid = None
            for r in rooms:
                poly = r.get("polygon") or []
                if len(poly) >= 3 and G.point_in_poly(center, poly):
                    rid = r.get("id")
                    break
        if rid is not None:
            patches.append((op, patch, rid))

    items = []
    for fur in furniture:
        fp = footprint(fur)
        if fp is not None:
            items.append((fur, fp))

    for fur, fp in items:
        fid = fur.get("id", "?")
        rid = fur.get("room")
        room = room_by_id.get(rid)
        try:
            h = float(fur["dims"][2])
        except (TypeError, ValueError, KeyError, IndexError):
            h = 0.0

        # sudut footprint di luar poligon ruangnya
        if room is not None:
            poly = room.get("polygon") or []
            if len(poly) >= 3:
                for c in fp:
                    if (not G.point_in_poly(c, poly)
                            and _point_edge_dist(c, poly) > OUTSIDE_TOL_MM):
                        _warn("outside_room",
                              f"Furnitur {fid} keluar dari ruang {rid}: sudut footprint "
                              f"di luar poligon ruang (clash ringan).",
                              fid, None, rid)
                        break

        # menutupi bentang jendela/pintu ruangnya
        for op, patch, orid in patches:
            if orid != rid:
                continue
            if overlap_depth(fp, patch) <= TOL_MM:
                continue
            oid = op.get("id", "?")
            wid = op.get("wall", "?")
            if op.get("kind") == "window":
                sill = float(op.get("sill", 0) or 0)
                if h > sill:
                    _warn("window_blocked",
                          f"Furnitur {fid} menutupi jendela {oid} pada dinding {wid}: "
                          f"tinggi furnitur {h:.0f} mm melewati ambang {sill:.0f} mm "
                          f"(clash ringan).",
                          fid, oid, rid)
            elif op.get("kind") == "door":
                _warn("door_blocked",
                      f"Furnitur {fid} menutupi pintu {oid} pada dinding {wid} "
                      f"(clash ringan).",
                      fid, oid, rid)

    # furnitur saling tumpang tindih dalam satu ruang — hanya bila rentang
    # vertikalnya juga beririsan (kabinet atas di atas kitchen counter wajar)
    def _zrange(fur: Dict) -> Tuple[float, float]:
        z0 = float(fur.get("elevation", 0) or 0)
        try:
            h = float(fur["dims"][2])
        except (TypeError, ValueError, KeyError, IndexError):
            h = 0.0
        return z0, z0 + h

    for i in range(len(items)):
        f1, fp1 = items[i]
        for j in range(i + 1, len(items)):
            f2, fp2 = items[j]
            if f1.get("room") != f2.get("room"):
                continue
            zov = min(_zrange(f1)[1], _zrange(f2)[1]) - max(_zrange(f1)[0], _zrange(f2)[0])
            if zov <= TOL_MM:
                continue
            depth = overlap_depth(fp1, fp2)
            if depth > TOL_MM:
                _warn("furniture_overlap",
                      f"Furnitur {f1.get('id', '?')} dan {f2.get('id', '?')} tumpang tindih "
                      f"di ruang {f1.get('room')}: kedalaman ~{depth:.0f} mm (clash ringan).",
                      f1.get("id", "?"), f2.get("id", "?"), f1.get("room"))
    return out

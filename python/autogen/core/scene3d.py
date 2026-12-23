"""
autogen.core.scene3d
--------------------
Dari spec 2D (dinding/ruang/bukaan/furnitur) menjadi **model 3D** yang bisa
dibuka di SketchUp.

Tiga hal yang membuat modul ini berguna:

1. **Dinding dilubangi tanpa boolean.** Bukaan (pintu/jendela) tidak dipotong
   dengan operasi solid yang sering gagal di SketchUp, tetapi dinding dipecah
   menjadi pier–sill–lintel. Hasilnya geometri bersih, selalu berhasil, dan
   volumenya sama dengan hitungan RAB.
2. **Tiga format keluaran dari satu deskripsi adegan:**
      * `.rb`   — skrip Ruby native SketchUp (dinding sebagai face + pushpull,
                  layer/tag, material, label ruang, scene kamera)
      * `.dae`  — COLLADA (impor langsung: File → Import → .dae)
      * `.obj`  — cadangan universal untuk software lain
   Ketiganya dibangun dari daftar solid yang sama, jadi tidak mungkin berbeda.
3. **Pratinjau SVG isometrik** tanpa dependensi (bisa dilihat di browser,
   termasuk saat offline).

Konvensi satuan: spec dalam **milimeter** (sumbu XY, Z ke atas). COLLADA dan OBJ
ditulis dalam **meter** (standar SketchUp); `.rb` memakai `.mm` sehingga nilainya
identik dengan spec.

Batas jujur: tidak ada atap otomatis yang mengikuti bentuk bangunan kompleks
(hanya atap pelana sederhana dari bounding box), tidak ada boolean/boolean mesh,
tidak ada furnitur model halus — furnitur berupa box parametrik.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .stairs import StairError, compute_stair

Point2 = Tuple[float, float]
Point3 = Tuple[float, float, float]
Poly = List[Point3]

MM = 0.001  # mm -> m

# ------------------------------------------------------------------ warna ----
C_WALL = (222, 226, 232)
C_WALL_INT = (238, 240, 244)
C_FLOOR = (198, 176, 148)
C_FLOOR_WET = (150, 186, 200)
C_CEIL = (244, 246, 248)
C_DOOR = (176, 118, 60)
C_WINDOW = (134, 197, 232)
C_ROOF = (170, 76, 58)
C_FURN = (128, 104, 74)
C_SLAB = (170, 170, 170)
C_STAIR = (146, 146, 156)

FLOOR_COLOR_BY_FUNCTION = {
    "bathroom": C_FLOOR_WET, "kitchen": C_FLOOR_WET, "laundry": C_FLOOR_WET,
    "service": C_FLOOR_WET,
}

DEFAULT_OPTS = {
    "wall_height_mm": None,        # None = ikut spec per level
    "ceiling": False,              # plafon (dimatikan agar interior terlihat)
    "roof": False,                 # atap pelana sederhana
    "roof_slope_deg": 30.0,
    "roof_overhang_mm": 600.0,
    "furniture": True,
    "wall_skin": False,            # skin finishing per ruang (opt-in)
    "slab_mm": 120.0,              # tebal plat lantai di bawah z=0
    "door_leaf": True,
    "window_glass": True,
    "labels": True,
}


# ============================================================== solid ========
@dataclass
class Solid:
    """Satu benda 3D: nama, klasifikasi, warna, daftar poligon (mm)."""

    kind: str
    name: str
    ifc: str
    color: Tuple[int, int, int]
    faces: List[Poly] = field(default_factory=list)
    meta: Dict = field(default_factory=dict)

    def bounds(self) -> Tuple[Point3, Point3]:
        xs = [p[0] for f in self.faces for p in f]
        ys = [p[1] for f in self.faces for p in f]
        zs = [p[2] for f in self.faces for p in f]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def centroid(self) -> Point3:
        lo, hi = self.bounds()
        return ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)

    def volume_m3(self) -> float:
        """Volume kotak pembatas (untuk estimasi cepat, bukan volume mesh)."""
        lo, hi = self.bounds() if self.faces else ((0, 0, 0), (0, 0, 0))
        return (hi[0] - lo[0]) * (hi[1] - lo[1]) * (hi[2] - lo[2]) * 1e-9


def _box_from_base(p1: Point2, p2: Point2, p3: Point2, p4: Point2,
                   z0: float, z1: float) -> List[Poly]:
    """Balok dari 4 titik alas (urut keliling) + dua ketinggian."""
    base = [(p1[0], p1[1], z0), (p2[0], p2[1], z0), (p3[0], p3[1], z0), (p4[0], p4[1], z0)]
    top = [(p[0], p[1], z1) for p in base]
    return [
        base[::-1], top,
        [base[0], base[1], top[1], top[0]],
        [base[1], base[2], top[2], top[1]],
        [base[2], base[3], top[3], top[2]],
        [base[3], base[0], top[0], top[3]],
    ]


def _prism(poly: Sequence[Point2], z0: float, z1: float) -> List[Poly]:
    """Prisma dari poligon alas (dipakai untuk plat lantai/plafon)."""
    base = [(p[0], p[1], z0) for p in poly]
    top = [(p[0], p[1], z1) for p in poly]
    faces = [top, base[::-1]]
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        faces.append([base[i], base[j], top[j], top[i]])
    return faces


def _slab_faces(outer: Sequence[Point2], void: Sequence[Point2],
                z0: float, z1: float) -> List[Poly]:
    """Faces pelat: prisma poligon luar; bila void persegi sumbu di dalamnya,
    pelat digambar sebagai bingkai (4 strip atas/bawah + sisi luar/dalam)."""
    if void and len(outer) == 4 and len(void) == 4:
        ox = [p[0] for p in outer]; oy = [p[1] for p in outer]
        ix = [p[0] for p in void]; iy = [p[1] for p in void]
        ox0, ox1, oy0, oy1 = min(ox), max(ox), min(oy), max(oy)
        ix0, ix1, iy0, iy1 = min(ix), max(ix), min(iy), max(iy)
        if ox0 < ix0 and ix1 < ox1 and oy0 < iy0 and iy1 < oy1:
            def quad(pts, z):
                return [(x, y, z) for x, y in pts]
            strips = [
                [(ox0, oy0), (ox1, oy0), (ix1, iy0), (ix0, iy0)],   # bawah void
                [(ix0, iy1), (ix1, iy1), (ox1, oy1), (ox0, oy1)],   # atas void
                [(ox0, iy0), (ix0, iy0), (ix0, iy1), (ox0, iy1)],   # kiri
                [(ix1, iy0), (ox1, iy0), (ox1, iy1), (ix1, iy1)],   # kanan
            ]
            faces = []
            for s in strips:
                faces.append(quad(s, z1))
                faces.append(quad(s[::-1], z0))
            faces += _prism(outer, z0, z1)[2:]
            faces += [f[::-1] for f in _prism(void, z0, z1)[2:]]
            return faces
    return _prism(outer, z0, z1)


def _unit(a: Point2, b: Point2) -> Point2:
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy) or 1.0
    return dx / d, dy / d


# ============================================================== scene ========
class Scene:
    """Kumpulan solid + parameter tampilan, siap diekspor."""

    def __init__(self, name: str = "Model 3D"):
        self.name = name
        self.solids: List[Solid] = []
        self.levels: List[Dict] = []
        self.labels: List[Dict] = []          # {text, x, y, z, kind}
        self.lines: List[Dict] = []           # jaringan: {kind, sub, color, width_mm, pts}
        self.warnings: List[str] = []
        self.stats: Dict[str, float] = {}

    def add(self, solid: Solid) -> Solid:
        self.solids.append(solid)
        return solid

    def by_kind(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for s in self.solids:
            out[s.kind] = out.get(s.kind, 0) + 1
        return out

    def bounds(self) -> Tuple[Point3, Point3]:
        xs, ys, zs = [], [], []
        for s in self.solids:
            lo, hi = s.bounds()
            xs += [lo[0], hi[0]]
            ys += [lo[1], hi[1]]
            zs += [lo[2], hi[2]]
        if not xs:
            return (0, 0, 0), (0, 0, 0)
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def bbox_size_m(self) -> Tuple[float, float, float]:
        lo, hi = self.bounds()
        return ((hi[0] - lo[0]) * MM, (hi[1] - lo[1]) * MM, (hi[2] - lo[2]) * MM)


# ============================================================== builder ======
def _opening_boxes(wall: Dict, op: Dict, z0: float, h: float,
                   u: Point2, n: Point2, a: Point2, t: float) -> List[Poly]:
    """Potongan dinding di atas/bawah bukaan (lintel & sill)."""
    faces: List[Poly] = []
    off = float(op.get("offset", 0) or 0)
    w = float(op.get("width", 0) or 0)
    oh = float(op.get("height", 2100) or 2100)
    sill = float(op.get("sill", 0) or 0)
    if w <= 0:
        return faces
    s0, s1 = off, off + w
    p1 = (a[0] + u[0] * s0 + n[0] * t / 2, a[1] + u[1] * s0 + n[1] * t / 2)
    p2 = (a[0] + u[0] * s1 + n[0] * t / 2, a[1] + u[1] * s1 + n[1] * t / 2)
    p3 = (a[0] + u[0] * s1 - n[0] * t / 2, a[1] + u[1] * s1 - n[1] * t / 2)
    p4 = (a[0] + u[0] * s0 - n[0] * t / 2, a[1] + u[1] * s0 - n[1] * t / 2)
    if sill > 1.0:
        faces += _box_from_base(p1, p2, p3, p4, z0, z0 + min(sill, h))
    top = min(sill + oh, h)
    if top < h - 1.0:
        faces += _box_from_base(p1, p2, p3, p4, z0 + top, z0 + h)
    return faces


_FINISH_PALETTE = [(233, 229, 219), (214, 205, 190), (176, 196, 188),
                   (203, 183, 160), (188, 198, 214), (222, 200, 178)]


def _finish_color(code: str, finish_name: str = "") -> Tuple[int, int, int]:
    """Warna representatif per kode finishing (untuk skin dinding)."""
    s = (str(code) + " " + str(finish_name)).upper()
    if "TIL" in s or "KERAMIK DINDING" in s:
        return (94, 168, 178)
    if "PNL" in s or "WPC" in s or "PANEL" in s:
        return (154, 108, 72)
    if "CAT" in s:
        return (233, 229, 219)
    idx = sum(ord(c) for c in str(code)) % len(_FINISH_PALETTE)
    return _FINISH_PALETTE[idx]


def _skin_pieces(pts: Sequence[Point2], room: Dict, openings: Sequence[Dict],
                 walls_by_id: Dict, ceil_h: float) -> List[Dict]:
    """Potongan skin finishing satu ruang: {corners, z0, z1, finish}.

    Skin mengikuti tepi polygon ruang (sisi dalam dinding), dipotong pada
    bentang bukaan ruang itu dan dipecah per pita finishing (termasuk
    wall_finish_lower). Basisnya persis geometri BOQ (room_wall_bands),
    jadi warna per pita cocok dengan item RAB dindingnya.
    """
    H = float(ceil_h)
    if H <= 0 or len(pts) < 3:
        return []
    lower = room.get("wall_finish_lower") or {}
    bands = []
    if lower.get("finish"):
        hlow = min(float(lower.get("height", 0) or 0), H)
        if hlow > 0:
            bands.append((0.0, hlow, lower["finish"]))
        if H - hlow > 1 and room.get("wall_finish"):
            bands.append((hlow, H, room["wall_finish"]))
    elif room.get("wall_finish"):
        bands.append((0.0, H, room["wall_finish"]))
    if not bands:
        return []

    cx, cy = _centroid(pts)
    my_openings = [o for o in openings if o.get("room") == room.get("id")]
    out: List[Dict] = []
    n = len(pts)
    for i in range(n):
        p1, p2 = pts[i], pts[(i + 1) % n]
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        L = math.hypot(dx, dy)
        if L < 50:
            continue
        u = (dx / L, dy / L)
        nin = (-u[1], u[0])
        mid = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
        if (cx - mid[0]) * nin[0] + (cy - mid[1]) * nin[1] < 0:
            nin = (-nin[0], -nin[1])

        cuts = []          # (t0, t1, z0, z1) sepanjang tepi ini
        for op in my_openings:
            wall = walls_by_id.get(op.get("wall", ""))
            if not wall or not wall.get("a") or not wall.get("b"):
                continue
            a = (float(wall["a"][0]), float(wall["a"][1]))
            wu = _unit(a, (float(wall["b"][0]), float(wall["b"][1])))
            if abs(wu[0] * u[0] + wu[1] * u[1]) < 0.999:
                continue
            s0 = float(op.get("offset", 0) or 0)
            s1 = s0 + float(op.get("width", 0) or 0)
            pa = (a[0] + wu[0] * s0, a[1] + wu[1] * s0)
            pb = (a[0] + wu[0] * s1, a[1] + wu[1] * s1)
            ta = (pa[0] - p1[0]) * u[0] + (pa[1] - p1[1]) * u[1]
            tb = (pb[0] - p1[0]) * u[0] + (pb[1] - p1[1]) * u[1]
            # garis dinding harus dekat dengan tepi ruang (selisih setebal
            # setengah dinding) — parallel tapi jauh berarti dinding lain
            perp = abs((pa[0] - p1[0]) * nin[0] + (pa[1] - p1[1]) * nin[1])
            if perp > 1000:
                continue
            lo, hi = max(0.0, min(ta, tb)), min(L, max(ta, tb))
            if hi - lo < 1:
                continue
            sill = float(op.get("sill", 0) or 0)
            cuts.append((lo, hi, sill, sill + float(op.get("height", 0) or 0)))

        bps = sorted({0.0, L} | {c[0] for c in cuts} | {c[1] for c in cuts})
        for j in range(len(bps) - 1):
            t0, t1 = bps[j], bps[j + 1]
            if t1 - t0 < 1:
                continue
            tm = (t0 + t1) / 2
            zranges = [(0.0, H)]
            for (c0, c1, cz0, cz1) in cuts:
                if c0 - 0.5 <= tm <= c1 + 0.5:
                    nxt = []
                    for (rz0, rz1) in zranges:
                        if cz0 > rz0:
                            nxt.append((rz0, min(cz0, rz1)))
                        if cz1 < rz1:
                            nxt.append((max(cz1, rz0), rz1))
                    zranges = [(a, b) for a, b in nxt if b - a > 1]
                    break
            corners = [(p1[0] + u[0] * t0 + nin[0] * 2, p1[1] + u[1] * t0 + nin[1] * 2),
                       (p1[0] + u[0] * t1 + nin[0] * 2, p1[1] + u[1] * t1 + nin[1] * 2),
                       (p1[0] + u[0] * t1 + nin[0] * 14, p1[1] + u[1] * t1 + nin[1] * 14),
                       (p1[0] + u[0] * t0 + nin[0] * 14, p1[1] + u[1] * t0 + nin[1] * 14)]
            for (rz0, rz1) in zranges:
                for (bz0, bz1, fcode) in bands:
                    iz0, iz1 = max(rz0, bz0), min(rz1, bz1)
                    if iz1 - iz0 > 1:
                        out.append({"corners": corners, "z0": iz0, "z1": iz1,
                                    "finish": fcode})
    return out


def build_scene(spec: Dict, opts: Optional[Dict] = None) -> Scene:
    """Bangun adegan 3D dari spec (dict). Aman untuk spec draft hasil ingest."""
    o = {**DEFAULT_OPTS, **(opts or {})}
    meta = spec.get("meta", {}) or {}
    scene = Scene(meta.get("name") or "Model 3D")
    levels = spec.get("levels") or [{"id": "L1", "name": "Lantai 1", "elevation": 0,
                                     "wall_height": 3200}]
    walls = spec.get("walls") or []
    rooms = spec.get("rooms") or []
    openings = spec.get("openings") or []
    furniture = spec.get("furniture") or []

    if not walls:
        scene.warnings.append("Spec tidak berisi dinding; model 3D hanya plat & label.")
    if not rooms:
        scene.warnings.append("Spec tidak berisi ruang; plat lantai tidak bisa dibuat.")

    op_by_wall: Dict[str, List[Dict]] = {}
    for op in openings:
        op_by_wall.setdefault(op.get("wall", ""), []).append(op)
    walls_by_id = {w.get("id"): w for w in walls}
    finishes = spec.get("finishes") or {}

    for lv in levels:
        lid = lv.get("id", "L1")
        z0 = float(lv.get("elevation", 0) or 0)
        lh = float(o.get("wall_height_mm") or lv.get("wall_height", 3200) or 3200)
        scene.levels.append({"id": lid, "name": lv.get("name", lid), "elevation_mm": z0,
                             "wall_height_mm": lh})

        # ---------------------------------------------------------- dinding --
        for w in walls:
            if w.get("level", lid) != lid:
                continue
            a = (float(w["a"][0]), float(w["a"][1]))
            b = (float(w["b"][0]), float(w["b"][1]))
            t = float(w.get("thickness", 100) or 100)
            h = float(w.get("height", lh) or lh)
            if t <= 0 or h <= 0:
                continue
            u = _unit(a, b)
            n = (-u[1], u[0])
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 1.0:
                continue
            exterior = (w.get("type") == "exterior")
            color = C_WALL if exterior else C_WALL_INT
            wall_solid = Solid("wall", w.get("id", "W"), w.get("ifc_class",
                              "IfcWallStandardCase"), color,
                              meta={"level": lid, "height_mm": h, "thickness_mm": t,
                                    "length_mm": L})
            holes = []
            for op in sorted(op_by_wall.get(w.get("id"), []),
                             key=lambda x: float(x.get("offset", 0) or 0)):
                off = float(op.get("offset", 0) or 0)
                ow = float(op.get("width", 0) or 0)
                if ow <= 0:
                    continue
                holes.append((max(0.0, off), min(L, off + ow), op))

            # pier di antara bukaan
            cursor = 0.0
            pieces: List[Tuple[float, float]] = []
            for s0, s1, _op in holes:
                if s0 > cursor + 1.0:
                    pieces.append((cursor, s0))
                cursor = max(cursor, s1)
            if cursor < L - 1.0:
                pieces.append((cursor, L))
            if not holes:
                pieces = [(0.0, L)]

            for s0, s1 in pieces:
                p1 = (a[0] + u[0] * s0 + n[0] * t / 2, a[1] + u[1] * s0 + n[1] * t / 2)
                p2 = (a[0] + u[0] * s1 + n[0] * t / 2, a[1] + u[1] * s1 + n[1] * t / 2)
                p3 = (a[0] + u[0] * s1 - n[0] * t / 2, a[1] + u[1] * s1 - n[1] * t / 2)
                p4 = (a[0] + u[0] * s0 - n[0] * t / 2, a[1] + u[1] * s0 - n[1] * t / 2)
                wall_solid.faces += _box_from_base(p1, p2, p3, p4, z0, z0 + h)

            # lintel & sill
            for s0, s1, op in holes:
                wall_solid.faces += _opening_boxes(w, op, z0, h, u, n, a, t)

            scene.add(wall_solid)

            # ------------------------------------------------- bukaan isi -----
            for s0, s1, op in holes:
                off, ow = s0, s1 - s0
                is_door = (op.get("kind") == "door")
                oh = float(op.get("height", 2100) or 2100)
                sill = float(op.get("sill", 0) or 0)
                if is_door and not o.get("door_leaf"):
                    continue
                if not is_door and not o.get("window_glass"):
                    continue
                thick = 40.0 if is_door else 20.0
                p1 = (a[0] + u[0] * off + n[0] * thick / 2,
                      a[1] + u[1] * off + n[1] * thick / 2)
                p2 = (a[0] + u[0] * (off + ow) + n[0] * thick / 2,
                      a[1] + u[1] * (off + ow) + n[1] * thick / 2)
                p3 = (a[0] + u[0] * (off + ow) - n[0] * thick / 2,
                      a[1] + u[1] * (off + ow) - n[1] * thick / 2)
                p4 = (a[0] + u[0] * off - n[0] * thick / 2,
                      a[1] + u[1] * off - n[1] * thick / 2)
                zz0 = z0 + sill + (20.0 if is_door else 40.0)
                zz1 = z0 + sill + oh - (20.0 if is_door else 40.0)
                if zz1 <= zz0:
                    continue
                scene.add(Solid(
                    "door" if is_door else "window",
                    op.get("id", "OP"), op.get("ifc_class",
                                               "IfcDoor" if is_door else "IfcWindow"),
                    C_DOOR if is_door else C_WINDOW,
                    _box_from_base(p1, p2, p3, p4, zz0, zz1),
                    meta={"level": lid, "wall": w.get("id"), "sill_mm": sill,
                          "height_mm": oh, "width_mm": ow}))

        # ----------------------------------------------------- plat lantai --
        slab = float(o.get("slab_mm", 120) or 120)
        for room in rooms:
            if room.get("level", lid) != lid:
                continue
            poly = room.get("polygon") or []
            if len(poly) < 3:
                continue
            fn = str(room.get("function", "") or "")
            color = FLOOR_COLOR_BY_FUNCTION.get(fn, C_FLOOR)
            pts = [(float(p[0]), float(p[1])) for p in poly]
            fthick = 20.0 if float(lv.get("slab_thickness_mm", 0) or 0) > 0 else slab
            scene.add(Solid("floor", room.get("id", "R"), "IfcCovering",
                            color, _prism(pts, z0 - fthick, z0),
                            meta={"level": lid, "room": room.get("id"),
                                  "function": fn, "area_m2": _area_m2(pts)}))
            if o.get("labels"):
                cx, cy = _centroid(pts)
                scene.labels.append({"text": room.get("name") or room.get("id", "R"),
                                     "x": cx, "y": cy, "z": z0 + 100.0,
                                     "kind": "room"})
            if o.get("wall_skin"):
                ceil_h = float((room.get("ceiling") or {}).get("height", lh - 400) or lh - 400)
                for piece in _skin_pieces(pts, room, openings, walls_by_id, ceil_h):
                    fcode = piece["finish"]
                    fname = (finishes.get(fcode) or {}).get("name", "")
                    scene.add(Solid(
                        "wall_skin", f"Skin {room.get('id', 'R')} {fcode}",
                        "IfcCovering", _finish_color(fcode, fname),
                        _box_from_base(*piece["corners"],
                                       z0 + piece["z0"], z0 + piece["z1"]),
                        meta={"level": lid, "room": room.get("id"),
                              "finish": fcode}))

        # ---------------------------------------------------------- pelat ---
        slab_t = float(lv.get("slab_thickness_mm", 0) or 0)
        if slab_t > 0:
            sp_raw = lv.get("slab_polygon") or []
            if len(sp_raw) >= 3:
                outer = [(float(q[0]), float(q[1])) for q in sp_raw]
            else:
                lpts = [(float(q[0]), float(q[1])) for r in rooms
                        if r.get("level", lid) == lid
                        for q in (r.get("polygon") or []) if len(q) >= 2]
                if lpts:
                    xs = [q[0] for q in lpts]; ys = [q[1] for q in lpts]
                    outer = [(min(xs), min(ys)), (max(xs), min(ys)),
                             (max(xs), max(ys)), (min(xs), max(ys))]
                else:
                    outer = []
            if len(outer) >= 3:
                void_raw = lv.get("slab_void") or []
                void = ([(float(q[0]), float(q[1])) for q in void_raw]
                        if len(void_raw) >= 3 else [])
                scene.add(Solid("slab", f"Pelat {lid}", "IfcSlab", C_SLAB,
                                _slab_faces(outer, void, z0 - slab_t, z0),
                                meta={"level": lid, "thickness_mm": slab_t,
                                      "has_void": bool(void)}))

        # ---------------------------------------------------------- plafon --
        if o.get("ceiling"):
            for room in rooms:
                if room.get("level", lid) != lid:
                    continue
                poly = room.get("polygon") or []
                if len(poly) < 3:
                    continue
                ch = float((room.get("ceiling") or {}).get("height", 2800) or 2800)
                pts = [(float(p[0]), float(p[1])) for p in poly]
                scene.add(Solid("ceiling", room.get("id", "R"), "IfcCovering",
                                C_CEIL, _prism(pts, z0 + ch, z0 + ch + 30),
                                meta={"level": lid, "height_mm": ch}))

        # -------------------------------------------------------- furnitur --
        if o.get("furniture"):
            for fur in furniture:
                dims = [float(x) for x in (fur.get("dims") or [0, 0, 0])]
                if len(dims) < 3 or min(dims) <= 0:
                    continue
                w, d, h = dims[0], dims[1], dims[2]
                pos = fur.get("position") or [0, 0]
                cx, cy = float(pos[0]), float(pos[1])
                rot = math.radians(float(fur.get("rotation", 0) or 0))
                ca, sa = math.cos(rot), math.sin(rot)
                corners = []
                for dx, dy in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)):
                    corners.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))
                scene.add(Solid("furniture", fur.get("name", fur.get("id", "F")),
                                fur.get("ifc_class", "IfcFurnishingElement"), C_FURN,
                                _box_from_base(*corners, z0, z0 + h),
                                meta={"level": lid, "type": fur.get("type", ""),
                                      "room": fur.get("room", "")}))

    # ------------------------------------------------------------- atap ------
    if o.get("roof") and walls:
        scene.solids += _roof_solids(walls, rooms, levels, o, scene)

    # ------------------------------------------------------------ tangga -----
    for st in spec.get("stairs") or []:
        try:
            g = compute_stair(st, levels)
        except StairError as exc:
            scene.warnings.append(str(exc))
            continue
        for step in g["steps"]:
            cs = step["corners"]
            scene.add(Solid("stair", f"{g['id']} anak {step['index']}",
                            "IfcStairFlight", C_STAIR,
                            _box_from_base(cs[0], cs[1], cs[2], cs[3],
                                           step["z_base_mm"], step["z_top_mm"]),
                            meta={"level": g["from_level"], "stair": g["id"],
                                  "step": step["index"]}))

    scene.stats = _stats(scene)
    return scene


def _roof_solids(walls: List[Dict], rooms: List[Dict], levels: List[Dict],
                 o: Dict, scene: Scene) -> List[Solid]:
    xs = [float(p[0]) for w in walls for p in (w["a"], w["b"])]
    ys = [float(p[1]) for w in walls for p in (w["a"], w["b"])]
    if not xs:
        return []
    over = float(o.get("roof_overhang_mm", 600) or 0)
    x0, x1 = min(xs) - over, max(xs) + over
    y0, y1 = min(ys) - over, max(ys) + over
    top = max(float(lv.get("elevation", 0) or 0) +
              float(o.get("wall_height_mm") or lv.get("wall_height", 3200) or 3200)
              for lv in levels)
    span_x, span_y = x1 - x0, y1 - y0
    rise = math.tan(math.radians(float(o.get("roof_slope_deg", 30) or 30)))
    out: List[Solid] = []
    if span_x >= span_y:                       # ridge sejajar sumbu Y
        zr = top + (span_y / 2) * rise
        ridge_a, ridge_b = (x0 + span_x / 2, y0, zr), (x0 + span_x / 2, y1, zr)
        faces = [
            [(x0, y0, top), (x0, y1, top), ridge_b, ridge_a],
            [(x1, y1, top), (x1, y0, top), ridge_a, ridge_b],
            [(x0, y0, top), ridge_a, (x1, y0, top)],
            [(x1, y1, top), ridge_b, (x0, y1, top)],
        ]
    else:                                      # ridge sejajar sumbu X
        zr = top + (span_x / 2) * rise
        ridge_a, ridge_b = (x0, y0 + span_y / 2, zr), (x1, y0 + span_y / 2, zr)
        faces = [
            [(x0, y0, top), ridge_a, (x1, y0, top)],
            [(x1, y1, top), ridge_b, (x0, y1, top)],
            [(x0, y1, top), (x0, y0, top), ridge_a, ridge_b],
            [(x1, y0, top), (x1, y1, top), ridge_b, ridge_a],
        ]
    out.append(Solid("roof", "Atap", "IfcRoof", C_ROOF, faces,
                     meta={"eave_mm": top, "ridge_mm": zr,
                           "slope_deg": o.get("roof_slope_deg", 30)}))
    scene.stats["roof_ridge_mm"] = zr
    return out


def _area_m2(poly: Sequence[Point2]) -> float:
    s = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0 * 1e-6


def _centroid(poly: Sequence[Point2]) -> Point2:
    """Centroid poligon — memakai luas bertanda supaya poligon arah jam tetap benar."""
    a2 = cx = cy = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        cr = x1 * y2 - x2 * y1
        a2 += cr
        cx += (x1 + x2) * cr
        cy += (y1 + y2) * cr
    if abs(a2) < 1e-9:
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        return (sum(xs) / n, sum(ys) / n)
    return (cx / (3 * a2), cy / (3 * a2))


def _stats(scene: Scene) -> Dict[str, float]:
    byk = scene.by_kind()
    lo, hi = scene.bounds()
    walls = [s for s in scene.solids if s.kind == "wall"]
    floors = [s for s in scene.solids if s.kind == "floor"]
    return {
        "solids": len(scene.solids),
        "walls": byk.get("wall", 0),
        "floors": byk.get("floor", 0),
        "ceilings": byk.get("ceiling", 0),
        "doors": byk.get("door", 0),
        "windows": byk.get("window", 0),
        "furniture": byk.get("furniture", 0),
        "stairs": byk.get("stair", 0),
        "wall_skins": byk.get("wall_skin", 0),
        "slabs": byk.get("slab", 0),
        "roofs": byk.get("roof", 0),
        "faces": sum(len(s.faces) for s in scene.solids),
        "vertices": sum(len(f) for s in scene.solids for f in s.faces),
        "floor_area_m2": round(sum(s.meta.get("area_m2", 0.0) for s in floors), 2),
        "wall_length_m": round(sum(s.meta.get("length_mm", 0.0) for s in walls) * MM, 1),
        "extent_x_m": round((hi[0] - lo[0]) * MM, 2),
        "extent_y_m": round((hi[1] - lo[1]) * MM, 2),
        "height_m": round((hi[2] - lo[2]) * MM, 2),
    }


# ============================================================== writers =====
def _hex(c: Tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % c


def write_obj(scene: Scene, path: str) -> str:
    """OBJ + MTL (warna per kategori) — cadangan universal."""
    base = os.path.splitext(path)[0]
    mtl_path = base + ".mtl"
    colors: Dict[str, Tuple[int, int, int]] = {}
    lines = ["# AutoGen 3D - denah ke model", f"# {scene.name}", "mtllib " +
             os.path.basename(mtl_path)]
    vcount = 0
    for s in scene.solids:
        mat = f"M_{s.kind}"
        colors[mat] = s.color
        lines.append(f"g {s.kind}_{_safe(s.name)}")
        lines.append(f"usemtl {mat}")
        for face in s.faces:
            for p in face:
                lines.append(f"v {p[0] * MM:.5f} {p[1] * MM:.5f} {p[2] * MM:.5f}")
            idx = [vcount + i + 1 for i in range(len(face))]
            vcount += len(face)
            lines.append("f " + " ".join(str(i) for i in idx))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(mtl_path, "w", encoding="utf-8") as fh:
        fh.write("# AutoGen material\n")
        for name, c in colors.items():
            fh.write(f"newmtl {name}\nKd {c[0]/255:.3f} {c[1]/255:.3f} {c[2]/255:.3f}\n"
                     f"Ka 0.2 0.2 0.2\n")
    return path


def write_dae(scene: Scene, path: str) -> str:
    """COLLADA 1.4.1 — File → Import di SketchUp (tanpa ekstensi)."""
    effect_ids, mats = {}, []
    for i, s in enumerate(scene.solids):
        key = (s.kind, s.color)
        if key in effect_ids:
            continue
        eid = f"eff{i}"
        mid = f"mat{i}"
        effect_ids[key] = (eid, mid)
        r, g, b = [c / 255.0 for c in s.color]
        alpha = "0.55" if s.kind == "window" else "1"
        mats.append((eid, mid, r, g, b, alpha))

    geos, nodes = [], []
    for i, s in enumerate(scene.solids):
        eid, mid = effect_ids[(s.kind, s.color)]
        pos: List[Point3] = []
        tris: List[Tuple[int, int, int]] = []
        for face in s.faces:
            base = len(pos)
            pos.extend(face)
            for k in range(1, len(face) - 1):        # fan triangulation
                tris.append((base, base + k, base + k + 1))
        if not tris:
            continue
        arr = " ".join(f"{p[0]*MM:.5f} {p[2]*MM:.5f} {-p[1]*MM:.5f}" for p in pos)
        pidx = " ".join(str(i) for t in tris for i in t)
        geos.append(f'''    <geometry id="geom{i}" name="{_xml(s.name)}">
      <mesh>
        <source id="geom{i}-pos">
          <float_array id="geom{i}-pos-arr" count="{len(pos) * 3}">{arr}</float_array>
          <technique_common><accessor source="#geom{i}-pos-arr" count="{len(pos)}" stride="3">
            <param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/>
          </accessor></technique_common>
        </source>
        <vertices id="geom{i}-vtx"><input semantic="POSITION" source="#geom{i}-pos"/></vertices>
        <triangles count="{len(tris)}">
          <input semantic="VERTEX" source="#geom{i}-vtx" offset="0"/>
          <p>{pidx}</p>
        </triangles>
      </mesh>
    </geometry>''')
        nodes.append(f'''      <node id="node{i}" name="{_xml(s.kind)}-{_xml(s.name)}" type="NODE">
        <instance_geometry url="#geom{i}">
          <bind_material><technique_common>
            <instance_material symbol="mat0" target="#{mid}">
              <bind_vertex_input semantic="UVSET0" input_semantic="TEXCOORD" input_set="0"/>
            </instance_material>
          </technique_common></bind_material>
        </instance_geometry>
      </node>''')

    eff_xml = "\n".join(
        f'''    <effect id="{eid}"><profile_COMMON><technique sid="common">
      <lambert><diffuse><color>{r:.4f} {g:.4f} {b:.4f} {a}</color></diffuse></lambert>
    </technique></profile_COMMON></effect>''' for eid, mid, r, g, b, a in mats)
    mat_xml = "\n".join(
        f'''    <material id="{mid}" name="{mid}"><instance_effect url="#{eid}"/></material>'''
        for eid, mid, r, g, b, a in mats)

    xml = f'''<?xml version="1.0" encoding="utf-8"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">
  <asset>
    <contributor><authoring_tool>AutoGen RAB</authoring_tool></contributor>
    <created>2026-01-01T00:00:00</created>
    <unit name="meter" meter="1"/>
    <up_axis>Z_UP</up_axis>
  </asset>
  <library_effects>
{eff_xml}
  </library_effects>
  <library_materials>
{mat_xml}
  </library_materials>
  <library_geometries>
{chr(10).join(geos)}
  </library_geometries>
  <library_visual_scenes>
    <visual_scene id="scene" name="{_xml(scene.name)}">
{chr(10).join(nodes)}
    </visual_scene>
  </library_visual_scenes>
  <scene><instance_visual_scene url="#scene"/></scene>
</COLLADA>
'''
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(xml)
    return path


def _xml(t: str) -> str:
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def _safe(t: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in str(t))[:40] or "obj"


def write_svg_iso(scene: Scene, path: str, width: int = 1100, height: int = 760,
                  hide: Iterable[str] = ("ceiling", "roof")) -> str:
    """Pratinjau isometrik (tanpa library) — dipakai dashboard."""
    hide = set(hide)
    solids = [s for s in scene.solids if s.kind not in hide]
    if not solids:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="120">'
                     '<text x="12" y="60" fill="#888">Tidak ada geometri</text></svg>')
        return path

    cos30, sin30 = math.cos(math.radians(30)), math.sin(math.radians(30))

    def proj(p: Point3) -> Tuple[float, float]:
        """Isometrik: kanan = (x-y)·cos30, naik = z - (x+y)·sin30."""
        x, y, z = p[0] * MM, p[1] * MM, p[2] * MM
        return ((x - y) * cos30, z - (x + y) * sin30)

    pts = []
    for s in solids:
        for f in s.faces:
            for p in f:
                pts.append(proj(p))
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    margin = 34
    scale = min((width - 2 * margin) / max(1e-6, maxx - minx),
                (height - 2 * margin) / max(1e-6, maxy - miny))

    def xy(p: Point3) -> Tuple[float, float]:
        px, py = proj(p)
        return (margin + (px - minx) * scale, height - margin - (py - miny) * scale)

    items = []
    for s in solids:
        for f in s.faces:
            d = sum(p[0] + p[1] + p[2] for p in f) / len(f)
            items.append((d, s, f))
    items.sort(key=lambda t: t[0])              # belakang -> depan

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" font-family="Segoe UI,Arial,sans-serif">',
           f'<rect width="{width}" height="{height}" fill="#0b1020"/>']
    # garis tanah
    for d, s, f in items:
        coords = " ".join(f"{xy(p)[0]:.1f},{xy(p)[1]:.1f}" for p in f)
        shade = 0.72 + 0.28 * min(1.0, max(0.0, 1 - (d - min(p[0]+p[1]+p[2] for p in f)) / 9000))
        c = tuple(int(min(255, ch * shade)) for ch in s.color)
        stroke = "rgba(0,0,0,.35)"
        op = "0.75" if s.kind == "window" else "1"
        out.append(f'<polygon points="{coords}" fill="{_hex(c)}" fill-opacity="{op}" '
                   f'stroke="{stroke}" stroke-width="0.6"/>')
    for lab in scene.labels:
        if not lab.get("text"):
            continue
        lx, ly = xy((lab["x"], lab["y"], lab["z"]))
        out.append(f'<text x="{lx:.1f}" y="{ly:.1f}" fill="#0b1220" font-size="15" '
                   f'font-weight="700" text-anchor="middle" '
                   f'paint-order="stroke" stroke="#ffffff" stroke-width="4" '
                   f'stroke-linejoin="round">{_xml(lab["text"])}</text>')
    lo, hi = scene.bounds()
    out.append(f'<text x="14" y="22" fill="#8fa4c8" font-size="14">Isometrik · '
               f'{hi[0]-lo[0]:.0f}×{hi[1]-lo[1]:.0f}×{hi[2]-lo[2]:.0f} mm · '
               f'{len(solids)} solid (plafon/atap disembunyikan)</text>')
    out.append("</svg>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))
    return path


def write_ruby(scene: Scene, path: str, spec_meta: Optional[Dict] = None) -> str:
    """Skrip Ruby native SketchUp: jalankan lewat Ruby Console."""
    data = {
        "name": scene.name,
        "meta": spec_meta or {},
        "levels": scene.levels,
        "labels": scene.labels,
        "lines": scene.lines,
        "solids": [{
            "kind": s.kind, "name": s.name, "ifc": s.ifc, "color": list(s.color),
            "faces": [[list(p) for p in f] for f in s.faces], "meta": s.meta,
        } for s in scene.solids],
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    ruby = _RUBY_TEMPLATE.replace("__PAYLOAD__", payload)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(ruby)
    return path


_RUBY_TEMPLATE = r'''# encoding: utf-8
#-----------------------------------------------------------------------------
# MODEL 3D OTOMATIS DARI DENAH  —  dibuat oleh AutoGen RAB
#
# Cara pakai (SketchUp 2017+ / 2022):
#   1. Buka SketchUp, model baru (meter).
#   2. Window > Ruby Console.
#   3. Ketik:  load 'PATH_FILE_INI.rb'
#      (pakai garis miring "/" walau di Windows, mis.
#       load 'C:/Users/nama/Downloads/denah-3d.rb')
#   4. Model terbangun: dinding (dinding sudah berlubang pintu/jendela),
#      plat lantai per ruang, pintu/jendela, furnitur, label ruang, layer,
#      material, dan 3 scene kamera.
#
# Tidak butuh ekstensi, tidak butuh internet. Semua angka dalam mm.
#-----------------------------------------------------------------------------
require 'json'

module AutoGenDenah3D
  DATA = JSON.parse(<<~'JSON_PAYLOAD')
__PAYLOAD__
  JSON_PAYLOAD

  LAYER_BY_KIND = {
    'wall' => 'AUTOGEN-DINDING', 'floor' => 'AUTOGEN-LANTAI',
    'ceiling' => 'AUTOGEN-PLAPON', 'door' => 'AUTOGEN-PINTU',
    'window' => 'AUTOGEN-JENDELA', 'furniture' => 'AUTOGEN-FURNITUR',
    'roof' => 'AUTOGEN-ATAP',
    'footing' => 'AUTOGEN-PONDASI', 'pile' => 'AUTOGEN-PONDASI',
    'sloof' => 'AUTOGEN-SLOOF', 'column' => 'AUTOGEN-KOLOM',
    'beam' => 'AUTOGEN-BALOK', 'slab' => 'AUTOGEN-PLAT',
    'lampu' => 'MEP-ELEKTRIKAL-TITIK', 'saklar' => 'MEP-ELEKTRIKAL-TITIK',
    'stop_kontak' => 'MEP-ELEKTRIKAL-TITIK', 'panel' => 'MEP-ELEKTRIKAL-TITIK',
    'tandon' => 'MEP-PLUMBING-ALAT', 'tandon_kaki' => 'MEP-PLUMBING-ALAT',
    'septic' => 'MEP-PLUMBING-ALAT', 'resapan' => 'MEP-PLUMBING-ALAT',
    'support' => 'MEP-PIPING-SUPPORT', 'valve' => 'MEP-PIPING-VALVE'
  }.freeze

  LAYER_BY_LINE = {
    'rebar' => 'AUTOGEN-PEMBESIAN',
    'conduit' => 'MEP-ELEKTRIKAL-JALUR',
    'pipe' => 'MEP-PLUMBING-PIPA',
    'process' => 'MEP-PIPING-LINE',
    'rack' => 'MEP-PIPING-RACK'
  }.freeze

  COLOR_BY_LINE = {
    'rebar' => [219, 84, 62], 'conduit' => [232, 176, 62],
    'pipe' => [58, 146, 214], 'process' => [78, 172, 140],
    'rack' => [150, 158, 168]
  }.freeze

  module_function

  def pt(v)
    Geom::Point3d.new(v[0].mm, v[1].mm, v[2].mm)
  end

  def material(model, kind, color)
    name = "AUTOGEN-#{kind.upcase}"
    mat = model.materials[name]
    unless mat
      mat = model.materials.add(name)
      mat.color = Sketchup::Color.new(color[0], color[1], color[2])
      mat.alpha = 0.55 if kind == 'window'
    end
    mat
  end

  def layer(model, kind)
    name = LAYER_BY_KIND[kind] || "AUTOGEN-#{kind.upcase}"
    model.layers[name] || model.layers.add(name)
  end

  def build(model = Sketchup.active_model)
    solids = DATA['solids']
    raise 'DATA kosong: tidak ada geometri untuk dibangun.' if solids.empty?

    model.start_operation('AutoGen: denah -> 3D', true)
    begin
      root = model.entities.add_group
      root.name = "AUTOGEN-#{DATA['name']}"
      built = Hash.new(0)
      skipped = 0

      solids.each do |s|
        lay = layer(model, s['kind'])
        mat = material(model, s['kind'], s['color'])
        grp = root.entities.add_group
        grp.name = "#{s['kind'].upcase}-#{s['name']}"
        grp.layer = lay
        nface = 0
        s['faces'].each do |face|
          next if face.length < 3
          f = grp.entities.add_face(face.map { |v| pt(v) })
          next if f.nil?
          f.layer = lay if f.respond_to?(:layer=)
          f.material = mat if f.respond_to?(:material=)
          nface += 1
        end
        skipped += 1 if nface.zero?
        if grp.respond_to?(:set_attribute)
          grp.set_attribute('AutoGen', 'kind', s['kind'])
          grp.set_attribute('AutoGen', 'ifc', s['ifc'])
        end
        built[s['kind']] += 1
      end

      add_lines(root, model, built) if DATA['lines'] && !DATA['lines'].empty?
      add_labels(root) if DATA['labels'] && !DATA['labels'].empty?
      add_scenes(model)
      model.commit_operation
      summary = built.map { |k, v| "#{k}:#{v}" }.join(', ')
      puts "[AutoGen] model selesai — #{summary} (grup #{solids.size}, gagal #{skipped})"
      puts "[AutoGen] label ruang: #{DATA['labels'].size}, scene: 3"
      puts "[AutoGen] garis jaringan: #{DATA['lines'] ? DATA['lines'].size : 0}"
      true
    rescue StandardError => e
      model.abort_operation
      puts "[AutoGen] GAGAL: #{e.message}"
      raise e
    end
  end

  # Pembesian & jaringan MEP digambar sebagai EDGE (garis), bukan face:
  # ringan, tidak menutupi model, dan tetap bisa diukur di SketchUp.
  def add_lines(root, model, built)
    DATA['lines'].each_with_index do |ln, idx|
      kind = ln['kind'].to_s
      lay = model.layers[LAYER_BY_LINE[kind] || "AUTOGEN-#{kind.upcase}"] ||
            model.layers.add(LAYER_BY_LINE[kind] || "AUTOGEN-#{kind.upcase}")
      next unless root.entities.respond_to?(:add_edges)
      grp = root.entities.add_group
      grp.name = "#{kind.upcase}-#{idx + 1}"
      grp.layer = lay
      pts = ln['pts'].map { |v| pt(v) }
      pts.each_cons(2) do |a, b|
        next if a == b
        e = grp.entities.add_edges(a, b)
        e.layer = lay if e && e.respond_to?(:layer=)
      end
      built["#{kind}_line"] += 1 if built
    end
  rescue StandardError => e
    puts "[AutoGen] garis dilewati: #{e.message}"
  end

  def add_labels(root)
    return unless root.entities.respond_to?(:add_text)
    DATA['labels'].each do |l|
      root.entities.add_text(l['text'].to_s, pt([l['x'], l['y'], l['z']]))
    end
  end

  def add_scenes(model)
    return unless model.respond_to?(:pages) && model.pages.respond_to?(:add)
    lo, hi = bounds
    center = Geom::Point3d.new(((lo[0] + hi[0]) / 2).mm, ((lo[1] + hi[1]) / 2).mm,
                               ((lo[2] + hi[2]) / 2).mm)
    span = [hi[0] - lo[0], hi[1] - lo[1]].max.mm
    views = {
      'AutoGen - Isometrik' => Geom::Point3d.new(center.x + span, center.y + span, center.z + span),
      'AutoGen - Tampak Depan' => Geom::Point3d.new(center.x, center.y - span * 1.6, center.z + span * 0.3),
      'AutoGen - Denah (atas)' => Geom::Point3d.new(center.x, center.y, center.z + span * 2)
    }
    views.each do |name, eye|
      page = model.pages.add(name)
      next unless page
      begin
        page.camera = Sketchup::Camera.new(eye, center, Geom::Vector3d.new(0, 0, 1))
      rescue StandardError
        nil
      end
    end
  rescue StandardError
    nil
  end

  def bounds
    xs = []; ys = []; zs = []
    DATA['solids'].each do |s|
      s['faces'].each do |f|
        f.each { |v| xs << v[0]; ys << v[1]; zs << v[2] }
      end
    end
    return [[0, 0, 0], [1, 1, 1]] if xs.empty?
    [[xs.min, ys.min, zs.min], [xs.max, ys.max, zs.max]]
  end
end

AutoGenDenah3D.build
'''

# ============================================================== facade ======
def export_all(spec: Dict, out_dir: str, base: str = "denah-3d",
               opts: Optional[Dict] = None, meta: Optional[Dict] = None) -> Dict:
    """Bangun scene lalu tulis semua format. Mengembalikan ringkasan + path."""
    os.makedirs(out_dir, exist_ok=True)
    scene = build_scene(spec, opts)
    files = {
        "ruby": write_ruby(scene, os.path.join(out_dir, f"{base}.rb"),
                           meta or spec.get("meta", {})),
        "dae": write_dae(scene, os.path.join(out_dir, f"{base}.dae")),
        "obj": write_obj(scene, os.path.join(out_dir, f"{base}.obj")),
        "svg": write_svg_iso(scene, os.path.join(out_dir, f"{base}-pratinjau.svg")),
        "json": os.path.join(out_dir, f"{base}-scene.json"),
    }
    with open(files["json"], "w", encoding="utf-8") as fh:
        json.dump({"name": scene.name, "stats": scene.stats,
                   "levels": scene.levels, "warnings": scene.warnings,
                   "labels": scene.labels,
                   "solids": [{"kind": s.kind, "name": s.name, "ifc": s.ifc,
                               "faces": len(s.faces), "meta": s.meta}
                              for s in scene.solids]}, fh, ensure_ascii=False, indent=2)
    return {"scene": scene, "files": files, "stats": scene.stats,
            "warnings": scene.warnings, "levels": scene.levels}

"""
autogen.core.struktur3d
-----------------------
Dari denah (dinding + ruang) menjadi **geometri struktur yang bisa dilihat**:
pondasi footplat, sloof, kolom, ring balok, dan gambar pembesian (tulangan
utama + sengkang).

Kenapa modul terpisah dari `scene3d`:
  * `scene3d` mengurus arsitektur (dinding, pintu, jendela, lantai, atap).
  * modul ini mengurus bagian yang **tidak terlihat dari atas** tetapi paling
    sering ditanyakan klien: di bawah lantai ada apa, besinya berapa, kolomnya
    di mana. Geometri di sini dipakai untuk viewer 3D dan untuk skrip SketchUp.

Prinsip jujur (sama dengan modul struktur RAB):
  * Dimensi & tulangan **bawaan** di sini adalah nilai lazim rumah 1 lantai
    (footplat 1000×1000×250, sloof 200×350, kolom 200×200, ring balok 150×250).
    Kalau proyek punya `spec` struktur sendiri, nilai spec yang dipakai.
  * Posisi kolom diturunkan dari denah (titik pertemuan dinding + jarak maksimum
    3,5 m), bukan hasil desain struktur. Tidak ada analisis momen/geser.
  * Tulangan digambar sebagai **garis batang** (bukan solid), dengan jumlah dan
    spasi sesuai spec; shim stirrup dikurangi kerapatannya agar model ringan.

Satuan: **milimeter**, Z ke atas, lantai jadi acuan z = 0.
"""

from __future__ import annotations

import math
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

Point2 = Tuple[float, float]
Point3 = Tuple[float, float, float]

MM = 1000.0          # mm per meter (untuk konversi teks RAB)

# --------------------------------------------------------------- warna ------
C_FOOTING = (120, 126, 138)
C_SLOOF = (146, 150, 158)
C_COLUMN = (166, 170, 178)
C_BEAM = (182, 186, 194)
C_REBAR_MAIN = (219, 84, 62)
C_REBAR_STIRRUP = (243, 156, 66)
C_PILE = (110, 116, 126)

# ------------------------------------------------------- dimensi bawaan -----
DEFAULT_MEMBERS = {
    "footing": {"id": "P1", "name": "Footplat beton", "b": 1000, "l": 1000,
                "t": 250, "rebar_dia": 13, "rebar_spacing": 150, "cover": 50},
    "sloof": {"id": "S1", "name": "Sloof beton", "b": 200, "h": 350,
              "n_bottom": 4, "dia_bottom": 13, "n_top": 2, "dia_top": 10,
              "stirrup_dia": 8, "stirrup_spacing": 150, "cover": 40},
    "column": {"id": "K1", "name": "Kolom praktis", "b": 200, "h": 200,
               "n_main": 4, "dia_main": 13, "stirrup_dia": 8,
               "stirrup_spacing": 200, "cover": 30},
    "beam": {"id": "B1", "name": "Ring balok", "b": 150, "h": 250,
             "n_bottom": 3, "dia_bottom": 10, "n_top": 2, "dia_top": 10,
             "stirrup_dia": 8, "stirrup_spacing": 200, "cover": 30},
}

MAX_NODE_SPACING_MM = 3500.0     # jarak maksimum antar kolom
TOL_MM = 120.0                   # toleransi penggabungan titik


# =========================================================== node kolom =====
def _seg_point_dist(p: Point2, a: Point2, b: Point2) -> float:
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 0:
        return math.hypot(p[0] - ax, p[1] - ay)
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def _push(nodes: List[List[float]], p: Point2, tol: float = TOL_MM) -> int:
    """Tambahkan titik kalau belum ada (dalam radius toleransi)."""
    for i, q in enumerate(nodes):
        if abs(q[0] - p[0]) <= tol and abs(q[1] - p[1]) <= tol:
            return i
    nodes.append([round(float(p[0]), 1), round(float(p[1]), 1)])
    return len(nodes) - 1


def column_nodes(walls: Sequence[Dict], max_spacing: float = MAX_NODE_SPACING_MM,
                 tol: float = TOL_MM, with_flags: bool = False):
    """Tentukan titik kolom: ujung dinding, persilangan dinding, dan titik antara.

    `with_flags=True` mengembalikan list dict {x, y, main}. `main=True` berarti
    titik struktur utama (sudut/persilangan) — di situlah footplat dipasang;
    titik antara cukup kolom praktis.
    """
    nodes: List[List[float]] = []
    main: List[bool] = []

    def push(p, is_main=False):
        idx = _push(nodes, p, tol)
        while len(main) <= idx:
            main.append(False)
        main[idx] = main[idx] or is_main
        return idx

    for w in walls:
        push((float(w["a"][0]), float(w["a"][1])), True)
        push((float(w["b"][0]), float(w["b"][1])), True)

    # ujung dinding yang menempel di tengah dinding lain -> titik kolom
    segs = [((float(w["a"][0]), float(w["a"][1])), (float(w["b"][0]), float(w["b"][1])))
            for w in walls]
    for (p, q) in segs:
        for (r, s) in segs:
            if (p, q) == (r, s):
                continue
            if _seg_point_dist(p, r, s) <= tol:
                push(p, True)
            if _seg_point_dist(q, r, s) <= tol:
                push(q, True)

    # dinding panjang: tambah kolom antara supaya jarak wajar
    for w in walls:
        a = (float(w["a"][0]), float(w["a"][1]))
        b = (float(w["b"][0]), float(w["b"][1]))
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L <= max_spacing:
            continue
        n = int(math.ceil(L / max_spacing))
        for i in range(1, n):
            t = i / n
            push((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), False)
    if with_flags:
        return [{"x": n[0], "y": n[1], "main": bool(main[i])}
                for i, n in enumerate(nodes)]
    return nodes


def _nearest_node(nodes: Sequence[Sequence[float]], p: Point2) -> Optional[int]:
    best, idx = None, None
    for i, q in enumerate(nodes):
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        if best is None or d < best:
            best, idx = d, i
    return idx


# ======================================================== spec dari denah ===
def default_struktur_spec(plan: Dict, *, floor_area_m2: Optional[float] = None) -> Dict:
    """Buat spec struktur (untuk modul RAB) dari denah — nilai lazim rumah 1 lantai."""
    walls = plan.get("walls") or []
    node_info = column_nodes(walls, with_flags=True)
    nodes = node_info
    n_footing = len([n for n in node_info if n["main"]]) or len(node_info)
    segs = []
    for w in walls:
        a = (float(w["a"][0]), float(w["a"][1]))
        b = (float(w["b"][0]), float(w["b"][1]))
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L > 200:
            segs.append(L)
    n_seg = max(1, len(segs))
    len_avg = round(sum(segs) / n_seg) if segs else 6000
    wall_h = 3200
    for lv in plan.get("levels") or []:
        if lv.get("wall_height"):
            wall_h = float(lv["wall_height"])
            break
    if floor_area_m2 is None:
        floor_area_m2 = round(sum(float(r.get("area_m2") or 0)
                                  for r in plan.get("rooms") or []), 2) or 1.0
    meta_name = (plan.get("meta") or {}).get("name", "Struktur dari denah")
    return {
        "meta": {"kind": "struktur", "spec_version": "1.0", "id": "STR-AUTO",
                 "name": f"Struktur — {meta_name}", "client": (plan.get("meta") or {}).get("client", "-"),
                 "location": (plan.get("meta") or {}).get("location", "-"),
                 "discipline": "Struktur Beton Bertulang", "unit": "mm",
                 "currency": "IDR", "date": "",
                 "rate_file": "spec/rates/ahsp-struktur.json",
                 "note": "Dibuat otomatis dari denah (dimensi lazim rumah 1 lantai). "
                         "Ganti dengan hasil desain struktur bila ada."},
        "floor_area_m2": round(float(floor_area_m2), 2),
        "defaults": {"grade": "K-250", "cover": 40, "stock_length_m": 12,
                     "concrete_waste_pct": 3},
        "members": [
            {"id": "P1", "name": "Footplat", "type": "pondasi", "level": "Pondasi",
             "section": {"b": 1000, "l": 1000}, "thickness": 250,
             "count": n_footing, "grade": "K-250", "cover": 50,
             "rebar": {"dia": 13, "spacing": 150}, "layers": 1},
            {"id": "S1", "name": "Sloof", "type": "sloof", "level": "Pondasi",
             "section": {"b": 200, "h": 350}, "length": len_avg, "count": n_seg,
             "grade": "K-250", "cover": 40,
             "bottom_rebar": {"n": 4, "dia": 13}, "top_rebar": {"n": 2, "dia": 10},
             "stirrup": {"dia": 8, "spacing": 150}},
            {"id": "K1", "name": "Kolom praktis", "type": "kolom", "level": "L1",
             "section": {"b": 200, "h": 200}, "length": int(wall_h), "count": len(nodes),
             "grade": "K-250", "cover": 30,
             "main_rebar": {"n": 4, "dia": 13}, "stirrup": {"dia": 8, "spacing": 200}},
            {"id": "B1", "name": "Ring balok", "type": "balok", "level": "L1",
             "section": {"b": 150, "h": 250}, "length": len_avg, "count": n_seg,
             "grade": "K-250", "cover": 30,
             "bottom_rebar": {"n": 3, "dia": 10}, "top_rebar": {"n": 2, "dia": 10},
             "stirrup": {"dia": 8, "spacing": 200}},
        ],
    }


def members_from_spec(spec: Optional[Dict]) -> Dict[str, Dict]:
    """Ambil dimensi/tulangan dari spec struktur (kalau ada) untuk gambar 3D."""
    out = {k: dict(v) for k, v in DEFAULT_MEMBERS.items()}
    if not spec:
        return out
    for m in spec.get("members") or []:
        typ = str(m.get("type", "")).lower()
        sec = m.get("section") or {}
        if typ in ("pondasi", "footing", "footplat"):
            out["footing"].update({
                "id": m.get("id", "P1"), "name": m.get("name", "Footplat"),
                "b": float(sec.get("b", 1000)), "l": float(sec.get("l", 1000)),
                "t": float(m.get("thickness", 250)),
                "rebar_dia": float((m.get("rebar") or {}).get("dia", 13)),
                "rebar_spacing": float((m.get("rebar") or {}).get("spacing", 150)),
                "cover": float(m.get("cover", 50))})
        elif typ == "sloof":
            out["sloof"].update({
                "id": m.get("id", "S1"), "name": m.get("name", "Sloof"),
                "b": float(sec.get("b", 200)), "h": float(sec.get("h", 350)),
                "n_bottom": int((m.get("bottom_rebar") or {}).get("n", 4)),
                "dia_bottom": float((m.get("bottom_rebar") or {}).get("dia", 13)),
                "n_top": int((m.get("top_rebar") or {}).get("n", 2)),
                "dia_top": float((m.get("top_rebar") or {}).get("dia", 10)),
                "stirrup_dia": float((m.get("stirrup") or {}).get("dia", 8)),
                "stirrup_spacing": float((m.get("stirrup") or {}).get("spacing", 150)),
                "cover": float(m.get("cover", 40))})
        elif typ in ("kolom", "column"):
            out["column"].update({
                "id": m.get("id", "K1"), "name": m.get("name", "Kolom"),
                "b": float(sec.get("b", 200)), "h": float(sec.get("h", 200)),
                "n_main": int((m.get("main_rebar") or {}).get("n", 4)),
                "dia_main": float((m.get("main_rebar") or {}).get("dia", 13)),
                "stirrup_dia": float((m.get("stirrup") or {}).get("dia", 8)),
                "stirrup_spacing": float((m.get("stirrup") or {}).get("spacing", 200)),
                "cover": float(m.get("cover", 30))})
        elif typ in ("balok", "beam"):
            out["beam"].update({
                "id": m.get("id", "B1"), "name": m.get("name", "Balok"),
                "b": float(sec.get("b", 150)), "h": float(sec.get("h", 250)),
                "n_bottom": int((m.get("bottom_rebar") or {}).get("n", 3)),
                "dia_bottom": float((m.get("bottom_rebar") or {}).get("dia", 10)),
                "n_top": int((m.get("top_rebar") or {}).get("n", 2)),
                "dia_top": float((m.get("top_rebar") or {}).get("dia", 10)),
                "stirrup_dia": float((m.get("stirrup") or {}).get("dia", 8)),
                "stirrup_spacing": float((m.get("stirrup") or {}).get("spacing", 200)),
                "cover": float(m.get("cover", 30))})
    return out


# ============================================================ geometri ======
def _strip(a: Point2, b: Point2, width: float, z0: float, z1: float) -> List[List[Point3]]:
    """Balok memanjang a→b dengan lebar `width` (mm), dari z0 ke z1."""
    ax, ay = a
    bx, by = b
    L = math.hypot(bx - ax, by - ay)
    if L < 1e-6:
        return []
    nx, ny = -(by - ay) / L * width / 2, (bx - ax) / L * width / 2
    p1 = (ax + nx, ay + ny)
    p2 = (bx + nx, by + ny)
    p3 = (bx - nx, by - ny)
    p4 = (ax - nx, ay - ny)
    base = [[p1[0], p1[1], z0], [p2[0], p2[1], z0], [p3[0], p3[1], z0], [p4[0], p4[1], z0]]
    top = [[p[0], p[1], z1] for p in base]
    return [base[::-1], top,
            [base[0], base[1], top[1], top[0]],
            [base[1], base[2], top[2], top[1]],
            [base[2], base[3], top[3], top[2]],
            [base[3], base[0], top[0], top[3]]]


def _pad(cx: float, cy: float, bx: float, by: float, z0: float, z1: float) -> List[List[Point3]]:
    hx, hy = bx / 2, by / 2
    return _strip((cx - hx, cy), (cx + hx, cy), hy * 2, z0, z1)


def _rebar_box(p1: Point3, p2: Point3, dia: float) -> List[List[Point3]]:
    """Batang besi sebagai balok kecil memanjang p1→p2 (tampak seperti garis tebal)."""
    dx, dy, dz = p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
    r = max(dia, 18.0) / 2
    # arah tegak lurus sederhana: pakai sumbu global yang tidak sejajar
    ux, uy, uz = dx / L, dy / L, dz / L
    if abs(uz) > 0.9:
        vx, vy, vz = 1.0, 0.0, 0.0
    else:
        vx, vy, vz = -uy, ux, 0.0
    n = math.sqrt(vx * vx + vy * vy + vz * vz) or 1.0
    vx, vy, vz = vx / n * r, vy / n * r, vz / n * r
    wx, wy, wz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    a = [[p1[0] + sx * vx + sy * wx, p1[1] + sx * vy + sy * wy, p1[2] + sx * vz + sy * wz]
         for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    b = [[p2[0] + sx * vx + sy * wx, p2[1] + sx * vy + sy * wy, p2[2] + sx * vz + sy * wz]
         for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return [a[::-1], b,
            [a[0], a[1], b[1], b[0]], [a[1], a[2], b[2], b[1]],
            [a[2], a[3], b[3], b[2]], [a[3], a[0], b[0], b[3]]]


def _station_positions(z0: float, z1: float, spacing: float, max_n: int = 26) -> List[float]:
    h = max(z1 - z0, 1.0)
    n = max(2, min(max_n, int(h / max(spacing, 50.0)) + 1))
    return [z0 + h * i / (n - 1) for i in range(n)]


def build_structure(plan: Dict, struktur_spec: Optional[Dict] = None, *,
                    slab_bottom: float = -120.0,
                    footing_embed: float = 1500.0,
                    max_node_spacing: float = MAX_NODE_SPACING_MM,
                    rebar: bool = True) -> Dict:
    """Bangun geometri struktur + pembesian dari denah.

    Mengembalikan dict: `solids` (benda beton), `lines` (batang besi),
    `counts` (rekap untuk panel UI), `notes`.
    """
    walls = [w for w in (plan.get("walls") or []) if w.get("a") and w.get("b")]
    node_info = column_nodes(walls, max_spacing=max_node_spacing, with_flags=True)
    nodes = [[n["x"], n["y"]] for n in node_info]
    main_nodes = [[n["x"], n["y"]] for n in node_info if n["main"]] or nodes
    mem = members_from_spec(struktur_spec)
    wall_h = 3200.0
    for lv in plan.get("levels") or []:
        if lv.get("wall_height"):
            wall_h = float(lv["wall_height"])
            break

    solids: List[Dict] = []
    lines: List[Dict] = []
    notes: List[str] = []

    f = mem["footing"]
    s = mem["sloof"]
    c = mem["column"]
    b = mem["beam"]

    # ---- footplat + besi bawah dua arah
    fz1 = slab_bottom - 50.0                    # 50 mm di bawah plat lantai
    fz0 = fz1 - f["t"]
    for i, nd in enumerate(main_nodes, start=1):
        solids.append({"kind": "footing", "id": f"P{i:02d}",
                       "name": f"{f['name']} {f['b']:.0f}×{f['l']:.0f}",
                       "ifc": "IfcFooting",
                       "faces": _pad(nd[0], nd[1], f["b"], f["l"], fz0, fz1),
                       "meta": {"x": nd[0], "y": nd[1], "t_mm": f["t"]}})
        if not rebar:
            continue
        cov = f["cover"]
        r_d = f["rebar_dia"]
        sp = max(f["rebar_spacing"], 60.0)
        n_bar = max(2, int((f["b"] - 2 * cov) / sp) + 1)
        zz = fz0 + cov
        for k in range(n_bar):
            t = (k / (n_bar - 1)) if n_bar > 1 else 0.5
            yy = nd[1] - f["l"] / 2 + cov + t * (f["l"] - 2 * cov)
            lines.append({"kind": "rebar", "sub": "footing_x", "dia": r_d,
                          "pts": [[nd[0] - f["b"] / 2 + cov, yy, zz],
                                  [nd[0] + f["b"] / 2 - cov, yy, zz]]})
        n_bar2 = max(2, int((f["l"] - 2 * cov) / sp) + 1)
        for k in range(n_bar2):
            t = (k / (n_bar2 - 1)) if n_bar2 > 1 else 0.5
            xx = nd[0] - f["b"] / 2 + cov + t * (f["b"] - 2 * cov)
            lines.append({"kind": "rebar", "sub": "footing_y", "dia": r_d,
                          "pts": [[xx, nd[1] - f["l"] / 2 + cov, zz + r_d],
                                  [xx, nd[1] + f["l"] / 2 - cov, zz + r_d]]})

    # ---- sloof & ring balok per segmen dinding (ujung = node terdekat)
    sz1 = slab_bottom          # sloof naik sampai bawah plat lantai
    sz0 = sz1 - s["h"]
    bz1 = wall_h
    bz0 = wall_h - b["h"]
    n_sloof = n_beam = 0
    for w in walls:
        a = (float(w["a"][0]), float(w["a"][1]))
        bb = (float(w["b"][0]), float(w["b"][1]))
        L = math.hypot(bb[0] - a[0], bb[1] - a[1])
        if L < 250:
            continue
        n_sloof += 1
        solids.append({"kind": "sloof", "id": f"S{n_sloof:02d}",
                       "name": f"{s['name']} {s['b']:.0f}×{s['h']:.0f}",
                       "ifc": "IfcBeam",
                       "faces": _strip(a, bb, s["b"], sz0, sz1),
                       "meta": {"length_mm": round(L)}})
        n_beam += 1
        solids.append({"kind": "beam", "id": f"B{n_beam:02d}",
                       "name": f"{b['name']} {b['b']:.0f}×{b['h']:.0f}",
                       "ifc": "IfcBeam",
                       "faces": _strip(a, bb, b["b"], bz0, bz1),
                       "meta": {"length_mm": round(L)}})
        if not rebar:
            continue
        # tulangan memanjang sloof
        cov = s["cover"]
        x0, y0 = a
        ux, uy = (bb[0] - a[0]) / L, (bb[1] - a[1]) / L
        nx, ny = -uy, ux
        for n, dia in ((s["n_bottom"], s["dia_bottom"]), (s["n_top"], s["dia_top"])):
            zz = (sz0 + cov + dia / 2) if dia == s["dia_bottom"] else (sz1 - cov - dia / 2)
            for k in range(int(n)):
                off = (k - (n - 1) / 2) * min(80.0, (s["b"] - 2 * cov) / max(n - 1, 1))
                lines.append({"kind": "rebar", "sub": "sloof_long", "dia": dia,
                              "pts": [[x0 + nx * off, y0 + ny * off, zz],
                                      [x0 + ux * L + nx * off, y0 + uy * L + ny * off, zz]]})
        # sengkang sloof
        for zz in _station_positions(sz0 + cov, sz1 - cov, s["stirrup_spacing"] * 3):
            for j in range(int(L // 600) or 1):
                tt = (j + 0.5) / (int(L // 600) or 1)
                cx, cy = x0 + ux * L * tt, y0 + uy * L * tt
                hw = (s["b"] / 2 - cov)
                hh = (s["h"] / 2 - cov)
                ring = [[cx + nx * hw - ux * 0.1, cy + ny * hw - uy * 0.1, zz],
                        [cx - nx * hw, cy - ny * hw, zz],
                        [cx - nx * hw + ux * 0.2, cy - ny * hw + uy * 0.2, zz],
                        [cx + nx * hw + ux * 0.2, cy + ny * hw + uy * 0.2, zz],
                        [cx + nx * hw - ux * 0.1, cy + ny * hw - uy * 0.1, zz]]
                lines.append({"kind": "rebar", "sub": "sloof_stirrup",
                              "dia": s["stirrup_dia"], "pts": ring})
                break  # satu sengkang per posisi z (tampak samping sudah terbaca)
        del hh

    # ---- kolom + tulangan utama + sengkang
    for i, nd in enumerate(nodes, start=1):
        solids.append({"kind": "column", "id": f"K{i:02d}",
                       "name": f"{c['name']} {c['b']:.0f}×{c['h']:.0f}",
                       "ifc": "IfcColumn",
                       "faces": _pad(nd[0], nd[1], c["b"], c["h"], slab_bottom, wall_h),
                       "meta": {"x": nd[0], "y": nd[1], "height_mm": round(wall_h - slab_bottom)}})
        if not rebar:
            continue
        cov = c["cover"]
        hx = c["b"] / 2 - cov - c["dia_main"] / 2
        hy = c["h"] / 2 - cov - c["dia_main"] / 2
        corners = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
        n_main = int(c["n_main"])
        for k in range(n_main):
            ox, oy = corners[k % 4] if k < 4 else (0.0, 0.0)
            lines.append({"kind": "rebar", "sub": "column_main", "dia": c["dia_main"],
                          "pts": [[nd[0] + ox, nd[1] + oy, slab_bottom + cov],
                                  [nd[0] + ox, nd[1] + oy, wall_h - cov]]})
        for zz in _station_positions(slab_bottom + cov, wall_h - cov,
                                     c["stirrup_spacing"] * 3, max_n=18):
            ring = [[nd[0] - hx, nd[1] - hy, zz], [nd[0] + hx, nd[1] - hy, zz],
                    [nd[0] + hx, nd[1] + hy, zz], [nd[0] - hx, nd[1] + hy, zz],
                    [nd[0] - hx, nd[1] - hy, zz]]
            lines.append({"kind": "rebar", "sub": "column_stirrup",
                          "dia": c["stirrup_dia"], "pts": ring})

    counts = {
        "nodes": len(nodes),
        "footing": len(main_nodes),
        "main_nodes": len(main_nodes),
        "sloof": n_sloof,
        "column": len(nodes),
        "beam": n_beam,
        "rebar_lines": len(lines),
        "footing_size_mm": [f["b"], f["l"], f["t"]],
        "sloof_size_mm": [s["b"], s["h"]],
        "column_size_mm": [c["b"], c["h"]],
        "beam_size_mm": [b["b"], b["h"]],
        "wall_height_mm": wall_h,
        "rebar": {
            "footing": f"D{f['rebar_dia']:.0f}-{f['rebar_spacing']:.0f}",
            "sloof": f"{s['n_bottom']}D{s['dia_bottom']:.0f} + {s['n_top']}D{s['dia_top']:.0f} "
                     f"· sengkang D{s['stirrup_dia']:.0f}-{s['stirrup_spacing']:.0f}",
            "column": f"{c['n_main']}D{c['dia_main']:.0f} · sengkang D{c['stirrup_dia']:.0f}-"
                      f"{c['stirrup_spacing']:.0f}",
            "beam": f"{b['n_bottom']}D{b['dia_bottom']:.0f} + {b['n_top']}D{b['dia_top']:.0f} "
                    f"· sengkang D{b['stirrup_dia']:.0f}-{b['stirrup_spacing']:.0f}",
        },
    }
    notes.append(f"{len(nodes)} titik kolom dari denah (jarak maksimum "
                 f"{max_node_spacing/1000:g} m) — bukan hasil analisis struktur")
    notes.append("Tulangan digambar sebagai garis batang; sengkang dijarangkan "
                 "agar model tetap ringan")
    return {"solids": solids, "lines": lines, "counts": counts, "notes": notes,
            "embedded_depth_mm": footing_embed}

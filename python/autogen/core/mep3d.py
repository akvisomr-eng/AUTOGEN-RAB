"""
autogen.core.mep3d
------------------
Geometri **jaringan MEP** (elektrikal, plumbing, piping) di atas denah, supaya
jaringan yang biasanya hanya muncul sebagai angka di RAB bisa **dilihat**.

Yang digambar:
  * **Elektrikal** — panel, titik lampu (di plafon), saklar (h 1200), stop kontak
    (h 300), plus jalur konduit dari panel ke tiap titik (routing ortogonal).
    Jumlah titik mengikuti aturan yang sama dengan modul RAB: lampu ≈ 1 titik /
    12 m² per ruang, stop kontak per fungsi ruang, saklar 1 per ruang.
  * **Plumbing** — tandon atas + penyangga, pipa air bersih dari tandon ke
    ruang basah, alat saniter (kloset, wastafel, shower, floor drain, kran),
    pipa limbah turun ke septic tank + bidang resapan.
  * **Piping** — kalau proyek punya line pipa proses (spec piping), digambar
    sebagai pipe rack skematik dengan diameter sesuai NPS dan panjang sesuai spec.

Batas jujur:
  * Ini **routing otomatis**, bukan desain terpasang. Jalur ditarik ortogonal ke
    titik tengah ruang; tidak memperhitungkan kemiringan (slope) pipa limbah,
    tekanan, atau tabrakan dengan struktur.
  * Diameter/tipe pipa mengikuti nilai lazim rumah tinggal (air bersih 25 mm,
    limbah 40-100 mm) kecuali spec memberi nilai lain.
  * Pos titik mengikuti geometri ruang hasil bacaan denah; geser manual di spec
    bila perlu.

Satuan: milimeter, Z ke atas, lantai z = 0.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

Point3 = Tuple[float, float, float]

# -------------------------------------------------------------- warna -------
C_LAMP = (255, 226, 138)
C_SWITCH = (233, 238, 245)
C_OUTLET = (200, 214, 232)
C_PANEL = (108, 118, 136)
C_CONDUIT_LIGHT = (232, 176, 62)
C_CONDUIT_POWER = (196, 132, 40)
C_PIPE_CLEAN = (58, 146, 214)
C_PIPE_WASTE = (120, 122, 128)
C_PIPE_VENT = (150, 156, 164)
C_TANK = (86, 160, 214)
C_FIXTURE = (245, 248, 252)
C_SEPTIC = (139, 128, 108)
C_PROCESS = (78, 172, 140)

WET_FUNCTIONS = {"bathroom", "kitchen", "service", "laundry", "wc", "toilet"}
OUTLETS_BY_FUNCTION = {
    "living": 4, "family": 3, "bedroom": 3, "dining": 2, "kitchen": 4,
    "bathroom": 1, "garage": 2, "terrace": 1, "office": 3, "service": 2,
    "laundry": 2,
}
LAMP_AREA_PER_POINT = 12.0          # m² per titik lampu (sama dengan modul RAB)


# ================================================================ util ======
def _bbox(poly: Sequence[Sequence[float]]) -> Tuple[float, float, float, float]:
    xs = [float(p[0]) for p in poly]
    ys = [float(p[1]) for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def _box(cx: float, cy: float, z0: float, z1: float, bx: float, by: float,
         rot: float = 0.0) -> List[List[Point3]]:
    hx, hy = bx / 2, by / 2
    ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    pts = []
    for sx, sy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
        pts.append((cx + sx * ca - sy * sa, cy + sx * sa + sy * ca))
    base = [[p[0], p[1], z0] for p in pts]
    top = [[p[0], p[1], z1] for p in pts]
    return [base[::-1], top,
            [base[0], base[1], top[1], top[0]],
            [base[1], base[2], top[2], top[1]],
            [base[2], base[3], top[3], top[2]],
            [base[3], base[0], top[0], top[3]]]


def _ortho(a: Sequence[float], b: Sequence[float], z_from: float, z_to: float,
           drop_first: bool = True) -> List[List[float]]:
    """Jalur ortogonal a→b: turun/naik di titik a, geser X, geser Y, lalu ke b."""
    ax, ay = float(a[0]), float(a[1])
    bx, by = float(b[0]), float(b[1])
    pts = [[ax, ay, z_from]]
    if abs(z_to - z_from) > 1e-6:
        pts.append([ax, ay, z_to if drop_first else z_from])
    pts.append([bx, ay, pts[-1][2]])
    pts.append([bx, by, pts[-1][2]])
    return pts


def _perimeter(bb: Tuple[float, float, float, float], n: int, inset: float = 350.0):
    """n titik tersebar merata di keliling kotak ruang (untuk stop kontak)."""
    x0, y0, x1, y1 = bb
    x0, y0, x1, y1 = x0 + inset, y0 + inset, x1 - inset, y1 - inset
    if x1 <= x0 or y1 <= y0:
        x0, y0, x1, y1 = bb
        x0, y0, x1, y1 = x0 + 120, y0 + 120, x1 - 120, y1 - 120
    w, h = x1 - x0, y1 - y0
    per = 2 * (w + h)
    out = []
    for i in range(max(1, n)):
        t = (i + 0.5) / max(1, n) * per
        if t < w:
            out.append((x0 + t, y0, 0))
        elif t < w + h:
            out.append((x1, y0 + (t - w), 90))
        elif t < 2 * w + h:
            out.append((x1 - (t - w - h), y1, 180))
        else:
            out.append((x0, y1 - (t - 2 * w - h), 270))
    return out


def _inside_point(bb, x, y, inset: float = 220.0):
    x0, y0, x1, y1 = bb
    return (min(max(x, x0 + inset), max(x1 - inset, x0 + inset)),
            min(max(y, y0 + inset), max(y1 - inset, y0 + inset)))


def _ceiling_of(room: Dict, default_mm: float = 2800.0) -> float:
    ce = room.get("ceiling") or {}
    try:
        return float(ce.get("height") or default_mm)
    except (TypeError, ValueError):
        return default_mm


# ============================================================== elektrikal ===
def build_electrical(rooms: Sequence[Dict], *, panel_at: Optional[Sequence[float]] = None,
                     ceiling_mm: float = 2800.0) -> Dict:
    solids: List[Dict] = []
    lines: List[Dict] = []
    pts = {"lampu": 0, "saklar": 0, "stop_kontak": 0}
    if not rooms:
        return {"solids": solids, "lines": lines, "counts": pts}

    # panel listrik: di dinding ruang pertama (dekat pintu masuk)
    first = rooms[0]
    bb0 = _bbox(first.get("polygon") or [[0, 0], [1, 1]])
    if panel_at:
        px, py = float(panel_at[0]), float(panel_at[1])
    else:
        px, py = _inside_point(bb0, (bb0[0] + bb0[2]) / 2, bb0[1], inset=300)
    solids.append({"kind": "panel", "id": "EL-PANEL", "name": "Panel listrik",
                   "ifc": "IfcElectricDistributionBoard", "color": C_PANEL,
                   "faces": _box(px, py, 1200, 1800, 500, 150)})
    lines.append({"kind": "conduit", "sub": "feeder", "color": C_CONDUIT_POWER,
                  "width_mm": 30, "pts": [[px, py, 1800], [px, py, ceiling_mm - 60]]})

    for room in rooms:
        poly = room.get("polygon") or []
        if len(poly) < 3:
            continue
        bb = _bbox(poly)
        fn = str(room.get("function") or "unknown").lower()
        area = float(room.get("area_m2") or ((bb[2] - bb[0]) * (bb[3] - bb[1]) / 1e6))
        cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
        ch = _ceiling_of(room, ceiling_mm)

        # ---- titik lampu (grid sederhana di plafon)
        n_lamp = max(1, int(math.ceil(area / LAMP_AREA_PER_POINT)))
        cols = max(1, int(math.ceil(math.sqrt(n_lamp))))
        rows = max(1, int(math.ceil(n_lamp / cols)))
        for i in range(n_lamp):
            r_i, c_i = divmod(i, cols)
            gx = bb[0] + (bb[2] - bb[0]) * (c_i + 1) / (cols + 1)
            gy = bb[1] + (bb[3] - bb[1]) * (r_i + 1) / (rows + 1)
            solids.append({"kind": "lampu", "id": f"EL-LAMPU-{room.get('id','R')}-{i+1}",
                           "name": "Titik lampu", "ifc": "IfcLightFixture",
                           "color": C_LAMP,
                           "faces": _box(gx, gy, ch - 120, ch - 40, 300, 300)})
            lines.append({"kind": "conduit", "sub": "lighting", "color": C_CONDUIT_LIGHT,
                          "width_mm": 18,
                          "pts": [[px, py, ceiling_mm - 60], [gx, py, ceiling_mm - 60],
                                  [gx, gy, ceiling_mm - 60], [gx, gy, ch - 40]]})
            pts["lampu"] += 1

        # ---- saklar (1 per ruang) di dekat pintu, tinggi 1200
        sx, sy = _inside_point(bb, bb[0] + 200, cy, inset=200)
        solids.append({"kind": "saklar", "id": f"EL-SAKLAR-{room.get('id','R')}",
                       "name": "Saklar", "ifc": "IfcSwitchingDevice",
                       "color": C_SWITCH, "faces": _box(sx, sy, 1150, 1250, 90, 90)})
        lines.append({"kind": "conduit", "sub": "switch", "color": C_CONDUIT_LIGHT,
                      "width_mm": 16,
                      "pts": [[sx, sy, 1250], [sx, sy, ceiling_mm - 60],
                              [px, sy, ceiling_mm - 60], [px, py, ceiling_mm - 60]]})
        pts["saklar"] += 1

        # ---- stop kontak (per fungsi ruang)
        n_out = int(OUTLETS_BY_FUNCTION.get(fn, 2))
        for i, (ox, oy, rot) in enumerate(_perimeter(bb, n_out)):
            solids.append({"kind": "stop_kontak",
                           "id": f"EL-OUTLET-{room.get('id','R')}-{i+1}",
                           "name": "Stop kontak", "ifc": "IfcOutlet",
                           "color": C_OUTLET,
                           "faces": _box(ox, oy, 250, 350, 90, 90)})
            lines.append({"kind": "conduit", "sub": "power", "color": C_CONDUIT_POWER,
                          "width_mm": 16,
                          "pts": [[ox, oy, 350], [ox, oy, ceiling_mm - 60],
                                  [px, oy, ceiling_mm - 60], [px, py, ceiling_mm - 60]]})
            pts["stop_kontak"] += 1
    return {"solids": solids, "lines": lines, "counts": pts}


# =============================================================== plumbing ===
# sama dengan template modul plumbing RAB supaya gambar & angka tidak berbeda
FIXTURES_BY_FUNCTION = {
    "bathroom": ["closet", "washbasin", "shower", "floor_drain", "tap"],
    "laundry": ["floor_drain", "tap", "washbasin"],
    "kitchen": ["floor_drain", "tap", "sink"],
    "service": ["floor_drain", "tap"],
}

FIXTURE_LAYOUT = {
    # (nama, dx dari kiri, dy dari bawah, lebar, dalam, tinggi atas)
    "closet": ("Kloset", 600, 350, 450, 700, 420),
    "washbasin": ("Wastafel", 1400, 300, 600, 450, 850),
    "shower": ("Shower", 2200, 400, 900, 900, 120),
    "floor_drain": ("Floor drain", 1600, 900, 150, 150, 15),
    "tap": ("Kran", 400, 900, 120, 120, 750),
    "sink": ("Bak cuci piring", 900, 350, 800, 500, 850),
}


def build_plumbing(rooms: Sequence[Dict], *, ceiling_mm: float = 2800.0,
                   yard: Optional[Tuple[float, float]] = None,
                   tank: bool = True) -> Dict:
    solids: List[Dict] = []
    lines: List[Dict] = []
    counts = {"closet": 0, "washbasin": 0, "shower": 0, "floor_drain": 0, "tap": 0,
              "sink": 0,
              "clean_m": 0.0, "waste_m": 0.0, "tank": 0}

    wet = [r for r in rooms
           if str(r.get("function") or "").lower() in WET_FUNCTIONS
           and len(r.get("polygon") or []) >= 3]
    allbb = None
    for r in rooms:
        poly = r.get("polygon") or []
        if len(poly) < 3:
            continue
        bb = _bbox(poly)
        allbb = bb if allbb is None else (min(allbb[0], bb[0]), min(allbb[1], bb[1]),
                                          max(allbb[2], bb[2]), max(allbb[3], bb[3]))
    if allbb is None:
        return {"solids": solids, "lines": lines, "counts": counts}
    if yard is None:
        yard = (allbb[2] + 2500.0, allbb[1] + 1500.0)      # halaman kanan-belakang

    # ---- tandon atas
    tx, ty = yard
    if tank:
        solids.append({"kind": "tandon", "id": "PLB-TANDON", "name": "Tandon air 1000 L",
                       "ifc": "IfcTank", "color": C_TANK,
                       "faces": _box(tx, ty, 1800, 2900, 1100, 900)})
        for sx in (-450, 450):
            for sy in (-350, 350):
                solids.append({"kind": "tandon_kaki", "id": f"PLB-TANDON-KAKI",
                               "name": "Penyangga tandon", "ifc": "IfcMember",
                               "color": C_PANEL,
                               "faces": _box(tx + sx, ty + sy, 0, 1800, 100, 100)})
        counts["tank"] = 1

    for room in wet:
        bb = _bbox(room.get("polygon"))
        cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
        ch = _ceiling_of(room, ceiling_mm)
        fn = str(room.get("function") or "").lower()
        # ---- jalur air bersih: tandon -> atas ruang -> turun ke alat
        riser = [[tx, ty, 1800], [tx, ty, ch - 120], [cx, ty, ch - 120],
                 [cx, cy, ch - 120]]
        lines.append({"kind": "pipe", "sub": "clean", "color": C_PIPE_CLEAN,
                      "width_mm": 25, "pts": riser,
                      "label": f"Air bersih → {room.get('name', room.get('id'))}"})
        counts["clean_m"] += _polyline_len(riser) / 1000.0

        # ---- alat saniter
        items = FIXTURES_BY_FUNCTION.get(fn, FIXTURES_BY_FUNCTION["bathroom"])
        for name in items:
            nm, dx, dy, w, d, h = FIXTURE_LAYOUT[name]
            fx = min(max(bb[0] + dx, bb[0] + w / 2 + 120), bb[2] - w / 2 - 120)
            fy = min(max(bb[1] + dy, bb[1] + d / 2 + 120), bb[3] - d / 2 - 120)
            if bb[2] - bb[0] < w + 300 or bb[3] - bb[1] < d + 300:
                continue
            solids.append({"kind": f"saniter_{name}", "id": f"PLB-{name.upper()}-{room.get('id','R')}",
                           "name": nm, "ifc": "IfcSanitaryTerminal",
                           "color": C_FIXTURE, "faces": _box(fx, fy, 0, h, w, d)})
            if name in counts:
                counts[name] += 1
            # cabang air bersih turun ke alat
            drop = [[cx, cy, ch - 120], [fx, cy, ch - 120], [fx, fy, ch - 120],
                    [fx, fy, max(h, 120)]]
            lines.append({"kind": "pipe", "sub": "clean_branch", "color": C_PIPE_CLEAN,
                          "width_mm": 20, "pts": drop})
            counts["clean_m"] += _polyline_len(drop) / 1000.0
            # limbah: dari alat turun ke lantai lalu keluar ke septic tank
            waste = [[fx, fy, max(h, 60)], [fx, fy, 80], [cx, fy, 80], [cx, cy, 80]]
            lines.append({"kind": "pipe", "sub": "waste", "color": C_PIPE_WASTE,
                          "width_mm": 75, "pts": waste})
            counts["waste_m"] += _polyline_len(waste) / 1000.0

    # ---- septic tank + resapan (di halaman)
    sx_, sy_ = (allbb[2] + 2500.0, allbb[3] + 1800.0)
    solids.append({"kind": "septic", "id": "PLB-SEPTIC", "name": "Septic tank 1,2 m³",
                   "ifc": "IfcTank", "color": C_SEPTIC,
                   "faces": _box(sx_, sy_, -1600, -100, 1500, 1000)})
    solids.append({"kind": "resapan", "id": "PLB-RESAPAN", "name": "Bidang resapan",
                   "ifc": "IfcDistributionChamberElement", "color": C_SEPTIC,
                   "faces": _box(sx_ + 2200, sy_, -1200, -100, 1200, 1200)})
    for room in wet:
        bb = _bbox(room.get("polygon"))
        cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
        main = [[cx, cy, 80], [cx, sy_, 80], [sx_, sy_, 80], [sx_, sy_, -300]]
        lines.append({"kind": "pipe", "sub": "waste_main", "color": C_PIPE_WASTE,
                      "width_mm": 100, "pts": main,
                      "label": "Limbah → septic tank"})
        counts["waste_m"] += _polyline_len(main) / 1000.0
    vent = [[sx_, sy_, -100], [sx_, sy_, 3200]]
    lines.append({"kind": "pipe", "sub": "vent", "color": C_PIPE_VENT,
                  "width_mm": 50, "pts": vent, "label": "Pipa udara"})
    return {"solids": solids, "lines": lines, "counts": counts}


def _polyline_len(pts: Sequence[Sequence[float]]) -> float:
    tot = 0.0
    for i in range(1, len(pts)):
        a, b = pts[i - 1], pts[i]
        tot += math.dist([float(a[0]), float(a[1]), float(a[2])],
                         [float(b[0]), float(b[1]), float(b[2])])
    return tot


# ================================================================= piping ===
def build_piping(piping_spec: Optional[Dict], *, origin: Tuple[float, float] = (0, 0),
                 rack_height: float = 4000.0) -> Dict:
    """Pipe rack skematik dari spec piping (line proses: NPS, panjang, jumlah valve)."""
    solids: List[Dict] = []
    lines: List[Dict] = []
    counts = {"lines": 0, "length_m": 0.0, "valves": 0, "supports": 0}
    if not piping_spec:
        return {"solids": solids, "lines": lines, "counts": counts}
    ox, oy = origin
    y = oy + 6000.0
    for i, ln in enumerate(piping_spec.get("lines") or []):
        nps = float(ln.get("nps", 50) or 50)
        length = float(ln.get("length_m", 0) or 0)
        if length <= 0:
            continue
        # panjang gambar dibatasi 60 m agar tetap terbaca di layar
        draw_len = min(length, 60.0) * 1000.0
        z = rack_height + i * 700.0
        dia = max(25.0, nps * 25.4)
        pts = [[ox, y, z], [ox + draw_len, y, z]]
        lines.append({"kind": "process", "sub": "pipe_process", "color": C_PROCESS,
                      "width_mm": dia, "pts": pts,
                      "label": f"{ln.get('id','L')} NPS {nps:g} · {length:g} m · {ln.get('service','')}"})
        counts["lines"] += 1
        counts["length_m"] += length
        # support tiap jarak support (maks 8 titik gambar per line)
        sp = float(ln.get("support_spacing_m", 3.0) or 3.0) * 1000.0
        n_sup = min(8, max(2, int(draw_len // sp) + 1))
        for k in range(n_sup):
            sx = ox + draw_len * k / (n_sup - 1)
            solids.append({"kind": "support", "id": f"SUP-{ln.get('id','L')}-{k+1}",
                           "name": "Pipe support", "ifc": "IfcPipeFitting",
                           "color": C_PANEL,
                           "faces": _box(sx, y, 0, z - dia / 2, 120, 120)})
            counts["supports"] += 1
        # valve
        for k in range(int(ln.get("valves", 0) or 0)):
            vx = ox + draw_len * (k + 1) / (int(ln.get("valves", 1) or 1) + 1)
            solids.append({"kind": "valve", "id": f"VAL-{ln.get('id','L')}-{k+1}",
                           "name": "Gate valve", "ifc": "IfcValve",
                           "color": (222, 108, 72),
                           "faces": _box(vx, y, z - dia, z + dia, dia * 1.8, dia * 1.8)})
            counts["valves"] += 1
        # rak pipa
        lines.append({"kind": "rack", "sub": "rack", "color": (150, 158, 168),
                      "width_mm": 40,
                      "pts": [[ox, y, rack_height - 500], [ox + draw_len, y, rack_height - 500]]})
    return {"solids": solids, "lines": lines, "counts": counts}


# ================================================================= gabung ===
def build_mep(rooms: Sequence[Dict], *, ceiling_mm: float = 2800.0,
              piping_spec: Optional[Dict] = None,
              yard: Optional[Tuple[float, float]] = None,
              layers: Optional[Dict[str, bool]] = None) -> Dict:
    layers = layers or {}
    elec = build_electrical(rooms, ceiling_mm=ceiling_mm) if layers.get("electrical", True) \
        else {"solids": [], "lines": [], "counts": {}}
    plumb = build_plumbing(rooms, ceiling_mm=ceiling_mm, yard=yard) if layers.get("plumbing", True) \
        else {"solids": [], "lines": [], "counts": {}}
    piping = build_piping(piping_spec) if (layers.get("piping", True) and piping_spec) \
        else {"solids": [], "lines": [], "counts": {}}
    counts = {"electrical": elec["counts"], "plumbing": plumb["counts"],
              "piping": piping["counts"]}
    notes = []
    if elec["counts"].get("lampu"):
        notes.append(f"Elektrikal: {elec['counts']['lampu']} titik lampu, "
                     f"{elec['counts']['saklar']} saklar, {elec['counts']['stop_kontak']} stop kontak")
    if plumb["counts"].get("closet") or plumb["counts"].get("tank"):
        p = plumb["counts"]
        notes.append(f"Plumbing: {p['closet']} kloset, {p['washbasin']} wastafel, "
                     f"{p['shower']} shower, {p['floor_drain']} floor drain, "
                     f"air bersih {p['clean_m']:.0f} m, limbah {p['waste_m']:.0f} m")
    if piping["counts"].get("lines"):
        notes.append(f"Piping: {piping['counts']['lines']} line proses, "
                     f"{piping['counts']['length_m']:.0f} m pipa, {piping['counts']['valves']} valve")
    notes.append("Jalur MEP = routing otomatis ortogonal (bukan desain terpasang)")
    return {"solids": elec["solids"] + plumb["solids"] + piping["solids"],
            "lines": elec["lines"] + plumb["lines"] + piping["lines"],
            "counts": counts, "notes": notes}

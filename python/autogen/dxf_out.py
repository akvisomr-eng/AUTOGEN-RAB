"""
autogen.dxf_out
---------------
Generator gambar 2D (DXF) langsung dari spec - TANPA bergantung pada LayOut
(karena LayOut tidak punya Ruby/scripting API di SketchUp 2022).

Yang dihasilkan:
  1. denah lantai      : dinding terisi, pintu+jendela, furnitur, label ruang,
                         dimensi berantai, kolom judul
  2. denah plafon      : batas ruang, tinggi plafon, titik downlight, catatan list
  3. jadwal pintu/jendela + rekap RAB ringkas dalam bentuk tabel teks

Semua digambar 1:1 dalam mm; bingkai diperhitungkan untuk plot skala 1:50.
"""

from __future__ import annotations

import math
import os
from typing import Dict, List, Optional, Sequence, Tuple

import ezdxf
from ezdxf.enums import TextEntityAlignment

from . import geometry as G
from .spec import Spec

# ------------------------------------------------------------------ konstanta --
LAYERS = {
    "A-WALL":       (7, 50),    # putih/putih, lineweight
    "A-WALL-FILL":  (8, 35),
    "A-DOOR":       (30, 25),
    "A-WINDOW":     (4, 25),
    "A-FURN":       (9, 18),
    "A-FIXT":       (9, 18),
    "A-TEXT":       (7, 18),
    "A-TEXT-TITLE": (7, 25),
    "A-DIM":        (2, 13),
    "A-FRAME":      (7, 35),
    "A-CEIL":       (140, 18),
    "A-LIGHT":      (6, 18),
    "A-TABLE":      (7, 18),
    "A-HATCH":      (8, 13),
}

TEXT_H = 125.0        # 2.5 mm @ 1:50
TEXT_H_SMALL = 90.0   # 1.8 mm @ 1:50
TEXT_H_TITLE = 175.0  # 3.5 mm @ 1:50
SCALE = 50.0


def _new_doc() -> ezdxf.document.Drawing:
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    for name, (color, lw) in LAYERS.items():
        if name not in doc.layers:
            doc.layers.add(name, color=color, lineweight=lw)
    dimstyle = doc.dimstyles.get("EZDXF")
    dimstyle.dxf.dimtxt = 2.5
    dimstyle.dxf.dimasz = 1.5
    dimstyle.dxf.dimexe = 1.5
    dimstyle.dxf.dimexo = 2.0
    dimstyle.dxf.dimgap = 0.8
    dimstyle.dxf.dimscale = SCALE
    dimstyle.dxf.dimdec = 0
    return doc


# ------------------------------------------------------------------- helper ---

def _rect_corners(center: Sequence[float], length: float, depth: float, rotation_deg: float):
    cx, cy = center[0], center[1]
    a = math.radians(rotation_deg)
    ca, sa = math.cos(a), math.sin(a)
    hx, hy = length / 2.0, depth / 2.0
    pts = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


def _draw_rect(msp, corners, layer, closed=True):
    msp.add_lwpolyline(corners, close=closed, dxfattribs={"layer": layer})


def _text(msp, pos, content, layer="A-TEXT", height=TEXT_H,
          align=TextEntityAlignment.MIDDLE_CENTER, rotation=0.0):
    msp.add_text(content, height=height,
                 dxfattribs={"layer": layer, "rotation": rotation}) \
       .set_placement((pos[0], pos[1]), align=align)



# warna ACI: 250 = hitam pekat, 8 = abu gelap, 9 = abu terang
ACI_DARK = 250
ACI_MID = 8
ACI_LIGHT = 254


def _filled_wall(msp, p1, p2, u, t, color):
    """Dinding digambar sebagai poligon terisi (HATCH solid) + garis tepi."""
    nx, ny = G.left_normal(u)
    corners = [
        (p1[0] + nx * t / 2, p1[1] + ny * t / 2),
        (p2[0] + nx * t / 2, p2[1] + ny * t / 2),
        (p2[0] - nx * t / 2, p2[1] - ny * t / 2),
        (p1[0] - nx * t / 2, p1[1] - ny * t / 2),
    ]
    hatch = msp.add_hatch(dxfattribs={"layer": "A-WALL-FILL"})
    hatch.set_solid_fill(color=color)
    hatch.paths.add_polyline_path(corners, is_closed=True)
    msp.add_lwpolyline(corners, close=True, dxfattribs={"layer": "A-WALL"})


def _wall_segments(spec: Spec, wall: Dict, level_id: str) -> List[Tuple[float, float]]:
    """Interval centerline [start, end] yang TIDAK dipotong pintu."""
    _, _, _, length = G.wall_vector(wall)
    doors = [o for o in spec.openings_of(level_id, wall["id"])
             if o.get("kind") == "door" and float(o.get("sill", 0)) < 1]
    breaks = sorted((float(o["offset"]), float(o["offset"]) + float(o["width"])) for o in doors)
    segments: List[Tuple[float, float]] = []
    cursor = 0.0
    for s, e in breaks:
        if s > cursor + 1:
            segments.append((cursor, s))
        cursor = max(cursor, e)
    if cursor < length - 1:
        segments.append((cursor, length))
    return segments


def _point_on_wall(wall: Dict, distance: float):
    a, _, u, _ = G.wall_vector(wall)
    return (a[0] + u[0] * distance, a[1] + u[1] * distance)


def _draw_door(msp, wall, opening):
    t = float(wall.get("thickness", 100))
    w = float(opening["width"])
    a_pt = _point_on_wall(wall, float(opening["offset"]))
    b_pt = _point_on_wall(wall, float(opening["offset"]) + w)
    u = G.wall_vector(wall)[2]

    nx, ny = G.left_normal(u)
    # jagaan (jamb)
    for p in (a_pt, b_pt):
        msp.add_line((p[0] + nx * t / 2, p[1] + ny * t / 2),
                     (p[0] - nx * t / 2, p[1] - ny * t / 2),
                     dxfattribs={"layer": "A-DOOR"})
    # daun pintu + busur bukaan 90 derajat
    hinge = a_pt
    tip = (hinge[0] + nx * w, hinge[1] + ny * w)
    msp.add_line(hinge, tip, dxfattribs={"layer": "A-DOOR"})
    ang_n = math.degrees(math.atan2(ny, nx)) % 360.0
    ang_u = math.degrees(math.atan2(u[1], u[0])) % 360.0
    diff = (ang_u - ang_n) % 360.0
    if diff <= 180.0:
        start_ang, end_ang = ang_n, ang_n + diff
    else:
        start_ang, end_ang = ang_u, ang_u + (360.0 - diff)
    msp.add_arc(hinge, w, start_ang, end_ang, dxfattribs={"layer": "A-DOOR"})
    msp.add_text(opening.get("id", ""), height=TEXT_H_SMALL,
                 dxfattribs={"layer": "A-DOOR"}) \
       .set_placement(((a_pt[0] + b_pt[0]) / 2, (a_pt[1] + b_pt[1]) / 2 - 180),
                      align=TextEntityAlignment.MIDDLE_CENTER)


def _draw_window(msp, wall, opening):
    t = float(wall.get("thickness", 100))
    w = float(opening["width"])
    p1 = _point_on_wall(wall, float(opening["offset"]))
    p2 = _point_on_wall(wall, float(opening["offset"]) + w)
    u = G.unit(p1, p2)
    nx, ny = G.left_normal(u)
    for factor in (-0.5, -0.15, 0.15, 0.5):
        a = (p1[0] + nx * t * factor, p1[1] + ny * t * factor)
        b = (p2[0] + nx * t * factor, p2[1] + ny * t * factor)
        msp.add_line(a, b, dxfattribs={"layer": "A-WINDOW"})
    mid = ((p1[0] + p2[0]) / 2 - nx * (t / 2 + 220), (p1[1] + p2[1]) / 2 - ny * (t / 2 + 220))
    rot = G.angle_deg(u)
    if rot > 90 or rot < -90:
        rot += 180
    msp.add_text(opening.get("id", ""), height=TEXT_H_SMALL,
                 dxfattribs={"layer": "A-WINDOW", "rotation": rot}) \
       .set_placement(mid, align=TextEntityAlignment.MIDDLE_CENTER)



def _label_anchor(spec: Spec, room: Dict, clearance: float = 900.0):
    """Cari titik label ruang yang tidak menabrak furnitur."""
    poly = room["_poly"]
    base = G.poly_centroid(poly)
    furn = [f.get("position", [0, 0]) for f in spec.furniture_of(room["id"])]
    step = 700.0
    candidates = [(0, 0), (0, step), (0, -step), (step, 0), (-step, 0),
                  (0, 2 * step), (0, -2 * step), (1.5 * step, step), (-1.5 * step, step),
                  (1.5 * step, -step), (-1.5 * step, -step)]
    best = base
    best_score = -1.0
    for dx, dy in candidates:
        p = (base[0] + dx, base[1] + dy)
        if not G.point_in_poly(p, poly):
            continue
        dmin = min((G.dist(p, (f[0], f[1])) for f in furn), default=1e9)
        score = dmin if dmin >= clearance else dmin * 0.5
        if score > best_score:
            best, best_score = p, score
    return best


# --------------------------------------------------------------------- denah ---

def write_plan(spec: Spec, path: str, level_id: Optional[str] = None) -> str:
    level_id = level_id or spec.levels[0]["id"]
    doc = _new_doc()
    msp = doc.modelspace()

    # --- dinding ---------------------------------------------------------
    for wall in spec.walls_of(level_id):
        a, b, u, _ = G.wall_vector(wall)
        t = float(wall.get("thickness", 100))
        is_ext = wall.get("type") == "exterior"
        for s, e in _wall_segments(spec, wall, level_id):
            p1 = _point_on_wall(wall, s)
            p2 = _point_on_wall(wall, e)
            _filled_wall(msp, p1, p2, u, t, ACI_DARK if is_ext else ACI_MID)

    # --- bukaan ----------------------------------------------------------
    for op in spec.openings_of(level_id):
        wall = spec.wall(op["wall"])
        if wall is None:
            continue
        if op.get("kind") == "door":
            _draw_door(msp, wall, op)
        else:
            _draw_window(msp, wall, op)

    # --- furnitur --------------------------------------------------------
    for fur in spec.furniture:
        room = spec.room(fur.get("room"))
        if room is None or room.get("level") != level_id:
            continue
        dx, dy, dz = [float(v) for v in fur["dims"]]
        corners = _rect_corners(fur.get("position", [0, 0]), dx, dy, float(fur.get("rotation", 0)))
        _draw_rect(msp, corners, "A-FURN")
        cx = sum(c[0] for c in corners) / 4.0
        cy = sum(c[1] for c in corners) / 4.0
        _text(msp, (cx, cy), fur.get("model_code", ""), layer="A-FURN", height=TEXT_H_SMALL)

    # --- label ruang -----------------------------------------------------
    for room in spec.rooms_of(level_id):
        c = _label_anchor(spec, room)
        name = room.get("name", room["id"]).upper()
        _text(msp, (c[0], c[1] + 240), name, layer="A-TEXT", height=TEXT_H)
        _text(msp, (c[0], c[1] + 40), f"{room['_area_m2']:.2f} m2", layer="A-TEXT", height=TEXT_H_SMALL)
        _text(msp, (c[0], c[1] - 160), f"Lantai: {room.get('floor_finish','-')}",
              layer="A-TEXT", height=TEXT_H_SMALL)
        _text(msp, (c[0], c[1] - 340), f"{room['id']}", layer="A-TEXT", height=TEXT_H_SMALL)

    # --- dimensi ---------------------------------------------------------
    x0, y0, x1, y1 = 0.0, 0.0, 0.0, 0.0
    for wall in spec.walls_of(level_id):
        for p in (wall["a"], wall["b"]):
            x0, y0 = min(x0, p[0]), min(y0, p[1])
            x1, y1 = max(x1, p[0]), max(y1, p[1])

    # dimensi total
    msp.add_linear_dim(base=(0, y0 - 1800), p1=(x0, y0), p2=(x1, y0), angle=0,
                       dimstyle="EZDXF", dxfattribs={"layer": "A-DIM"}).render()
    msp.add_linear_dim(base=(x1 + 1800, 0), p1=(x1, y0), p2=(x1, y1), angle=90,
                       dimstyle="EZDXF", dxfattribs={"layer": "A-DIM"}).render()
    msp.add_linear_dim(base=(0, y1 + 1500), p1=(x0, y1), p2=(x1, y1), angle=0,
                       dimstyle="EZDXF", dxfattribs={"layer": "A-DIM"}).render()
    msp.add_linear_dim(base=(x0 - 1500, 0), p1=(x0, y0), p2=(x0, y1), angle=90,
                       dimstyle="EZDXF", dxfattribs={"layer": "A-DIM"}).render()

    # dimensi antar as dinding (garis A-B unik)
    xs = sorted({p[0] for w in spec.walls_of(level_id) for p in (w["a"], w["b"])})
    ys = sorted({p[1] for w in spec.walls_of(level_id) for p in (w["a"], w["b"])})
    for i in range(len(xs) - 1):
        msp.add_linear_dim(base=(0, y0 - 800), p1=(xs[i], y0), p2=(xs[i + 1], y0), angle=0,
                           dimstyle="EZDXF", dxfattribs={"layer": "A-DIM"}).render()
    for j in range(len(ys) - 1):
        msp.add_linear_dim(base=(x0 - 700, 0), p1=(x0, ys[j]), p2=(x0, ys[j + 1]), angle=90,
                           dimstyle="EZDXF", dxfattribs={"layer": "A-DIM"}).render()

    # --- bingkai + kolom judul -------------------------------------------
    _draw_title_block(msp, spec, level_id, "DENAH LANTAI", (x0, y0, x1, y1))

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    doc.saveas(path)
    return path


def _draw_title_block(msp, spec: Spec, level_id: str, drawing_title: str, extents):
    """Bingkai A2 (594x420 mm) diskalakan 1:50 + kolom judul sederhana."""
    x0, y0, x1, y1 = extents
    pad_l, pad_r, pad_t, pad_b = 4500, 12000, 5500, 6000
    fx0, fy0 = x0 - pad_l, y0 - pad_b
    fx1, fy1 = x1 + pad_r, y1 + pad_t
    msp.add_lwpolyline([(fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1)], close=True,
                       dxfattribs={"layer": "A-FRAME"})
    msp.add_lwpolyline([(fx0 + 300, fy0 + 300), (fx1 - 300, fy0 + 300),
                        (fx1 - 300, fy1 - 300), (fx0 + 300, fy1 - 300)], close=True,
                       dxfattribs={"layer": "A-FRAME"})

    # kolom judul kanan bawah
    tw, th = 9200.0, 3600.0
    tx0, ty0 = fx1 - 300 - tw, fy0 + 300
    msp.add_lwpolyline([(tx0, ty0), (tx0 + tw, ty0), (tx0 + tw, ty0 + th), (tx0, ty0 + th)],
                       close=True, dxfattribs={"layer": "A-FRAME"})
    for i in (1, 2, 3):
        msp.add_line((tx0, ty0 + th * i / 4.0), (tx0 + tw, ty0 + th * i / 4.0),
                     dxfattribs={"layer": "A-FRAME"})

    meta = spec.meta
    level = spec.level(level_id)
    rows = [
        (f"{meta.get('name', 'PROYEK')}", TEXT_H_TITLE),
        (f"{drawing_title}  -  {level.get('name', level_id)}", TEXT_H),
        (f"Klien: {meta.get('client', '-')}   |   Lokasi: {meta.get('location', '-')}", TEXT_H_SMALL),
        (f"Skala 1:50   |   Satuan mm   |   No. {meta.get('id', '-')}   |   {meta.get('date', '')}", TEXT_H_SMALL),
    ]
    for i, (content, h) in enumerate(rows):
        msp.add_text(content, height=h, dxfattribs={"layer": "A-TEXT-TITLE"}).set_placement(
            (tx0 + 250, ty0 + th * (3 - i) / 4.0 + th / 8.0 - h / 2),
            align=TextEntityAlignment.MIDDLE_LEFT)

    # legenda singkat kiri bawah
    legend = [
        "LEGENDA:",
        "  Dinding bangunan existing (150 mm)",
        "  Dinding partisi interior (100 mm)",
        "  Bukaan pintu - lihat jadwal pintu",
        "  Bukaan jendela - lihat jadwal jendela",
        "  Furnitur / kabinet built-in",
    ]
    for i, line in enumerate(legend):
        msp.add_text(line, height=TEXT_H_SMALL, dxfattribs={"layer": "A-TEXT"}).set_placement(
            (fx0 + 500, fy0 + 2400 - i * 300), align=TextEntityAlignment.MIDDLE_LEFT)


# --------------------------------------------------------------- denah plafon --

def write_ceiling_plan(spec: Spec, path: str, level_id: Optional[str] = None) -> str:
    level_id = level_id or spec.levels[0]["id"]
    doc = _new_doc()
    msp = doc.modelspace()

    for wall in spec.walls_of(level_id):
        a, b, u, _ = G.wall_vector(wall)
        t = float(wall.get("thickness", 100))
        _filled_wall(msp, a, b, u, t * 0.6, ACI_MID)

    for room in spec.rooms_of(level_id):
        poly = room["_poly"]
        _draw_rect(msp, poly, "A-CEIL")
        c = G.poly_centroid(poly)
        h = spec.ceiling_height(room)
        ceil = room.get("ceiling") or {}
        _text(msp, (c[0], c[1] + 260), room.get("name", room["id"]).upper(), height=TEXT_H)
        _text(msp, (c[0], c[1] + 60), f"Plafon {ceil.get('finish','-')} @ +{h:.0f}", height=TEXT_H_SMALL)
        _text(msp, (c[0], c[1] - 140), f"List {ceil.get('list','-')} | Cat {ceil.get('paint','-')}",
              height=TEXT_H_SMALL)

        # titik lampu: dari extras downlight, ditata grid di dalam ruang
        n_down = 0
        for ex in room.get("extras", []):
            if ex.get("boq_item") == "AHSP-EL-DWN":
                n_down += int(ex.get("qty", 0))
        if n_down:
            spacing = 1300.0
            pts = G.poly_sample_grid(poly, spacing)
            pts = pts[:n_down]
            for p in pts:
                msp.add_circle(p, 90, dxfattribs={"layer": "A-LIGHT"})
                msp.add_line((p[0] - 160, p[1]), (p[0] + 160, p[1]), dxfattribs={"layer": "A-LIGHT"})
                msp.add_line((p[0], p[1] - 160), (p[0], p[1] + 160), dxfattribs={"layer": "A-LIGHT"})
            _text(msp, (c[0], c[1] - 320), f"{n_down} titik downlight", height=TEXT_H_SMALL,
                  layer="A-LIGHT")

    pts = [p for w in spec.walls_of(level_id) for p in (w["a"], w["b"])]
    ext = (min(p[0] for p in pts), min(p[1] for p in pts),
           max(p[0] for p in pts), max(p[1] for p in pts))
    _draw_title_block(msp, spec, level_id, "RENCANA PLAFON & PENCAHAYAAN", ext)
    doc.saveas(path)
    return path


# ------------------------------------------------------------------ jadwal ----

def write_schedules(spec: Spec, path: str, level_id: Optional[str] = None) -> str:
    level_id = level_id or spec.levels[0]["id"]
    doc = _new_doc()
    msp = doc.modelspace()
    y = 0.0

    # --- jadwal pintu & jendela -----------------------------------------
    y = _table(msp, 0, y,
               ["JADWAL PINTU & JENDELA", "ID", "Tipe", "L x T (mm)", "Host", "Ruang", "Kode BOQ"],
               [[op.get("id"), op.get("type", "-"),
                 f"{int(op['width'])} x {int(op['height'])}",
                 op.get("wall", "-"), op.get("room", "-"), op.get("boq_item", "-")]
                for op in spec.openings_of(level_id)],
               headline=True, title="JADWAL PINTU & JENDELA")

    # --- jadwal ruang ---------------------------------------------------
    y = _table(msp, 0, y - 800,
               ["JADWAL RUANG", "ID", "Nama", "Luas (m2)", "Lantai", "Dinding", "Plafon"],
               [[r["id"], r.get("name", "-"), f"{r['_area_m2']:.2f}",
                 r.get("floor_finish", "-"), r.get("wall_finish", "-"),
                 (r.get("ceiling") or {}).get("finish", "-")] for r in spec.rooms_of(level_id)],
               title="JADWAL RUANG")

    # --- rekap RAB ringkas ----------------------------------------------
    from .boq import compute_report
    report = compute_report(spec)
    rows = [[r["group"], r["group_name"], f"Rp {r['amount']:,.0f}"] for r in report["by_group"]]
    totals = report["totals"]
    rows.append(["", "SUBTOTAL", f"Rp {totals['subtotal']:,.0f}"])
    rows.append(["", "Overhead & profit", f"Rp {totals['overhead']:,.0f}"])
    rows.append(["", "Kontingensi", f"Rp {totals['contingency']:,.0f}"])
    rows.append(["", f"PPN {spec.cost_policy.get('ppn_pct', 11)}%", f"Rp {totals['ppn']:,.0f}"])
    rows.append(["", "GRAND TOTAL", f"Rp {totals['grand_total_rounded']:,.0f}"])
    _table(msp, 0, y - 800, ["REKAP BIAYA (RAB SEDERHANA)", "Kelompok", "Uraian", "Jumlah"], rows,
           col_widths=[9000, 2000, 9000, 4800], title="REKAP")

    doc.saveas(path)
    return path


def _table(msp, x0, y0, header, rows, col_widths=None, headline=False, title=""):
    ncol = len(header) - 1 if headline else len(header)
    col_widths = col_widths or [4200] * len(header)
    row_h = 420.0
    y = y0
    if headline and title:
        msp.add_text(title, height=TEXT_H_TITLE, dxfattribs={"layer": "A-TEXT-TITLE"}) \
           .set_placement((x0, y + 600), align=TextEntityAlignment.MIDDLE_LEFT)
        y -= row_h * 1.6
    # header
    x = x0
    for i, cell in enumerate(header):
        if headline and i == 0:
            continue
        msp.add_text(str(cell), height=TEXT_H_SMALL, dxfattribs={"layer": "A-TABLE"}) \
           .set_placement((x + 150, y), align=TextEntityAlignment.MIDDLE_LEFT)
        x += col_widths[i]
    total_w = sum(col_widths[:ncol])
    msp.add_line((x0, y - row_h / 2), (x0 + total_w, y - row_h / 2), dxfattribs={"layer": "A-TABLE"})
    y -= row_h
    for row in rows:
        x = x0
        for i, cell in enumerate(row[:ncol]):
            msp.add_text(str(cell), height=TEXT_H_SMALL, dxfattribs={"layer": "A-TABLE"}) \
               .set_placement((x + 150, y), align=TextEntityAlignment.MIDDLE_LEFT)
            x += col_widths[i]
        y -= row_h
    msp.add_line((x0, y + row_h / 2), (x0 + total_w, y + row_h / 2), dxfattribs={"layer": "A-TABLE"})
    for i in range(ncol + 1):
        xx = x0 + sum(col_widths[:i])
        msp.add_line((xx, y0 if not headline else y0 - row_h * 1.6),
                     (xx, y + row_h / 2), dxfattribs={"layer": "A-TABLE"})
    return y

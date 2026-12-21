"""
autogen.modules.jalan
---------------------
Modul jalan raya: pekerjaan tanah (cut & fill), lapis pondasi, perkerasan aspal,
drainase samping, gorong-gorong, dan marka.

Keluaran:
  1. Volume per lapis perkerasan (m3 / m2) untuk BOQ
  2. Neraca galian-timbunan (cut & fill balance) + kebutuhan tanah pinjam/buang
  3. Volume saluran & gorong-gorong
  4. DXF: potongan melintang tipikal + long section galian/timbunan
  5. Elemen BIM (IfcSlab / IfcPipeSegment) untuk lapis & saluran

BATAS YANG JUJUR:
  * alinyemen di sini adalah **tabel stasiun** (STA), bukan desain geometri
    jalan. Lengkung horizontal/vertikal, superelevasi, pelebaran tikungan,
    dan jarak pandang TIDAK dihitung -- itu modul desain geometri jalan
    (road design) yang direncanakan terpisah.
  * luas galian/timbunan per STA berasal dari data ukur/desain yang dimasukkan
    pengguna; modul ini menjumlahkan secara prismoidal, bukan menghitung dari
    model permukaan tanah.
  * tidak ada penentuan tebal perkerasan dari lalu lintas (metode AASHTO/
    MDPJ) -- tebal lapis diambil dari spec hasil desain.
"""

from __future__ import annotations

import json
import os
from typing import Dict, List, Optional

from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(
    kind="jalan",
    label="Jalan Raya & Drainase",
    description="Galian/timbunan, lapis pondasi, aspal, saluran, gorong-gorong, marka.",
    icon="═",
    outputs=["RAB detail", "Neraca cut & fill", "Potongan tipikal DXF", "Long section DXF"],
    notes=["Bukan software desain geometri jalan. Alinyemen berupa tabel STA dari hasil desain."],
    group="sipil",
    version="1.0.0",
    provides={"road_length_m": "panjang jalan (m)"},
    requires=[],
)


def _width(spec_road: Dict, key) -> float:
    base = float(spec_road.get("width_m", 6.0))
    sh = float(spec_road.get("shoulder_left_m", 0)) + float(spec_road.get("shoulder_right_m", 0))
    if isinstance(key, (int, float)):
        return float(key)
    if key in (None, "road", "carriageway"):
        return base
    if key in ("road+shoulder", "full", "corridor"):
        return base + sh
    if key == "shoulder":
        return sh
    try:
        return float(key)
    except (TypeError, ValueError):
        return base


def run(spec_path: str, ratebook, out_dir: Optional[str] = None,
        ctx=None) -> ModuleResult:
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    meta = spec.get("meta", {})
    road = spec.get("road", {})
    L = float(road.get("length_m", 0))
    width = _width(road, "road")
    res = ModuleResult(kind=INFO.kind, label=meta.get("name") or INFO.label,
                       spec_path=spec_path, meta=meta)
    if L <= 0:
        res.errors.append("road.length_m harus > 0.")

    q: List[Quantity] = []
    layer_rows: List[List] = []

    # ------------------------------------------------------- lapis perkerasan
    for lay in spec.get("layers", []):
        lid = lay.get("id", lay.get("boq", "?"))
        w = _width(road, lay.get("width", "road"))
        area = L * w
        code = lay["boq"]
        waste = float(lay.get("waste_pct", 2 if lay.get("thickness_mm") else 0))
        if lay.get("area_based"):
            q.append(Quantity(boq_item=code, qty=area, unit="m2", discipline=INFO.kind,
                              element_id=lid, source_kind="pavement", waste_pct=waste,
                              note=lay.get("name", "lapis permukaan")))
            vol = None
        else:
            t = float(lay.get("thickness_mm", 0)) / 1000.0
            vol = area * t
            q.append(Quantity(boq_item=code, qty=vol, unit="m3", discipline=INFO.kind,
                              element_id=lid, source_kind="pavement", waste_pct=waste,
                              note=f"{lay.get('name', 'lapis')} t={t*1000:g} mm"))
        layer_rows.append([lid, lay.get("name", "-"), lay.get("thickness_mm", "-"),
                           round(w, 2), round(area, 1),
                           round(vol, 2) if vol else "-", waste, code])
        res.elements.append({
            "id": lid, "ifc_class": "IfcSlab", "type": "pavement_layer",
            "name": lay.get("name", lid), "level": "Jalan", "room": "",
            "qty": round(area, 1), "unit": "m2",
            "props": {"Thickness_mm": lay.get("thickness_mm", 0),
                      "Volume_m3": round(vol, 2) if vol else 0,
                      "Width_m": round(w, 2), "Length_m": L},
        })

    # ------------------------------------------------------------- earthwork
    ew = spec.get("earthwork", {})
    seg_rows: List[List] = []
    cut_tot = fill_tot = 0.0
    cum = 0.0
    stations = []
    for seg in ew.get("segments", []):
        s0, s1 = float(seg["from"]), float(seg["to"])
        len_ = s1 - s0
        cut = float(seg.get("cut_m2", 0.0))
        fill = float(seg.get("fill_m2", 0.0))
        v_cut = cut * len_
        v_fill = fill * len_
        cut_tot += v_cut
        fill_tot += v_fill
        net = v_cut - v_fill
        cum += net
        seg_rows.append([f"STA {s0:g}", f"STA {s1:g}", len_, round(cut, 2), round(fill, 2),
                         round(v_cut, 1), round(v_fill, 1), round(net, 1), round(cum, 1)])
        stations.append((s0, s1, cut, fill, net))

    strip = float(ew.get("strip_topsoil_m", 0.0))
    v_strip = L * _width(road, "full") * strip
    if v_strip > 0:
        q.append(Quantity(boq_item="AHSP-JLN-GALIAN", qty=v_strip, unit="m3",
                          discipline=INFO.kind, element_id="EW-STRIP",
                          source_kind="earthwork", waste_pct=0,
                          note=f"stripping top soil {strip*100:.0f} cm"))
    if cut_tot > 0:
        q.append(Quantity(boq_item="AHSP-JLN-GALIAN", qty=cut_tot, unit="m3",
                          discipline=INFO.kind, element_id="EW-CUT", source_kind="earthwork",
                          waste_pct=0, note="galian badan jalan (neraca STA)"))
    if fill_tot > 0:
        q.append(Quantity(boq_item="AHSP-JLN-TIMBUNAN", qty=fill_tot, unit="m3",
                          discipline=INFO.kind, element_id="EW-FILL", source_kind="earthwork",
                          waste_pct=0, note="timbunan badan jalan (neraca STA)"))

    balance = cut_tot - fill_tot
    if ew.get("segments"):
        if balance < 0:
            res.warnings.append(
                f"Defisit timbunan {abs(balance):,.0f} m3 (cut < fill) - perlu tanah pinjam "
                f"dari borrow area/quarry. Belum termasuk biaya angkut.")
        else:
            res.warnings.append(
                f"Surplus galian {balance:,.0f} m3 - perlu disposal/buang. Biaya angkut "
                f"belum dihitung (butuh jarak buang).")

    # ------------------------------------------------------------- drainase
    drain_rows: List[List] = []
    for dr in spec.get("drainage", []):
        did = dr["id"]
        dl = float(dr.get("length_m", L))
        bw = float(dr.get("bottom_width_m", 0.4))
        dep = float(dr.get("depth_m", 0.6))
        wall = float(dr.get("wall_m", 0.1))
        base = float(dr.get("base_m", 0.1))
        conc_m3_per_m = bw * base + 2 * dep * wall
        form_m2_per_m = 2 * dep
        exc_m3_per_m = (bw + 2 * wall) * (dep + base) * float(dr.get("working_space_factor", 1.1))
        q.append(Quantity(boq_item="AHSP-JLN-DRAIN-BETON", qty=conc_m3_per_m * dl, unit="m3",
                          discipline=INFO.kind, element_id=did, source_kind="drainage",
                          waste_pct=3, note=f"saluran {dr.get('type', 'u_ditch')} {dl:g} m"))
        q.append(Quantity(boq_item="AHSP-JLN-DRAIN-BEKISTING", qty=form_m2_per_m * dl, unit="m2",
                          discipline=INFO.kind, element_id=did, source_kind="drainage",
                          waste_pct=3, note="bekisting dinding saluran"))
        q.append(Quantity(boq_item="AHSP-JLN-GALIAN-SALURAN", qty=exc_m3_per_m * dl, unit="m3",
                          discipline=INFO.kind, element_id=did, source_kind="drainage",
                          waste_pct=0, note="galian saluran + ruang kerja"))
        if dr.get("cover") or dr.get("grill"):
            kg = float(dr.get("grill_kg_per_m", 12.0)) * dl
            q.append(Quantity(boq_item="AHSP-JLN-DRAIN-BESI", qty=kg, unit="kg",
                              discipline=INFO.kind, element_id=did, source_kind="drainage",
                              waste_pct=3, note="tutup/grill besi"))
        drain_rows.append([did, dr.get("type", "u_ditch"), dr.get("side", "-"), round(dl, 1),
                           f"{bw:g} x {dep:g}", wall, base,
                           round(conc_m3_per_m * dl, 2), round(form_m2_per_m * dl, 1),
                           round(exc_m3_per_m * dl, 1)])
        res.elements.append({
            "id": did, "ifc_class": "IfcChannel", "type": "drainage",
            "name": f"Saluran {did}", "level": "Jalan", "room": "",
            "qty": round(dl, 1), "unit": "m",
            "props": {"BottomWidth_m": bw, "Depth_m": dep, "Wall_m": wall,
                      "Concrete_m3": round(conc_m3_per_m * dl, 2)},
        })

    for cv in spec.get("culverts", []):
        cid = cv["id"]
        cnt = int(cv.get("count", 1))
        ln = float(cv.get("length_m", 12))
        q.append(Quantity(boq_item="AHSP-JLN-GORONG-BUIS", qty=ln * cnt, unit="m",
                          discipline=INFO.kind, element_id=cid, source_kind="culvert",
                          waste_pct=2, note=f"D{cv.get('dia_mm', 800)} x{cnt}"))
        drain_rows.append([cid, f"gorong-gorong D{cv.get('dia_mm', 800)}", "-",
                           round(ln * cnt, 1), f"D{cv.get('dia_mm', 800)}", "-", "-",
                           "-", "-", "-"])
        res.elements.append({
            "id": cid, "ifc_class": "IfcPipeSegment", "type": "culvert",
            "name": f"Gorong-gorong {cid}", "level": "Jalan", "room": "",
            "qty": round(ln * cnt, 1), "unit": "m",
            "props": {"Dia_mm": cv.get("dia_mm", 800), "Count": cnt, "Length_m": ln},
        })

    # ---------------------------------------------------------------- marka
    mk = spec.get("marking", {})
    marka_area = 0.0
    if mk.get("centerline"):
        marka_area += L * float(mk.get("centerline_width_m", 0.12))
    n_edge = int(mk.get("edge_lines", 0))
    if n_edge:
        marka_area += n_edge * L * float(mk.get("edge_width_m", 0.12))
    if marka_area > 0:
        q.append(Quantity(boq_item="AHSP-JLN-MARKA", qty=marka_area, unit="m2",
                          discipline=INFO.kind, element_id="MK-01", source_kind="marking",
                          waste_pct=3, note="marka jalan thermoplastic"))

    # ---------------------------------------------------- mobilisasi alat
    mobil = float(spec.get("mobilization_days", 0))
    if mobil > 0:
        q.append(Quantity(boq_item="AHSP-JLN-MOBILISASI", qty=mobil, unit="hari-alat",
                          discipline=INFO.kind, element_id="MOB-01", source_kind="prep",
                          waste_pct=0, note="mobilisasi/demobilisasi alat"))

    # ---------------------------------------------------------------- sheet
    res.extras["sheets"] = [
        {
            "title": "Jalan Lapis Perkerasan",
            "note": "Luas & volume per lapis. Lebar 'road+shoulder' berarti termasuk bahu jalan.",
            "headers": ["ID", "Lapis", "Tebal (mm)", "Lebar (m)", "Luas m2", "Volume m3",
                        "Waste %", "Kode AHSP"],
            "rows": layer_rows,
            "widths": [10, 30, 11, 11, 12, 12, 9, 22],
            "qty_cols": [5, 6],
        },
        {
            "title": "Jalan Earthwork",
            "note": "Neraca galian-timbunan per segmen STA. Nilai positif = surplus galian "
                    "(perlu dibuang), negatif = defisit (perlu tanah pinjam).",
            "headers": ["Dari", "Ke", "Panjang (m)", "Cut m2", "Fill m2", "Galian m3",
                        "Timbunan m3", "Net m3", "Kumulatif m3"],
            "rows": seg_rows,
            "widths": [12, 12, 12, 10, 10, 12, 13, 11, 14],
            "qty_cols": [6, 7, 8, 9],
            "total_row": ["", "TOTAL", sum(r[2] for r in seg_rows), "", "",
                          round(cut_tot, 1), round(fill_tot, 1), round(balance, 1), ""],
        },
        {
            "title": "Jalan Drainase",
            "note": "Volume beton saluran = (lantai + 2 dinding) x panjang. Galian termasuk "
                    "ruang kerja 10%.",
            "headers": ["ID", "Tipe", "Sisi", "Panjang (m)", "Dimensi (b x h)", "Tebal dinding",
                        "Tebal lantai", "Beton m3", "Bekisting m2", "Galian m3"],
            "rows": drain_rows,
            "widths": [10, 26, 8, 12, 16, 13, 12, 11, 13, 11],
            "qty_cols": [8, 9, 10],
        },
    ]

    # --------------------------------------------------------------- gambar
    if out_dir:
        for fn, maker in (("jalan-potongan-tipikal.dxf", _draw_cross_section),
                          ("jalan-long-section.dxf", _draw_long_section)):
            try:
                res.drawings.append(maker(spec, stations, os.path.join(out_dir, fn)))
            except Exception as exc:                        # noqa: BLE001
                res.warnings.append(f"Gambar {fn} gagal: {exc}")

    res.quantities = q
    res.provides = {"road_length_m": L}
    res.summary = {
        "length_m": L,
        "width_m": width,
        "area_m2": round(L * width, 1),
        "cut_m3": round(cut_tot, 1),
        "fill_m3": round(fill_tot, 1),
        "balance_m3": round(balance, 1),
        "layers": len(spec.get("layers", [])),
        "drainage_m": round(sum(float(d.get("length_m", L)) for d in spec.get("drainage", [])), 1),
    }
    return res


# ------------------------------------------------------------------ gambar ---

def _draw_cross_section(spec: Dict, stations, path: str) -> str:
    """Potongan melintang tipikal: perkerasan berlapis + saluran + dimensi."""
    import ezdxf
    from ezdxf.enums import TextEntityAlignment

    os.makedirs(os.path.dirname(path), exist_ok=True)
    road = spec.get("road", {})
    w = float(road.get("width_m", 6)) * 1000
    sl = float(road.get("shoulder_left_m", 0)) * 1000
    sr = float(road.get("shoulder_right_m", 0)) * 1000
    layers = [l for l in spec.get("layers", []) if l.get("thickness_mm")]

    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    for name, color in (("JALAN-PERKERASAN", 7), ("JALAN-LAPIS", 1), ("JALAN-TANAH", 8),
                        ("JALAN-SALURAN", 5), ("JALAN-DIM", 3), ("JALAN-TEKS", 4)):
        if name not in doc.layers:
            doc.layers.add(name, color=color)
    msp = doc.modelspace()

    total_w = w + sl + sr
    # tumpuk dari bawah: lapis dengan tebal terbesar biasanya paling bawah
    ordered = list(reversed(layers))       # spec menulis dari atas; gambar dari bawah
    y = 0.0
    legend: List[tuple] = []
    for lay in ordered:
        t = float(lay["thickness_mm"])
        lw = _width(road, lay.get("width", "road")) * 1000
        xa = (total_w - lw) / 2
        msp.add_lwpolyline([(xa, y), (xa + lw, y), (xa + lw, y + t), (xa, y + t)],
                           close=True, dxfattribs={"layer": "JALAN-LAPIS"})
        legend.append((lay.get("id", "?"), t, y + t / 2, xa + lw))
        y += t
    top = y

    # garis tanah asli + bahu
    msp.add_line((-max(sl, 600) - 400, 0), (total_w + 800, 0),
                 dxfattribs={"layer": "JALAN-TANAH"})
    for xx in (0, total_w):
        msp.add_line((xx, 0), (xx, -250), dxfattribs={"layer": "JALAN-TANAH"})
    msp.add_text("MUKA TANAH ASLI", height=70, dxfattribs={"layer": "JALAN-TANAH"}) \
       .set_placement((-max(sl, 600) - 380, -170), align=TextEntityAlignment.LEFT)

    # legenda lapis di kanan (garis penunjuk + teks)
    lx = total_w + 700
    for i, (lid, t, ymid, x_right) in enumerate(legend):
        ty = top - i * 220
        msp.add_line((x_right + 120, ymid), (lx - 60, ty), dxfattribs={"layer": "JALAN-TEKS"})
        msp.add_circle((x_right + 120, ymid), 25, dxfattribs={"layer": "JALAN-TEKS"})
        msp.add_text(f"{lid}  -  {t:g} mm", height=110,
                     dxfattribs={"layer": "JALAN-TEKS"}).set_placement(
            (lx, ty - 40), align=TextEntityAlignment.LEFT)

    # saluran samping kiri (dinding + lantai)
    for dr in spec.get("drainage", []):
        if dr.get("side", "left") != "left":
            continue
        bw = float(dr.get("bottom_width_m", 0.4)) * 1000
        dep = float(dr.get("depth_m", 0.6)) * 1000
        wall = float(dr.get("wall_m", 0.1)) * 1000
        sx = -bw - 2 * wall - 250
        msp.add_lwpolyline([(sx, top - dep), (sx + bw + 2 * wall, top - dep),
                            (sx + bw + 2 * wall, top - dep + wall),
                            (sx + wall + bw, top - dep + wall),
                            (sx + wall + bw, top - wall),
                            (sx + wall, top - wall), (sx + wall, top - dep + wall),
                            (sx, top - dep + wall)], close=True,
                           dxfattribs={"layer": "JALAN-SALURAN"})
        msp.add_text(f"SALURAN {bw:g}x{dep:g}", height=90,
                     dxfattribs={"layer": "JALAN-TEKS"}).set_placement(
            (sx - 60, top - dep - 180), align=TextEntityAlignment.LEFT)

    # dimensi lebar
    dim = msp.add_linear_dim(base=(sl, -700), p1=(sl, 0), p2=(sl + w, 0),
                             override={"dimtxt": 110, "dimasz": 40, "dimexe": 60,
                                       "dimexo": 40, "dimgap": 25, "dimlfac": 1},
                             dxfattribs={"layer": "JALAN-DIM"})
    dim.render()
    dim2 = msp.add_linear_dim(base=(0, -1300), p1=(0, 0), p2=(total_w, 0),
                              override={"dimtxt": 110, "dimasz": 40, "dimexe": 60,
                                        "dimexo": 40, "dimgap": 25, "dimlfac": 1},
                              dxfattribs={"layer": "JALAN-DIM"})
    dim2.render()
    dim3 = msp.add_linear_dim(base=(-max(sl, 500) - 500, 0), p1=(0, 0), p2=(0, top),
                              angle=90,
                              override={"dimtxt": 110, "dimasz": 40, "dimexe": 60,
                                        "dimexo": 40, "dimgap": 25, "dimlfac": 1},
                              dxfattribs={"layer": "JALAN-DIM"})
    dim3.render()

    msp.add_text("POTONGAN MELINTANG TIPIKAL PERKERASAN JALAN", height=200,
                 dxfattribs={"layer": "JALAN-TEKS"}).set_placement(
        (-max(sl, 500) - 500, top + 900), align=TextEntityAlignment.LEFT)
    msp.add_text(f"Lebar badan jalan {w/1000:g} m + bahu {sl/1000:g}/{sr/1000:g} m  |  "
                 f"tebal perkerasan {top:g} mm  |  satuan mm",
                 height=120, dxfattribs={"layer": "JALAN-TEKS"}).set_placement(
        (-max(sl, 500) - 500, top + 620), align=TextEntityAlignment.LEFT)
    msp.add_text("Gambar skematik hasil AutoGen - bukan gambar kerja terperinci",
                 height=80, dxfattribs={"layer": "JALAN-TEKS"}).set_placement(
        (-max(sl, 500) - 500, top + 430), align=TextEntityAlignment.LEFT)
    doc.saveas(path)
    return path


def _draw_long_section(spec: Dict, stations, path: str) -> str:
    import ezdxf
    from ezdxf.enums import TextEntityAlignment

    os.makedirs(os.path.dirname(path), exist_ok=True)
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    for name, color in (("LS-BASELINE", 8), ("LS-CUT", 1), ("LS-FILL", 5),
                        ("LS-TEKS", 4), ("LS-DIM", 3)):
        if name not in doc.layers:
            doc.layers.add(name, color=color)
    msp = doc.modelspace()

    if not stations:
        msp.add_text("Tidak ada data segmen STA", height=200,
                     dxfattribs={"layer": "LS-TEKS"}).set_placement((0, 0))
        doc.saveas(path)
        return path

    total_len = stations[-1][1]
    sx = 2000.0 / max(total_len, 1)          # skala horizontal (mm gambar per m)
    max_area = max(max(s[2], s[3]) for s in stations) or 1.0
    sy = 800.0 / max_area                    # skala vertikal luas (mm per m2)

    msp.add_line((0, 0), (total_len * sx, 0), dxfattribs={"layer": "LS-BASELINE"})

    for (s0, s1, cut, fill, net) in stations:
        xa, xb = s0 * sx, s1 * sx
        hc = cut * sy
        hf = fill * sy
        if hc > 0:
            msp.add_lwpolyline([(xa, 0), (xa, hc), (xb, hc), (xb, 0)], close=True,
                               dxfattribs={"layer": "LS-CUT"})
        if hf > 0:
            msp.add_lwpolyline([(xa, 0), (xa, -hf), (xb, -hf), (xb, 0)], close=True,
                               dxfattribs={"layer": "LS-FILL"})
        msp.add_text(f"STA {s0:g}", height=90, dxfattribs={"layer": "LS-TEKS"}) \
           .set_placement((xa, 160), align=TextEntityAlignment.LEFT)
        if net:
            msp.add_text(f"{net:+,.0f} m3", height=80, dxfattribs={"layer": "LS-TEKS"}) \
               .set_placement(((xa + xb) / 2, (hc if net > 0 else -hf) + 90),
                              align=TextEntityAlignment.MIDDLE_CENTER)

    msp.add_text("LONG SECTION GALIAN (- ke atas) / TIMBUNAN (ke bawah)  |  "
                 "skala H dan V tidak sama", height=140,
                 dxfattribs={"layer": "LS-TEKS"}).set_placement(
        (0, 900), align=TextEntityAlignment.LEFT)
    doc.saveas(path)
    return path

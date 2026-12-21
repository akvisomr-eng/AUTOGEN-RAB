"""
autogen.modules.jembatan
------------------------
Modul jembatan: bangunan atas sederhana (plat lantai + girder prategang/PCI),
bangunan bawah (abutment, pilar), pondasi tiang pancang, perletakan, siar muai,
railing, waterproofing, dan lapis aus.

Keluaran:
  1. Volume beton per komponen + bekisting + berat besi
  2. Kebutuhan girder (bh), strand (kg), tiang pancang (m), bearing (bh)
  3. DXF: potongan memanjang & melintang jembatan
  4. Rekap berat total untuk cek kebutuhan crane

BATAS YANG JUJUR:
  * tidak menghitung kapasitas lentur/geser, jumlah strand, atau jarak girder
    optimal -- itu hasil desain insinyur jembatan
  * tidak menangani geometri kompleks: jembatan miring (skew), lengkung
    horizontal, jembatan cable-stayed/arch, dan pondasi dalam non-pancang
    (bor pile dengan analisis daya dukung) berada di luar modul
  * daya dukung tiang (kalendering/PDA) tidak dihitung; kedalaman tiang
    diambil dari spec
"""

from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Optional

from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(
    kind="jembatan",
    label="Jembatan (Atas & Bawah)",
    description="Plat lantai, girder PC, abutment, pilar, tiang pancang, perletakan, railing.",
    icon="⌒",
    outputs=["RAB detail", "Rekap berat komponen", "Potongan memanjang & melintang DXF"],
    notes=["Bangunan atas sederhana. Analisis struktur & geometri kompleks di luar cakupan."],
    group="sipil",
    version="1.0.0",
    provides={"bridge_deck_area_m2": "luas lantai jembatan (m2)"},
    requires=[],
)

KG_PER_M = lambda d: 0.006165 * d * d


def run(spec_path: str, ratebook, out_dir: Optional[str] = None,
        ctx=None) -> ModuleResult:
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    meta = spec.get("meta", {})
    br = spec.get("bridge", {})
    span = float(br.get("span_m", 0))
    width = float(br.get("width_m", 8.0))
    deck_t = float(br.get("deck_thickness_mm", 250)) / 1000.0
    sidewalk = float(br.get("sidewalk_m", 0.0))

    res = ModuleResult(kind=INFO.kind, label=meta.get("name") or INFO.label,
                       spec_path=spec_path, meta=meta)
    if span <= 0:
        res.errors.append("bridge.span_m harus > 0.")
    if width <= 0:
        res.errors.append("bridge.width_m harus > 0.")

    q: List[Quantity] = []
    rekap: List[List] = []

    def add(code: str, qty: float, unit: str, eid: str, kind: str, note: str,
            waste: float = 2.0):
        if qty > 0:
            q.append(Quantity(boq_item=code, qty=qty, unit=unit, discipline=INFO.kind,
                              element_id=eid, source_kind=kind, note=note,
                              waste_pct=waste))

    # ------------------------------------------------------- bangunan atas
    deck_area = span * (width + 2 * sidewalk)
    deck_vol = span * width * deck_t
    deck_rebar = float(br.get("deck_rebar_kg_m3", 120)) * deck_vol
    add("AHSP-JBT-BETON", deck_vol, "m3", "DECK", "concrete",
        f"plat lantai t={deck_t*1000:.0f} mm")
    add("AHSP-JBT-BESI", deck_rebar, "kg", "DECK", "rebar", "pembesian plat lantai")
    add("AHSP-JBT-BEKISTING", span * width, "m2", "DECK", "formwork",
        "bekisting bawah plat lantai")

    n_girder = int(br.get("girder_count", 5))
    girder_len = float(br.get("girder_length_m", span))
    girder_area = float(br.get("girder_section_area_m2", 0.0))
    if girder_area <= 0:
        # pendekatan penampang PC-I dari tinggi & lebar atas/bawah
        h = float(br.get("girder_height_mm", 1500)) / 1000.0
        bw = float(br.get("girder_web_mm", 200)) / 1000.0
        tf = float(br.get("girder_flange_mm", 600)) / 1000.0
        girder_area = bw * (h - 2 * 0.15) + 2 * tf * 0.15
    girder_vol = n_girder * girder_len * girder_area
    add("AHSP-JBT-GIRDER-PC", girder_vol, "m3", "GIRDER", "concrete",
        f"{n_girder} girder PC-I, L={girder_len:g} m", waste=1.0)

    n_diafragma = max(0, int(math.ceil(span / 6.0)) - 1) * n_girder
    diaf_vol = n_diafragma * float(br.get("diaphragm_volume_m3", 0.28))
    add("AHSP-JBT-BETON", diaf_vol, "m3", "DIAFRAGMA", "concrete",
        f"{n_diafragma} diafragma")
    add("AHSP-JBT-BESI", diaf_vol * 150, "kg", "DIAFRAGMA", "rebar", "pembesian diafragma")

    # ------------------------------------------------------ bangunan bawah
    bawah_rows = []
    for ab in spec.get("abutments", []) + spec.get("piers", []):
        aid = ab["id"]
        w = float(ab.get("width_m", width))
        hh = float(ab.get("wall_height_m", 6.0))
        tw = float(ab.get("wall_thickness_m", 1.0))
        fl = float(ab.get("footing_length_m", 6.0))
        fw = float(ab.get("footing_width_m", w))
        ft = float(ab.get("footing_thickness_m", 1.2))
        wing = ab.get("wing_wall") or {}
        v_wall = w * hh * tw
        v_foot = fl * fw * ft
        v_wing = 0.0
        if wing:
            wl = float(wing.get("length_m", 3.0))
            wh = float(wing.get("height_m", hh))
            wt = float(wing.get("thickness_m", 0.4))
            v_wing = 2 * wl * wh * wt / 2.0        # trapesium (rata-rata setengah)
        vol = v_wall + v_foot + v_wing
        form = (2 * (w + tw) * hh) + (2 * (fl + fw) * ft) + (2 * (wl if wing else 0) * 0)
        form = 2 * (w + tw) * hh + 2 * (fl + fw) * ft
        ratio = float(ab.get("rebar_kg_m3", 140))
        add("AHSP-JBT-BETON", vol, "m3", aid, "concrete",
            f"{ab.get('type', 'abutment')} {w:g}x{hh:g}x{tw:g} m")
        add("AHSP-JBT-BEKISTING", form, "m2", aid, "formwork", f"bekisting {aid}")
        add("AHSP-JBT-BESI", vol * ratio, "kg", aid, "rebar",
            f"pembesian {aid} ({ratio:g} kg/m3)")

        pile = ab.get("pile") or {}
        if pile:
            pc = int(pile.get("count", 0))
            pd = float(pile.get("depth_m", 0))
            add("AHSP-JBT-PANCANG", pc * pd, "m", aid, "pile",
                f"{pc} titik x {pd:g} m D{pile.get('dia_mm', 400)}", waste=0)
            bawah_rows.append([aid, ab.get("type", "abutment"), round(vol, 2),
                               round(form, 1), round(vol * ratio, 1),
                               f"{pc} x {pd:g} m"])
        else:
            bawah_rows.append([aid, ab.get("type", "abutment"), round(vol, 2),
                               round(form, 1), round(vol * ratio, 1), "-"])

    # ---------------------------------------------------- perletakan & siar
    n_bearing = int(br.get("bearing_count", n_girder * 2))
    add("AHSP-JBT-BEARING", n_bearing, "bh", "BEARING", "bearing",
        f"{n_bearing} elastomer bearing pad", waste=0)
    n_joint = int(spec.get("finishing", {}).get("expansion_joint_count", 2))
    add("AHSP-JBT-EXPANSION", n_joint * (width + 2 * sidewalk), "m", "EXPJ", "joint",
        f"{n_joint} siar muai", waste=0)

    # ------------------------------------------------------------- finishing
    fin = spec.get("finishing", {})
    rail_len = float(fin.get("railing_m", 2 * span))
    add("AHSP-JBT-RAILING", rail_len, "m", "RAIL", "finishing", "railing 2 sisi", waste=2)
    wp_area = float(fin.get("waterproofing_m2", deck_area))
    add("AHSP-JBT-WATERPROOF", wp_area, "m2", "WP", "finishing", "waterproofing lantai")
    asph_area = float(fin.get("asphalt_m2", span * (width + 2 * sidewalk)))
    add("AHSP-JBT-ASPAL", asph_area, "m2", "ASPAL", "finishing",
        "lapis aus aspal 5 cm")

    # -------------------------------------------------- berat untuk crane
    total_conc = deck_vol + girder_vol + diaf_vol + sum(
        float(r[2]) for r in bawah_rows)
    berat_beton = total_conc * 2400.0
    berat_girder_unit = girder_vol / max(1, n_girder) * 2400.0
    if berat_girder_unit > 60000:
        res.warnings.append(
            f"Berat girder {berat_girder_unit/1000:.0f} ton/unit - perlu crane > 80 ton "
            f"atau metode erection khusus.")
    if span > 45:
        res.warnings.append(
            f"Bentang {span:g} m > 45 m: girder PC-I tunggal biasanya tidak ekonomis; "
            f"pertimbangkan segmental box/cable-stayed (di luar modul ini).")

    res.extras["sheets"] = [
        {
            "title": "Jembatan Rekap Komponen",
            "note": "Volume beton, bekisting, besi, dan tiang pancang per komponen. "
                    "Berat beton dihitung 2,4 t/m3 untuk perencanaan angkat.",
            "headers": ["Komponen", "Jenis", "Beton m3", "Bekisting m2", "Besi kg",
                        "Tiang pancang"],
            "rows": bawah_rows + [
                ["DECK", "plat lantai", round(deck_vol, 2), round(span * width, 1),
                 round(deck_rebar, 1), "-"],
                ["GIRDER", f"{n_girder} bh PC-I", round(girder_vol, 2), "-",
                 f"{float(br.get('prestress_kg_total', girder_vol*105)):.0f}", "-"],
                ["DIAFRAGMA", f"{n_diafragma} bh", round(diaf_vol, 2), "-",
                 round(diaf_vol * 150, 1), "-"],
            ],
            "widths": [14, 18, 12, 13, 12, 16],
            "qty_cols": [3, 4, 5],
            "total_row": ["TOTAL", "", round(total_conc, 2), "", "", ""],
        }
    ]

    if out_dir:
        for fn, maker in (("jembatan-longitudinal.dxf", _draw_longitudinal),
                          ("jembatan-cross-section.dxf", _draw_cross)):
            try:
                res.drawings.append(maker(spec, os.path.join(out_dir, fn)))
            except Exception as exc:                       # noqa: BLE001
                res.warnings.append(f"Gambar {fn} gagal: {exc}")

    res.elements = [
        {"id": "DECK", "ifc_class": "IfcSlab", "type": "bridge_deck", "name": "Plat lantai",
         "level": "Jembatan", "room": "", "qty": round(deck_vol, 2), "unit": "m3",
         "props": {"Thickness_mm": deck_t * 1000, "Area_m2": round(deck_area, 1)}},
        {"id": "GIRDER", "ifc_class": "IfcBeam", "type": "girder_pc", "name": "Girder PC",
         "level": "Jembatan", "room": "", "qty": round(girder_vol, 2), "unit": "m3",
         "props": {"Count": n_girder, "Length_m": girder_len}},
    ]
    for ab in spec.get("abutments", []) + spec.get("piers", []):
        res.elements.append({
            "id": ab["id"], "ifc_class": "IfcFooting" if "pile" in ab else "IfcWall",
            "type": ab.get("type", "abutment"), "name": ab.get("name", ab["id"]),
            "level": "Jembatan", "room": "", "qty": 1, "unit": "unit",
            "props": {"WallHeight_m": ab.get("wall_height_m", 0)}})

    res.quantities = q
    res.provides = {"bridge_deck_area_m2": round(deck_area, 2)}
    res.summary = {
        "span_m": span, "width_m": width, "deck_area_m2": round(deck_area, 1),
        "concrete_m3": round(total_conc, 2), "girder_count": n_girder,
        "steel_kg": round(sum(x.qty for x in q if x.boq_item == "AHSP-JBT-BESI"), 0),
        "piles_m": round(sum(x.qty for x in q if x.boq_item == "AHSP-JBT-PANCANG"), 0),
        "weight_ton": round(berat_beton / 1000.0, 1),
        "girder_weight_ton": round(berat_girder_unit / 1000.0, 1),
    }
    return res


# ------------------------------------------------------------------ gambar ---

def _draw_longitudinal(spec: Dict, path: str) -> str:
    import ezdxf
    from ezdxf.enums import TextEntityAlignment

    os.makedirs(os.path.dirname(path), exist_ok=True)
    br = spec.get("bridge", {})
    span = float(br.get("span_m", 30)) * 1000
    deck_t = float(br.get("deck_thickness_mm", 250))
    gh = float(br.get("girder_height_mm", 1500))

    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    for name, color in (("JBT-DECK", 7), ("JBT-GIRDER", 1), ("JBT-PIER", 5),
                        ("JBT-PILE", 8), ("JBT-TEKS", 4), ("JBT-DIM", 3)):
        if name not in doc.layers:
            doc.layers.add(name, color=color)
    msp = doc.modelspace()

    ab = (spec.get("abutments") or [{}])[0]
    hh = float(ab.get("wall_height_m", 6.0)) * 1000
    pile_d = 18000.0
    y0 = -hh - pile_d

    # abutment kiri & kanan
    for x in (0, span):
        msp.add_lwpolyline([(x, y0), (x, -pile_d), (x + 1000, -pile_d), (x + 1000, y0)],
                           close=True, dxfattribs={"layer": "JBT-PIER"})
        # tiang pancang
        for i in range(2):
            px = x + 250 + i * 500
            msp.add_line((px, -pile_d), (px, -pile_d - 2000),
                         dxfattribs={"layer": "JBT-PILE"})

    # girder + deck
    msp.add_lwpolyline([(0, -gh), (span, -gh), (span, 0), (0, 0)], close=True,
                       dxfattribs={"layer": "JBT-GIRDER"})
    msp.add_lwpolyline([(0, 0), (span, 0), (span, deck_t), (0, deck_t)], close=True,
                       dxfattribs={"layer": "JBT-DECK"})
    msp.add_text(f"GIRDER PC-I h={gh:g} mm", height=250,
                 dxfattribs={"layer": "JBT-TEKS"}).set_placement(
        (span / 2, -gh / 2), align=TextEntityAlignment.MIDDLE_CENTER)
    msp.add_text(f"PLAT LANTAI t={deck_t:g} mm", height=200,
                 dxfattribs={"layer": "JBT-TEKS"}).set_placement(
        (span / 2, deck_t + 300), align=TextEntityAlignment.MIDDLE_CENTER)

    dim = msp.add_linear_dim(base=(0, deck_t + 1200), p1=(0, deck_t), p2=(span, deck_t),
                             override={"dimtxt": 300, "dimasz": 120, "dimlfac": 1,
                                       "dimexe": 200, "dimgap": 80},
                             dxfattribs={"layer": "JBT-DIM"})
    dim.render()
    msp.add_text(f"POTONGAN MEMANJANG JEMBATAN - bentang {span/1000:g} m "
                 f"(gambar skematik, bukan gambar kerja)", height=300,
                 dxfattribs={"layer": "JBT-TEKS"}).set_placement(
        (0, deck_t + 2000), align=TextEntityAlignment.LEFT)
    doc.saveas(path)
    return path


def _draw_cross(spec: Dict, path: str) -> str:
    import ezdxf
    from ezdxf.enums import TextEntityAlignment

    os.makedirs(os.path.dirname(path), exist_ok=True)
    br = spec.get("bridge", {})
    width = float(br.get("width_m", 8)) * 1000
    sw = float(br.get("sidewalk_m", 0)) * 1000
    n = int(br.get("girder_count", 5))
    deck_t = float(br.get("deck_thickness_mm", 250))
    gh = float(br.get("girder_height_mm", 1500))
    gw = float(br.get("girder_bottom_width_mm", 600))

    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    for name, color in (("JBT-DECK", 7), ("JBT-GIRDER", 1), ("JBT-TEKS", 4),
                        ("JBT-DIM", 3)):
        if name not in doc.layers:
            doc.layers.add(name, color=color)
    msp = doc.modelspace()

    total_w = width + 2 * sw
    msp.add_lwpolyline([(0, 0), (total_w, 0), (total_w, deck_t), (0, deck_t)], close=True,
                       dxfattribs={"layer": "JBT-DECK"})
    for i in range(n):
        cx = sw + (width * (i + 0.5) / n)
        msp.add_lwpolyline([(cx - gw / 2, -gh), (cx + gw / 2, -gh),
                            (cx + gw / 2, 0), (cx - gw / 2, 0)], close=True,
                           dxfattribs={"layer": "JBT-GIRDER"})
        msp.add_text("GIRDER", height=120, dxfattribs={"layer": "JBT-TEKS"}) \
           .set_placement((cx, -gh / 2), align=TextEntityAlignment.MIDDLE_CENTER)
    msp.add_text(f"POTONGAN MELINTANG - lebar {width/1000:g} m + trotoar {sw/1000:g} m, "
                 f"{n} girder", height=220, dxfattribs={"layer": "JBT-TEKS"}) \
       .set_placement((0, deck_t + 500), align=TextEntityAlignment.LEFT)
    dim = msp.add_linear_dim(base=(0, -gh - 600), p1=(0, -gh), p2=(total_w, -gh),
                             override={"dimtxt": 150, "dimasz": 70, "dimlfac": 1,
                                       "dimexe": 120, "dimgap": 40},
                             dxfattribs={"layer": "JBT-DIM"})
    dim.render()
    doc.saveas(path)
    return path

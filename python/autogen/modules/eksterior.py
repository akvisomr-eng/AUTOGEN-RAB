"""
autogen.modules.eksterior
-------------------------
Modul eksterior: atap (rangka + penutup + talang + lisplang), fasad (plester +
cat), hardscape (paving, kanstin, carport/kanopi), pagar, dan lanskap.

Integrasi otomatis:
  * BUTUH port `rooms` (dari modul interior atau blok `model` manifest) untuk
    menurunkan denah lantai → luas atap, keliling fasad, panjang talang.
  * MENYEDIAKAN `roof_area_m2` yang dipakai modul plumbing untuk menghitung
    roof drain dan modul sipil tidak perlu menebak.

Kalau port tidak tersedia, modul memakai angka dari spec sendiri dan mencatat
tingkat keyakinan "asumsi" di jejak audit.
"""

from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Optional

from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(
    kind="eksterior",
    label="Eksterior, Atap & Lanskap",
    description="Rangka & penutup atap, talang, fasad, paving, pagar, taman, kanopi.",
    icon="⌂",
    group="arsitektur",
    version="1.0.0",
    outputs=["RAB detail", "Rekap luas atap & fasad", "Volume hardscape"],
    notes=["Luas atap & fasad diturunkan dari data ruang (integrasi), bukan ditebak."],
    provides={"roof_area_m2": "luas bidang atap miring (m2)",
              "facade_area_m2": "luas dinding luar bersih bukaan (m2)"},
    requires=["rooms"],
)

ROOF_MATERIAL_CODE = {
    "genteng": "AHSP-EXT-ATAP-GENTENG", "genteng_beton": "AHSP-EXT-ATAP-GENTENG",
    "metal": "AHSP-EXT-ATAP-METAL", "metal_sheet": "AHSP-EXT-ATAP-METAL",
    "seng": "AHSP-EXT-ATAP-METAL",
}


def run(spec_path: str, ratebook, out_dir: Optional[str] = None, ctx=None) -> ModuleResult:
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    meta = spec.get("meta", {})
    roof = spec.get("roof", {}) or {}
    facade = spec.get("facade", {}) or {}
    hard = spec.get("hardscape", {}) or {}
    fence = spec.get("fence", {}) or {}
    land = spec.get("landscape", {}) or {}

    res = ModuleResult(kind=INFO.kind, label=meta.get("name") or INFO.label,
                       spec_path=spec_path, meta=meta)
    q: List[Quantity] = []

    def add(code, qty, unit, eid, kind, note, waste=3.0):
        if qty > 0:
            q.append(Quantity(boq_item=code, qty=qty, unit=unit, discipline=INFO.kind,
                              element_id=eid, source_kind=kind, note=note,
                              waste_pct=waste))

    # ------------------------------------------------ denah dari integrasi
    floor_area = float(spec.get("building_footprint_m2", 0) or 0)
    perimeter = float(spec.get("building_perimeter_m", 0) or 0)
    floors = 1
    src_note = "spec"
    if ctx is not None:
        rooms, ok = ctx.consume("rooms", "eksterior", rule="rooms → luas atap & fasad",
                                detail="data ruang dipakai untuk menurunkan luas atap, "
                                       "keliling fasad, dan panjang talang",
                                confidence="tinggi")
        if ok and rooms:
            ctx.events[-1].qty = float(len(rooms))
            ctx.events[-1].unit = "ruang"
            area = sum(float(r.get("area_m2", 0) or 0) for r in rooms)
            levels = {r.get("level", "") for r in rooms if r.get("level")}
            floors = max(1, len(levels))
            floor_area = area / floors
            perimeter = 4 * math.sqrt(floor_area) if floor_area > 0 else perimeter
            src_note = f"integrasi rooms ({len(rooms)} ruang, {floors} lantai)"
            if not spec.get("building_footprint_m2"):
                res.warnings.append(
                    f"Luas lantai diambil dari modul interior ({floor_area:.1f} m2/lantai). "
                    f"Kalau denah bukan persegi, isi 'building_perimeter_m' di spec eksterior.")

    if floor_area <= 0:
        res.errors.append("Luas bangunan tidak diketahui: isi 'building_footprint_m2' di spec "
                          "atau jalankan modul interior lebih dulu.")

    # ---------------------------------------------------------------- atap
    overhang = float(roof.get("overhang_m", 0.6))
    slope = float(roof.get("slope_deg", 30))
    slope_factor = 1.0 / max(0.35, math.cos(math.radians(min(slope, 60))))
    roof_area = float(roof.get("area_m2") or 0)
    if roof_area <= 0 and floor_area > 0:
        side = math.sqrt(floor_area)
        roof_area = (side + 2 * overhang) ** 2 * slope_factor
    roof_area *= float(spec.get("roof_units_factor", 1.0))

    if roof_area > 0:
        add("AHSP-EXT-RANGKA-ATAP", roof_area, "m2", "RF-01", "roof",
            f"rangka atap {roof.get('structure', 'baja ringan')}, luas bidang {roof_area:.1f} m2",
            waste=4)
        code = ROOF_MATERIAL_CODE.get(str(roof.get("material", "genteng")).lower(),
                                      "AHSP-EXT-ATAP-GENTENG")
        add(code, roof_area, "m2", "RF-02", "roof",
            f"penutup atap {roof.get('material', 'genteng')}, kemiringan {slope:g}°", waste=5)
        # talang & lisplang mengikuti keliling + overstek
        gut = float(roof.get("gutter_m") or 0)
        if gut <= 0 and perimeter > 0:
            gut = perimeter + 4 * overhang * 2
        add("AHSP-EXT-TALANG", gut, "m", "RF-03", "roof", "talang & pipa tegak", waste=4)
        add("AHSP-EXT-LISPLANG", gut, "m", "RF-04", "roof", "lisplang tepi atap", waste=4)

    # --------------------------------------------------------------- fasad
    f_height = float(facade.get("height_m") or 0)
    if f_height <= 0:
        f_height = 3.2 * max(1, floors)
    openings = float(facade.get("openings_m2") or 0)
    facade_area = perimeter * f_height - openings
    if facade_area > 0:
        add("AHSP-EXT-ACI-FASAD", facade_area, "m2", "FC-01", "facade",
            f"plester+aci fasad (keliling {perimeter:.1f} m × tinggi {f_height:.1f} m − "
            f"bukaan {openings:.1f} m2)", waste=5)
        add("AHSP-EXT-CAT-FASAD", facade_area, "m2", "FC-02", "facade",
            f"cat fasad {int(facade.get('coats', 2))} lapis", waste=6)

    # ------------------------------------------------------------ hardscape
    if float(hard.get("driveway_m2", 0) or 0) > 0:
        add("AHSP-EXT-PAVING", float(hard["driveway_m2"]), "m2", "HS-01", "hardscape",
            "paving driveway", waste=5)
    if float(hard.get("paving_m2", 0) or 0) > 0:
        add("AHSP-EXT-PAVING", float(hard["paving_m2"]), "m2", "HS-02", "hardscape",
            "paving halaman", waste=5)
    if float(hard.get("kanstin_m", 0) or 0) > 0:
        add("AHSP-EXT-KANSTIN", float(hard["kanstin_m"]), "m", "HS-03", "hardscape",
            "kanstin pengunci paving", waste=4)
    carport = hard.get("carport") or {}
    if float(carport.get("area_m2", 0) or 0) > 0:
        add("AHSP-EXT-KANOPI", float(carport["area_m2"]), "m2", "CP-01", "hardscape",
            f"carport {carport.get('material', 'polycarbonate')}", waste=5)

    # --------------------------------------------------------------- pagar
    if fence and float(fence.get("length_m", 0) or 0) > 0:
        f_area = float(fence["length_m"]) * float(fence.get("height_m", 2.0))
        add("AHSP-EXT-PAGAR-BATA", f_area, "m2", "PG-01", "fence",
            f"pagar {fence.get('type', 'bata')} {fence['length_m']:g} m × "
            f"{fence.get('height_m', 2.0):g} m", waste=4)

    # ------------------------------------------------------------- lanskap
    if float(land.get("garden_m2", 0) or 0) > 0:
        add("AHSP-EXT-TAMAN", float(land["garden_m2"]), "m2", "LS-01", "landscape",
            "taman: top soil + rumput + tanaman", waste=5)

    res.quantities = q
    res.provides = {"roof_area_m2": round(roof_area, 2),
                    "facade_area_m2": round(max(0.0, facade_area), 2)}
    res.summary = {
        "roof_area_m2": round(roof_area, 1),
        "roof_material": roof.get("material", "-"),
        "facade_area_m2": round(max(0.0, facade_area), 1),
        "perimeter_m": round(perimeter, 1),
        "hardscape_m2": round(float(hard.get("driveway_m2", 0) or 0)
                              + float(hard.get("paving_m2", 0) or 0), 1),
        "sumber_denah": src_note,
    }
    res.elements = [{
        "id": "RF-01", "ifc_class": "IfcRoof", "type": "roof", "name": "Atap",
        "level": "Atap", "room": "", "qty": round(roof_area, 2), "unit": "m2",
        "props": {"Material": roof.get("material", "-"), "Slope_deg": slope},
    }, {
        "id": "FC-01", "ifc_class": "IfcCovering", "type": "facade", "name": "Fasad",
        "level": "-", "room": "", "qty": round(max(0.0, facade_area), 2), "unit": "m2",
        "props": {"Height_m": f_height, "Openings_m2": openings},
    }]
    res.extras["sheets"] = [{
        "title": "Eksterior Rekap",
        "note": f"Sumber data denah: {src_note}. Luas atap memakai faktor kemiringan "
                f"1/cos({slope:g}°) = {slope_factor:.2f}.",
        "headers": ["Komponen", "Nilai", "Satuan"],
        "rows": [["Luas lantai rata-rata", round(floor_area, 2), "m2"],
                 ["Keliling bangunan", round(perimeter, 2), "m"],
                 ["Luas bidang atap", round(roof_area, 2), "m2"],
                 ["Luas fasad bersih bukaan", round(max(0.0, facade_area), 2), "m2"],
                 ["Panjang talang", round(float(roof.get("gutter_m") or 0) or
                                          (perimeter + 8 * overhang), 2), "m"],
                 ["Jumlah lantai", floors, "lantai"]],
        "widths": [34, 14, 10], "qty_cols": [2],
    }]
    return res

"""
autogen.modules.elektrikal
--------------------------
Modul elektrikal: titik lampu, saklar, stop kontak, panel, feeder, pentanahan,
penangkal petir.

INTI INTEGRASI: jumlah titik penerangan & daya diturunkan dari **fungsi dan
luas setiap ruang** (port `rooms`). Kamar tidur 16 m2 → 2 titik lampu; dapur
9 m2 → 2 titik + 4 stop kontak; kamar mandi → 1 titik + 1 stop kontak.

Beban tersambung dihitung dari jumlah titik dan dikembalikan sebagai port
`connected_load_va` (dipakai untuk memilih kapasitas panel / laporan).
"""

from __future__ import annotations

import json
import math
from typing import Dict, List, Optional

from ..core.integration import IntegrationEvent
from ..core.model import ROOM_LIGHT_DENSITY
from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(
    kind="elektrikal",
    label="Elektrikal & Penerangan",
    description="Titik lampu, saklar, stop kontak, panel, feeder, grounding, penangkal petir.",
    icon="⚡",
    group="mep",
    version="1.0.0",
    outputs=["RAB detail", "Rekap titik per ruang", "Beban tersambung (VA)"],
    notes=["Jumlah titik dihitung dari fungsi & luas ruang; bukan desain instalasi."],
    provides={"connected_load_va": "beban tersambung (VA)",
              "light_points": "jumlah titik lampu"},
    requires=["rooms"],
)

# stop kontak per fungsi ruang (bisa dioverride di spec)
DEFAULT_OUTLETS = {
    "living": 4, "family": 3, "bedroom": 3, "dining": 2, "kitchen": 4,
    "bathroom": 1, "garage": 2, "terrace": 1, "office": 3, "service": 2,
    "laundry": 2,
}


def run(spec_path: str, ratebook, out_dir: Optional[str] = None, ctx=None) -> ModuleResult:
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    meta = spec.get("meta", {})
    points = spec.get("points", {}) or {}
    panel = spec.get("panel", {}) or {}
    prot = spec.get("protection", {}) or {}
    load = spec.get("load", {}) or {}

    density_scale = float(points.get("light_density_scale", 1.0) or 1.0)
    area_per_point = float(points.get("area_per_light_point_m2", 9.0) or 9.0)
    outlets_cfg = {**DEFAULT_OUTLETS, **(points.get("outlets_per_function") or {})}
    va_light = float(load.get("va_per_light_point", 60) or 60)
    va_outlet = float(load.get("va_per_outlet", 200) or 200)

    res = ModuleResult(kind=INFO.kind, label=meta.get("name") or INFO.label,
                       spec_path=spec_path, meta=meta)
    q: List[Quantity] = []

    def add(code, qty, unit, eid, kind, note, waste=0.0):
        if qty > 0:
            q.append(Quantity(boq_item=code, qty=qty, unit=unit, discipline=INFO.kind,
                              element_id=eid, source_kind=kind, note=note,
                              waste_pct=waste))

    # ------------------------------------------------------- ruang (integrasi)
    rooms: List[Dict] = []
    source = "spec"
    if ctx is not None:
        data, ok = ctx.consume(
            "rooms", "elektrikal", rule="rooms → titik lampu & stop kontak",
            detail="fungsi dan luas setiap ruang menentukan jumlah titik penerangan "
                   "dan stop kontak",
            confidence="tinggi")
        if ok and data:
            ctx.events[-1].qty = float(len(data))
            ctx.events[-1].unit = "ruang"
            rooms = list(data)
            source = f"integrasi rooms ({len(rooms)} ruang)"

    if not rooms:
        assumed_rooms = int(spec.get("assumed_rooms", 0) or 0)
        assumed_area = float(spec.get("assumed_area_per_room_m2", 12) or 12)
        if assumed_rooms:
            rooms = [{"id": f"AR{i + 1}", "name": f"Ruang asumsi {i + 1}",
                      "function": "living", "area_m2": assumed_area}
                     for i in range(assumed_rooms)]
            source = f"asumsi spec ({assumed_rooms} ruang)"
            res.warnings.append(
                "Data ruang tidak tersedia; jumlah titik memakai asumsi spec. "
                "Jalankan modul interior lebih dulu agar otomatis.")
        else:
            res.errors.append("Tidak ada data ruang: jalankan modul interior atau isi "
                              "'assumed_rooms' di spec elektrikal.")

    rows = []
    total_light = total_outlet = total_switch = 0
    per_room_detail = []
    for r in rooms:
        fn = r.get("function", "living")
        area = float(r.get("area_m2", 0) or 0)
        dens = ROOM_LIGHT_DENSITY.get(fn, 1.0) * density_scale
        n_light = max(1, int(round(area / area_per_point * dens))) if area > 0 else 1
        n_outlet = int(outlets_cfg.get(fn, 2))
        n_switch = max(1, int(math.ceil(n_light / 3)))
        total_light += n_light
        total_outlet += n_outlet
        total_switch += n_switch
        per_room_detail.append([r.get("name", r.get("id", "")), fn, round(area, 1),
                                n_light, n_outlet, n_switch])

    add("AHSP-EL-TITIK-LAMPU", total_light, "titik", "EL-LAMPU", "lighting",
        f"{total_light} titik dari {len(rooms)} ruang (≈1 titik/{area_per_point:g} m2 "
        f"× faktor fungsi)", waste=1)
    add("AHSP-EL-STOPKONTAK", total_outlet, "titik", "EL-OUTLET", "power",
        f"{total_outlet} stop kontak sesuai fungsi ruang", waste=1)
    add("AHSP-EL-SAKLAR", total_switch, "titik", "EL-SAKLAR", "lighting",
        f"{total_switch} saklar (1 per 3 titik lampu)", waste=1)

    # ------------------------------------------------------------------ panel
    n_groups = int(panel.get("groups", 0) or 0)
    if n_groups <= 0:
        n_groups = max(4, int(math.ceil((total_light + total_outlet) / 8.0)))
    add("AHSP-EL-PANEL", 1, "unit", "EL-PANEL", "panel",
        f"panel {n_groups} grup (otomatis dari {total_light + total_outlet} titik)")

    feeder = float(panel.get("feeder_m", 0) or 0)
    if feeder <= 0:
        feeder = 15 + 2 * n_groups
    add("AHSP-EL-KABEL-FEEDER", feeder, "m", "EL-FEEDER", "cable",
        f"feeder panel, {n_groups} grup", waste=5)

    # ------------------------------------------------------------ proteksi
    add("AHSP-EL-GROUNDING", int(prot.get("grounding", 1) or 0), "unit", "EL-GND",
        "protection", "pentanahan")
    if prot.get("lightning") or prot.get("penangkal_petir"):
        add("AHSP-EL-PETIR", 1, "unit", "EL-PETIR", "protection", "penangkal petir")

    if ctx is not None:
        ctx.events.append(IntegrationEvent(
            rule="rooms → titik listrik", source=ctx.provider("rooms") or "interior",
            target="elektrikal",
            detail=f"{total_light} titik lampu + {total_outlet} stop kontak + "
                   f"{total_switch} saklar dari {len(rooms)} ruang",
            qty=total_light + total_outlet + total_switch, unit="titik",
            confidence="sedang",
            boq_items=["AHSP-EL-TITIK-LAMPU", "AHSP-EL-STOPKONTAK", "AHSP-EL-SAKLAR"]))

    va = total_light * va_light + total_outlet * va_outlet
    if va > 0:
        res.warnings.append(
            f"Beban tersambung ≈ {va:,.0f} VA → pemutus utama {math.ceil(va / 220 / 5) * 5} A "
            f"(estimasi kasar, bukan perhitungan instalasi).")

    res.quantities = q
    res.provides = {"connected_load_va": round(va, 1), "light_points": total_light}
    res.summary = {
        "rooms": len(rooms),
        "light_points": total_light,
        "outlets": total_outlet,
        "switches": total_switch,
        "panel_groups": n_groups,
        "feeder_m": round(feeder, 1),
        "connected_load_va": round(va, 0),
        "sumber_ruang": source,
    }
    res.extras["sheets"] = [{
        "title": "Elektrikal Titik Per Ruang",
        "note": f"Sumber data: {source}. Titik lampu = luas/{area_per_point:g} m2 × "
                f"faktor fungsi ruang; stop kontak mengikuti tabel fungsi.",
        "headers": ["Ruang", "Fungsi", "Luas m2", "Titik lampu", "Stop kontak", "Saklar"],
        "rows": per_room_detail,
        "widths": [28, 14, 10, 12, 13, 10],
        "qty_cols": [3, 4, 5, 6],
        "total_row": ["TOTAL", "", "", total_light, total_outlet, total_switch],
    }]
    res.elements = [{
        "id": "EL-LAMPU", "ifc_class": "IfcLightFixture", "type": "light_point",
        "name": "Titik lampu", "level": "-", "room": "", "qty": total_light, "unit": "titik",
        "props": {"ConnectedLoad_VA": round(va, 0)},
    }]
    return res

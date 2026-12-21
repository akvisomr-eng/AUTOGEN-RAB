"""
autogen.modules.plumbing
------------------------
Modul plumbing & sanitair.

INTI INTEGRASI: jumlah kloset, wastafel, shower, floor drain, panjang pipa air
bersih dan air kotor TIDAK diisi manual — diturunkan dari data ruang basah yang
dihasilkan modul interior (atau blok `model` manifest).

Contoh: interior menyebut 3 ruang basah (KM/WC, KM+Laundry, KM Tamu) → modul ini
otomatis menghasilkan 3 closet, 3 wastafel, 2 shower (kamar mandi tanpa bak),
3 floor drain, ±29 m pipa air bersih, ±26 m pipa limbah, 1 septic tank, 2 resapan.

Kalau data ruang tidak tersedia, modul memakai `asumsi` di spec dan menyatakannya
terbuka di jejak audit (bukan diam-diam menebak).
"""

from __future__ import annotations

import json
import math
from typing import Dict, List, Optional

from ..core.integration import IntegrationEvent
from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(
    kind="plumbing",
    label="Plumbing & Sanitair",
    description="Air bersih, air kotor, air hujan, sanitair, septic tank — otomatis dari data ruang.",
    icon="≈",
    group="mep",
    version="1.0.0",
    outputs=["RAB detail", "Rekap titik saniter", "Panjang pipa per sistem"],
    notes=["Jumlah alat saniter & panjang pipa diturunkan dari ruang basah modul interior."],
    provides={"water_demand_lpd": "kebutuhan air bersih liter/hari",
              "wet_room_count": "jumlah ruang basah",
              "sanitary_fixtures": "dict jumlah alat saniter"},
    requires=["rooms"],
)

# template alat saniter PER FUNGSI ruang (dapur tidak butuh closet!)
FIXTURE_BY_FUNCTION = {
    "bathroom": {"closet": 1, "washbasin": 1, "shower": 1, "floor_drain": 1, "tap": 1},
    "laundry": {"floor_drain": 1, "tap": 1, "washbasin": 1},
    "kitchen": {"floor_drain": 1, "tap": 1},
    "service": {"floor_drain": 1, "tap": 1},
}
DEFAULT_FIXTURES = FIXTURE_BY_FUNCTION["bathroom"]

FIXTURE_CODE = {
    "closet": "AHSP-SA-CLOSET", "washbasin": "AHSP-SA-WASTAFEL",
    "shower": "AHSP-SA-SHOWER", "floor_drain": "AHSP-SA-FLOORDRAIN",
    "tap": "AHSP-PL-KRAN",
}
FIXTURE_UNIT = {"closet": "unit", "washbasin": "unit", "shower": "unit",
                "floor_drain": "bh", "tap": "bh"}
FIXTURE_LABEL = {
    "closet": "closet duduk", "washbasin": "wastafel", "shower": "shower",
    "floor_drain": "floor drain", "tap": "kran air",
}


def run(spec_path: str, ratebook, out_dir: Optional[str] = None, ctx=None) -> ModuleResult:
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    meta = spec.get("meta", {})
    system = spec.get("system", {}) or {}
    per_room = {**DEFAULT_FIXTURES, **(spec.get("fixtures_per_wet_room") or {})}
    per_function = {k: dict(v) for k, v in FIXTURE_BY_FUNCTION.items()}
    per_function["bathroom"] = dict(per_room)          # override spec untuk kamar mandi
    pipes = spec.get("pipes", {}) or {}
    septic = spec.get("septic", {}) or {}
    infil = spec.get("infiltration", {}) or {}
    occ = float(system.get("occupants", 4) or 4)
    demand_pp = float(system.get("demand_per_person_lpd", 150) or 150)

    res = ModuleResult(kind=INFO.kind, label=meta.get("name") or INFO.label,
                       spec_path=spec_path, meta=meta)
    q: List[Quantity] = []

    def add(code, qty, unit, eid, kind, note, waste=2.0):
        if qty > 0:
            q.append(Quantity(boq_item=code, qty=qty, unit=unit, discipline=INFO.kind,
                              element_id=eid, source_kind=kind, note=note,
                              waste_pct=waste))

    # ------------------------------------------------ ruang basah (integrasi)
    wet_rooms: List[Dict] = []
    source = "spec"
    if ctx is not None:
        rooms, ok = ctx.consume(
            "rooms", "plumbing", rule="rooms → jumlah alat saniter & panjang pipa",
            detail="daftar ruang (termasuk penanda basah) dipakai menghitung titik "
                   "saniter dan panjang pipa per sistem",
            confidence="tinggi")
        if ok and rooms:
            ctx.events[-1].qty = float(len(rooms))
            ctx.events[-1].unit = "ruang"
            wet_rooms = [r for r in rooms if r.get("wet")]
            source = f"integrasi rooms ({len(rooms)} ruang, {len(wet_rooms)} ruang basah)"
            ctx.events.append(IntegrationEvent(
                rule="rooms → titik saniter", source=ctx.provider("rooms") or "interior",
                target="plumbing",
                detail=", ".join(str(r.get("name")) for r in wet_rooms) or "-",
                qty=len(wet_rooms), unit="ruang basah", confidence="tinggi",
                boq_items=["AHSP-SA-CLOSET", "AHSP-SA-WASTAFEL", "AHSP-SA-SHOWER"]))

    if not wet_rooms:
        assumed = int(spec.get("assumed_wet_rooms", 0) or 0)
        if assumed:
            wet_rooms = [{"id": f"AS{i + 1}", "name": f"Ruang basah asumsi {i + 1}",
                          "wet": True, "function": "bathroom"} for i in range(assumed)]
            source = f"asumsi spec ({assumed} ruang basah)"
            res.warnings.append(
                f"Data ruang basah tidak tersedia dari modul interior; memakai asumsi "
                f"{assumed} ruang basah dari spec. Jalankan modul interior lebih dulu "
                f"agar angka ini otomatis.")
        else:
            res.errors.append("Tidak ada ruang basah: jalankan modul interior atau isi "
                              "'assumed_wet_rooms' di spec plumbing.")

    n_wet = len(wet_rooms)
    fixtures = {k: 0 for k in per_room}

    # dapur butuh kran tambahan (integrasi fungsi ruang)
    kitchens = 0
    if ctx is not None and ctx.has("rooms"):
        kitchens = len([r for r in ctx.get("rooms") or []
                        if r.get("function") in ("kitchen", "pantry")])

    for room in wet_rooms:
        fn = str(room.get("function", "bathroom") or "bathroom")
        template = per_function.get(fn, per_function.get("bathroom", {}))
        for fx, n in template.items():
            fixtures[fx] = fixtures.get(fx, 0) + int(n)

    for fx, count in fixtures.items():
        if count:
            add(FIXTURE_CODE[fx], count, FIXTURE_UNIT.get(fx, "unit"),
                f"SA-{fx[:2].upper()}", "sanitary",
                f"{FIXTURE_LABEL[fx]} untuk {n_wet} ruang basah "
                f"(template per fungsi ruang)", waste=0)


    # ------------------------------------------------------------- jaringan
    riser = float(pipes.get("water_riser_factor", 2.2) or 0)
    water_len = n_wet * float(pipes.get("water_per_wet_room_m", 7.0)) + riser * 2
    waste_len = n_wet * float(pipes.get("waste_per_wet_room_m", 6.0)) + \
        float(pipes.get("waste_to_septic_m", 8.0))
    add("AHSP-PL-PIPA-AIR", water_len, "m", "PL-01", "piping",
        f"air bersih: {n_wet} ruang basah × 7 m + riser {riser*2:.1f} m", waste=5)
    add("AHSP-PK-PIPA-LIMBAH", waste_len, "m", "PK-01", "piping",
        f"air kotor: {n_wet} ruang basah × 6 m + sambungan septic", waste=5)

    if str(system.get("pressure", "pompa")).lower() in ("pompa", "pump", "booster"):
        add("AHSP-PL-POMPA", 1, "unit", "PL-02", "equipment", "pompa air", waste=0)
    if system.get("tank", True):
        add("AHSP-PL-TANDON", int(system.get("tank_count", 1) or 1), "unit", "PL-03",
            "equipment", "tandon air", waste=0)

    # -------------------------------------------------------- air hujan (integrasi)
    points = int(pipes.get("roof_drain_points", 0) or 0)
    if ctx is not None and points <= 0:
        roof, ok = ctx.consume("roof_area_m2", "plumbing",
                               rule="luas atap → jumlah & panjang roof drain",
                               detail="luas atap menentukan jumlah titik roof drain "
                                      "(±1 titik per 40 m2 atap)",
                               confidence="sedang")
        if ok and roof:
            ctx.events[-1].qty = float(roof)
            ctx.events[-1].unit = "m2"
            points = max(2, int(math.ceil(float(roof) / 40.0)))
            res.warnings.append(
                f"Jumlah roof drain {points} dihitung otomatis dari luas atap "
                f"{float(roof):.0f} m2 (1 titik per 40 m2).")
    if points:
        h = float(pipes.get("roof_drain_height_m", 7.0) or 7.0)
        add("AHSP-PK-ROOFDRAIN", points * h, "m", "PK-02", "piping",
            f"{points} titik roof drain × tinggi {h:g} m", waste=4)

    # ------------------------------------------------------------- septic
    n_septic = int(septic.get("count", 1 if n_wet else 0) or 0)
    add("AHSP-PK-SEPTICTANK", n_septic, "unit", "PK-03", "equipment",
        "septic tank biofilter", waste=0)
    n_infil = int(infil.get("count", 2 if n_wet else 0) or 0)
    add("AHSP-PK-RESAPAN", n_infil, "unit", "PK-04", "equipment",
        "bak resapan air hujan/limbah", waste=0)

    demand = occ * demand_pp
    res.quantities = q
    res.provides = {
        "water_demand_lpd": round(demand, 1),
        "wet_room_count": n_wet,
        "sanitary_fixtures": dict(fixtures),
    }
    res.summary = {
        "wet_rooms": n_wet,
        "closet": fixtures.get("closet", 0),
        "washbasin": fixtures.get("washbasin", 0),
        "shower": fixtures.get("shower", 0),
        "pipe_water_m": round(water_len, 1),
        "pipe_waste_m": round(waste_len, 1),
        "water_demand_lpd": round(demand, 0),
        "roof_drain_points": points,
        "sumber_ruang": source,
    }
    res.extras["sheets"] = [{
        "title": "Plumbing Titik Saniter",
        "note": f"Sumber data: {source}. Kebutuhan air = {occ:g} orang × "
                f"{demand_pp:g} liter/hari.",
        "headers": ["Alat saniter", "Jumlah", "Satuan", "Dasar perhitungan"],
        "rows": [[FIXTURE_LABEL[k], v, FIXTURE_UNIT.get(k, "unit"),
                  f"template per fungsi ruang × {n_wet} ruang basah"]
                 for k, v in fixtures.items() if v > 0],
        "widths": [24, 10, 10, 40], "qty_cols": [2],
        "total_row": ["TOTAL TITIK", sum(fixtures.values()), "", ""],
    }]
    res.elements = [{
        "id": f"SA-{fx[:2].upper()}", "ifc_class": "IfcSanitaryTerminal", "type": fx,
        "name": FIXTURE_LABEL[fx], "level": "-", "room": "", "qty": v, "unit": "unit",
        "props": {"WetRooms": n_wet},
    } for fx, v in fixtures.items() if v > 0]
    return res

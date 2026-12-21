"""
autogen.modules.piping
----------------------
Modul perpipaan (piping) untuk utilitas & proses: pipa baja, fitting, support,
valve, insulasi, pengecatan, hydrotest.

Berbeda dengan `plumbing` (air bersih/kotor bangunan berbasis PVC/PPR), modul ini
menangani pipa proses dengan skedul diameter, material, dan kelas tekanan — lazim
untuk pabrik, water treatment, HVAC plant, dan utilitas industri.

Keluarannya murni takeoff dari **pipe line list** (daftar pipa) yang biasanya
sudah dibuat insinyur proses. Modul tidak memilih diameter atau menghitung
tegangan pipa (stress analysis ada di CAESAR II dsb).

Integrasi: bila modul plumbing berjalan, panjang pipa air bersihnya dipakai
sebagai pembanding kewajaran (`cross_check`), bukan sebagai sumber utama.
"""

from __future__ import annotations

import json
import math
from typing import Dict, List, Optional

from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(
    kind="piping",
    label="Piping & Utilitas Proses",
    description="Pipe line list → pipa, fitting, support, valve, insulasi, hydrotest.",
    icon="⌇",
    group="mep",
    version="1.0.0",
    outputs=["RAB detail", "Rekap panjang pipa per NPS", "Kebutuhan support & valve"],
    notes=["Takeoff dari line list; tidak melakukan analisis tegangan pipa."],
    provides={"piping_total_m": "total panjang pipa (m)"},
    requires=[],
)

# kode pekerjaan per NPS
NPS_CODE = {50: "AHSP-PP-PIPA-D50", 80: "AHSP-PP-PIPA-D80",
            100: "AHSP-PP-PIPA-D100", 150: "AHSP-PP-PIPA-D150"}


def _nearest_nps(nps: float) -> int:
    options = sorted(NPS_CODE)
    return min(options, key=lambda o: abs(o - float(nps)))


def run(spec_path: str, ratebook, out_dir: Optional[str] = None, ctx=None) -> ModuleResult:
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    meta = spec.get("meta", {})
    lines = spec.get("lines", []) or []
    testing = spec.get("testing", {}) or {}
    defaults = spec.get("defaults", {}) or {}

    res = ModuleResult(kind=INFO.kind, label=meta.get("name") or INFO.label,
                       spec_path=spec_path, meta=meta)
    if not lines:
        res.errors.append("Tidak ada 'lines' (pipe line list) di spec piping.")

    q: List[Quantity] = []
    total_len = 0.0
    total_support = 0
    total_valve = 0
    total_insul = 0.0
    by_nps: Dict[int, float] = {}
    rows = []

    for ln in lines:
        lid = ln.get("id", "?")
        nps = _nearest_nps(ln.get("nps", defaults.get("nps", 80)))
        code = NPS_CODE[nps]
        if ratebook.item(code) is None:
            res.errors.append(f"Line {lid}: kode '{code}' tidak ada di kartu harga piping.")
            continue

        length = float(ln.get("length_m", 0) or 0)
        if length <= 0:
            res.errors.append(f"Line {lid}: length_m harus > 0.")
            continue

        total_len += length
        by_nps[nps] = by_nps.get(nps, 0.0) + length

        q.append(Quantity(boq_item=code, qty=length, unit="m", discipline=INFO.kind,
                          element_id=lid, source_kind="pipe",
                          note=f"{ln.get('service', '-')} NPS {nps} "
                               f"{ln.get('material', 'CS Sch-40')}",
                          waste_pct=float(ln.get("waste_pct", 5))))

        spacing = float(ln.get("support_spacing_m", defaults.get("support_spacing_m", 3.0))
                        or 3.0)
        supports = max(1, int(math.ceil(length / spacing)) + 1)
        q.append(Quantity(boq_item="AHSP-PP-SUPPORT", qty=supports, unit="bh",
                          discipline=INFO.kind, element_id=lid, source_kind="support",
                          note=f"support tiap {spacing:g} m", waste_pct=0))
        total_support += supports

        valves = int(ln.get("valves", 0) or 0)
        if valves:
            q.append(Quantity(boq_item="AHSP-PP-VALVE", qty=valves, unit="unit",
                              discipline=INFO.kind, element_id=lid, source_kind="valve",
                              note=f"{valves} valve pada line {lid}", waste_pct=0))
            total_valve += valves

        if ln.get("insulation"):
            od = float(ln.get("insul_od_m", 0) or (nps / 1000.0 * 1.1 + 0.08))
            insul = length * math.pi * od
            q.append(Quantity(boq_item="AHSP-PP-INSULASI", qty=insul, unit="m2",
                              discipline=INFO.kind, element_id=lid, source_kind="insulation",
                              note=f"insulasi OD {od:.3f} m", waste_pct=5))
            total_insul += insul

        if testing.get("hydrotest", True):
            q.append(Quantity(boq_item="AHSP-PP-HYDROTEST", qty=length, unit="m",
                              discipline=INFO.kind, element_id=lid, source_kind="testing",
                              note="hydrotest & flushing", waste_pct=0))

        rows.append([lid, ln.get("service", "-"), nps, ln.get("material", "CS Sch-40"),
                     ln.get("schedule", "40"), round(length, 1), supports, valves,
                     round(insul if ln.get("insulation") else 0.0, 2)])

        res.elements.append({
            "id": lid, "ifc_class": "IfcPipeSegment", "type": "pipe_line",
            "name": f"{ln.get('service', 'Pipa')} NPS {nps}",
            "level": "-", "room": "", "qty": round(length, 1), "unit": "m",
            "props": {"NPS": nps, "Material": ln.get("material", "CS Sch-40"),
                      "Service": ln.get("service", "-")},
        })

    # cross-check dengan modul plumbing (bila ada) — memanfaatkan port
    cross = ""
    if ctx is not None and ctx.has("water_demand_lpd"):
        demand = ctx.get("water_demand_lpd")
        res.warnings.append(
            f"Info integrasi: kebutuhan air bersih bangunan {float(demand):,.0f} l/hari "
            f"dari modul plumbing — pastikan kapasitas line utilitas mencukupi.")
        cross = f"air bersih bangunan {float(demand):,.0f} l/hari"

    res.quantities = q
    res.provides = {"piping_total_m": round(total_len, 1)}
    res.summary = {
        "lines": len(rows),
        "total_length_m": round(total_len, 1),
        "supports": total_support,
        "valves": total_valve,
        "insulation_m2": round(total_insul, 1),
        "nps_breakdown": {f"NPS {k}": round(v, 1) for k, v in sorted(by_nps.items())},
        "cross_check": cross or "-",
    }
    res.extras["sheets"] = [{
        "title": "Piping Line List",
        "note": "Takeoff per pipe line. Support = panjang/spasi + 1; insulasi = panjang × π × OD.",
        "headers": ["Line", "Service", "NPS", "Material", "Sch", "Panjang m",
                    "Support", "Valve", "Insulasi m2"],
        "rows": rows,
        "widths": [10, 24, 8, 16, 8, 11, 9, 8, 12],
        "qty_cols": [6, 7, 9],
        "total_row": ["TOTAL", "", "", "", "", round(total_len, 1), total_support,
                      total_valve, round(total_insul, 2)],
    }]
    return res

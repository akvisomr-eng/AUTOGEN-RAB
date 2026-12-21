"""
autogen.modules.sipil
---------------------
Modul sipil / pekerjaan tanah bangunan: galian pondasi, urugan kembali, buang
tanah, lantai kerja, dinding penahan tanah, saluran site, dewatering.

INTI INTEGRASI: volume galian TIDAK diisi manual. Modul struktur menyediakan
port `structure` (jumlah footplat, luas denah pondasi, tebal, volume beton) dan
modul sipil menurunkan:

    galian      = luas denah pondasi × (tebal + lantai kerja) × faktor ruang kerja
    urugan      = galian − volume beton pondasi            (yang kembali ke lubang)
    buang tanah = galian − urugan                          (dibuang ke disposal)

Kalau modul struktur tidak dijalankan, modul memakai `assumed_footing` dari spec
dan menyatakan itu terbuka di jejak audit.
"""

from __future__ import annotations

import json
import math
from typing import Dict, List, Optional

from ..core.integration import IntegrationEvent
from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(
    kind="sipil",
    label="Sipil & Pekerjaan Tanah",
    description="Galian pondasi, urugan, buang tanah, lantai kerja, retaining wall, saluran site.",
    icon="⛰",
    group="sipil",
    version="1.0.0",
    outputs=["RAB detail", "Neraca galian-urugan", "Volume pekerjaan penunjang"],
    notes=["Volume galian diturunkan dari data pondasi modul struktur (integrasi)."],
    provides={"excavation_m3": "volume galian bangunan (m3)",
              "disposal_m3": "tanah yang harus dibuang (m3)"},
    requires=["structure"],
)


def run(spec_path: str, ratebook, out_dir: Optional[str] = None, ctx=None) -> ModuleResult:
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    meta = spec.get("meta", {})
    ew = spec.get("earthwork", {}) or {}
    wf = spec.get("working_floor", {}) or {}
    ret = spec.get("retaining", []) or []
    drain = spec.get("site_drainage", {}) or {}

    res = ModuleResult(kind=INFO.kind, label=meta.get("name") or INFO.label,
                       spec_path=spec_path, meta=meta)
    q: List[Quantity] = []

    def add(code, qty, unit, eid, kind, note, waste=0.0):
        if qty > 0:
            q.append(Quantity(boq_item=code, qty=qty, unit=unit, discipline=INFO.kind,
                              element_id=eid, source_kind=kind, note=note,
                              waste_pct=waste))

    # ------------------------------------------------- pondasi (integrasi)
    struct: Dict = {}
    source = "spec"
    if ctx is not None:
        data, ok = ctx.consume(
            "structure", "sipil", rule="pondasi struktur → volume galian",
            detail="jumlah footplat, luas denah pondasi, dan tebal pondasi dipakai "
                   "menghitung galian, urugan, dan buangan tanah",
            confidence="tinggi")
        if ok and data:
            ctx.events[-1].qty = float((data or {}).get("footing_plan_area_m2", 0) or 0)
            ctx.events[-1].unit = "m2"
            struct = dict(data or {})
            source = "integrasi struktur"

    if not struct.get("footing_plan_area_m2"):
        assumed = spec.get("assumed_footing") or {}
        if assumed:
            struct = {
                "footing_count": int(assumed.get("count", 0)),
                "footing_plan_area_m2": float(assumed.get("plan_area_m2", 0)),
                "footing_depth_m": float(assumed.get("depth_m", 0.3)),
                "footing_volume_m3": float(assumed.get("volume_m3", 0)),
            }
            source = "asumsi spec (modul struktur belum dijalankan)"
            res.warnings.append(
                "Volume galian memakai asumsi spec karena modul struktur tidak "
                "dijalankan. Jalankan modul struktur agar galian dihitung otomatis.")
        else:
            res.warnings.append(
                "Tidak ada data pondasi (port 'structure' kosong dan spec tanpa "
                "'assumed_footing') → pekerjaan galian tidak dihitung.")

    plan_area = float(struct.get("footing_plan_area_m2", 0) or 0)
    depth = float(struct.get("footing_depth_m", 0) or 0)
    conc = float(struct.get("footing_volume_m3", 0) or 0)
    n_foot = int(struct.get("footing_count", 0) or 0)

    ws = float(ew.get("working_space_m", 0.4) or 0)      # ruang kerja tiap sisi
    wf_t = float(wf.get("thickness_mm", 50) or 50) / 1000.0
    wf_factor = float(wf.get("factor", 1.25) or 1.25)    # lantai kerja lebih luas
    backfill_factor = float(ew.get("backfill_factor", 0.65) or 0.65)

    excavation = 0.0
    backfill = 0.0
    disposal = 0.0
    if plan_area > 0 and depth > 0:
        # luas galian membesar oleh ruang kerja di sekeliling (pendekatan keliling)
        expanded = plan_area + ws * 4 * math.sqrt(plan_area) + (ws ** 2) * 4
        excavation = expanded * (depth + wf_t)
        backfill = max(0.0, excavation - conc - plan_area * wf_factor * wf_t)
        disposal = max(0.0, excavation - backfill)
        add("AHSP-SP-GALIAN-PONDASI", excavation, "m3", "SP-01", "earthwork",
            f"{n_foot} titik pondasi, luas denah {plan_area:.1f} m2 (+ruang kerja "
            f"{ws*100:.0f} cm), kedalaman {depth + wf_t:.2f} m")
        add("AHSP-SP-URUGAN", backfill, "m3", "SP-02", "earthwork",
            f"urugan kembali = galian {excavation:.1f} − beton {conc:.1f} "
            f"(padat {backfill_factor*100:.0f}%)")
        if ew.get("disposal", True):
            add("AHSP-SP-BUANG-TANAH", disposal, "m3", "SP-03", "earthwork",
                f"tanah sisa dibuang ke disposal ({disposal:.1f} m3)")
        add("AHSP-SP-LANTAI-KERJA", plan_area * wf_factor * wf_t, "m3", "SP-04",
            "structure",
            f"lantai kerja t={wf_t*1000:.0f} mm di bawah {n_foot} pondasi")

        if ctx is not None:
            ctx.events.append(IntegrationEvent(
                rule="pondasi struktur → galian & urugan", source=ctx.provider("structure")
                or "struktur", target="sipil",
                detail=f"galian {excavation:.1f} m3, urugan {backfill:.1f} m3, "
                       f"buang {disposal:.1f} m3 dari {n_foot} pondasi",
                qty=excavation, unit="m3", confidence="tinggi",
                boq_items=["AHSP-SP-GALIAN-PONDASI", "AHSP-SP-URUGAN",
                           "AHSP-SP-BUANG-TANAH"]))

    # ------------------------------------------------ dinding penahan tanah
    for rw in ret:
        L = float(rw.get("length_m", 0) or 0)
        h = float(rw.get("height_m", 0) or 0)
        t = float(rw.get("thickness_m", 0.3) or 0.3)
        if L > 0 and h > 0:
            vol = L * h * t
            add("AHSP-SP-RETAINING", vol, "m3", rw.get("id", "RW"), "structure",
                f"retaining wall {rw.get('id', '-')} {L:g}×{h:g}×{t:g} m")

    # --------------------------------------------------------- saluran site
    dl = float(drain.get("length_m", 0) or 0)
    if dl > 0:
        add("AHSP-SP-SALURAN-SITE", dl, "m", "SP-DR", "drainage",
            f"saluran site U-ditch {drain.get('type', '300x300')}")
    gt = float(spec.get("geotextile_m2", 0) or 0)
    if gt > 0:
        add("AHSP-SP-GEOTEKSTIL", gt, "m2", "SP-GT", "drainage", "geotekstil separator")

    # ------------------------------------------------------------ dewatering
    days = float(spec.get("dewatering_days", 0) or 0)
    if days > 0:
        add("AHSP-SP-DEWATERING", days, "hari", "SP-DW", "dewatering",
            f"dewatering {days:g} hari kerja")

    res.quantities = q
    res.provides = {"excavation_m3": round(excavation, 2), "disposal_m3": round(disposal, 2)}
    res.summary = {
        "footing_count": n_foot,
        "footing_plan_area_m2": round(plan_area, 2),
        "excavation_m3": round(excavation, 1),
        "backfill_m3": round(backfill, 1),
        "disposal_m3": round(disposal, 1),
        "retaining_m3": round(sum(float(r.get("length_m", 0)) * float(r.get("height_m", 0))
                                  * float(r.get("thickness_m", 0.3)) for r in ret), 2),
        "drainage_m": round(dl, 1),
        "sumber_pondasi": source,
    }
    res.extras["sheets"] = [{
        "title": "Sipil Neraca Tanah",
        "note": f"Sumber data pondasi: {source}. Galian = luas denah pondasi "
                f"(+ruang kerja {ws*100:.0f} cm) × kedalaman termasuk lantai kerja.",
        "headers": ["Item", "Volume m3", "Dasar perhitungan"],
        "rows": [
            ["Galian pondasi", round(excavation, 2),
             f"luas {plan_area:.1f} m2 → {n_foot} titik, dalam {depth + wf_t:.2f} m"],
            ["Urugan kembali", round(backfill, 2), "galian − beton pondasi − lantai kerja"],
            ["Buang tanah", round(disposal, 2), "galian − urugan"],
            ["Kebutuhan tanah urug tambahan", round(max(0.0, backfill - disposal), 2),
             "bila urugan > tanah buangan"],
            ["Lantai kerja", round(plan_area * wf_factor * wf_t, 2),
             f"t={wf_t*1000:.0f} mm, faktor luas {wf_factor:g}"],
        ],
        "widths": [30, 14, 46], "qty_cols": [2],
    }]
    return res

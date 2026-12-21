"""
autogen.modules.interior
------------------------
Adapter: membungkus pipeline interior v0.1 yang sudah ada (spec -> charges ->
DXF/XLSX/BIM) menjadi `ModuleResult` supaya bisa digabung dengan disiplin lain
dalam satu RAB dan satu aplikasi.

Catatan penting: adapter ini TIDAK mengubah logika interior. Kalau interior
menghitung qty, di sini qty itu hanya diteruskan sebagai `Quantity`, lalu
diperlakukan sama seperti kuantitas GRC/struktur/jalan/jembatan.
"""

from __future__ import annotations

import json
import os
from typing import Optional

from .. import boq as boq_mod
from ..spec import load_spec
from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(
    kind="interior",
    label="Interior & Arsitektur",
    description="Denah 2D -> 3D SketchUp, dimensi, BOQ 3 level, DXF, RAB interior.",
    icon="⌂",
    group="arsitektur",
    version="1.0.0",
    outputs=["RAB detail", "Denah & plafon DXF", "SketchUp 3D + IFC", "BOQ 3 level"],
    notes=["Pipeline v0.1, sudah diuji roundtrip DXF dengan skor 1,00."],
    provides={"rooms": "daftar ruang: id, name, function, area_m2, level, wet, height_m",
              "floor_area_m2": "total luas lantai (m2)"},
    requires=[],
)


def run(spec_path: str, ratebook=None, out_dir: Optional[str] = None,
        ctx=None) -> ModuleResult:
    # Interior memakai kartu harganya sendiri untuk memetakan kode finishing,
    # tetapi HARGA dihitung oleh RateBook gabungan di core.rab.
    spec = load_spec(spec_path)
    meta = spec.meta or {}
    res = ModuleResult(kind=INFO.kind, label=meta.get("name") or INFO.label,
                       spec_path=spec_path, meta=meta)

    rows = boq_mod.charges(spec)
    for r in rows:
        res.quantities.append(Quantity(
            boq_item=r["boq_item"], qty=r["qty"], unit=r["unit"],
            discipline=INFO.kind, element_id=r.get("source_id") or "",
            level=r.get("level") or "", room=r.get("room") or "",
            source_kind=r.get("source_kind", ""), note=r.get("note", ""),
            waste_pct=float(r.get("waste_pct", 0) or 0),
        ))

    res.elements = boq_mod.bim_elements(spec)
    res.warnings.extend(spec.validate())

    # ---- port untuk modul lain: daftar ruang (inti integrasi) ----
    from ..core.model import classify_room
    rooms_port = []
    for room in spec.rooms:
        fn, wet = classify_room(room.get("name", room["id"]), room.get("function", ""))
        rooms_port.append({
            "id": room["id"], "name": room.get("name", room["id"]),
            "function": fn, "area_m2": round(room.get("_area_m2", 0.0), 3),
            "level": room.get("level", ""), "wet": wet,
            "height_m": spec.ceiling_height(room) / 1000.0,
        })
    res.provides = {
        "rooms": rooms_port,
        "floor_area_m2": round(spec.floor_area_total(), 2),
    }

    area = spec.floor_area_total()
    res.summary = {
        "area_m2": round(area, 2),
        "rooms": len(spec.rooms),
        "walls": len(spec.walls),
        "openings": len(spec.openings),
        "furniture": len(spec.furniture),
        "elements_bim": len(res.elements),
    }

    # tabel tambahan: rekap per ruang (khas interior)
    per_room = {}
    for r in rows:
        if not r.get("room"):
            continue
        per_room.setdefault(r["room"], {"area": 0.0, "qty": 0})
    for room in spec.rooms:
        if room["id"] in per_room:
            per_room[room["id"]]["area"] = room["_area_m2"]
    room_rows = [[spec._room[rid].get("name", rid), rid,
                  round(v["area"], 2), len([r for r in rows if r.get("room") == rid])]
                 for rid, v in per_room.items()]
    res.extras["sheets"] = [{
        "title": "Interior Per Ruang",
        "note": "Jumlah baris pekerjaan per ruang. Harga per ruang ada di buku RAB interior "
                "terpisah bila diperlukan.",
        "headers": ["Ruang", "ID", "Luas m2", "Baris pekerjaan"],
        "rows": sorted(room_rows, key=lambda r: -r[2]),
        "widths": [30, 10, 12, 16],
        "qty_cols": [3],
    }]

    if out_dir:
        try:
            from ..cli import build_outputs
            res.drawings.extend(build_outputs(spec, out_dir, report=boq_mod.compute_report(spec)))
        except Exception as exc:                            # noqa: BLE001
            res.warnings.append(f"Output interior tidak dibuat: {exc}")

    return res

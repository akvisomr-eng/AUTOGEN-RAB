"""
autogen.boq
-----------
Engine quantity takeoff + penyusunan BOQ/RAB 3 level dari satu `Spec`.

Level 1 - RAB Sederhana
    Rekap per kelompok pekerjaan (lantai, dinding, plafon, ...) untuk penawaran klien.
Level 2 - RAB Detail + AHSP
    Rincian per ruang per item, lengkap dengan analisa harga satuan (koefisien x harga).
Level 3 - BIM Quantity
    Takeoff per elemen model (IfcWall, IfcDoor, IfcCovering, IfcFurniture) + properti
    yang sama dengan attribute dictionary yang ditanam ekstensi Ruby.

Semua angka berasal dari geometri spec, bukan dari input manual - sehingga kalau denah
berubah, BOQ ikut berubah tanpa ada yang perlu dihitung ulang.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from . import geometry as G
from .core.stairs import StairError, compute_stair, slab_quantities
from .spec import Spec, SpecError


# --------------------------------------------------------------- elemen BIM --

def bim_elements(spec: Spec) -> List[Dict]:
    """Daftar elemen model + kuantitas. Ini 'bayangan' dari model SketchUp."""
    out: List[Dict] = []

    # ruang (IfcSpace)
    for room in spec.rooms:
        out.append({
            "id": room["id"], "ifc_class": "IfcSpace", "type": "space",
            "name": room.get("name", room["id"]), "level": room.get("level"),
            "room": room["id"], "qty": round(room["_area_m2"], 3), "unit": "m2",
            "props": {
                "Area": round(room["_area_m2"], 3),
                "Perimeter": round(room["_perimeter_m"], 3),
                "CeilingHeight": spec.ceiling_height(room),
                "Function": room.get("function", "-"),
            },
        })

    # dinding
    for wall in spec.walls:
        _, _, _, length_mm = G.wall_vector(wall)
        t_mm = float(wall.get("thickness", 100))
        h_mm = float(wall.get("height", spec.wall_height(wall.get("level"))))
        vol = length_mm * t_mm * h_mm * 1e-9
        out.append({
            "id": wall["id"], "ifc_class": wall.get("ifc_class", "IfcWallStandardCase"),
            "type": "wall", "name": f"Dinding {wall['id']} ({wall.get('type', 'interior')})",
            "level": wall.get("level"), "room": "", "qty": round(vol, 3), "unit": "m3",
            "props": {
                "Length": round(length_mm / 1000.0, 3),
                "Height": round(h_mm / 1000.0, 3),
                "Thickness": t_mm,
                "GrossAreaBothFaces": round(2 * length_mm * h_mm * 1e-6, 3),
            },
        })

    # bukaan
    for op in spec.openings:
        is_door = op.get("kind") == "door"
        out.append({
            "id": op["id"], "ifc_class": "IfcDoor" if is_door else "IfcWindow",
            "type": op.get("kind", "opening"), "name": op.get("type", op["id"]),
            "level": op.get("level"), "room": op.get("room", ""), "qty": 1, "unit": "unit",
            "props": {
                "HostWall": op.get("wall"),
                "Width": op.get("width"), "Height": op.get("height"),
                "Sill": op.get("sill", 0),
                "Area": round(G.opening_area_m2(op), 3),
            },
        })

    # lapisan lantai & plafon
    for room in spec.rooms:
        out.append({
            "id": f"FLR-{room['id']}", "ifc_class": "IfcCovering", "type": "floor_finish",
            "name": f"Lantai {room.get('name', room['id'])}",
            "level": room.get("level"), "room": room["id"],
            "qty": round(room["_area_m2"], 3), "unit": "m2",
            "props": {"Finish": room.get("floor_finish", "-"), "PredefinedType": "FLOORING"},
        })
        ceil = room.get("ceiling") or {}
        out.append({
            "id": f"CLG-{room['id']}", "ifc_class": "IfcCovering", "type": "ceiling_finish",
            "name": f"Plafon {room.get('name', room['id'])}",
            "level": room.get("level"), "room": room["id"],
            "qty": round(room["_area_m2"], 3), "unit": "m2",
            "props": {
                "Finish": ceil.get("finish", "-"),
                "Height": spec.ceiling_height(room),
                "PredefinedType": "CEILING",
            },
        })

    # furnitur
    for fur in spec.furniture:
        qty, unit = furniture_measure(fur)
        room = spec.room(fur.get("room"))
        out.append({
            "id": fur["id"], "ifc_class": fur.get("ifc_class", "IfcFurniture"),
            "type": fur.get("type", "furniture"), "name": fur.get("name", fur["id"]),
            "level": room.get("level") if room else None,
            "room": fur.get("room"), "qty": round(qty, 3), "unit": unit,
            "props": {
                "ModelCode": fur.get("model_code", "-"),
                "Finish": fur.get("finish", "-"),
                "Dims": " x ".join(str(int(d)) for d in fur.get("dims", [])),
                "Position": fur.get("position", []),
            },
        })

    # tangga (multi-lantai)
    for st in spec.stairs:
        try:
            g = compute_stair(st, spec.levels)
        except StairError:
            continue
        out.append({
            "id": st["id"], "ifc_class": "IfcStairFlight", "type": "stair",
            "name": f"Tangga {st['id']} ({g['from_level']} \u2192 {g['to_level']})",
            "level": g["to_level"], "room": "", "qty": g["n_treads"], "unit": "unit",
            "props": {
                "Risers": g["n_risers"], "RiserHeight": round(g["riser_mm"], 1),
                "Treads": g["n_treads"], "TreadDepth": g["tread_mm"],
                "Width": g["width_mm"], "Run": g["run_mm"],
            },
        })

    # pelat lantai
    for lv in spec.levels:
        sq = slab_quantities(lv, spec.rooms)
        if sq["thickness_mm"] > 0 and sq["area_m2"] > 0:
            out.append({
                "id": f"SLB-{lv.get('id')}", "ifc_class": "IfcSlab", "type": "slab",
                "name": f"Pelat lantai {lv.get('name', lv.get('id'))}",
                "level": lv.get("id"), "room": "", "qty": round(sq["net_m2"], 3), "unit": "m2",
                "props": {"Thickness": sq["thickness_mm"], "VoidArea": round(sq["void_m2"], 3),
                          "Volume": round(sq["vol_beton_m3"], 3)},
            })

    return out


def furniture_measure(fur: Dict) -> tuple:
    dims = [float(d) for d in fur.get("dims", [0, 0, 0])]
    n = float(fur.get("qty", 1))
    measure = fur.get("measure", "unit")
    if measure == "m1":
        qty = dims[0] / 1000.0
    elif measure == "m2":
        qty = dims[0] * dims[2] / 1e6
    elif measure == "m2_front":
        qty = dims[0] * dims[2] / 1e6
    elif measure == "m3":
        qty = dims[0] * dims[1] * dims[2] / 1e9
    else:
        qty = 1.0
    return qty * n, measure if measure != "m2_front" else "m2"


# ------------------------------------------------------------------ charge ----

def _charge(spec: Spec, code: str, qty: float, *, level=None, room=None, source_kind="", source_id="",
            note="", waste: Optional[float] = None, unit: Optional[str] = None) -> Dict:
    item = spec.rates.unit_price(code)
    fin = None
    for f in spec.finishes.values():
        if f.get("boq_item") == code:
            fin = f
            break
    if waste is None:
        waste = float((fin or {}).get("waste_pct", 0))
    return {
        "level": level, "room": room,
        "boq_item": code, "qty": qty, "unit": unit or item["unit"],
        "waste_pct": waste, "qty_with_waste": qty * (1 + waste / 100.0),
        "source_kind": source_kind, "source_id": source_id, "note": note,
    }


def room_wall_bands(spec: Spec, room: Dict) -> List[Dict]:
    """Pita finishing dinding: mis. keramik 0-2100 mm lalu cat 2100-2800 mm."""
    H = spec.ceiling_height(room)
    lower = room.get("wall_finish_lower")
    bands: List[Dict] = []
    if lower:
        h = min(float(lower["height"]), H)
        bands.append({"finish": lower["finish"], "z0": 0.0, "z1": h, "label": "lower"})
        if H - h > 1:
            bands.append({"finish": room.get("wall_finish"), "z0": h, "z1": H, "label": "upper"})
    elif room.get("wall_finish"):
        bands.append({"finish": room["wall_finish"], "z0": 0.0, "z1": H, "label": "full"})
    return bands


def charges(spec: Spec) -> List[Dict]:
    out: List[Dict] = []

    # 1. pekerjaan level proyek
    for ex in spec.project_extras:
        out.append(_charge(spec, ex["boq_item"], float(ex.get("qty", 1)), source_kind="project_extra",
                           note=ex.get("note", ""), waste=0.0))

    for room in spec.rooms:
        lvl = room.get("level")
        name = room.get("name", room["id"])

        # 2. lantai
        if room.get("floor_finish"):
            out.append(_charge(spec, spec.finish(room["floor_finish"])["boq_item"], room["_area_m2"],
                               level=lvl, room=room["id"], source_kind="floor", source_id=room["id"],
                               note=f"lantai {name}"))

        # 3. dinding (per pita tinggi, dikurangi bukaan)
        openings = [o for o in spec.openings if o.get("room") == room["id"]]
        for band in room_wall_bands(spec, room):
            gross = room["_perimeter_m"] * (band["z1"] - band["z0"]) / 1000.0
            ded = 0.0
            for o in openings:
                think = G.opening_overlap_in_band(o, band["z0"], band["z1"])
                ded += (float(o["width"]) / 1000.0) * (think / 1000.0)
            area = max(0.0, gross - ded)
            out.append(_charge(spec, spec.finish(band["finish"])["boq_item"], area,
                               level=lvl, room=room["id"], source_kind="wall",
                               source_id=f"{room['id']}:{band['label']}",
                               note=f"dinding {name} ({band['label']} {band['z0']:.0f}-{band['z1']:.0f} mm)"))

        # 4. skirting
        if room.get("skirting_finish"):
            doors = [o for o in openings if o.get("kind") == "door" and float(o.get("sill", 0)) <= 1]
            length = room["_perimeter_m"] - sum(float(o["width"]) / 1000.0 for o in doors)
            out.append(_charge(spec, spec.finish(room["skirting_finish"])["boq_item"], max(0.0, length),
                               level=lvl, room=room["id"], source_kind="skirting", source_id=room["id"],
                               note=f"skirting {name}"))

        # 5. plafon + cat + list
        ceil = room.get("ceiling") or {}
        if ceil:
            if ceil.get("finish"):
                out.append(_charge(spec, spec.finish(ceil["finish"])["boq_item"], room["_area_m2"],
                                   level=lvl, room=room["id"], source_kind="ceiling", source_id=room["id"],
                                   note=f"plafon {name}"))
            if ceil.get("paint"):
                out.append(_charge(spec, spec.finish(ceil["paint"])["boq_item"], room["_area_m2"],
                                   level=lvl, room=room["id"], source_kind="ceiling_paint",
                                   source_id=room["id"], note=f"cat plafon {name}"))
            if ceil.get("list"):
                out.append(_charge(spec, spec.finish(ceil["list"])["boq_item"], room["_perimeter_m"],
                                   level=lvl, room=room["id"], source_kind="ceiling_list",
                                   source_id=room["id"], note=f"list plafon {name}"))

        # 6. pekerjaan tambahan ruang (backslash, sanitair titik, dsb.)
        for ex in room.get("extras", []):
            out.append(_charge(spec, ex["boq_item"], float(ex.get("qty", 1)), level=lvl, room=room["id"],
                               source_kind="room_extra", source_id=room["id"],
                               note=ex.get("note", name), waste=float(ex.get("waste_pct", 0))))

    # 7. pintu & jendela
    for op in spec.openings:
        code = op.get("boq_item")
        if not code:
            continue
        item = spec.rates.unit_price(code)
        if item["unit"] == "m2":
            qty, unit = G.opening_area_m2(op), "m2"
        else:
            qty, unit = 1.0, item["unit"]
        out.append(_charge(spec, code, qty, level=op.get("level"), room=op.get("room", ""),
                           source_kind=op.get("kind", "opening"), source_id=op["id"],
                           note=f"{op.get('type', '')} {op['width']}x{op['height']} di {op.get('wall')}",
                           waste=0.0, unit=unit))

    # 8. furnitur & kabinet
    for fur in spec.furniture:
        code = fur.get("boq_item")
        if not code:
            continue
        qty, unit = furniture_measure(fur)
        out.append(_charge(spec, code, qty, level=spec.room(fur["room"]).get("level"),
                           room=fur["room"], source_kind="furniture", source_id=fur["id"],
                           note=f"{fur.get('name', fur['id'])} ({fur.get('model_code', '-')})",
                           waste=0.0, unit=unit))

    # 9. tangga & pelat lantai (multi-lantai)
    for st in spec.stairs:
        try:
            g = compute_stair(st, spec.levels)
        except StairError:
            continue
        out.append(_charge(spec, st.get("boq_item") or "AHSP-BETON-STR", g["vol_beton_m3"],
                           level=g["to_level"], source_kind="stair", source_id=st["id"],
                           note=f"tangga {st['id']} {g['from_level']}->{g['to_level']} "
                                f"({g['n_risers']} tanjakan x {g['riser_mm']:.0f} mm, "
                                f"run {g['run_mm'] / 1000:.2f} m)",
                           waste=0.0))
        out.append(_charge(spec, st.get("bekisting_item") or "AHSP-BEKI-STR", g["bekisting_m2"],
                           level=g["to_level"], source_kind="stair_formwork",
                           source_id=st["id"],
                           note=f"bekisting tangga {st['id']} (soffit miring + riser)",
                           waste=0.0))

    for lv in spec.levels:
        sq = slab_quantities(lv, spec.rooms)
        if sq["thickness_mm"] <= 0 or sq["net_m2"] <= 0:
            continue
        lid = lv.get("id")
        out.append(_charge(spec, "AHSP-BETON-STR", sq["vol_beton_m3"],
                           level=lid, source_kind="slab", source_id=f"SLB-{lid}",
                           note=f"pelat {lid} {sq['net_m2']:.2f} m2 x {sq['thickness_mm']:.0f} mm"
                                + (f" (void {sq['void_m2']:.2f} m2)" if sq["has_void"] else ""),
                           waste=0.0))
        out.append(_charge(spec, "AHSP-BEKI-STR", sq["bekisting_m2"],
                           level=lid, source_kind="slab_formwork", source_id=f"SLB-{lid}",
                           note=f"bekisting pelat {lid}", waste=0.0))

    return out


# ------------------------------------------------------------------ pricing ---

def price_charges(spec: Spec, rows: List[Dict]) -> List[Dict]:
    items: List[Dict] = []
    for ch in rows:
        rate = spec.rates.unit_price(ch["boq_item"])
        if rate["unit"] and ch["unit"] and rate["unit"] != ch["unit"]:
            raise SpecError(
                f"Satuan tidak cocok untuk '{ch['boq_item']}': spec menghasilkan '{ch['unit']}', "
                f"kartu harga memakai '{rate['unit']}'."
            )
        qty = ch["qty_with_waste"]
        amount = qty * rate["unit_price"]
        items.append({
            **ch,
            "item_name": rate["name"],
            "group": rate["group"],
            "group_name": rate["group_name"],
            "ahsp_ref": rate["ahsp_ref"],
            "unit_price": rate["unit_price"],
            "amount": amount,
        })
    return items


def compute_report(spec: Spec) -> Dict:
    elements = bim_elements(spec)
    ch = charges(spec)
    items = price_charges(spec, ch)

    # --- rollup: RAB sederhana (per kelompok -> item) -------------------
    simple: Dict[tuple, Dict] = {}
    for it in items:
        key = (it["group"], it["boq_item"])
        row = simple.setdefault(key, {
            "group": it["group"], "group_name": it["group_name"], "boq_item": it["boq_item"],
            "item_name": it["item_name"], "unit": it["unit"], "qty": 0.0,
            "unit_price": it["unit_price"], "amount": 0.0, "ahsp_ref": it["ahsp_ref"],
        })
        row["qty"] += it["qty_with_waste"]
        row["amount"] += it["amount"]
    simple_rows = sorted(simple.values(), key=lambda r: (r["group"], r["boq_item"]))

    # --- rollup: RAB detail (per level/ruang/item) ----------------------
    detail = sorted(items, key=lambda r: (str(r["level"]), str(r["room"]), r["group"], r["boq_item"]))

    # --- rollup: rekap per ruang ---------------------------------------
    per_room: Dict[str, Dict] = {}
    for r in spec.rooms:
        per_room[r["id"]] = {
            "room": r["id"], "name": r.get("name", r["id"]), "level": r.get("level"),
            "area_m2": r["_area_m2"], "amount": 0.0,
        }
    for it in items:
        if it["room"] in per_room:
            per_room[it["room"]]["amount"] += it["amount"]
    per_room_rows = list(per_room.values())
    for row in per_room_rows:
        row["per_m2"] = row["amount"] / row["area_m2"] if row["area_m2"] else 0.0

    subtotal = sum(it["amount"] for it in items)
    policy = spec.cost_policy
    overhead = subtotal * float(policy.get("overhead_pct", 0)) / 100.0
    contingency = subtotal * float(policy.get("contingency_pct", 0)) / 100.0
    dpp = subtotal + overhead + contingency
    ppn = dpp * float(policy.get("ppn_pct", 0)) / 100.0
    grand = dpp + ppn
    rounding = float(policy.get("rounding", 1) or 1)
    grand_rounded = round(grand / rounding) * rounding if rounding > 1 else grand

    area = spec.floor_area_total()
    group_totals: Dict[str, Dict] = {}
    for row in simple_rows:
        g = group_totals.setdefault(row["group"], {
            "group": row["group"], "group_name": row["group_name"], "amount": 0.0})
        g["amount"] += row["amount"]

    return {
        "spec": spec,
        "elements": elements,
        "charges": ch,
        "items": items,
        "simple": simple_rows,
        "detail": detail,
        "per_room": sorted(per_room_rows, key=lambda r: -r["amount"]),
        "by_group": [group_totals[k] for k in sorted(group_totals)],
        "totals": {
            "area_m2": area,
            "subtotal": subtotal,
            "overhead": overhead,
            "contingency": contingency,
            "dpp": dpp,
            "ppn": ppn,
            "grand_total": grand,
            "grand_total_rounded": grand_rounded,
            "per_m2": grand_rounded / area if area else 0.0,
            "n_items": len(items),
            "n_elements": len(elements),
        },
        "warnings": spec.validate(),
    }

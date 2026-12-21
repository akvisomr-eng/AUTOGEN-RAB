"""
autogen.core.rab
----------------
Penyusun RAB lintas disiplin.

Modul disiplin hanya menghasilkan `Quantity`; di sini semuanya dihargai dengan
RateBook, dijumlahkan, dan direkap per disiplin & per kelompok pekerjaan.

Kenapa dipisah: menambah disiplin baru (mis. mekanikal, plumbing, landscape)
tidak boleh menyentuh satu baris pun di modul RAB. Cukup buat module baru yang
mengembalikan Quantity list.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from .rates import RateBook
from .types import ModuleResult, Quantity


def price_quantities(results: List[ModuleResult], ratebook: RateBook) -> Dict:
    """Hargai seluruh kuantitas + kumpulkan error per modul."""
    items: List[Dict] = []
    errors: List[str] = []

    for res in results:
        for q in res.quantities:
            try:
                rate = ratebook.unit_price(q.boq_item)
            except Exception as exc:                     # noqa: BLE001
                errors.append(f"[{res.kind}] {q.element_id}: {exc}")
                continue

            unit = q.unit or rate["unit"]
            if rate["unit"] and unit and rate["unit"] != unit:
                errors.append(
                    f"[{res.kind}] {q.element_id}: satuan tidak cocok untuk '{q.boq_item}' "
                    f"(kuantitas '{unit}', kartu harga '{rate['unit']}').")
                continue

            qty = q.qty_with_waste
            items.append({
                "discipline": res.kind,
                "discipline_label": res.label,
                "group": rate["group"],
                "group_name": rate["group_name"],
                "boq_item": q.boq_item,
                "item_name": rate["name"],
                "unit": rate["unit"] or unit,
                "qty": qty,
                "qty_base": q.qty,
                "waste_pct": q.waste_pct,
                "unit_price": rate["unit_price"],
                "amount": qty * rate["unit_price"],
                "ahsp_ref": rate["ahsp_ref"],
                "element_id": q.element_id,
                "level": q.level,
                "room": q.room,
                "source_kind": q.source_kind,
                "note": q.note,
            })
    return {"items": items, "errors": errors}


def build_rab(results: List[ModuleResult], ratebook: RateBook, cost_policy: Dict) -> Dict:
    priced = price_quantities(results, ratebook)
    items: List[Dict] = priced["items"]

    # ---- rekap per disiplin ------------------------------------------------
    by_discipline: Dict[str, Dict] = {}
    for res in results:
        by_discipline.setdefault(res.kind, {
            "discipline": res.kind, "label": res.label, "amount": 0.0, "items": 0})
    for it in items:
        row = by_discipline[it["discipline"]]
        row["amount"] += it["amount"]
        row["items"] += 1

    # ---- rekap per disiplin x kelompok -------------------------------------
    by_group: Dict[tuple, Dict] = {}
    for it in items:
        key = (it["discipline"], it["group"])
        row = by_group.setdefault(key, {
            "discipline": it["discipline"], "discipline_label": it["discipline_label"],
            "group": it["group"], "group_name": it["group_name"], "amount": 0.0})
        row["amount"] += it["amount"]

    # ---- rekap per kelompok (lintas disiplin) ------------------------------
    by_group_all: Dict[str, Dict] = {}
    for it in items:
        row = by_group_all.setdefault(it["group"], {
            "group": it["group"], "group_name": it["group_name"], "amount": 0.0})
        row["amount"] += it["amount"]

    subtotal = sum(it["amount"] for it in items)
    overhead = subtotal * float(cost_policy.get("overhead_pct", 0)) / 100.0
    contingency = subtotal * float(cost_policy.get("contingency_pct", 0)) / 100.0
    dpp = subtotal + overhead + contingency
    ppn = dpp * float(cost_policy.get("ppn_pct", 0)) / 100.0
    grand = dpp + ppn
    rounding = float(cost_policy.get("rounding", 1) or 1)
    grand_rounded = round(grand / rounding) * rounding if rounding > 1 else grand

    for row in by_discipline.values():
        row["share"] = row["amount"] / subtotal if subtotal else 0.0

    return {
        "items": items,
        "detail": sorted(items, key=lambda r: (r["discipline"], r["group"], r["boq_item"],
                                               str(r["level"]), str(r["room"]))),
        "by_discipline": sorted(by_discipline.values(), key=lambda r: -r["amount"]),
        "by_group": sorted(by_group.values(),
                           key=lambda r: (r["discipline"], r["group"])),
        "by_group_all": sorted(by_group_all.values(), key=lambda r: r["group"]),
        "results": results,
        "totals": {
            "subtotal": subtotal,
            "overhead": overhead,
            "contingency": contingency,
            "dpp": dpp,
            "ppn": ppn,
            "grand_total": grand,
            "grand_total_rounded": grand_rounded,
            "n_items": len(items),
            "n_elements": sum(len(r.elements) for r in results),
            "n_modules": len(results),
        },
        "errors": priced["errors"] + [e for r in results for e in r.errors],
        "warnings": [w for r in results for w in r.warnings],
    }


def summarize_text(report: Dict) -> str:
    t = report["totals"]
    lines = [
        f"  Subtotal          : Rp {t['subtotal']:,.0f}",
        f"  Overhead & profit : Rp {t['overhead']:,.0f}",
        f"  Kontingensi       : Rp {t['contingency']:,.0f}",
        f"  PPN               : Rp {t['ppn']:,.0f}",
        f"  GRAND TOTAL       : Rp {t['grand_total_rounded']:,.0f}",
        f"  Item / elemen     : {t['n_items']} item, {t['n_elements']} elemen",
        "",
    ]
    for d in report["by_discipline"]:
        lines.append(f"  {d['label'][:34]:<36} Rp {d['amount']:>16,.0f}  {d['share']*100:5.1f}%")
    return "\n".join(lines)

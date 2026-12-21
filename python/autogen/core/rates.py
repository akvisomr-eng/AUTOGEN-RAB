"""
autogen.core.rates
------------------
RateBook: satu atau beberapa kartu harga (material, upah, analisa AHSP) yang
digabung menjadi satu sumber harga untuk seluruh disiplin.

Format kartu harga sama untuk semua disiplin:

    {
      "meta": {...},
      "groups":  [{"code":"A","name":"Pekerjaan Persiapan"}, ...],
      "labor":   [{"code":"L01","name":"Pekerja","unit":"OH","price":130000}, ...],
      "material":[{"code":"M01","name":"Semen 50kg","unit":"sak","price":72000}, ...],
      "work_items": [
        {"code":"AHSP-X", "group":"A", "name":"...", "unit":"m3",
         "markup_pct":12, "ahsp_ref":"...",
         "components":[{"ref":"M01","coef":7.0},{"ref":"L01","coef":0.5}]}
      ]
    }

Harga satuan = (Σ koefisien × harga resource) × (1 + markup%).
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional


class RateError(Exception):
    pass


def _basis_text(sources) -> str:
    if not sources:
        return "kartu harga gabungan"
    if len(sources) == 1:
        return sources[0]["basis"] or sources[0]["id"]
    ids = ", ".join(s["id"] for s in sources)
    return f"Gabungan {len(sources)} kartu harga: {ids}"


class RateBook:
    def __init__(self, data_sources: List[Dict]):
        self.meta = {"basis": "kartu harga gabungan", "currency": "IDR", "files": []}
        self.sources: List[Dict] = []
        self.groups: Dict[str, str] = {}
        self.labor: Dict[str, Dict] = {}
        self.material: Dict[str, Dict] = {}
        self.work_items: Dict[str, Dict] = {}
        self.conflicts: List[str] = []
        for data in data_sources:
            self._merge(data)
        self._price_cache: Dict[str, Dict] = {}

    # ------------------------------------------------------------- merge ----
    def _merge(self, data: Dict) -> None:
        meta = data.get("meta", {})
        if meta.get("basis") or meta.get("id"):
            self.sources.append({"id": meta.get("id", "?"), "title": meta.get("title", ""),
                                 "basis": meta.get("basis", ""), "file": meta.get("_file", "")})
            self.meta["basis"] = _basis_text(self.sources)
        for key in ("currency", "region", "valid_from"):
            if meta.get(key) and not self.meta.get(key):
                self.meta[key] = meta[key]

        for g in data.get("groups", []):
            self.groups[g["code"]] = g["name"]

        for res in data.get("labor", []):
            self._add_resource(self.labor, res, "labor")
        for res in data.get("material", []):
            self._add_resource(self.material, res, "material")

        for item in data.get("work_items", []):
            code = item["code"]
            if code in self.work_items:
                self.conflicts.append(
                    f"Kode pekerjaan '{code}' muncul lebih dari sekali; dipakai definisi terakhir.")
            self.work_items[code] = item

    def _add_resource(self, target: Dict, res: Dict, kind: str) -> None:
        code = res["code"]
        if code in target and float(target[code]["price"]) != float(res["price"]):
            self.conflicts.append(
                f"Resource '{code}' punya harga berbeda antar kartu "
                f"({target[code]['price']} vs {res['price']}); dipakai yang terakhir.")
        row = dict(res)
        row["kind"] = kind
        target[code] = row

    # ------------------------------------------------------------- akses ----
    def resource(self, code: str) -> Optional[Dict]:
        return self.material.get(code) or self.labor.get(code)

    def item(self, code: str) -> Optional[Dict]:
        return self.work_items.get(code)

    def group_name(self, code: str) -> str:
        return self.groups.get(code, code or "-")

    def require(self, code: str) -> Dict:
        item = self.item(code)
        if item is None:
            raise RateError(f"Kode pekerjaan '{code}' tidak ada di kartu harga mana pun.")
        return item

    # -------------------------------------------------------- harga satuan ---
    def unit_price(self, code: str) -> Dict:
        if code in self._price_cache:
            return self._price_cache[code]

        item = self.require(code)
        components: List[Dict] = []
        base = 0.0
        for comp in item.get("components", []):
            res = self.resource(comp["ref"])
            if res is None:
                raise RateError(
                    f"Komponen '{comp['ref']}' pada pekerjaan '{code}' tidak ada di daftar material/upah.")
            coef = float(comp.get("coef", 1))
            line = coef * float(res["price"])
            base += line
            components.append({
                "ref": res["code"], "name": res["name"], "kind": res["kind"],
                "unit": res.get("unit", ""), "coef": coef,
                "price": float(res["price"]), "amount": line,
            })

        markup = float(item.get("markup_pct", 0))
        total = base * (1 + markup / 100.0)
        result = {
            "code": code,
            "name": item["name"],
            "unit": item.get("unit", ""),
            "group": item.get("group", "-"),
            "group_name": self.group_name(item.get("group", "-")),
            "discipline": item.get("discipline", ""),
            "ahsp_ref": item.get("ahsp_ref", "-"),
            "markup_pct": markup,
            "base_cost": base,
            "unit_price": total,
            "components": components,
        }
        self._price_cache[code] = result
        return result


def load_ratebook(files: List[str]) -> RateBook:
    import json
    datas = []
    for path in files:
        if not os.path.exists(path):
            raise RateError(f"Kartu harga tidak ditemukan: {path}")
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        data.setdefault("meta", {})["_file"] = os.path.basename(path)
        datas.append(data)
    if not datas:
        raise RateError("Tidak ada kartu harga yang diberikan.")
    return RateBook(datas)

"""
autogen.spec
------------
Pembaca + validator + normalizer untuk `project.spec.json` dan kartu harga AHSP.

Prinsip: file spec adalah SATU-SATUNYA sumber kebenaran. SketchUp, DXF, XLSX,
IFC semuanya diturunkan dari objek `Spec` yang sama. Kalau ada yang salah,
perbaikannya di spec - bukan di model 3D.
"""

from __future__ import annotations

import json
import os
from typing import Dict, List, Optional

from . import geometry as G
from .core import clash as _clash
from .core.stairs import StairError, compute_stair


class SpecError(Exception):
    pass


# ------------------------------------------------------------------ JSON ----

def load_json(path: str) -> Dict:
    if not os.path.exists(path):
        raise SpecError(f"File tidak ditemukan: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        try:
            return json.load(fh)
        except json.JSONDecodeError as exc:
            raise SpecError(f"JSON tidak valid di {path}: baris {exc.lineno} kolom {exc.colno} - {exc.msg}")


def _resolve(base_dir: str, rel: str) -> str:
    if os.path.isabs(rel):
        return rel
    candidates = [rel, os.path.join(base_dir, rel), os.path.join(base_dir, "..", rel)]
    # path relatif terhadap root repo ("spec/rates/..."): coba naik dari
    # folder spec maupun dari CWD sampai ketemu root yang punya berkasnya.
    for start in (base_dir, os.getcwd()):
        cur = os.path.abspath(start)
        for _ in range(6):
            candidates.append(os.path.join(cur, rel))
            parent = os.path.dirname(cur)
            if parent == cur:
                break
            cur = parent
    for candidate in candidates:
        if os.path.exists(candidate):
            return os.path.abspath(candidate)
    return os.path.abspath(os.path.join(base_dir, rel))


# ----------------------------------------------------------------- Rates ----

class Rates:
    """Kartu harga satuan: upah, material, dan analisa pekerjaan (AHSP)."""

    def __init__(self, data: Dict):
        self.data = data
        self.meta = data.get("meta", {})
        self.groups = {g["code"]: g["name"] for g in data.get("groups", [])}
        self.labor = {m["code"]: m for m in data.get("labor", [])}
        self.material = {m["code"]: m for m in data.get("material", [])}
        self.work_items = {w["code"]: w for w in data.get("work_items", [])}
        self._price_cache: Dict[str, Dict] = {}

    # -- resource -------------------------------------------------------
    def resource(self, code: str) -> Optional[Dict]:
        if code in self.material:
            r = dict(self.material[code])
            r["kind"] = "material"
            return r
        if code in self.labor:
            r = dict(self.labor[code])
            r["kind"] = "labor"
            return r
        return None

    # -- pekerjaan ------------------------------------------------------
    def item(self, code: str) -> Optional[Dict]:
        return self.work_items.get(code)

    def group_name(self, code: str) -> str:
        return self.groups.get(code, code)

    def unit_price(self, code: str) -> Dict:
        """
        Harga satuan = (sum koefisien x harga resource) x (1 + markup).
        Dikembalikan sebagai dict lengkap agar bisa dicetak di sheet AHSP.
        """
        if code in self._price_cache:
            return self._price_cache[code]

        item = self.item(code)
        if item is None:
            raise SpecError(f"Kode pekerjaan '{code}' tidak ada di kartu harga.")

        components = []
        base = 0.0
        for comp in item.get("components", []):
            res = self.resource(comp["ref"])
            if res is None:
                raise SpecError(
                    f"Komponen '{comp['ref']}' pada pekerjaan '{code}' tidak ada di daftar material/upah."
                )
            coef = float(comp.get("coef", 1))
            line = coef * float(res["price"])
            base += line
            components.append({
                "ref": res["code"],
                "name": res["name"],
                "kind": res["kind"],
                "unit": res.get("unit", ""),
                "coef": coef,
                "price": float(res["price"]),
                "amount": line,
            })

        markup = float(item.get("markup_pct", 0))
        total = base * (1 + markup / 100.0)
        result = {
            "code": code,
            "name": item["name"],
            "unit": item.get("unit", ""),
            "group": item.get("group", "-"),
            "group_name": self.group_name(item.get("group", "-")),
            "ahsp_ref": item.get("ahsp_ref", "-"),
            "markup_pct": markup,
            "base_cost": base,
            "unit_price": total,
            "components": components,
        }
        self._price_cache[code] = result
        return result


# ------------------------------------------------------------------ Spec ----

class Spec:
    def __init__(self, data: Dict, rates: Rates, path: str = ""):
        self.data = data
        self.rates = rates
        self.path = path
        self.meta = data.get("meta", {})
        self.conventions = data.get("conventions", {})
        self.cost_policy = data.get("cost_policy", {})
        self.finishes = data.get("finishes", {})
        self.levels = data.get("levels", [])
        self.walls = data.get("walls", [])
        self.openings = data.get("openings", [])
        self.rooms = data.get("rooms", [])
        self.furniture = data.get("furniture", [])
        self.project_extras = data.get("project_extras", [])
        self.stairs = data.get("stairs", [])

        # index
        self._wall = {w["id"]: w for w in self.walls}
        self._room = {r["id"]: r for r in self.rooms}
        self._level = {l["id"]: l for l in self.levels}

        for room in self.rooms:
            room["_poly"] = G.parse_polygon(room["polygon"])
            room["_area_m2"] = G.poly_area_m2(room["_poly"])
            room["_perimeter_m"] = G.poly_perimeter_m(room["_poly"])

    # -- lookup ---------------------------------------------------------
    def level(self, level_id: str) -> Dict:
        return self._level.get(level_id, {"id": level_id, "name": level_id, "elevation": 0,
                                          "wall_height": self.conventions.get("wall_height_default", 3200)})

    def wall(self, wall_id: str) -> Optional[Dict]:
        return self._wall.get(wall_id)

    def room(self, room_id: str) -> Optional[Dict]:
        return self._room.get(room_id)

    def rooms_of(self, level_id: str) -> List[Dict]:
        return [r for r in self.rooms if r.get("level") == level_id]

    def walls_of(self, level_id: str) -> List[Dict]:
        return [w for w in self.walls if w.get("level") == level_id]

    def openings_of(self, level_id: str, wall_id: Optional[str] = None) -> List[Dict]:
        out = [o for o in self.openings if o.get("level") == level_id]
        if wall_id:
            out = [o for o in out if o.get("wall") == wall_id]
        return out

    def furniture_of(self, room_id: str) -> List[Dict]:
        return [f for f in self.furniture if f.get("room") == room_id]

    def floor_area_total(self) -> float:
        return sum(r["_area_m2"] for r in self.rooms)

    def wall_height(self, level_id: str) -> float:
        lv = self.level(level_id)
        return float(lv.get("wall_height", self.conventions.get("wall_height_default", 3200)))

    def ceiling_height(self, room: Dict) -> float:
        ceil = room.get("ceiling") or {}
        return float(ceil.get("height", self.wall_height(room.get("level")) - 400))

    def finish(self, code: str) -> Dict:
        f = self.finishes.get(code)
        if f is None:
            raise SpecError(f"Kode finishing '{code}' tidak didefinisikan di blok 'finishes'.")
        return f

    # -- validasi -------------------------------------------------------
    def validate(self) -> List[str]:
        errs: List[str] = []
        warns: List[str] = []

        if not self.levels:
            errs.append("Tidak ada 'levels'. Minimal satu level harus didefinisikan.")
        level_ids = set(self._level)
        if not self.walls:
            errs.append("Tidak ada dinding di spec.")
        if not self.rooms:
            errs.append("Tidak ada ruang (rooms) di spec.")

        # dinding
        for w in self.walls:
            wid = w.get("id", "?")
            if w.get("level") not in level_ids:
                errs.append(f"Dinding {wid}: level '{w.get('level')}' tidak dikenal.")
            try:
                _, _, _, length = G.wall_vector(w)
            except Exception:
                errs.append(f"Dinding {wid}: koordinat a/b tidak valid.")
                continue
            if length < 1:
                errs.append(f"Dinding {wid}: panjang ~0 mm (titik a = titik b).")
            if float(w.get("thickness", 0)) <= 0:
                errs.append(f"Dinding {wid}: thickness harus > 0.")
            if float(w.get("thickness", 0)) > 400:
                warns.append(f"Dinding {wid}: thickness {w.get('thickness')} mm tidak wajar untuk interior.")

        # opening
        seen = set()
        for o in self.openings:
            oid = o.get("id", "?")
            if oid in seen:
                errs.append(f"ID opening ganda: {oid}")
            seen.add(oid)
            wall = self.wall(o.get("wall", ""))
            if wall is None:
                errs.append(f"Opening {oid}: dinding '{o.get('wall')}' tidak ditemukan.")
                continue
            _, _, _, length = G.wall_vector(wall)
            off = float(o.get("offset", 0))
            width = float(o.get("width", 0))
            if width <= 0:
                errs.append(f"Opening {oid}: width harus > 0.")
            if off < 0 or off + width > length + 0.5:
                errs.append(
                    f"Opening {oid}: offset {off:.0f}+{width:.0f} melewati panjang dinding "
                    f"{wall['id']} ({length:.0f} mm)."
                )
            h = float(o.get("height", 0))
            sill = float(o.get("sill", 0))
            if sill + h > self.wall_height(o.get("level", wall.get("level"))) + 0.5:
                errs.append(
                    f"Opening {oid}: sill {sill:.0f} + height {h:.0f} melebihi tinggi dinding "
                    f"{self.wall_height(o.get('level', wall.get('level'))):.0f} mm."
                )
            if o.get("room") and o["room"] not in self._room:
                warns.append(f"Opening {oid}: room '{o['room']}' tidak dikenal (diabaikan saat hitung).")

        # ruang
        for r in self.rooms:
            rid = r.get("id", "?")
            if r.get("level") not in level_ids:
                errs.append(f"Ruang {rid}: level '{r.get('level')}' tidak dikenal.")
            corners = len(r["_poly"])
            if corners < 3:
                errs.append(f"Ruang {rid}: poligon butuh minimal 3 titik (sekarang {corners}).")
            if r["_area_m2"] < 0.5:
                warns.append(f"Ruang {rid}: luas hanya {r['_area_m2']:.2f} m2 - cek koordinat.")
            if self.ceiling_height(r) > self.wall_height(r.get("level")) + 0.5:
                errs.append(f"Ruang {rid}: tinggi plafon melebihi tinggi dinding.")
            for key in ("floor_finish", "wall_finish", "skirting_finish"):
                code = r.get(key)
                if code and code not in self.finishes:
                    errs.append(f"Ruang {rid}: {key} '{code}' tidak ada di daftar finishes.")
            lower = r.get("wall_finish_lower")
            if lower:
                if lower.get("finish") not in self.finishes:
                    errs.append(f"Ruang {rid}: wall_finish_lower '{lower.get('finish')}' tidak dikenal.")
                if float(lower.get("height", 0)) > self.ceiling_height(r):
                    errs.append(f"Ruang {rid}: tinggi wall_finish_lower melebihi tinggi plafon.")
            ceil = r.get("ceiling") or {}
            for key in ("finish", "paint", "list"):
                code = ceil.get(key)
                if code and code not in self.finishes:
                    errs.append(f"Ruang {rid}: ceiling.{key} '{code}' tidak ada di daftar finishes.")

        # tangga + pelat lantai (multi-lantai)
        seen_stair = set()
        for st in self.stairs:
            sid = st.get("id", "?")
            if sid in seen_stair:
                errs.append(f"ID tangga ganda: {sid}")
            seen_stair.add(sid)
            try:
                g = compute_stair(st, self.levels)
            except StairError as exc:
                errs.append(str(exc))
                continue
            if not (150 <= g["riser_mm"] <= 200):
                warns.append(f"Tangga {sid}: tanjakan aktual {g['riser_mm']:.0f} mm "
                             f"di luar rentang nyaman 150-200 mm.")
            if g["tread_mm"] < 250:
                warns.append(f"Tangga {sid}: tread {g['tread_mm']:.0f} mm < 250 mm (pijak sempit).")
            to_lv = self._level.get(g["to_level"], {})
            if float(to_lv.get("slab_thickness_mm", 0) or 0) > 0:
                void = to_lv.get("slab_void") or []
                if len(void) >= 3:
                    vpoly = G.parse_polygon(void)
                    luar = [pt for pt in g["footprint"] if not G.point_in_poly(pt, vpoly)]
                    if luar:
                        errs.append(
                            f"Tangga {sid}: jejak tangga menembus pelat {g['to_level']} "
                            f"di luar slab_void ({len(luar)} sudut di luar void) — "
                            f"perbesar slab_void atau geser tangga.")
                else:
                    warns.append(
                        f"Tangga {sid}: pelat {g['to_level']} belum punya slab_void di jejak "
                        f"tangga — asumsikan pelat terpotong mengikuti jejak tangga (cek benturan).")

        # pelat per level
        for lv in self.levels:
            t = float(lv.get("slab_thickness_mm", 0) or 0)
            if t < 0:
                errs.append(f"Level {lv.get('id')}: slab_thickness_mm negatif.")
            elif t > 0 and not self.rooms_of(lv.get("id")) and not lv.get("slab_polygon"):
                warns.append(f"Level {lv.get('id')}: pelat didefinisikan tapi tidak ada ruang "
                             f"maupun slab_polygon — luas pelat terhitung 0.")

        # kode pekerjaan harus ada di kartu harga
        codes = set()
        for f in self.finishes.values():
            codes.add(f.get("boq_item"))
        for o in self.openings:
            if o.get("boq_item"):
                codes.add(o["boq_item"])
        for f in self.furniture:
            if f.get("boq_item"):
                codes.add(f["boq_item"])
        for group in ("project_extras",):
            for e in self.data.get(group, []):
                codes.add(e.get("boq_item"))
        for r in self.rooms:
            for e in r.get("extras", []):
                codes.add(e.get("boq_item"))
        for st in self.stairs:
            codes.add(st.get("boq_item") or "AHSP-BETON-STR")
            codes.add(st.get("bekisting_item") or "AHSP-BEKI-STR")
        if any(float(lv.get("slab_thickness_mm", 0) or 0) > 0 for lv in self.levels):
            codes.add("AHSP-BETON-STR")
            codes.add("AHSP-BEKI-STR")
        for code in sorted(c for c in codes if c):
            if self.rates.item(code) is None:
                errs.append(f"Kode pekerjaan '{code}' dipakai di spec tapi tidak ada di kartu harga.")

        # furnitur
        for f in self.furniture:
            fid = f.get("id", "?")
            if f.get("room") not in self._room:
                errs.append(f"Furnitur {fid}: room '{f.get('room')}' tidak ditemukan.")
            if len(f.get("dims", [])) != 3:
                errs.append(f"Furnitur {fid}: dims harus [panjang, lebar/tebal, tinggi] mm.")
            if f.get("measure") not in ("m1", "m2", "m2_front", "unit", "m3"):
                errs.append(f"Furnitur {fid}: measure '{f.get('measure')}' tidak dikenal "
                            "(m1 | m2 | m2_front | unit | m3).")

        # clash ringan furnitur (Fase 2.3, core/clash.py) — peringatan saja,
        # tidak pernah menggagalkan validasi.
        for c in _clash.check_clashes(self.rooms, self.walls,
                                       self.openings, self.furniture):
            warns.append(c["message"])

        if warns:
            errs.extend([])
        self.warnings = warns
        return errs

    # -- ringkasan ------------------------------------------------------
    def summary(self) -> str:
        area = self.floor_area_total()
        n_door = sum(1 for o in self.openings if o.get("kind") == "door")
        n_win = sum(1 for o in self.openings if o.get("kind") == "window")
        base = (f"{self.meta.get('name', 'Proyek')} | {len(self.levels)} lantai | "
                f"{len(self.rooms)} ruang | {area:.2f} m2 | {len(self.walls)} dinding | "
                f"{n_door} pintu | {n_win} jendela | {len(self.furniture)} item furnitur")
        if self.stairs:
            base += f" | {len(self.stairs)} tangga"
        return base


def load_spec(spec_path: str, rate_path: Optional[str] = None) -> Spec:
    data = load_json(spec_path)
    base = os.path.dirname(os.path.abspath(spec_path))
    rates_path = rate_path or data.get("meta", {}).get("rate_file") or "spec/rates/ahsp-interior.json"
    rates_full = _resolve(base, rates_path)
    rates = Rates(load_json(rates_full))
    spec = Spec(data, rates, path=os.path.abspath(spec_path))
    spec.rates_path = rates_full
    return spec

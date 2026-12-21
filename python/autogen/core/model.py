"""
autogen.core.model
------------------
Model proyek bersama (single source of truth untuk LINTAS MODUL).

Sebelum ada modul integrasi, setiap modul hanya tahu spec-nya sendiri. Akibatnya
plumbing tidak tahu ada berapa kamar mandi, elektrikal tidak tahu ada berapa
ruang, dan sipil tidak tahu ada berapa pondasi. Model ini menutup celah itu:
satu deskripsi bangunan & tapak yang dibaca SEMUA modul.

Sumber data (urut prioritas):
  1. blok "model" pada manifest proyek  -> paling berotoritas
  2. gabungan `provides` dari modul yang sudah jalan (mis. interior -> rooms)
  3. asumsi lokal di spec modul (dengan peringatan)

Field yang dipakai lintas modul:
  rooms[]   : id, name, function, area_m2, level, wet, height_m
  roof      : area_m2, slope_deg, material, eave_overhang_m
  facade    : perimeter_m, height_m, openings_m2, material
  site      : plot_area_m2, built_area_m2, driveway_m2, paving_m2, garden_m2, fence_m
  structure : footing_count, footing_volume_m3, footing_area_m2, concrete_m3, slab_area_m2
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

# fungsi ruang yang dianggap "basah" (butuh plumbing & waterproofing)
WET_FUNCTIONS = {"bathroom", "wc", "toilet", "laundry", "kitchen", "pantry", "service"}
WET_KEYWORDS = ("km", "wc", "mandi", "toilet", "cuci", "laundry", "dapur", "pantry",
                "jemuran", "service", "shaft")

# fungsi ruang yang lazimnya butuh titik lampu/stop kontak lebih banyak
ROOM_LIGHT_DENSITY = {          # titik lampu per 9 m2 (dasar praktik, bukan standar lux)
    "living": 1.4, "family": 1.4, "bedroom": 1.2, "kitchen": 1.6, "dining": 1.3,
    "bathroom": 1.0, "terrace": 1.0, "garage": 1.0, "office": 1.5, "service": 1.0,
}


@dataclass
class RoomModel:
    id: str
    name: str
    function: str = "living"
    area_m2: float = 0.0
    level: str = ""
    wet: bool = False
    height_m: float = 3.2

    def as_port(self) -> Dict:
        """Bentuk dict seperti port `rooms` yang disediakan modul interior."""
        return {"id": self.id, "name": self.name, "function": self.function,
                "area_m2": self.area_m2, "level": self.level, "wet": self.wet,
                "height_m": self.height_m}

    @property
    def perimeter_est_m(self) -> float:
        """Keliling pendekatan bila ruang nyaris persegi (untuk lintasan pipa/kabel)."""
        import math
        if self.area_m2 <= 0:
            return 0.0
        return 4.0 * math.sqrt(self.area_m2)


@dataclass
class ProjectModel:
    building_name: str = ""
    floors: int = 1
    rooms: List[RoomModel] = field(default_factory=list)
    roof: Dict = field(default_factory=dict)
    facade: Dict = field(default_factory=dict)
    site: Dict = field(default_factory=dict)
    structure: Dict = field(default_factory=dict)
    level_heights: Dict[str, float] = field(default_factory=dict)
    source: str = "manifest"
    warnings: List[str] = field(default_factory=list)

    # ---- turunan yang dipakai modul lain ----------------------------------
    @property
    def floor_area_m2(self) -> float:
        return sum(r.area_m2 for r in self.rooms)

    @property
    def wet_rooms(self) -> List[RoomModel]:
        return [r for r in self.rooms if r.wet]

    @property
    def room_count(self) -> int:
        return len(self.rooms)

    def rooms_by_function(self, *funcs: str) -> List[RoomModel]:
        return [r for r in self.rooms if r.function in funcs]

    def rooms_of_level(self, level: str) -> List[RoomModel]:
        return [r for r in self.rooms if not level or r.level == level]

    def roof_area(self) -> float:
        if self.roof.get("area_m2"):
            return float(self.roof["area_m2"])
        # pendekatan: luas lantai x faktor kemiringan + overstek
        slope = float(self.roof.get("slope_deg", 30))
        import math
        factor = 1.0 / max(0.35, math.cos(math.radians(min(slope, 60))))
        over = float(self.roof.get("eave_overhang_m", 0.6))
        base = self.floor_area_m2 / max(1, self.floors)
        if base <= 0:
            return 0.0
        side = base ** 0.5
        return (side + 2 * over) ** 2 * factor

    def facade_perimeter(self) -> float:
        if self.facade.get("perimeter_m"):
            return float(self.facade["perimeter_m"])
        base = self.floor_area_m2 / max(1, self.floors)
        return 4 * (base ** 0.5) if base > 0 else 0.0

    def facade_height(self) -> float:
        if self.facade.get("height_m"):
            return float(self.facade["height_m"])
        h = sum(self.level_heights.values()) or 3.2 * self.floors
        return h

    def as_dict(self) -> Dict:
        return {
            "building_name": self.building_name,
            "floors": self.floors,
            "room_count": self.room_count,
            "floor_area_m2": round(self.floor_area_m2, 2),
            "wet_rooms": len(self.wet_rooms),
            "roof_area_m2": round(self.roof_area(), 1),
            "facade_perimeter_m": round(self.facade_perimeter(), 1),
            "site": self.site,
            "structure": self.structure,
            "source": self.source,
        }


def classify_room(name: str, function: str = "") -> tuple:
    """(function, wet) dari nama/fungsi ruang."""
    fn = (function or "").strip().lower()
    low = (name or "").strip().lower()
    if not fn:
        mapping = {
            "kamar tidur": "bedroom", "kamar utama": "bedroom", "tidur": "bedroom",
            "kamar mandi": "bathroom", "km": "bathroom", "wc": "bathroom",
            "dapur": "kitchen", "ruang tamu": "living", "tamu": "living",
            "keluarga": "family", "makan": "dining", "garasi": "garage",
            "carport": "garage", "teras": "terrace", "balkon": "terrace",
            "gudang": "service", "laundry": "laundry", "cuci": "laundry",
            "kerja": "office", "shaft": "service", "tangga": "service",
        }
        fn = next((v for k, v in mapping.items() if k in low), "living")
    wet = fn in WET_FUNCTIONS or any(k in low for k in WET_KEYWORDS)
    return fn, wet


def from_manifest_block(block: Dict) -> ProjectModel:
    """Bangun ProjectModel dari blok 'model' manifest proyek."""
    b = block.get("building", block)
    model = ProjectModel(
        building_name=b.get("name", ""),
        floors=int(b.get("floors", 1) or 1),
        roof=dict(b.get("roof") or {}),
        facade=dict(b.get("facade") or {}),
        site=dict(block.get("site") or b.get("site") or {}),
        structure=dict(block.get("structure") or b.get("structure") or {}),
        source="manifest",
    )
    for lv in b.get("levels", []):
        model.level_heights[lv["id"]] = float(lv.get("height_m", 3.2))

    for r in b.get("rooms", []):
        fn, wet = classify_room(r.get("name", r.get("id", "")), r.get("function", ""))
        model.rooms.append(RoomModel(
            id=r.get("id") or f"RM{len(model.rooms) + 1:02d}",
            name=r.get("name", r.get("id", "")),
            function=fn,
            area_m2=float(r.get("area_m2", 0) or 0),
            level=r.get("level", ""),
            wet=bool(r.get("wet", wet)),
            height_m=float(r.get("height_m") or b.get("wall_height_m", 3.2)),
        ))

    if not model.rooms and b.get("floor_area_m2"):
        model.warnings.append(
            "Model menyebut floor_area_m2 tanpa daftar rooms; modul yang butuh ruang "
            "akan memakai asumsi luas rata-rata.")
    return model


def merge_module_provides(model: ProjectModel, provides: Dict[str, object]) -> ProjectModel:
    """Lengkapi model dari port yang disediakan modul (mis. interior -> rooms)."""
    rooms = provides.get("rooms")
    if rooms and not model.rooms:
        for r in rooms:
            model.rooms.append(RoomModel(
                id=r.get("id", ""), name=r.get("name", ""),
                function=r.get("function", "living"),
                area_m2=float(r.get("area_m2", 0) or 0),
                level=r.get("level", ""), wet=bool(r.get("wet", False)),
                height_m=float(r.get("height_m", 3.2))))
        model.source = "modul"
    elif rooms and model.rooms:
        # deteksi ketidaksesuaian data (ini inti integrasi yang jujur)
        a = sum(r.area_m2 for r in model.rooms)
        b = sum(float(r.get("area_m2", 0) or 0) for r in rooms)
        if a > 0 and b > 0 and abs(a - b) / a > 0.05:
            model.warnings.append(
                f"Luas ruang di manifest ({a:.2f} m2) berbeda >5% dari hasil modul "
                f"interior ({b:.2f} m2). Modul lain memakai angka manifest.")

    for key in ("roof_area_m2", "facade_perimeter_m"):
        if key in provides and not model.structure.get(key):
            model.structure[key] = provides[key]

    struct = provides.get("structure")
    if struct:
        model.structure.update({k: v for k, v in struct.items() if k not in model.structure})
    return model

"""
autogen.core.nesting
--------------------
Penataan (nesting) pola 2D ke atas lembaran/material.

Dipakai oleh:
  * GRC   : panel & krawangan dipotong dari board cetakan / lembar GRC
  * CNC   : cutlist kabinet (multiplek/HPL), signage, panel akustik
  * umum  : optimasi pemakaian plat (MDF, plywood, gypsum, plat besi)

Algoritma: shelf / next-fit-decreasing-height. Bukan yang paling optimal
(itu NP-hard), tapi cepat, deterministik, dan hasilnya mudah diperiksa tukang:
potongan dikelompokkan per baris (shelf) sehingga urutan pemotongan logis.

Fitur yang penting untuk produksi:
  * kerf (lebar mata potong) dan gap antar potongan
  * margin tepi lembar
  * rotasi terlarang untuk material ber-arah (grain/veneer)
  * sisa material dilaporkan sebagai "offcut" yang bisa dipakai ulang
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Part:
    id: str
    w: float                     # lebar (mm)
    h: float                     # tinggi (mm)
    qty: int = 1
    label: str = ""
    allow_rotate: bool = True
    grain: bool = False          # True = tidak boleh dirotasi (material ber-arah)
    holes: List[Dict] = field(default_factory=list)   # [{"x","y","d"}], relatif pojok kiri-bawah
    meta: Dict = field(default_factory=dict)


@dataclass
class Placement:
    part_id: str
    label: str
    sheet: int
    x: float
    y: float
    w: float
    h: float
    rotated: bool = False
    holes: List[Dict] = field(default_factory=list)
    meta: Dict = field(default_factory=dict)

    @property
    def area(self) -> float:
        return self.w * self.h


@dataclass
class Sheet:
    index: int
    width: float
    height: float
    placements: List[Placement] = field(default_factory=list)
    material: str = ""
    oversized: bool = False
    note: str = ""

    @property
    def used_area(self) -> float:
        return sum(p.area for p in self.placements)

    @property
    def sheet_area(self) -> float:
        return self.width * self.height

    @property
    def utilization(self) -> float:
        return self.used_area / self.sheet_area if self.sheet_area else 0.0


def nest(parts: List[Part], sheet_w: float, sheet_h: float, *, kerf: float = 4.0,
         margin: float = 10.0, gap: Optional[float] = None, material: str = "",
         allow_oversized: bool = True) -> List[Sheet]:
    """Tempatkan seluruh part ke lembaran. Mengembalikan daftar Sheet terisi.

    Strategi: shelf nesting dengan "first-fit" antar lembar -- part kecil boleh
    mengisi sisa ruang lembar sebelumnya, sehingga waste jauh lebih kecil
    daripada memaksa urutan lembar.
    """
    gap = kerf if gap is None else gap

    items: List[Part] = []
    for p in parts:
        if int(p.qty) <= 1:
            inst = Part(**{**p.__dict__, "qty": 1})
            inst.id = p.id
            items.append(inst)
        else:
            for i in range(int(p.qty)):
                inst = Part(**{**p.__dict__, "qty": 1})
                inst.id = f"{p.id}#{i + 1}"
                items.append(inst)

    # urutkan: yang paling besar dulu (NFDH), deterministik
    items.sort(key=lambda p: (-max(p.w, p.h), -min(p.w, p.h), p.id))

    usable_w = sheet_w - 2 * margin
    usable_h = sheet_h - 2 * margin
    if usable_w <= 0 or usable_h <= 0:
        raise ValueError("Margin terlalu besar untuk ukuran lembar.")

    states: List[_SheetState] = []

    def new_state() -> "_SheetState":
        sheet = Sheet(index=len(states) + 1, width=sheet_w, height=sheet_h, material=material)
        st = _SheetState(sheet, margin, usable_w, usable_h, gap)
        states.append(st)
        return st

    for part in items:
        if any(st.try_place(part) for st in states):
            continue
        st = new_state()
        if st.try_place(part):
            continue

        # part lebih besar dari lembar standar -> lembar khusus seukuran part
        if not allow_oversized:
            raise ValueError(
                f"Part '{part.id}' ({part.w}x{part.h} mm) tidak muat di lembar "
                f"{sheet_w}x{sheet_h} mm (area berguna {usable_w:.0f}x{usable_h:.0f} mm).")
        states.pop()                                    # batalkan lembar kosong
        w_, h_, rotated_ = _orientations(part)[0]
        big = Sheet(index=len(states) + 1, width=w_ + 2 * margin, height=h_ + 2 * margin,
                    material=material, oversized=True,
                    note=f"lembar khusus {part.id} ({w_:.0f}x{h_:.0f} mm)")
        big.placements.append(Placement(
            part_id=part.id, label=part.label or part.id, sheet=big.index,
            x=margin, y=margin, w=w_, h=h_, rotated=rotated_,
            holes=_transform_holes(part, w_, h_, rotated_), meta=part.meta))
        states.append(_SheetState(big, margin, w_, h_, gap))   # lembar ini tidak diisi lagi
        states[-1].closed = True

    return [st.sheet for st in states]


class _SheetState:
    """Status pengisian satu lembar (shelf aktif + posisi kursor)."""

    def __init__(self, sheet: Sheet, margin: float, usable_w: float, usable_h: float,
                 gap: float):
        self.sheet = sheet
        self.margin = margin
        self.usable_w = usable_w
        self.usable_h = usable_h
        self.gap = gap
        self.cursor_x = 0.0
        self.shelf_y = 0.0
        self.shelf_h = 0.0
        self.closed = False

    def try_place(self, part: Part) -> bool:
        if self.closed:
            return False
        eps = 1e-9

        # 1) lanjut shelf yang sedang aktif
        for w, h, rotated in _orientations(part):
            if self.shelf_h > 0 and w <= self.usable_w - self.cursor_x + eps \
                    and h <= self.shelf_h + eps:
                self._add(part, w, h, rotated, self.cursor_x, self.shelf_y)
                self.cursor_x += w + self.gap
                return True

        # 2) buka shelf baru di lembar ini
        next_y = self.shelf_y + (self.shelf_h + self.gap if self.shelf_h else 0.0)
        for w, h, rotated in _orientations(part):
            if w <= self.usable_w + eps and next_y + h <= self.usable_h + eps:
                self.shelf_y = next_y
                self.shelf_h = h
                self._add(part, w, h, rotated, 0.0, self.shelf_y)
                self.cursor_x = w + self.gap
                return True
        return False

    def _add(self, part, w, h, rotated, dx, dy):
        self.sheet.placements.append(Placement(
            part_id=part.id, label=part.label or part.id, sheet=self.sheet.index,
            x=self.margin + dx, y=self.margin + dy, w=w, h=h, rotated=rotated,
            holes=_transform_holes(part, w, h, rotated), meta=part.meta))


def _orientations(p: Part):
    """(w, h, rotated) - rotasi hanya jika diizinkan."""
    if p.grain or not p.allow_rotate or p.w == p.h:
        return [(p.w, p.h, False)]
    return [(p.w, p.h, False), (p.h, p.w, True)]


def _transform_holes(part: Part, w: float, h: float, rotated: bool) -> List[Dict]:
    if not part.holes:
        return []
    out = []
    for hole in part.holes:
        hx = float(hole.get("x", 0))
        hy = float(hole.get("y", 0))
        if rotated:
            hx, hy = hy, part.w - hx
        out.append({"x": hx, "y": hy, "d": float(hole.get("d", 0)),
                    "kind": hole.get("kind", "drill")})
    return out


def summarize(sheets: List[Sheet], kerf: float = 4.0) -> Dict:
    total_parts = sum(len(s.placements) for s in sheets)
    oversized = [p.part_id for s in sheets if s.oversized for p in s.placements]
    used = sum(s.used_area for s in sheets)
    area = sum(s.sheet_area for s in sheets)
    return {
        "sheets": len(sheets),
        "parts": total_parts,
        "sheet_area_m2": round(area / 1e6, 3),
        "used_area_m2": round(used / 1e6, 3),
        "utilization": round(used / area, 3) if area else 0.0,
        "waste_area_m2": round((area - used) / 1e6, 3),
        "kerf_mm": kerf,
        "oversized_parts": oversized,
    }

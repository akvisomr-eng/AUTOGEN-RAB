"""
autogen.core.types
------------------
Kontrak bersama untuk SEMUA disiplin (interior, GRC, struktur, jalan, CNC).

Setiap modul disiplin hanya perlu menghasilkan `Quantity` (kuantitas + kode
pekerjaan). Semua sisanya -- harga satuan, AHSP, RAB detail, rekapitulasi,
export Excel -- dikerjakan oleh core secara seragam. Itulah sebabnya
menambah disiplin baru tidak menyentuh logika RAB sama sekali.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Quantity:
    """Satu baris kuantitas hasil hitungan geometri/parameter."""

    boq_item: str                     # kode pekerjaan di kartu harga
    qty: float                        # sebelum waste
    unit: Optional[str] = None        # kosong = ikut satuan di kartu harga
    discipline: str = ""              # interior | grc | struktur | jalan
    element_id: str = ""              # id elemen sumber (W01, GP-01, K1, STA0-100)
    level: str = ""                   # L1 / zona
    room: str = ""                    # ruang / segmen
    source_kind: str = ""             # wall | panel | concrete | earthwork | ...
    note: str = ""
    waste_pct: float = 0.0
    meta: Dict[str, Any] = field(default_factory=dict)

    @property
    def qty_with_waste(self) -> float:
        return self.qty * (1 + self.waste_pct / 100.0)


@dataclass
class ModuleResult:
    """Hasil lengkap satu modul disiplin untuk satu proyek."""

    kind: str
    label: str
    spec_path: str
    provides: Dict[str, Any] = field(default_factory=dict)  # keluaran utk modul lain
    quantities: List[Quantity] = field(default_factory=list)
    elements: List[Dict[str, Any]] = field(default_factory=list)   # baris BIM/takeoff
    extras: Dict[str, Any] = field(default_factory=dict)           # tabel khusus modul
    drawings: List[str] = field(default_factory=list)              # file yang dihasilkan
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)
    summary: Dict[str, Any] = field(default_factory=dict)          # angka kunci utk UI

    @property
    def ok(self) -> bool:
        return not self.errors


@dataclass
class ModuleInfo:
    """Metadata untuk menu/aplikasi + kontrak integrasi antar modul."""

    kind: str
    label: str
    description: str
    icon: str = "■"
    outputs: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    version: str = "1.0.0"
    group: str = "lain"                       # arsitektur | struktur | mep | sipil
    # kontrak: nama port yang disediakan & dibutuhkan dari modul lain
    provides: Dict[str, str] = field(default_factory=dict)   # {port: deskripsi}
    requires: List[str] = field(default_factory=list)         # [port]

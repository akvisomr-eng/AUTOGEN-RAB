"""
autogen.core.integration
------------------------
Bus integrasi antar modul.

Masalah yang diselesaikan: satu proyek jarang dikerjakan satu disiplin. Kalau
interior menyebut 2 kamar mandi, maka plumbing WAJIB tahu; kalau struktur
menghasilkan 12 footplat, maka sipil WAJIB tahu ada 12 lubang galian. Tanpa bus
ini, setiap modul menebak sendiri dan RAB-nya tidak nyambung.

Cara kerja:

  1. Setiap modul mendeklarasikan kontrak di `INFO`:
         provides = {"rooms": "...", "wet_rooms": "..."}   (port yang diisi)
         requires = ["rooms"]                               (port yang dibutuhkan)
  2. Bus mengurutkan modul secara **topologis**: penyedia port jalan lebih dulu.
     Kalau ada port yang dibutuhkan tapi tidak ada penyedianya, modul tetap
     jalan dengan asumsi internalnya — dan itu DICATAT sebagai peringatan,
     bukan disembunyikan.
  3. Setelah modul selesai, `ModuleResult.provides` diisikan ke konteks bersama.
  4. Setiap pemakaian data lintas modul dicatat sebagai `IntegrationEvent`
     (aturan, sumber, tujuan, angka, tingkat keyakinan) → menjadi **jejak audit**
     yang tampil di aplikasi dan di workbook RAB.

Prinsip: integrasi otomatis, tetapi tidak ajaib. Setiap angka yang berasal dari
modul lain selalu bisa ditelusuri kembali ke asalnya.
"""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .model import ProjectModel
from .types import ModuleInfo, ModuleResult

# tingkat keyakinan integrasi
CONF_HIGH = "tinggi"      # data langsung dari modul sumber (mis. jumlah KM)
CONF_MED = "sedang"       # diturunkan dengan aturan baku (mis. 1 titik/9 m2)
CONF_ASSUME = "asumsi"    # tidak ada penyedia port, memakai default


@dataclass
class IntegrationEvent:
    rule: str
    source: str
    target: str
    detail: str
    qty: float = 0.0
    unit: str = ""
    boq_items: List[str] = field(default_factory=list)
    confidence: str = CONF_HIGH
    at: str = ""

    def __post_init__(self):
        if not self.at:
            self.at = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def as_dict(self) -> Dict:
        return {
            "rule": self.rule, "source": self.source, "target": self.target,
            "detail": self.detail, "qty": round(self.qty, 3), "unit": self.unit,
            "boq_items": self.boq_items, "confidence": self.confidence,
            "at": self.at,
        }


class SharedContext:
    """Konteks bersama selama satu proyek dijalankan."""

    def __init__(self, model: Optional[ProjectModel] = None):
        self.model = model or ProjectModel()
        self.provided: Dict[str, Tuple[str, Any]] = {}     # port -> (modul, nilai)
        self.events: List[IntegrationEvent] = []
        self.warnings: List[str] = []
        self.consumed_by: Dict[str, List[str]] = {}

    # ---- penyediaan ------------------------------------------------------
    def absorb(self, res: ModuleResult) -> None:
        for port, value in (res.provides or {}).items():
            if port in self.provided and self.provided[port][0] != res.kind:
                prev_mod, prev_val = self.provided[port]
                if port == "rooms" and _rooms_consistent(prev_val, value):
                    self.consumed_by.setdefault(port, []).append(f"{res.kind} (verifikasi)")
                    continue
                self.warnings.append(
                    f"Port '{port}' disediakan oleh '{prev_mod}' dan juga '{res.kind}' "
                    f"dengan nilai berbeda; dipakai penyedia pertama agar hasil deterministik.")
                continue
            self.provided[port] = (res.kind, value)

    # ---- pemakaian -------------------------------------------------------
    def has(self, port: str) -> bool:
        return port in self.provided

    def provider(self, port: str) -> Optional[str]:
        return self.provided[port][0] if port in self.provided else None

    def get(self, port: str, default: Any = None) -> Any:
        return self.provided[port][1] if port in self.provided else default

    def consume(self, port: str, consumer: str, *, rule: str, detail: str,
                qty: float = 0.0, unit: str = "", boq_items: Optional[List[str]] = None,
                confidence: str = CONF_HIGH) -> Tuple[Any, bool]:
        """Ambil port + catat jejak audit. Mengembalikan (nilai, tersedia?)."""
        if port in self.provided:
            src, value = self.provided[port]
            self.consumed_by.setdefault(port, []).append(consumer)
            self.events.append(IntegrationEvent(
                rule=rule, source=src, target=consumer, detail=detail,
                qty=float(qty or 0), unit=unit, boq_items=list(boq_items or []),
                confidence=confidence))
            return value, True
        self.warnings.append(
            f"[{consumer}] port '{port}' tidak tersedia (belum ada modul penyedia / "
            f"modul penyedia belum dijalankan) → memakai asumsi internal.")
        self.events.append(IntegrationEvent(
            rule=rule, source="(tidak ada)", target=consumer,
            detail=f"{detail} — memakai asumsi internal", qty=float(qty or 0),
            unit=unit, boq_items=list(boq_items or []), confidence=CONF_ASSUME))
        return None, False

    # ---- ringkasan -------------------------------------------------------
    def summary(self) -> Dict:
        by_rule: Dict[str, Dict] = {}
        for ev in self.events:
            row = by_rule.setdefault(ev.rule, {
                "rule": ev.rule, "source": ev.source, "target": ev.target,
                "count": 0, "confidence": ev.confidence, "detail": ev.detail})
            row["count"] += 1
        ports = [{
            "port": p, "provider": mod,
            "consumers": sorted(set(self.consumed_by.get(p, []))),
            "type": type(val).__name__,
        } for p, (mod, val) in sorted(self.provided.items())]
        return {
            "ports": ports,
            "events": [e.as_dict() for e in self.events],
            "rules": sorted(by_rule.values(), key=lambda r: (r["target"], r["rule"])),
            "n_links": len(self.events),
            "n_ports": len(self.provided),
            "warnings": list(self.warnings),
        }


def _rooms_consistent(a, b, tol: float = 0.02) -> bool:
    """Apakah dua daftar ruang menyatakan luas total yang sama (±2%)?"""
    try:
        sa = sum(float(r.get("area_m2", 0) or 0) for r in a)
        sb = sum(float(r.get("area_m2", 0) or 0) for r in b)
    except (TypeError, AttributeError):
        return False
    if sa <= 0 or sb <= 0:
        return False
    return abs(sa - sb) / max(sa, sb) <= tol


def order_modules(infos: List[ModuleInfo], preprovided: Optional[List[str]] = None) -> Tuple[List[ModuleInfo], List[str]]:
    """Urutkan modul agar penyedia port berjalan lebih dulu (topological sort).

    Modul yang port-nya tidak tersedia tetap dijalankan (degradasi anggun),
    tetapi dicatat sebagai peringatan supaya tidak menipu.
    """
    by_kind = {i.kind: i for i in infos}
    providers: Dict[str, str] = {}
    for i in infos:
        for port in i.provides:
            providers.setdefault(port, i.kind)

    warnings: List[str] = []
    order: List[str] = []
    state: Dict[str, int] = {}          # 1 = sedang dikunjungi, 2 = selesai

    def visit(kind: str, chain: Tuple[str, ...] = ()):
        if state.get(kind) == 2:
            return
        if state.get(kind) == 1:
            warnings.append(f"Siklus dependensi terdeteksi: {' -> '.join(chain + (kind,))}; "
                            f"urutan dipotong di sini.")
            return
        state[kind] = 1
        info = by_kind.get(kind)
        if info:
            for port in info.requires:
                src = providers.get(port)
                if src is None:
                    continue
                if src == kind:
                    continue
                visit(src, chain + (kind,))
        state[kind] = 2
        order.append(kind)

    for i in infos:
        visit(i.kind)

    pre = set(preprovided or [])
    for i in infos:
        for port in i.requires:
            if port in pre:
                continue
            if port not in providers:
                warnings.append(
                    f"Modul '{i.kind}' membutuhkan port '{port}', tetapi tidak ada modul "
                    f"lain yang menyediakannya di proyek ini.")
    return [by_kind[k] for k in order if k in by_kind], warnings

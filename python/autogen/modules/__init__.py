"""
autogen.modules
---------------
Registry modul disiplin. Setiap modul WAJIB menyediakan:

    INFO : ModuleInfo          metadata untuk menu
    run(spec_path, ratebook, out_dir=None) -> ModuleResult

Menambah disiplin baru = tambah satu file di sini + satu baris di MODULE_ORDER.
Tidak ada perubahan di core (RAB, Excel, CLI, UI).
"""

from __future__ import annotations

from typing import Dict, List

from ..core.types import ModuleInfo, ModuleResult
from . import (eksterior, elektrikal, grc, interior, jalan, jembatan, piping,
               plumbing, sipil, struktur)

MODULE_ORDER = ["interior", "struktur", "eksterior", "grc",
                "sipil", "plumbing", "elektrikal", "piping", "jalan", "jembatan"]

MODULES = {m.INFO.kind: m for m in (interior, struktur, eksterior, grc, sipil,
                                    plumbing, elektrikal, piping, jalan, jembatan)}


def list_modules() -> List[ModuleInfo]:
    return [MODULES[k].INFO for k in MODULE_ORDER if k in MODULES]


def get_module(kind: str):
    if kind not in MODULES:
        raise KeyError(
            f"Modul '{kind}' tidak dikenal. Tersedia: {', '.join(MODULES)}")
    return MODULES[kind]


def run_module(kind: str, spec_path: str, ratebook, out_dir=None, ctx=None) -> ModuleResult:
    try:
        return get_module(kind).run(spec_path, ratebook, out_dir, ctx=ctx)
    except TypeError:
        # modul lama yang belum menerima ctx
        return get_module(kind).run(spec_path, ratebook, out_dir)


def detect_kind(spec_path: str) -> str:
    """Tebak jenis modul dari spec JSON (dipakai UI saat file diunggah)."""
    import json
    try:
        with open(spec_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:                                       # noqa: BLE001
        return "interior"
    kind = (data.get("meta") or {}).get("kind")
    if kind in MODULES:
        return kind
    if data.get("members"):
        return "struktur"
    if data.get("panels"):
        return "grc"
    if data.get("roof") or data.get("facade") or data.get("hardscape"):
        return "eksterior"
    if data.get("fixtures_per_wet_room") or data.get("septic"):
        return "plumbing"
    if data.get("points") or data.get("protection"):
        return "elektrikal"
    if data.get("retaining") or data.get("earthwork"):
        return "sipil" if not data.get("layers") else "jalan"
    if data.get("lines"):
        return "piping"
    if data.get("layers") or data.get("earthwork") or data.get("drainage"):
        return "jalan"
    if data.get("bridge"):
        return "jembatan"
    return "interior"

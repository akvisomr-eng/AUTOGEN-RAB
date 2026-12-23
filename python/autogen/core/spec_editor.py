"""
autogen.core.spec_editor
------------------------
Mesin di balik "Editor Spec" visual pada dashboard (roadmap Fase 1.2):
memuat, memvalidasi, menemplate-kan, dan menyimpan spec interior JSON
tanpa menyentuh JSON secara manual.

Prinsip sama dengan modul lain di repo ini — satu sumber kebenaran:
editor hanya mengedit dict spec yang sama dengan yang dibaca CLI/pipeline,
dan TIDAK PERNAH menulis berkas yang tidak lolos `Spec.validate()`.
Validasi memakai validator yang persis sama dengan yang dipakai pipeline
interior (`autogen.spec.Spec.validate`), dengan seluruh kartu harga di
`spec/rates/*.json` digabung (RateBook), jadi kode BOQ dari disiplin mana
pun ikut terverifikasi.

Berkas hasil simpan hanya boleh berada di dalam `spec/` (di luar
`spec/rates/` dan `spec/schema/`) — editor tidak bisa menulis ke tempat
lain di repo.
"""

from __future__ import annotations

import copy
import datetime
import glob
import json
import os
import re
from typing import Dict, List, Optional

from ..spec import Spec
from .rates import load_ratebook

ROOM_FUNCTIONS = ("living", "bedroom", "kitchen", "bathroom", "dining",
                  "laundry", "office", "service", "corridor", "storage")


class SpecEditorError(Exception):
    """Error validasi/penyimpanan editor; `errors` berisi daftar pesan."""

    def __init__(self, errors: List[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


# ------------------------------------------------------------------ util ----

def clean_data(data: Dict) -> Dict:
    """Salin spec tanpa kunci internal (berawalan '_', mis. _poly/_area_m2)."""
    if isinstance(data, dict):
        return {k: clean_data(v) for k, v in data.items() if not k.startswith("_")}
    if isinstance(data, list):
        return [clean_data(v) for v in data]
    return data


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return slug or "spec-baru"


def ratebook_of(root: str):
    """Semua kartu harga di spec/rates/*.json digabung jadi satu RateBook."""
    files = sorted(glob.glob(os.path.join(root, "spec", "rates", "*.json")))
    if not files:
        raise SpecEditorError([f"Tidak ada kartu harga di {root}/spec/rates/"])
    return load_ratebook(files)


# -------------------------------------------------------------- validasi ----

def validate_data(data: Dict, root: str) -> Dict:
    """Validasi dict spec. Mengembalikan {valid, errors, warnings, summary}.

    Tidak melempar exception untuk spec rusak — semua kegagalan dilaporkan
    sebagai pesan di `errors` supaya UI bisa menunjukkannya sekaligus.
    """
    if not isinstance(data, dict) or not data:
        return {"valid": False, "errors": ["Spec kosong / bukan objek JSON."],
                "warnings": [], "summary": {}}
    try:
        rates = ratebook_of(root)
    except Exception as exc:                                    # noqa: BLE001
        return {"valid": False, "errors": [f"Kartu harga tidak terbaca: {exc}"],
                "warnings": [], "summary": {}}
    work = clean_data(copy.deepcopy(data))
    try:
        spec = Spec(work, rates)
    except Exception as exc:                                    # noqa: BLE001
        return {"valid": False,
                "errors": [f"Struktur spec tidak bisa diparsing: {exc}"],
                "warnings": [], "summary": {}}
    try:
        errors = spec.validate()
    except Exception as exc:                                    # noqa: BLE001
        return {"valid": False,
                "errors": [f"Validasi gagal di tengah jalan: {exc}"],
                "warnings": [], "summary": {}}
    summary = {
        "name": spec.meta.get("name", ""),
        "levels": len(spec.levels),
        "rooms": len(spec.rooms),
        "walls": len(spec.walls),
        "openings": len(spec.openings),
        "furniture": len(spec.furniture),
        "area_m2": round(spec.floor_area_total(), 2),
    }
    return {"valid": not errors, "errors": list(errors),
            "warnings": list(getattr(spec, "warnings", [])), "summary": summary}


# ---------------------------------------------------------------- template --

def template_spec(name: str = "Proyek Baru", client: str = "",
                  location: str = "") -> Dict:
    """Spec interior minimal yang valid: rumah 6x4,5 m, 2 ruang, 1 lantai.

    Titik awal "dari nol" di editor — geometri masih bisa digeser bebas
    lewat kolom koordinat, finishing lewat tabel finishing.
    """
    ceil = {"type": "flat", "finish": "GYP-9", "height": 2800,
            "paint": "CAT-PLH", "list": "LIST-GYP"}
    return {
        "meta": {
            "spec_version": "1.0",
            "id": "PRJ-BARU",
            "name": name or "Proyek Baru",
            "client": client or "-",
            "location": location or "-",
            "discipline": "Interior Fit-Out",
            "unit": "mm",
            "currency": "IDR",
            "date": datetime.date.today().isoformat(),
            "rate_file": "spec/rates/ahsp-interior.json",
            "designer": "Editor Spec AutoGen RAB",
            "note": "Template bawaan editor spec visual. Sesuaikan ruang, "
                    "dinding, bukaan, dan finishing sebelum dihitung RAB.",
        },
        "conventions": {
            "wall_input": "centerline",
            "wall_height_default": 3200,
            "opening_offset_origin": "titik A dinding (centerline), diukur ke arah titik B",
            "opening_position": "center opening = offset + width/2",
            "ceiling_drop_default": 400,
            "skirting_height": 100,
        },
        "cost_policy": {
            "overhead_pct": 8.0,
            "contingency_pct": 5.0,
            "ppn_pct": 11.0,
            "rounding": 1000,
        },
        "finishes": {
            "TL-6060": {"name": "Keramik lantai 60x60 matte", "boq_item": "AHSP-FLR-600", "unit": "m2", "waste_pct": 5},
            "TL-3030": {"name": "Keramik lantai 30x30 anti-slip", "boq_item": "AHSP-FLR-303", "unit": "m2", "waste_pct": 5},
            "SKT-10": {"name": "Skirting keramik h=100 mm", "boq_item": "AHSP-FLR-SKT", "unit": "m1", "waste_pct": 3},
            "CAT-INT": {"name": "Cat interior emulsion 2 lapis", "boq_item": "AHSP-WAL-PNT", "unit": "m2", "waste_pct": 0},
            "TIL-3060": {"name": "Keramik dinding 30x60", "boq_item": "AHSP-WAL-TIL", "unit": "m2", "waste_pct": 6},
            "GYP-9": {"name": "Plafon gypsum 9 mm flat", "boq_item": "AHSP-CLG-GYP", "unit": "m2", "waste_pct": 4},
            "LIST-GYP": {"name": "List profil gypsum", "boq_item": "AHSP-CLG-LIST", "unit": "m1", "waste_pct": 3},
            "CAT-PLH": {"name": "Cat plafon 2 lapis", "boq_item": "AHSP-CLG-PNT", "unit": "m2", "waste_pct": 0},
        },
        "levels": [
            {"id": "L1", "name": "Lantai 1", "elevation": 0, "wall_height": 3200},
        ],
        "walls": [
            {"id": "W01", "level": "L1", "a": [0, 0], "b": [6000, 0], "thickness": 150, "height": 3200, "type": "exterior", "ifc_class": "IfcWallStandardCase"},
            {"id": "W02", "level": "L1", "a": [6000, 0], "b": [6000, 4500], "thickness": 150, "height": 3200, "type": "exterior", "ifc_class": "IfcWallStandardCase"},
            {"id": "W03", "level": "L1", "a": [6000, 4500], "b": [0, 4500], "thickness": 150, "height": 3200, "type": "exterior", "ifc_class": "IfcWallStandardCase"},
            {"id": "W04", "level": "L1", "a": [0, 4500], "b": [0, 0], "thickness": 150, "height": 3200, "type": "exterior", "ifc_class": "IfcWallStandardCase"},
            {"id": "W05", "level": "L1", "a": [3000, 0], "b": [3000, 4500], "thickness": 100, "height": 3200, "type": "interior", "ifc_class": "IfcWallStandardCase"},
        ],
        "openings": [
            {"id": "OPD-01", "level": "L1", "wall": "W01", "room": "R01", "kind": "door", "type": "pintu_utama", "offset": 1000, "width": 1000, "height": 2200, "sill": 0, "leaf": "double", "boq_item": "AHSP-DR-PNL"},
            {"id": "OPW-01", "level": "L1", "wall": "W01", "room": "R01", "kind": "window", "type": "jendela_aluminium", "offset": 3500, "width": 1500, "height": 1200, "sill": 900, "boq_item": "AHSP-WN-ALU"},
            {"id": "OPD-02", "level": "L1", "wall": "W05", "room": "R02", "kind": "door", "type": "pintu_interior", "offset": 1800, "width": 800, "height": 2100, "sill": 0, "leaf": "single", "boq_item": "AHSP-DR-PNL"},
        ],
        "rooms": [
            {"id": "R01", "level": "L1", "name": "Ruang Utama", "function": "living",
             "polygon": [[75, 75], [2925, 75], [2925, 4425], [75, 4425]],
             "floor_finish": "TL-6060", "wall_finish": "CAT-INT",
             "skirting_finish": "SKT-10", "ceiling": dict(ceil), "extras": []},
            {"id": "R02", "level": "L1", "name": "Kamar Tidur", "function": "bedroom",
             "polygon": [[3075, 75], [5925, 75], [5925, 4425], [3075, 4425]],
             "floor_finish": "TL-6060", "wall_finish": "CAT-INT",
             "skirting_finish": "SKT-10", "ceiling": dict(ceil), "extras": []},
        ],
        "furniture": [],
        "project_extras": [
            {"boq_item": "AHSP-A01", "qty": 1, "unit": "ls",
             "note": "proteksi & kebersihan selama pelaksanaan"},
        ],
    }


# ------------------------------------------------------------------ simpan --

FORBIDDEN_PARTS = (os.sep + "rates" + os.sep, os.sep + "schema" + os.sep)


def resolve_save_path(root: str, rel: str) -> str:
    """Path absolut tujuan simpan; wajib di dalam spec/ dan bukan rates/schema."""
    rel = (rel or "").replace("\\", "/").strip()
    if not rel:
        raise SpecEditorError(["Path tujuan simpan kosong."])
    if not rel.endswith(".json"):
        raise SpecEditorError(["Berkas spec harus ber-ekstensi .json."])
    spec_dir = os.path.abspath(os.path.join(root, "spec"))
    target = os.path.abspath(os.path.join(root, rel))
    if target != spec_dir and not target.startswith(spec_dir + os.sep):
        raise SpecEditorError(["Editor spec hanya boleh menyimpan di dalam folder spec/."])
    if any(p in target for p in FORBIDDEN_PARTS):
        raise SpecEditorError(["Tidak boleh menimpa kartu harga (spec/rates/) atau skema (spec/schema/)."])
    return target


def save_data(data: Dict, root: str, rel: str, overwrite: bool = False) -> Dict:
    """Validasi lalu tulis spec ke `rel` (relatif terhadap root repo).

    Menolak menulis bila validasi gagal — berkas rusak tidak pernah masuk repo
    dari editor. Mengembalikan {path (relatif), warnings, summary}.
    """
    report = validate_data(data, root)
    if not report["valid"]:
        raise SpecEditorError(report["errors"])
    target = resolve_save_path(root, rel)
    if os.path.exists(target) and not overwrite:
        raise SpecEditorError([f"Berkas '{rel}' sudah ada. Pilih nama lain atau centang timpa."])
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(clean_data(data), fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return {"path": os.path.relpath(target, root).replace(os.sep, "/"),
            "warnings": report["warnings"], "summary": report["summary"]}


def load_data(root: str, rel: str) -> Dict:
    """Baca spec dari repo (hanya di dalam spec/, bukan rates/schema)."""
    target = resolve_save_path(root, rel)
    if not os.path.isfile(target):
        raise SpecEditorError([f"Berkas spec tidak ditemukan: {rel}"])
    with open(target, encoding="utf-8") as fh:
        try:
            return json.load(fh)
        except json.JSONDecodeError as exc:
            raise SpecEditorError([f"JSON tidak valid ({rel}): baris {exc.lineno} - {exc.msg}"]) from exc

"""Tes payload sinkronisasi Supabase (tanpa jaringan / tanpa kunci)."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sync_supabase", ROOT / "tools" / "sync_supabase.py")
sync = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sync)

SUMMARY = json.loads((ROOT / "hasil" / "rab" / "rab-summary-demo-denah-klien.json")
                     .read_text(encoding="utf-8"))


def test_project_row_dari_summary_asli():
    row = sync.project_row(SUMMARY)
    assert row["slug"] == "demo-denah-klien"
    assert row["grand_total"] == 284724000.0
    assert row["item_count"] == 88
    assert row["modules"] == ["interior", "struktur", "elektrikal", "plumbing"] or \
        set(row["modules"]) == {"interior", "struktur", "elektrikal", "plumbing"}


def test_rab_item_rows_88_dan_terpetakan():
    rows = sync.rab_item_rows(SUMMARY, "00000000-0000-0000-0000-000000000001")
    assert len(rows) == 88
    assert rows[0]["project_id"] == "00000000-0000-0000-0000-000000000001"
    assert rows[0]["order_index"] == 0
    assert all(r["description"] and r["unit"] for r in rows)
    struktur = [r for r in rows if r["discipline"] == "struktur"]
    assert struktur and all(r["amount"] and r["amount"] > 0 for r in struktur)


def test_ratebook_rows_lengkap():
    prices, templates, comps = sync.ratebook_rows(ROOT)
    assert len(prices) == 224
    assert len(templates) == 117
    assert sum(len(v) for v in comps.values()) == 511
    assert {p["category"] for p in prices} == {"Bahan", "Upah"}
    # setiap komponen AHSP punya coef positif
    assert all(c["coef"] and c["coef"] > 0 for lst in comps.values() for c in lst)


def test_modules_catalog_10_modul():
    rows = sync.modules_catalog_rows()
    assert [r["kind"] for r in rows] == sync.MODULE_KINDS
    interior = rows[0]
    assert interior["label"] == "Interior & Arsitektur"
    assert "rooms" in interior["provides"]


def test_dry_run_459_item_6_proyek():
    d = sync.dry_run(ROOT)
    assert len(d["projects"]) == 6
    assert d["rab_items"] == 459
    assert d["price_library"] == 224
    assert d["modules_catalog"] == 10
    assert d["model3d_stats"]["footing"] == 12
    assert d["model3d_stats"]["rebar_lines"] == 522

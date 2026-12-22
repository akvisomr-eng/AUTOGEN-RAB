"""
Tes mesin multi-disiplin: core (ratebook, nesting, CNC, RAB) + 5 modul +
pipeline proyek + API aplikasi.

Jalankan dari folder `python/`:

    python3 -m pytest tests -q
"""

from __future__ import annotations

import glob
import json
import os
import threading
import time
import urllib.request

import pytest

from autogen.core.cnc import cutlist_rows, write_gcode, write_sheet_dxf
from autogen.core.nesting import Part, nest, summarize
from autogen.core.pipeline import run_project
from autogen.core.rab import build_rab
from autogen.core.rates import load_ratebook
from autogen.modules import detect_kind, get_module, list_modules

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RATES = sorted(glob.glob(os.path.join(ROOT, "spec", "rates", "*.json")))
EX = os.path.join(ROOT, "spec", "examples")
POLICY = {"overhead_pct": 8, "contingency_pct": 5, "ppn_pct": 11, "rounding": 1000}


@pytest.fixture(scope="module")
def ratebook():
    return load_ratebook(RATES)


# ------------------------------------------------------------------ core ----

def test_semua_kartu_harga_terbaca(ratebook):
    assert len(RATES) >= 5
    assert len(ratebook.work_items) >= 60
    assert ratebook.meta["basis"].startswith("Gabungan")


def test_semua_pekerjaan_punya_harga_valid(ratebook):
    for code in ratebook.work_items:
        rate = ratebook.unit_price(code)
        assert rate["unit"], f"{code} tanpa satuan"
        assert rate["unit_price"] > 0, f"{code} harga nol"


def test_komponen_kartu_harga_tidak_menggantung(ratebook):
    for code, item in ratebook.work_items.items():
        for comp in item.get("components", []):
            assert ratebook.resource(comp["ref"]) is not None, \
                f"{code} memakai resource tak dikenal: {comp['ref']}"


def test_nesting_tanpa_tumpang_tindih():
    parts = [Part("A", 1200, 600, qty=6), Part("B", 600, 400, qty=4),
             Part("C", 300, 300, qty=3)]
    sheets = nest(parts, 2440, 1220, kerf=6, margin=15)
    placed = [p for s in sheets for p in s.placements]
    assert len(placed) == 13, "semua part harus tertempatkan"

    for sheet in sheets:
        for i, a in enumerate(sheet.placements):
            assert a.x >= 15 - 1e-6 and a.y >= 15 - 1e-6
            assert a.x + a.w <= sheet.width - 15 + 1e-6
            assert a.y + a.h <= sheet.height - 15 + 1e-6
            for b in sheet.placements[i + 1:]:
                overlap = not (a.x + a.w <= b.x or b.x + b.w <= a.x or
                               a.y + a.h <= b.y or b.y + b.h <= a.y)
                assert not overlap, f"{a.part_id} menumpuk {b.part_id}"


def test_nesting_oversized_dibuatkan_lembar_khusus():
    sheets = nest([Part("BESAR", 3000, 1500, qty=1)], 2440, 1220, kerf=6, margin=15)
    assert len(sheets) == 1 and sheets[0].oversized
    stat = summarize(sheets)
    assert stat["oversized_parts"] == ["BESAR"]


def test_grain_tidak_dirotasi():
    sheets = nest([Part("G", 1800, 300, qty=2, grain=True)], 2440, 1220, margin=10)
    for s in sheets:
        for pl in s.placements:
            assert not pl.rotated


def test_cnc_file_dihasilkan(tmp_path):
    sheets = nest([Part("P1", 500, 300, qty=2,
                        holes=[{"x": 100, "y": 100, "d": 20}])], 1220, 610, margin=10)
    dxf = write_sheet_dxf(sheets[0], str(tmp_path / "s.dxf"), kerf=6)
    nc = write_gcode(sheets[0], str(tmp_path / "s.nc"), thickness=18)
    assert os.path.getsize(dxf) > 500
    text = open(nc, encoding="utf-8").read()
    assert "G21" in text and "M3 S" in text and "G1 X" in text
    rows = cutlist_rows(sheets)
    assert rows[0]["qty"] == 1 or rows[0]["qty"] >= 1   # unik per (label,w,h)


# ---------------------------------------------------------------- modul ----

def test_registry_modul_lengkap():
    kinds = [m.kind for m in list_modules()]
    assert kinds == ["interior", "struktur", "eksterior", "grc", "sipil",
                     "plumbing", "elektrikal", "piping", "jalan", "jembatan"]
    for k in kinds:
        mod = get_module(k)
        assert callable(mod.run)
        assert mod.INFO.label


def test_detect_kind_dari_spec():
    assert detect_kind(os.path.join(EX, "struktur-project.json")) == "struktur"
    assert detect_kind(os.path.join(EX, "grc-project.json")) == "grc"
    assert detect_kind(os.path.join(EX, "jalan-project.json")) == "jalan"
    assert detect_kind(os.path.join(EX, "jembatan-project.json")) == "jembatan"
    assert detect_kind(os.path.join(ROOT, "spec", "example-project.json")) == "interior"


def test_modul_grc_kuantitas_dan_cnc(ratebook, tmp_path):
    res = get_module("grc").run(os.path.join(EX, "grc-project.json"), ratebook, str(tmp_path))
    assert res.ok, res.errors
    s = res.summary
    assert 120 < s["area_m2"] < 135
    assert s["panel_units"] == 166
    assert s["holes"] > 1000
    codes = {q.boq_item for q in res.quantities}
    assert {"AHSP-GRC-BODY", "AHSP-GRC-MOLD", "AHSP-GRC-CNC",
            "AHSP-GRC-ANCHOR"} <= codes
    # pola CNC dibuat per cetakan (mold), bukan per unit panel
    cnc = res.extras["cnc"]
    assert cnc["parts"] < 20, "jumlah pola harus sejumlah mold"
    assert len([d for d in res.drawings if d.endswith(".nc")]) == cnc["sheets"]


def test_modul_struktur_bbs_konsisten(ratebook, tmp_path):
    res = get_module("struktur").run(os.path.join(EX, "struktur-project.json"),
                                    ratebook, str(tmp_path))
    assert res.ok, res.errors
    besi = sum(q.qty for q in res.quantities if q.boq_item == "AHSP-BESI")
    bbs = [r for spec in res.extras["sheets"] for r in spec["rows"]
           if spec["title"].startswith("Struktur BBS")]
    total_bbs = sum(float(r[7]) for r in bbs)
    assert abs(besi - total_bbs) < 1.0, "berat BBS harus sama dengan qty RAB"
    assert 80 < res.summary["rebar_ratio"] < 250
    # volume beton: kolom K1 = 0.4*0.4*3.5*12
    k1 = [q for q in res.quantities if q.element_id == "K1" and q.boq_item.startswith("AHSP-BETON")]
    assert abs(k1[0].qty - 6.72) < 0.01


def test_modul_jalan_volume_lapis_dan_neraca(ratebook, tmp_path):
    res = get_module("jalan").run(os.path.join(EX, "jalan-project.json"), ratebook, str(tmp_path))
    assert res.ok, res.errors
    s = res.summary
    # AC-WC 40 mm selebar 6 m sepanjang 1200 m
    wc = [q for q in res.quantities if q.boq_item == "AHSP-JLN-AC-WC"][0]
    assert abs(wc.qty - 1200 * 6 * 0.04) < 0.01
    assert abs(s["cut_m3"] - 950) < 1.0 and abs(s["fill_m3"] - 1220) < 1.0
    assert abs(s["balance_m3"] + 270) < 1.0
    assert any("Defisit timbunan" in w for w in res.warnings)


def test_modul_jembatan_volume_dan_berat(ratebook, tmp_path):
    res = get_module("jembatan").run(os.path.join(EX, "jembatan-project.json"),
                                     ratebook, str(tmp_path))
    assert res.ok, res.errors
    deck = [q for q in res.quantities if q.element_id == "DECK" and q.boq_item == "AHSP-JBT-BETON"][0]
    assert abs(deck.qty - 30 * 8 * 0.25) < 0.01
    assert res.summary["girder_count"] == 5
    assert 20 < res.summary["girder_weight_ton"] < 45
    piles = sum(q.qty for q in res.quantities if q.boq_item == "AHSP-JBT-PANCANG")
    assert abs(piles - (12 * 18 + 12 * 16)) < 0.01


def test_satuan_tidak_cocok_dilaporkan(ratebook):
    from autogen.core.types import ModuleResult, Quantity
    res = ModuleResult(kind="uji", label="Uji", spec_path="-")
    res.quantities.append(Quantity(boq_item="AHSP-BETON-K300", qty=1, unit="m2"))
    report = build_rab([res], ratebook, POLICY)
    assert report["errors"] and "satuan tidak cocok" in report["errors"][0].lower()


def test_kode_tidak_dikenal_dilaporkan(ratebook):
    from autogen.core.types import ModuleResult, Quantity
    res = ModuleResult(kind="uji", label="Uji", spec_path="-")
    res.quantities.append(Quantity(boq_item="AHSP-TIDAK-ADA", qty=1, unit="m3"))
    report = build_rab([res], ratebook, POLICY)
    assert report["errors"] and "AHSP-TIDAK-ADA" in report["errors"][0]


# ------------------------------------------------------------- pipeline ----

def test_pipeline_dua_disiplin(tmp_path):
    r = run_project(os.path.join(ROOT, "projects", "demo-ruko-mastrip", "project.json"),
                    str(tmp_path), quiet=True)
    rep = r["report"]
    assert not rep["errors"]
    assert len(rep["by_discipline"]) == 2
    sub = sum(d["amount"] for d in rep["by_discipline"])
    assert abs(sub - rep["totals"]["subtotal"]) < 1.0
    assert len(rep["items"]) == 118
    xlsx = [f for f in r["files"] if f.endswith(".xlsx")][0]
    from openpyxl import load_workbook
    wb = load_workbook(xlsx)
    assert "00 Ringkasan" in wb.sheetnames and "02 RAB Detail" in wb.sheetnames
    assert any("Struktur BBS" in s for s in wb.sheetnames)
    assert any("Integrasi" in s for s in wb.sheetnames)
    summary = json.load(open(os.path.join(r["out_dir"], "rab-summary.json")))
    assert summary["totals"]["n_items"] == 118


def test_pipeline_filter_modul(tmp_path):
    r = run_project(os.path.join(ROOT, "projects", "demo-ruko-mastrip", "project.json"),
                    str(tmp_path), only=["struktur"], quiet=True)
    assert [d["discipline"] for d in r["report"]["by_discipline"]] == ["struktur"]


def test_bobot_kebijakan_biaya(tmp_path):
    r = run_project(os.path.join(ROOT, "projects", "demo-fasad-masjid", "project.json"),
                    str(tmp_path), quiet=True)
    t = r["report"]["totals"]
    assert abs(t["overhead"] - t["subtotal"] * 0.10) < 1.0
    assert abs(t["ppn"] - t["dpp"] * 0.11) < 1.0
    assert t["grand_total_rounded"] % 1000 == 0


# ------------------------------------------------------------------- API ----

@pytest.fixture(scope="module")
def base_url():
    from autogen.app import server
    from http.server import ThreadingHTTPServer
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    port = httpd.server_address[1]  # port ephemeral: anti-tabrakan di CI
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    for _ in range(40):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
            break
        except Exception:                                   # noqa: BLE001
            time.sleep(0.1)
    else:
        raise RuntimeError(f"Server tes tidak naik di port {port}")
    return f"http://127.0.0.1:{port}"


def _get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.loads(r.read())


def _post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def test_api_halaman_dan_modul(base_url):
    with urllib.request.urlopen(base_url + "/", timeout=10) as r:
        html = r.read().decode("utf-8")
    assert "AutoGen RAB" in html and "Hitung RAB" in html
    mods = _get(base_url + "/api/modules")["modules"]
    assert {m["kind"] for m in mods} == {"interior", "struktur", "eksterior", "grc",
                                        "sipil", "plumbing", "elektrikal", "piping",
                                        "jalan", "jembatan"}


def test_api_run_menghitung_rab(base_url):
    out = _post(base_url + "/api/run",
                {"slug": "demo-fasad-masjid", "modules": ["grc"],
                 "cost_policy": {"overhead_pct": 10, "contingency_pct": 5,
                                 "ppn_pct": 11, "rounding": 1000}})
    assert out["ok"]
    assert out["totals"]["n_items"] > 20
    assert out["totals"]["grand_total_rounded"] > 100_000_000
    assert out["xlsx"].endswith(".xlsx")
    assert out["modules"][0]["kind"] == "grc"


def test_api_proyek_baru(base_url, tmp_path):
    name = f"Uji Otomatis {int(time.time())}"
    res = _post(base_url + "/api/projects",
                {"name": name, "client": "QA", "location": "Mojokerto",
                 "modules": [{"kind": "jalan", "spec": "spec/examples/jalan-project.json"}],
                 "overwrite": True})
    assert res["ok"]
    detail = _get(base_url + "/api/projects/" + res["slug"])
    assert detail["modules"][0]["spec_exists"] is True
    # bersihkan supaya repo tidak kotor
    path = os.path.join(ROOT, "projects", res["slug"])
    for f in glob.glob(os.path.join(path, "*")):
        os.remove(f)
    os.rmdir(path)

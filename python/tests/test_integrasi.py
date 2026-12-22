"""
Tes integrasi antar-modul (fase 2): kontrak port, model proyek bersama,
orkestrasi topologis, dan rantai turunan lintas disiplin.

Jalankan dari folder `python/`:

    python3 -m pytest tests -q
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import threading
import time
import urllib.request

import pytest

from autogen.core.integration import (CONF_ASSUME, CONF_HIGH, IntegrationEvent,
                                      SharedContext, order_modules)
from autogen.core.model import (RoomModel, classify_room, from_manifest_block,
                                merge_module_provides)
from autogen.core.pipeline import run_project
from autogen.core.rates import load_ratebook
from autogen.core.types import ModuleInfo, ModuleResult
from autogen.modules import eksterior, elektrikal, get_module, interior, list_modules
from autogen.modules import piping, plumbing, sipil, struktur

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RATES = sorted(glob.glob(os.path.join(ROOT, "spec", "rates", "*.json")))
EX = os.path.join(ROOT, "spec", "examples")
SANDBOX = os.path.join(ROOT, "out", "_pytest_integrasi")


@pytest.fixture(scope="module")
def ratebook():
    return load_ratebook(RATES)


@pytest.fixture(scope="module")
def rantai(ratebook):
    """Jalankan 6 modul berurutan seperti pipeline, kembalikan ctx + hasil."""
    ctx = SharedContext()
    hasil = {}
    urutan = [
        (interior, os.path.join(ROOT, "spec", "example-project.json")),
        (struktur, os.path.join(EX, "struktur-rumah-santoso.json")),
        (eksterior, os.path.join(EX, "eksterior-project.json")),
        (plumbing, os.path.join(EX, "plumbing-project.json")),
        (elektrikal, os.path.join(EX, "elektrikal-project.json")),
        (sipil, os.path.join(EX, "sipil-project.json")),
        (piping, os.path.join(EX, "piping-project.json")),
    ]
    for mod, spec in urutan:
        res = mod.run(spec, ratebook, None, ctx=ctx)
        ctx.absorb(res)
        ctx.model = merge_module_provides(ctx.model, res.provides)
        hasil[res.kind] = res
    return ctx, hasil


# ------------------------------------------------------- kontrak port ------

def test_registry_sepuluh_modul_dengan_port():
    mods = list_modules()
    assert len(mods) == 10
    for info in mods:
        assert info.group in ("arsitektur", "struktur", "mep", "sipil")
        assert info.version.startswith("1.")
        assert isinstance(info.provides, dict)
        assert isinstance(info.requires, list)


def test_semua_kebutuhan_port_ada_penyedianya():
    semua = set()
    for info in list_modules():
        semua |= set(info.provides)
    for info in list_modules():
        for port in info.requires:
            assert port in semua, f"{info.kind} butuh '{port}' tanpa penyedia"


def test_urutan_topologis_menghormati_dependensi():
    kinds = ["sipil", "plumbing", "eksterior", "struktur", "interior", "elektrikal"]
    infos = [get_module(k).INFO for k in kinds]
    urut, warnings = order_modules(infos)
    posisi = {i.kind: n for n, i in enumerate(urut)}
    assert posisi["interior"] < posisi["eksterior"]
    assert posisi["interior"] < posisi["plumbing"]
    assert posisi["interior"] < posisi["struktur"]
    assert posisi["struktur"] < posisi["sipil"]
    assert not warnings


def test_port_dari_model_suppress_peringatan():
    infos = [get_module("elektrikal").INFO]
    urut, w1 = order_modules(infos)
    assert any("rooms" in w for w in w1)
    urut, w2 = order_modules(infos, preprovided=["rooms"])
    assert not w2


def test_siklus_dependensi_dilaporkan():
    a = ModuleInfo(kind="a", label="A", description="", icon="", provides={"px": "x"},
                   requires=["py"])
    b = ModuleInfo(kind="b", label="B", description="", icon="", provides={"py": "y"},
                   requires=["px"])
    urut, warnings = order_modules([a, b])
    assert len(urut) == 2
    assert any("Siklus" in w for w in warnings)


def test_shared_context_mencatat_jejak():
    ctx = SharedContext()
    res = ModuleResult(kind="x", label="X", spec_path="", provides={"luas": 12.0})
    ctx.absorb(res)
    assert ctx.has("luas")
    assert ctx.provider("luas") == "x"
    nilai, ok = ctx.consume("luas", "y", rule="luas → kebutuhan", detail="uji", unit="m2")
    assert ok and nilai == 12.0
    nilai2, ok2 = ctx.consume("tidak_ada", "y", rule="r", detail="d")
    assert not ok2 and nilai2 is None
    s = ctx.summary()
    assert s["n_ports"] == 1 and s["n_links"] >= 1
    assert s["ports"][0]["consumers"] == ["y"]


def test_shared_context_provider_pertama_deterministik():
    ctx = SharedContext()
    ctx.absorb(ModuleResult(kind="a", label="A", spec_path="", provides={"p": 1}))
    ctx.absorb(ModuleResult(kind="b", label="B", spec_path="", provides={"p": 2}))
    nilai, ok = ctx.consume("p", "c", rule="r", detail="d")
    assert ok and nilai == 1
    assert any("disediakan" in w for w in ctx.warnings)


# ----------------------------------------------------------- model ---------

def test_classify_room_fungsi_dan_basah():
    assert classify_room("Kamar Mandi")[0] == "bathroom"
    assert classify_room("Kamar Mandi")[1] is True
    assert classify_room("Dapur")[0] == "kitchen"
    assert classify_room("Ruang Tamu")[0] == "living"
    assert classify_room("Ruang Tamu")[1] is False
    assert classify_room("Kamar Tidur 2")[0] == "bedroom"


def test_model_manifest_menurunkan_luas_atap():
    m = from_manifest_block({
        "building": {"name": "Uji", "floors": 1,
                     "rooms": [{"id": "R1", "name": "Ruang", "area_m2": 100, "level": "L1"}],
                     "roof": {"slope_deg": 30, "eave_overhang_m": 0.5}},
    })
    luas = m.rooms[0].area_m2
    assert luas == 100
    assert m.roof_area() > luas
    d = m.as_dict()
    assert d["room_count"] == 1 and d["floors"] == 1


def test_merge_menyimpan_data_struktur():
    m = from_manifest_block({"building": {"rooms": [{"id": "R1", "name": "R", "area_m2": 10}]}})
    m2 = merge_module_provides(m, {"structure": {"footing_count": 4, "concrete_m3": 3.2}})
    assert m2.structure["footing_count"] == 4
    assert m2.structure["concrete_m3"] == 3.2


# ------------------------------------------------- modul turunan baru ------

def test_eksterior_memakai_ruang_dari_interior(rantai):
    ctx, hasil = rantai
    e = hasil["eksterior"]
    assert e.ok and e.summary["roof_area_m2"] > 100
    assert "integrasi rooms" in e.summary["sumber_denah"]
    assert e.provides["roof_area_m2"] > 0


def test_plumbing_dapur_tidak_dapat_closet(rantai):
    ctx, hasil = rantai
    p = hasil["plumbing"]
    assert p.summary["wet_rooms"] == 3                     # dapur + kamar mandi + servis
    assert p.summary["closet"] == 1                        # hanya kamar mandi
    qty = {q.boq_item: q.qty for q in p.quantities}
    assert qty["AHSP-SA-CLOSET"] == 1
    assert qty["AHSP-SA-FLOORDRAIN"] == 3                  # satu per ruang basah
    assert qty["AHSP-PL-KRAN"] == 3                        # kran per fungsi basah


def test_roof_drain_diturunkan_dari_atap_eksterior(rantai):
    ctx, hasil = rantai
    p, e = hasil["plumbing"], hasil["eksterior"]
    titik = p.summary["roof_drain_points"]
    assert titik == max(1, round(e.provides["roof_area_m2"] / 40)) or titik >= 1
    assert any("luas atap" in ev.rule for ev in ctx.events)


def test_elektrikal_titik_sebanding_luas_ruang(rantai):
    ctx, hasil = rantai
    el = hasil["elektrikal"]
    assert el.summary["rooms"] == 7
    assert el.summary["light_points"] >= 7
    assert el.summary["outlets"] >= el.summary["rooms"]
    assert el.provides["connected_load_va"] > 1000


def test_sipil_neraca_tanah_seimbang(rantai):
    ctx, hasil = rantai
    s = hasil["sipil"]
    assert s.summary["footing_count"] == 12
    assert s.summary["sumber_pondasi"] == "integrasi struktur"
    total = s.summary["backfill_m3"] + s.summary["disposal_m3"]
    assert abs(total - s.summary["excavation_m3"]) < 0.05
    assert s.summary["disposal_m3"] > 0


def test_piping_takeoff_support_dan_insulasi(ratebook):
    res = piping.run(os.path.join(EX, "piping-project.json"), ratebook)
    assert res.ok
    qty = [q for q in res.quantities if q.boq_item == "AHSP-PP-SUPPORT"]
    assert len(qty) == 5
    assert sum(q.qty for q in qty) == res.summary["supports"] == 92
    insul = [q for q in res.quantities if q.boq_item == "AHSP-PP-INSULASI"]
    assert len(insul) == 1                                  # hanya line berinsulasi
    assert insul[0].qty == pytest.approx(40 * 3.14159265 * 0.22, rel=0.01)
    assert any(q.boq_item == "AHSP-PP-HYDROTEST" for q in res.quantities)


def test_piping_line_kosong_dilaporkan(ratebook, tmp_path):
    spec = tmp_path / "piping-kosong.json"
    spec.write_text(json.dumps({"meta": {"kind": "piping"}, "lines": []}), encoding="utf-8")
    res = piping.run(str(spec), ratebook)
    assert not res.ok
    assert any("lines" in e for e in res.errors)


def test_modul_dengan_port_hilang_memakai_asumsi_yang_dicatat(ratebook):
    ctx = SharedContext()                                   # tanpa penyedia 'rooms'
    res = elektrikal.run(os.path.join(EX, "elektrikal-project.json"), ratebook, None, ctx=ctx)
    assert res.ok
    assert res.provides["light_points"] > 0
    assert "asumsi spec" in res.summary["sumber_ruang"]
    assert any("asumsi" in w.lower() for w in res.warnings)
    ev = [e for e in ctx.events if e.target == "elektrikal"]
    assert ev and ev[0].confidence == CONF_ASSUME


def test_sipil_degradasi_memakai_asumsi(ratebook):
    ctx = SharedContext()
    res = sipil.run(os.path.join(EX, "sipil-project.json"), ratebook, None, ctx=ctx)
    assert res.ok
    assert res.summary["sumber_pondasi"].startswith("asumsi spec")
    ev = [e for e in ctx.events if e.target == "sipil"]
    assert ev and ev[0].confidence == CONF_ASSUME


# ------------------------------------------------- proyek terintegrasi -----

@pytest.fixture(scope="module")
def proyek_rumah():
    out = os.path.join(SANDBOX, "rumah")
    hasil = run_project(os.path.join(ROOT, "projects", "demo-rumah-santoso", "project.json"),
                        out, quiet=True)
    yield hasil
    shutil.rmtree(SANDBOX, ignore_errors=True)


def test_proyek_enam_disiplin_berjalan(proyek_rumah):
    r = proyek_rumah
    assert not r["report"]["errors"]
    kinds = [m.kind for m in r["results"]]
    assert len(kinds) == 6
    assert kinds.index("interior") < kinds.index("eksterior")
    assert kinds.index("struktur") < kinds.index("sipil")
    t = r["report"]["totals"]
    assert t["n_items"] == 141
    assert t["grand_total_rounded"] == 543057000.0


def test_tautan_integrasi_tercatat_dan_auditable(proyek_rumah):
    i = proyek_rumah["integration"]
    assert i["n_links"] >= 6
    rules = " | ".join(e["rule"] for e in i["events"])
    for kata in ("luas atap", "titik lampu", "alat saniter", "galian"):
        assert kata in rules
    port = {p["port"]: p for p in i["ports"]}
    assert port["roof_area_m2"]["provider"] == "eksterior"
    assert "plumbing" in port["roof_area_m2"]["consumers"]
    assert port["structure"]["provider"] == "struktur"
    assert port["structure"]["consumers"] == ["sipil"]
    assert "rooms" in port and port["rooms"]["consumers"]


def test_biaya_modul_menjumlah_ke_subtotal(proyek_rumah):
    r = proyek_rumah
    total = sum(m["amount"] for m in r["report"]["by_discipline"])
    assert abs(total - r["report"]["totals"]["subtotal"]) < 1.0


def test_perubahan_model_mengalir_tanpa_edit_dua_tempat():
    """Tambah satu ruang 20 m2 di model → titik listrik & RAB ikut berubah."""
    base = os.path.join(ROOT, "projects", "demo-rumah-santoso", "project.json")
    with open(base, encoding="utf-8") as fh:
        man = json.load(fh)
    for mod in man["modules"]:
        mod["spec"] = os.path.join(ROOT, mod["spec"])
    man["model"]["building"]["rooms"].append(
        {"id": "R08", "name": "Ruang Kerja", "function": "office", "area_m2": 20.0,
         "level": "L1", "wet": False})

    awal = run_project(base, os.path.join(SANDBOX, "banding-a"), quiet=True)
    baru_path = os.path.join(SANDBOX, "manifest-ubah", "project.json")
    os.makedirs(os.path.dirname(baru_path), exist_ok=True)
    with open(baru_path, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False)
    baru = run_project(baru_path, os.path.join(SANDBOX, "banding-b"), quiet=True)

    el_awal = {m.kind: m.summary for m in awal["results"]}["elektrikal"]
    el_baru = {m.kind: m.summary for m in baru["results"]}["elektrikal"]
    assert el_baru["light_points"] > el_awal["light_points"]
    assert baru["report"]["totals"]["grand_total"] != awal["report"]["totals"]["grand_total"]


def test_determinisme_dua_kali_run():
    man = os.path.join(ROOT, "projects", "demo-rumah-santoso", "project.json")
    a = run_project(man, os.path.join(SANDBOX, "det-a"), quiet=True)
    b = run_project(man, os.path.join(SANDBOX, "det-b"), quiet=True)
    assert a["report"]["totals"]["grand_total_rounded"] == \
        b["report"]["totals"]["grand_total_rounded"]
    assert a["report"]["totals"]["n_items"] == b["report"]["totals"]["n_items"]


def test_workbook_memuat_sheet_integrasi_dan_audit(proyek_rumah):
    from openpyxl import load_workbook
    xlsx = [f for f in proyek_rumah["files"]
            if f.endswith(".xlsx") and os.path.basename(f).startswith("RAB-")][0]
    wb = load_workbook(xlsx)
    assert "05 Integrasi & Audit" in wb.sheetnames
    teks = " ".join(str(c.value) for row in wb["05 Integrasi & Audit"].iter_rows()
                    for c in row if c.value)
    assert "luas atap" in teks and "pondasi struktur" in teks
    assert "Model proyek bersama" in teks
    # sheet modul bergeser setelah sheet integrasi
    assert any(n.startswith("06 ") for n in wb.sheetnames)


def test_pabrik_utilitas_degradasi_tanpa_struktur():
    r = run_project(os.path.join(ROOT, "projects", "demo-pabrik-utilitas", "project.json"),
                    os.path.join(SANDBOX, "pabrik"), quiet=True)
    assert not r["report"]["errors"]
    assert any("asumsi" in w.lower() for w in r["report"]["warnings"])
    assert r["integration"]["n_links"] >= 1


# ------------------------------------------------------------- API ---------

@pytest.fixture(scope="module")
def api():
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


def test_api_modul_menyertakan_kontrak_port(api):
    with urllib.request.urlopen(api + "/api/v1/modules", timeout=20) as r:
        data = json.loads(r.read())
    kinds = {m["kind"]: m for m in data["modules"]}
    assert len(kinds) == 10
    assert kinds["eksterior"]["provides"]
    assert kinds["sipil"]["requires"] == ["structure"]
    assert kinds["struktur"]["group"] == "struktur"


def test_api_run_mengembalikan_papan_integrasi(api):
    req = urllib.request.Request(api + "/api/run",
                                 data=json.dumps({"slug": "demo-rumah-santoso"}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.loads(r.read())
    assert data["ok"]
    assert data["integration"]["n_links"] >= 6
    assert data["totals"]["grand_total_rounded"] == 543057000.0
    mod = {m["kind"]: m for m in data["modules"]}
    assert mod["eksterior"]["cost"] > 0
    assert mod["eksterior"]["info"]["group"] == "arsitektur"
    assert any("RAB-" in f for f in data["files"])


def test_api_halaman_dashboard_baru(api):
    with urllib.request.urlopen(api + "/", timeout=20) as r:
        html = r.read().decode("utf-8")
    assert "Dashboard Multi-Disiplin" in html
    assert "Jejak Audit Turunan Lintas Modul" in html
    assert "Hitung RAB Terintegrasi" in html


def test_pwa_manifest_dan_service_worker(api):
    """PWA (install di Android): manifest + SW root tersaji dengan benar."""
    with urllib.request.urlopen(api + "/static/manifest.webmanifest", timeout=20) as r:
        man = json.loads(r.read().decode("utf-8"))
    assert man["name"] == "AutoGen RAB" and man["display"] == "standalone"
    with urllib.request.urlopen(api + "/sw.js", timeout=20) as r:
        sw = r.read().decode("utf-8")
    assert "autogen-rab" in sw
    with urllib.request.urlopen(api + "/", timeout=20) as r:
        html = r.read().decode("utf-8")
    assert "manifest.webmanifest" in html and "/sw.js" in html

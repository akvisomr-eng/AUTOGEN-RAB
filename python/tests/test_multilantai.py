"""
Tes multi-lantai penuh (roadmap Fase 1.1): tangga parametrik, pelat lantai
dengan void, cek benturan void, BOQ/elemen BIM-nya, model 3D-nya, dan
editor spec untuk blok baru itu.

Jalankan dari folder `python/`:

    python3 -m pytest tests -q
"""

from __future__ import annotations

import copy
import json
import math
import os
import threading
import time
import urllib.request

import pytest

from autogen import boq as boq_mod
from autogen.core import scene3d
from autogen.core.spec_editor import validate_data
from autogen.core.stairs import compute_stair, slab_quantities
from autogen.spec import load_spec

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEMO = os.path.join(ROOT, "spec", "projects", "demo-rumah-dua-lantai.json")


@pytest.fixture(scope="module")
def demo():
    with open(DEMO, encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------- geometri --

def test_geometri_tangga_manual(demo):
    g = compute_stair(demo["stairs"][0], demo["levels"])
    assert g["height_mm"] == pytest.approx(3320)
    assert g["n_risers"] == 20
    assert g["riser_mm"] == pytest.approx(3320 / 20)
    assert g["n_treads"] == 19
    assert g["run_mm"] == pytest.approx(19 * 250)
    xs = [p[0] for p in g["footprint"]]
    ys = [p[1] for p in g["footprint"]]
    assert (min(xs), max(xs), min(ys), max(ys)) == (500, 5250, 400, 1300)
    assert g["steps"][-1]["z_top_mm"] == pytest.approx(3320 - 166)
    # volume: pelat miring 0,9 x |(4,75; 3,32)| x 0,12 + segitiga anak tangga
    miring = math.hypot(4.75, 3.32)
    vol = 0.9 * (miring * 0.12 + 19 * 0.25 * 0.166 / 2)
    assert g["vol_beton_m3"] == pytest.approx(vol, rel=0.02)


def test_pelat_lantai_dikurangi_void(demo):
    lv2 = demo["levels"][1]
    rooms = []
    for r in demo["rooms"]:
        r2 = dict(r)
        from autogen import geometry as G
        r2["_area_m2"] = G.poly_area_m2(G.parse_polygon(r["polygon"]))
        rooms.append(r2)
    sq = slab_quantities(lv2, rooms)
    assert sq["area_m2"] == pytest.approx(24.79, abs=0.05)
    assert sq["void_m2"] == pytest.approx(5.1 * 1.2)
    assert sq["net_m2"] == pytest.approx(sq["area_m2"] - 6.12, abs=0.05)
    assert sq["vol_beton_m3"] == pytest.approx(sq["net_m2"] * 0.12, rel=0.01)


# ------------------------------------------------------------------- spec ---

def test_demo_valid_dan_ringkasannya():
    spec = load_spec(DEMO)
    assert spec.validate() == []
    s = spec.summary()
    assert "2 lantai" in s and "1 tangga" in s


def test_void_kecil_ditolak_tanpa_void_diperingatkan(demo):
    kecil = copy.deepcopy(demo)
    kecil["levels"][1]["slab_void"] = [[350, 250], [2000, 250], [2000, 900], [350, 900]]
    rep = validate_data(kecil, ROOT)
    assert not rep["valid"]
    assert any("slab_void" in e for e in rep["errors"])

    tanpa = copy.deepcopy(demo)
    del tanpa["levels"][1]["slab_void"]
    rep2 = validate_data(tanpa, ROOT)
    assert rep2["valid"]                      # hanya peringatan, bukan error
    assert any("slab_void" in w for w in rep2["warnings"])


def test_tangga_cacat_tertangkap(demo):
    buruk = copy.deepcopy(demo)
    buruk["stairs"].append(dict(buruk["stairs"][0]))            # ID ganda
    buruk["stairs"][0]["width_mm"] = 0                          # lebar nol
    buruk["stairs"].append({                                    # level tak dikenal
        "id": "TG-99", "from_level": "L1", "to_level": "LX",
        "start": [0, 0], "bearing_deg": 0, "width_mm": 900,
        "riser_mm": 170, "tread_mm": 250})
    rep = validate_data(buruk, ROOT)
    assert not rep["valid"]
    gabung = " ".join(rep["errors"])
    assert "ganda" in gabung and "width_mm" in gabung and "LX" in gabung


# -------------------------------------------------------------------- BOQ ---

def test_boq_tangga_dan_pelat():
    spec = load_spec(DEMO)
    rows = boq_mod.price_charges(spec, boq_mod.charges(spec))
    by_kind = {}
    for r in rows:
        by_kind.setdefault(r["source_kind"], []).append(r)

    assert len(by_kind["stair"]) == 1 and len(by_kind["slab"]) == 1
    assert by_kind["stair"][0]["boq_item"] == "AHSP-BETON-STR"
    assert by_kind["stair"][0]["qty"] == pytest.approx(0.98, abs=0.03)
    assert by_kind["stair_formwork"][0]["qty"] == pytest.approx(8.20, abs=0.05)
    assert by_kind["slab"][0]["qty"] == pytest.approx(2.24, abs=0.03)
    # bekisting pelat = bersih + tepi void (12,6 m x 0,12 m)
    assert by_kind["slab_formwork"][0]["qty"] == pytest.approx(20.19, abs=0.05)
    assert all(r["amount"] > 0 for r in rows)


def test_bim_tangga_dan_pelat():
    spec = load_spec(DEMO)
    el = {e["type"]: e for e in boq_mod.bim_elements(spec)}
    assert el["stair"]["ifc_class"] == "IfcStairFlight"
    assert el["stair"]["props"]["Risers"] == 20
    assert el["slab"]["ifc_class"] == "IfcSlab"
    assert el["slab"]["qty"] == pytest.approx(18.67, abs=0.05)


# ------------------------------------------------------------------- model --

def test_model3d_anak_tangga_dan_pelat_bervoid():
    with open(DEMO, encoding="utf-8") as fh:
        sp = json.load(fh)
    sc = scene3d.build_scene(sp, {"roof": True})
    assert sc.stats["stairs"] == 19
    assert sc.stats["slabs"] == 1
    tangga = [s for s in sc.solids if s.kind == "stair"]
    z_top = max(p[2] for f in tangga[-1].faces for p in f)
    assert z_top == pytest.approx(3320 - 166)      # anak terakhir di bawah pelat L2
    pelat = [s for s in sc.solids if s.kind == "slab"][0]
    assert pelat.meta["has_void"] is True
    assert len(pelat.faces) == 16                  # 4 strip x 2 + sisi luar/dalam


# --------------------------------------------------------------------- API --

@pytest.fixture(scope="module")
def base_url():
    from http.server import ThreadingHTTPServer

    from autogen.app import server
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    port = httpd.server_address[1]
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


def _post(url, payload):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def test_api_editor_tangga_dan_void(base_url, demo):
    rep = _post(base_url + "/api/spec/validate", {"spec": demo})
    assert rep["valid"], rep["errors"]
    assert rep["summary"]["levels"] == 2

    buruk = copy.deepcopy(demo)
    buruk["levels"][1]["slab_void"] = [[0, 0], [900, 0], [900, 900], [0, 900]]
    rep2 = _post(base_url + "/api/spec/validate", {"spec": buruk})
    assert not rep2["valid"]
    assert any("slab_void" in e for e in rep2["errors"])

    with urllib.request.urlopen(base_url + "/", timeout=20) as r:
        html = r.read().decode("utf-8")
    assert 'id="edStairBody"' in html and 'id="edSlabBody"' in html

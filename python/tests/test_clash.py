"""
Tes clash check ringan (roadmap Fase 2.3): deteksi furnitur menutupi
jendela/pintu, keluar ruang, dan tumpang tindih — dari spec saja, hanya
peringatan (tidak menggagalkan validasi).

Jalankan dari folder `python/`:

    python3 -m pytest tests -q
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.request

import pytest

from autogen.core import clash
from autogen.spec import load_spec

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _dasar():
    """Ruang 5x4 m: jendela di dinding selatan (W1), pintu di timur (W2)."""
    rooms = [{"id": "R1", "level": "L1",
              "polygon": [[0, 0], [5000, 0], [5000, 4000], [0, 4000]]}]
    walls = [
        {"id": "W1", "level": "L1", "a": [0, 0], "b": [5000, 0], "thickness": 150},
        {"id": "W2", "level": "L1", "a": [5000, 0], "b": [5000, 4000], "thickness": 150},
    ]
    openings = [
        {"id": "OPW-1", "kind": "window", "wall": "W1", "room": "R1", "level": "L1",
         "offset": 1900, "width": 1200, "sill": 900, "height": 1200},
        {"id": "OPD-1", "kind": "door", "wall": "W2", "room": "R1", "level": "L1",
         "offset": 1400, "width": 900, "sill": 0, "height": 2100},
    ]
    return rooms, walls, openings


def _fur(fid, pos, dims, room="R1", rot=0, elev=0, ftype="wardrobe"):
    return {"id": fid, "room": room, "type": ftype, "position": pos,
            "dims": dims, "rotation": rot, "elevation": elev}


def _kinds(rooms, walls, openings, furniture):
    return [c["kind"] for c in clash.check_clashes(rooms, walls, openings, furniture)]


def test_furnitur_menutupi_jendela():
    rooms, walls, openings = _dasar()
    asih = [_fur("F-WRD", [2500, 300], [2000, 600, 2400])]
    out = clash.check_clashes(rooms, walls, openings, asih)
    assert [c["kind"] for c in out] == ["window_blocked"]
    assert out[0]["other_id"] == "OPW-1"
    assert "menutupi jendela OPW-1" in out[0]["message"]


def test_kabinet_rendah_di_bawah_ambang_tidak_diperingatkan():
    rooms, walls, openings = _dasar()
    rendah = [_fur("F-KAB", [2500, 300], [2000, 600, 600], ftype="kitchen_base")]
    assert clash.check_clashes(rooms, walls, openings, rendah) == []


def test_furnitur_menutupi_pintu():
    rooms, walls, openings = _dasar()
    lemari = [_fur("F-LEM", [4700, 1850], [600, 1800, 800])]
    out = clash.check_clashes(rooms, walls, openings, lemari)
    assert [c["kind"] for c in out] == ["door_blocked"]
    assert out[0]["other_id"] == "OPD-1"


def test_furnitur_keluar_ruang():
    rooms, walls, openings = _dasar()
    geser = [_fur("F-GESER", [4800, 3200], [600, 600, 800])]
    out = clash.check_clashes(rooms, walls, openings, geser)
    assert [c["kind"] for c in out] == ["outside_room"]
    assert out[0]["room"] == "R1"


def test_furnitur_tumpang_tindih():
    rooms, walls, openings = _dasar()
    pair = [_fur("F-A", [1000, 1000], [800, 800, 700]),
            _fur("F-B", [1400, 1000], [800, 800, 700])]
    out = clash.check_clashes(rooms, walls, openings, pair)
    assert [c["kind"] for c in out] == ["furniture_overlap"]
    assert out[0]["furniture_id"] == "F-A" and out[0]["other_id"] == "F-B"


def test_kabinet_atas_terpisah_vertikal_tidak_clash():
    rooms, walls, openings = _dasar()
    pair = [_fur("F-BAWAH", [1000, 1000], [800, 800, 700], ftype="kitchen_base"),
            _fur("F-ATAS", [1000, 1000], [800, 800, 700], elev=1500,
                 ftype="wall_cabinet")]
    assert clash.check_clashes(rooms, walls, openings, pair) == []


def test_penempatan_bersih_tanpa_clash():
    rooms, walls, openings = _dasar()
    bersih = [_fur("F-OK", [2500, 2000], [1000, 500, 800], ftype="tv_cabinet")]
    assert clash.check_clashes(rooms, walls, openings, bersih) == []


# -------------------------------------------------------------- integrasi --

def test_spec_contoh_dan_validasi_terpadu():
    sp = load_spec(os.path.join(ROOT, "spec", "example-project.json"))
    assert sp.validate() == []
    joined = "\n".join(sp.warnings)
    # wardrobe FUR-13/FUR-15 memang menutupi jendela jajaran utara (W03)
    assert "menutupi jendela OPW-05" in joined
    assert "menutupi jendela OPW-06" in joined
    # wall cabinet FUR-08 di atas kitchen_base FUR-07: bukan clash
    assert "FUR-07 dan FUR-08" not in joined

    demo = load_spec(os.path.join(ROOT, "spec", "projects",
                                  "demo-rumah-dua-lantai.json"))
    assert demo.validate() == []
    assert clash.check_clashes(demo.rooms, demo.walls, demo.openings,
                                demo.furniture) == []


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


def test_api_validate_memuat_peringatan_clash(base_url):
    with open(os.path.join(ROOT, "spec", "example-project.json"),
              encoding="utf-8") as fh:
        data = json.load(fh)
    req = urllib.request.Request(
        base_url + "/api/spec/validate",
        data=json.dumps({"spec": data}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        rep = json.loads(r.read())
    assert rep["valid"] is True
    assert any("menutupi jendela OPW-05" in w for w in rep["warnings"])

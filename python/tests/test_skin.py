"""
Tes skin finishing per ruang di model 3D (roadmap Fase 1.4): opt-in,
dipotong pada bukaan, dipecah per pita finishing (termasuk
wall_finish_lower), dan terkirim lewat API model 3D.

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

from autogen.core import scene3d

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(scope="module")
def spec():
    with open(os.path.join(ROOT, "spec", "example-project.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _bounds(solid):
    xs = [p[0] for f in solid.faces for p in f]
    ys = [p[1] for f in solid.faces for p in f]
    zs = [p[2] for f in solid.faces for p in f]
    return (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))


def _skins(scene):
    return [s for s in scene.solids if s.kind == "wall_skin"]


def test_skin_mati_secara_default(spec):
    sc = scene3d.build_scene(spec, {})
    assert sc.stats["wall_skins"] == 0
    assert not _skins(sc)


def test_skin_dipotong_pada_bukaan(spec):
    sc = scene3d.build_scene(spec, {"wall_skin": True})
    skins = _skins(sc)
    assert len(skins) > 40

    def covers(room, x, y, z):
        return any(s.meta["room"] == room
                   and _bounds(s)[0][0] <= x <= _bounds(s)[0][1]
                   and _bounds(s)[1][0] <= y <= _bounds(s)[1][1]
                   and _bounds(s)[2][0] <= z <= _bounds(s)[2][1]
                   for s in skins)

    # pintu utama R01 (W01 offset 1200 lebar 1000, ambang 0): tengahnya kosong
    assert not covers("R01", 1700, 83, 1100)
    # jendela OPW-01 R02 (offset 5600 lebar 1500, ambang 900 tinggi 1500):
    # titik tengah jendela kosong, bawah ambang & atas kepala ada skin
    assert not covers("R02", 6350, 83, 1650)
    assert covers("R02", 6350, 83, 450)
    assert covers("R02", 6350, 83, 2600)


def test_skin_pita_finishing_dan_warna(spec):
    sc = scene3d.build_scene(spec, {"wall_skin": True})
    skins = _skins(sc)
    finishes = spec["finishes"]
    # semua skin merujuk kode finishing yang dikenal spec
    assert all(s.meta["finish"] in finishes for s in skins)

    # kamar mandi R04: pita bawah keramik dinding sampai 2100 mm
    til = [s for s in skins if s.meta["room"] == "R04" and s.meta["finish"] == "TIL-3060"]
    assert til
    assert max(_bounds(s)[2][1] for s in til) == pytest.approx(2100)
    assert all(_bounds(s)[2][0] == pytest.approx(0) for s in til)

    # warna keramik berbeda dari cat interior
    cat = [s for s in skins if s.meta["finish"] == "CAT-INT"]
    assert cat and til[0].color != cat[0].color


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


def _post_model(base_url, spec, **opts):
    payload = {"spec": spec, "structure": False, "mep": False,
               "rebar": False, "humans": False, **opts}
    req = urllib.request.Request(
        base_url + "/api/3d/model", data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())["model"]


def test_api_model_dengan_skin(base_url, spec):
    model = _post_model(base_url, spec, wall_skin=True)
    kinds = {s["kind"] for s in model["solids"]}
    assert "wall_skin" in kinds
    assert model["stats"]["wall_skins"] > 40

    model2 = _post_model(base_url, spec)
    assert "wall_skin" not in {s["kind"] for s in model2["solids"]}

    with urllib.request.urlopen(base_url + "/", timeout=20) as r:
        html = r.read().decode("utf-8")
    assert 'id="oSkin"' in html and 'id="v3Skin"' in html

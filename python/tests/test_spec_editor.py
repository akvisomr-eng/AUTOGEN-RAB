"""
Tes editor spec visual (roadmap Fase 1.2): template, validasi, simpan,
dan endpoint API-nya (GET muat/template, POST validasi/simpan).

Jalankan dari folder `python/`:

    python3 -m pytest tests -q
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request

import pytest

from autogen.core import spec_editor as ed

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.loads(r.read())


def _post(url, payload, expect_error=False):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as exc:
        if not expect_error:
            raise
        return exc.code, json.loads(exc.read())


@pytest.fixture(scope="module")
def base_url():
    from http.server import ThreadingHTTPServer

    from autogen.app import server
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


# ------------------------------------------------------------------ core ----

def test_template_valid_dan_bisa_dihitung():
    tpl = ed.template_spec(name="Rumah Uji Editor")
    rep = ed.validate_data(tpl, ROOT)
    assert rep["valid"], rep["errors"]
    assert rep["summary"]["rooms"] == 2
    assert rep["summary"]["area_m2"] == pytest.approx(24.79, abs=0.05)


def test_validasi_menangkap_kesalahan_umum():
    tpl = ed.template_spec()
    tpl["rooms"][0]["floor_finish"] = "XXX-99"          # finishing tak dikenal
    tpl["openings"][0]["offset"] = 9000                  # melewati dinding W01
    tpl["openings"].append(dict(tpl["openings"][0]))     # ID ganda OPD-01
    tpl["furniture"].append({"id": "FUR-99", "room": "RZZ", "type": "x",
                             "name": "x", "measure": "unit", "dims": [1, 2]})
    rep = ed.validate_data(tpl, ROOT)
    assert not rep["valid"]
    gabung = " ".join(rep["errors"])
    assert "XXX-99" in gabung
    assert "melewati panjang dinding" in gabung
    assert "ganda" in gabung
    assert "FUR-99" in gabung


def test_simpan_menolak_spec_rusak_dan_tidak_menulis(tmp_path):
    root = str(tmp_path)
    os.makedirs(os.path.join(root, "spec", "rates"))
    for name in os.listdir(os.path.join(ROOT, "spec", "rates")):
        if name.endswith(".json"):
            with open(os.path.join(ROOT, "spec", "rates", name), encoding="utf-8") as fh, \
                    open(os.path.join(root, "spec", "rates", name), "w", encoding="utf-8") as out:
                out.write(fh.read())
    tpl = ed.template_spec()
    tpl["rooms"][0]["wall_finish"] = "TIDAK-ADA"
    with pytest.raises(ed.SpecEditorError):
        ed.save_data(tpl, root, "spec/projects/uji-rusak.json", overwrite=True)
    assert not os.path.exists(os.path.join(root, "spec", "projects", "uji-rusak.json"))


def test_simpan_bersih_dan_path_aman(tmp_path):
    root = str(tmp_path)
    os.makedirs(os.path.join(root, "spec", "rates"))
    for name in os.listdir(os.path.join(ROOT, "spec", "rates")):
        if name.endswith(".json"):
            with open(os.path.join(ROOT, "spec", "rates", name), encoding="utf-8") as fh, \
                    open(os.path.join(root, "spec", "rates", name), "w", encoding="utf-8") as out:
                out.write(fh.read())
    tpl = ed.template_spec(name="Rumah Simpan Uji")
    tpl["rooms"][0]["_poly"] = []               # kunci internal harus dibuang
    res = ed.save_data(tpl, root, "spec/projects/uji-simpan.json")
    assert res["path"] == "spec/projects/uji-simpan.json"
    with open(os.path.join(root, "spec", "projects", "uji-simpan.json"), encoding="utf-8") as fh:
        tertulis = json.load(fh)
    assert "_poly" not in tertulis["rooms"][0]
    # tanpa overwrite -> ditolak 409-style
    with pytest.raises(ed.SpecEditorError):
        ed.save_data(tpl, root, "spec/projects/uji-simpan.json")
    # traversal + rates tidak boleh ditulis
    for rel in ("../luar.json", "spec/rates/ahsp-baru.json", "hasil/x.json"):
        with pytest.raises(ed.SpecEditorError):
            ed.resolve_save_path(root, rel)


# ------------------------------------------------------------------- API ----

def test_api_template_dan_muat_spec(base_url):
    tpl = _get(base_url + "/api/spec/template?name=Dari%20Tes")
    assert tpl["ok"] and tpl["spec"]["meta"]["name"] == "Dari Tes"
    assert "living" in tpl["room_functions"]

    muat = _get(base_url + "/api/spec?path=" +
                urllib.parse.quote("spec/example-project.json"))
    assert muat["ok"] and len(muat["spec"]["rooms"]) == 7

    # path di luar spec/ harus ditolak
    try:
        _get(base_url + "/api/spec?path=" +
             urllib.parse.quote("../README.md"))
        raise AssertionError("path traversal lolos!")
    except urllib.error.HTTPError as exc:
        assert exc.code in (400, 404)


def test_api_validasi_dan_simpan_lalu_jadi_proyek(base_url):
    stamp = str(int(time.time()))
    slug = f"uji-editor-{stamp}"
    rel = f"spec/projects/{slug}.json"
    proj_slug = None                     # slug proyek dari respons server
    try:
        tpl = _get(base_url + "/api/spec/template")["spec"]
        tpl["meta"]["name"] = f"Rumah Uji Editor {stamp}"
        tpl["rooms"][0]["name"] = "Ruang Keluarga Uji"

        status, rep = _post(base_url + "/api/spec/validate", {"spec": tpl})
        assert status == 200 and rep["valid"], rep

        # simpan spec rusak -> 422 dengan daftar kesalahan, tidak ditulis
        buruk = json.loads(json.dumps(tpl))
        buruk["openings"][0]["width"] = 99999
        status, gagal = _post(base_url + "/api/spec/save",
                              {"spec": buruk, "save_as": slug}, expect_error=True)
        assert status == 422 and not gagal["ok"] and gagal["errors"]
        assert not os.path.exists(os.path.join(ROOT, rel))

        # simpan yang valid -> berkas muncul di spec/projects/
        status, simpan = _post(base_url + "/api/spec/save",
                               {"spec": tpl, "save_as": slug})
        assert status == 200 and simpan["path"] == rel, simpan

        # jadikan proyek interior dan hitung RAB-nya lewat pipeline API
        status, proyek = _post(base_url + "/api/projects", {
            "name": tpl["meta"]["name"], "client": "QA", "location": "Mojokerto",
            "modules": [{"kind": "interior", "spec": rel}], "overwrite": True})
        assert status == 200 and proyek["ok"]
        proj_slug = proyek["slug"]
        detail = _get(base_url + "/api/projects/" + proyek["slug"])
        assert detail["modules"][0]["spec_exists"] is True

        status, run = _post(base_url + "/api/run", {"slug": proyek["slug"]})
        assert status == 200 and run["ok"] and run["totals"]["n_items"] > 10
    finally:
        # bersihkan supaya repo tidak kotor
        try:
            os.remove(os.path.join(ROOT, rel))
        except OSError:
            pass
        if proj_slug:
            proj_dir = os.path.join(ROOT, "projects", proj_slug)
            for f in (os.listdir(proj_dir) if os.path.isdir(proj_dir) else []):
                os.remove(os.path.join(proj_dir, f))
            if os.path.isdir(proj_dir):
                os.rmdir(proj_dir)


def test_dashboard_punya_tab_editor_spec(base_url):
    with urllib.request.urlopen(base_url + "/", timeout=20) as r:
        html = r.read().decode("utf-8")
    assert 'data-tab="spec"' in html and 'id="tab-spec"' in html
    assert "Editor Spec Visual" in html and "/api/spec/validate" in html

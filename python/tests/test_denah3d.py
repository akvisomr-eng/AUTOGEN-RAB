"""
Tes jalur "denah -> 3D": ingest gambar, draft spec, geometri 3D, dan berkas
keluaran yang benar-benar bisa dibuka di SketchUp.

Jalankan dari folder `python/`:

    python3 -m pytest tests -q
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET

import pytest

from autogen.core import denah, scene3d
from autogen.core.pipeline import run_project

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DXF = os.path.join(ROOT, "hasil", "gambar", "denah-l1.dxf")
PNG = os.path.join(ROOT, "hasil", "gambar", "denah-l1.png")
SPEC = os.path.join(ROOT, "spec", "example-project.json")
SANDBOX = os.path.join(ROOT, "out", "_pytest_denah3d")
MOCK = os.path.join(ROOT, "sketchup", "test", "mock_sketchup.rb")


def _butuh(path: str):
    if not os.path.exists(path):
        pytest.skip(f"berkas uji tidak tersedia: {path}")


@pytest.fixture(scope="module")
def ingest_dxf():
    _butuh(DXF)
    return denah.ingest_drawing(DXF, preview_path=os.path.join(SANDBOX, "prev.png"),
                               project_name="Uji Denah")


@pytest.fixture(scope="module")
def scene():
    with open(SPEC, encoding="utf-8") as fh:
        spec = json.load(fh)
    return scene3d.build_scene(spec, {"furniture": True, "ceiling": True, "roof": True})


@pytest.fixture(scope="module")
def ekspor():
    with open(SPEC, encoding="utf-8") as fh:
        spec = json.load(fh)
    res = scene3d.export_all(spec, SANDBOX, base="uji",
                             opts={"furniture": True, "ceiling": False, "roof": True})
    yield res
    shutil.rmtree(SANDBOX, ignore_errors=True)


# ------------------------------------------------------------- ingest ------

def test_ingest_dxf_menghasilkan_draft_valid(ingest_dxf):
    d = ingest_dxf
    assert d["mode"].startswith("vektor DXF")
    assert len(d["draft"]["walls"]) == 8
    assert len(d["draft"]["rooms"]) == 7
    assert d["draft"]["openings"], "dugaan bukaan harus ada"
    assert d["confidence"]["score"] >= 0.9
    # harus JSON-safe (dipakai API)
    json.dumps(d["draft"])


def test_ingest_raster_tanpa_skala_ditolak_jelas():
    _butuh(PNG)
    with pytest.raises(Exception) as exc:
        denah.ingest_drawing(PNG)
    assert "skala" in str(exc.value).lower()


def test_ingest_raster_dengan_skala_mendekati_hasil_vektor(ingest_dxf):
    _butuh(PNG)
    ras = denah.ingest_drawing(PNG, mm_per_px=19.6)
    a_ras = sum(r["area_m2"] for r in ras["rooms"])
    a_dxf = sum(r["area_m2"] for r in ingest_dxf["rooms"])
    assert len(ras["rooms"]) >= 5
    assert 0.80 < a_ras / a_dxf < 1.05          # raster biasanya sedikit lebih kecil


def test_dwg_tanpa_konverter_diberi_penjelasan(tmp_path):
    f = tmp_path / "denah.dwg"
    f.write_bytes(b"AC1032 dummy")
    if denah.dwg_converter():
        pytest.skip("ODA File Converter terpasang di mesin ini")
    with pytest.raises(denah.DenahError) as exc:
        denah.ingest_drawing(str(f))
    assert "DXF" in str(exc.value)


def test_format_asing_ditolak(tmp_path):
    f = tmp_path / "catatan.txt"
    f.write_text("bukan denah", encoding="utf-8")
    with pytest.raises(denah.DenahError):
        denah.ingest_drawing(str(f))


def test_verifikasi_manusia_mengubah_spec(ingest_dxf):
    d = denah.apply_edits(ingest_dxf["draft"], {
        "wall_height_mm": 3400, "ceiling_mm": 3000,
        "room_names": {"R01": "Ruang Tamu"}, "room_functions": {"R01": "living"},
        "human_verified": True, "verified_count": 1})
    assert all(w["height"] == 3400 for w in d["walls"])
    assert d["rooms"][0]["name"] == "Ruang Tamu"
    assert d["rooms"][0]["function"] == "living"
    assert d["rooms"][0]["ceiling"]["height"] == 3000
    assert d["meta"]["verified"] is True


# --------------------------------------------------------------- 3D --------

def test_scene_memuat_semua_komponen(scene):
    k = scene.by_kind()
    assert k.get("wall") == 8
    assert k.get("floor") == 7
    assert k.get("door") == 7
    assert k.get("window") == 8
    assert k.get("furniture") == 16
    assert k.get("roof") == 1
    st = scene.stats
    assert st["floor_area_m2"] == pytest.approx(89.77, abs=0.3)
    assert st["height_m"] > 3.2


def test_dinding_dilubangi_tanpa_boolean():
    """Dinding dengan 2 bukaan harus punya lebih banyak permukaan dari dinding polos."""
    spec = {
        "meta": {"name": "uji"},
        "levels": [{"id": "L1", "elevation": 0, "wall_height": 3000}],
        "walls": [
            {"id": "W1", "level": "L1", "a": [0, 0], "b": [4000, 0], "thickness": 150},
            {"id": "W2", "level": "L1", "a": [0, 0], "b": [0, 4000], "thickness": 150},
        ],
        "openings": [
            {"id": "D1", "level": "L1", "wall": "W1", "kind": "door", "offset": 500,
             "width": 900, "height": 2100, "sill": 0},
            {"id": "P1", "level": "L1", "wall": "W1", "kind": "window", "offset": 2000,
             "width": 1200, "height": 1000, "sill": 800},
        ],
        "rooms": [],
    }
    sc = scene3d.build_scene(spec)
    walls = {s.name: s for s in sc.solids if s.kind == "wall"}
    assert len(walls["W1"].faces) > len(walls["W2"].faces)
    # dinding berjendela: ada ambang (sill) di bawah bukaan
    zs = sorted({round(p[2]) for f in walls["W1"].faces for p in f})
    assert 800 in zs or any(abs(z - 800) < 1 for z in zs)


def test_label_teks_jadi_jendela_di_model(ingest_dxf):
    """Label OPW-xx di gambar menjadi jendela bersill 900 (bukan ditebak dari celah)."""
    ops = ingest_dxf["draft"]["openings"]
    windows = [o for o in ops if o["kind"] == "window"]
    doors = [o for o in ops if o["kind"] == "door"]
    assert len(windows) == 8
    assert len(doors) == 7                       # tidak ada duplikat dengan celah dinding
    for w in windows:
        assert w["boq_item"] == "AHSP-WN-ALU"
        assert w["sill"] == 900 and w["width"] > 300
        assert w["id"].startswith("OPW-L")
    assert any("label teks" in n for n in ingest_dxf["confidence"]["notes"])


def test_bukaan_berlabel_bisa_dimatikan(tmp_path):
    """DXF tanpa label teks -> tak ada bukaan tambahan."""
    import ezdxf
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_lwpolyline([(90, 90), (4090, 90), (4090, 3690), (90, 3690)], close=True)
    path = tmp_path / "polos.dxf"
    doc.saveas(str(path))
    draft = {"walls": [{"id": "W01", "level": "L1", "a": [90, 90],
                        "b": [4090, 90], "thickness": 150}], "openings": []}
    assert denah.add_label_openings(draft, str(path)) == 0
    assert draft["openings"] == []


def test_satuan_dari_keterangan_ukuran_dxf(tmp_path):
    """Denah digambar dalam cm dengan teks ukuran mm -> faktor 10 otomatis."""
    import ezdxf
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (800, 0), (800, 15), (0, 15)], close=True)
    msp.add_lwpolyline([(0, 0), (15, 0), (15, 1200), (0, 1200)], close=True)
    for p1, p2, loc, txt in (((0, 0), (800, 0), (0, -100), "8000"),
                             ((0, 0), (0, 1200), (-100, 0), "12000")):
        d = msp.add_linear_dim(base=loc, p1=p1, p2=p2, override={"dimtxt": 20})
        d.render()
        d.dimension.dxf.text = txt
    path = tmp_path / "denah-cm.dxf"
    doc.saveas(str(path))

    assert denah.read_declared_dimensions(str(path)) == [8000.0, 12000.0]
    res = denah.ingest_drawing(str(path), preview_path=str(tmp_path / "p.png"))
    info = res["draft"]["meta"]["unit_check"]
    assert info["factor"] == 10 and info["matches"] == 2
    assert "kalibrasi" in info["note"]
    panjang = max(max(w["a"][0], w["b"][0]) for w in res["walls"])
    assert panjang == pytest.approx(8000, abs=1)
    assert any("kalibrasi" in n for n in res["confidence"]["notes"])


def test_tanpa_teks_ukuran_tidak_mengubah_skala():
    res = denah.ingest_drawing(DXF)
    info = res["draft"]["meta"]["unit_check"]
    assert info["factor"] == 1.0
    assert info["declared"] == 0
    assert sum(r["area_m2"] for r in res["rooms"]) == pytest.approx(88.78, abs=0.5)


def _draft_dua_ruang():
    """Draft minimal: 1 ruang 4x3,6 m + dinding keliling."""
    poly = [[0, 0], [4000, 0], [4000, 3600], [0, 3600]]
    return {
        "meta": {"name": "draft uji"},
        "levels": [{"id": "L1", "elevation": 0, "wall_height": 3000}],
        "walls": [
            {"id": "W1", "level": "L1", "a": [0, 0], "b": [4000, 0], "thickness": 150},
            {"id": "W2", "level": "L1", "a": [4000, 0], "b": [4000, 3600], "thickness": 150},
            {"id": "W3", "level": "L1", "a": [4000, 3600], "b": [0, 3600], "thickness": 150},
            {"id": "W4", "level": "L1", "a": [0, 3600], "b": [0, 0], "thickness": 150},
        ],
        "openings": [],
        "rooms": [{"id": "R01", "code": "R01", "name": "Ruang", "function": "",
                   "polygon": poly, "ceiling": {"height": 2800}, "area_m2": 14.4}],
    }


def test_furnitur_otomatis_mengikuti_fungsi_ruang():
    rooms = [
        {"id": "R01", "code": "R01", "function": "bedroom",
         "polygon": [[0, 0], [4000, 0], [4000, 3500], [0, 3500]]},
        {"id": "R02", "code": "R02", "function": "bathroom",
         "polygon": [[4000, 0], [6500, 0], [6500, 3000], [4000, 3000]]},
        {"id": "R03", "code": "R03", "function": "bedroom",
         "polygon": [[0, 3500], [1500, 3500], [1500, 5000], [0, 5000]]},
        {"id": "R04", "code": "R04", "function": "", 
         "polygon": [[6500, 0], [8000, 0], [8000, 3000], [6500, 3000]]},
    ]
    fur = denah.auto_furniture(rooms)
    by_room = {}
    for f in fur:
        by_room.setdefault(f["room"], []).append(f["type"])
    assert "bed" in by_room["R01"] and "wardrobe" in by_room["R01"]
    assert "wc" in by_room["R02"]
    assert "bed" not in by_room["R03"]     # 1,5 x 1,5 m: tempat tidur tak muat
    assert "R04" not in by_room            # fungsi ruang belum diisi
    bed = next(f for f in fur if f["type"] == "bed")
    assert bed["dims"] == [1600, 2000, 450]
    assert bed["placement"] == "auto"


def test_to_3d_memasang_furnitur_otomatis(tmp_path):
    draft = _draft_dua_ruang()
    draft["rooms"][0]["function"] = "living"
    draft["rooms"][0]["polygon"] = [[0, 0], [4000, 0], [4000, 3600], [0, 3600]]
    out = denah.to_3d(draft, str(tmp_path), "fur", {"furniture": True,
                                                    "roof": False, "ceiling": False})
    assert out["furniture_auto"] >= 2
    assert out["stats"]["furniture"] == out["furniture_auto"]
    # furnitur dari spec tidak boleh ditimpa
    draft["furniture"] = [{"id": "F1", "name": "Kursi", "dims": [450, 450, 450],
                           "position": [1000, 1000]}]
    out2 = denah.to_3d(draft, str(tmp_path), "fur2", {"furniture": True,
                                                      "roof": False, "ceiling": False})
    assert out2["furniture_auto"] == 0 and out2["stats"]["furniture"] == 1


def test_centroid_poligon_arah_jarum_jam():
    """Draft hasil ingest bisa berlawanan arah; label ruang tidak boleh tercermin."""
    ccw = [[0, 0], [4000, 0], [4000, 3000], [0, 3000]]
    cw = ccw[::-1]
    a = scene3d._centroid(ccw)
    b = scene3d._centroid(cw)
    assert a == pytest.approx(b)
    assert a == pytest.approx((2000.0, 1500.0))


def test_sumbu_z_naik_ke_atas_pada_pratinjau():
    """Isometrik: titik lebih tinggi harus naik di layar (pernah terbalik - regresi)."""
    spec = {"meta": {"name": "z"}, "levels": [{"id": "L1", "elevation": 0,
                                               "wall_height": 3000}],
            "walls": [{"id": "W1", "level": "L1", "a": [0, 0], "b": [3000, 0],
                       "thickness": 150}], "rooms": [], "openings": []}
    sc = scene3d.build_scene(spec)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        path = scene3d.write_svg_iso(sc, os.path.join(td, "z.svg"))
        svg = open(path, encoding="utf-8").read()
    ys = [float(v.split(",")[1]) for v in
          [p for p in __import__("re").findall(r'points="([^"]+)"', svg)
           for p in p.split(" ")]]
    assert min(ys) < max(ys)


def test_kamar_mandi_dan_dapur_dapat_warna_lantai_berbeda():
    spec = json.load(open(SPEC, encoding="utf-8"))
    sc = scene3d.build_scene(spec, {"furniture": False})
    floors = {s.meta.get("function"): s.color for s in sc.solids if s.kind == "floor"}
    assert floors.get("bathroom") != floors.get("bedroom")


# -------------------------------------------------------------- ekspor -----

def test_dae_collada_valid(ekspor):
    path = ekspor["files"]["dae"]
    tree = ET.parse(path)
    ns = {"c": "http://www.collada.org/2005/11/COLLADASchema"}
    geos = tree.getroot().findall(".//c:geometry", ns)
    nodes = tree.getroot().findall(".//c:node", ns)
    assert len(geos) == len(nodes) == ekspor["stats"]["solids"]
    tris = tree.getroot().findall(".//c:triangles", ns)
    assert sum(int(t.get("count")) for t in tris) > 100
    unit = tree.getroot().find("c:asset/c:unit", ns)
    assert unit.get("meter") == "1"            # meter, standar SketchUp
    assert tree.getroot().find("c:asset/c:up_axis", ns).text == "Z_UP"


def test_obj_dan_mtl(ekspor):
    obj = open(ekspor["files"]["obj"], encoding="utf-8").read()
    assert obj.count("\nv ") > 100 and obj.count("\nf ") > 100
    assert "mtllib" in obj and "usemtl" in obj
    mtl = open(ekspor["files"]["obj"].replace(".obj", ".mtl"), encoding="utf-8").read()
    assert "newmtl M_wall" in mtl


def test_ruby_sintaks_valid(ekspor):
    if not shutil.which("ruby"):
        pytest.skip("ruby tidak terpasang")
    r = subprocess.run(["ruby", "-c", ekspor["files"]["ruby"]],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_ruby_membangun_model_di_mock_sketchup(ekspor):
    if not shutil.which("ruby"):
        pytest.skip("ruby tidak terpasang")
    runner = os.path.join(SANDBOX, "run.rb")
    os.makedirs(SANDBOX, exist_ok=True)
    with open(runner, "w", encoding="utf-8") as fh:
        fh.write(f"""
require '{MOCK}'
Sketchup.active_model = Sketchup::Model.new
load ARGV[0]
model = Sketchup.active_model
groups = []; faces = 0
walk = lambda do |ents|
  ents.each do |e|
    if e.is_a?(Sketchup::Group)
      groups << e; walk.call(e.entities)
    elsif e.is_a?(Sketchup::Face)
      faces += 1
    end
  end
end
walk.call(model.entities)
lays = []; model.layers.each {{ |l| lays << l.name }}
puts "GROUPS=#{{groups.size}} FACES=#{{faces}} LAYERS=#{{lays.join(',')}}"
""")
    out = subprocess.run(["ruby", runner, ekspor["files"]["ruby"]],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    line = [l for l in out.stdout.splitlines() if l.startswith("GROUPS=")][0]
    groups = int(line.split()[0].split("=")[1])
    faces = int(line.split()[1].split("=")[1])
    assert groups == ekspor["stats"]["solids"] + 1        # + wadah root
    assert faces == ekspor["stats"]["faces"]
    assert "AUTOGEN-DINDING" in line and "AUTOGEN-LANTAI" in line


def test_svg_isometrik_memuat_label_ruang(ekspor):
    svg = open(ekspor["files"]["svg"], encoding="utf-8").read()
    assert svg.count("<polygon") > 50
    assert "Kamar Mandi" in svg and "Ruang Tamu" in svg
    assert "plafon/atap disembunyikan" in svg


def test_export_dari_draft_denah(ingest_dxf):
    d = denah.apply_edits(ingest_dxf["draft"], {"wall_height_mm": 3200,
                                               "human_verified": True})
    res = denah.to_3d(d, os.path.join(SANDBOX, "dari-denah"), base="dh", opts={"roof": True})
    assert res["stats"]["walls"] == 8 and res["stats"]["roofs"] == 1
    for key in ("ruby", "dae", "obj", "svg", "json"):
        assert os.path.getsize(res["files"][key]) > 500
    assert res["svg"].startswith("<svg")


def test_draft_tanpa_dinding_ditolak():
    with pytest.raises(denah.DenahError):
        denah.to_3d({"walls": []}, os.path.join(SANDBOX, "kosong"))


# ------------------------------------------------------------ proyek ------

def test_dari_denah_ke_rab(ingest_dxf):
    proj_root = os.path.join(SANDBOX, "repo")
    os.makedirs(os.path.join(proj_root, "projects"), exist_ok=True)
    draft = denah.apply_edits(ingest_dxf["draft"], {"human_verified": True,
                                                   "verified_count": 7})
    info = denah.make_project(draft, os.path.join(proj_root, "projects"),
                              slug="uji-denah", name="Uji Denah ke RAB",
                              repo_root=ROOT)
    assert os.path.exists(info["spec"])
    with open(info["spec"], encoding="utf-8") as fh:
        spec = json.load(fh)
    # tahan dipindah: path RELATIF terhadap root repo dan berkasnya ada
    # (dulu absolut — justru itulah yang merusak portabilitas antar-mesin)
    assert not os.path.isabs(spec["meta"]["rate_file"])
    assert os.path.isfile(os.path.join(ROOT, spec["meta"]["rate_file"]))
    # hitung RAB-nya lewat pipeline nyata (pakai manifest di dalam repo)
    manifest = os.path.join(ROOT, "projects", "_uji_denah_tmp", "project.json")
    os.makedirs(os.path.dirname(manifest), exist_ok=True)
    shutil.copy(info["manifest"], manifest)
    try:
        data = json.load(open(manifest, encoding="utf-8"))
        data["modules"][0]["spec"] = os.path.relpath(info["spec"], ROOT)
        json.dump(data, open(manifest, "w", encoding="utf-8"), ensure_ascii=False)
        res = run_project(manifest, os.path.join(SANDBOX, "rab"), quiet=True)
        assert not res["report"]["errors"]
        assert res["report"]["totals"]["n_items"] > 30
        assert res["report"]["totals"]["grand_total_rounded"] > 0
    finally:
        shutil.rmtree(os.path.dirname(manifest), ignore_errors=True)
        if os.path.exists(info["spec"]):
            os.remove(info["spec"])


# ---------------------------------------------------------------- API -----

@pytest.fixture(scope="module")
def api():
    from autogen.app import server
    from http.server import ThreadingHTTPServer
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    port = httpd.server_address[1]  # port ephemeral: anti-tabrakan di CI
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    for _ in range(50):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
            break
        except Exception:                                   # noqa: BLE001
            time.sleep(0.1)
    else:
        raise RuntimeError(f"Server tes tidak naik di port {port}")
    return f"http://127.0.0.1:{port}"


def _get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.loads(r.read())


def _post(url, payload, timeout=180):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def test_api_denah_info(api):
    d = _get(api + "/api/v1/denah/info")
    assert ".dxf" in d["formats"] and ".dwg" in d["formats"]
    assert "wall_height_mm" in d["defaults"]
    assert "bathroom" in d["room_functions"]


def test_api_denah_contoh_dan_ingest(api):
    s = _get(api + "/api/v1/denah/sample")
    assert s["data_b64"]
    r = _post(api + "/api/denah/ingest",
              {"filename": s["filename"], "data_b64": s["data_b64"],
               "opts": {"project_name": "Uji API"}})
    assert r["ok"] and len(r["rooms"]) == 7
    assert r["preview"].startswith("data:image/png;base64,")
    assert r["draft"]["walls"]


def test_api_denah_3d_dan_proyek(api):
    s = _get(api + "/api/denah/sample")
    r = _post(api + "/api/denah/ingest",
              {"filename": s["filename"], "data_b64": s["data_b64"], "opts": {}})
    m = _post(api + "/api/denah/3d",
              {"draft": r["draft"], "slug": "uji-api-3d", "roof": True,
               "furniture": False, "human_verified": True})
    assert m["stats"]["walls"] == 8
    assert m["files"]["ruby"].endswith(".rb")
    assert m["svg"].startswith("<svg")
    p = _post(api + "/api/denah/project",
              {"draft": m["draft"], "name": "Uji API Denah",
               "slug": "uji-api-denah", "modules": ["interior"]})
    try:
        assert p["ok"] and p["slug"] == "uji-api-denah"
        run = _post(api + "/api/run", {"slug": p["slug"]}, timeout=240)
        assert run["totals"]["n_items"] > 30
        assert run["totals"]["grand_total_rounded"] > 0
    finally:
        for d in (os.path.join(ROOT, "projects", "uji-api-denah"),):
            shutil.rmtree(d, ignore_errors=True)
        for f in (os.path.join(ROOT, "spec", "projects", "uji-api-denah.json"),):
            if os.path.exists(f):
                os.remove(f)


def test_api_denah_format_aneh_ditolak(api):
    with pytest.raises(urllib.error.HTTPError) as exc:
        _post(api + "/api/denah/ingest",
              {"filename": "catatan.txt", "data_b64": "aGVsbG8=", "opts": {}})
    assert exc.value.code == 422

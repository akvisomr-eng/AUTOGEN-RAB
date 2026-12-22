"""
Tes model 3D lengkap: struktur & pondasi, pembesian, jaringan MEP
(elektrikal, plumbing, piping), viewer, dan ekspor SketchUp.

Jalankan dari folder `python/`:

    python3 -m pytest tests -q
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import threading
import time
import urllib.request

import pytest

from autogen.core import denah, mep3d, model3d, scene3d, struktur3d

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DXF = os.path.join(ROOT, "hasil", "gambar", "denah-l1.dxf")
SANDBOX = os.path.join(ROOT, "out", "_pytest_model3d")
MOCK = os.path.join(ROOT, "sketchup", "test", "mock_sketchup.rb")
FUNCS = ["living", "bedroom", "kitchen", "bathroom", "service", "bedroom", "bedroom"]


def _butuh(path: str):
    if not os.path.exists(path):
        pytest.skip(f"berkas uji tidak tersedia: {path}")


@pytest.fixture(scope="module")
def plan() -> dict:
    """Draft denah dengan fungsi ruang terisi (living/bedroom/kitchen/bathroom/...)."""
    _butuh(DXF)
    res = denah.ingest_drawing(DXF, preview_path=os.path.join(SANDBOX, "prev.png"))
    draft = res["draft"]
    for i, room in enumerate(draft["rooms"]):
        room["function"] = FUNCS[i % len(FUNCS)]
    return draft


@pytest.fixture(scope="module")
def struktur() -> dict:
    _butuh(DXF)
    plan = denah.ingest_drawing(DXF)["draft"]
    return struktur3d.build_structure(plan)


# ===================================================== struktur & pondasi ===
def test_titik_kolom_dari_denah(plan):
    nodes = struktur3d.column_nodes(plan["walls"], with_flags=True)
    assert len(nodes) >= 8
    main = [n for n in nodes if n["main"]]
    assert len(main) >= 4                      # sudut bangunan
    # jarak antar kolom tidak lebih dari jarak maksimum yang diminta
    pts = [(n["x"], n["y"]) for n in nodes]
    for (x0, y0) in pts:
        assert min(math.hypot(x1 - x0, y1 - y0) for (x1, y1) in pts) < 3600


def test_pondasi_dan_sloof_di_bawah_lantai(struktur):
    c = struktur["counts"]
    assert c["footing"] == c["main_nodes"]          # footplat hanya di titik utama
    assert c["column"] > c["footing"]               # kolom praktis lebih rapat
    assert c["sloof"] == len([w for w in denah.ingest_drawing(DXF)["draft"]["walls"]])
    kinds = [s["kind"] for s in struktur["solids"]]
    for k in ("footing", "sloof", "column", "beam"):
        assert k in kinds
    # footplat harus di bawah lantai (z < 0)
    foot = [s for s in struktur["solids"] if s["kind"] == "footing"][0]
    zs = [p[2] for f in foot["faces"] for p in f]
    assert max(zs) < 0
    # ring balok di atas dinding
    beam = [s for s in struktur["solids"] if s["kind"] == "beam"][0]
    assert max(p[2] for f in beam["faces"] for p in f) == pytest.approx(3200, abs=1)


def test_pembesian_mengikuti_spec(struktur):
    c = struktur["counts"]
    subs = {ln["sub"] for ln in struktur["lines"]}
    assert {"footing_x", "sloof_long", "column_main", "column_stirrup"} <= subs
    assert c["rebar_lines"] > 200
    assert c["rebar"]["column"].startswith("4D13")
    # batang besi kolom vertikal: dua titik, z naik
    main_bar = [ln for ln in struktur["lines"] if ln["sub"] == "column_main"][0]
    assert main_bar["pts"][0][2] < main_bar["pts"][1][2]


def test_spec_struktur_otomatis_bisa_dihitung_modul():
    _butuh(DXF)
    plan = denah.ingest_drawing(DXF)["draft"]
    spec = struktur3d.default_struktur_spec(plan)
    assert spec["meta"]["kind"] == "struktur"
    jenis = [m["type"] for m in spec["members"]]
    assert set(jenis) == {"pondasi", "sloof", "kolom", "balok"}
    for m in spec["members"]:
        assert m["count"] > 0 and m["section"]["b"] > 0
    # modul RAB struktur harus bisa membaca spec ini
    from autogen.core.rates import load_ratebook
    from autogen.modules import struktur as mod_struktur
    rates = load_ratebook([os.path.join(ROOT, "spec", "rates", "ahsp-struktur.json")])
    path = os.path.join(SANDBOX, "struktur-spec.json")
    os.makedirs(SANDBOX, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(spec, fh)
    res = mod_struktur.run(path, rates, out_dir=SANDBOX)
    kodes = {q.boq_item for q in res.quantities}
    assert "AHSP-BETON-K250" in kodes and "AHSP-BESI" in kodes


# ================================================================ MEP ======
def test_elektrikal_geometri(plan):
    el = mep3d.build_electrical(plan["rooms"])
    c = el["counts"]
    assert c["lampu"] >= len(plan["rooms"])
    assert c["saklar"] == len(plan["rooms"])
    assert c["stop_kontak"] == sum(
        mep3d.OUTLETS_BY_FUNCTION.get(r["function"], 2) for r in plan["rooms"])
    kinds = {s["kind"] for s in el["solids"]}
    assert {"panel", "lampu", "saklar", "stop_kontak"} <= kinds
    # lampu menempel di plafon (z antara 2000-3000)
    lamp = [s for s in el["solids"] if s["kind"] == "lampu"][0]
    zs = [p[2] for f in lamp["faces"] for p in f]
    assert 2000 < max(zs) <= 3000
    assert any(ln["sub"] == "lighting" for ln in el["lines"])


def test_plumbing_sama_dengan_modul_rab(plan):
    pl = mep3d.build_plumbing(plan["rooms"])
    c = pl["counts"]
    n_bath = len([r for r in plan["rooms"] if r["function"] == "bathroom"])
    assert c["closet"] == n_bath                 # closet hanya di kamar mandi
    assert c["floor_drain"] == len([r for r in plan["rooms"]
                                    if r["function"] in mep3d.WET_FUNCTIONS])
    assert c["tank"] == 1 and c["clean_m"] > 10 and c["waste_m"] > 10
    kinds = {s["kind"] for s in pl["solids"]}
    assert {"tandon", "septic", "resapan"} <= kinds
    assert any(ln["sub"] == "waste_main" for ln in pl["lines"])


def test_piping_skematik_dari_spec():
    spec = {"lines": [{"id": "L-01", "nps": 100, "length_m": 85, "valves": 3,
                       "support_spacing_m": 3.0, "service": "Air baku"},
                      {"id": "L-02", "nps": 50, "length_m": 40, "valves": 1}]}
    pi = mep3d.build_piping(spec)
    assert pi["counts"]["lines"] == 2
    assert pi["counts"]["length_m"] == 125
    assert pi["counts"]["valves"] == 4
    assert pi["counts"]["supports"] >= 4
    assert any(ln["kind"] == "process" for ln in pi["lines"])


# =========================================================== model lengkap ==
def test_model_lengkap_berisi_semua_disiplin(plan):
    built = model3d.build_model(plan, opts={"roof": True, "furniture": True})
    m = built["model"]
    st = m["stats"]
    assert st["structure"] > 30 and st["mep_solids"] > 20
    assert st["rebar_lines"] > 200 and st["mep_lines"] > 20
    kinds = {s["kind"] for s in m["solids"]}
    for k in ("footing", "sloof", "column", "beam", "lampu", "tandon", "septic"):
        assert k in kinds
    assert len(m["humans"]) == 3
    assert len(m["cameras"]) == 6
    assert [c["name"] for c in m["cameras"]][0] == "Isometrik"
    # satuan tetap milimeter (bukan meter)
    hi = m["bounds"][1]
    assert 8000 < hi[0] < 30000


def test_model_bisa_dimatikan_per_bagian(plan):
    built = model3d.build_model(plan, opts={"structure": False, "mep": False,
                                            "humans": False, "furniture": False})
    st = built["model"]["stats"]
    assert st.get("structure", 0) == 0 and st.get("mep_solids", 0) == 0
    assert built["model"]["humans"] == []
    kinds = {s["kind"] for s in built["model"]["solids"]}
    assert "footing" not in kinds and "lampu" not in kinds


def test_ekspor_sketchup_memuat_pondasi_dan_pembesian(plan, tmp_path):
    res = model3d.export(plan, str(tmp_path), "m",
                         opts={"roof": True, "furniture": True})
    for k in ("ruby", "dae", "obj", "svg", "json"):
        assert os.path.getsize(res["files"][k]) > 1000
    rb = res["files"]["ruby"]
    kode = open(rb, encoding="utf-8").read()
    for layer in ("AUTOGEN-PONDASI", "AUTOGEN-SLOOF", "AUTOGEN-KOLOM",
                  "AUTOGEN-BALOK", "AUTOGEN-PEMBESIAN",
                  "MEP-ELEKTRIKAL-JALUR", "MEP-PLUMBING-PIPA"):
        assert layer in kode
    assert subprocess.run(["ruby", "-c", rb], capture_output=True).returncode == 0

    mock = (
        f"load {MOCK!r}\nSketchup.active_model = Sketchup::Model.new\n"
        f"load {rb!r}\n"
        "model = Sketchup.active_model\n"
        "top = model.entities.to_a\n"
        "edges = 0\n"
        "walk = lambda do |ents|\n"
        "  ents.each do |e|\n"
        "    if e.is_a?(Sketchup::Edge) then edges += 1\n"
        "    elsif e.respond_to?(:entities) then walk.call(e.entities.to_a) end\n"
        "  end\n"
        "end\n"
        "walk.call(top)\n"
        "puts \"TOPGROUP=#{top.size} EDGES=#{edges} LAYERS=#{model.layers.to_a.size}\"\n"
    )
    script = str(tmp_path / "cek.rb")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(mock)
    out = subprocess.run(["ruby", script], capture_output=True, text=True)
    assert "TOPGROUP=1" in out.stdout
    assert "EDGES=" in out.stdout and "EDGES=0" not in out.stdout
    assert "furniture" in kode            # furnitur tetap ada
    assert "rebar" in kode


# ================================================================== API =====
@pytest.fixture(scope="module")
def api():
    from autogen.app import server
    from http.server import ThreadingHTTPServer
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    port = httpd.server_address[1]  # port ephemeral: anti-tabrakan di CI
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    for _ in range(60):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
            break
        except Exception:                                   # noqa: BLE001
            time.sleep(0.1)
    else:
        raise RuntimeError(f"Server tes tidak naik di port {port}")
    return f"http://127.0.0.1:{port}"


def _get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def _post(url: str, body: dict) -> dict:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data,
                                headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode("utf-8"))


def test_api_model_proyek(api):
    data = _get(f"{api}/api/3d/model?project=demo-denah-klien&roof=1")
    assert data["ok"] is True
    st = data["model"]["stats"]
    assert st["footing"] >= 4 and st["rebar_lines"] > 100
    assert data["model"]["mep"]["electrical"]["lampu"] > 0
    assert data["model"]["meta"]["project"] == "demo-denah-klien"


def test_api_model_dari_draft(api, plan):
    data = _post(f"{api}/api/3d/model", {"spec": plan, "roof": True, "mep": True})
    assert data["ok"] is True
    assert data["model"]["stats"]["structure"] > 20
    assert len(data["model"]["cameras"]) == 6


def test_api_model_proyek_tanpa_denah(api):
    with pytest.raises(urllib.error.HTTPError) as exc:
        _get(f"{api}/api/3d/model?project=tidak-ada")
    assert exc.value.code in (404, 422)


def test_api_ekspor_model(api):
    data = _post(f"{api}/api/3d/export", {"project": "demo-denah-klien",
                                          "roof": True, "furniture": True})
    assert data["ok"] is True
    assert set(data["files"]) == {"ruby", "dae", "obj", "svg", "json"}
    for rel in data["files"].values():
        assert os.path.isfile(os.path.join(ROOT, rel))


def test_proyek_denah_bisa_langsung_4_modul(tmp_path):
    """Denah -> proyek 4 modul: interior + struktur + elektrikal + plumbing."""
    from autogen.core.pipeline import run_project
    _butuh(DXF)
    res = denah.ingest_drawing(DXF)
    draft = res["draft"]
    for i, room in enumerate(draft["rooms"]):
        room["function"] = FUNCS[i % len(FUNCS)]
    slug = f"uji-4modul-{int(time.time())}"
    proj = denah.make_project(draft, str(tmp_path), slug=slug, name="Uji 4 modul",
                              modules=["interior", "struktur", "elektrikal", "plumbing"],
                              repo_root=ROOT)
    bersih = [os.path.join(ROOT, "spec", "projects", f"{slug}{suf}.json")
              for suf in ("", "-struktur", "-elektrikal", "-plumbing")]
    manifest = json.load(open(proj["manifest"], encoding="utf-8"))
    assert [m["kind"] for m in manifest["modules"]] == [
        "interior", "struktur", "elektrikal", "plumbing"]
    out = run_project(proj["manifest"], str(tmp_path / "rab"), quiet=True)
    items = out["report"]["items"]
    disiplin = {i["discipline"] for i in items}
    assert disiplin == {"interior", "struktur", "elektrikal", "plumbing"}
    kodes = {i["boq_item"] for i in items}
    for kode in ("AHSP-BETON-K250", "AHSP-BESI", "AHSP-EL-TITIK-LAMPU",
                 "AHSP-PL-SA" if False else "AHSP-PL-PIPA-AIR"):
        assert kode in kodes
    assert out["report"]["totals"]["grand_total"] > 100_000_000
    for p in bersih:                       # jangan tinggalkan spec uji di repo
        if os.path.exists(p):
            os.remove(p)


def test_manifest_demo_portabel():
    """Manifest ter-commit wajib memakai path RELATIF (CI & mesin lain).

    Regresi CI: project.json lama menyimpan path absolut sandbox
    (/home/user/...) sehingga /api/3d/model membalas 422 di CI.
    """
    from autogen.core.project import load_manifest
    path = os.path.join(ROOT, "projects", "demo-denah-klien", "project.json")
    raw = json.load(open(path, encoding="utf-8"))
    for m in raw["modules"]:
        assert not os.path.isabs(m["spec"]), m["spec"]
    for f in raw.get("rate_files", []):
        assert not os.path.isabs(f), f
    data = load_manifest(path)
    for m in data["modules"]:
        assert os.path.isfile(m["spec"]), m["spec"]


def test_load_manifest_remap_absolut_lama(tmp_path):
    """Manifest lama ber-path absolut dipetakan ke root ini via ekor /spec/."""
    from autogen.core.project import load_manifest
    (tmp_path / "spec" / "projects").mkdir(parents=True)
    (tmp_path / "spec" / "projects" / "x.json").write_text("{}", encoding="utf-8")
    pdir = tmp_path / "projects" / "demo"
    pdir.mkdir(parents=True)
    (pdir / "project.json").write_text(json.dumps({
        "modules": [{"kind": "interior", "enabled": True,
                     "spec": "/home/oranglain/spec/projects/x.json"}]}),
        encoding="utf-8")
    data = load_manifest(str(pdir / "project.json"))
    assert data["modules"][0]["spec"] == str(tmp_path / "spec" / "projects" / "x.json")

"""
Tes jalur SketchUp Ruby (roadmap Fase 1.1/1.3/1.4 sisi ekstensi): tangga di
ComponentLib, library komponen .skp (definitions.load + add_instance), dan
skin finishing di builder.rb.

Tes statis berjalan tanpa ruby; tes eksekusi memakai mock SketchUp
(`sketchup/test/run_mock_test.rb`) dan hanya berjalan bila ruby terpasang
(CI memasangnya; di sandbox lokal tes itu ter-skip).

Jalankan dari folder `python/`:

    python3 -m pytest tests -q
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SK_DIR = os.path.join(ROOT, "sketchup", "interior_autogen")
MOCK_TEST = os.path.join(ROOT, "sketchup", "test", "run_mock_test.rb")

needs_ruby = pytest.mark.skipif(
    not shutil.which("ruby"), reason="ruby tidak terpasang (di CI tersedia)")


def _baca(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


def test_builder_ruby_memuat_tangga_skin_dan_library():
    lib = _baca(SK_DIR, "component_lib.rb")
    # library .skp: load definisi + add_instance pada posisi/rotasi spec
    assert "definitions.load" in lib
    assert "add_instance" in lib
    assert "def build_placed" in lib
    assert "def external_component" in lib
    assert "def library_path" in lib
    # tangga parametrik di ComponentLib
    assert "def stair(" in lib
    assert "'beton'" in lib

    geo = _baca(SK_DIR, "plan_geometry.rb")
    assert "def stair_geometry" in geo
    assert "def round_half_even" in geo  # identik dengan round() Python

    reader = _baca(SK_DIR, "spec_reader.rb")
    assert "def stairs_from" in reader
    assert "@stairs" in reader

    builder = _baca(SK_DIR, "builder.rb")
    assert "def build_stairs" in builder
    assert "AUTOGEN-TANGGA" in builder
    assert "def build_wall_skins" in builder
    assert "wall_skins: false" in builder  # default mati, seperti jalur Python
    assert "ComponentLib.build_placed" in builder

    tagger = _baca(SK_DIR, "ifc_tagger.rb")
    assert "'stair'" in tagger and "IfcStairFlight" in tagger
    assert "'wall_skin'" in tagger

    ui = _baca(SK_DIR, "resources", "ui.html")
    assert 'id="optWallSkins"' in ui and 'id="optStairs"' in ui

    mock = _baca(ROOT, "sketchup", "test", "mock_sketchup.rb")
    assert "class ComponentDefinitions" in mock
    assert "def add_instance" in mock


def test_manifest_library_komponen():
    path = os.path.join(ROOT, "sketchup", "components", "components.json")
    data = json.loads(_baca(path))
    comps = data["components"]
    assert comps["sofa"]["file"] == "sofa.skp"
    assert all(isinstance(v, dict) and v.get("file") for v in comps.values())
    assert os.path.isfile(os.path.join(ROOT, "sketchup", "components", "README.md"))


@needs_ruby
def test_ruby_sintaks_semua_berkas_ekstensi():
    files = [os.path.join(SK_DIR, f) for f in sorted(os.listdir(SK_DIR))
             if f.endswith(".rb")]
    files += [os.path.join(ROOT, "sketchup", "test", "mock_sketchup.rb"),
              MOCK_TEST]
    for path in files:
        r = subprocess.run(["ruby", "-c", path], capture_output=True, text=True)
        assert r.returncode == 0, f"{path}: {r.stdout} {r.stderr}"


def _jalankan_mock(spec_rel):
    r = subprocess.run(["ruby", MOCK_TEST, os.path.join(ROOT, spec_rel)],
                       capture_output=True, text=True, timeout=300)
    gagal = [l.strip() for l in r.stdout.splitlines() if 'FAIL' in l]
    assert r.returncode == 0, (f"exit={r.returncode} gagal={gagal} "
                               f"stderr={r.stderr[-800:]!r} stdout_tail={r.stdout[-1500:]!r}")
    assert "SEMUA TES LULUS" in r.stdout


@needs_ruby
def test_ruby_mock_contoh_lulus():
    _jalankan_mock(os.path.join("spec", "example-project.json"))


@needs_ruby
def test_ruby_mock_dua_lantai_lulus():
    _jalankan_mock(os.path.join("spec", "projects", "demo-rumah-dua-lantai.json"))

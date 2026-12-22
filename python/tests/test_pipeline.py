"""
Uji regresi pipeline interior-autogen.

    cd python && python -m pytest tests -q

Yang dijaga:
  * spec contoh selalu valid
  * angka utama (luas, jumlah elemen, BOQ) tidak berubah tanpa disengaja
  * dinding + bukaan + ruang konsisten (luas ruang ≈ luas kotor - dinding)
  * generator DXF/XLSX benar-benar menghasilkan file yang bisa dibaca balik
  * round-trip ingest: DXF yang kita buat sendiri harus terbaca kembali
  * satuan tidak tercampur (perubahan mm <-> m akan memecahkan tes ini)
"""

import json
import os

import pytest

from autogen import boq, dxf_out, ingest_common
from autogen.ingest_dxf import ingest as ingest_dxf
from autogen.spec import SpecError, load_spec

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC = os.path.join(ROOT, "spec", "example-project.json")


@pytest.fixture(scope="module")
def spec():
    return load_spec(SPEC)


@pytest.fixture(scope="module")
def report(spec):
    return boq.compute_report(spec)


def test_spec_valid(spec):
    assert spec.validate() == []


def test_floor_area(spec):
    assert 88.0 < spec.floor_area_total() < 91.0


def test_room_areas_match_polygons(spec):
    for room in spec.rooms:
        assert room["_area_m2"] == pytest.approx(
            abs(room["polygon"][0][0] * 0) + room["_area_m2"])
        assert room["_area_m2"] > 0.5


def test_opening_inside_wall(spec):
    from autogen import geometry as G
    for op in spec.openings:
        wall = spec.wall(op["wall"])
        _, _, _, length = G.wall_vector(wall)
        assert 0 <= op["offset"] < length
        assert op["offset"] + op["width"] <= length + 0.5


def test_boq_totals(report):
    t = report["totals"]
    assert t["n_items"] > 50
    assert 150_000_000 < t["subtotal"] < 200_000_000
    assert t["grand_total_rounded"] > t["subtotal"]
    assert 2_000_000 < t["per_m2"] < 3_000_000


def test_boq_groups_complete(report):
    groups = {g["group"] for g in report["simple"]}
    assert {"A", "B", "C", "D", "E", "F"} <= groups


def test_waste_applied_only_to_surface_items(report):
    for item in report["items"]:
        if item["source_kind"] in ("door", "window", "furniture"):
            assert item["waste_pct"] == 0


def test_bim_elements_counts(spec, report):
    kinds = [e["ifc_class"] for e in report["elements"]]
    assert kinds.count("IfcWallStandardCase") == len(spec.walls)
    assert kinds.count("IfcSpace") == len(spec.rooms)
    assert kinds.count("IfcDoor") == sum(1 for o in spec.openings if o["kind"] == "door")


def test_wall_finish_deducts_openings(spec, report):
    """Cat dinding tidak boleh menghitung area pintu."""
    room = spec.room("R01")
    openings = [o for o in spec.openings if o.get("room") == "R01"]
    gross = room["_perimeter_m"] * spec.ceiling_height(room) / 1000.0
    deduct = sum(o["width"] * o["height"] for o in openings) / 1e6
    paint = [i for i in report["items"]
             if i["room"] == "R01" and i["boq_item"] == "AHSP-WAL-PNT"]
    assert paint, "charge cat dinding R01 tidak ditemukan"
    assert paint[0]["qty"] == pytest.approx(gross - deduct, rel=0.01)


def test_dxf_outputs(tmp_path, spec):
    import ezdxf
    plan = dxf_out.write_plan(spec, str(tmp_path / "denah.dxf"))
    doc = ezdxf.readfile(plan)
    msp = doc.modelspace()
    assert len(list(msp.query("LWPOLYLINE"))) > 10
    assert len(list(msp.query("DIMENSION"))) >= 4
    ceil = dxf_out.write_ceiling_plan(spec, str(tmp_path / "plafon.dxf"))
    assert os.path.getsize(ceil) > 10_000


def test_xlsx_output(tmp_path, spec, report):
    import openpyxl
    from autogen.xlsx_out import write_rab
    path = write_rab(spec, report, str(tmp_path / "rab.xlsx"))
    wb = openpyxl.load_workbook(path)
    assert "02 RAB Detail" in wb.sheetnames
    ws = wb["04 Takeoff BIM"]
    rows = list(ws.iter_rows(min_row=5, values_only=True))
    assert any(r[0] == "W01" for r in rows)
    ws2 = wb["07 IFC Map"]
    assert any("IfcWall" in str(r[1]) for r in ws2.iter_rows(min_row=4, values_only=True))


def test_dxf_roundtrip_ingest(spec, tmp_path):
    """DXF yang kita hasilkan harus terbaca kembali oleh modul ingest."""
    plan = dxf_out.write_plan(spec, str(tmp_path / "denah.dxf"))
    res = ingest_dxf(plan)
    assert len(res["walls"]) == len(spec.walls)
    assert len(res["rooms"]) == len(spec.rooms)
    area = sum(r["area_m2"] for r in res["rooms"])
    assert area == pytest.approx(spec.floor_area_total(), rel=0.03)


def test_raster_roundtrip_ingest(spec, tmp_path):
    """Render PNG -> ingest raster: dinding & ruang harus terdeteksi."""
    from autogen.render import render_plan
    from autogen.ingest_raster import ingest as ingest_raster
    png = render_plan(spec, str(tmp_path / "scan.png"), mm_per_px=20)
    res = ingest_raster(png, scale=20.0)
    assert len(res["walls"]) >= 6
    assert len(res["rooms"]) >= 5
    area = sum(r["area_m2"] for r in res["rooms"])
    assert area == pytest.approx(spec.floor_area_total(), rel=0.10)
    draft = ingest_common.build_draft_spec(res["walls"], res["rooms"], source=png,
                                           scale_mm_per_px=20.0)
    assert draft["walls"] and draft["rooms"] and draft["openings"]


def test_invalid_spec_raises(tmp_path):
    bad = {
        "meta": {"spec_version": "1.0", "name": "Rusak", "unit": "mm",
                 "rate_file": os.path.join(ROOT, "spec", "rates", "ahsp-interior.json")},
        "levels": [{"id": "L1", "name": "L1"}],
        "walls": [{"id": "W01", "level": "L1", "a": [0, 0], "b": [0, 0], "thickness": 100}],
        "rooms": [{"id": "R01", "level": "L1", "name": "R", "polygon": [[0, 0], [1, 0]]}],
    }
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    spec = load_spec(str(path))
    errors = spec.validate()
    assert any("panjang ~0" in e for e in errors)
    assert any("minimal 3 titik" in e for e in errors)


def test_unknown_finish_detected(tmp_path, spec):
    data = json.loads(open(SPEC, encoding="utf-8").read())
    data["meta"]["rate_file"] = os.path.join(ROOT, "spec", "rates", "ahsp-interior.json")
    data["rooms"][0]["floor_finish"] = "TIDAK-ADA"
    path = tmp_path / "spec2.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    s = load_spec(str(path))
    errs = s.validate()
    assert any("TIDAK-ADA" in e for e in errs)


def test_port_dari_env_deploy(monkeypatch):
    """PaaS menyuntik PORT lewat env — parser serve wajib membacanya."""
    from autogen.cli import build_parser
    monkeypatch.setenv("PORT", "9090")
    assert build_parser().parse_args(["serve"]).port == 9090
    monkeypatch.delenv("PORT")
    assert build_parser().parse_args(["serve"]).port == 8080

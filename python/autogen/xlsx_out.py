"""
autogen.xlsx_out
----------------
Penulis workbook RAB (satu file, 8 sheet) dari hasil `boq.compute_report`.

  00 Ringkasan      ikhtisar proyek + total + distribusi biaya
  01 RAB Sederhana  penawaran per kelompok pekerjaan (untuk klien)
  02 RAB Detail     per ruang per item + kolom AHSP (untuk pelaksana/QS)
  03 Rekap Ruang    biaya per ruang & per m2
  04 Takeoff BIM    kuantitas per elemen model (Ifc*) - sinkron dengan SketchUp
  05 Harga Satuan   daftar harga material & upah
  06 AHSP           analisa harga satuan (koefisien x harga resource)
  07 IFC Map        peta elemen -> kelas IFC -> property set
"""

from __future__ import annotations

import datetime
import os
from typing import Dict, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from . import geometry as G
from .spec import Spec

C_DARK = "1F3864"
C_MID = "2E5395"
C_ACCENT = "D9E2F3"
C_TOTAL = "FFF2CC"
C_GREY = "F2F2F2"

THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
FMT_MONEY = '#,##0'
FMT_QTY = '#,##0.00'
FMT_PCT = '0.0%'


# ------------------------------------------------------------------ helpers ---

def _title(ws: Worksheet, text: str, ncol: int, row: int = 1):
    ws.cell(row=row, column=1, value=text)
    ws.cell(row=row, column=1).font = Font(bold=True, size=14, color="FFFFFF")
    ws.cell(row=row, column=1).fill = PatternFill("solid", fgColor=C_DARK)
    ws.cell(row=row, column=1).alignment = Alignment(vertical="center")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncol)
    ws.row_dimensions[row].height = 24


def _subtitle(ws: Worksheet, text: str, ncol: int, row: int):
    ws.cell(row=row, column=1, value=text)
    ws.cell(row=row, column=1).font = Font(italic=True, size=9, color="595959")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncol)


def _header(ws: Worksheet, row: int, headers: List[str], widths: Optional[List[int]] = None):
    for i, h in enumerate(headers, start=1):
        c = ws.cell(row=row, column=i, value=h)
        c.font = Font(bold=True, color="FFFFFF", size=10)
        c.fill = PatternFill("solid", fgColor=C_MID)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
    ws.row_dimensions[row].height = 30
    if widths:
        for i, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w


def _row(ws: Worksheet, row: int, values: List, money_cols=(), qty_cols=(), pct_cols=(),
         bold=False, fill=None, border=True, wrap_cols=()):
    for i, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=i, value=v)
        c.font = Font(bold=bold, size=10)
        c.border = BORDER if border else Border()
        if i in money_cols:
            c.number_format = FMT_MONEY
        if i in qty_cols:
            c.number_format = FMT_QTY
        if i in pct_cols:
            c.number_format = FMT_PCT
        if fill:
            c.fill = PatternFill("solid", fgColor=fill)
        if i in wrap_cols:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        else:
            c.alignment = Alignment(vertical="center")


def _page(ws: Worksheet, landscape=True):
    ws.page_setup.orientation = "landscape" if landscape else "portrait"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    ws.oddFooter.center.text = "&A  -  halaman &P / &N"


# ------------------------------------------------------------------- builder ---

def write_rab(spec: Spec, report: Dict, path: str) -> str:
    wb = Workbook()
    totals = report["totals"]
    policy = spec.cost_policy
    meta = spec.meta

    # ---------------------------------------------------------- 00 ringkasan
    ws = wb.active
    ws.title = "00 Ringkasan"
    ws.sheet_view.showGridLines = False
    _title(ws, "RINGKASAN PROYEK & BIAYA", 6)
    info = [
        ("Nama proyek", meta.get("name", "-")),
        ("Kode proyek", meta.get("id", "-")),
        ("Klien", meta.get("client", "-")),
        ("Lokasi", meta.get("location", "-")),
        ("Lingkup", meta.get("discipline", "-")),
        ("Tanggal dokumen", datetime.date.today().isoformat()),
        ("Sumber harga", spec.rates.meta.get("basis", "-")),
        ("Spesifikasi", f"{spec.path}"),
    ]
    r = 3
    for k, v in info:
        ws.cell(row=r, column=1, value=k).font = Font(bold=True, size=10)
        ws.cell(row=r, column=2, value=v).font = Font(size=10)
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        r += 1

    r += 1
    _header(ws, r, ["Indikator", "Nilai", "Satuan"], [42, 22, 16])
    metrics = [
        ("Jumlah lantai", len(spec.levels), "lantai"),
        ("Jumlah ruang", len(spec.rooms), "ruang"),
        ("Luas lantai bersih (net)", round(totals["area_m2"], 2), "m2"),
        ("Panjang dinding total", round(sum(G.wall_vector(w)[3] for w in spec.walls) / 1000.0, 2), "m"),
        ("Jumlah pintu", sum(1 for o in spec.openings if o.get("kind") == "door"), "unit"),
        ("Jumlah jendela", sum(1 for o in spec.openings if o.get("kind") == "window"), "unit"),
        ("Jumlah item furnitur/kabinet", len(spec.furniture), "unit"),
        ("Jumlah elemen BIM", totals["n_elements"], "elemen"),
        ("Jumlah item RAB", totals["n_items"], "item"),
    ]
    for k, v, u in metrics:
        r += 1
        _row(ws, r, [k, v, u], qty_cols=(2,))

    r += 2
    _header(ws, r, ["Rekapitulasi Biaya", "Jumlah (Rp)", "Proporsi"], [42, 22, 16])
    rows_cost = [
        ("Subtotal pekerjaan", totals["subtotal"]),
        (f"Overhead & profit ({policy.get('overhead_pct', 0)}%)", totals["overhead"]),
        (f"Kontingensi ({policy.get('contingency_pct', 0)}%)", totals["contingency"]),
        ("Dasar Pengenaan Pajak (DPP)", totals["dpp"]),
        (f"PPN ({policy.get('ppn_pct', 0)}%)", totals["ppn"]),
    ]
    for k, v in rows_cost:
        r += 1
        _row(ws, r, [k, v, (v / totals["dpp"] if totals["dpp"] else 0)], money_cols=(2,), pct_cols=(3,))
    r += 1
    _row(ws, r, ["GRAND TOTAL", totals["grand_total_rounded"],
                 totals["grand_total_rounded"] / totals["grand_total_rounded"]],
         money_cols=(2,), pct_cols=(3,), bold=True, fill=C_TOTAL)
    ws.cell(row=r, column=2).font = Font(bold=True, size=12, color=C_DARK)
    r += 1
    _row(ws, r, ["Biaya per m2 (net)", totals["per_m2"], None], money_cols=(2,), bold=True)
    r += 3
    _subtitle(ws, "Catatan: nilai pada sheet ini dihitung otomatis dari geometri spec. "
                  "Ubah denah/parameter di project.spec.json lalu jalankan ulang generator.",
              6, r)

    # ------------------------------------------------------ 01 RAB sederhana
    ws = wb.create_sheet("01 RAB Sederhana")
    ws.sheet_view.showGridLines = False
    _title(ws, "RAB SEDERHANA - PENAWARAN PER KELOMPOK PEKERJAAN", 7)
    _subtitle(ws, f"{meta.get('name','')}  |  {meta.get('location','')}  |  "
                  f"Luas net {totals['area_m2']:.2f} m2", 7, 2)
    r = 4
    _header(ws, r, ["No", "Uraian Pekerjaan", "Satuan", "Volume", "Harga Satuan (Rp)",
                    "Jumlah (Rp)", "% Bobot"], [6, 52, 10, 12, 18, 18, 10])
    no = 0
    current_group = None
    for row in report["simple"]:
        if row["group"] != current_group:
            current_group = row["group"]
            r += 1
            agg = next((g for g in report["by_group"] if g["group"] == current_group), None)
            _row(ws, r, [current_group, row["group_name"].upper(), "", "", "", "", ""],
                 bold=True, fill=C_ACCENT)
        no += 1
        r += 1
        _row(ws, r, [no, row["item_name"], row["unit"], row["qty"], row["unit_price"],
                     row["amount"], None],
             money_cols=(5, 6), qty_cols=(4,), wrap_cols=(2,))
    # bobot
    for rr in range(5, r + 1):
        cell = ws.cell(row=rr, column=7)
        amount = ws.cell(row=rr, column=6).value
        if isinstance(amount, (int, float)) and totals["subtotal"]:
            cell.value = amount / totals["subtotal"]
            cell.number_format = '0.00%'
    r += 1
    _row(ws, r, ["", "SUBTOTAL PEKERJAAN", "", "", "", totals["subtotal"], 1.0],
         money_cols=(6,), bold=True, fill=C_TOTAL, pct_cols=(7,))
    for label, val in (("Overhead & profit", totals["overhead"]),
                       ("Kontingensi", totals["contingency"]),
                       ("PPN", totals["ppn"])):
        r += 1
        _row(ws, r, ["", label, "", "", "", val, None], money_cols=(6,))
    r += 1
    _row(ws, r, ["", "GRAND TOTAL", "", "", "", totals["grand_total_rounded"], None],
         money_cols=(6,), bold=True, fill=C_TOTAL)
    _page(ws)

    # --------------------------------------------------------- 02 RAB detail
    ws = wb.create_sheet("02 RAB Detail")
    ws.sheet_view.showGridLines = False
    _title(ws, "RAB DETAIL - PER RUANG / PER ITEM PEKERJAAN", 10)
    _subtitle(ws, "Volume sudah termasuk waste factor. Kolom AHSP = referensi analisa harga satuan "
                  "pada sheet 06.", 10, 2)
    r = 4
    _header(ws, r, ["No", "Level", "Ruang", "Kelompok", "Kode", "Uraian Pekerjaan", "Satuan",
                    "Volume", "Harga Satuan (Rp)", "Jumlah (Rp)", "AHSP"],
            [6, 8, 22, 26, 16, 44, 8, 11, 16, 16, 12])
    no = 0
    for it in report["detail"]:
        room = spec.room(it["room"]) if it.get("room") else None
        r += 1
        no += 1
        _row(ws, r, [no, it["level"] or "-", room.get("name", "-") if room else "Proyek",
                     it["group_name"], it["boq_item"], it["item_name"], it["unit"],
                     it["qty_with_waste"], it["unit_price"], it["amount"], it["ahsp_ref"]],
             money_cols=(9, 10), qty_cols=(8,), wrap_cols=(4, 6))
    r += 1
    _row(ws, r, ["", "", "", "", "", "SUBTOTAL", "", "", "", totals["subtotal"], ""],
         money_cols=(10,), bold=True, fill=C_TOTAL)
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:K{r - 1}"
    _page(ws)

    # ----------------------------------------------------------- 03 per ruang
    ws = wb.create_sheet("03 Rekap per Ruang")
    ws.sheet_view.showGridLines = False
    _title(ws, "REKAP BIAYA PER RUANG", 7)
    r = 3
    _header(ws, r, ["Kode", "Ruang", "Level", "Luas (m2)", "Biaya (Rp)", "Biaya / m2 (Rp)", "% Total"],
            [10, 30, 8, 12, 18, 18, 10])
    total_room = sum(x["amount"] for x in report["per_room"]) or 1
    for row in report["per_room"]:
        r += 1
        _row(ws, r, [row["room"], row["name"], row["level"], row["area_m2"], row["amount"],
                     row["per_m2"], row["amount"] / total_room],
             money_cols=(5, 6), qty_cols=(4,), pct_cols=(7,))
    r += 1
    _row(ws, r, ["", "TOTAL", "", totals["area_m2"], total_room, total_room / totals["area_m2"], 1.0],
         money_cols=(5, 6), qty_cols=(4,), pct_cols=(7,), bold=True, fill=C_TOTAL)
    _page(ws)

    # ------------------------------------------------------------ 04 takeoff
    ws = wb.create_sheet("04 Takeoff BIM")
    ws.sheet_view.showGridLines = False
    _title(ws, "TAKEOFF BIM - KUANTITAS PER ELEMEN MODEL", 9)
    _subtitle(ws, "Satu baris = satu elemen (komponen/grup) di model SketchUp. "
                  "ID ini sama dengan attribute 'AutoGenID' yang ditanam ekstensi Ruby, "
                  "sehingga revisi model bisa direkonsiliasi dengan RAB.", 9, 2)
    r = 4
    _header(ws, r, ["ID Elemen", "Kelas IFC", "Tipe", "Nama", "Level", "Ruang",
                    "Kuantitas", "Satuan", "Properti"],
            [16, 22, 16, 34, 8, 10, 12, 8, 60])
    for el in report["elements"]:
        r += 1
        props = "; ".join(f"{k}={v}" for k, v in el["props"].items())
        _row(ws, r, [el["id"], el["ifc_class"], el["type"], el["name"], el.get("level"),
                     el.get("room"), el["qty"], el["unit"], props],
             qty_cols=(7,), wrap_cols=(4, 9))
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:I{r}"
    _page(ws)

    # -------------------------------------------------------- 05 harga satuan
    ws = wb.create_sheet("05 Harga Satuan")
    ws.sheet_view.showGridLines = False
    _title(ws, "DAFTAR HARGA SATUAN MATERIAL & UPAH", 6)
    _subtitle(ws, spec.rates.meta.get("basis", ""), 6, 2)
    r = 3
    _header(ws, r, ["Kode", "Uraian", "Jenis", "Satuan", "Harga (Rp)", "Sumber"],
            [10, 60, 12, 10, 16, 24])
    for res in list(spec.rates.material.values()) + list(spec.rates.labor.values()):
        r += 1
        kind = "Material" if res["code"] in spec.rates.material else "Upah"
        _row(ws, r, [res["code"], res["name"], kind, res.get("unit", ""), res["price"],
                     spec.rates.meta.get("region", "-")], money_cols=(5,), wrap_cols=(2,))
    _page(ws)

    # ---------------------------------------------------------------- 06 AHSP
    ws = wb.create_sheet("06 AHSP")
    ws.sheet_view.showGridLines = False
    _title(ws, "ANALISA HARGA SATUAN PEKERJAAN (AHSP)", 8)
    _subtitle(ws, "Harga satuan = (Σ koefisien x harga resource) x (1 + markup). "
                  "Ubah koefisien/harga di kartu harga, seluruh RAB ikut berubah.", 8, 2)
    r = 4
    for code in sorted({it["boq_item"] for it in report["items"]}):
        rate = spec.rates.unit_price(code)
        _row(ws, r, [f"{code}", rate["name"], f"per {rate['unit']}", "", "", "", "",
                     f"Ref: {rate['ahsp_ref']}"], bold=True, fill=C_ACCENT)
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=5)
        r += 1
        _header(ws, r, ["Kode", "Komponen", "Jenis", "Satuan", "Koefisien", "Harga (Rp)",
                        "Jumlah (Rp)", ""])
        for comp in rate["components"]:
            r += 1
            _row(ws, r, [comp["ref"], comp["name"],
                         "Material" if comp["kind"] == "material" else "Upah",
                         comp["unit"], comp["coef"], comp["price"], comp["amount"], ""],
                 money_cols=(6, 7), qty_cols=(5,), wrap_cols=(2,))
        r += 1
        _row(ws, r, ["", "Jumlah komponen", "", "", "", "", rate["base_cost"], ""], money_cols=(7,))
        r += 1
        _row(ws, r, ["", f"Markup / overhead & profit {rate['markup_pct']}%", "", "", "", "",
                     rate["unit_price"] - rate["base_cost"], ""], money_cols=(7,))
        r += 1
        _row(ws, r, ["", "HARGA SATUAN PEKERJAAN", "", "", "", "", rate["unit_price"],
                     f"per {rate['unit']}"], money_cols=(7,), bold=True, fill=C_TOTAL)
        r += 3
    _page(ws)

    # ------------------------------------------------------------- 07 IFC map
    ws = wb.create_sheet("07 IFC Map")
    ws.sheet_view.showGridLines = False
    _title(ws, "PETA ELEMEN -> KELAS IFC -> PROPERTY SET", 5)
    _subtitle(ws, "Dipakai ekstensi Ruby untuk menanam attribute dictionary 'IFC 2x3' "
                  "sebelum export IFC dari SketchUp Pro.", 5, 2)
    r = 3
    _header(ws, r, ["Tipe Internal", "Kelas IFC", "Property Set", "Properti Wajib", "Jumlah Elemen"],
            [24, 26, 26, 46, 14])
    mapping = _ifc_mapping(report["elements"])
    for row in mapping:
        r += 1
        _row(ws, r, [row["type"], row["ifc_class"], row["pset"], row["props"], row["count"]],
             qty_cols=(5,), wrap_cols=(4,))
    _page(ws)

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    wb.save(path)
    return path


def _ifc_mapping(elements: List[Dict]) -> List[Dict]:
    prop_map = {
        "wall": ("Pset_WallCommon", "Reference, IsExternal, LoadBearing, FireRating"),
        "opening": ("Pset_DoorWindowCommon", "OverallWidth, OverallHeight, IsExternal"),
        "floor_finish": ("Pset_CoveringCommon", "Finish, PredefinedType, SurfaceArea"),
        "ceiling_finish": ("Pset_CoveringCommon", "Finish, PredefinedType, Height"),
        "space": ("Pset_SpaceCommon", "GrossPlannedArea, NetPlannedArea, OccupancyType"),
        "furniture": ("Pset_FurnitureTypeCommon", "Reference, NominalDepth, NominalHeight"),
        "wall_panel": ("Pset_CoveringCommon", "Finish, PredefinedType"),
    }
    # fallback berdasarkan kelas IFC (dipakai untuk tipe furnitur spesifik: bed, sofa, closet, ...)
    class_map = {
        "IfcFurniture": ("Pset_FurnitureTypeCommon", "Reference, NominalDepth, NominalHeight"),
        "IfcFurnishingElement": ("Pset_FurnitureTypeCommon", "Reference, NominalDepth, NominalHeight"),
        "IfcSanitaryTerminal": ("Pset_SanitaryTerminalTypeCommon", "Reference, NominalWidth, NominalHeight"),
        "IfcCovering": ("Pset_CoveringCommon", "Finish, PredefinedType"),
        "IfcDoor": ("Pset_DoorCommon", "Reference, OverallWidth, OverallHeight, IsExternal"),
        "IfcWindow": ("Pset_WindowCommon", "Reference, OverallWidth, OverallHeight, IsExternal"),
        "IfcSpace": ("Pset_SpaceCommon", "GrossPlannedArea, NetPlannedArea, OccupancyType"),
        "IfcWallStandardCase": ("Pset_WallCommon", "Reference, IsExternal, LoadBearing, FireRating"),
        "IfcWall": ("Pset_WallCommon", "Reference, IsExternal, LoadBearing, FireRating"),
    }
    agg: Dict[tuple, int] = {}
    for el in elements:
        agg[(el["type"], el["ifc_class"])] = agg.get((el["type"], el["ifc_class"]), 0) + 1
    rows = []
    for (etype, ifc), count in sorted(agg.items()):
        pset, props = prop_map.get(etype) or class_map.get(ifc, ("Pset_ElementCommon", "Name, Description"))
        rows.append({"type": etype, "ifc_class": ifc, "pset": pset, "props": props, "count": count})
    return rows

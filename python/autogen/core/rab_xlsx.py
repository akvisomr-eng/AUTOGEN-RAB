"""
autogen.core.rab_xlsx
---------------------
Workbook RAB DETAIL lintas disiplin (satu file untuk seluruh proyek).

Sheet tetap:
  00 Ringkasan        identitas proyek + rekap per disiplin + total
  01 RAB Rekap        per disiplin -> per kelompok pekerjaan
  02 RAB Detail       seluruh item dari semua disiplin (bisa difilter)
  03 AHSP             analisa harga satuan yang benar-benar dipakai
  04 Harga Satuan     daftar material & upah

Sheet tambahan datang dari masing-masing modul lewat `result.extras["sheets"]`,
sehingga menambah disiplin baru otomatis menambah sheet-nya sendiri
(mis. GRC: panel & mix + cutlist CNC; struktur: BBS penulangan; jalan: earthwork).
"""

from __future__ import annotations

import datetime
import os
from typing import Dict, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

C_DARK = "123B33"
C_MID = "1E6F5C"
C_ACCENT = "D8EFE7"
C_TOTAL = "FFF2CC"

THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
FMT_MONEY = '#,##0'
FMT_QTY = '#,##0.00'


def _title(ws: Worksheet, text: str, ncol: int, row: int = 1):
    c = ws.cell(row=row, column=1, value=text)
    c.font = Font(bold=True, size=14, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor=C_DARK)
    c.alignment = Alignment(vertical="center")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncol)
    ws.row_dimensions[row].height = 24


def _subtitle(ws: Worksheet, text: str, ncol: int, row: int):
    c = ws.cell(row=row, column=1, value=text)
    c.font = Font(italic=True, size=9, color="595959")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncol)


def _header(ws: Worksheet, row: int, headers: List[str], widths=None):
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


def _row(ws: Worksheet, row: int, values, money_cols=(), qty_cols=(), bold=False,
         fill=None, wrap_cols=()):
    for i, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=i, value=v)
        c.font = Font(bold=bold, size=10)
        c.border = BORDER
        if i in money_cols:
            c.number_format = FMT_MONEY
        if i in qty_cols:
            c.number_format = FMT_QTY
        if fill:
            c.fill = PatternFill("solid", fgColor=fill)
        c.alignment = Alignment(wrap_text=(i in wrap_cols), vertical="center")


def _page(ws: Worksheet):
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True


def write_rab_workbook(project: Dict, report: Dict, ratebook, path: str,
                       integration: Optional[Dict] = None) -> str:
    wb = Workbook()
    totals = report["totals"]
    policy = project.get("cost_policy", {})

    # ------------------------------------------------------------ 00 ringkasan
    ws = wb.active
    ws.title = "00 Ringkasan"
    ws.sheet_view.showGridLines = False
    _title(ws, "RINGKASAN PROYEK & BIAYA (MULTI-DISIPLIN)", 6)
    info = [
        ("Nama proyek", project.get("name", "-")),
        ("Kode", project.get("id", "-")),
        ("Klien", project.get("client", "-")),
        ("Lokasi", project.get("location", "-")),
        ("Tanggal", datetime.date.today().isoformat()),
        ("Dasar harga", ratebook.meta.get("basis", "-")),
        ("Modul disiplin", ", ".join(d["label"] for d in report["by_discipline"])),
    ]
    r = 3
    for k, v in info:
        ws.cell(row=r, column=1, value=k).font = Font(bold=True, size=10)
        ws.cell(row=r, column=2, value=v).font = Font(size=10)
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        r += 1

    r += 1
    _header(ws, r, ["Disiplin", "Item", "Subtotal (Rp)", "Proporsi"], [38, 10, 22, 12])
    for d in report["by_discipline"]:
        r += 1
        _row(ws, r, [d["label"], d["items"], d["amount"], d["share"]],
             money_cols=(3,), bold=False)
        ws.cell(row=r, column=4).number_format = '0.0%'

    r += 2
    _header(ws, r, ["Rekapitulasi", "Jumlah (Rp)"], [38, 22])
    for label, val in (
        ("Subtotal pekerjaan", totals["subtotal"]),
        (f"Overhead & profit ({policy.get('overhead_pct', 0)}%)", totals["overhead"]),
        (f"Kontingensi ({policy.get('contingency_pct', 0)}%)", totals["contingency"]),
        ("DPP", totals["dpp"]),
        (f"PPN ({policy.get('ppn_pct', 0)}%)", totals["ppn"]),
    ):
        r += 1
        _row(ws, r, [label, val], money_cols=(2,))
    r += 1
    _row(ws, r, ["GRAND TOTAL", totals["grand_total_rounded"]], money_cols=(2,),
         bold=True, fill=C_TOTAL)
    ws.cell(row=r, column=2).font = Font(bold=True, size=12, color=C_DARK)

    # catatan modul
    r += 3
    _header(ws, r, ["Modul", "Status", "Catatan"], [24, 12, 90])
    for res in report["results"]:
        r += 1
        status = "OK" if res.ok else "ERROR"
        note = "; ".join((res.errors or res.warnings)[:3]) or "-"
        _row(ws, r, [res.label, status, note], wrap_cols=(3,))

    # -------------------------------------------------------------- 01 rekap
    ws = wb.create_sheet("01 RAB Rekap")
    ws.sheet_view.showGridLines = False
    _title(ws, "REKAP RAB PER DISIPLIN & KELOMPOK PEKERJAAN", 6)
    r = 3
    _header(ws, r, ["Disiplin", "Kelompok", "Uraian kelompok", "Jumlah (Rp)", "% disiplin"],
            [26, 10, 46, 20, 12])
    for row in report["by_group"]:
        r += 1
        disc = next(d for d in report["by_discipline"] if d["discipline"] == row["discipline"])
        share = row["amount"] / disc["amount"] if disc["amount"] else 0
        _row(ws, r, [row["discipline_label"], row["group"], row["group_name"],
                     row["amount"], share], money_cols=(4,))
        ws.cell(row=r, column=5).number_format = '0.0%'
    r += 1
    _row(ws, r, ["", "", "SUBTOTAL", totals["subtotal"], 1.0], money_cols=(4,),
         bold=True, fill=C_TOTAL)
    _page(ws)

    # ------------------------------------------------------------- 02 detail
    ws = wb.create_sheet("02 RAB Detail")
    ws.sheet_view.showGridLines = False
    _title(ws, "RAB DETAIL - SELURUH ITEM PEKERJAAN", 12)
    _subtitle(ws, "Volume sudah termasuk waste. Satu baris = satu item pekerjaan per elemen, "
                  "siap dipakai untuk tender & progres pembayaran.", 12, 2)
    r = 4
    _header(ws, r, ["No", "Disiplin", "Kelompok", "Kode", "Uraian Pekerjaan", "Satuan",
                    "Volume", "Harga Satuan", "Jumlah (Rp)", "Elemen", "Level/Ruang", "AHSP"],
            [5, 16, 22, 16, 40, 8, 11, 15, 17, 14, 12, 11])
    for i, it in enumerate(report["detail"], start=1):
        r += 1
        _row(ws, r, [i, it["discipline_label"], it["group_name"], it["boq_item"],
                     it["item_name"], it["unit"], it["qty"], it["unit_price"],
                     it["amount"], it["element_id"],
                     f"{it['level'] or ''} {it['room'] or ''}".strip(), it["ahsp_ref"]],
             money_cols=(8, 9), qty_cols=(7,), wrap_cols=(5,))
    r += 1
    _row(ws, r, ["", "", "", "", "SUBTOTAL", "", "", "", totals["subtotal"], "", "", ""],
         money_cols=(9,), bold=True, fill=C_TOTAL)
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:L{r - 1}"
    _page(ws)

    # ---------------------------------------------------------------- 03 AHSP
    ws = wb.create_sheet("03 AHSP")
    ws.sheet_view.showGridLines = False
    _title(ws, "ANALISA HARGA SATUAN PEKERJAAN (AHSP)", 8)
    _subtitle(ws, "Hanya pekerjaan yang benar-benar dipakai di proyek ini.", 8, 2)
    r = 4
    used_codes = sorted({it["boq_item"] for it in report["items"]})
    for code in used_codes:
        rate = ratebook.unit_price(code)
        _row(ws, r, [code, rate["name"], f"per {rate['unit']}", "", "", "", "",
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
        _row(ws, r, ["", "Jumlah komponen", "", "", "", "", rate["base_cost"], ""],
             money_cols=(7,))
        r += 1
        _row(ws, r, ["", f"Markup {rate['markup_pct']}%", "", "", "", "",
                     rate["unit_price"] - rate["base_cost"], ""], money_cols=(7,))
        r += 1
        _row(ws, r, ["", "HARGA SATUAN", "", "", "", "", rate["unit_price"],
                     f"per {rate['unit']}"], money_cols=(7,), bold=True, fill=C_TOTAL)
        r += 3
    _page(ws)

    # --------------------------------------------------------- 04 harga satuan
    ws = wb.create_sheet("04 Harga Satuan")
    ws.sheet_view.showGridLines = False
    _title(ws, "DAFTAR HARGA MATERIAL & UPAH", 6)
    _subtitle(ws, ratebook.meta.get("basis", ""), 6, 2)
    r = 3
    _header(ws, r, ["Kode", "Uraian", "Jenis", "Satuan", "Harga (Rp)", "Wilayah"],
            [12, 58, 12, 10, 16, 22])
    for res in list(ratebook.material.values()) + list(ratebook.labor.values()):
        r += 1
        _row(ws, r, [res["code"], res["name"],
                     "Material" if res["kind"] == "material" else "Upah",
                     res.get("unit", ""), res["price"],
                     ratebook.meta.get("region", "-")], money_cols=(5,), wrap_cols=(2,))
    _page(ws)

    # ------------------------------------ 05 integrasi & jejak audit ---------
    sheet_no = 5
    if integration:
        ws = wb.create_sheet("05 Integrasi & Audit")
        ws.sheet_view.showGridLines = False
        _title(ws, "INTEGRASI ANTAR-MODUL & JEJAK AUDIT", 6)
        _subtitle(ws, "Setiap angka turunan lintas disiplin dicatat di sini: dari modul mana, "
                      "dengan aturan apa, dan seberapa yakin. Angka yang tidak punya asal "
                      "tidak boleh masuk RAB.", 6, 2)
        r = 4
        model = integration.get("model") or {}
        _header(ws, r, ["Model proyek bersama", "Nilai"], [34, 60])
        for k in ("building_name", "floors", "room_count", "floor_area_m2", "wet_rooms",
                  "roof_area_m2", "facade_perimeter_m", "source"):
            if model.get(k) in (None, ""):
                continue
            r += 1
            _row(ws, r, [k, model[k]], qty_cols=(2,))
        site = model.get("site") or {}
        for k, v in site.items():
            r += 1
            _row(ws, r, [f"site.{k}", v], qty_cols=(2,))
        for k, v in (model.get("structure") or {}).items():
            r += 1
            _row(ws, r, [f"struktur.{k}", v], qty_cols=(2,))

        r += 2
        _header(ws, r, ["Port", "Penyedia", "Pemakai", "Status"], [20, 18, 40, 14])
        for pt in integration.get("ports", []):
            r += 1
            pemakai = ", ".join(pt.get("consumers") or []) or "-"
            status = "dipakai" if pt.get("consumers") else "belum dipakai"
            _row(ws, r, [pt["port"], pt["provider"], pemakai, status], wrap_cols=(3,))

        r += 2
        _header(ws, r, ["No", "Sumber", "Tujuan", "Aturan turunan", "Detail",
                        "Kuantitas", "Satuan", "Keyakinan"], [5, 16, 12, 34, 52, 12, 9, 11])
        for n, e in enumerate(integration.get("events", []), start=1):
            r += 1
            _row(ws, r, [n, e["source"], e["target"], e["rule"], e["detail"],
                         e["qty"], e["unit"], e["confidence"]],
                 qty_cols=(6,), wrap_cols=(4, 5))

        warns = list(integration.get("warnings") or []) + list(report.get("warnings") or [])
        if warns:
            r += 2
            _header(ws, r, ["Catatan / peringatan mesin"], [110])
            for w in warns:
                r += 1
                _row(ws, r, [w], wrap_cols=(1,))
        _page(ws)
        sheet_no += 1

    # ------------------------------------------- sheet tambahan dari modul ----
    for res in report["results"]:
        for spec in res.extras.get("sheets", []):
            name = spec["title"][:28]
            ws = wb.create_sheet(f"{sheet_no:02d} {name}")
            ws.sheet_view.showGridLines = False
            headers = spec["headers"]
            _title(ws, spec["title"].upper(), len(headers))
            if spec.get("note"):
                _subtitle(ws, spec["note"], len(headers), 2)
            r = 3
            _header(ws, r, headers, spec.get("widths"))
            money = set(spec.get("money_cols", []))
            qty = set(spec.get("qty_cols", []))
            wrap = set(spec.get("wrap_cols", []))
            for row in spec["rows"]:
                r += 1
                _row(ws, r, row, money_cols=money, qty_cols=qty, wrap_cols=wrap)
            if spec.get("total_row"):
                r += 1
                _row(ws, r, spec["total_row"], money_cols=money, qty_cols=qty,
                     bold=True, fill=C_TOTAL)
            _page(ws)
            sheet_no += 1

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    wb.save(path)
    return path

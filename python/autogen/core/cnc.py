"""
autogen.core.cnc
----------------
Dari hasil nesting -> berkas yang bisa langsung dipakai mesin:

  1. DXF per lembar   : outline potongan + lubang, layer terpisah, siap import
                        ke software CAM (VCarve, Aspire, Fusion, Mach3, dll)
  2. G-code (GRBL)    : profil potong berlapis (multi-Z pass) + pengeboran
  3. Cutlist (CSV)    : daftar potongan untuk tukang / estimator

Semua parameter mesin (feed, plunge, RPM, kedalaman per pass, tool diameter)
diambil dari spec, bukan hard-code, karena setiap bengkel berbeda.

Catatan penting: G-code di sini **generik GRBL** (G21 mm, G90 absolut, G17 XY).
Untuk controller lain (Fanuc, Syntec, Siemens) biasanya hanya perlu ganti
header/footer dan kode spindle -- lihat `POST` di bawah.
"""

from __future__ import annotations

import math
import os
from typing import Dict, List, Optional

import ezdxf

from .nesting import Placement, Sheet

POST_GRBL = {
    "name": "GRBL / generic CNC",
    "header": [
        "G21 ; satuan mm",
        "G90 ; koordinat absolut",
        "G17 ; bidang XY",
        "G94 ; feed per menit",
    ],
    "spindle_on": "M3 S{rpm}",
    "spindle_off": "M5",
    "dwell": "G4 P{dwell}",
    "end": ["M5", "G0 Z{safe_z}", "G0 X0 Y0", "M30"],
}


def write_sheet_dxf(sheet: Sheet, path: str, *, kerf: float = 0.0,
                    tool_dia: float = 6.0, include_labels: bool = True) -> str:
    """Gambar satu lembar nesting menjadi DXF 1:1 (mm)."""
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    for name, color in (("CNC-SHEET", 8), ("CNC-PART", 7), ("CNC-HOLE", 1),
                        ("CNC-TEXT", 3), ("CNC-TOOL", 5)):
        if name not in doc.layers:
            doc.layers.add(name, color=color)
    msp = doc.modelspace()

    msp.add_lwpolyline([(0, 0), (sheet.width, 0), (sheet.width, sheet.height),
                        (0, sheet.height)], close=True, dxfattribs={"layer": "CNC-SHEET"})

    comp = kerf / 2.0 if kerf else tool_dia / 2.0
    for pl in sheet.placements:
        x0, y0 = pl.x - comp, pl.y - comp
        x1, y1 = pl.x + pl.w + comp, pl.y + pl.h + comp
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True,
                           dxfattribs={"layer": "CNC-PART"})
        for hole in pl.holes:
            cx = pl.x + hole["x"]
            cy = pl.y + hole["y"]
            r = max(1.0, hole["d"] / 2.0)
            msp.add_circle((cx, cy), r, dxfattribs={"layer": "CNC-HOLE"})
            # tanda silang tengah untuk operator (bor/pusat)
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                msp.add_line((cx, cy), (cx + dx * (r + 4), cy + dy * (r + 4)),
                             dxfattribs={"layer": "CNC-HOLE"})
        if include_labels:
            size = max(8.0, min(pl.h, pl.w) / 18.0)
            msp.add_text(f"{pl.label}  {pl.w:.0f}x{pl.h:.0f}",
                         height=size, dxfattribs={"layer": "CNC-TEXT"}) \
               .set_placement((pl.x + pl.w / 2, pl.y + pl.h / 2), align=_center())
            if pl.rotated:
                msp.add_text("ROTASI", height=size * 0.8, dxfattribs={"layer": "CNC-TEXT"}) \
                   .set_placement((pl.x + size, pl.y + pl.h - size * 1.6), align=_left())

    msp.add_text(f"LEMBAR {sheet.index}  {sheet.width:.0f} x {sheet.height:.0f} mm  "
                 f"| material: {sheet.material or '-'} | kerf {kerf:g} mm",
                 height=max(10.0, sheet.width / 80.0),
                 dxfattribs={"layer": "CNC-TEXT"}).set_placement((10, sheet.height + 12),
                                                                 align=_left())
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    doc.saveas(path)
    return path


def _center():
    from ezdxf.enums import TextEntityAlignment
    return TextEntityAlignment.MIDDLE_CENTER


def _left():
    from ezdxf.enums import TextEntityAlignment
    return TextEntityAlignment.MIDDLE_LEFT


# ------------------------------------------------------------------ G-code ---

def write_gcode(sheet: Sheet, path: str, *, thickness: float = 18.0,
                tool_dia: float = 6.0, feed: float = 1800.0, plunge: float = 400.0,
                rpm: int = 16000, step_down: float = 6.0, safe_z: float = 5.0,
                spindle_dwell: float = 1.0, post: Dict = POST_GRBL,
                drill_holes: bool = True) -> str:
    """G-code potong profil + lubang untuk satu lembar."""
    lines: List[str] = []
    lines.append(f"; Interior AutoGen - CNC - lembar {sheet.index}")
    lines.append(f"; sheet {sheet.width:.1f} x {sheet.height:.1f} mm, "
                 f"material {sheet.material or '-'} t={thickness:g} mm, "
                 f"tool D{tool_dia:g} mm")
    lines.extend(post["header"])
    lines.append(post["spindle_on"].format(rpm=int(rpm)))
    lines.append(post["dwell"].format(dwell=spindle_dwell))
    lines.append(f"G0 Z{safe_z:.2f}")

    passes = max(1, int(math.ceil(thickness / step_down)))
    depth_step = thickness / passes

    comp = tool_dia / 2.0

    if drill_holes:
        for pl in sheet.placements:
            for hole in pl.holes:
                cx = pl.x + hole["x"]
                cy = pl.y + hole["y"]
                lines.append(f"; drill {pl.label} D{hole['d']:.0f}")
                lines.append(f"G0 X{cx:.2f} Y{cy:.2f}")
                lines.append(f"G0 Z{safe_z:.2f}")
                lines.append(f"G1 Z{-thickness:.2f} F{plunge:.0f}")
                lines.append(f"G0 Z{safe_z:.2f}")

    for pl in sheet.placements:
        x0, y0 = pl.x - comp, pl.y - comp
        x1, y1 = pl.x + pl.w + comp, pl.y + pl.h + comp
        lines.append(f"; profile {pl.label} ({pl.w:.0f}x{pl.h:.0f})")
        for k in range(1, passes + 1):
            z = -depth_step * k
            lines.append(f"G0 Z{safe_z:.2f}")
            lines.append(f"G0 X{x0:.2f} Y{y0:.2f}")
            lines.append(f"G1 Z{z:.2f} F{plunge:.0f}")
            lines.append(f"G1 X{x1:.2f} Y{y0:.2f} F{feed:.0f}")
            lines.append(f"G1 X{x1:.2f} Y{y1:.2f}")
            lines.append(f"G1 X{x0:.2f} Y{y1:.2f}")
            lines.append(f"G1 X{x0:.2f} Y{y0:.2f}")
            lines.append(f"G0 Z{safe_z:.2f}")

    for line in post["end"]:
        lines.append(line.format(safe_z=safe_z))

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def cutlist_rows(sheets: List[Sheet]) -> List[Dict]:
    """Daftar potongan unik (untuk sheet Excel / lampiran tukang)."""
    agg: Dict[tuple, Dict] = {}
    for sheet in sheets:
        for pl in sheet.placements:
            key = (pl.label.split("#")[0], round(pl.w), round(pl.h))
            row = agg.setdefault(key, {"label": key[0], "w": round(pl.w), "h": round(pl.h),
                                       "qty": 0, "sheets": set(), "holes": len(pl.holes)})
            row["qty"] += 1
            row["sheets"].add(sheet.index)
    rows = []
    for row in agg.values():
        row["sheets"] = ",".join(str(s) for s in sorted(row["sheets"]))
        row["area_m2"] = round(row["w"] * row["h"] * row["qty"] / 1e6, 4)
        rows.append(row)
    return sorted(rows, key=lambda r: (-r["w"], -r["h"]))

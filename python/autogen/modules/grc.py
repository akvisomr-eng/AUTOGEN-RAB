"""
autogen.modules.grc
-------------------
Modul GRC (Glassfibre Reinforced Cement): panel fasad, krawangan/ornamen,
shading, cladding.

Yang dihasilkan modul ini:
  1. Kuantitas & RAB : volume GRC (m3), campuran (kg), cetakan/mold (m2),
     tulangan, angkur, sealant, coating, instalasi, dan biaya pola CNC (m2).
  2. Pola CNC        : DXF per lembar (outline + lubang) + G-code GRBL + cutlist.
     Pola ini dipakai untuk membuat cetakan (EPS/kayu/resin) atau langsung
     memotong panel krawangan.
  3. Tabel           : rekap mix per tipe panel, berat per panel, kebutuhan mold.
  4. Elemen BIM      : satu baris per tipe panel (kelas IFC bawaan: IfcCovering /
     IfcBuildingElementProxy, bisa dioverride di spec).

Batas yang jujur: modul ini TIDAK melakukan desain struktur GRC (momen lentur
panel, sambungan angkur terhadap beban angin). Itu pekerjaan insinyur struktur.
Yang dihitung adalah geometri, kuantitas, dan berat -- bahan yang benar untuk
RAB, penawaran, dan persiapan produksi.
"""

from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Optional

from ..core.nesting import Part, nest, summarize
from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(
    kind="grc",
    label="GRC / Ornamen & Fasad",
    description="Panel GRC, krawangan, shading: kuantitas, mix, mold, pola CNC, RAB.",
    icon="▤",
    outputs=["RAB detail", "Pola CNC (DXF + G-code)", "Cutlist", "Elemen IFC"],
    notes=["Desain struktur panel & angkur tetap tanggung jawab insinyur struktur."],
    group="arsitektur",
    version="1.0.0",
    provides={"grc_area_m2": "luas panel GRC terpasang (m2)"},
    requires=[],
)


# --------------------------------------------------------------- geometri ----

def shape_geometry(shape: Dict) -> Dict:
    kind = shape.get("kind", "rect")
    if kind == "rect":
        w, h = float(shape["w"]), float(shape["h"])
        return {"area": w * h, "perimeter": 2 * (w + h), "bbox": (w, h)}
    if kind == "circle":
        d = float(shape["d"])
        return {"area": math.pi * d * d / 4.0, "perimeter": math.pi * d, "bbox": (d, d)}
    if kind == "polygon":
        pts = shape["points"]
        area = 0.0
        per = 0.0
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            area += x1 * y2 - x2 * y1
            per += math.hypot(x2 - x1, y2 - y1)
        return {"area": abs(area) / 2.0, "perimeter": per,
                "bbox": (max(xs) - min(xs), max(ys) - min(ys)), "points": pts}
    raise ValueError(f"shape.kind tidak dikenal: {kind}")


def pattern_geometry(pattern: Optional[Dict], shape: Dict, geo: Dict) -> Dict:
    """Hitung lubang & posisinya (mm, relatif pojok kiri-bawah bbox)."""
    if not pattern or pattern.get("kind") in (None, "none"):
        return {"count": 0, "hole_area": 0.0, "hole_perimeter": 0.0, "holes": []}

    kind = pattern["kind"]
    hole = pattern.get("hole", "circle")
    d = float(pattern.get("d", 40))
    holes: List[Dict] = []

    if kind == "grid":
        cols = int(pattern.get("cols", 1))
        rows = int(pattern.get("rows", 1))
        margin = float(pattern.get("margin", min(geo["bbox"]) * 0.1))
        bw, bh = geo["bbox"]
        span_x = bw - 2 * margin
        span_y = bh - 2 * margin
        for i in range(cols):
            for j in range(rows):
                cx = margin + (span_x * (i + 0.5) / cols if cols > 1 else span_x / 2)
                cy = margin + (span_y * (j + 0.5) / rows if rows > 1 else span_y / 2)
                holes.append({"x": cx, "y": cy, "d": d})
    elif kind == "ring":
        rings = int(pattern.get("rings", 2))
        spokes = int(pattern.get("spokes", 8))
        if shape.get("kind") != "circle":
            raise ValueError("pattern.kind='ring' hanya untuk shape circle.")
        R = float(shape["d"]) / 2.0
        r0 = float(pattern.get("inner_margin", R * 0.25))
        for ri in range(rings):
            radius = r0 + (R - r0) * (ri + 0.5) / rings
            for si in range(spokes):
                ang = 2 * math.pi * si / spokes + (math.pi / spokes if ri % 2 else 0)
                holes.append({"x": R + radius * math.cos(ang),
                              "y": R + radius * math.sin(ang), "d": d})
    else:
        raise ValueError(f"pattern.kind tidak dikenal: {kind}")

    if hole == "square":
        hole_area = d * d
        hole_perimeter = 4 * d
    else:
        hole_area = math.pi * d * d / 4.0
        hole_perimeter = math.pi * d
    return {"count": len(holes), "hole_area": hole_area * len(holes),
            "hole_perimeter": hole_perimeter * len(holes), "holes": holes}


# ------------------------------------------------------------------ modul -----

def run(spec_path: str, ratebook, out_dir: Optional[str] = None,
        ctx=None) -> ModuleResult:
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    meta = spec.get("meta", {})
    material = spec.get("material", {})
    density = float(material.get("density_kg_m3", 1850))
    waste = float(material.get("waste_pct", 5))
    seal_factor = float(spec.get("installation", {}).get("sealant_factor", 0.5))
    board = material.get("board", {"w": 2440, "h": 1220, "kerf": 6, "margin": 15})

    res = ModuleResult(kind=INFO.kind, label=meta.get("name") or INFO.label,
                       spec_path=spec_path, meta=meta)
    res.errors.extend(_validate(spec))

    panels = spec.get("panels", [])
    q: List[Quantity] = []

    total_area = 0.0
    total_volume = 0.0
    total_weight = 0.0
    total_holes = 0
    cnc_parts: List[Part] = []
    panel_rows: List[List] = []
    weight_warn = []

    for panel in panels:
        pid = panel["id"]
        try:
            geo = shape_geometry(panel["shape"])
            pat = pattern_geometry(panel.get("pattern"), panel["shape"], geo)
        except (KeyError, ValueError) as exc:
            res.errors.append(f"Panel {pid}: {exc}")
            continue

        qty = int(panel.get("qty", 1))
        thickness = float(panel.get("thickness", material.get("default_thickness", 20)))
        net_area_mm2 = max(0.0, geo["area"] - pat["hole_area"])
        net_area_m2 = net_area_mm2 / 1e6
        gross_area_m2 = geo["area"] / 1e6
        volume_m3 = net_area_mm2 * thickness / 1e9
        weight_kg = volume_m3 * density
        mold = panel.get("mold") or {}
        molds = max(1, math.ceil(qty / max(1, int(mold.get("reuse", 20)))))
        anchors = int(panel.get("anchors_per_panel", 4))
        rebar = float(panel.get("reinforcement_kg_m2", 0.0))

        # ---- kuantitas RAB ----
        def add(code, qty_, unit, note, waste_pct=waste, kind="panel"):
            q.append(Quantity(boq_item=code, qty=qty_, unit=unit, discipline=INFO.kind,
                              element_id=pid, level=panel.get("level", ""),
                              source_kind=kind, note=note, waste_pct=waste_pct))

        add("AHSP-GRC-BODY", volume_m3 * qty, "m3", f"{panel['name']} t={thickness:g} mm")
        add("AHSP-GRC-MOLD", gross_area_m2 * molds, "m2",
            f"cetakan {molds} unit (reuse {mold.get('reuse', 20)}x)", waste_pct=0)
        add("AHSP-GRC-FINISH", net_area_m2 * qty, "m2",
            panel.get("finish", {}).get("coating", "-"), waste_pct=3)
        add("AHSP-GRC-INSTALL", net_area_m2 * qty, "m2", "angkat & pasang", waste_pct=0)
        add("AHSP-GRC-ANCHOR", anchors * qty, "titik", f"{anchors} angkur/panel", waste_pct=2)
        add("AHSP-GRC-SEAL", geo["perimeter"] / 1000.0 * seal_factor * qty, "m",
            "nat antar panel (faktor 0,5 keliling/panel)", waste_pct=5)
        if rebar > 0:
            add("AHSP-GRC-REBAR", net_area_m2 * rebar * qty, "kg",
                f"tulangan {rebar:g} kg/m2", waste_pct=3)
        if pat["count"] > 0:
            add("AHSP-GRC-CNC", gross_area_m2 * molds, "m2",
                f"pola CNC {pat['count']} lubang/panel, {molds} cetakan", waste_pct=0)

        total_area += net_area_m2 * qty
        total_volume += volume_m3 * qty
        total_weight += weight_kg * qty
        total_holes += pat["count"] * qty

        if weight_kg > 80:
            weight_warn.append(f"Panel {pid} berbobot {weight_kg:.0f} kg/unit - butuh alat angkat.")

        res.elements.append({
            "id": pid, "ifc_class": panel.get("ifc_class", "IfcCovering"),
            "type": "grc_panel", "name": panel["name"],
            "level": panel.get("level", ""), "room": "", "qty": round(net_area_m2 * qty, 3),
            "unit": "m2",
            "props": {"Thickness": thickness, "Volume_m3": round(volume_m3 * qty, 3),
                      "Weight_kg": round(weight_kg * qty, 1), "Holes": pat["count"] * qty,
                      "Mold": mold.get("id", "-"), "Panels": qty},
        })

        panel_rows.append([
            pid, panel["name"], panel["shape"].get("kind", "rect"),
            f"{geo['bbox'][0]:.0f} x {geo['bbox'][1]:.0f}", qty, thickness,
            round(gross_area_m2, 3), round(net_area_m2, 3), pat["count"],
            round(volume_m3 * qty, 3), round(weight_kg * qty, 1),
            molds, mold.get("id", "-"),
        ])

        # ---- part untuk CNC ----
        if panel.get("pattern", {}).get("kind") not in (None, "none") or panel.get("cnc", True):
            cnc_parts.append(Part(
                id=pid, w=geo["bbox"][0], h=geo["bbox"][1], qty=molds,
                label=pid, allow_rotate=not bool(panel.get("grain")),
                holes=[{"x": h["x"], "y": h["y"], "d": h["d"]} for h in pat["holes"]],
                meta={"panel": panel["name"], "thickness": thickness,
                      "mold": mold.get("id", "-"), "reuse": mold.get("reuse", 20)},
            ))

    # ---- sheet tambahan untuk workbook RAB ----
    res.extras["sheets"] = [
        {
            "title": "GRC Panel & Berat",
            "note": "Luas bersih = luas bentuk dikurangi lubang. Berat = volume x densitas. "
                    "Mold = ceil(qty / reuse), jadi pola CNC hanya dibuat sejumlah mold.",
            "headers": ["ID", "Nama panel", "Bentuk", "Bbox (mm)", "Qty", "t (mm)",
                        "Luas bruto m2", "Luas bersih m2", "Lubang", "Volume m3",
                        "Berat kg", "Mold", "Kode mold"],
            "rows": panel_rows,
            "widths": [10, 26, 10, 14, 7, 8, 12, 12, 8, 11, 11, 7, 12],
            "qty_cols": [7, 8, 10, 11],
        }
    ]

    # ---- CNC ----
    if out_dir and cnc_parts:
        res.drawings.extend(_export_cnc(cnc_parts, board, out_dir, res))

    res.quantities = q
    res.provides = {"grc_area_m2": round(total_area, 2)}
    res.summary = {
        "panels": len(panels),
        "panel_units": sum(int(p.get("qty", 1)) for p in panels),
        "area_m2": round(total_area, 2),
        "volume_m3": round(total_volume, 3),
        "weight_kg": round(total_weight, 0),
        "holes": total_holes,
    }
    res.warnings.extend(weight_warn)
    return res


def _validate(spec: Dict) -> List[str]:
    errs: List[str] = []
    if not spec.get("panels"):
        errs.append("Tidak ada 'panels' di spec GRC.")
    seen = set()
    for p in spec.get("panels", []):
        pid = p.get("id", "?")
        if pid in seen:
            errs.append(f"ID panel ganda: {pid}")
        seen.add(pid)
        if "shape" not in p:
            errs.append(f"Panel {pid}: 'shape' wajib ada (rect | circle | polygon).")
        if float(p.get("thickness", 0)) <= 0:
            errs.append(f"Panel {pid}: thickness harus > 0.")
    return errs


def _export_cnc(parts: List[Part], board: Dict, out_dir: str, res: ModuleResult) -> List[str]:
    from ..core.cnc import cutlist_rows, write_gcode, write_sheet_dxf

    cnc_dir = os.path.join(out_dir, "cnc-grc")
    os.makedirs(cnc_dir, exist_ok=True)
    sheets = nest(parts, float(board.get("w", 2440)), float(board.get("h", 1220)),
                  kerf=float(board.get("kerf", 6)), margin=float(board.get("margin", 15)),
                  material="Mold board / GRC pattern")
    stat = summarize(sheets, kerf=float(board.get("kerf", 6)))
    res.extras["cnc"] = stat
    if stat.get("oversized_parts"):
        res.warnings.append(
            "Panel berikut lebih besar dari lembar " + f"{board.get('w')}x{board.get('h')} mm "
            "sehingga dibuatkan lembar khusus (butuh board lebih besar): "
            + ", ".join(sorted(set(stat["oversized_parts"]))))

    made: List[str] = []
    for sheet in sheets:
        dxf = os.path.join(cnc_dir, f"pola-grc-lembar-{sheet.index:02d}.dxf")
        gcode = os.path.join(cnc_dir, f"pola-grc-lembar-{sheet.index:02d}.nc")
        write_sheet_dxf(sheet, dxf, kerf=float(board.get("kerf", 6)))
        write_gcode(sheet, gcode, thickness=board.get("mold_thickness", 20),
                    tool_dia=board.get("tool_dia", 6), feed=board.get("feed", 1800),
                    plunge=board.get("plunge", 400), rpm=board.get("rpm", 16000))
        made.extend([dxf, gcode])

    rows = [[r["label"], r["w"], r["h"], r["qty"], r["area_m2"], r["holes"], r["sheets"]]
            for r in cutlist_rows(sheets)]
    res.extras["sheets"].append({
        "title": "GRC Cutlist CNC",
        "note": f"Nesting ke lembar {board.get('w')}x{board.get('h')} mm, "
                f"kerf {board.get('kerf')} mm. DXF & G-code ada di out/cnc-grc/.",
        "headers": ["Panel", "Lebar (mm)", "Tinggi (mm)", "Qty", "Luas m2", "Lubang", "Lembar"],
        "rows": rows,
        "widths": [16, 12, 12, 8, 12, 9, 10],
        "qty_cols": [5],
    })
    res.summary["cnc"] = stat
    return made



"""
autogen.modules.struktur
------------------------
Modul struktur beton bertulang: kolom, balok, plat, sloof, pondasi, dinding geser.

Keluaran:
  1. Volume beton per mutu (K-250/K-300/K-350)
  2. Luas bekisting sesuai tipe elemen (kolom/balok/plat/pondasi)
  3. Berat besi + **BBS (Bar Bending Schedule)** lengkap dengan panjang potong
     per batang, jumlah, dan berat -- ini yang dipakai tukang besi di lapangan
  4. Rasio besi kg/m3 sebagai cek kewajaran
  5. Gambar detail penulangan DXF per tipe elemen (potongan 1:10 dengan dimensi)

BATAS YANG JUJUR -- modul ini TIDAK melakukan analisis struktur:
  * tidak menghitung momen, geser, lendutan, atau kebutuhan tulangan dari beban
  * tidak mendesain dimensi/penulangan; pengguna memasukkan hasil desain
    (dari SAP2000/ETABS/SNI) ke spec, lalu modul ini menghitung kuantitas & RAB
  * tidak menghasilkan output untuk SAP2000 (format .s2k) -- jalur integrasi
    analisis ada di modul terpisah di roadmap
Yang dihitung: geometri, kuantitas, berat besi, BBS, dan gambar detail.
"""

from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Optional

from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(
    kind="struktur",
    label="Struktur Beton Bertulang",
    description="Kolom, balok, plat, pondasi: volume beton, bekisting, BBS besi, detail penulangan.",
    icon="▥",
    outputs=["RAB detail", "BBS (bar bending schedule)", "Detail penulangan DXF", "Elemen IFC"],
    notes=["Bukan program analisis struktur. Dimensi & tulangan berasal dari spec hasil desain."],
    group="struktur",
    version="1.0.0",
    provides={"structure": "footing_count, footing_plan_area_m2, footing_depth_m, "
                           "footing_volume_m3, concrete_m3, slab_area_m2"},
    requires=["rooms"],
)

KG_PER_M = lambda d: 0.006165 * d * d      # berat besi per meter (kg/m), d dalam mm


# ------------------------------------------------------------- perhitungan ---

def _stirrup(member: Dict, b: float, h: float, clear_span_mm: float) -> Dict:
    """Sengkang: b/h/selimut/spasi dalam mm, panjang bersih juga mm."""
    st = member.get("stirrup")
    if not st:
        return {}
    dia = float(st.get("dia", 10))
    spacing = float(st.get("spacing", 150))
    cover = float(st.get("cover", member.get("cover", 40)))
    spacing_end = float(st.get("spacing_end", spacing))
    end_len = float(st.get("end_length", 0))
    hook = float(st.get("hook_factor", 10)) * dia

    n_main = 0
    if end_len > 0 and spacing_end < spacing:
        n_end = int(math.floor(end_len / spacing_end)) + 1
        n_mid = int(math.floor(max(0.0, clear_span_mm - 2 * end_len) / spacing)) + 1
        count = 2 * n_end + n_mid
    else:
        count = int(math.floor(clear_span_mm / spacing)) + 1

    per = 2 * ((b - 2 * cover) + (h - 2 * cover)) + 2 * hook
    return {"dia": dia, "count": count, "per_stirrup_mm": per,
            "cover": cover, "spacing": spacing}


def member_geometry(m: Dict, defaults: Dict) -> Dict:
    """Kembalikan dict: volume_m3, formwork_m2, bars[], notes."""
    typ = m["type"]
    count = int(m.get("count", 1))
    bars: List[Dict] = []
    notes: List[str] = []
    cover = float(m.get("cover", defaults.get("cover", 40)))

    if typ in ("kolom", "column"):
        b, h = float(m["section"]["b"]), float(m["section"]["h"])
        L = float(m["length"]) / 1000.0
        volume = b * h / 1e6 * L
        formwork = 2 * (b + h) / 1000.0 * L
        main = m.get("main_rebar", {})
        dia = float(main.get("dia", 19))
        n = int(main.get("n", 8))
        anchor = float(main.get("anchorage_factor", 40)) * dia / 1000.0
        bars.append(_bar(m["id"], "TUL-UTAMA", dia, "lurus", n * count,
                         L + 2 * anchor, m.get("lap_factor", 0) * dia / 1000.0,
                         "tulangan utama kolom"))
        st = _stirrup(m, b, h, L * 1000.0 - 2 * cover)      # mm
        if st:
            bars.append(_bar(m["id"], "SENGKANG", st["dia"], "sengkang", st["count"] * count,
                             st["per_stirrup_mm"] / 1000.0, 0.0,
                             f"spasi {st['spacing']:g} mm, selimut {st['cover']:g} mm"))
        if L > float(defaults.get("stock_length_m", 12)):
            notes.append(f"{m['id']}: panjang {L:.2f} m > 12 m, tambah sambungan lewatan "
                         f"(sudah dihitung lewat lap_factor).")

    elif typ in ("balok", "beam", "sloof"):
        b, h = float(m["section"]["b"]), float(m["section"]["h"])
        L = float(m["length"]) / 1000.0
        volume = b * h / 1e6 * L
        slab_t = float(m.get("slab_thickness", 0)) / 1000.0
        formwork = (b + 2 * max(0.0, h - slab_t * 1000)) / 1000.0 * L
        for key, mark, desc in (("bottom_rebar", "TUL-BAWAH", "tulangan tarik"),
                                ("top_rebar", "TUL-ATAS", "tulangan tekan")):
            rb = m.get(key)
            if not rb:
                continue
            dia = float(rb.get("dia", 19))
            n = int(rb.get("n", 4))
            anchor = float(rb.get("anchorage_factor", 40)) * dia / 1000.0
            bars.append(_bar(m["id"], mark, dia, "lurus", n * count, L + 2 * anchor,
                             float(m.get("lap_factor", 0)) * dia / 1000.0, desc))
        st = _stirrup(m, b, h, L * 1000.0 - 2 * cover)       # mm
        if st:
            bars.append(_bar(m["id"], "SENGKANG", st["dia"], "sengkang", st["count"] * count,
                             st["per_stirrup_mm"] / 1000.0, 0.0,
                             f"spasi {st['spacing']:g} mm ({st['count']} bh/elemen)"))

    elif typ in ("plat", "slab"):
        t = float(m["thickness"]) / 1000.0
        w = float(m["w"]) / 1000.0
        d = float(m["d"]) / 1000.0
        volume = w * d * t
        formwork = w * d
        reb = m.get("rebar", {})
        dia = float(reb.get("dia", 10))
        sp = float(reb.get("spacing", 150)) / 1000.0
        hook = float(reb.get("hook_factor", 10)) * dia / 1000.0
        layers = int(m.get("layers", 1))
        layer_name = "bawah" if layers == 1 else "bawah+atas"
        # arah X (batang sepanjang d) dan arah Y (sepanjang w)
        for axis, span_len, other in (("X", d, w), ("Y", w, d)):
            n = int(math.floor(other / sp)) + 1
            bars.append(_bar(m["id"], f"PLAT-{axis}", dia, "lurus", n * layers * count,
                             span_len + 2 * hook, 0.0,
                             f"lapisan {layer_name}, spasi {reb.get('spacing', 150)} mm"))
        notes.append(f"{m['id']}: luas {w*d:.2f} m2, bekisting = luas plat "
                     f"(tidak termasuk tepi/balok).")

    elif typ in ("pondasi", "footing", "footplat"):
        b = float(m["section"]["b"]) / 1000.0
        l = float(m["section"]["l"]) / 1000.0
        t = float(m["thickness"]) / 1000.0
        volume = b * l * t
        formwork = 2 * (b + l) * t
        reb = m.get("rebar", {})
        dia = float(reb.get("dia", 16))
        sp = float(reb.get("spacing", 150)) / 1000.0
        hook = float(reb.get("hook_factor", 10)) * dia / 1000.0
        layers = int(m.get("layers", 1))
        for axis, span_len, other in (("X", b, l), ("Y", l, b)):
            n = int(math.floor(other / sp)) + 1
            bars.append(_bar(m["id"], f"PONDASI-{axis}", dia, "lurus", n * layers * count,
                             span_len + 2 * hook, 0.0,
                             f"mesh bawah, spasi {reb.get('spacing', 150)} mm"))
        footplan = b * l * count
        depth_m = t

    elif typ in ("dinding_geser", "shearwall"):
        b = float(m["section"]["b"]) / 1000.0     # tebal
        L = float(m["section"]["l"]) / 1000.0
        H = float(m["length"]) / 1000.0
        volume = b * L * H
        formwork = 2 * L * H
        reb = m.get("rebar", {})
        dia = float(reb.get("dia", 13))
        sp = float(reb.get("spacing", 200)) / 1000.0
        hook = float(reb.get("hook_factor", 10)) * dia / 1000.0
        for axis, span_len, other in (("V", H, L), ("H", L, H)):
            n = int(math.floor(other / sp)) + 1
            bars.append(_bar(m["id"], f"WALL-{axis}", dia, "lurus", n * 2 * count,
                             span_len + 2 * hook, 0.0, "2 lapis, spasi "
                             f"{reb.get('spacing', 200)} mm"))
    else:
        raise ValueError(f"type elemen tidak dikenal: {typ}")

    total_rebar = sum(b["weight_kg"] for b in bars)
    out = {
        "type": typ, "count": count, "volume_m3": volume * count,
        "formwork_m2": formwork * count, "bars": bars, "rebar_kg": total_rebar,
        "rebar_ratio": (total_rebar / (volume * count)) if volume * count else 0.0,
        "notes": notes,
    }
    if typ in ("pondasi", "footing", "footplat"):
        out["footplan"] = footplan
        out["depth_m"] = depth_m
    return out


def _bar(member_id: str, mark: str, dia: float, shape: str, n: int,
         length_m: float, lap_extra_m: float, desc: str) -> Dict:
    total_len = (length_m + lap_extra_m) * n
    return {
        "member": member_id, "mark": f"{member_id}-{mark}", "dia": dia, "shape": shape,
        "n": n, "length_each_m": length_m + lap_extra_m,
        "total_length_m": total_len, "weight_kg": total_len * KG_PER_M(dia),
        "desc": desc,
    }


# ------------------------------------------------------------------ modul -----

FORMWORK_CODE = {"kolom": "AHSP-BEKISTING-KOLOM", "column": "AHSP-BEKISTING-KOLOM",
                 "balok": "AHSP-BEKISTING-BALOK", "beam": "AHSP-BEKISTING-BALOK",
                 "sloof": "AHSP-BEKISTING-BALOK",
                 "plat": "AHSP-BEKISTING-PLAT", "slab": "AHSP-BEKISTING-PLAT",
                 "pondasi": "AHSP-BEKISTING-PONDASI", "footing": "AHSP-BEKISTING-PONDASI",
                 "footplat": "AHSP-BEKISTING-PONDASI",
                 "dinding_geser": "AHSP-BEKISTING-KOLOM", "shearwall": "AHSP-BEKISTING-KOLOM"}

IFC_CLASS = {"kolom": "IfcColumn", "column": "IfcColumn", "balok": "IfcBeam",
             "beam": "IfcBeam", "sloof": "IfcBeam", "plat": "IfcSlab", "slab": "IfcSlab",
             "pondasi": "IfcFooting", "footing": "IfcFooting", "footplat": "IfcFooting",
             "dinding_geser": "IfcWall", "shearwall": "IfcWall"}


def run(spec_path: str, ratebook, out_dir: Optional[str] = None,
        ctx=None) -> ModuleResult:
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    meta = spec.get("meta", {})
    defaults = spec.get("defaults", {})
    conc_waste = float(defaults.get("concrete_waste_pct", 3))
    floor_area = float(spec.get("floor_area_m2", 0) or 0)

    res = ModuleResult(kind=INFO.kind, label=meta.get("name") or INFO.label,
                       spec_path=spec_path, meta=meta)
    if not spec.get("members"):
        res.errors.append("Tidak ada 'members' di spec struktur.")

    q: List[Quantity] = []
    bbs_rows: List[List] = []
    rekap_rows: List[List] = []
    tot = {"volume": 0.0, "formwork": 0.0, "rebar": 0.0}

    seen = set()
    for m in spec.get("members", []):
        mid = m.get("id", "?")
        if mid in seen:
            res.errors.append(f"ID elemen ganda: {mid}")
        seen.add(mid)
        try:
            g = member_geometry(m, defaults)
        except (KeyError, ValueError) as exc:
            res.errors.append(f"Elemen {mid}: {exc}")
            continue

        grade = str(m.get("grade", defaults.get("grade", "K-300"))).replace("-", "").upper()
        beton_code = f"AHSP-BETON-{grade}"
        fw_code = FORMWORK_CODE.get(g["type"])
        if ratebook.item(beton_code) is None:
            res.errors.append(f"Elemen {mid}: mutu '{m.get('grade')}' tidak ada di kartu harga "
                              f"(harus salah satu: K250/K300/K350).")
            continue

        q.append(Quantity(boq_item=beton_code, qty=g["volume_m3"], unit="m3",
                          discipline=INFO.kind, element_id=mid, level=m.get("level", ""),
                          source_kind="concrete", waste_pct=conc_waste,
                          note=f"{m.get('name', g['type'])} x{g['count']}"))
        if fw_code:
            q.append(Quantity(boq_item=fw_code, qty=g["formwork_m2"], unit="m2",
                              discipline=INFO.kind, element_id=mid, level=m.get("level", ""),
                              source_kind="formwork", waste_pct=3,
                              note=f"bekisting {g['type']}"))
        if g["rebar_kg"] > 0:
            q.append(Quantity(boq_item="AHSP-BESI", qty=g["rebar_kg"], unit="kg",
                              discipline=INFO.kind, element_id=mid, level=m.get("level", ""),
                              source_kind="rebar", waste_pct=0,
                              note="waste besi sudah termasuk koefisien AHSP"))

        if "footplan" in g:
            tot.setdefault("foot_plan", 0.0)
            tot.setdefault("foot_vol", 0.0)
            tot.setdefault("foot_count", 0)
            tot.setdefault("foot_depth", 0.0)
            tot["foot_plan"] += g["footplan"]
            tot["foot_vol"] += g["volume_m3"]
            tot["foot_count"] += g["count"]
            tot["foot_depth"] = max(tot["foot_depth"], g.get("depth_m", 0.0))
        if g["type"] in ("plat", "slab"):
            tot.setdefault("slab_area", 0.0)
            tot["slab_area"] += float(m.get("w", 0)) * float(m.get("d", 0)) / 1e6 * g["count"]

        tot["volume"] += g["volume_m3"]
        tot["formwork"] += g["formwork_m2"]
        tot["rebar"] += g["rebar_kg"]

        # ---- BBS ----
        for b in g["bars"]:
            bbs_rows.append([b["mark"], mid, b["dia"], b["shape"], b["n"],
                             round(b["length_each_m"], 3), round(b["total_length_m"], 2),
                             round(b["weight_kg"], 2), b["desc"], m.get("level", "")])

        # ---- rekap per elemen ----
        dims = _dims_text(m)
        rekap_rows.append([mid, m.get("name", g["type"]), g["type"], dims, g["count"],
                           round(g["volume_m3"], 3), round(g["formwork_m2"], 2),
                           round(g["rebar_kg"], 1), round(g["rebar_ratio"], 1),
                           m.get("grade", defaults.get("grade", "-"))])
        if g["rebar_ratio"] and not (60 <= g["rebar_ratio"] <= 350):
            res.warnings.append(
                f"{mid}: rasio besi {g['rebar_ratio']:.0f} kg/m3 di luar rentang wajar "
                f"60-350 kg/m3 -- periksa diameter/jumlah tulangan di spec.")
        res.warnings.extend(g["notes"])

        res.elements.append({
            "id": mid, "ifc_class": IFC_CLASS.get(g["type"], "IfcBuildingElementProxy"),
            "type": g["type"], "name": m.get("name", g["type"]),
            "level": m.get("level", ""), "room": "", "qty": round(g["volume_m3"], 3),
            "unit": "m3",
            "props": {"Grade": m.get("grade", defaults.get("grade", "-")),
                      "Count": g["count"], "Formwork_m2": round(g["formwork_m2"], 2),
                      "Rebar_kg": round(g["rebar_kg"], 1),
                      "Rebar_ratio_kg_m3": round(g["rebar_ratio"], 1)},
        })

    if floor_area > 0:
        q.append(Quantity(boq_item="AHSP-STELTING", qty=floor_area, unit="m2",
                          discipline=INFO.kind, element_id="ST-01", source_kind="prep",
                          note="steltting & pengukuran", waste_pct=0))

    res.extras["sheets"] = [
        {
            "title": "Struktur Rekap Volume",
            "note": "Rasio kg/m3 dipakai untuk cek kewajaran penulangan (lazim 100-250 kg/m3 "
                    "untuk gedung).",
            "headers": ["ID", "Nama", "Tipe", "Dimensi", "Jumlah", "Beton m3",
                        "Bekisting m2", "Besi kg", "kg/m3", "Mutu"],
            "rows": rekap_rows,
            "widths": [10, 26, 12, 30, 8, 11, 12, 11, 9, 10],
            "qty_cols": [6, 7, 8, 9],
        },
        {
            "title": "Struktur BBS Besi",
            "note": "Bar Bending Schedule: panjang potong per batang sudah termasuk "
                    "hook (sengkang) dan angkur 40d. Berat = 0,006165 x d2 kg/m.",
            "headers": ["Mark", "Elemen", "Diameter (mm)", "Bentuk", "Jumlah batang",
                        "Panjang/batang (m)", "Total panjang (m)", "Berat (kg)",
                        "Keterangan", "Lantai"],
            "rows": bbs_rows,
            "widths": [13, 9, 12, 10, 12, 15, 15, 11, 44, 8],
            "qty_cols": [6, 7, 8],
            "total_row": ["", "", "", "TOTAL", sum(int(r[4]) for r in bbs_rows), "",
                          round(sum(float(r[6]) for r in bbs_rows), 2),
                          round(sum(float(r[7]) for r in bbs_rows), 2), "", ""],
        },
    ]

    if out_dir:
        for m in spec.get("members", []):
            g = next((x for x in res.elements if x["id"] == m.get("id")), None)
            if not g:
                continue
            try:
                path = _draw_section(m, os.path.join(out_dir, "detail-struktur"),
                                     f"penulangan-{m['id']}.dxf")
                res.drawings.append(path)
            except Exception as exc:                       # noqa: BLE001
                res.warnings.append(f"Gambar detail {m.get('id')} gagal: {exc}")

    res.quantities = q
    res.provides = {
        "structure": {
            "footing_count": int(tot.get("foot_count", 0)),
            "footing_plan_area_m2": round(float(tot.get("foot_plan", 0.0)), 3),
            "footing_depth_m": round(float(tot.get("foot_depth", 0.0)), 3),
            "footing_volume_m3": round(float(tot.get("foot_vol", 0.0)), 3),
            "concrete_m3": round(tot["volume"], 3),
            "slab_area_m2": round(float(tot.get("slab_area", 0.0)), 2),
        }
    }
    res.summary = {
        "members": len(spec.get("members", [])),
        "concrete_m3": round(tot["volume"], 2),
        "formwork_m2": round(tot["formwork"], 2),
        "rebar_kg": round(tot["rebar"], 0),
        "rebar_ratio": round(tot["rebar"] / tot["volume"], 1) if tot["volume"] else 0.0,
        "bbs_rows": len(bbs_rows),
    }
    return res


def _dims_text(m: Dict) -> str:
    sec = m.get("section", {})
    if sec:
        parts = [f"{k.upper()} {float(v):g}" for k, v in sec.items()]
        dim = "/".join(parts)
        if m.get("length"):
            dim += f", L {float(m['length']):g}"
        return dim + " mm"
    if m.get("thickness"):
        return f"t {float(m['thickness']):g} mm"
    return "-"


# ------------------------------------------------------------ gambar DXF -----

def _draw_section(m: Dict, out_dir: str, filename: str) -> str:
    """Gambar detail potongan penulangan 1:10."""
    import ezdxf
    from ezdxf.enums import TextEntityAlignment

    os.makedirs(out_dir, exist_ok=True)
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    for name, color in (("STRUKTUR", 7), ("TULANGAN", 1), ("DIM", 3), ("TEKS", 5),
                        ("ARSIR", 8)):
        if name not in doc.layers:
            doc.layers.add(name, color=color)
    msp = doc.modelspace()

    typ = m["type"]
    cover = float(m.get("cover", 40))

    if typ in ("kolom", "column", "balok", "beam", "sloof"):
        b = float(m["section"]["b"])
        h = float(m["section"]["h"])
        msp.add_lwpolyline([(0, 0), (b, 0), (b, h), (0, h)], close=True,
                           dxfattribs={"layer": "STRUKTUR"})
        # sengkang
        st = m.get("stirrup")
        if st:
            sd = float(st.get("dia", 10))
            msp.add_lwpolyline([(cover, cover), (b - cover, cover),
                                (b - cover, h - cover), (cover, h - cover)], close=True,
                               dxfattribs={"layer": "TULANGAN"})
            msp.add_text(f"sengkang D{sd:g}-{float(st.get('spacing', 150)):g}",
                         height=max(12, h / 26), dxfattribs={"layer": "TEKS"}) \
               .set_placement((b, -h * 0.30), align=TextEntityAlignment.RIGHT)
        # tulangan: kolom merata di 4 sisi, balok dipisah atas/bawah
        notes = []
        if typ in ("kolom", "column"):
            main = m.get("main_rebar") or {}
            if main:
                d = float(main.get("dia", 19))
                n = int(main.get("n", 4))
                per_side = max(2, int(math.ceil(n / 2)))
                for i in range(per_side):
                    x = cover + (b - 2 * cover) * (i / (per_side - 1) if per_side > 1 else 0.5)
                    for y in (cover, h - cover):
                        msp.add_circle((x, y), d / 2, dxfattribs={"layer": "TULANGAN"})
                notes.append(f"tul. utama {n}D{d:g}")
        else:
            for key, yy, label in (("bottom_rebar", cover, "bawah"),
                                   ("top_rebar", h - cover, "atas")):
                rb = m.get(key)
                if not rb:
                    continue
                d = float(rb.get("dia", 19))
                n = int(rb.get("n", 4))
                for i in range(n):
                    x = cover + (b - 2 * cover) * (i / (n - 1) if n > 1 else 0.5)
                    msp.add_circle((x, yy), d / 2, dxfattribs={"layer": "TULANGAN"})
                notes.append(f"tul. {label} {n}D{d:g}")
        yy = -h * 0.42
        for note in notes:
            msp.add_text(note, height=max(12, h / 24), dxfattribs={"layer": "TEKS"}) \
               .set_placement((b, yy), align=TextEntityAlignment.RIGHT)
            yy -= h * 0.09
        _dims(msp, b, h)
        size = (b, h)

    elif typ in ("plat", "slab"):
        t = float(m["thickness"])
        reb = m.get("rebar", {})
        d = float(reb.get("dia", 10))
        w = min(float(m.get("w", 1000)), 2000)
        msp.add_lwpolyline([(0, 0), (w, 0), (w, t), (0, t)], close=True,
                           dxfattribs={"layer": "STRUKTUR"})
        for y in (cover + d / 2, t - cover - d / 2):
            for x in range(int(cover), int(w), 150):
                msp.add_circle((x, y), d / 2, dxfattribs={"layer": "TULANGAN"})
        msp.add_text(f"plat t={t:g} mm, D{d:g}-{float(reb.get('spacing', 150)):g}",
                     height=max(10, t / 5), dxfattribs={"layer": "TEKS"}) \
           .set_placement((w / 2, -t * 0.8), align=TextEntityAlignment.MIDDLE_CENTER)
        dim = msp.add_linear_dim(base=(0, -t * 1.4), p1=(0, 0), p2=(w, 0),
                                 dxfattribs={"layer": "DIM"})
        dim.render()
        size = (w, t)

    else:  # pondasi: tampak atas
        b = float(m["section"]["b"])
        l = float(m["section"]["l"])
        reb = m.get("rebar", {})
        d = float(reb.get("dia", 16))
        sp = float(reb.get("spacing", 150))
        msp.add_lwpolyline([(0, 0), (b, 0), (b, l), (0, l)], close=True,
                           dxfattribs={"layer": "STRUKTUR"})
        x = cover
        while x <= b - cover:
            msp.add_line((x, cover), (x, l - cover), dxfattribs={"layer": "TULANGAN"})
            x += sp
        y = cover
        while y <= l - cover:
            msp.add_line((cover, y), (b - cover, y), dxfattribs={"layer": "TULANGAN"})
            y += sp
        msp.add_text(f"mesh D{d:g}-{sp:g} (2 arah)",
                     height=max(20, b / 40), dxfattribs={"layer": "TEKS"}) \
           .set_placement((b / 2, l / 2), align=TextEntityAlignment.MIDDLE_CENTER)
        for p1, p2, base in (((0, 0), (b, 0), (0, -l * 0.12)),
                             ((0, 0), (0, l), (-b * 0.12, 0))):
            dim = msp.add_linear_dim(base=base, p1=p1, p2=p2,
                                     dxfattribs={"layer": "DIM"}, angle=0 if p1[1] == p2[1] else 90)
            dim.render()
        size = (b, l)

    title = f"{m['id']} - {m.get('name', m['type'])} - POTONGAN PENULANGAN 1:10"
    msp.add_text(title, height=max(30, max(size) / 18),
                 dxfattribs={"layer": "TEKS"}).set_placement(
        (0, size[1] * 1.12), align=TextEntityAlignment.LEFT)
    msp.add_text(f"selimut {cover:g} mm | skala gambar 1:10 | dibuat otomatis",
                 height=max(14, max(size) / 40), dxfattribs={"layer": "TEKS"}) \
       .set_placement((0, size[1] * 1.04), align=TextEntityAlignment.LEFT)

    path = os.path.join(out_dir, filename)
    doc.saveas(path)
    return path


DIM_OVR = {"dimtxt": 0, "dimasz": 0, "dimlfac": 1}


def _dims(msp, b: float, h: float):
    ovr = {"dimtxt": max(10, min(b, h) / 22), "dimasz": max(6, min(b, h) / 40),
           "dimexe": max(8, min(b, h) / 30), "dimexo": max(5, min(b, h) / 60),
           "dimgap": max(4, min(b, h) / 80), "dimlfac": 1}
    dim = msp.add_linear_dim(base=(0, -h * 0.16), p1=(0, 0), p2=(b, 0),
                             override=ovr, dxfattribs={"layer": "DIM"})
    dim.render()
    dim2 = msp.add_linear_dim(base=(-b * 0.16, 0), p1=(0, 0), p2=(0, h),
                              angle=90, override=ovr, dxfattribs={"layer": "DIM"})
    dim2.render()

"""
autogen.core.denah
------------------
Jalur "denah -> 3D" dari satu pintu masuk:

    berkas gambar (DXF / PDF / PNG / JPG / BMP / TIF / DWG)
        └─ ingest (vektor atau raster)  -> dinding, ruang, dugaan bukaan
             └─ draft spec (WAJIB diperiksa manusia)
                  ├─ model 3D  (.rb SketchUp, .dae, .obj, pratinjau SVG)
                  └─ proyek RAB (manifest -> modul interior/struktur/...)

Prinsip yang dipegang (sama dengan ingest fase 1): mesin hanya membuat **draft**.
Nama ruang, ketebalan dinding, pintu/jendela, dan finishing tetap harus
diverifikasi orang. Yang dibuat otomatis adalah geometri, bukan keputusan desain.

Batas format:
  * `.dxf`  — paling akurat (geometri vektor). DWG **harus** dikonversi dulu,
              kecuali ODA File Converter terpasang di mesin ini.
  * `.pdf`  — vektor PDF diukur lewat skala plot (1:100 default) / mm-per-pt.
  * raster  — akurasi luas biasanya 3-6% lebih kecil; skala wajib dikalibrasi
              (mm/px atau "panjang dinding yang diketahui").
"""

from __future__ import annotations

import base64
import json
import math
import os
import re
import shutil
import time
from typing import Dict, List, Optional, Tuple

from . import scene3d

SUPPORTED = (".dxf", ".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".dwg")
VECTOR = (".dxf",)
RASTER = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")

# kandidat skala satuan gambar: m, cm, mm, inci, atau salah ketik
UNIT_CANDIDATES = (1.0, 1000.0, 100.0, 10.0, 0.001, 0.01, 0.1, 25.4, 2.54)

ODA_CANDIDATES = (
    "/usr/bin/ODAFileConverter",
    "/opt/ODAFileConverter/ODAFileConverter",
    "/Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter",
    "C:/Program Files/ODA/ODAFileConverter/ODAFileConverter.exe",
)


class DenahError(Exception):
    """Kesalahan yang pesannya layak ditampilkan ke pengguna."""


# ------------------------------------------------------------------ util -----
def _clean(obj):
    """Ubah numpy/None campuran menjadi tipe JSON murni."""
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, (str, bool)) or obj is None:
        return obj
    try:
        f = float(obj)
    except (TypeError, ValueError):
        return str(obj)
    return int(f) if f.is_integer() else f


def read_declared_dimensions(dxf_path: str) -> List[float]:
    """Ambil angka dari entitas DIMENSION/TEXT di DXF (keterangan ukuran)."""
    try:
        import ezdxf
        doc = ezdxf.readfile(dxf_path)
    except Exception:                                          # noqa: BLE001
        return []
    vals: List[float] = []
    msp = doc.modelspace()
    for dim in msp.query("DIMENSION"):
        # hanya teks eksplisit: get_measurement() = geometri, tak berguna untuk satuan
        txt = str(dim.dxf.get("text", "") or "").strip()
        if txt and txt != "<>":
            num = _first_number(txt)
            if num and 100 <= num <= 200000:
                vals.append(num)
        try:                       # dimlfac: teks tampil = ukur × dimlfac
            lfac = float(dim.dxf.get("dimlfac", 1) or 1)
            m = dim.get_measurement()
            if lfac != 1 and isinstance(m, (int, float)) and m > 0:
                vals.append(float(m) * lfac)
        except Exception:                                      # noqa: BLE001
            pass
    import re
    pola = re.compile(r"^\s*(\d{2,6}(?:[.,]\d{1,3})?)\s*(mm|cm|m)?\s*$", re.I)
    for e in msp.query("TEXT MTEXT"):
        raw = str(getattr(e.dxf, "text", None) or getattr(e, "text", "")).strip()
        m = pola.match(raw)
        if not m:
            continue
        try:
            num = float(m.group(1).replace(".", "").replace(",", "."))
        except ValueError:
            continue
        unit = (m.group(2) or "mm").lower()
        if unit == "cm":
            num *= 10
        elif unit == "m":
            num *= 1000
        if 100 <= num <= 200000:
            vals.append(num)
    return vals


def _first_number(text: str) -> Optional[float]:
    import re
    m = re.search(r"(\d{2,6}(?:[.,]\d{1,2})?)", text.replace(" ", ""))
    if not m:
        return None
    try:
        return float(m.group(1).replace(".", "").replace(",", "."))
    except ValueError:
        return None


def detect_unit_scale(walls: List[Dict], declared: List[float],
                      tol: float = 0.02) -> Tuple[float, Dict]:
    """Tebak satuan gambar dengan mencocokkan teks ukuran ke panjang dinding.

    Contoh: gambar digambar dalam meter (dinding 8,0) tetapi diberi keterangan
    "8000" — faktor 1000 akan terpilih. Hanya dipakai bila ≥2 ukuran cocok.
    """
    lens = []
    for w in walls:
        a, b = w["a"], w["b"]
        L = math.hypot(float(b[0]) - float(a[0]), float(b[1]) - float(a[1]))
        if L > 0:
            lens.append(L)
    if not lens or not declared:
        return 1.0, {"declared": len(declared), "matches": 0, "factor": 1.0,
                     "note": "tidak ada teks ukuran eksplisit; satuan mengikuti geometri (mm)"}
    best = (1.0, 0)
    for f in UNIT_CANDIDATES:          # f = pengali geometri -> mm
        hits = 0
        for d in declared:
            if any(abs(L * f - d) <= tol * max(L * f, d) for L in lens):
                hits += 1
        if hits > best[1] or (hits == best[1] and abs(f - 1.0) < abs(best[0] - 1.0)):
            best = (f, hits)
    factor, hits = best
    need = max(2, int(0.3 * len(declared)))
    info = {"declared": len(declared), "matches": hits, "factor": factor}
    if hits >= need and factor != 1.0:
        info["note"] = (f"satuan gambar dikalibrasi dari {hits} keterangan ukuran "
                        f"(faktor {factor:g})")
    elif hits >= need:
        info["note"] = f"satuan gambar cocok dengan {hits} keterangan ukuran (mm)"
    else:
        info["note"] = (f"{hits} dari {len(declared)} teks ukuran cocok; "
                        f"satuan dianggap mm — periksa skala manual")
        info["factor"] = 1.0
    return info["factor"], info


def _scale_result(res: Dict, factor: float) -> Dict:
    """Perbesar/perkecil geometri hasil ingest sesuai satuan gambar."""
    if abs(factor - 1.0) < 1e-9:
        return res
    for w in res["walls"]:
        w["a"] = [v * factor for v in w["a"]]
        w["b"] = [v * factor for v in w["b"]]
        w["thickness"] = float(w.get("thickness", 100)) * factor
        if w.get("_gaps"):
            w["_gaps"] = [[g[0] * factor, g[1] * factor] for g in w["_gaps"]]
    for r in res["rooms"]:
        r["polygon"] = [[float(p[0]) * factor, float(p[1]) * factor] for p in r["polygon"]]
        r["centroid"] = [float(c) * factor for c in r.get("centroid", [0, 0])]
        r["area_m2"] = float(r.get("area_m2", 0.0)) * factor * factor
    return res


# ------------------------------------------------- label bukaan di gambar ---
OP_WINDOW_RE = r"(OPW|JENDELA|WINDOW|W-\d)"
OP_DOOR_RE = r"(OPD|PINTU|DOOR|D-\d|BUKAAN)"


def read_opening_labels(dxf_path: str) -> List[Dict]:
    """Baca label pintu/jendela dari teks gambar (OPD-01, OPW-03, 'JENDELA', …)."""
    try:
        import ezdxf
        doc = ezdxf.readfile(dxf_path)
    except Exception:                                           # noqa: BLE001
        return []
    out: List[Dict] = []
    for e in doc.modelspace().query("TEXT MTEXT"):
        raw = str(getattr(e.dxf, "text", None) or getattr(e, "text", "")).strip()
        up = raw.upper()
        if re.search(OP_WINDOW_RE, up):
            kind = "window"
        elif re.search(OP_DOOR_RE, up):
            kind = "door"
        else:
            continue
        try:
            x, y = float(e.dxf.insert[0]), float(e.dxf.insert[1])
        except Exception:                                        # noqa: BLE001
            continue
        out.append({"label": raw, "kind": kind, "at": [x, y]})
    return out


def add_label_openings(draft: Dict, dxf_path: str, *, tol_mm: float = 600.0) -> int:
    """Tambahkan bukaan yang hanya ditandai label teks pada gambar.

    Celah dinding hanya menangkap pintu; jendela biasanya digambar sebagai
    simbol + label. Label diproyeksikan ke dinding terdekat (≤ 600 mm) dan
    dipakai sebagai pintu/jendela dengan ukuran standar yang bisa diedit.
    """
    labels = read_opening_labels(dxf_path)
    if not labels:
        return 0
    walls = draft.get("walls") or []
    ops = draft.setdefault("openings", [])
    default = {"door": {"width": 900.0, "height": 2100.0, "sill": 0.0,
                        "boq_item": "AHSP-DR-PNL", "type": "daun_pintu_engineered"},
               "window": {"width": 1200.0, "height": 1200.0, "sill": 900.0,
                          "boq_item": "AHSP-WN-ALU", "type": "jendela_aluminium"}}
    added = 0
    for lab in labels:
        px, py = float(lab["at"][0]), float(lab["at"][1])
        best = None
        for w in walls:
            ax, ay = float(w["a"][0]), float(w["a"][1])
            bx, by = float(w["b"][0]), float(w["b"][1])
            dx, dy = bx - ax, by - ay
            L2 = dx * dx + dy * dy
            if L2 <= 0:
                continue
            t = ((px - ax) * dx + (py - ay) * dy) / L2
            t = min(max(t, 0.0), 1.0)
            qx, qy = ax + t * dx, ay + t * dy
            dist = math.hypot(px - qx, py - qy)
            if dist > tol_mm:
                continue
            L = math.sqrt(L2)
            if best is None or dist < best[0] or (abs(dist - best[0]) < 1 and L > best[1]):
                best = (dist, L, w, t)
        if best is None:
            continue
        _, L, wall, t = best
        spec_def = default[lab["kind"]]
        width = min(spec_def["width"], max(L - 200.0, 300.0))
        offset = max(0.0, min(t * L - width / 2.0, L - width))
        # sudah ada bukaan (hasil celah dinding) di posisi yang sama?
        dekat = any(o.get("wall") == wall["id"]
                    and abs(float(o.get("offset", 0)) - offset) < width
                    for o in ops)
        if dekat:
            continue
        ops.append({"id": f"{'OPW' if lab['kind'] == 'window' else 'OPD'}-L{added + 1:02d}",
                    "level": wall.get("level", "L1"), "wall": wall["id"], "room": None,
                    "kind": lab["kind"], "type": spec_def["type"],
                    "offset": round(offset, 1), "width": round(width, 1),
                    "height": spec_def["height"], "sill": spec_def["sill"],
                    "boq_item": spec_def["boq_item"], "_auto": True,
                    "label": lab["label"],
                    "_note": f"Dari label '{lab['label']}' di gambar — verifikasi ukuran"})
        added += 1
    return added


def ext_of(path: str):
    return os.path.splitext(path)[1].lower()


def dwg_converter() -> Optional[str]:
    env = os.environ.get("ODA_FILE_CONVERTER")
    if env and os.path.exists(env):
        return env
    for c in ODA_CANDIDATES:
        if os.path.exists(c):
            return c
    return None


# ------------------------------------------------------------------ ingest ---
def ingest_drawing(path: str, *, mm_per_px: Optional[float] = None,
                   known_len: Optional[Tuple[float, float]] = None,
                   plot_scale: float = 100.0, page_no: int = 0,
                   min_len_mm: float = 500.0,
                   preview_path: Optional[str] = None,
                   project_name: str = "Denah dari klien") -> Dict:
    """Baca gambar denah -> draft spec + laporan keyakinan."""
    ext = ext_of(path)
    if ext not in SUPPORTED:
        raise DenahError(f"Format '{ext or '?'}' tidak didukung. Yang bisa: "
                         f"{', '.join(SUPPORTED)}.")
    if not os.path.exists(path):
        raise DenahError(f"Berkas tidak ditemukan: {path}")

    from .. import ingest_common as IC
    kind = ""
    unit_info = None
    dxf_for_labels = None          # berkas DXF sumber label bukaan (DWG -> konversi)
    if ext in VECTOR:
        from .. import ingest_dxf as mod
        res = mod.ingest(path, preview_path=preview_path, min_len_mm=min_len_mm)
        kind = "vektor DXF"
        declared = read_declared_dimensions(path)
        factor, unit_info = detect_unit_scale(res["walls"], declared)
        if abs(factor - 1.0) > 1e-9:
            res = _scale_result(res, factor)
            kind += f" · satuan ×{factor:g}"
    elif ext == ".dwg":
        conv = dwg_converter()
        if not conv:
            raise DenahError(
                "Berkas DWG tidak bisa dibaca langsung: format DWG adalah format "
                "biner tertutup dan butuh konverter ODA (gratis). Dua pilihan: "
                "(1) buka di AutoCAD/ZWCAD/DraftSight lalu Save As → DXF, atau "
                "(2) pasang ODA File Converter di mesin server lalu ulangi. "
                "Setelah jadi DXF, unggah lagi — hasilnya jauh lebih akurat.")
        dxf_path = _convert_dwg(conv, path, os.path.dirname(preview_path or path))
        dxf_for_labels = dxf_path
        from .. import ingest_dxf as mod
        res = mod.ingest(dxf_path, preview_path=preview_path, min_len_mm=min_len_mm)
        declared = read_declared_dimensions(dxf_path)
        factor, unit_info = detect_unit_scale(res["walls"], declared)
        if abs(factor - 1.0) > 1e-9:
            res = _scale_result(res, factor)
        kind = "vektor DWG (via ODA)"
    elif ext == ".pdf":
        from .. import ingest_pdf as mod
        res = mod.ingest(path, plot_scale=plot_scale, scale=None, page_no=page_no,
                         preview_path=preview_path, min_len_mm=400.0)
        kind = f"vektor PDF (skala plot 1:{plot_scale:g})"
    else:
        from .. import ingest_raster as mod
        res = mod.ingest(path, scale=mm_per_px, known_len=known_len,
                         preview_path=preview_path, min_len_mm=min_len_mm)
        kind = "raster (kalibrasi " + ("mm/px" if mm_per_px else "manual") + ")"

    conf = IC.confidence(res["report"], res["rooms"])
    draft = IC.build_draft_spec(
        res["walls"], res["rooms"], source=os.path.basename(path),
        scale_mm_per_px=res["scale"], project_name=project_name,
        report={**res["report"], "confidence": conf})
    n_lab = 0
    if ext in VECTOR or dxf_for_labels:
        n_lab = add_label_openings(draft, dxf_for_labels or path)
        if n_lab:
            conf["notes"] = list(conf.get("notes", [])) + [
                f"{n_lab} pintu/jendela diambil dari label teks gambar "
                f"(ukuran standar, silakan sunting)"]
    if unit_info:
        draft["meta"]["unit_check"] = unit_info
        if unit_info.get("factor", 1.0) != 1.0:
            conf["notes"] = list(conf.get("notes", [])) + [unit_info["note"]]
    if ext not in VECTOR and ext != ".pdf":
        draft["meta"]["scale_mm_per_px"] = res.get("scale")
    else:
        draft["meta"].pop("scale_mm_per_px", None)
    draft["meta"]["ingest_mode"] = kind
    draft["meta"]["confidence"] = conf
    draft["meta"]["source_file"] = os.path.basename(path)
    return _clean({"draft": draft, "confidence": conf, "report": res["report"],
                   "walls": res["walls"], "rooms": res["rooms"],
                   "mode": kind, "scale_mm_per_px": res["scale"]})


def _convert_dwg(converter: str, path: str, work_dir: str) -> str:
    """Konversi DWG -> DXF memakai ODA File Converter (kalau terpasang)."""
    import subprocess
    import tempfile
    src_dir = tempfile.mkdtemp(prefix="dwg_in_")
    out_dir = tempfile.mkdtemp(prefix="dwg_out_")
    base = os.path.splitext(os.path.basename(path))[0]
    shutil.copy(path, os.path.join(src_dir, os.path.basename(path)))
    cmd = [converter, src_dir, out_dir, "ACAD2013", "DXF", "0", "1",
           os.path.basename(path)]
    try:
        subprocess.run(cmd, check=True, timeout=180, capture_output=True)
    except Exception as exc:                                   # noqa: BLE001
        raise DenahError(f"Konversi DWG gagal dijalankan: {exc}. "
                         f"Coba simpan ulang sebagai DXF dari CAD.") from exc
    out = os.path.join(out_dir, base + ".dxf")
    if not os.path.exists(out):
        raise DenahError("Konverter DWG tidak menghasilkan berkas DXF. "
                         "Simpan manual sebagai DXF lalu unggah lagi.")
    return out


# ------------------------------------------------------------------ edits ----
ROOM_FUNCTIONS = ("bedroom", "living", "kitchen", "bathroom", "laundry", "office",
                  "service", "corridor", "dining", "storage")


def apply_edits(draft: Dict, edits: Optional[Dict] = None) -> Dict:
    """Terapkan verifikasi manusia: nama/fungsi ruang, tinggi dinding & plafon."""
    edits = edits or {}
    out = json.loads(json.dumps(draft))          # salin dalam
    wh = edits.get("wall_height_mm")
    ceiling_mm = edits.get("ceiling_mm")
    thick = edits.get("wall_thickness_mm")
    for lv in out.get("levels", []):
        if wh:
            lv["wall_height"] = float(wh)
    for w in out.get("walls", []):
        if wh:
            w["height"] = float(wh)
        if thick:
            w["thickness"] = float(thick)
    names = edits.get("room_names") or {}
    funcs = edits.get("room_functions") or {}
    for r in out.get("rooms", []):
        if r["id"] in names and str(names[r["id"]]).strip():
            r["name"] = str(names[r["id"]]).strip()
        if r["id"] in funcs and str(funcs[r["id"]]) in ROOM_FUNCTIONS:
            r["function"] = str(funcs[r["id"]])
        if ceiling_mm:
            r.setdefault("ceiling", {})
            r["ceiling"]["height"] = float(ceiling_mm)
    verified = int(edits.get("verified_count", 0) or 0)
    out.setdefault("meta", {})
    out["meta"]["verified"] = bool(edits.get("human_verified"))
    if verified:
        out["meta"]["verified_rooms"] = verified
    return out


# ------------------------------------------------------------------ 3D -------
# ---------------------------------------------------------------- furnitur --
# Massa furnitur standar (mm) — hanya untuk memberi skala ruang di SketchUp,
# BUKAN hasil bacaan gambar. Tidak dipakai menghitung RAB.
FURN_LIB: Dict[str, List[Dict]] = {
    "bedroom": [
        {"type": "bed", "name": "Tempat Tidur 160x200", "dims": [1600, 2000, 450],
         "side": "bottom", "margin": 150},
        {"type": "wardrobe", "name": "Lemari Pakaian 1200", "dims": [1200, 600, 2000],
         "side": "left", "margin": 100},
        {"type": "nightstand", "name": "Meja Samping", "dims": [450, 400, 500],
         "side": "top", "margin": 120},
    ],
    "living": [
        {"type": "sofa", "name": "Sofa 3 Dudukan", "dims": [2100, 900, 850],
         "side": "bottom", "margin": 120},
        {"type": "coffee_table", "name": "Meja Tamu", "dims": [1000, 550, 400],
         "side": "bottom", "margin": 1300},
        {"type": "tv_cabinet", "name": "Kabinet TV", "dims": [1600, 450, 450],
         "side": "top", "margin": 120},
    ],
    "kitchen": [
        {"type": "counter", "name": "Meja Dapur + Sink", "dims": [3000, 600, 900],
         "side": "bottom", "margin": 80},
        {"type": "dining_table", "name": "Meja Makan 4 Kursi", "dims": [1600, 900, 750],
         "side": "top", "margin": 900},
    ],
    "bathroom": [
        {"type": "wc", "name": "Kloset Duduk", "dims": [450, 700, 800],
         "side": "bottom", "margin": 120},
        {"type": "shower", "name": "Area Shower 90x90", "dims": [900, 900, 60],
         "side": "top", "margin": 150},
        {"type": "basin", "name": "Wastafel", "dims": [600, 450, 850],
         "side": "left", "margin": 150},
    ],
    "service": [
        {"type": "washer", "name": "Mesin Cuci", "dims": [650, 650, 900],
         "side": "left", "margin": 150},
        {"type": "storage", "name": "Rak Simpan", "dims": [900, 450, 1800],
         "side": "top", "margin": 150},
    ],
    "terrace": [
        {"type": "bench", "name": "Bangku Teras", "dims": [1500, 450, 450],
         "side": "bottom", "margin": 200},
    ],
}


def _bbox(poly) -> Tuple[float, float, float, float]:
    xs = [float(p[0]) for p in poly]
    ys = [float(p[1]) for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def auto_furniture(rooms: List[Dict]) -> List[Dict]:
    """Tata furnitur standar di dalam tiap ruang sesuai fungsinya.

    Hanya potongan yang muat (dengan jarak ke dinding) yang dipasang. Ini
    penyekala ruang untuk model 3D — bukan furnitur yang dibaca dari gambar.
    """
    out: List[Dict] = []
    for i, room in enumerate(rooms or [], start=1):
        fn = (room.get("function") or "").lower()
        items = FURN_LIB.get(fn) or []
        poly = room.get("polygon") or []
        if not items or len(poly) < 3:
            continue
        x0, y0, x1, y1 = _bbox(poly)
        w_room, d_room = x1 - x0, y1 - y0
        for j, it in enumerate(items, start=1):
            w, d, h = it["dims"]
            m = it.get("margin", 120)
            side = it.get("side", "bottom")
            if side in ("bottom", "top"):
                if w + 2 * m > w_room or d + 2 * m > d_room:
                    continue
                cy = y0 + m + d / 2 if side == "bottom" else y1 - m - d / 2
                pos, rot = [round((x0 + x1) / 2, 1), round(cy, 1)], 0
            else:
                if d + 2 * m > w_room or w + 2 * m > d_room:
                    continue
                cx = x0 + m + d / 2 if side == "left" else x1 - m - d / 2
                pos, rot = [round(cx, 1), round((y0 + y1) / 2, 1)], 90
            out.append({"id": f"FUR-{room.get('code', i)}-{j}",
                        "room": room.get("code", f"R{i}"), "type": it["type"],
                        "name": it["name"], "dims": list(it["dims"]),
                        "position": pos, "rotation": rot,
                        "placement": "auto", "ifc_class": "IfcFurniture"})
    return out


def to_3d(draft: Dict, out_dir: str, base: str = "denah-3d",
          opts: Optional[Dict] = None) -> Dict:
    """Buat model 3D (rb/dae/obj/svg) dari draft spec yang sudah diverifikasi."""
    if not draft.get("walls"):
        raise DenahError("Draft belum punya dinding — tidak ada yang bisa dibangun. "
                         "Periksa berkas/gambar, atau gambar ulang dinding dengan "
                         "garis tertutup.")
    t0 = time.time()
    opts = dict(opts or {})
    draft = json.loads(json.dumps(draft))
    furn_auto = []
    if opts.get("furniture") and not draft.get("furniture"):
        furn_auto = auto_furniture(draft.get("rooms") or [])
        draft["furniture"] = furn_auto
    res = scene3d.export_all(draft, out_dir, base=base, opts=opts,
                             meta=draft.get("meta", {}))
    files = {k: v for k, v in res["files"].items()}
    svg_b64 = ""
    try:
        with open(files["svg"], "rb") as fh:
            svg_b64 = fh.read().decode("utf-8")
    except OSError:
        svg_b64 = ""
    return {
        "stats": res["stats"],
        "warnings": res["warnings"],
        "levels": res["levels"],
        "files": files,
        "svg": svg_b64,
        "furniture_auto": len(furn_auto),
        "elapsed_s": round(time.time() - t0, 2),
        "opts": {**scene3d.DEFAULT_OPTS, **(opts or {})},
    }


def preview_data_uri(path: Optional[str]) -> str:
    if not path or not os.path.exists(path):
        return ""
    ext = ext_of(path).lstrip(".") or "png"
    mime = "image/png" if ext == "png" else f"image/{'jpeg' if ext == 'jpg' else ext}"
    with open(path, "rb") as fh:
        return f"data:{mime};base64," + base64.b64encode(fh.read()).decode("ascii")


# ------------------------------------------------------------------ project --
DEFAULT_MODULES = [{"kind": "interior", "spec": "spec/draft-<slug>.json"},
                   {"kind": "struktur", "spec": None}]


def make_project(draft: Dict, projects_dir: str, *, slug: str, name: str,
                 client: str = "-", location: str = "-",
                 modules: Optional[List[str]] = None,
                 repo_root: Optional[str] = None) -> Dict:
    """Simpan draft sebagai proyek nyata supaya bisa langsung dihitung RAB-nya."""
    slug = "".join(ch if (ch.isalnum() or ch in "-_") else "-" for ch in slug.lower())
    slug = slug.strip("-") or f"denah-{int(time.time())}"
    pdir = os.path.join(projects_dir, slug)
    os.makedirs(pdir, exist_ok=True)
    spec_rel = f"spec/projects/{slug}.json"
    spec_abs = os.path.join(repo_root or os.path.dirname(projects_dir), spec_rel)
    os.makedirs(os.path.dirname(spec_abs), exist_ok=True)
    draft = json.loads(json.dumps(draft))
    draft.setdefault("meta", {})
    draft["meta"]["id"] = slug.upper()
    draft["meta"]["name"] = name
    draft["meta"]["client"] = client
    draft["meta"]["location"] = location
    draft["meta"]["note"] = ("Draft dari gambar denah — sudah diverifikasi manusia."
                             if draft["meta"].get("verified")
                             else "Draft dari gambar denah, BELUM diverifikasi penuh.")
    # kartu harga ditulis RELATIF terhadap root repo supaya spec portabel
    # antar-mesin (manifest lama ber-path absolut dirusak saat dipindah).
    root = repo_root or os.path.dirname(projects_dir)
    rate = draft["meta"].get("rate_file") or "spec/rates/ahsp-interior.json"
    if os.path.isabs(rate):
        try:
            rate = os.path.relpath(rate, root)
        except ValueError:
            rate = "spec/rates/ahsp-interior.json"
    draft["meta"]["rate_file"] = rate.replace(os.sep, "/")
    with open(spec_abs, "w", encoding="utf-8") as fh:
        json.dump(_clean(draft), fh, ensure_ascii=False, indent=2)

    kinds = modules or ["interior"]
    root = repo_root or os.path.dirname(projects_dir)
    # ---- spec pendamping: struktur, elektrikal, plumbing (diturunkan dari denah)
    extra_specs: Dict[str, str] = {}
    for kind in kinds:
        if kind in ("interior", "struktur", "eksterior", "sipil", "grc", "jalan",
                    "jembatan", "piping"):
            if kind == "interior":
                continue
        if kind == "struktur":
            from . import struktur3d
            spec = struktur3d.default_struktur_spec(draft)
            spec["meta"]["rate_file"] = "spec/rates/ahsp-struktur.json"
            rel = f"spec/projects/{slug}-struktur.json"
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(spec, fh, ensure_ascii=False, indent=2)
            extra_specs[kind] = rel
        elif kind in ("elektrikal", "plumbing"):
            src = os.path.join(root, "spec/examples", f"{kind}-project.json")
            if not os.path.isfile(src):
                continue
            with open(src, encoding="utf-8") as fh:
                spec = json.load(fh)
            spec.setdefault("meta", {})
            spec["meta"].update({"id": f"{slug.upper()}-{kind.upper()}", "name": f"{name} — {kind}",
                                 "client": client, "location": location,
                                 "rate_file": f"spec/rates/ahsp-{kind}.json",
                                 "note": "Dibuat otomatis dari denah proyek ini."})
            rel = f"spec/projects/{slug}-{kind}.json"
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(spec, fh, ensure_ascii=False, indent=2)
            extra_specs[kind] = rel

    rate_list = []
    for k in kinds:
        cand = os.path.join(root, "spec/rates", f"ahsp-{k}.json")
        if os.path.isfile(cand):
            rate_list.append(f"spec/rates/ahsp-{k}.json")
    manifest = {
        "id": f"PRJ-{int(time.time())}",
        "rate_files": rate_list,
        "name": name, "client": client, "location": location,
        "notes": f"Dibuat otomatis dari denah ({draft['meta'].get('source_file', '-')}).",
        "cost_policy": {"overhead_pct": 8, "contingency_pct": 5, "ppn_pct": 11,
                        "rounding": 1000},
        "modules": [{"kind": k, "spec": spec_rel if k == "interior"
                     else extra_specs.get(k, spec_rel)} for k in kinds],
    }
    with open(os.path.join(pdir, "project.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
    return {"slug": slug, "manifest": os.path.join(pdir, "project.json"),
            "spec": spec_abs, "spec_rel": spec_rel, "modules": kinds}

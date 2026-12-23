"""
autogen.core.model3d
--------------------
Menyusun **satu model 3D lengkap** untuk viewer interaktif dan ekspor SketchUp:

    arsitektur (dinding, lantai, pintu, jendela, furnitur, atap)
  + struktur    (footplat/pondasi, sloof, kolom, ring balok)
  + pembesian   (tulangan utama & sengkang, sebagai garis batang)
  + MEP         (elektrikal: panel/lampu/saklar/stop kontak + konduit;
                 plumbing: tandon, pipa air bersih, alat saniter, limbah, septic;
                 piping: line proses + support + valve untuk proyek industri)
  + manusia     (figur skala 1,7 m untuk membandingkan proporsi)

Dipakai oleh:
  * `GET/POST /api/3d/model`  -> JSON untuk viewer canvas (orbit 360°, zoom, kamera)
  * `model3d.export(...)`     -> `.rb` SketchUp (semua layer), `.dae`, `.obj`, `.svg`

Semua angka **milimeter**, Z ke atas, lantai z = 0.
"""

from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Optional, Sequence, Tuple

from . import mep3d, scene3d, struktur3d

MM = 0.001


# ------------------------------------------------------------------ warna ----
C_GROUND = (46, 58, 74)


def _humans(spec: Dict) -> List[Dict]:
    """Figur manusia di ruang utama + di luar bangunan (pembanding skala)."""
    rooms = [r for r in (spec.get("rooms") or []) if len(r.get("polygon") or []) >= 3]
    out: List[Dict] = []
    pref = [("living", "Orang di ruang tamu"), ("family", ""), ("kitchen", ""),
            ("bedroom", ""), ("bathroom", "")]
    used = set()
    for fn, label in pref:
        for i, r in enumerate(rooms):
            if i in used or str(r.get("function") or "") != fn:
                continue
            poly = r["polygon"]
            xs = [float(p[0]) for p in poly]
            ys = [float(p[1]) for p in poly]
            out.append({"x": (min(xs) + max(xs)) / 2, "y": (min(ys) + max(ys)) / 2,
                        "rot": 30.0, "label": label or f"Orang — {r.get('name', fn)}"})
            used.add(i)
            break
        if len(out) >= 2:
            break
    # satu orang di luar, di depan bangunan
    if rooms:
        xs = [float(p[0]) for r in rooms for p in r["polygon"]]
        ys = [float(p[1]) for r in rooms for p in r["polygon"]]
        out.append({"x": (min(xs) + max(xs)) / 2 - 1200, "y": min(ys) - 1800,
                    "rot": -20.0, "label": "Orang di luar (1,7 m)"})
    return out


def _cameras(bounds: Tuple[Sequence[float], Sequence[float]],
             rooms: Optional[List[Dict]] = None) -> List[Dict]:
    lo, hi = bounds
    cx, cy, cz = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2
    span = max(hi[0] - lo[0], hi[1] - lo[1], 1000.0)
    d = span * 0.95
    # Mata manusia: berdiri di sudut ruang utama (ruang tamu / terbesar),
    # memandang menyilang ruangan — bukan menempel dinding bangunan.
    eye_m, tgt_m = [cx, lo[1] + span * 0.06, 1600], [cx, lo[1] + span * 0.75, 1450]
    cands = [r for r in (rooms or []) if len(r.get("polygon") or []) >= 3]
    pick = None
    for fn in ("living", "family", "dining"):
        pick = next((r for r in cands if str(r.get("function") or "") == fn), None)
        if pick:
            break
    if pick is None and cands:
        pick = max(cands, key=lambda r: (max(p[0] for p in r["polygon"]) - min(p[0] for p in r["polygon"]))
                   * (max(p[1] for p in r["polygon"]) - min(p[1] for p in r["polygon"])))
    if pick:
        xs = [float(p[0]) for p in pick["polygon"]]; ys = [float(p[1]) for p in pick["polygon"]]
        rx0, rx1, ry0, ry1 = min(xs), max(xs), min(ys), max(ys)
        m = 650.0  # jauh dari dinding agar tidak clipping
        eye_m = [rx0 + min(m, (rx1 - rx0) * 0.22), ry0 + min(m, (ry1 - ry0) * 0.22), 1600]
        tgt_m = [rx1 - min(m, (rx1 - rx0) * 0.22), ry1 - min(m, (ry1 - ry0) * 0.22), 1350]
    return [
        {"name": "Isometrik", "eye": [cx + d, cy - d, cz + d * 0.75],
         "target": [cx, cy, cz * 0.75], "fov": 45},
        {"name": "Atas (denah)", "eye": [cx, cy + 1, cz + span * 2.2],
         "target": [cx, cy, cz], "fov": 45},
        {"name": "Depan", "eye": [cx, cy - span * 1.9, cz + span * 0.25],
         "target": [cx, cy, cz], "fov": 45},
        {"name": "Samping", "eye": [cx + span * 1.9, cy, cz + span * 0.25],
         "target": [cx, cy, cz], "fov": 45},
        {"name": "Mata manusia (1,6 m)", "eye": eye_m,
         "target": tgt_m, "fov": 68},
        {"name": "Struktur & pondasi", "eye": [cx + d * 0.95, cy - d * 0.95, max(cz * 0.35, 2200)],
         "target": [cx, cy, -650], "fov": 45},
    ]


# ================================================================= bangun ====
def build_model(spec: Dict, *, struktur_spec: Optional[Dict] = None,
                piping_spec: Optional[Dict] = None,
                opts: Optional[Dict] = None,
                cyc: bool = True) -> Dict:
    """Susun model lengkap (arsitektur + struktur + MEP) dari satu spec denah."""
    opts = dict(opts or {})
    arch_opts = {
        "furniture": opts.get("furniture", True),
        "roof": opts.get("roof", False),
        "ceiling": opts.get("ceiling", False),
        "labels": opts.get("labels", True),
        "door_leaf": opts.get("door_leaf", True),
        "window_glass": opts.get("window_glass", True),
        "wall_skin": opts.get("wall_skin", False),
    }
    if arch_opts["furniture"] and not spec.get("furniture"):
        from .denah import auto_furniture
        spec = json.loads(json.dumps(spec))
        spec["furniture"] = auto_furniture(spec.get("rooms") or [])
    scene = scene3d.build_scene(spec, arch_opts)
    arr_lo, arr_hi = scene.bounds()          # batas bangunan saja (tanpa halaman MEP)
    layers_meta: List[Dict] = []

    def _add_solids(items: List[Dict], group: str) -> None:
        for it in items:
            faces = [[tuple(float(c) for c in p) for p in f] for f in it.get("faces") or []]
            if not faces:
                continue
            s = scene3d.Solid(it["kind"], it.get("name") or it.get("id", it["kind"]),
                              it.get("ifc") or "IfcBuildingElementProxy",
                              tuple(it.get("color") or (180, 180, 180)), faces,
                              meta={"group": group, **(it.get("meta") or {}), "id": it.get("id")})
            scene.add(s)

    stats: Dict[str, int] = {}
    want_struct = opts.get("structure", True)
    want_mep = opts.get("mep", True)
    want_rebar = opts.get("rebar", True)
    ceil_mm = 2800.0
    for lv in spec.get("levels") or []:
        pass
    for r in spec.get("rooms") or []:
        ce = (r.get("ceiling") or {}).get("height")
        if ce:
            ceil_mm = float(ce)
            break

    if want_struct:
        st = struktur3d.build_structure(spec, struktur_spec,
                                        rebar=want_rebar)
        _add_solids(st["solids"], "structure")
        for ln in st["lines"]:
            scene.lines.append({"kind": "rebar", "sub": ln.get("sub", ""),
                                "color": list(struktur3d.C_REBAR_MAIN if ln.get("sub", "").endswith("main")
                                              else struktur3d.C_REBAR_STIRRUP),
                                "width_mm": ln.get("dia", 10), "pts": ln["pts"]})
        stats["structure"] = len(st["solids"])
        stats["rebar_lines"] = len(st["lines"])
        stats["footing"] = st["counts"]["footing"]
        stats["column"] = st["counts"]["column"]
        stats["sloof"] = st["counts"]["sloof"]
        stats["beam"] = st["counts"]["beam"]
        struktur_counts = st["counts"]
        struktur_notes = st["notes"]
    else:
        struktur_counts, struktur_notes = {}, []

    if want_mep:
        mep = mep3d.build_mep(spec.get("rooms") or [], ceiling_mm=ceil_mm,
                              piping_spec=piping_spec,
                              layers={"electrical": opts.get("electrical", True),
                                      "plumbing": opts.get("plumbing", True),
                                      "piping": opts.get("piping", True)})
        _add_solids(mep["solids"], "mep")
        for ln in mep["lines"]:
            scene.lines.append({"kind": ln["kind"], "sub": ln.get("sub", ""),
                                "color": list(ln.get("color") or (120, 120, 120)),
                                "width_mm": ln.get("width_mm", 20),
                                "pts": ln["pts"], "label": ln.get("label", "")})
        stats["mep_solids"] = len(mep["solids"])
        stats["mep_lines"] = len(mep["lines"])
        mep_counts = mep["counts"]
        mep_notes = mep["notes"]
    else:
        mep_counts, mep_notes = {}, []

    humans = _humans(spec) if opts.get("humans", True) else []
    lo, hi = scene.bounds()                  # termasuk halaman (tandon, septic)
    scene.stats = scene3d._stats(scene)
    scene.stats.update(stats)

    # ---- label ruang + label blok (pondasi/sloof/kolom)
    labels = []
    if opts.get("labels", True):
        labels = [{"text": l["text"], "x": float(l["x"]), "y": float(l["y"]),
                   "z": float(l["z"]), "kind": "room"} for l in scene.labels]
    if want_struct:
        labels.append({"text": f"Pondasi footplat {struktur_counts['footing_size_mm'][0]:.0f}×"
                               f"{struktur_counts['footing_size_mm'][1]:.0f}×"
                               f"{struktur_counts['footing_size_mm'][2]:.0f}",
                       "x": lo[0], "y": lo[1], "z": -800, "kind": "structure"})

    for s, key in ((spec, "spec"),):
        pass

    # ---- rangkai JSON untuk viewer
    solids_json = []
    for s in scene.solids:
        solids_json.append({
            "kind": s.kind, "name": s.name, "ifc": s.ifc,
            "color": [int(c) for c in s.color],
            "group": (s.meta or {}).get("group", "architecture"),
            "faces": [[[round(float(c), 1) for c in p] for p in f] for f in s.faces],
        })
    lines_json = [{"kind": l["kind"], "sub": l.get("sub", ""),
                   "color": [int(c) for c in (l.get("color") or (120, 120, 120))],
                   "width_mm": float(l.get("width_mm", 20)),
                   "pts": [[round(float(c), 1) for c in p] for p in l["pts"]],
                   "label": l.get("label", "")} for l in scene.lines]

    note = "Posisi kolom, jalur MEP, dan tulangan = otomatis dari denah (bukan desain terpasang)."
    model = {
        "meta": {
            "name": scene.name,
            "source": (spec.get("meta") or {}).get("source") or (spec.get("meta") or {}).get("name", ""),
            "unit": "mm",
            "note": note,
            "structure_note": " ".join(struktur_notes),
            "mep_note": " ".join(mep_notes),
        },
        "bounds": [[round(float(c), 1) for c in lo], [round(float(c), 1) for c in hi]],
        "solids": solids_json,
        "lines": lines_json,
        "labels": labels,
        "humans": humans,
        "cameras": _cameras((arr_lo, arr_hi), spec.get("rooms") or []),
        "stats": {k: (round(v, 2) if isinstance(v, float) else v)
                  for k, v in scene.stats.items()},
        "structure": struktur_counts,
        "mep": mep_counts,
        "ground": list(C_GROUND),
    }
    return {"model": model, "scene": scene}


# =============================================================== ekspor =====
def export(spec: Dict, out_dir: str, base: str = "model", *,
           struktur_spec: Optional[Dict] = None,
           piping_spec: Optional[Dict] = None,
           opts: Optional[Dict] = None) -> Dict:
    """Tulis `.rb` (SketchUp), `.dae`, `.obj`, `.svg`, dan `.json` model lengkap."""
    os.makedirs(out_dir, exist_ok=True)
    built = build_model(spec, struktur_spec=struktur_spec, piping_spec=piping_spec,
                        opts=opts)
    scene = built["scene"]
    model = built["model"]
    files = {
        "ruby": scene3d.write_ruby(scene, os.path.join(out_dir, f"{base}.rb"),
                                   spec.get("meta")),
        "dae": scene3d.write_dae(scene, os.path.join(out_dir, f"{base}.dae")),
        "obj": scene3d.write_obj(scene, os.path.join(out_dir, f"{base}.obj")),
        "svg": scene3d.write_svg_iso(scene, os.path.join(out_dir, f"{base}-pratinjau.svg")),
        "json": os.path.join(out_dir, f"{base}-model.json"),
    }
    with open(files["json"], "w", encoding="utf-8") as fh:
        json.dump(model, fh, ensure_ascii=False)
    return {"files": files, "model": model, "stats": model["stats"]}

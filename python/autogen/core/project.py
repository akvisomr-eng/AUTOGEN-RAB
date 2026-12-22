"""
autogen.core.project
--------------------
Manifest proyek: satu proyek boleh berisi beberapa disiplin sekaligus.

    projects/<slug>/project.json
    {
      "id": "PRJ-2026-100",
      "name": "Pembangunan Ruko Griya Mastrip",
      "client": "...", "location": "...",
      "cost_policy": {"overhead_pct": 8, "contingency_pct": 5, "ppn_pct": 11,
                      "rounding": 1000},
      "rate_files": ["spec/rates/ahsp-interior.json", ...],   (opsional)
      "modules": [
        {"kind": "interior", "spec": "spec/examples/example-project.json"},
        {"kind": "struktur", "spec": "spec/examples/struktur-project.json"}
      ]
    }

Kalau "rate_files" tidak diisi, semua kartu harga di spec/rates/*.json dipakai
sehingga kode pekerjaan dari disiplin mana pun bisa dihargai.
"""

from __future__ import annotations

import glob
import json
import os
from typing import Dict, List, Optional

DEFAULT_POLICY = {"overhead_pct": 8.0, "contingency_pct": 5.0, "ppn_pct": 11.0,
                  "rounding": 1000}


def find_repo_root(start: str) -> str:
    """Naik ke atas sampai menemukan direktori 'spec' (root repo)."""
    cur = os.path.abspath(start)
    for _ in range(8):
        if os.path.isdir(os.path.join(cur, "spec")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return os.getcwd()


class ProjectError(Exception):
    pass


def _portable_abs(p: str, root: str) -> str:
    """Ubah path absolut mesin lain (manifest lama) menjadi path di root ini.

    Manifest hasil generate mesin lain menyimpan path absolut semacam
    '/home/user/.../spec/projects/x.json' atau 'C:\\\\Users\\\\...\\\\spec\\\\x.json'.
    Di mesin ini path itu tidak ada; petakan lewat ekor '/spec/...' ke root.
    """
    if not os.path.isabs(p):
        return os.path.join(root, p)
    if os.path.exists(p):
        return p
    marker = "/spec/"
    norm = p.replace("\\", "/")
    idx = norm.rfind(marker)
    if idx >= 0:
        cand = os.path.join(root, norm[idx + 1:])
        if os.path.exists(cand):
            return cand
    return p


def _root_for(manifest_dir: str) -> str:
    """Root repo untuk manifest: dari lokasi manifest, lalu dari CWD.

    Manifest hasil generate bisa berada di folder sementara (di luar repo);
    bila dari lokasinya tidak ditemukan folder spec/, pakai pencarian dari
    CWD (mis. saat CLI/tes berjalan dari folder python/).
    """
    root = find_repo_root(manifest_dir)
    if not os.path.isdir(os.path.join(root, "spec")):
        alt = find_repo_root(os.getcwd())
        if os.path.isdir(os.path.join(alt, "spec")):
            return alt
    return root


def load_manifest(path: str) -> Dict:
    if not os.path.exists(path):
        raise ProjectError(f"Manifest proyek tidak ditemukan: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ProjectError(f"JSON proyek tidak valid ({path}): {exc}") from exc

    if not data.get("modules") and ("walls" in data or "rooms" in data):
        raise ProjectError(
            f"'{os.path.basename(path)}' adalah SPEC satu modul, bukan manifest proyek. "
            "Jalankan dengan manifest: projects/<slug>/project.json "
            "(atau `python3 -m autogen.cli run --project projects/<slug>`).")

    root = _root_for(os.path.dirname(path))
    data["_path"] = os.path.abspath(path)
    data["_dir"] = os.path.dirname(os.path.abspath(path))
    data["_root"] = root
    data["slug"] = data.get("slug") or os.path.basename(data["_dir"])
    data.setdefault("cost_policy", dict(DEFAULT_POLICY))
    for k, v in DEFAULT_POLICY.items():
        data["cost_policy"].setdefault(k, v)

    mods = []
    for m in data.get("modules", []):
        spec_rel = m.get("spec", "")
        spec_abs = _portable_abs(spec_rel, root)
        mods.append({"kind": m["kind"], "spec": spec_abs, "spec_rel": spec_rel,
                     "enabled": bool(m.get("enabled", True)),
                     "label": m.get("label") or m["kind"]})
    data["modules"] = mods
    return data


def rate_files(data: Dict) -> List[str]:
    if data.get("rate_files"):
        root = data["_root"]
        return [_portable_abs(f, root) for f in data["rate_files"]]
    root = data["_root"]
    files = sorted(glob.glob(os.path.join(root, "spec", "rates", "*.json")))
    if not files:
        raise ProjectError(f"Tidak ada kartu harga di {root}/spec/rates/")
    return files


def save_manifest(data: Dict, path: Optional[str] = None) -> str:
    path = path or data.get("_path")
    if not path:
        raise ProjectError("Path manifest tidak diketahui.")
    clean = {k: v for k, v in data.items() if not k.startswith("_")}
    clean.pop("slug", None)
    clean["modules"] = [{"kind": m["kind"], "spec": m.get("spec_rel") or m.get("spec"),
                         "enabled": m.get("enabled", True),
                         **({"label": m["label"]} if m.get("label") else {})}
                        for m in data.get("modules", [])]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(clean, fh, ensure_ascii=False, indent=2)
    return path


def list_projects(projects_dir: str) -> List[Dict]:
    out = []
    for manifest in sorted(glob.glob(os.path.join(projects_dir, "*", "project.json"))):
        try:
            data = load_manifest(manifest)
        except ProjectError:
            continue
        out.append({
            "slug": data["slug"],
            "id": data.get("id", ""),
            "name": data.get("name", data["slug"]),
            "client": data.get("client", ""),
            "location": data.get("location", ""),
            "modules": [m["kind"] for m in data["modules"]],
            "cost_policy": data.get("cost_policy", {}),
            "has_model": bool(data.get("model")),
            "notes": data.get("notes", ""),
            "path": data["_path"],
        })
    return out

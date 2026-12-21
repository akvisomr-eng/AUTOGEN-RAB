"""
autogen.core.pipeline
---------------------
Orkestrator: manifest proyek -> jalankan modul terpilih -> RAB gabungan ->
workbook Excel + berkas gambar per disiplin.

Inilah satu pintu yang dipakai CLI (`rab`) dan aplikasi web (`POST /api/run`),
sehingga hasil dari aplikasi dan dari terminal selalu identik.
"""

from __future__ import annotations

import json
import os
import time
import traceback
from typing import Dict, List, Optional

from ..modules import get_module, list_modules, run_module
from .integration import SharedContext, order_modules
from .model import from_manifest_block, merge_module_provides
from .project import ProjectError, load_manifest, rate_files
from .rab import build_rab
from .rab_xlsx import write_rab_workbook
from .rates import RateBook, RateError, load_ratebook
from .types import ModuleResult


def run_project(manifest_path: str, out_dir: str, only: Optional[List[str]] = None,
                write_xlsx: bool = True, quiet: bool = False) -> Dict:
    data = load_manifest(manifest_path)
    slug = data["slug"]
    proj_out = os.path.join(out_dir, slug)
    os.makedirs(proj_out, exist_ok=True)

    ratebook = load_ratebook(rate_files(data))

    # ---- model proyek bersama (single source of truth lintas modul) --------
    ctx = SharedContext()
    model_block = data.get("model") or {}
    if model_block:
        ctx.model = from_manifest_block(model_block)
        if ctx.model.rooms:
            # model manifest adalah penyedia port `rooms` paling berotoritas
            ctx.provided["rooms"] = ("model manifest",
                                     [r.as_port() for r in ctx.model.rooms])

    results: List[ModuleResult] = []
    skipped: List[str] = []
    t0 = time.time()

    # ---- modul dipilih + urut topologis (penyedia port jalan lebih dulu) ---
    selected = []
    for mod in data["modules"]:
        kind = mod["kind"]
        if only and kind not in only:
            continue
        if not mod.get("enabled", True) and not only:
            skipped.append(kind)
            continue
        selected.append(mod)

    infos = []
    for mod in selected:
        try:
            infos.append(get_module(mod["kind"]).INFO)
        except KeyError:
            pass
    ordered_infos, order_warnings = order_modules(infos, preprovided=sorted(ctx.provided))
    ctx.warnings.extend(order_warnings)
    order_map = {i.kind: n for n, i in enumerate(ordered_infos)}
    selected.sort(key=lambda m: order_map.get(m["kind"], 99))

    for mod in selected:
        kind = mod["kind"]
        try:
            module = get_module(kind)
        except KeyError as exc:
            results.append(ModuleResult(kind=kind, label=kind, spec_path=mod["spec"],
                                        errors=[str(exc)]))
            continue
        spec_path = mod["spec"]
        if not os.path.exists(spec_path):
            results.append(ModuleResult(kind=kind, label=module.INFO.label,
                                        spec_path=spec_path,
                                        errors=[f"Spec tidak ditemukan: {spec_path}"]))
            continue
        if not quiet:
            print(f"  [{kind}] {os.path.basename(spec_path)} ...", end=" ", flush=True)
        try:
            mod_out = os.path.join(proj_out, kind)
            res = run_module(kind, spec_path, ratebook, mod_out, ctx=ctx)
        except Exception as exc:                            # noqa: BLE001
            res = ModuleResult(kind=kind, label=module.INFO.label, spec_path=spec_path,
                               errors=[f"{type(exc).__name__}: {exc}"],
                               meta={"traceback": traceback.format_exc(limit=4)})
        results.append(res)
        ctx.absorb(res)
        ctx.model = merge_module_provides(ctx.model, res.provides)
        if not quiet:
            extra = ""
            if res.provides:
                extra = " · port: " + ", ".join(res.provides)
            print("OK" if res.ok else "GAGAL", f"({len(res.quantities)} item){extra}")

    # modul yang diminta tetapi tidak ada di manifest
    if only:
        for k in only:
            if k not in {m["kind"] for m in selected}:
                ctx.warnings.append(f"Modul '{k}' diminta tetapi tidak terdaftar di manifest.")

    report = build_rab(results, ratebook, data["cost_policy"])
    integration = ctx.summary()
    integration["model"] = ctx.model.as_dict()
    integration["order"] = [r.kind for r in results]

    files: List[str] = []
    if write_xlsx and report["items"]:
        path = os.path.join(proj_out, f"RAB-{slug}.xlsx")
        write_rab_workbook(_project_info(data), report, ratebook, path,
                           integration=integration)
        files.append(path)

    for res in results:
        files.extend(res.drawings)

    # ringkasan JSON untuk aplikasi & integrasi lain
    summary_path = os.path.join(proj_out, "rab-summary.json")
    with open(summary_path, "w", encoding="utf-8") as fh:
        json.dump(_serializable(data, report, results, integration), fh,
                  ensure_ascii=False, indent=2)
    files.append(summary_path)

    return {
        "project": _project_info(data),
        "report": report,
        "results": results,
        "ratebook": ratebook,
        "integration": integration,
        "ctx": ctx,
        "files": files,
        "out_dir": proj_out,
        "skipped": skipped,
        "elapsed_s": round(time.time() - t0, 2),
        "manifest": data,
    }


def _project_info(data: Dict) -> Dict:
    return {
        "id": data.get("id", ""),
        "name": data.get("name", data["slug"]),
        "slug": data["slug"],
        "client": data.get("client", ""),
        "location": data.get("location", ""),
        "cost_policy": data.get("cost_policy", {}),
        "notes": data.get("notes", ""),
    }


def _serializable(data: Dict, report: Dict, results: List[ModuleResult],
                  integration: Optional[Dict] = None) -> Dict:
    """Versi JSON dari hasil (tanpa objek RateBook)."""
    return {
        "project": _project_info(data),
        "integration": integration or {},
        "totals": report["totals"],
        "by_discipline": report["by_discipline"],
        "by_group": report["by_group"],
        "items": [{k: (round(v, 4) if isinstance(v, float) else v)
                   for k, v in it.items()} for it in report["detail"]],
        "modules": [{
            "kind": r.kind, "label": r.label, "ok": r.ok,
            "summary": r.summary, "errors": r.errors, "warnings": r.warnings,
            "quantities": len(r.quantities), "elements": len(r.elements),
            "drawings": [os.path.basename(d) for d in r.drawings],
            "provides": sorted(r.provides),
        } for r in results],
        "errors": report["errors"],
        "warnings": report["warnings"],
    }


def available_modules() -> List[Dict]:
    return [{
        "kind": i.kind, "label": i.label, "description": i.description, "icon": i.icon,
        "outputs": i.outputs, "notes": i.notes, "group": i.group, "version": i.version,
        "provides": i.provides, "requires": i.requires,
    } for i in list_modules()]

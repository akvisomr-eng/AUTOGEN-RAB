#!/usr/bin/env python3
"""
tools/sync_supabase.py — sinkronkan hasil Python enterprise ke Supabase.

Sumber data (semua dari workspace ini, bukan karangan):
  * proyek + item RAB : hasil/rab/rab-summary-<slug>.json
                        (hanya slug yang proyeknya masih ada di projects/)
  * pustaka harga AHSP: spec/rates/ahsp-*.json (Bahan Mxx, Upah Lxx, work_items)
  * katalog modul     : INFO dari autogen.modules.* (10 modul)
  * model 3D          : hasil/3d/demo-denah-klien-lengkap/model-lengkap-model.json

Kunci: HANYA kunci publishable/anon (memang untuk klien, diatur RLS).
Baca dari env SUPABASE_PUBLISHABLE_KEY atau SUPABASE_ANON_KEY — jangan
pernah taruh kunci di repo. Kunci service_role tidak dipakai di sini.

Pakai:
  SUPABASE_PUBLISHABLE_KEY=sb_publishable_... python3 tools/sync_supabase.py
  python3 tools/sync_supabase.py --dry-run        # hitung payload, tanpa jaringan
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))

DEFAULT_URL = "https://aijsrcgibjevyczcuhea.supabase.co"
MODULE_KINDS = ["interior", "struktur", "eksterior", "grc", "sipil",
                "plumbing", "elektrikal", "piping", "jalan", "jembatan"]


# ------------------------------------------------------------------ muat ---
def load_summaries(root: Path = ROOT) -> list:
    out = []
    rab_dir = root / "hasil" / "rab"
    for f in sorted(rab_dir.glob("rab-summary-*.json")):
        slug = f.stem.replace("rab-summary-", "")
        if not (root / "projects" / slug / "project.json").exists():
            continue
        out.append(json.loads(f.read_text(encoding="utf-8")))
    return out


def project_row(summary: dict) -> dict:
    p = summary.get("project") or {}
    t = summary.get("totals") or {}
    kinds = [m.get("kind") for m in (summary.get("modules") or []) if m.get("kind")]
    return {
        "slug": p.get("slug"),
        "code": p.get("id"),
        "name": p.get("name") or p.get("slug"),
        "client": p.get("client"),
        "location": p.get("location"),
        "notes": p.get("notes"),
        "status": "selesai",
        "modules": kinds,
        "cost_policy": p.get("cost_policy") or {},
        "subtotal": t.get("subtotal"),
        "overhead": t.get("overhead"),
        "contingency": t.get("contingency"),
        "ppn": t.get("ppn"),
        "grand_total": t.get("grand_total_rounded", t.get("grand_total")),
        "item_count": t.get("n_items", len(summary.get("items") or [])),
        "element_count": t.get("n_elements"),
        "source": "python-enterprise:interior-autogen",
    }


def rab_item_rows(summary: dict, project_id: str) -> list:
    rows = []
    for i, it in enumerate(summary.get("items") or []):
        rows.append({
            "project_id": project_id,
            "order_index": i,
            "discipline": it.get("discipline"),
            "group_code": it.get("group"),
            "group_name": it.get("group_name"),
            "code": it.get("boq_item"),
            "description": it.get("item_name") or "",
            "unit": it.get("unit"),
            "qty": it.get("qty"),
            "qty_base": it.get("qty_base"),
            "waste_pct": it.get("waste_pct"),
            "unit_price": it.get("unit_price"),
            "amount": it.get("amount"),
            "ahsp_ref": it.get("ahsp_ref"),
            "element_id": it.get("element_id"),
            "room": it.get("room"),
            "level": it.get("level"),
            "source_kind": it.get("source_kind"),
            "note": it.get("note"),
            "metadata": it,
        })
    return rows


def ratebook_rows(root: Path = ROOT):
    """Kembalikan (price_rows, template_rows, components_by_template_key)."""
    prices, templates, comps = [], [], {}
    price_index = {}
    for f in sorted((root / "spec" / "rates").glob("ahsp-*.json")):
        book = json.loads(f.read_text(encoding="utf-8"))
        meta = book.get("meta") or {}
        ratebook_id = meta.get("id") or f.stem
        discipline = f.stem.replace("ahsp-", "")
        region = meta.get("region")
        source = meta.get("title") or meta.get("basis")
        for key, category in (("material", "Bahan"), ("labor", "Upah"),
                              ("equipment", "Alat"), ("alat", "Alat")):
            for e in book.get(key) or []:
                row = {
                    "ratebook_id": ratebook_id,
                    "discipline": discipline,
                    "code": e.get("code"),
                    "name": e.get("name"),
                    "unit": e.get("unit"),
                    "price": e.get("price"),
                    "category": category,
                    "region": region,
                    "source": source,
                }
                prices.append(row)
                price_index[(ratebook_id, e.get("code"))] = row
        groups = {g.get("code"): g.get("name") for g in (book.get("groups") or [])}
        for w in book.get("work_items") or []:
            trow = {
                "ratebook_id": ratebook_id,
                "discipline": discipline,
                "code": w.get("code"),
                "name": w.get("name"),
                "unit": w.get("unit"),
                "group_code": w.get("group"),
                "group_name": groups.get(w.get("group")),
                "ahsp_ref": w.get("ahsp_ref"),
                "markup_pct": w.get("markup_pct"),
            }
            templates.append(trow)
            lst = []
            for c in w.get("components") or []:
                ref = c.get("ref") or c.get("code")
                coef = c.get("coef", c.get("qty"))
                if ref is None or coef is None:
                    continue
                kind = ("Upah" if str(ref).startswith("L")
                        else "Alat" if str(ref).startswith("A") and str(ref)[1:2].isalpha()
                        else "Bahan")
                pref = price_index.get((ratebook_id, ref)) or {}
                lst.append({
                    "ref_code": ref,
                    "component_kind": kind,
                    "coef": coef,
                    "ref_name": pref.get("name"),
                    "ref_unit": pref.get("unit"),
                    "price_snapshot": pref.get("price"),
                })
            comps[(ratebook_id, w.get("code"))] = lst
    return prices, templates, comps


def modules_catalog_rows() -> list:
    rows = []
    for kind in MODULE_KINDS:
        mod = __import__(f"autogen.modules.{kind}", fromlist=["INFO"])
        info = mod.INFO
        rows.append({
            "kind": info.kind,
            "label": info.label,
            "description": getattr(info, "description", None),
            "icon": getattr(info, "icon", None),
            "discipline_group": getattr(info, "group", None),
            "version": getattr(info, "version", None),
            "outputs": list(getattr(info, "outputs", []) or []),
            "provides": dict(getattr(info, "provides", {}) or {}),
            "requires": list(getattr(info, "requires", []) or []),
        })
    return rows


def model3d_row(root: Path = ROOT, project_id=None):
    f = root / "hasil" / "3d" / "demo-denah-klien-lengkap" / "model-lengkap-model.json"
    if not f.exists():
        return None
    m = json.loads(f.read_text(encoding="utf-8"))
    meta = m.get("meta") or {}
    return {
        "project_id": project_id,
        "project_slug": "demo-denah-klien",
        "name": f"{meta.get('name') or 'Model lengkap'} — model-lengkap",
        "stats": m.get("stats") or {},
        "cameras": m.get("cameras") or [],
        "files": {
            "dir": "hasil/3d/demo-denah-klien-lengkap",
            "sketchup_rb": "model-lengkap.rb",
            "collada_dae": "model-lengkap.dae",
            "mesh_obj": "model-lengkap.obj",
            "preview_svg": "model-lengkap-pratinjau.svg",
            "model_json": "model-lengkap-model.json",
        },
        "notes": meta.get("note"),
    }


# ------------------------------------------------------------------ klien --
class SupabaseClient:
    def __init__(self, base_url: str, key: str):
        self.base = base_url.rstrip("/")
        self.key = key

    def _req(self, method, path, body=None, prefer=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("apikey", self.key)
        req.add_header("Authorization", f"Bearer {self.key}")
        req.add_header("Content-Type", "application/json")
        if prefer:
            req.add_header("Prefer", prefer)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else None
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:600]
            raise RuntimeError(f"Supabase {method} {path} -> HTTP {e.code}: {detail}") from e

    def upsert(self, table, rows, on_conflict):
        for i in range(0, len(rows), 100):
            self._req("POST", f"/rest/v1/{table}?on_conflict={on_conflict}",
                      rows[i:i + 100], prefer="resolution=merge-duplicates,return=minimal")

    def insert(self, table, rows, returning="id"):
        out = []
        for i in range(0, len(rows), 100):
            res = self._req("POST", f"/rest/v1/{table}?select={returning}",
                            rows[i:i + 100], prefer="return=representation")
            out.extend(res or [])
        return out

    def delete_where(self, table, query):
        self._req("DELETE", f"/rest/v1/{table}?{query}")

    def select(self, table, query, columns="*"):
        return self._req("GET", f"/rest/v1/{table}?select={columns}&{query}") or []


# ------------------------------------------------------------------- sync --
def sync_all(client: SupabaseClient, root: Path = ROOT) -> dict:
    summaries = load_summaries(root)
    report = {"projects": 0, "rab_items": 0, "price_library": 0,
              "ahsp_templates": 0, "ahsp_components": 0,
              "modules_catalog": 0, "model3d_runs": 0, "sync_log": 0}

    client.upsert("projects", [project_row(s) for s in summaries], "slug")
    by_slug = {r["slug"]: r["id"] for r in
               client.select("projects", "slug=in.(" + ",".join(
                   f'"{project_row(s)["slug"]}"' for s in summaries) + ")", "id,slug")}
    report["projects"] = len(by_slug)

    logs = []
    for s in summaries:
        slug = project_row(s)["slug"]
        pid = by_slug[slug]
        client.delete_where("rab_items", f"project_id=eq.{pid}")
        rows = rab_item_rows(s, pid)
        client.insert("rab_items", rows)
        report["rab_items"] += len(rows)
        logs.append({
            "source": "tools/sync_supabase.py",
            "project_slug": slug,
            "item_count": len(rows),
            "grand_total": project_row(s)["grand_total"],
            "status": "ok",
            "detail": {"totals": s.get("totals") or {},
                       "by_discipline": s.get("by_discipline") or []},
        })

    prices, templates, comps = ratebook_rows(root)
    client.upsert("price_library", prices, "ratebook_id,code")
    report["price_library"] = len(prices)

    client.upsert("ahsp_templates", templates, "ratebook_id,code")
    report["ahsp_templates"] = len(templates)
    trows = client.select("ahsp_templates", "limit=1000", "id,ratebook_id,code")
    tmap = {(r["ratebook_id"], r["code"]): r["id"] for r in trows}
    if tmap:
        ids = list(tmap.values())
        for i in range(0, len(ids), 20):
            chunk = ",".join(f'"{x}"' for x in ids[i:i + 20])
            client.delete_where("ahsp_components", f"template_id=in.({chunk})")
    comp_rows = []
    for key, lst in comps.items():
        tid = tmap.get(key)
        if tid:
            comp_rows.extend({**c, "template_id": tid} for c in lst)
    client.insert("ahsp_components", comp_rows)
    report["ahsp_components"] = len(comp_rows)

    mods = modules_catalog_rows()
    client.upsert("modules_catalog", mods, "kind")
    report["modules_catalog"] = len(mods)

    mrow = model3d_row(root, by_slug.get("demo-denah-klien"))
    if mrow:
        client.delete_where("model3d_runs", "project_slug=eq.demo-denah-klien")
        client.insert("model3d_runs", [mrow])
        report["model3d_runs"] = 1

    logs.append({
        "source": "tools/sync_supabase.py",
        "project_slug": None,
        "item_count": report["rab_items"],
        "grand_total": None,
        "status": "ok",
        "detail": {"report": report, "note": "ganti total skema React -> Python enterprise"},
    })
    client.insert("sync_log", logs)
    report["sync_log"] = len(logs)
    return report


def dry_run(root: Path = ROOT) -> dict:
    summaries = load_summaries(root)
    prices, templates, comps = ratebook_rows(root)
    mrow = model3d_row(root)
    return {
        "projects": [project_row(s)["slug"] for s in summaries],
        "rab_items": sum(len(s.get("items") or []) for s in summaries),
        "price_library": len(prices),
        "ahsp_templates": len(templates),
        "ahsp_components": sum(len(v) for v in comps.values()),
        "modules_catalog": len(modules_catalog_rows()),
        "model3d_runs": 1 if mrow else 0,
        "model3d_stats": (mrow or {}).get("stats"),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Sinkron Python enterprise -> Supabase")
    ap.add_argument("--dry-run", action="store_true", help="hitung payload saja, tanpa jaringan")
    ap.add_argument("--url", default=os.environ.get("SUPABASE_URL", DEFAULT_URL))
    ap.add_argument("--report", default=str(ROOT / "hasil" / "supabase-sync-report.json"))
    a = ap.parse_args(argv)
    if a.dry_run:
        print(json.dumps(dry_run(), indent=1, ensure_ascii=False))
        return 0
    key = (os.environ.get("SUPABASE_PUBLISHABLE_KEY")
           or os.environ.get("SUPABASE_ANON_KEY")
           or os.environ.get("SUPABASE_KEY"))
    if not key:
        print("ERR: set SUPABASE_PUBLISHABLE_KEY (kunci publishable/anon). "
              "Jangan pakai service_role di skrip ini.", file=sys.stderr)
        return 2
    report = sync_all(SupabaseClient(a.url, key))
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    Path(a.report).write_text(json.dumps(
        {"url": a.url, "report": report, "dry_run": dry_run()}, indent=1, ensure_ascii=False),
        encoding="utf-8")
    print("sinkron selesai:", json.dumps(report, ensure_ascii=False))
    print("laporan:", a.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

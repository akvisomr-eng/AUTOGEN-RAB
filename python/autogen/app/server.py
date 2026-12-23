"""
autogen.app.server
------------------
Aplikasi web RAB multi-disiplin. Tanpa dependensi eksternal (stdlib saja),
supaya bisa dijalankan di komputer mana pun yang sudah punya Python.

Jalankan dari folder `python/`:

    python3 -m autogen.app.server                # http://127.0.0.1:8080
    python3 -m autogen.app.server --port 9000 --open

Semua perhitungan terjadi di server yang sama dengan CLI (`core.pipeline`),
jadi angka di layar = angka di workbook Excel.
"""

from __future__ import annotations

import argparse
import glob
import json
import mimetypes
import os
import re
import sys
import threading
import traceback
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional

from ..core.pipeline import available_modules, run_project
from ..core.project import (ProjectError, list_projects, load_manifest,
                            find_repo_root)
from ..modules import detect_kind

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
STATE_LOCK = threading.Lock()
LAST_RUNS: Dict[str, Dict] = {}


# ------------------------------------------------------------------ util ----

def repo_root() -> str:
    env = os.environ.get("AUTOGEN_ROOT")
    if env and os.path.isdir(env):
        return os.path.abspath(env)
    # python/autogen/app/server.py -> naik 4 level
    return find_repo_root(os.path.dirname(os.path.abspath(__file__)))


def projects_dir() -> str:
    return os.path.join(repo_root(), "projects")


# --------------------------------------------------------------- supabase ----
SUPABASE_DEFAULT_URL = "https://aijsrcgibjevyczcuhea.supabase.co"
SUPABASE_TABLES = ("projects", "rab_items", "price_library", "ahsp_templates",
                   "ahsp_components", "modules_catalog", "model3d_runs",
                   "sync_log")


def supabase_status() -> Dict[str, Any]:
    """Status koneksi Supabase untuk dashboard (GET /api/supabase/status).

    Kunci dibaca dari env server (SUPABASE_PUBLISHABLE_KEY / SUPABASE_ANON_KEY)
    dan TIDAK PERNAH dikembalikan ke klien — hanya flag configured + count
    per tabel (via HEAD + Prefer: count=exact ke PostgREST).
    """
    key = (os.environ.get("SUPABASE_PUBLISHABLE_KEY")
           or os.environ.get("SUPABASE_ANON_KEY") or "")
    base = os.environ.get("SUPABASE_URL", SUPABASE_DEFAULT_URL)
    if not key:
        return {"ok": False, "configured": False, "url": base, "counts": {},
                "error": "SUPABASE_PUBLISHABLE_KEY belum di-set di server"}
    counts: Dict[str, Any] = {}
    try:
        for table in SUPABASE_TABLES:
            req = urllib.request.Request(
                f"{base.rstrip('/')}/rest/v1/{table}?select=*", method="HEAD")
            req.add_header("apikey", key)
            req.add_header("Authorization", f"Bearer {key}")
            req.add_header("Prefer", "count=exact")
            with urllib.request.urlopen(req, timeout=8) as resp:
                content_range = resp.headers.get("Content-Range") or ""
                counts[table] = int(content_range.rsplit("/", 1)[1])
    except Exception as exc:                            # noqa: BLE001
        return {"ok": False, "configured": True, "url": base, "counts": counts,
                "error": f"{type(exc).__name__}: {exc}"}
    return {"ok": True, "configured": True, "url": base, "counts": counts,
            "error": None}


def out_dir() -> str:
    return os.environ.get("AUTOGEN_OUT") or os.path.join(repo_root(), "out")


def _safe_path(rel: str) -> str:
    root = repo_root()
    p = os.path.abspath(os.path.join(root, rel))
    if not p.startswith(root + os.sep) and p != root:
        raise ValueError("Path di luar workspace.")
    return p


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return s or "proyek"


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, float):
        return round(obj, 4)
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items() if not k.startswith("_")}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    return obj


def available_specs() -> List[Dict]:
    root = repo_root()
    out = []
    for path in sorted(glob.glob(os.path.join(root, "spec", "**", "*.json"), recursive=True)):
        if os.sep + "rates" + os.sep in path or os.sep + "schema" + os.sep in path:
            continue
        rel = os.path.relpath(path, root)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            name = (data.get("meta") or {}).get("name") or os.path.basename(path)
        except Exception:                                   # noqa: BLE001
            name = os.path.basename(path)
        out.append({"path": rel, "name": name, "kind": detect_kind(path)})
    return out


# ------------------------------------------------------------------- API ----

class Handler(BaseHTTPRequestHandler):
    server_version = "AutoGenRAB/1.0"

    # ---- helpers
    def _send(self, code: int, body: bytes, ctype: str = "application/json",
              extra: Optional[Dict[str, str]] = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, data: Any, code: int = 200):
        self._send(code, json.dumps(_json_safe(data), ensure_ascii=False).encode("utf-8"))

    def _error(self, code: int, msg: str, detail: str = ""):
        self._json({"ok": False, "error": msg, "detail": detail}, code)

    def log_message(self, fmt, *args):                      # ringkas saja
        sys.stderr.write("  %s %s\n" % (self.address_string(), fmt % args))

    def _body(self) -> Dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        raw = self.rfile.read(n)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:                                   # noqa: BLE001
            raise ValueError("Body bukan JSON yang valid.")

    # ---- routing
    def do_OPTIONS(self):                                   # noqa: N802
        self._send(204, b"")

    def do_HEAD(self):                                      # noqa: N802
        self.do_GET()

    def do_GET(self):                                       # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/v1/"):
            path = "/api" + path[len("/api/v1"):]
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if path in ("/", "/index.html"):
                return self._static("index.html")
            if path == "/sw.js":
                # service worker harus di root agar scope-nya "/" (PWA Android)
                return self._static("sw.js")
            if path.startswith("/static/"):
                return self._static(path[len("/static/"):])
            if path == "/api/modules":
                return self._json({"ok": True, "version": "1.0",
                                   "groups": ["arsitektur", "struktur", "mep", "sipil"],
                                   "modules": available_modules()})
            if path == "/api/projects":
                return self._json({"ok": True, "projects": list_projects(projects_dir())})
            if path == "/api/denah/sample":
                return self._denah_sample(query)
            if path == "/api/denah/info":
                from ..core import denah as _dn
                from ..core import scene3d as _s3
                return self._json({"ok": True, "formats": list(_dn.SUPPORTED),
                                   "dwg_converter": _dn.dwg_converter(),
                                   "defaults": _s3.DEFAULT_OPTS,
                                   "room_functions": list(_dn.ROOM_FUNCTIONS)})
            if path == "/api/specs":
                return self._json({"ok": True, "specs": available_specs()})
            if path == "/api/spec/template":
                from ..core import spec_editor as _ed
                return self._json({"ok": True, "room_functions": list(_ed.ROOM_FUNCTIONS),
                                   "spec": _ed.template_spec(
                                       name=(query.get("name") or ["Proyek Baru"])[0])})
            if path == "/api/spec":
                return self._editor_load(query)
            if path.startswith("/api/projects/"):
                slug = path[len("/api/projects/"):].strip("/")
                return self._project_detail(slug)
            if path == "/api/3d/model":
                return self._model3d_project(query)
            if path == "/api/lastrun":
                slug = (query.get("slug") or [""])[0]
                with STATE_LOCK:
                    run = LAST_RUNS.get(slug)
                if not run:
                    return self._json({"ok": False, "error": "Belum ada hasil untuk proyek ini."},
                                      404)
                return self._json({"ok": True, "run": run})
            if path == "/api/files":
                return self._file((query.get("path") or [""])[0], download=True)
            if path == "/api/view":
                return self._file((query.get("path") or [""])[0], download=False)
            if path == "/api/health":
                from ..core.pipeline import available_modules as _am
                return self._json({
                    "ok": True, "root": repo_root(), "api": "v1",
                    "modules": len(_am()),
                    "projects": len(list_projects(projects_dir())),
                    "server_version": self.server_version,
                })
            if path == "/api/supabase/status":
                return self._json({"ok": True, "supabase": supabase_status()})
            return self._error(404, f"Endpoint tidak dikenal: {path}")
        except Exception as exc:                            # noqa: BLE001
            return self._error(500, f"{type(exc).__name__}: {exc}",
                               traceback.format_exc(limit=3))

    def do_POST(self):                                      # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/v1/"):
            path = "/api" + path[len("/api/v1"):]
        try:
            body = self._body()
            if path == "/api/run":
                return self._run(body)
            if path == "/api/projects":
                return self._create_project(body)
            if path == "/api/policy":
                return self._update_policy(body)
            if path == "/api/spec/validate":
                return self._editor_validate(body)
            if path == "/api/spec/save":
                return self._editor_save(body)
            if path == "/api/denah/ingest":
                return self._denah_ingest(body)
            if path == "/api/denah/3d":
                return self._denah_3d(body)
            if path == "/api/denah/project":
                return self._denah_project(body)
            if path == "/api/3d/model":
                return self._model3d_post(body)
            if path == "/api/3d/export":
                return self._model3d_export(body)
            return self._error(404, f"Endpoint tidak dikenal: {path}")
        except ValueError as exc:
            return self._error(400, str(exc))
        except Exception as exc:                            # noqa: BLE001
            return self._error(500, f"{type(exc).__name__}: {exc}",
                               traceback.format_exc(limit=4))

    # ---- endpoint implementations
    def _static(self, rel: str):
        path = os.path.join(STATIC_DIR, os.path.normpath(rel))
        if not os.path.abspath(path).startswith(STATIC_DIR) or not os.path.exists(path):
            return self._error(404, "Berkas statis tidak ditemukan.")
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith(".webmanifest"):
            ctype = "application/manifest+json"
        elif path.endswith(".js"):
            ctype = "text/javascript; charset=utf-8"
        with open(path, "rb") as fh:
            self._send(200, fh.read(), ctype)

    def _file(self, rel: str, download: bool):
        if not rel:
            return self._error(400, "Parameter 'path' wajib diisi.")
        try:
            path = _safe_path(rel)
        except ValueError as exc:
            return self._error(403, str(exc))
        if not os.path.isfile(path):
            return self._error(404, f"Berkas tidak ada: {rel}")
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        extra = {}
        if download:
            extra["Content-Disposition"] = f'attachment; filename="{os.path.basename(path)}"'
        with open(path, "rb") as fh:
            self._send(200, fh.read(), ctype, extra)

    # ------------------------------------------------------- denah -> 3D ----
    MAX_UPLOAD = 40 * 1024 * 1024          # 40 MB

    def _denah_ingest(self, body: Dict):
        from ..core import denah as dn
        name = str(body.get("filename") or "denah.dxf")
        data_b64 = body.get("data_b64") or ""
        if not data_b64:
            return self._error(400, "'data_b64' wajib diisi (isi berkas ter-encode base64).")
        raw = __import__("base64").b64decode(data_b64.split(",")[-1])
        if len(raw) > self.MAX_UPLOAD:
            return self._error(413, "Berkas terlalu besar (maks 40 MB).")
        safe = "".join(ch if (ch.isalnum() or ch in "._-") else "_" for ch in name)
        updir = os.path.join(repo_root(), "inbox", "uploads")
        os.makedirs(updir, exist_ok=True)
        stamp = __import__("datetime").datetime.now().strftime("%Y%m%d-%H%M%S")
        upath = os.path.join(updir, f"{stamp}-{safe}")
        with open(upath, "wb") as fh:
            fh.write(raw)

        opts = body.get("opts") or {}
        prev = os.path.join(os.path.dirname(upath), f"{stamp}-preview.png")
        known = None
        if opts.get("known_len_px") and opts.get("known_len_mm"):
            known = (float(opts["known_len_px"]), float(opts["known_len_mm"]))
        try:
            res = dn.ingest_drawing(
                upath, mm_per_px=(float(opts["mm_per_px"]) if opts.get("mm_per_px") else None),
                known_len=known, plot_scale=float(opts.get("plot_scale") or 100),
                page_no=int(opts.get("page") or 0),
                min_len_mm=float(opts.get("min_len_mm") or 500),
                preview_path=prev,
                project_name=str(opts.get("project_name") or "Denah dari klien"))
        except dn.DenahError as exc:
            return self._error(422, str(exc))
        return self._json({
            "ok": True, "upload": os.path.relpath(upath, repo_root()),
            "mode": res["mode"], "confidence": res["confidence"],
            "report": res["report"], "scale_mm_per_px": res["scale_mm_per_px"],
            "draft": res["draft"],
            "rooms": [{"id": r["id"], "name": r["name"], "area_m2": r["_detected_area_m2"]}
                      for r in res["draft"]["rooms"]],
            "walls": len(res["draft"]["walls"]),
            "openings": len(res["draft"]["openings"]),
            "preview": dn.preview_data_uri(prev),
        })

    def _denah_3d(self, body: Dict):
        from ..core import denah as dn
        draft = body.get("draft") or {}
        if not draft.get("walls"):
            return self._error(400, "Draft spec kosong/dinding belum ada.")
        edits = {
            "wall_height_mm": body.get("wall_height_mm"),
            "ceiling_mm": body.get("ceiling_mm"),
            "wall_thickness_mm": body.get("wall_thickness_mm"),
            "room_names": body.get("room_names") or {},
            "room_functions": body.get("room_functions") or {},
            "human_verified": bool(body.get("human_verified")),
            "verified_count": int(body.get("verified_count") or 0),
        }
        fixed = dn.apply_edits(draft, edits)
        slug = "".join(ch if (ch.isalnum() or ch in "-_") else "-"
                       for ch in str(body.get("slug") or "denah")).strip("-") or "denah"
        odir = os.path.join(out_dir(), "denah-3d", slug)
        opts = {
            "ceiling": bool(body.get("ceiling", False)),
            "roof": bool(body.get("roof", False)),
            "furniture": bool(body.get("furniture", True)),
            "door_leaf": bool(body.get("door_leaf", True)),
            "window_glass": bool(body.get("window_glass", True)),
            "labels": bool(body.get("labels", True)),
            "wall_skin": bool(body.get("wall_skin", False)),
            "roof_slope_deg": float(body.get("roof_slope_deg") or 30),
            "roof_overhang_mm": float(body.get("roof_overhang_mm") or 600),
            "slab_mm": float(body.get("slab_mm") or 120),
        }
        try:
            res = dn.to_3d(fixed, odir, base=f"denah-{slug}", opts=opts)
        except dn.DenahError as exc:
            return self._error(422, str(exc))
        # spec hasil verifikasi ikut disimpan supaya bisa dipakai ulang
        spec_path = os.path.join(odir, "spec-terverifikasi.json")
        with open(spec_path, "w", encoding="utf-8") as fh:
            json.dump(dn._clean(fixed), fh, ensure_ascii=False, indent=2)
        res["spec_path"] = os.path.relpath(spec_path, repo_root())
        res["draft"] = fixed
        res["files"] = {k: os.path.relpath(v, repo_root()) for k, v in res["files"].items()}
        return self._json({"ok": True, **res})

    def _denah_project(self, body: Dict):
        from ..core import denah as dn
        draft = body.get("draft") or {}
        if not draft.get("walls"):
            return self._error(400, "Draft spec kosong/dinding belum ada.")
        name = str(body.get("name") or "Proyek dari Denah")
        slug = str(body.get("slug") or name)
        try:
            info = dn.make_project(
                draft, projects_dir(), slug=slug, name=name,
                client=str(body.get("client") or "-"),
                location=str(body.get("location") or "-"),
                modules=[m for m in (body.get("modules") or ["interior"])],
                repo_root=repo_root())
        except Exception as exc:                            # noqa: BLE001
            return self._error(500, f"Gagal membuat proyek: {exc}")
        return self._json({"ok": True, **{k: v for k, v in info.items() if k != "manifest"},
                           "slug": info["slug"],
                           "manifest": os.path.relpath(info["manifest"], repo_root())})

    # ---------------------------------------------------------- model 3D ---
    def _opt_flags(self, src: Dict) -> Dict:
        def flag(name, default=True):
            v = src.get(name)
            if v is None:
                return default
            if isinstance(v, str):
                return v.lower() not in ("0", "false", "no", "")
            return bool(v)
        return {
            "roof": flag("roof", False),
            "ceiling": flag("ceiling", False),
            "furniture": flag("furniture", True),
            "structure": flag("structure", True),
            "rebar": flag("rebar", True),
            "mep": flag("mep", True),
            "electrical": flag("electrical", True),
            "plumbing": flag("plumbing", True),
            "piping": flag("piping", True),
            "humans": flag("humans", True),
            "labels": flag("labels", True),
            "door_leaf": flag("door_leaf", True),
            "window_glass": flag("window_glass", True),
            "wall_skin": flag("wall_skin", False),
        }

    def _specs_of_project(self, slug: str) -> Dict:
        """Cari spec denah, struktur, dan piping dari manifest proyek."""
        from ..core.project import load_manifest
        manifest = os.path.join(projects_dir(), slug, "project.json")
        data = load_manifest(manifest)
        root = repo_root()
        out = {"spec": None, "struktur": None, "piping": None, "manifest": data}
        for m in data.get("modules") or []:
            kind = str(m.get("kind", "")).lower()
            rel = m.get("spec") or ""
            if not rel:
                continue
            path = rel if os.path.isabs(rel) else os.path.join(root, rel.replace("./", ""))
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as fh:
                spec = json.load(fh)
            if kind == "struktur":
                out["struktur"] = spec
            elif kind == "piping":
                out["piping"] = spec
            if out["spec"] is None and spec.get("walls"):
                out["spec"] = spec
        return out

    def _model3d_project(self, query: Dict):
        from ..core import model3d
        slug = (query.get("project") or query.get("slug") or [""])[0].strip()
        if not slug:
            return self._error(400, "Parameter 'project' wajib diisi.")
        try:
            specs = self._specs_of_project(slug)
        except Exception as exc:                            # noqa: BLE001
            return self._error(404, f"Proyek '{slug}' tidak bisa dibaca: {exc}")
        spec = specs["spec"]
        if not spec:
            return self._error(422, f"Proyek '{slug}' tidak punya spec denah "
                                    f"(modul interior) — model 3D tidak bisa dibangun.")
        opts = self._opt_flags({k: (query.get(k) or [None])[0] for k in
                                ("roof", "ceiling", "furniture", "structure", "rebar",
                                 "mep", "electrical", "plumbing", "piping", "humans",
                                 "labels", "door_leaf", "window_glass", "wall_skin")})
        built = model3d.build_model(spec, struktur_spec=specs["struktur"],
                                    piping_spec=specs["piping"], opts=opts)
        model = built["model"]
        model["meta"]["project"] = slug
        return self._json({"ok": True, "model": model})

    def _model3d_post(self, body: Dict):
        from ..core import model3d
        spec = body.get("spec") or body.get("draft") or {}
        if not spec.get("walls"):
            return self._error(400, "Spec/draft kosong (tidak ada dinding).")
        opts = self._opt_flags(body)
        struktur_spec = body.get("struktur_spec")
        if not struktur_spec and body.get("structure", True):
            from ..core import struktur3d
            struktur_spec = struktur3d.default_struktur_spec(spec)
        built = model3d.build_model(spec, struktur_spec=struktur_spec,
                                    piping_spec=body.get("piping_spec"), opts=opts)
        return self._json({"ok": True, "model": built["model"]})

    def _model3d_export(self, body: Dict):
        """Tulis model lengkap (rb/dae/obj/svg/json) lalu kembalikan path-nya."""
        from ..core import model3d
        slug = "".join(ch if (ch.isalnum() or ch in "-_") else "-"
                       for ch in str(body.get("project") or body.get("slug") or "model")).strip("-")
        slug = slug or "model"
        opts = self._opt_flags(body)
        try:
            if body.get("project"):
                specs = self._specs_of_project(slug)
                spec = specs["spec"]
                struktur_spec = specs["struktur"]
                piping_spec = specs["piping"]
            else:
                spec = body.get("spec") or body.get("draft") or {}
                struktur_spec = body.get("struktur_spec")
                if not struktur_spec and opts.get("structure", True):
                    from ..core import struktur3d
                    struktur_spec = struktur3d.default_struktur_spec(spec)
                piping_spec = body.get("piping_spec")
        except Exception as exc:                              # noqa: BLE001
            return self._error(404, f"Proyek tidak bisa dibaca: {exc}")
        if not spec or not spec.get("walls"):
            return self._error(422, "Spec denah tidak tersedia — tidak ada yang bisa diekspor.")
        odir = os.path.join(out_dir(), "3d", slug)
        res = model3d.export(spec, odir, base=f"model-{slug}",
                             struktur_spec=struktur_spec,
                             piping_spec=piping_spec, opts=opts)
        files = {k: os.path.relpath(v, repo_root()) for k, v in res["files"].items()}
        return self._json({"ok": True, "files": files, "stats": res["stats"],
                           "warnings": []})

    def _denah_sample(self, query: Dict):
        """Sediakan denah contoh untuk mencoba alur tanpa mengunggah berkas."""
        from ..core import denah as dn
        candidates = [
            os.path.join(repo_root(), "hasil", "gambar", "denah-l1.dxf"),
            os.path.join(out_dir(), "denah-l1.dxf"),
        ]
        src = next((c for c in candidates if os.path.exists(c)), None)
        note = "denah contoh bawaan"
        if not src:
            # bangun DXF dari spec contoh supaya demo selalu tersedia
            from ..spec import load_spec
            from .. import dxf_out
            spec = load_spec(os.path.join(repo_root(), "spec", "example-project.json"))
            os.makedirs(out_dir(), exist_ok=True)
            src = os.path.join(out_dir(), "denah-contoh.dxf")
            dxf_out.write_plan(spec, src)
            note = "DXF dibuat dari spec contoh (spec/example-project.json)"
        with open(src, "rb") as fh:
            b64 = __import__("base64").b64encode(fh.read()).decode("ascii")
        return self._json({"ok": True, "filename": os.path.basename(src),
                           "data_b64": b64, "note": note,
                           "path": os.path.relpath(src, repo_root())})

    # ------------------------------------------------- editor spec visual --
    def _editor_load(self, query: Dict):
        from ..core import spec_editor as ed
        rel = (query.get("path") or [""])[0]
        try:
            data = ed.load_data(repo_root(), rel)
        except ed.SpecEditorError as exc:
            code = 404 if "tidak ditemukan" in str(exc.errors) else 400
            return self._json({"ok": False, "error": "; ".join(exc.errors),
                               "errors": exc.errors}, code)
        return self._json({"ok": True, "path": rel.replace("\\", "/"), "spec": data})

    def _editor_validate(self, body: Dict):
        from ..core import spec_editor as ed
        spec = body.get("spec")
        if not isinstance(spec, dict):
            return self._error(400, "'spec' wajib diisi (objek JSON).")
        rep = ed.validate_data(spec, repo_root())
        return self._json({"ok": True, **rep})

    def _editor_save(self, body: Dict):
        from ..core import spec_editor as ed
        spec = body.get("spec")
        if not isinstance(spec, dict):
            return self._error(400, "'spec' wajib diisi (objek JSON).")
        rep = ed.validate_data(spec, repo_root())
        if not rep["valid"]:
            return self._json({"ok": False,
                               "error": "Spec belum valid — perbaiki daftar kesalahan lalu simpan lagi.",
                               "errors": rep["errors"], "warnings": rep["warnings"]}, 422)
        path = str(body.get("path") or "")
        save_as = str(body.get("save_as") or body.get("slug") or "")
        if save_as and not path:
            rel = f"spec/projects/{_slugify(save_as)}.json"
        elif path:
            rel = path
        else:
            return self._error(400, "Tentukan tujuan simpan: 'path' atau 'save_as'.")
        try:
            res = ed.save_data(spec, repo_root(), rel,
                               overwrite=bool(body.get("overwrite")))
        except ed.SpecEditorError as exc:
            code = 409 if "sudah ada" in str(exc.errors) else 400
            return self._json({"ok": False, "error": "; ".join(exc.errors),
                               "errors": exc.errors}, code)
        return self._json({"ok": True, **res})

    def _project_detail(self, slug: str):
        manifest = os.path.join(projects_dir(), slug, "project.json")
        if not os.path.exists(manifest):
            return self._error(404, f"Proyek '{slug}' tidak ditemukan.")
        data = load_manifest(manifest)
        mods = []
        for m in data["modules"]:
            exists = os.path.exists(m["spec"])
            mods.append({"kind": m["kind"], "label": m["label"], "spec": m["spec_rel"],
                         "enabled": m["enabled"], "spec_exists": exists})
        with STATE_LOCK:
            last = LAST_RUNS.get(slug)
        return self._json({
            "ok": True,
            "project": {k: v for k, v in data.items() if not k.startswith("_")},
            "slug": slug,
            "modules": mods,
            "last_run": ({"totals": last["totals"], "at": last.get("at"),
                          "files": last.get("files", [])} if last else None),
        })

    def _run(self, body: Dict):
        slug = body.get("slug")
        if not slug:
            return self._error(400, "Parameter 'slug' wajib diisi.")
        manifest = os.path.join(projects_dir(), slug, "project.json")
        if not os.path.exists(manifest):
            return self._error(404, f"Proyek '{slug}' tidak ditemukan.")

        only = body.get("modules") or None
        if only is not None and not isinstance(only, list):
            return self._error(400, "'modules' harus berupa list kode modul.")

        policy = body.get("cost_policy") or {}
        data = None
        if policy:
            data = load_manifest(manifest)
            for k in ("overhead_pct", "contingency_pct", "ppn_pct", "rounding"):
                if k in policy:
                    try:
                        data["cost_policy"][k] = float(policy[k])
                    except (TypeError, ValueError):
                        return self._error(400, f"Nilai '{k}' harus angka.")

        if data is not None:
            from ..core.project import save_manifest
            tmp_dir = os.path.join(projects_dir(), slug)
            save_manifest(data, os.path.join(tmp_dir, "project.json"))
            # jalankan dari data yang sudah diperbarui
            data = load_manifest(os.path.join(tmp_dir, "project.json"))

        t_start = __import__("time").time()
        result = run_project(manifest, out_dir(), only=only, write_xlsx=True, quiet=True)
        report = result["report"]

        from ..modules import get_module
        cost_by_kind = {d["discipline"]: d for d in report["by_discipline"]}

        def _info(kind):
            try:
                i = get_module(kind).INFO
                return {"group": i.group, "version": i.version,
                        "provides": i.provides, "requires": i.requires,
                        "icon": i.icon, "description": i.description}
            except KeyError:
                return {"group": "", "version": "", "provides": {}, "requires": [],
                        "icon": "", "description": ""}

        payload = {
            "ok": True,
            "slug": slug,
            "elapsed_s": result["elapsed_s"],
            "project": result["project"],
            "totals": report["totals"],
            "by_discipline": report["by_discipline"],
            "by_group": report["by_group"],
            "by_group_all": report["by_group_all"],
            "items": report["detail"],
            "errors": report["errors"],
            "warnings": report["warnings"],
            "modules": [{
                "kind": r.kind, "label": r.label, "ok": r.ok, "summary": r.summary,
                "errors": r.errors, "warnings": r.warnings,
                "quantities": len(r.quantities), "elements": len(r.elements),
                "extras": {k: v for k, v in r.extras.items() if k != "sheets"},
                "sheets": [s["title"] for s in r.extras.get("sheets", [])],
                "drawings": [os.path.relpath(d, repo_root()) for d in r.drawings],
                "provides": sorted(r.provides),
                "cost": round(cost_by_kind.get(r.kind, {}).get("amount", 0.0), 2),
                "share": cost_by_kind.get(r.kind, {}).get("share", 0.0),
                "info": _info(r.kind),
            } for r in result["results"]],
            "integration": result.get("integration", {}),
            "files": [os.path.relpath(f, repo_root()) for f in result["files"]],
            "xlsx": next((os.path.relpath(f, repo_root()) for f in result["files"]
                          if f.endswith(".xlsx") and os.path.basename(f).startswith("RAB-")
                          and slug in f), None),
        }
        with STATE_LOCK:
            LAST_RUNS[slug] = {**payload, "at": __import__("datetime").datetime.now().isoformat(timespec="seconds")}
        return self._json(payload)

    def _create_project(self, body: Dict):
        name = (body.get("name") or "").strip()
        if not name:
            return self._error(400, "Nama proyek wajib diisi.")
        slug = _slugify(body.get("slug") or name)
        target_dir = os.path.join(projects_dir(), slug)
        manifest = os.path.join(target_dir, "project.json")
        if os.path.exists(manifest) and not body.get("overwrite"):
            return self._error(409, f"Proyek '{slug}' sudah ada. Pilih nama lain atau kirim "
                                    f"overwrite=true.")

        modules = []
        for m in body.get("modules", []):
            kind = m.get("kind")
            spec = m.get("spec")
            if not kind or not spec:
                return self._error(400, "Setiap modul butuh 'kind' dan 'spec'.")
            modules.append({"kind": kind, "spec": spec,
                            "enabled": bool(m.get("enabled", True))})
        if not modules:
            return self._error(400, "Pilih minimal satu spesifikasi pekerjaan.")

        os.makedirs(target_dir, exist_ok=True)
        data = {
            "id": body.get("id") or f"PRJ-{slug[:12].upper()}",
            "name": name,
            "client": body.get("client", ""),
            "location": body.get("location", ""),
            "notes": body.get("notes", ""),
            "cost_policy": body.get("cost_policy") or {
                "overhead_pct": 8, "contingency_pct": 5, "ppn_pct": 11, "rounding": 1000},
            "modules": modules,
        }
        with open(manifest, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        return self._json({"ok": True, "slug": slug, "project": data})

    def _update_policy(self, body: Dict):
        slug = body.get("slug")
        if not slug:
            return self._error(400, "Parameter 'slug' wajib diisi.")
        manifest = os.path.join(projects_dir(), slug, "project.json")
        if not os.path.exists(manifest):
            return self._error(404, f"Proyek '{slug}' tidak ditemukan.")
        data = load_manifest(manifest)
        for k in ("overhead_pct", "contingency_pct", "ppn_pct", "rounding"):
            if k in (body.get("cost_policy") or {}):
                data["cost_policy"][k] = float(body["cost_policy"][k])
        from ..core.project import save_manifest
        save_manifest(data, manifest)
        return self._json({"ok": True, "cost_policy": data["cost_policy"]})


# ---------------------------------------------------------------- server ----

def serve(host: str = "0.0.0.0", port: int = 8080, open_browser: bool = False):
    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f"http://127.0.0.1:{port}"
    print("=" * 68)
    print("  AUTOGEN RAB - Aplikasi multi-disiplin")
    print("=" * 68)
    print(f"  Root repo : {repo_root()}")
    print(f"  Proyek    : {projects_dir()}")
    print(f"  Output    : {out_dir()}")
    print(f"  Server    : {url}  (bind {host}:{port})")
    print("  Ctrl+C untuk berhenti.")
    print("=" * 68)
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n  Server dihentikan.")
    finally:
        httpd.server_close()


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Aplikasi web RAB multi-disiplin")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT") or 8080),
                    help="Port dengar (default: env PORT atau 8080)")
    ap.add_argument("--open", action="store_true", help="buka browser otomatis")
    args = ap.parse_args(argv)
    serve(args.host, args.port, args.open)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""
autogen.cli
-----------
Antarmuka baris perintah.

  python -m autogen.cli build    --spec spec/example-project.json --out out
  python -m autogen.cli render   --spec spec/example-project.json --png out/denah.png
  python -m autogen.cli ingest   --input inbox/denah-klien.pdf --plot-scale 100 --out out/draft.spec.json
  python -m autogen.cli validate --spec spec/example-project.json
  python -m autogen.cli bim      --spec spec/example-project.json --out out/bim-elements.json
  python -m autogen.cli demo
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Dict, List, Optional

from . import boq, dxf_out, ingest_common
from .spec import Spec, SpecError, load_spec


# ---------------------------------------------------------------- util print ---

def rp(v: float) -> str:
    return "Rp " + f"{v:,.0f}".replace(",", ".")


def _print_report(report: Dict, spec: Spec) -> None:
    t = report["totals"]
    print(f"\n  {spec.meta.get('name', 'Proyek')}")
    print(f"  {'-' * 62}")
    print(f"  Luas net          : {t['area_m2']:.2f} m2")
    print(f"  Elemen BIM        : {t['n_elements']}")
    print(f"  Item RAB          : {t['n_items']}")
    print(f"  Subtotal          : {rp(t['subtotal'])}")
    print(f"  Overhead & profit : {rp(t['overhead'])}")
    print(f"  Kontingensi       : {rp(t['contingency'])}")
    print(f"  PPN               : {rp(t['ppn'])}")
    print(f"  GRAND TOTAL       : {rp(t['grand_total_rounded'])}")
    print(f"  Biaya per m2      : {rp(t['per_m2'])}")
    print(f"  {'-' * 62}")
    for g in report["by_group"]:
        share = g["amount"] / t["subtotal"] * 100 if t["subtotal"] else 0
        print(f"  {g['group']}  {g['group_name'][:38]:<40}{rp(g['amount']):>16}  {share:5.1f}%")
    if report["warnings"]:
        print("\n  PERINGATAN:")
        for w in report["warnings"]:
            print(f"   - {w}")


# ----------------------------------------------------------------- commands ---

def cmd_validate(args) -> int:
    spec = load_spec(args.spec, args.rates)
    errs = spec.validate()
    print(f"  {spec.summary()}")
    if errs:
        print("\n  ERROR:")
        for e in errs:
            print(f"   x {e}")
        return 1
    print("  Spec valid.")
    for w in spec.warnings:
        print(f"   ! {w}")
    return 0


def cmd_build(args) -> int:
    spec = load_spec(args.spec, args.rates)
    errs = spec.validate()
    if errs:
        print("  Spec tidak valid, perbaiki dulu:")
        for e in errs:
            print(f"   x {e}")
        return 1

    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    report = boq.compute_report(spec)
    _print_report(report, spec)

    made = build_outputs(spec, out_dir, report=report, png=args.png,
                         no_xlsx=args.no_xlsx, no_dxf=args.no_dxf, no_json=args.no_json)

    print("\n  File dihasilkan:")
    for p in made:
        size = os.path.getsize(p) / 1024.0
        print(f"   - {p}  ({size:,.0f} KB)")
    return 0


def build_outputs(spec, out_dir: str, *, report=None, png: bool = False,
                  no_xlsx: bool = False, no_dxf: bool = False,
                  no_json: bool = False) -> List[str]:
    """Hasilkan semua berkas interior untuk satu spec. Dipakai CLI & modul."""
    os.makedirs(out_dir, exist_ok=True)
    if report is None:
        report = boq.compute_report(spec)

    made: List[str] = []
    slug = _slug(spec.meta.get("name", "proyek"))

    if not no_xlsx:
        path = os.path.join(out_dir, f"RAB-{slug}.xlsx")
        from .xlsx_out import write_rab
        made.append(write_rab(spec, report, path))

    if not no_dxf:
        for level in spec.levels:
            lid = level["id"]
            made.append(dxf_out.write_plan(spec, os.path.join(out_dir, f"denah-{lid.lower()}.dxf"), lid))
            made.append(dxf_out.write_ceiling_plan(
                spec, os.path.join(out_dir, f"plafon-{lid.lower()}.dxf"), lid))
        made.append(dxf_out.write_schedules(spec, os.path.join(out_dir, "jadwal-dan-rekap.dxf")))

    if png:
        from .render import render_plan
        for level in spec.levels:
            lid = level["id"]
            made.append(render_plan(spec, os.path.join(out_dir, f"denah-{lid.lower()}.png"),
                                    lid, mm_per_px=20))

    # JSON untuk dikonsumsi ekstensi SketchUp / sistem lain
    if not no_json:
        bim_path = os.path.join(out_dir, "bim-elements.json")
        with open(bim_path, "w", encoding="utf-8") as fh:
            json.dump({
                "project": spec.meta,
                "totals": report["totals"],
                "elements": report["elements"],
                "boq_detail": report["detail"],
            }, fh, ensure_ascii=False, indent=2, default=str)
        made.append(bim_path)
    return made


def cmd_render(args) -> int:
    spec = load_spec(args.spec, args.rates)
    from .render import render_plan
    path = render_plan(spec, args.png, args.level, mm_per_px=args.mm_per_px,
                       noise=args.noise, rotate_deg=args.rotate)
    print(f"  PNG: {path}")
    return 0


def cmd_ingest(args) -> int:
    src = args.input
    ext = os.path.splitext(src)[1].lower()
    preview = args.preview

    if ext in (".dxf",):
        from . import ingest_dxf as mod
        result = mod.ingest(src, scale_factor=args.scale_factor,
                            layer_include=args.layers, preview_path=preview,
                            min_len_mm=args.min_len)
    elif ext in (".pdf",):
        if not args.render_pdf:
            from . import ingest_pdf as mod
            result = mod.ingest(src, plot_scale=args.plot_scale, scale=args.mm_per_pt,
                                page_no=args.page, preview_path=preview, min_len_mm=args.min_len)
        else:
            from . import ingest_pdf, ingest_raster
            tmp = os.path.join(os.path.dirname(args.out) or ".", "_pdf_page.png")
            ingest_pdf.render_page_to_png(src, tmp, page_no=args.page, dpi=args.dpi)
            scale = args.scale or (args.calibrate_width / float(_img_width(tmp))
                                   if args.calibrate_width else 20.0)
            result = ingest_raster.ingest(tmp, scale=scale, preview_path=preview,
                                          min_len_mm=args.min_len)
            result["report"]["rendered_from_pdf"] = tmp
    elif ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"):
        from . import ingest_raster as mod
        known = None
        if args.known_len:
            px, mm = args.known_len.split(":")
            known = (float(px), float(mm))
        result = mod.ingest(src, scale=args.scale, known_len=known,
                            calibrate_width=args.calibrate_width,
                            preview_path=preview, min_len_mm=args.min_len)
    else:
        print(f"  Format tidak didukung: {ext}")
        return 2

    score = ingest_common.confidence(result["report"], result["rooms"])
    draft = ingest_common.build_draft_spec(
        result["walls"], result["rooms"],
        source=src, scale_mm_per_px=result["scale"],
        project_name=args.project_name,
        report={**result["report"], "confidence": score})

    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(draft, fh, ensure_ascii=False, indent=2)

    print(f"\n  Sumber            : {src}")
    print(f"  Dinding terdeteksi: {len(result['walls'])}")
    print(f"  Ruang terdeteksi  : {len(result['rooms'])}")
    for k, v in result["report"].items():
        if k in ("source", "preview"):
            continue
        print(f"    {k:<18}: {v}")
    print(f"  Skor keyakinan    : {score['score']} / 1.00")
    for n in score["notes"]:
        print(f"   ! {n}")
    print(f"\n  Draft spec: {args.out}")
    if preview:
        print(f"  Preview   : {preview}")
    print("\n  Langkah berikutnya (WAJIB): buka draft, beri nama ruang, tambahkan")
    print("  pintu/jendela, pilih finishing, lalu jalankan `autogen build`.")
    return 0


def _img_width(path: str) -> int:
    import cv2
    return cv2.imread(path, cv2.IMREAD_UNCHANGED).shape[1]


def cmd_bim(args) -> int:
    spec = load_spec(args.spec, args.rates)
    report = boq.compute_report(spec)
    payload = {
        "meta": {"generator": "interior-autogen", "spec": spec.path,
                 "rates": spec.rates_path, "unit": "mm"},
        "project": spec.meta,
        "totals": report["totals"],
        "elements": report["elements"],
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, default=str)
    print(f"  {len(report['elements'])} elemen BIM -> {args.out}")
    return 0


def cmd_demo(args) -> int:
    """Jalankan pipeline penuh: build -> render PNG -> ingest ulang (uji balik)."""
    root = args.root
    spec_path = args.spec if os.path.isabs(args.spec) else os.path.join(root, args.spec)
    out_dir = os.path.join(root, "out")
    os.makedirs(out_dir, exist_ok=True)

    print("\n[1/3] Build seluruh deliverable dari spec...")
    ns = argparse.Namespace(spec=spec_path, rates=None, out=out_dir, no_xlsx=False,
                            no_dxf=False, no_json=False, png=True)
    rc = cmd_build(ns)
    if rc:
        return rc

    print("\n[2/3] Render PNG denah (untuk verifikasi & uji balik image-ingest)...")
    spec = load_spec(spec_path)
    from .render import render_plan
    png = os.path.join(out_dir, "uji-denah-scan.png")
    render_plan(spec, png, mm_per_px=20, noise=6, rotate_deg=0)
    print(f"   - {png}")

    print("\n[3/3] UJI BALIK: baca PNG itu kembali -> draft spec...")
    from . import ingest_raster
    res = ingest_raster.ingest(png, scale=20.0,
                               preview_path=os.path.join(out_dir, "uji-ingest-preview.png"))
    score = ingest_common.confidence(res["report"], res["rooms"])
    draft = ingest_common.build_draft_spec(res["walls"], res["rooms"], source=png,
                                          scale_mm_per_px=20.0,
                                          project_name="Uji Balik Raster",
                                          report={**res["report"], "confidence": score})
    draft_path = os.path.join(out_dir, "uji-draft.spec.json")
    with open(draft_path, "w", encoding="utf-8") as fh:
        json.dump(draft, fh, ensure_ascii=False, indent=2)

    orig_area = spec.floor_area_total()
    det_area = sum(r["area_m2"] for r in res["rooms"])
    print(f"   ruang asli   {len(spec.rooms)} -> terdeteksi {len(res['rooms'])}")
    print(f"   pintu        {sum(1 for o in spec.openings if o.get('kind')=='door')} -> "
          f"terdeteksi {sum(1 for o in draft['openings'])}")
    print(f"   dinding asli {len(spec.walls)} -> terdeteksi {len(res['walls'])}")
    print(f"   luas asli    {orig_area:.1f} m2 -> terdeteksi {det_area:.1f} m2 "
          f"(akurasi {det_area / orig_area * 100:.0f}%)")
    print(f"   skor keyakinan {score['score']}")
    print(f"   draft: {draft_path}")
    return 0


def _slug(text: str) -> str:
    keep = [c if c.isalnum() else "-" for c in text]
    slug = "".join(keep).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug[:48] or "proyek"


# -------------------------------------------------------------------- parser ---

def cmd_modules(args) -> int:
    from .core.pipeline import available_modules
    import glob
    root = _repo_root()
    print("\n  MODUL DISIPLIN TERSEDIA\n")
    for m in available_modules():
        print(f"  {m['icon']}  {m['kind']:<10} {m['label']}  [{m.get('group', '-')} v{m.get('version', '-')}]")
        print(f"      {m['description']}")
        print(f"      keluaran: {', '.join(m['outputs'])}")
        if m.get("provides"):
            print(f"      port keluar: {', '.join(m['provides'])}"
                  + (f"  | butuh: {', '.join(m['requires'])}" if m.get("requires") else ""))
        if m["notes"]:
            print(f"      catatan : {m['notes'][0]}")
        print()
    rates = sorted(glob.glob(os.path.join(root, "spec", "rates", "*.json")))
    print(f"  Kartu harga ({len(rates)}):")
    for r in rates:
        print(f"   - {os.path.relpath(r, root)}")
    print(f"\n  Proyek contoh: {len(glob.glob(os.path.join(root, 'projects', '*', 'project.json')))}")
    return 0


def cmd_rab(args) -> int:
    from .core.pipeline import run_project
    from .core.rab import summarize_text
    manifest = args.project
    if not os.path.exists(manifest):
        print(f"  Manifest tidak ditemukan: {manifest}")
        return 1
    print(f"\n  RAB MULTI-DISIPLIN: {manifest}")
    result = run_project(manifest, args.out, only=args.only or None,
                         write_xlsx=not args.no_xlsx, quiet=False)
    report = result["report"]
    print()
    for d in report["by_discipline"]:
        print(f"  {d['label'][:44]:<46} {d['items']:>4} item")
    print()
    print(summarize_text(report))
    for err in report["errors"]:
        print(f"  x {err}")
    integ = result.get("integration", {})
    print(f"\n  Integrasi lintas modul: {integ.get('n_links', 0)} tautan "
          f"dari {integ.get('n_ports', 0)} port data bersama.")
    for w in integ.get("warnings", []):
        print(f"  ! {w}")
    print(f"\n  Selesai dalam {result['elapsed_s']} detik. Berkas:")
    for f in result["files"]:
        print(f"   - {f}")
    return 0 if not report["errors"] else 2


def cmd_integrasi(args) -> int:
    """Cetak model proyek bersama + jejak audit turunan lintas modul."""
    from .core.pipeline import run_project
    manifest = args.project
    if not os.path.exists(manifest):
        print(f"  Manifest tidak ditemukan: {manifest}")
        return 1
    result = run_project(manifest, args.out, write_xlsx=False, quiet=True)
    integ = result["integration"]
    model = integ.get("model", {})
    print("\n  MODEL PROYEK BERSAMA")
    for k in ("building_name", "floors", "room_count", "floor_area_m2", "wet_rooms",
              "roof_area_m2", "facade_perimeter_m", "source"):
        if model.get(k) not in (None, ""):
            print(f"    {k:<20} {model[k]}")
    print("\n  KONTRAK PORT")
    for p in integ["ports"]:
        pemakai = ", ".join(p["consumers"]) or "-"
        print(f"    {p['port']:<18} {p['provider']:<16} -> {pemakai}")
    print(f"\n  JEJAK AUDIT ({integ['n_links']} tautan)")
    for e in integ["events"]:
        print(f"    [{e['confidence']:<6}] {e['source']:<16} -> {e['target']:<11} "
              f"{e['qty']:>9,.1f} {e['unit']}")
        print(f"             {e['rule']}")
        print(f"             {e['detail']}")
    for w in integ["warnings"] + result["report"]["warnings"]:
        print(f"  ! {w}")
    print()
    return 0


def cmd_serve(args) -> int:
    from .app.server import serve
    serve(host=args.host, port=args.port, open_browser=args.open)
    return 0


def _repo_root() -> str:
    from .core.project import find_repo_root
    return find_repo_root(os.getcwd())


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="autogen",
        description="Generator interior: spec 2D -> SketchUp 3D + BIM/IFC + RAB + gambar DXF")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_common(sp):
        sp.add_argument("--spec", default="spec/example-project.json")
        sp.add_argument("--rates", default=None)

    sp = sub.add_parser("build", help="Hasilkan XLSX RAB, DXF gambar, JSON BIM dari spec")
    add_common(sp)
    sp.add_argument("--out", default="out")
    sp.add_argument("--png", action="store_true", help="sekalian render PNG denah")
    sp.add_argument("--no-xlsx", action="store_true")
    sp.add_argument("--no-dxf", action="store_true")
    sp.add_argument("--no-json", action="store_true")
    sp.set_defaults(func=cmd_build)

    sp = sub.add_parser("validate", help="Validasi spec + kartu harga")
    add_common(sp)
    sp.set_defaults(func=cmd_validate)

    sp = sub.add_parser("render", help="Render denah ke PNG")
    add_common(sp)
    sp.add_argument("--png", default="out/denah.png")
    sp.add_argument("--level", default=None)
    sp.add_argument("--mm-per-px", type=float, default=20.0)
    sp.add_argument("--noise", type=float, default=0.0)
    sp.add_argument("--rotate", type=float, default=0.0)
    sp.set_defaults(func=cmd_render)

    sp = sub.add_parser("ingest", help="Baca denah (DXF/PDF/raster) -> draft spec")
    sp.add_argument("--input", required=True)
    sp.add_argument("--out", default="out/draft.spec.json")
    sp.add_argument("--preview", default="out/ingest-preview.png")
    sp.add_argument("--scale", type=float, default=None, help="mm per piksel (raster)")
    sp.add_argument("--known-len", default=None, help="kalibrasi: px:mm, mis. 400:8000")
    sp.add_argument("--calibrate-width", type=float, default=None, help="lebar gambar = X mm")
    sp.add_argument("--plot-scale", type=float, default=100.0, help="skala plot PDF (1:100)")
    sp.add_argument("--mm-per-pt", dest="mm_per_pt", type=float, default=None)
    sp.add_argument("--render-pdf", action="store_true", help="PDF scan -> render dulu ke raster")
    sp.add_argument("--dpi", type=int, default=300)
    sp.add_argument("--page", type=int, default=0)
    sp.add_argument("--layers", default=None, help="regex layer yang dipakai (DXF)")
    sp.add_argument("--scale-factor", type=float, default=1.0, help="faktor unit DXF (m->mm = 1000)")
    sp.add_argument("--min-len", type=float, default=400.0, help="panjang minimum dinding (mm)")
    sp.add_argument("--project-name", default="Draft Otomatis")
    sp.set_defaults(func=cmd_ingest)

    sp = sub.add_parser("bim", help="Export daftar elemen BIM ke JSON (feed SketchUp/IFC)")
    add_common(sp)
    sp.add_argument("--out", default="out/bim-elements.json")
    sp.set_defaults(func=cmd_bim)


    sp = sub.add_parser("modules", help="Daftar modul disiplin + kartu harga yang tersedia")
    sp.set_defaults(func=cmd_modules)

    sp = sub.add_parser("rab", help="RAB detail multi-disiplin dari manifest proyek")
    sp.add_argument("--project", required=True, help="projects/<slug>/project.json")
    sp.add_argument("--out", default="out")
    sp.add_argument("--only", nargs="*", default=None,
                    help="batasi modul, mis. --only struktur jalan")
    sp.add_argument("--no-xlsx", action="store_true")
    sp.set_defaults(func=cmd_rab)

    sp = sub.add_parser("integrasi",
                        help="Tampilkan model bersama + jejak audit integrasi antar-modul")
    sp.add_argument("--project", required=True, help="Path manifest proyek")
    sp.add_argument("--out", default="out/integrasi", help="Folder keluaran sementara")
    sp.set_defaults(func=cmd_integrasi)

    sp = sub.add_parser("serve", help="Jalankan aplikasi web RAB (browser)")
    sp.add_argument("--host", default="0.0.0.0")
    sp.add_argument("--port", type=int, default=int(os.environ.get("PORT") or 8080),
                    help="Port dengar (default: env PORT atau 8080)")
    sp.add_argument("--open", action="store_true")
    sp.set_defaults(func=cmd_serve)

    sp = sub.add_parser("demo", help="Pipeline penuh + uji balik raster")
    sp.add_argument("--root", default=".")
    sp.add_argument("--spec", default="spec/example-project.json")
    sp.set_defaults(func=cmd_demo)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except SpecError as exc:
        print(f"\n  GAGAL: {exc}")
        return 1
    except FileNotFoundError as exc:
        print(f"\n  FILE TIDAK ADA: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

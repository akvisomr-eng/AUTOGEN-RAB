#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# tools/make_all.sh - jalankan seluruh pipeline dari nol:
#   1. validasi spec                     5. RAB multi-disiplin (semua proyek)
#   2. build RAB + DXF + PNG (interior)  6. uji balik ingest
#   3. tes Python & Ruby                 7. paket .rbz
#   4. daftar modul & kartu harga
# ---------------------------------------------------------------------------
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SPEC="${1:-$ROOT/spec/example-project.json}"
OUT="$ROOT/out"

echo "== 1. Validasi spec =="
cd "$ROOT/python"
python3 -m autogen.cli validate --spec "$SPEC"

echo
echo "== 2. Build RAB + gambar (interior) =="
python3 -m autogen.cli build --spec "$SPEC" --out "$OUT" --png

echo
echo "== 3a. Tes Python (interior + multi-disiplin + API) =="
python3 -m pytest tests -q

echo
echo "== 3b. Tes Ruby (mock SketchUp API) =="
cd "$ROOT"
ruby sketchup/test/run_mock_test.rb "$SPEC"

echo
echo "== 4. Modul disiplin & kartu harga =="
cd "$ROOT/python"
python3 -m autogen.cli modules | head -64

echo
echo "== 5. RAB multi-disiplin dari manifest proyek =="
for P in "$ROOT"/projects/*/project.json; do
  echo "--- $(basename "$(dirname "$P")")"
  python3 -m autogen.cli rab --project "$P" --out "$OUT/rab" | sed -n '2,10p;/GRAND TOTAL/p'
done

echo
echo "== 5b. Jejak integrasi lintas modul (demo-rumah-santoso) =="
python3 -m autogen.cli integrasi --project "$ROOT/projects/demo-rumah-santoso/project.json" | sed -n '1,40p'

echo
echo "== 5c. Denah -> model 3D (SketchUp) =="
python3 - <<'EOF'
import json, os
from autogen.core import denah
dxf = os.path.join(os.pardir, "hasil", "gambar", "denah-l1.dxf")
r = denah.ingest_drawing(dxf, project_name="Demo Denah ke 3D")
d = denah.apply_edits(r["draft"], {"human_verified": True, "verified_count": 7})
out = denah.to_3d(d, os.path.join(os.pardir, "hasil", "3d", "demo-denah"),
                  "denah-demo", {"furniture": True, "roof": True})
st = out["stats"]
print(f"  dinding {st['walls']} · ruang {st['floors']} · pintu {st['doors']} · "
      f"jendela {st['windows']} · furnitur {st['furniture']} · permukaan {st['faces']}")
print("  berkas:", ", ".join(os.path.basename(v) for v in out["files"].values()))
EOF
ruby -c "$ROOT/hasil/3d/demo-denah/denah-demo.rb"

echo
echo "== 5d. Model 3D lengkap: pondasi, pembesian, elektrikal, plumbing =="
python3 - <<'EOF'
import json, os
from autogen.core import denah, model3d, struktur3d
root = os.path.abspath(os.path.join(os.path.dirname(__file__) if "__file__" in dir() else ".", os.pardir))
dxf = os.path.join("..", "hasil", "gambar", "denah-l1.dxf")
r = denah.ingest_drawing(dxf, project_name="Rumah Klien - dari Denah DXF (otomatis)")
ids = [x["id"] for x in r["draft"]["rooms"]]
fungsi = ["living", "bedroom", "kitchen", "bathroom", "service", "bedroom", "bedroom"]
nama = ["Ruang Tamu", "Kamar Tidur 1", "Dapur & Ruang Makan", "Kamar Mandi",
        "Area Servis & Laundry", "Kamar Tidur 2", "Kamar Tidur Utama"]
d = denah.apply_edits(r["draft"], {
    "human_verified": True, "verified_count": len(ids),
    "room_names": {k: nama[i] for i, k in enumerate(ids)},
    "room_functions": {k: fungsi[i] for i, k in enumerate(ids)}})
spec = d
strspec = struktur3d.default_struktur_spec(d)
res = model3d.export(spec, os.path.join(os.pardir, "hasil", "3d", "demo-denah-klien-lengkap"),
                     "model-lengkap", struktur_spec=strspec,
                     opts={"roof": True, "furniture": True})
st = res["stats"]
print(f"  pondasi {st['footing']} · kolom {st['column']} · sloof {st['sloof']} · balok {st['beam']} · "
      f"garis besi {st['rebar_lines']}")
print(f"  MEP: {st['mep_solids']} alat + {st['mep_lines']} jalur · total {st['solids']} benda")
print("  berkas:", ", ".join(os.path.basename(v) for v in res["files"].values()))
EOF
ruby -c "$ROOT/hasil/3d/demo-denah-klien-lengkap/model-lengkap.rb"

echo
echo "== 5e. Payload Supabase (dry-run, tanpa kunci/jaringan) =="
cd "$ROOT"
python3 tools/sync_supabase.py --dry-run | python3 -c "
import json,sys
d=json.load(sys.stdin)
print('  proyek %d · item RAB %d · harga %d · AHSP %d · komponen %d · modul %d · model3d %d' % (
    len(d['projects']), d['rab_items'], d['price_library'], d['ahsp_templates'],
    d['ahsp_components'], d['modules_catalog'], d['model3d_runs']))
print('  sinkron sungguhan: SUPABASE_PUBLISHABLE_KEY=... python3 tools/sync_supabase.py')
"

echo
echo "== 6. Uji balik: DXF & raster =="
python3 -m autogen.cli ingest --input "$OUT"/denah-l1.dxf --out "$OUT/uji-draft-dxf.spec.json" \
        --preview "$OUT/uji-preview-dxf.png" | tail -12
python3 -m autogen.cli demo --root "$ROOT" | tail -8

echo
echo "== 7. Paket ekstensi .rbz =="
cd "$ROOT"
ruby tools/build_rbz.rb

echo
echo "SELESAI. Hasil permanen: $ROOT/hasil  (sementara: $OUT, $ROOT/dist)"
echo "Aplikasi web: cd python && python3 -m autogen.cli serve --port 8080"

# ---------------------------------------------------------------------------
# 8. Kumpulkan hasil ke folder permanen `hasil/`
#    (folder out/ dan dist/ bersifat sementara: sering dibersihkan / tidak
#     ikut tersimpan bila repo di-snapshot)
# ---------------------------------------------------------------------------
echo
echo "== 8. Kumpulkan hasil ke hasil/ =="
mkdir -p "$ROOT/hasil/rab" "$ROOT/hasil/gambar"
rm -f "$ROOT/hasil/rab/"*.xlsx "$ROOT/hasil/rab/"*.json "$ROOT/hasil/gambar/"*
for P in "$ROOT"/projects/*/project.json; do
  S="$(basename "$(dirname "$P")")"
  cp -f "$OUT/rab/$S/RAB-$S.xlsx" "$ROOT/hasil/rab/" 2>/dev/null || true
  cp -f "$OUT/rab/$S/rab-summary.json" "$ROOT/hasil/rab/rab-summary-$S.json" 2>/dev/null || true
  find "$OUT/rab/$S" -name "*.dxf" -o -name "*.nc" | while read -r f; do
    cp -f "$f" "$ROOT/hasil/gambar/$S-$(basename "$f")" 2>/dev/null || true
  done
done
cp -f "$OUT/denah-l1.dxf" "$OUT/plafon-l1.dxf" "$OUT/jadwal-dan-rekap.dxf" "$ROOT/hasil/gambar/" 2>/dev/null || true
cp -f "$OUT/denah-l1.png" "$OUT/uji-preview-dxf.png" "$ROOT/hasil/gambar/" 2>/dev/null || true
cp -f "$ROOT/dist/interior_autogen-0.1.0.rbz" "$ROOT/hasil/" 2>/dev/null || true
echo "  $(ls "$ROOT/hasil/rab" | wc -l) berkas RAB, $(ls "$ROOT/hasil/gambar" | wc -l) berkas gambar"

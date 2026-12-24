# 09 — GitHub & Supabase: penggantian total dengan Python enterprise

Tanggal penerapan: **2026-12-21** (keputusan pemilik proyek: *"ganti semua file
baik yang ada di github dan supabase dengan kerjaan kita disini"*).

## Sifat penggantian

| Lokasi | Sebelumnya | Sekarang |
|---|---|---|
| GitHub `akvisomr-eng/AUTOGEN-RAB` (`main`) | Aplikasi web React/TypeScript | **Python enterprise `interior-autogen`** (repo ini persis apa adanya) |
| Supabase `AUTOGEN-RAB` (`aijsrcgibjevyczcuhea`, ap-southeast-1, PostgreSQL 17) | 11 tabel React (`projects`, `rab_sections`, `design_*`, …) | **8 tabel Python** di bawah, terisi hasil hitung workspace |

> Aplikasi React lama **tidak** lagi ada di `main` maupun di Supabase.
> Riwayatnya tetap bisa dilihat di GitHub pada commit/merge sebelum
> penggantian ini (force-push tidak menghapus reflog server seketika,
> tetapi jangan bergantung padanya untuk produksi).

## Skema Supabase baru

Migrasi: [`supabase/migrations/20261221101051_replace_with_python_enterprise_schema.sql`](../supabase/migrations/20261221101051_replace_with_python_enterprise_schema.sql)
(migration name `replace_with_python_enterprise_schema`).

| Tabel | Isi | Terisi |
|---|---|---|
| `projects` | Proyek + total RAB (subtotal, overhead, contingency, PPN, grand total), daftar modul, `cost_policy` | **6 proyek** |
| `rab_items` | Item RAB per proyek per disiplin — kode AHSP, uraian, satuan, volume, harga satuan, jumlah; `metadata` = item mentah | **459 item** |
| `price_library` | Pustaka harga Jatim dari `spec/rates/ahsp-*.json` (Bahan `Mxx` + Upah `Lxx`) | **224 baris** (kartu di repo kini 225 — menunggu sinkron ulang) |
| `ahsp_templates` | `work_items` AHSP per ratebook/disiplin | **117 baris** (di repo kini 119) |
| `ahsp_components` | Komponen tiap AHSP (koefisien per 1 satuan + snapshot harga) | **511 baris** (di repo kini 519) |
| `modules_catalog` | 10 modul disiplin (`INFO` dari `autogen.modules.*`): label, provides, requires, outputs | **10 baris** |
| `model3d_runs` | Ringkasan model 3D demo-denah-klien (stats + 6 preset kamera); geometri penuh tetap berkas di `hasil/3d/` | **1 baris** (161 benda, 12 footplat, 29 kolom, 522 garis besi, 56 alat MEP) |
| `sync_log` | Log tiap sinkronisasi workspace → Supabase | 7 baris (6 proyek + 1 ringkasan) |

Grand total per proyek di Supabase sama persis dengan `hasil/rab/rab-summary-*.json`:

| Proyek | Item | Grand total |
|---|---:|---:|
| demo-denah-klien | 88 | Rp 284.724.000 |
| demo-fasad-masjid | 39 | Rp 136.591.000 |
| demo-jalan-jembatan | 38 | Rp 11.325.904.000 |
| demo-pabrik-utilitas | 35 | Rp 220.686.000 |
| demo-ruko-mastrip | 118 | Rp 811.999.000 |
| demo-rumah-santoso | 141 | Rp 543.057.000 |

## Sinkronisasi ulang (setiap kali RAB berubah)

```bash
# 1) hitung ulang RAB + builds (atau make_all.sh)
bash tools/make_all.sh

# 2) cek payload tanpa jaringan/kunci
python3 tools/sync_supabase.py --dry-run

# 3) sinkron sungguhan — hanya kunci publishable/anon, dari env, jangan di-commit
SUPABASE_PUBLISHABLE_KEY=sb_publishable_xxxxx python3 tools/sync_supabase.py
# laporan tertulis di hasil/supabase-sync-report.json
```

Di **PowerShell** / **CMD** Windows, langkah 3 saja yang beda sintaks env-nya:

```powershell
$env:SUPABASE_PUBLISHABLE_KEY = "sb_publishable_xxxxx"
python tools\sync_supabase.py
```

```cmd
set SUPABASE_PUBLISHABLE_KEY=sb_publishable_xxxxx
python tools\sync_supabase.py
```

Skrip bersifat *replace-per-project*: item RAB proyek lama dihapus lalu
diisi ulang dari summary terbaru, harga/AHSP di-upsert per `(ratebook_id, code)`,
dan setiap run tercatat di `sync_log`. Tes payload (tanpa jaringan) ada di
`python/tests/test_supabase_sync.py` (8 tes; total suite 146 tes).

## Keamanan — baca ini

1. **Kunci `service_role` JANGAN pernah** masuk repo, `.env` yang ter-commit,
   atau kode klien/browser. Skrip di repo ini hanya menerima kunci
   *publishable/anon* dari variabel lingkungan.
   Dashboard menampilkan statusnya lewat `GET /api/supabase/status`
   (pill "Supabase ✓ …" di header) — endpoint itu hanya mengembalikan
   flag terkonfigurasi + jumlah baris per tabel, **bukan** nilai kuncinya.
2. Kunci publishable memang dirancang untuk publik; keamanan data diatur **RLS**.
   Saat ini kebijakan RLS masih permisif untuk `anon` + `authenticated`
   (mode demo, sama seperti skema lama). **Sebelum produksi, ketatkan**
   misalnya menjadi `owner_id = auth.uid()` per baris.
3. `.gitignore` mengabaikan `.env` (selain `.env.example` berisi placeholder),
   `out/`, `dist/`, dan cache. Folder `hasil/` **sengaja ikut ter-commit**
   karena berisi deliverable permanen (RAB, DXF, model 3D, screenshot).

## GitHub

Remote: `https://github.com/akvisomr-eng/AUTOGEN-RAB.git`, branch `main`
diganti total (riwayat tidak nyambung → push pertama harus `--force`).
Jalankan di **CMD** atau **PowerShell** Windows — pilih salah satu.

Cara termudah: unduh berkas `hasil/AUTOGEN-RAB-main.bundle` dari workspace
ke folder `Downloads`, lalu buka CMD/PowerShell dan jalankan:

**PowerShell:**

```powershell
cd $env:USERPROFILE\Downloads
git clone .\AUTOGEN-RAB-main.bundle AUTOGEN-RAB
cd .\AUTOGEN-RAB
git remote add origin https://github.com/akvisomr-eng/AUTOGEN-RAB.git
git push --force origin main
```

**CMD:**

```cmd
cd %USERPROFILE%\Downloads
git clone AUTOGEN-RAB-main.bundle AUTOGEN-RAB
cd AUTOGEN-RAB
git remote add origin https://github.com/akvisomr-eng/AUTOGEN-RAB.git
git push --force origin main
```

Begitu push pertama masuk, GitHub Actions langsung menjalankan workflow
`.github/workflows/python-tests.yml` (*Tes Python (pytest)*): memasang
dependensi dari `python/requirements.txt` + Ruby, lalu menjalankan **117
tes**. Check hijau pada commit/PR = semua tes lulus. Workflow GitHub Pages
lama tidak ikut terbawa — repo Python ini tidak punya `pages.yml`, jadi
deployment Pages aplikasi React berhenti (memang digantikan sesuai
keputusan ganti total di atas).

Push pertama akan membuka jendela login GitHub (browser / Git Credential
Manager) — selesaikan loginnya, jangan ditutup. Token **jangan** dikirim
lewat chat/obrolan. Setelah selesai, cek `git log --oneline -1` harus
menunjukkan commit *"Replace with Python enterprise AutoGen RAB"*.

Sudah punya salinan folder repo ini di mesin Anda? Cukup dua baris
ini dari dalam folder tersebut (CMD maupun PowerShell sama):

```cmd
git remote add origin https://github.com/akvisomr-eng/AUTOGEN-RAB.git
git push --force origin main
```

> Lewati baris `git remote add` jika pesan error-nya menyebut remote
> `origin` sudah ada — berarti remote sudah terpasang, langsung push saja.

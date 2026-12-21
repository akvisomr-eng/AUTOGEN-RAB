# AUTOGEN-RAB

**Generator Rencana Anggaran Biaya (RAB) / HPS** — buat RAB dari BoQ manual, template AHSP,
import Excel/CSV, dan pustaka harga, lalu export ke Excel/CSV atau cetak PDF formal.

Dibangun untuk semua segmen sekaligus:

| Segmen | Pemakaian |
|---|---|
| Kontraktor / konsultan | RAB penawaran: BoQ manual + draf dari AHSP, jasa & PPN |
| Instansi / PPK | Rekap HPS dengan tanda tangan pembuat/pemeriksa/penyetuju |
| Mahasiswa / praktisi | Belajar AHSP: koefisien bahan–upah–alat terlihat per komponen |
| Umum / pemilik rumah | Estimasi biaya bangun rumah tipe sederhana |

## Fitur (semua jalur dikerjakan paralel)

1. **Dashboard multi-proyek** — KPI total proyek & nilai RAB, proyek terakhir, grafik status, status Supabase + tombol sinkronisasi.
2. **Proyek & RAB (BoQ manual)** — proyek CRUD + duplikat; seksi/divisi; item (uraian, satuan, volume, harga satuan) bisa disunting inline; ambil harga dari pustaka; rekap per seksi + bobot; jasa, contingency, PPN yang dapat diatur; **terbilang** otomatis.
3. **Generator AHSP** — 39 template contoh mencakup semua bidang teknis: persiapan, pondasi (batu kali & telapak), konstruksi/struktur baja, sipil & drainase, jalan, jembatan, plumbing & sanitasi, electrical & ELV, mekanikal/HVAC, interior, eksterior & fasad, GRC (Glass Fibre Reinforced Cement), atap & waterproofing, dan taman & lanskap — dengan komponen Bahan/Upah/Alat yang **bisa diedit koefisien & harganya**; buat AHSP kustom sendiri; hasil AHSP bisa langsung dimasukkan ke RAB proyek beserta rincian komponennya sebagai catatan item. Ada filter per bidang/divisi.
4. **Pustaka harga** — 79 harga contoh Mojokerto/Jatim (bahan, upah OH, sewa alat) untuk semua bidang: tambah/edit/hapus, filter, import dari Excel/CSV, export. Harga di pustaka menggerakkan hitungan AHSP.
5. **Import Excel/CSV** — unggah BoQ yang sudah ada (seret & letakkan), pemetaan kolom otomatis (Uraian, Satuan, Volume, Harga Satuan, Divisi, Kode) yang bisa diubah manual, pratinjau, lalu import per divisi ke proyek. Template BoQ bisa diunduh.
6. **Template BoQ siap pakai** — sekali klik menambah kerangka BoQ Gedung atau Jalan ke proyek.
7. **Export & cetak** — Excel (sheet RAB + Rekap), CSV bergaya Indonesia (`;`), dan **Cetak/Simpan PDF** format resmi (kop proyek, tabel, rekap, terbilang, tanda tangan).
8. **Desain 2D/3D → QTO → RAB** — gambar denah di editor 2D (dinding, ruangan, pintu, jendela; snap grid, dimensi otomatis, export SVG), lihat model **3D** interaktifnya terbentuk otomatis (Three.js: orbit/zoom, atap pelana/limas/datar, unduh PNG), lalu hitung volume pekerjaan dari denah (galian, pondasi, pasangan bata bersih setelah dikurangi bukaan, plesteran, lantai, cat, atap…) dengan asumsi yang bisa diubah — centang pekerjaan, masukkan ke RAB proyek, dan lihat estimasi kebutuhan material dari AHSP. Ada template Rumah Tipe 45 & Kos 3 Kamar.
10. **Semua menu terintegrasi** — proyek aktif mengikuti antar-tab: dari editor Proyek & RAB dapat membuat/membuka Desain 2D/3D terkait proyek (panel “Desain Terkait”), QTO desain masuk ke RAB proyek tersebut, AHSP mengikuti proyek aktif, Pustaka Harga menggerakkan AHSP (ditampilkan jumlah komponen per harga), Dashboard menampilkan desain terhubung + jumlah item RAB hasil desain, serta badge pada tab Desain menunjukkan jumlah desain proyek aktif.
9. **Supabase** — skema 11 tabel + RLS, seed pustaka & AHSP & contoh desain, login email opsional, dan tombol “Sinkronkan ke Supabase”. Aplikasi tetap berfungsi penuh **mode lokal** (localStorage browser) tanpa login — data tersimpan di browser pengguna.

> ⚠️ Harga pustaka & koefisien AHSP adalah **contoh yang dapat diedit**, bukan harga resmi.
> Lakukan survei harga setempat dan verifikasi terhadap standar yang berlaku sebelum memakai RAB/HPS untuk penawaran resmi.

## Menjalankan

```bash
npm install
npm run dev        # http://localhost:5173 (bind 0.0.0.0, cocok untuk preview)
npm run build      # build produksi ke dist/
npm run preview    # pratinjau hasil build
```

Konfigurasi Supabase (opsional — ada default project publik di kode):

```bash
cp .env.example .env.local
# VITE_SUPABASE_URL=https://aijsrcgibjevyczcuhea.supabase.co
# VITE_SUPABASE_ANON_KEY=sb_publishable_xxxx
```

Publishable/anon key memang untuk browser; keamanan data diatur oleh **Row Level Security** di Supabase.

## Supabase

Project: **`AUTOGEN-RAB`** · ref `aijsrcgibjevyczcuhea` · region `ap-southeast-1` (Singapore) · PostgreSQL 17.

Skema (migration `20261221013200_initial_autogen_rab_schema`, juga diterapkan lewat connector Supabase pada 2026-12-21):

| Tabel | Isi |
|---|---|
| `projects` | Metadata proyek RAB/HPS (lokasi, pemilik, tahun, status, PPN/jasa/cadangan, penandatangan) |
| `rab_sections` | Seksi/divisi per proyek |
| `rab_items` | Item BoQ: volume × harga satuan, sumber (Manual/AHSP/Import/Pustaka/Template) |
| `price_library` | Pustaka harga bahan/upah/alat per wilayah (31 data contoh Mojokerto/Jatim) |
| `ahsp_templates` | Template AHSP (11 contoh) |
| `ahsp_components` | Komponen AHSP per template (57 baris) terhubung ke `price_library` |
| `import_batches` | Log import BoQ |
| `design_projects` | Desain 2D/3D: tinggi dinding, jenis/tinggi atap, overstek, proyek terkait |
| `design_walls` | Garis dinding denah (titik awal–akhir, ketebalan) |
| `design_rooms` | Zona ruangan denah + jenis lantai |
| `design_openings` | Pintu/jendela pada dinding (posisi, lebar, tinggi, sill) |

RLS aktif pada semua tabel publik. Kebijakan MVP saat ini permisif untuk `anon` + `authenticated`
(agar mode demo & sinkronisasi berjalan) — **ketatkan menjadi `owner_id = auth.uid()` sebelum produksi**.

File migrasi: [`supabase/migrations/20261221013200_initial_autogen_rab_schema.sql`](supabase/migrations/20261221013200_initial_autogen_rab_schema.sql).

## Struktur

```
src/
  App.tsx            Tampilan utama: Dashboard, Proyek & RAB, Desain 2D/3D, AHSP, Pustaka, Import, Cetak
  index.css          Tema navy–amber + gaya cetak PDF formal
  lib/
    types.ts         Model data proyek/seksi/item/pustaka/AHSP
    seedData.ts      Data contoh: 4 proyek, 79 harga Jatim, 39 AHSP (AHSP-01..39)
    trades.ts        Taksonomi 15 bidang pekerjaan teknis + template BoQ per bidang
    utils.ts         Format Rupiah, terbilang, hitung RAB & AHSP
    excel.ts         Export Excel/CSV, unduh template, parser import
    designMath.ts      Geometri denah, statistik, QTO, preset rumah/kos
    supabase.ts      Klien Supabase, tes koneksi, sinkronisasi upsert
components/
    DesignView.tsx   Tab Desain: editor 2D + panel properti + QTO→RAB + material
    Design2D.tsx     Editor denah SVG (snap, dinding berantai, ruangan, bukaan, dimensi)
    Design3D.tsx     Viewer Three.js: ekstrusi denah, atap, orbit, preset kamera, PNG
supabase/migrations/ Skema SQL (sama dengan yang diterapkan di Supabase)
```

## Deploy GitHub Pages (otomatis)

Workflow [`.github/workflows/pages.yml`](.github/workflows/pages.yml) me-build aplikasi
(`npm run build:pages`, base `/AUTOGEN-RAB/`) dan men-deploy folder `dist/` setiap push ke `main`.

Prasyarat sekali saja: **Settings → Pages → Source = "GitHub Actions"** (bukan "Deploy from a branch" —
mode branch hanya menyajikan file mentah repo, bukan hasil build Vite, sehingga aplikasi tampil kosong).

URL live: https://akvisomr-eng.github.io/AUTOGEN-RAB/

## Riwayat singkat

- 2026-12-20 — Project Supabase `AUTOGEN-RAB` dibuat.
- 2026-12-21 — Repo GitHub dibuat; aplikasi lengkap dibangun (semua jalur: BoQ manual, AHSP, import Excel, dashboard multi-proyek, pustaka harga Jatim, web app + Supabase) dan skema Supabase diterapkan beserta seed datanya. PR #1 merged ke `main`.
- 2026-12-21 — Modul **Desain 2D/3D**: editor denah 2D + viewer 3D (Three.js) + QTO otomatis ke RAB; tabel `design_*` di Supabase beserta seed contoh Rumah Tipe 45.

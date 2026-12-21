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
3. **Generator AHSP** — 11 template contoh (pembersihan, galian, urugan, pondasi batu kali, beton K-225, pembesian, pasangan bata, plesteran, keramik, pengecatan) dengan komponen Bahan/Upah/Alat yang **bisa diedit koefisien & harganya**; buat AHSP kustom sendiri; hasil AHSP bisa langsung dimasukkan ke RAB proyek beserta rincian komponennya sebagai catatan item.
4. **Pustaka harga** — 31 harga contoh Mojokerto/Jatim (bahan, upah OH, sewa alat): tambah/edit/hapus, filter, import dari Excel/CSV, export. Harga di pustaka menggerakkan hitungan AHSP.
5. **Import Excel/CSV** — unggah BoQ yang sudah ada (seret & letakkan), pemetaan kolom otomatis (Uraian, Satuan, Volume, Harga Satuan, Divisi, Kode) yang bisa diubah manual, pratinjau, lalu import per divisi ke proyek. Template BoQ bisa diunduh.
6. **Template BoQ siap pakai** — sekali klik menambah kerangka BoQ Gedung atau Jalan ke proyek.
7. **Export & cetak** — Excel (sheet RAB + Rekap), CSV bergaya Indonesia (`;`), dan **Cetak/Simpan PDF** format resmi (kop proyek, tabel, rekap, terbilang, tanda tangan).
8. **Supabase** — skema 7 tabel + RLS, seed pustaka & AHSP, login email opsional, dan tombol “Sinkronkan ke Supabase”. Aplikasi tetap berfungsi penuh **mode lokal** (localStorage browser) tanpa login — data tersimpan di browser pengguna.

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

RLS aktif pada semua tabel publik. Kebijakan MVP saat ini permisif untuk `anon` + `authenticated`
(agar mode demo & sinkronisasi berjalan) — **ketatkan menjadi `owner_id = auth.uid()` sebelum produksi**.

File migrasi: [`supabase/migrations/20261221013200_initial_autogen_rab_schema.sql`](supabase/migrations/20261221013200_initial_autogen_rab_schema.sql).

## Struktur

```
src/
  App.tsx            Seluruh tampilan: Dashboard, Proyek & RAB, AHSP, Pustaka, Import, Cetak
  index.css          Tema navy–amber + gaya cetak PDF formal
  lib/
    types.ts         Model data proyek/seksi/item/pustaka/AHSP
    seedData.ts      Data contoh: 3 proyek, 31 harga Jatim, 11 AHSP
    utils.ts         Format Rupiah, terbilang, hitung RAB & AHSP
    excel.ts         Export Excel/CSV, unduh template, parser import
    supabase.ts      Klien Supabase, tes koneksi, sinkronisasi upsert
supabase/migrations/ Skema SQL (sama dengan yang diterapkan di Supabase)
```

## Riwayat singkat

- 2026-12-20 — Project Supabase `AUTOGEN-RAB` dibuat.
- 2026-12-21 — Repo GitHub dibuat; aplikasi lengkap dibangun (semua jalur: BoQ manual, AHSP, import Excel, dashboard multi-proyek, pustaka harga Jatim, web app + Supabase) dan skema Supabase diterapkan beserta seed datanya.

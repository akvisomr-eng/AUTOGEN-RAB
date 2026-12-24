# AutoGen — satu dashboard, sepuluh disiplin, satu RAB terintegrasi

**Denah 2D → model 3D SketchUp otomatis, lalu → RAB terintegrasi 10 disiplin.**
Interior · Eksterior · Struktur · GRC · Sipil · Plumbing · Elektrikal · Piping ·
Jalan · Jembatan — satu mesin RAB, saling terhubung otomatis.

Bukan sepuluh aplikasi terpisah: **satu** aplikasi web, **satu** manifest proyek,
**satu** mesin harga. Setiap modul mendeklarasikan kontrak port (`provides`/`requires`),
sehingga pekerjaan yang dikerjakan modul berbeda **tersambung tanpa input ganda**:
luas ruang dari interior langsung menentukan luas atap, jumlah roof drain, titik lampu,
dan titik saniter; data pondasi dari struktur langsung menentukan volume galian dan
buang tanah di modul sipil. Semua turunan itu **tercatat sebagai jejak audit** yang bisa
dibuka di dashboard.

```
                    ┌────────────── core (satu mesin) ──────────────┐
 spec interior ──┐  │  model proyek bersama (rooms/atap/pondasi)    │   ┌ RAB detail (XLSX)
 spec struktur ──┤  │  kontrak port  provides ⇄ requires            │   ├ BBS besi / cutlist
 spec eksterior ─┤  │  orkestrasi topologis → SharedContext/audit   │   ├ gambar DXF per disiplin
 spec plumbing ──┼─►│  Quantity → RateBook → RAB → XLSX             │──►├ pola CNC (DXF + .nc)
 spec elektrikal ┤  │  nesting → DXF + G-code (CNC)                 │   ├ laporan integrasi (JSON)
 spec sipil ─────┤  │  pipeline → API + CLI + dashboard             │   └ model 3D + IFC (interior)
 … jalan, jembatan, piping, GRC ─┘                                 │
                    └──────────────────────────────────────────────┘
```

Spec JSON + blok `model` tetap menjadi satu-satunya sumber kebenaran. Layar aplikasi,
workbook Excel, dan gambar yang diunduh semuanya diturunkan dari sumber yang sama —
jadi tidak mungkin angka RAB berbeda dengan gambar atau dengan CLI.

---

## 1. Status: diuji otomatis, bukan klaim

```
$ cd python && python3 -m pytest tests -q
155 passed                      # 16 pipeline + 21 multidisiplin/API + 30 integrasi + 29 denah→3D + 17 model 3D/MEP + 8 Supabase + 7 editor spec + 9 multi-lantai + 4 skin finishing + 5 SketchUp Ruby + 9 clash check

$ ./tools/make_all.sh
... 8 tahap: validate → build → pytest → ruby mock → modules → RAB 5 proyek
             → jejak integrasi → ingest → .rbz → kumpulkan ke hasil/
SELESAI
```

| Modul | Hasil uji pada proyek contoh |
|---|---|
| **Interior** | 7 ruang, 89,77 m², 60 elemen BIM, 90 item RAB, **Rp 213.674.000** (Rp 2,38 jt/m²) |
| **Struktur** | 9 elemen, 73,6 m³ beton, 615,8 m² bekisting, 10,8 ton besi (rasio **147 kg/m³**), **BBS 22 baris**, Rp 477 jt |
| **GRC** | 5 tipe panel, 166 unit, 128,1 m², 2,93 m³ GRC, 5,4 ton, 1.236 lubang pola, **7 lembar pola CNC** |
| **Jalan** | 1.200 m, Rp 915 rb/m², neraca galian **950 m³** vs timbunan **1.220 m³** → defisit 270 m³ (dilaporkan) |
| **Jembatan** | bentang 30 m, 364 m³ beton, 5 girder PC 30,2 ton/unit, 408 m tiang pancang |
| **Eksterior** | atap genteng beton 136,6 m² (dari luas ruang), fasad 121,3 m², paving 42 m², pagar 101 m², kanopi, taman |
| **Plumbing** | dari 7 ruang: 3 ruang basah → 1 closet, 1 wastafel, 1 shower, 3 floor drain, 25,4 m pipa air + 26 m limbah, 4 roof drain, tandon, biofilter |
| **Elektrikal** | 7 ruang → 14 titik lampu, 20 stop kontak, 7 saklar, beban 4.840 VA, pemutus 25 A, grounding + penangkal petir |
| **Sipil** | neraca tanah dari 12 footplat: galian 5,5 m³ → urugan 1,7 m³ + buang 3,8 m³ (seimbang), retaining 2,4 m³, saluran 28 m |
| **Piping** | 5 line NPS 2–6": 249 m pipa, 92 support, 9 valve, 27,6 m² insulasi, hydrotest 249 m |
| **RAB gabungan** | `demo-ruko-mastrip` (interior+struktur) **Rp 811.999.000** · `demo-jalan-jembatan` **Rp 11,3 miliar** |
| **RAB terintegrasi** | `demo-rumah-santoso` **6 modul, 141 item, Rp 543.057.000** (Rp 5,66 jt/m² lengkap) dengan **8 tautan integrasi** |

| Komponen | Hasil uji |
|---|---|
| Roundtrip DXF → spec | 8/8 dinding, 7/7 ruang, 7 pintu + **8 jendela dari label teks**, akurasi luas 98,9 %, skor keyakinan **1,00** |
| Roundtrip raster → spec | 8/8 dinding, 7/7 ruang, akurasi 95 %, skor 0,95 |
| Ekstensi SketchUp (mock) | 8/8 dinding, 15/15 bukaan, 16/16 furnitur, 60 elemen IFC, 7 scene — semua lulus |
| Aplikasi web | dashboard 7 tab (modul, RAB detail, integrasi & audit, berkas, denah→3D, **model 3D interaktif 360°**, **editor spec visual**) + 24 endpoint API — diuji otomatis |
| Integrasi | 8 tautan turunan lintas modul pada `demo-rumah-santoso`, tiap tautan membawa kuantitas + tingkat keyakinan (tinggi/sedang/asumsi) |
| **Model 3D interaktif** | viewer canvas tanpa dependensi: orbit 360°, zoom, pan, 6 preset kamera (isometrik/atas/depan/samping/mata manusia 1,6 m/struktur), figur manusia 1,7 m, 9 lapisan on-off; **12 footplat + 29 kolom + 8 sloof + 8 ring balok + 522 garis pembesian + 56 alat MEP + 66 jalur** dalam satu model |
| **Multi-lantai** | **tangga parametrik** (20 tanjakan × 166 mm, run 4,75 m pada demo) + **pelat lantai dengan void** — validator menolak jejak tangga yang menembus pelat di luar `slab_void`; volume beton & bekisting tangga/pelat masuk BOQ (`AHSP-BETON-STR`/`AHSP-BEKI-STR`, grup I) dan model 3D (anak tangga + pelat ber-void) |
| **Tangga & library .skp (SketchUp Ruby)** | `ComponentLib.stair` membangun tangga lurus dari spec — geometri identik Python (`PlanGeometry.stair_geometry`, banker's rounding agar jumlah riser sama); folder `sketchup/components/` + `components.json` memetakan tipe furnitur ke berkas `.skp`: definisi dimuat sekali (`definitions.load`) lalu instance ditempatkan (`add_instance`) pada posisi/rotasi sama; berkas belum ada → fallback parametrik |
| **Clash check ringan** | deteksi furnitur menutupi jendela/pintu, footprint keluar poligon ruang, dan furnitur tumpang tindih — murni dari spec (`core/clash.py`, SAT 2D + patch bukaan setebal dinding); hanya peringatan di `Spec.validate()` (CLI & editor spec menampilkannya), dengan pengakuan elevasi sehingga kabinet atas di atas kitchen counter tidak salah tuduh |
| **Skin finishing 3D** | lapisan finishing per ruang mengikuti polygon ruang (opt-in `wall_skin`): dipotong pada bentang pintu/jendela, dipecah per pita `wall_finishes`/`wall_finish_lower` sehingga warna dinding per ruang terlihat di viewer & ekspor SketchUp; default mati agar model lama tak berubah. Di ekstensi SketchUp Ruby (`builder.rb`) kini juga ada — algoritma identik dengan jalur Python |
| **Denah → 3D** | DXF 8 dinding/7 ruang → 7 pintu (celah dinding) + 8 jendela (label `OPW-xx`) + 17 furnitur standar → **model 3D 48 solid / 514 permukaan**; `.rb` valid (`ruby -c`) dan **berjalan di mock SketchUp** (54 grup, layer AUTOGEN-*); `.dae` COLLADA terparse (54 geometry = 54 node, meter, Z_UP); raster terkalibrasi 7 ruang, luas −7,8 % vs vektor (dilaporkan) |

Ukuran kode: **±9.000 baris Python** (core + 10 modul + aplikasi), 2.341 baris Ruby,
**751 baris UI web** (satu halaman, tanpa CDN/dependensi luar), ±2.900 baris data spec &
kartu harga, 6 dokumen teknis.

---

## 2. Mulai cepat

### 2.1 Aplikasi RAB (cara termudah)

```bash
cd python
pip install -r requirements.txt
python3 -m autogen.cli serve --port 8080
# buka http://127.0.0.1:8080
```

Di aplikasi: pilih proyek → centang modul (boleh lebih dari satu) → atur
overhead/kontingensi/PPN/pembulatan → **Hitung RAB Terintegrasi**.

* Tab **Dashboard** — kartu modul bergrup (Arsitektur / Struktur / MEP / Sipil):
  biaya, porsi subtotal, item/elemen, port keluar-masuk.
* Tab **RAB Detail** — semua baris RAB + kolom **Asal/Turunan** (elemen & ruang),
  filter modul/kelompok/kata kunci, unduh CSV.
* Tab **Integrasi & Audit** — model proyek bersama, tabel kontrak port,
  dan **jejak audit** setiap tautan (aturan, kuantitas, tingkat keyakinan).
* Tab **Berkas Keluaran** — XLSX RAB, DXF, JSON BIM, `rab-summary.json`.

### 2.1b Denah → 3D (tab baru di dashboard)

1. Buka tab **Denah → 3D** → **Pakai denah contoh** (atau unggah DXF/PDF/PNG/JPG/BMP/TIF).
2. Periksa pratinjau + tabel ruang (nama & fungsi bisa diubah, fungsi ditebak otomatis
   dari nama). Atur tinggi dinding/plafon, atap, plafon, furnitur.
3. **Bangun model 3D** → unduh `.rb` (SketchUp native), `.dae` (impor COLLADA), `.obj`,
   pratinjau SVG isometrik.
4. **Jadikan proyek & hitung RAB** → proyek masuk ke dashboard dan langsung dihitung.

Di SketchUp: **Window → Ruby Console** → `load 'C:/path/denah-xxx.rb'`
(atau **File → Import → .dae**). Dinding langsung jadi solid berlubang pintu/jendela,
lengkap dengan layer, material, label ruang, dan 3 scene kamera.

DWG: perlu konverter ODA (gratis) atau *Save As → DXF* dari CAD. Kalau belum ada,
sistem menolak dengan penjelasan — bukan menebak.

### 2.1c Editor Spec visual (tab baru di dashboard)

Untuk yang tidak mau menyentuh JSON (roadmap Fase 1.2):

1. Buka tab **Editor Spec** → **Muat spec** (daftar dari `spec/`, hanya spec
   interior) atau **Baru dari template** (rumah 6×4,5 m yang sudah valid).
2. Ubah lewat form: nama/klien/lokasi proyek & kebijakan biaya, kartu
   finishing (nama, kode BOQ, waste), ruang (nama, fungsi, finishing lantai/
   dinding/skirting/plafon, polygon `x,y; x,y; …` dalam mm), dinding
   (level, tipe, tebal, tinggi, koordinat A/B), bukaan (jenis, dinding,
   offset/lebar/tinggi/ambang), dan furnitur (nama, ruang, satuan ukur, BOQ,
   dimensi), tangga (level asal/tujuan, titik awal, arah, lebar, tanjakan/
   tread), dan pelat per level (tebal + `slab_void`). Baris bisa ditambah/dihapus.
3. **Periksa spec (validasi)** — server menjalankan `Spec.validate()` yang
   sama dengan CLI (semua kartu harga digabung): finishing tak dikenal,
   bukaan melewati dinding, ID ganda, furnitur tanpa ruang, dst. ditolak
   dengan daftar kesalahan yang menunjuk penyebabnya.
4. **Simpan spec** — berkas baru masuk ke `spec/projects/<nama>.json`, atau
   **Timpa berkas asal** untuk spec yang dimuat. Editor hanya boleh menulis
   di dalam `spec/` (tidak ke `spec/rates/`/`spec/schema/`), dan spec yang
   belum valid tidak pernah ditulis. Tombol **Buat proyek & hitung RAB**
   kemudian membuat manifest proyek interior dari berkas itu dan langsung
   menghitungnya di dashboard.

Batasan v1 (sengaja): posisi/rotasi furnitur bawaan dipertahankan dari spec
asal (belum bisa digeser), daftar level tidak diedit dari form, dan kode
finishing baru tetap ditambahkan lewat JSON.

### 2.2 RAB multi-disiplin dari terminal

```bash
cd python
python3 -m autogen.cli modules                             # 10 modul + port + 10 kartu harga
python3 -m autogen.cli rab --project ../projects/demo-rumah-santoso/project.json
python3 -m autogen.cli integrasi --project ../projects/demo-rumah-santoso/project.json
python3 -m autogen.cli rab --project ../projects/demo-ruko-mastrip/project.json
python3 -m autogen.cli rab --project ../projects/demo-jalan-jembatan/project.json --only jalan
```

### 2.3 Interior klasik (SketchUp)

```bash
python3 -m autogen.cli build --spec ../spec/example-project.json --out ../out --png
python3 -m autogen.cli demo  --root ..
```

SketchUp: **Extension Manager → Install Extension →** `dist/interior_autogen-0.1.0.rbz`,
lalu **Extensions → Interior AutoGen → Panel Generator…**.

### 2.4 Masukkan denah klien

```bash
python3 -m autogen.cli ingest --input inbox/denah.dxf --out out/draft.spec.json
python3 -m autogen.cli ingest --input inbox/denah.pdf --plot-scale 100 --out out/draft.spec.json
python3 -m autogen.cli ingest --input inbox/denah.jpg --known-len 400:8000 --out out/draft.spec.json
```

Semua hasil akhir dikumpulkan ke `hasil/` oleh `./tools/make_all.sh`:
`hasil/rab/RAB-<proyek>.xlsx` (workbook multi-disiplin), `hasil/gambar/*.dxf|*.nc`
(denah, penulangan, potongan jalan/jembatan, pola CNC), dan `hasil/interior_autogen-0.1.0.rbz`.

Keluarannya **draft** + preview PNG + skor keyakinan. Nama ruang, pintu/jendela, dan
finishing tetap diisi manusia. Lihat `inbox/README.md` untuk syarat gambar yang baik.

---

## 3. Modul dan batas teknisnya

| Disiplin | Bisa dikerjakan | **Tidak** dikerjakan |
|---|---|---|
| `interior` | geometri dari denah, BOQ 3 level, RAB, DXF denah/plafon, model 3D + IFC | desain estetika, render fotorealistik |
| `struktur` | volume beton per mutu, bekisting per tipe, berat besi, **BBS**, rasio kg/m³, detail penulangan DXF | **analisis struktur**, desain tulangan, output SAP2000 |
| `grc` | luas/volume panel, mix, kebutuhan cetakan, angkur, sealant, **pola CNC (DXF + G-code)**, cutlist | desain ketahanan panel & angkur, uji lab campuran |
| `jalan` | volume lapis perkerasan, neraca galian-timbunan, saluran, gorong-gorong, marka, mobilisasi | **alinyemen lengkung & superelevasi**, tebal perkerasan dari lalu lintas, volume dari model tanah |
| `jembatan` | plat lantai, girder PC, abutment/pilar, tiang pancang, bearing, siar muai, berat untuk crane | **analisis & desain struktur**, jembatan skew/lengkung/cable-stayed, daya dukung tiang (PDA) |
| `eksterior` | luas atap dari denah, fasad, talang, lisplang, paving/driveway, kanstin, kanopi, pagar, taman | desain bentuk atap & detail sambungan, perhitungan beban angin |
| `plumbing` | alat saniter per fungsi ruang, panjang pipa air/limbah, roof drain dari luas atap, tandon, pompa, biofilter, resapan, kebutuhan air | **perhitungan hidraulis** (tekanan, diameter dari debit), desain IPAL |
| `elektrikal` | titik lampu/stop kontak/saklar dari luas & fungsi ruang, beban tersambung, panel, feeder, grounding, penangkal petir | **perhitungan KHA/kabel dari arus**, lux dari SNI, desain single-line diagram |
| `sipil` | galian–urugan–buang dari data pondasi struktur, lantai kerja, retaining, saluran site, dewatering, geotekstil | analisis stabilitas lereng/dinding, desain drainase hidrologi |
| `piping` | takeoff pipe line list: pipa per NPS, support, valve, insulasi, hydrotest | **analisis tegangan pipa** (CAESAR II), pemilihan diameter dari debit |

Prinsipnya: **kuantitas & RAB bisa otomatis; keputusan rekayasa tetap milik insinyur.**
Modul menerima dimensi/tulangan/tebal dari hasil desain, lalu menghitung bahan, biaya,
dan gambar bantu. Detail lengkap: [`docs/05-multidisiplin.md`](docs/05-multidisiplin.md).

---

## 4. Struktur folder

```
interior-autogen/
├─ spec/
│  ├─ example-project.json              interior: rumah 8 × 12 m (7 ruang)
│  ├─ examples/{eksterior,plumbing,elektrikal,sipil,piping,struktur,
│  │             struktur-rumah-santoso,grc,jalan,jembatan}-project.json
│  ├─ rates/ahsp-{interior,eksterior,struktur,grc,sipil,plumbing,
│  │              elektrikal,piping,jalan,jembatan}.json   10 kartu harga, 108 item
│  └─ schema/project.spec.schema.json
├─ projects/<slug>/project.json         manifest proyek + blok `model` (rooms/atap/site)
├─ python/autogen/
│  ├─ core/    types, rates, rab, rab_xlsx, nesting, cnc, project, pipeline,
│  │           model (model proyek bersama), integration (port + audit trail),
│  │           scene3d (denah→3D: rb/dae/obj/svg), denah (ingest→draft→3D→proyek)
│  ├─ modules/ interior, eksterior, struktur, grc, sipil, plumbing,
│  │           elektrikal, piping, jalan, jembatan
│  ├─ app/     server.py (REST, stdlib) + static/index.html (dashboard)
│  └─ *.py     pipeline interior v0.1 (spec, boq, dxf_out, xlsx_out, ingest_*)
├─ sketchup/   ekstensi SketchUp 2022 (Ruby) + mock test
├─ tests/      pytest interior + multi-disiplin + integrasi + denah→3D + 3D-MEP + API + Supabase + editor spec + multi-lantai + SketchUp Ruby (155 tes)
├─ tools/      make_all.sh (8 tahap), build_rbz.rb
├─ hasil/      HASIL PERMANEN: rab/*.xlsx · gambar/*.dxf & *.nc · 3d/*.rb/.dae/.obj/.svg · .rbz
├─ out/        hasil kerja (sementara, boleh dibersihkan)
└─ docs/       01 arsitektur · 02 skema · 03 batas SketchUp · 04 roadmap
              05 multi-disiplin · 06 integrasi & dashboard enterprise
              07 denah 2D → model 3D SketchUp
```

---

## 5. Mengubah desain

| Ingin | Ubah di |
|---|---|
| Partisi/ruang interior | `spec/example-project.json` → `walls`, `rooms` |
| Dimensi/tulangan kolom & balok | `spec/examples/struktur-project.json` → `members[]` |
| Tipe panel GRC, pola lubang, cetakan | `spec/examples/grc-project.json` → `panels[]` |
| Tebal perkerasan, STA galian/timbunan | `spec/examples/jalan-project.json` → `layers[]`, `earthwork.segments[]` |
| Bentang/lebar/girder jembatan | `spec/examples/jembatan-project.json` → `bridge`, `abutments[]` |
| Harga material & upah | `spec/rates/*.json` |
| Overhead/PPN/pembulatan | `cost_policy` di manifest proyek (atau panel di aplikasi) |
| Denah/ruang bangunan (model bersama) | blok `model` di `projects/<slug>/project.json` → `rooms[]` |
| Denah → 3D (skala, tinggi, atap) | tab **Denah → 3D** di dashboard, atau `autogen.cli ingest` + `core.denah` |
| Kontrak data antar-modul | `INFO.provides` / `INFO.requires` di `modules/<disiplin>.py` |
| Tambah disiplin baru | buat `modules/<baru>.py` (dengan `provides`/`requires`) + daftarkan di `modules/__init__.py` + kartu harga — pipeline, API, dan dashboard menyesuaikan sendiri |

---

## 6. Batasan yang harus Anda tahu (jujur sejak awal)

1. **LayOut tidak punya API scripting.** Gambar kerja dihasilkan sebagai DXF dari Python,
   atau lewat scene + export 2D di SketchUp. LayOut tetap manual untuk sheet artistik.
2. **Export IFC butuh SketchUp Pro** dan bergantung pada attribute dictionary exporter;
   tabel kuncinya ada di `sketchup/interior_autogen/ifc_tagger.rb`.
3. **Bukan program analisis struktur / desain geometri jalan.** Tidak ada FEM, tidak ada
   superelevasi, tidak ada desain campuran beton. Itu modul/integrator terpisah (lihat roadmap).
4. **Denah raster tidak akan 100 % otomatis**; luas hasil rasterisasi biasanya 3–6 % lebih kecil.
5. **G-code bersifat generik GRBL** (G21/G90/G17). Post-processor Fanuc/Syntec perlu penyesuaian header.
6. **SketchUp 2022 = Ruby 2.7 tanpa gem manager**; semua dependensi dibundel.
7. **Denah → 3D tidak mengenali simbol arsitektur.** Pintu/jendela hanya dari celah
   dinding; furnitur tidak dibaca dari gambar; atap hanya pelana dari bounding box;
   satu gambar = satu lantai; dinding lengkung belum didukung. Raster wajib dikalibrasi.
8. **Integrasi bersifat kuantitas, bukan rekayasa.** Modul tidak memverifikasi kecukupan
   hidraulis pipa atau lux penerangan; tidak ada clash detection antar-MEP. Yang dijamin
   adalah konsistensi angka dan jejak auditnya.

---

## 7. Dokumen lanjutan

- [`docs/01-arsitektur.md`](docs/01-arsitektur.md) — lapisan sistem interior, titik ekstensi
- [`docs/02-skema-spec.md`](docs/02-skema-spec.md) — kamus field spec interior + aturan validasi
- [`docs/03-batas-teknis-sketchup.md`](docs/03-batas-teknis-sketchup.md) — jebakan SketchUp 2022
- [`docs/04-roadmap.md`](docs/04-roadmap.md) — rencana bertahap & estimasi
- [`docs/05-multidisiplin.md`](docs/05-multidisiplin.md) — cara kerja core + modul, resep menambah disiplin, endpoint API
- [`docs/06-integrasi-enterprise.md`](docs/06-integrasi-enterprise.md) — model proyek bersama, kontrak port, orkestrasi topologis, jejak audit, dashboard
- [`docs/08-model-3d-interaktif.md`](docs/08-model-3d-interaktif.md) — **viewer 360°, struktur/pondasi, pembesian, jaringan elektrikal/plumbing/piping**
- [`docs/09-integrasi-github-supabase.md`](docs/09-integrasi-github-supabase.md) — **GitHub AUTOGEN-RAB + Supabase: skema pengganti (8 tabel), sinkronisasi `tools/sync_supabase.py`, keamanan kunci**
- [`docs/07-denah-ke-3d.md`](docs/07-denah-ke-3d.md) — **denah 2D → 3D SketchUp: format masukan, kalibrasi, keluaran .rb/.dae, batasnya**
- [`inbox/README.md`](inbox/README.md) — syarat denah agar ingest akurat

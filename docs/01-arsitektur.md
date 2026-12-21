# 01 — Arsitektur sistem

## 1. Prinsip inti: satu spec, banyak keluaran

Kesalahan paling umum saat orang membangun "auto-generator CAD" adalah menyimpan logika dan data di
dalam aplikasi CAD-nya. Akibatnya: model 3D dan RAB tidak pernah sinkron, dan setiap revisi kecil
memakan waktu.

Di sini urutannya dibalik:

```
        ┌──────────────────────────┐
        │  project.spec.json       │   ← satu-satunya sumber kebenaran
        │  (denah + parameter +    │
        │   finishing + harga)     │
        └───────────┬──────────────┘
                    │
     ┌──────────────┼───────────────┬──────────────────┐
     ▼              ▼               ▼                  ▼
  BOQ engine    DXF engine     SketchUp builder    BIM exporter
  (Python)      (Python)       (Ruby/Ruby API)     (Ruby + IFC)
     │              │               │                  │
     ▼              ▼               ▼                  ▼
  XLSX RAB       DXF/DWG        model .skp          IFC + takeoff
```

Konsekuensi praktis:

- Revisi harga satuan → RAB berubah, model tidak perlu disentuh.
- Revisi denah → regenerate model (bukan edit manual), RAB & gambar ikut berubah.
- Model tidak pernah menjadi "arsip data": ia adalah hasil render dari spec.

Kalau drafter mengedit model secara manual, `Takeoff.compare()` di ekstensi akan menunjukkan selisih
luas dinding/lantai model vs spec. Itu bukan bug, itu **deteksi drift** yang memang Anda butuhkan.

## 2. Lapisan sistem

### Lapisan 0 — Ingestion (Python, OpenCV/ezdxf/PyMuPDF)

| Sumber | Modul | Akurasi uji balik | Catatan |
|---|---|---|---|
| DXF / DWG | `ingest_dxf.py` | 98,9% luas | dinding pita tertutup atau double-line |
| PDF vektor | `ingest_pdf.py` | tergantung plot | butuh `--plot-scale` atau `--mm-per-pt` |
| Raster JPG/PNG/scan | `ingest_raster.py` | 95% luas | morphology + bbox, bukan Hough (lebih stabil) |

Alur raster:

```
gambar → grayscale → Otsu binarize (dinding = tinta) → morphological opening
       → kernel panjang (horizontal & vertikal) → hanya elemen memanjang tersisa
       → connected components → bbox = centerline + ketebalan
       → merge segaris + rekam celah (celah = dugaan pintu)
       → rasterisasi ulang → flood fill → ruang tertutup → poligon ruang
       → draft.spec.json + overlay preview + skor keyakinan
```

Kenapa bukan HoughLines? Hough cepat tetapi menghasilkan banyak garis ganda dan rapuh pada gambar
yang tidak tegak. Pendekatan morphology+bbox jauh lebih deterministik untuk denah yang hampir selalu
ortogonal, dan itulah mayoritas denah interior di Indonesia.

### Lapisan 1 — Spec (JSON)

Lihat `docs/02-skema-spec.md`. Aturan penting:

- semua panjang **milimeter**, sumbu XY, Z ke atas;
- dinding = centerline + thickness (konvensi CAD);
- `offset` bukaan diukur dari titik A dinding searah A→B;
- katalog `finishes` memetakan kode finishing → kode pekerjaan BOQ (+ waste);
- kartu harga terpisah (`rates/ahsp-interior.json`) supaya bisa dipakai ulang antar proyek.

### Lapisan 2 — Takeoff & BOQ (Python)

`boq.py` menghitung kuantitas dari **geometri**, bukan dari input manual:

| Elemen | Cara hitung |
|---|---|
| Lantai | luas poligon ruang × (1 + waste finishing) |
| Dinding | perimeter ruang × tinggi plafon, **dikurangi area bukaan** yang memotong pita tinggi tersebut |
| Dinding 2 pita | `wall_finish_lower` (mis. keramik KM 0–2100 mm) + cat di atasnya — dihitung per pita tanpa dobel |
| Skirting | perimeter − lebar pintu |
| Plafon | luas ruang + list = perimeter |
| Pintu/jendela | unit atau m² sesuai satuan di kartu harga |
| Furnitur | `measure`: m1, m2, m2_front (lebar × tinggi), unit, m3 |

Output tiga level sekaligus:

1. **RAB Sederhana** — per kelompok pekerjaan, untuk penawaran klien.
2. **RAB Detail + AHSP** — per ruang per item; harga satuan = Σ(koefisien × harga resource) × (1+markup).
3. **BIM quantity** — per elemen `Ifc*`, ID-nya sama dengan attribute `AutoGen` di SketchUp.

### Lapisan 3 — SketchUp builder (Ruby)

```
spec_reader → spec tervalidasi
builder     → dinding (solid + boolean) → bukaan (pintu/jendela sebagai ELEMEN)
            → lantai, plafon → furnitur parametrik → dimensi
ifc_tagger  → dictionary "IFC 2x3" + Pset_* + AutoGen
scenes      → denah, plafon, 4 tampak, perspektif
takeoff     → CSV dari model + perbandingan dengan spec
exporter    → DWG/DXF/PDF per scene, IFC
```

Dua detail desain yang penting:

- **Pintu/jendela adalah elemen, bukan sekadar lubang.** Tanpa ini tidak ada `IfcDoor`/`IfcWindow`
  dan tidak ada item kusen di BOQ. Karena itu builder membangun kusen + daun/kaca sebagai grup
  tersendiri dengan attribute lengkap.
- **Fallback boolean.** `Group#subtract` hanya jalan bila geometri solid. Kalau gagal, dinding dipecah
  menjadi potongan di sekitar bukaan (bawah sill, atas lintel, sisi). Hasil visual sama.

### Lapisan 4 — Gambar 2D

Dua jalur, dan keduanya sah:

| Jalur | Kelebihan | Kekurangan |
|---|---|---|
| Generator DXF Python (`dxf_out.py`) | kop, dimensi, tabel jadwal, rekap RAB, konsisten dengan spec, bisa batch | bukan LayOut, jadi tidak ada sheet artistik |
| Scene SketchUp → export DWG/PDF | mengikuti model 3D apa adanya | perlu LayOut manual untuk tata letak |

## 3. Titik ekstensi (kalau nanti dikembangkan)

| Kebutuhan | Cara menambah tanpa membongkar sistem |
|---|---|
| Library komponen `.skp` sendiri (kursi, kran, lampu) | ganti isi `ComponentLib.build()` menjadi `model.definitions.load` + `add_instance` |
| Item pekerjaan baru | tambah `work_items` di kartu harga + kode di `finishes` spec — tidak ada kode program yang berubah |
| Rumus AHSP berbeda (SNI lain / harga kontraktor) | `rates/*.json` saja |
| Lantai 2, 3, ... | `levels[]` + objek dengan `level` berbeda; builder & BOQ sudah per-level |
| Ekspor Excel format kontraktor tertentu | `xlsx_out.py` (satu fungsi per sheet) |
| Aplikasi web/dashboard | pakai `autogen` sebagai library: `load_spec()` + `compute_report()` |
| IFC 4 | ubah `TABLE` + kunci dictionary di `ifc_tagger.rb` |

## 4. Alur kerja yang disarankan untuk proyek nyata

1. **Terima denah** → taruh di `inbox/`.
2. `ingest` → draft spec + preview. Cek skor keyakinan; kalau < 0,8 jangan lanjut tanpa koreksi.
3. **Rapikan spec** (nama ruang, pintu/jendela, finishing) — ini pekerjaan 15–40 menit per proyek,
   menggantikan 1–2 hari menggambar & menghitung manual.
4. `build` → RAB + gambar DXF; kirim penawaran.
5. SketchUp: *Generate* → model 3D untuk presentasi klien + IFC untuk koordinasi.
6. Revisi klien → ubah spec → ulangi langkah 4–5. Konsisten secara otomatis.

## 5. Kenapa Python + Ruby (bukan satu bahasa saja)

SketchUp 2022 hanya bisa diperintah lewat Ruby API — tidak ada API eksternal yang bisa membangun
geometri dari luar proses. Sebaliknya, Ruby di SketchUp tidak punya ekosistem untuk Excel, DXF, atau
computer vision yang layak dipakai produksi. Jadi pembagiannya:

- **Ruby** hanya melakukan apa yang MUSTAHIL dilakukan dari luar: membuat geometri, tag, scene, export.
- **Python** melakukan semua perhitungan & dokumen.

Hasilnya: logika bisnis (harga, rumus, BOQ) bisa diuji & diubah tanpa membuka SketchUp sama sekali.

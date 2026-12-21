# 06 — Integrasi antar-modul & dashboard enterprise

Dokumen ini menjelaskan **bagaimana satu pekerjaan yang dikerjakan beberapa modul
berbeda bisa menghasilkan satu RAB tanpa input ganda**, dan bagaimana setiap angka
turunan dapat diaudit sampai ke sumbernya.

---

## 1. Masalah yang diselesaikan

Kalau interior, struktur, plumbing, elektrikal, dan sipil dihitung sebagai aplikasi
terpisah, angka yang sama diketik berulang di lima tempat:

| Data | Diinput ulang di | Akibat bila berubah |
|---|---|---|
| luas ruang basah | plumbing, elektrikal, interior | titik saniter & lampu tidak ikut berubah |
| luas atap | eksterior, plumbing (roof drain) | jumlah roof drain salah |
| jumlah & ukuran footplat | struktur, sipil (galian) | volume galian & buang tanah salah |

AutoGen memindahkan data itu ke **model proyek bersama** dan **kontrak port**:

```
        model proyek bersama (rooms, atap, fasad, struktur, site)
                              │
        ┌─────────────────────┼─────────────────────────┐
        ▼                     ▼                         ▼
   interior ──rooms──► eksterior ──roof_area_m2──► plumbing
        │                 │                            │
        └──rooms──► elektrikal                         │
   struktur ──structure──► sipil ◄────water_demand─────┘
```

Sekali luas ruang berubah, **semua turunan dihitung ulang** pada run berikutnya —
tanpa mengedit spec modul lain.

---

## 2. Tiga lapisan integrasi

### 2.1 Model bersama — `python/autogen/core/model.py`

* `RoomModel` — `id, name, function, area_m2, level, wet, height_m`
* `ProjectModel` — bangunan (lantai, tinggi, atap, fasad, ruang) + site + struktur
* `classify_room(nama, fungsi)` — memetakan nama ruang Indonesia ke fungsi baku
  (`bathroom`, `kitchen`, `laundry`, `bedroom`, `living`, `office`, `service`, …)
  sekaligus menandai ruang basah
* `from_manifest_block(model)` — membaca blok `model` pada manifest proyek
* `merge_module_provides(model, provides)` — menyimpan hasil modul ke model

Blok `model` di manifest bersifat **opsional tetapi berotoritas**: bila ada, model
itulah penyedia port `rooms` (modul interior tetap boleh berjalan dan hasilnya
diverifikasi silang — selisih luas > 2 % dilaporkan sebagai peringatan).

### 2.2 Kontrak port — `python/autogen/core/integration.py`

Setiap modul mendeklarasikan **apa yang ia hasilkan** dan **apa yang ia butuhkan**:

| Modul | `provides` | `requires` |
|---|---|---|
| `interior` | `rooms`, `floor_area_m2` | — |
| `struktur` | `structure` (jumlah footplat, luas denah, kedalaman, volume beton) | `rooms` |
| `eksterior` | `roof_area_m2`, `facade_area_m2` | `rooms` |
| `grc` | `grc_area_m2` | — |
| `sipil` | `excavation_m3`, `disposal_m3` | `structure` |
| `plumbing` | `water_demand_lpd`, `wet_room_count`, `sanitary_fixtures` | `rooms` |
| `elektrikal` | `connected_load_va`, `light_points` | `rooms` |
| `piping` | `piping_total_m` | — |
| `jalan` | `road_length_m` | — |
| `jembatan` | `bridge_deck_area_m2` | — |

`order_modules()` melakukan **topological sort** sehingga penyedia port selalu
berjalan lebih dulu (interior → eksterior → plumbing; struktur → sipil). Siklus
dependensi dan port tanpa penyedia dilaporkan sebagai peringatan, bukan crash.

### 2.3 SharedContext — bus data + jejak audit

```python
ctx = SharedContext()
res = interior.run(spec, ratebook, out, ctx=ctx)
ctx.absorb(res)                      # mendaftarkan provides + events modul

luas, ok = ctx.consume("roof_area_m2", "plumbing",
                       rule="luas atap → jumlah & panjang roof drain",
                       detail="luas atap menentukan jumlah titik roof drain (±1/40 m²)",
                       unit="m2", confidence=CONF_MED)
```

`consume()` selalu mencatat `IntegrationEvent` — termasuk ketika port **tidak**
tersedia (`confidence="asumsi"`). Jadi asumsi tidak pernah tersembunyi: ia muncul
di papan integrasi dan di dokumen audit.

---

## 3. Rantai turunan yang sudah berjalan otomatis

| Dari | Ke | Aturan |
|---|---|---|
| `rooms` (interior/model) | eksterior | luas atap = luas lantai × faktor kemiringan + overhang; fasad = keliling × tinggi − bukaan |
| `rooms` | plumbing | closet/wastafel/shower **per fungsi ruang** (dapur tidak dapat closet), floor drain & kran per ruang basah, pipa 7 m air + 6 m limbah per ruang basah |
| `roof_area_m2` (eksterior) | plumbing | ±1 titik roof drain per 40 m² atap, panjang = 7 m/titik |
| `rooms` | elektrikal | 1 titik lampu per ±9 m² × faktor fungsi ruang; stop kontak per tabel fungsi; saklar = ⌈lampu/3⌉ |
| `structure` (struktur) | sipil | galian = (luas denah pondasi + ruang kerja 0,4 m) × kedalaman − volume beton − lantai kerja 50 mm → urugan + buangan |
| `water_demand_lpd` (plumbing) | piping | verifikasi kewajaran kapasitas line utilitas |

Contoh keluaran nyata (`demo-rumah-santoso`, 6 modul, 141 item):

```
JEJAK AUDIT (8 tautan)
[tinggi] model manifest → eksterior     7,0 ruang   rooms → luas atap & fasad
[tinggi] model manifest → plumbing      7,0 ruang   rooms → jumlah alat saniter & panjang pipa
[tinggi] model manifest → plumbing      3,0 ruang   rooms → titik saniter
[sedang] eksterior       → plumbing   136,6 m2      luas atap → jumlah & panjang roof drain
[tinggi] model manifest → elektrikal    7,0 ruang   rooms → titik lampu & stop kontak
[sedang] model manifest → elektrikal   41,0 titik   rooms → titik listrik
[tinggi] struktur        → sipil       12,0 m2      pondasi struktur → volume galian
[tinggi] struktur        → sipil        5,5 m3      pondasi struktur → galian & urugan
```

---

## 4. Degradasi anggun (dan jujurnya)

Kalau penyedia port tidak dijalankan (mis. proyek hanya berisi `sipil` + `piping`):

1. modul tetap berjalan dengan **asumsi yang dinyatakan di spec** (`assumed_footing`,
   `assumed_rooms`), dan
2. asumsi itu dicatat sebagai `IntegrationEvent(confidence="asumsi")` + peringatan
   di RAB, dan
3. bila spec tidak menyediakan asumsi sama sekali, modul **menolak menghitung**
   dengan pesan yang jelas — lebih baik gagal terang-terangan daripada mengarang angka.

---

## 5. API dan CLI (angka identik)

| Endpoint | Isi |
|---|---|
| `GET /api/v1/modules` | 10 modul + `group`, `version`, `provides`, `requires` |
| `GET /api/v1/projects` | manifest + `cost_policy` + `has_model` |
| `POST /api/v1/run` | RAB + `totals`, `by_discipline`, `items`, **`integration`** |
| `POST /api/v1/projects` | buat proyek baru dari dashboard |
| `GET /api/v1/files?path=…` | unduh XLSX/DXF/JSON hasil |
| `GET /api/v1/health` | jumlah modul & proyek, versi |

CLI:

```bash
cd python
python3 -m autogen.cli modules                       # daftar modul + port
python3 -m autogen.cli rab --project ../projects/demo-rumah-santoso/project.json
python3 -m autogen.cli integrasi --project ../projects/demo-rumah-santoso/project.json
python3 -m autogen.cli serve --port 8080             # dashboard
```

UI memanggil endpoint yang **sama** dengan CLI; tidak ada rumus harga di JavaScript,
sehingga angka di layar, di XLSX, dan di terminal selalu identik.

---

## 6. Dashboard (`app/static/index.html`)

Lima tab, tanpa dependensi eksternal (aman dipakai offline):

1. **Dashboard** — kartu modul bergrup (Arsitektur / Struktur / MEP / Sipil) berisi
   biaya, porsi subtotal, jumlah item/elemen, chip port keluar-masuk, ringkasan metrik.
2. **RAB Detail** — 100 % baris RAB: modul, kelompok, kode AHSP, uraian, asal/turunan
   (elemen + ruang), volume, harga satuan, jumlah; filter modul/kelompok/kata kunci; unduh CSV.
3. **Integrasi & Audit** — model proyek bersama, tabel kontrak port (penyedia → pemakai),
   dan jejak audit tiap tautan beserta kuantitas + tingkat keyakinan.
4. **Berkas Keluaran** — XLSX RAB, gambar DXF, JSON BIM, `rab-summary.json`.
5. **Denah → 3D** — unggah denah (DXF/PDF/raster) → verifikasi ruang → model 3D
   SketchUp (.rb/.dae/.obj) → jadikan proyek & hitung RAB. Detail: `docs/07`.

Panel kiri: pilih proyek, centang modul yang dijalankan, atur overhead/kontingensi/PPN/
pembulatan, lalu **Hitung RAB Terintegrasi**. Urutan eksekusi ditentukan server.

---

## 7. Menambah disiplin baru (resep 5 langkah)

1. Buat kartu harga `spec/rates/ahsp-<disiplin>.json` (lihat skema di `docs/05`).
2. Buat `modules/<disiplin>.py` dengan `INFO = ModuleInfo(...)` — isi `group`,
   `version`, `provides`, `requires`.
3. Tanda tangani `run(spec_path, ratebook, out_dir=None, ctx=None)`; pakai
   `ctx.consume(...)` untuk setiap data yang diambil dari modul lain, dan
   `res.provides = {...}` untuk data yang dibagikan.
4. Daftarkan di `modules/__init__.py` (`MODULES`, `MODULE_ORDER`) — urutan tak perlu
   dipikirkan, `order_modules()` akan mengurutkan sendiri.
5. Tambah spec contoh + tes di `python/tests/test_integrasi.py`.

Tidak ada perubahan yang diperlukan di pipeline, API, atau UI: modul baru otomatis
muncul di dashboard, terhitung di RAB, dan terurut sesuai kontrak port.

---

## 8. Batas yang jujur

* Integrasi bersifat **kuantitas**, bukan rekayasa: modul tidak memverifikasi bahwa
  pipa 25 m cukup secara hidraulis, atau bahwa 14 titik lampu memenuhi SNI lux.
* Model bersama adalah **ringkasan** (luas, jumlah, kedalaman) — bukan model geometri
  penuh. Tidak ada clash detection antar-MEP.
* Jalur pipa, jalur kabel, dan posisi lubang tetap input insinyur; modul hanya
  menghitung kebutuhan material dari data itu.
* Kewajaran hasil bergantung pada kebenaran spec. Kalau spec salah, RAB salah —
  yang bisa dijamin adalah **konsistensi** dan **jejak audit**-nya.


## Tab ke-6 — Model 3D Interaktif (360°)

Tab ini menampilkan model lengkap dalam satu canvas: arsitektur, **struktur
(pondasi footplat, sloof, kolom, ring balok)**, **pembesian**, dan **jaringan MEP
(elektrikal, plumbing, piping)**, plus figur manusia 1,7 m sebagai pembanding
skala. Kontrol: orbit 360° (geser), zoom (roda), pan (Shift/klik kanan), 6 preset
kamera (isometrik, atas, depan, samping, mata manusia 1,6 m, struktur & pondasi),
putar otomatis, dan 9 saklar lapisan. Data dari `GET/POST /api/3d/model`,
berkas dari `POST /api/3d/export`. Detail: `docs/08-model-3d-interaktif.md`.

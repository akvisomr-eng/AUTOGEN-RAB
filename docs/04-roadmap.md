# 04 — Roadmap & estimasi effort

Status hari ini (v0.1.0) sudah **dapat dipakai end-to-end** untuk satu proyek interior satu lantai.
Berikut rencana bertahap, disusun berdasarkan *apa yang paling cepat menghasilkan uang* lebih dulu.

Legenda effort: **S** = 1–3 hari, **M** = 1–2 minggu, **L** = 3–6 minggu (untuk 1 orang yang
menguasai Ruby API + Python).

---

## Fase 0 — yang sudah selesai ✅

| Item | Status |
|---|---|
| Skema spec + validator bersan pesan error yang menunjuk penyebab | ✅ |
| Takeoff & RAB 3 level (sederhana / AHSP / BIM) | ✅ |
| Workbook RAB 8 sheet | ✅ |
| Gambar DXF: denah+dimensi, plafon, jadwal & rekap | ✅ |
| Ingest DXF / PDF / raster + skor keyakinan + overlay preview | ✅ |
| Ekstensi SketchUp: dinding, bukaan, lantai, plafon, furnitur, dimensi | ✅ |
| Tag IFC + scene standar + takeoff model + export | ✅ |
| Panel HTML parameter | ✅ |
| Uji: 15 pytest + suite Ruby mock | ✅ |

---

## Fase 1 — "bisa dipakai untuk 10 proyek nyata" (2–3 minggu)

1. **Multi-lantai penuh** — *S*. Builder & BOQ sudah per level; yang kurang: tangga (parametrik),
   pelat lantai, dan pengecekan benturan void. Tangga parametrik: 15–20 baris di `ComponentLib`.
2. **Editor spec visual** — *M*. Form HTML (jalankan lokal, tanpa server) untuk mengedit ruang/wall/
   furnitur + preview denah PNG (pakai `render.py`). Ini yang membuat drafter non-teknis bisa memakai
   sistem tanpa membuka JSON.
3. **Library komponen `.skp` sendiri** — *S*. Ganti `ComponentLib.build()`: `model.definitions.load`
   lalu `add_instance` pada posisi & rotasi yang sama. Efeknya besar: model langsung "seperti studio".
4. **Pelekatan material per ruang** — *M*. Saat ini dinding memakai satu material cat. Solusi:
   buat "skin" finishing di tiap sisi ruang (offset 1 mm, dengan lubang di bukaan) sehingga warna
   dinding per ruang terlihat — dan bisa dipakai untuk render.
5. **Template LayOut manual** — *S* (manual, sekali kerja). 6–8 sheet dengan viewport terhubung ke
   nama scene yang selalu dibuat ekstensi (`01-Denah`, `02-Plafon`, …).

**Keluaran fase 1:** alur "denah klien → penawaran + gambar + model 3D" dalam < 1 jam per proyek.

---

## Fase 2 — "BIM yang bisa diterima konsultan" (3–4 minggu)

1. **IFC 4 + pengujian pembacaan** — *M*. Tambah skema di `ifc_tagger.rb`, verifikasi dengan
   IFC validator / BlenderBIM. Ini pekerjaan yang butuh iterasi, bukan sekali tulis.
2. **IfcSpace + zona** — *S*. Ruang sudah punya luas di takeoff; tinggal dibuat sebagai
   `IfcSpace` dengan `Pset_SpaceCommon` (sudah disiapkan di peta IFC).
3. **Clash check ringan** — *M*. Deteksi overlap bounding box antara furnitur dan bukaan/dinding
   (mis. wardrobe menutup jendela). Bisa dilakukan di Python dari spec saja, tanpa SketchUp.
4. **Revisi & versioning** — *S*. `spec` disimpan di git; tambahkan `revision` di `meta` dan
   bandingkan dua RAB (diff per item) — sangat berguna saat klien minta perubahan.
5. **Skema AHSP nasional lengkap** — *M*. Impor AHSP PUPR sebagai JSON (sekali kerja besar, tapi
   sekali jadi bisa dipakai semua proyek).

---

## Fase 3 — "produk" (6–10 minggu)

1. **Aplikasi desktop/web** — *L*. Python (FastAPI) + UI; SketchUp tetap dipakai lewat ekstensi
   yang memanggil `spec` dari server. Tujuan: banyak user, satu database harga.
2. **Database harga tersinkron** — *M*. Harga supplier (TB/ distributor) di-update berkala;
   semua proyek otomatis memakai harga terbaru saat regenerate.
3. **Rendering otomatis** — *M*. Enscape/V-Ray headless tidak tersedia; alternatif realistis:
   export model → render cloud, atau gunakan `04-Perspektif` + material yang lebih baik.
4. **DWGTwo-way (round-trip)** — *L*. Ubah DXF dari klien → spec → model → export DXF balik dengan
   layer standar kantor. Berguna kalau klien punya drafter sendiri.

---

## Risiko utama & mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Denah klien berantakan (scan miring, skala tidak jelas) | ingest gagal / meleset | wajibkan `--known-len`; sediakan checklist "3 hal yang harus ada di denah" |
| Perubahan API SketchUp di versi baru | ekstensi error | semua panggilan berisiko dibungkus `rescue`; ada suite mock untuk regresi cepat |
| Harga material berubah cepat | RAB usang | pisahkan kartu harga (sudah); versioning harga per tanggal |
| Ketergantungan pada 1 orang yang paham spec | bus factor | editor visual (fase 1.2) + dokumen ini |
| Ekspektasi "100% otomatis" dari klien internal | kekecewaan | komunikasikan skor keyakinan & langkah verifikasi (sudah built-in di laporan ingest) |

---

## Yang paling saya sarankan untuk dikerjakan berikutnya

Kalau harus memilih **satu**: **editor spec visual + library komponen `.skp`** (fase 1.2 & 1.3).
Dua hal itu mengubah sistem ini dari "alat teknisi" menjadi "alat studio" — dan tidak menyentuh
logika inti yang sudah teruji.

---

## Pembaruan fase 1b — Ekspansi multi-disiplin (SELESAI)

Permintaan berikutnya menambah cakupan di luar interior. Yang dikerjakan
(dan sudah diuji otomatis, 36 tes lulus):

| Kemampuan baru | Status | Bukti uji |
|---|---|---|
| Mesin RAB bersama (`core/rates`, `core/rab`, `core/rab_xlsx`) | ✅ | 70 item pekerjaan di 5 kartu harga, satu workbook untuk semua disiplin |
| Modul struktur + **BBS** + detail penulangan DXF | ✅ | BBS 22 baris, berat BBS = qty RAB (tes), rasio 130 kg/m³ |
| Modul GRC + **nesting + DXF + G-code + cutlist** | ✅ | 7 lembar pola, 14 berkas CNC, panel oversized diberi peringatan |
| Modul jalan + neraca cut/fill + potongan tipikal & long section DXF | ✅ | volume lapis dicek manual di tes, defisit timbunan dilaporkan |
| Modul jembatan + berat untuk crane | ✅ | volume dek & tiang pancang dicek manual di tes |
| **Aplikasi web** (stdlib, tanpa dependensi) + API | ✅ | 4 tes API, hitung RAB dari browser = angka CLI |
| Manifest proyek multi-disiplin + `autogen rab` | ✅ | 3 proyek demo, filter `--only` |

Yang **sengaja belum** dikerjakan (tetap butuh modul/integrator terpisah):

1. **Analisis struktur** (SAP2000/ETABS/FEM) — modul ini hanya menghitung kuantitas
   dari dimensi yang sudah didesain. Integrasi realistis: impor `.s2k`/tabel gaya
   dalam → desain tulangan tetap manual/software lain.
2. **Desain geometri jalan** (alinyemen lengkung, superelevasi, jarak pandang).
3. **Desain campuran beton/GRC & uji lab**, daya dukung tiang (PDA/kalendering).
4. **Post-processor CNC khusus** (Fanuc/Syntec/Siemens) — G-code saat ini generik GRBL.
5. **Integrasi BIM penuh untuk disiplin non-interior** — elemen IFC sudah dihasilkan
   sebagai data (`bim-elements.json`), tetapi pemetaan geometri 3D jalan/jembatan
   belum divisualisasikan di SketchUp.

Urutan prioritas berikutnya: (a) library komponen `.skp`, (b) editor spec visual di
aplikasi (form panel GRC, tabel STA jalan, tabel BBS), (c) impor hasil analisis
struktur, (d) post-processor CNC yang bisa dipilih per merek mesin.

---

## Pembaruan — Editor spec visual (Fase 1.2, SELESAI)

Tab **Editor Spec** di dashboard sekarang menjadi jalan masuk non-teknis ke
spec interior — tanpa membuka JSON:

| Kemampuan | Bukti |
|---|---|
| Muat spec interior dari `spec/` atau mulai dari template valid | `GET /api/spec`, `GET /api/spec/template` (`core/spec_editor.py`) |
| Form: proyek & kebijakan biaya, finishing, ruang (+polygon), dinding, bukaan, furnitur; tambah/hapus baris | tab "Editor Spec" di `app/static/index.html` |
| Validasi server = `Spec.validate()` CLI dengan semua kartu harga digabung | `POST /api/spec/validate`, 7 tes di `tests/test_spec_editor.py` |
| Simpan hanya ke dalam `spec/` (`spec/projects/<slug>.json` atau timpa berkas asal); spec tidak valid tidak pernah ditulis | `POST /api/spec/save` (422/409), traversal & `spec/rates/` ditolak |
| Dari spec tersimpan langsung jadi proyek & RAB terhitung | tombol "Buat proyek & hitung RAB" → `POST /api/projects` + `/api/run` |

Sisa Fase 1 yang belum: library komponen `.skp`, tangga/pelat multi-lantai
penuh, dan skin finishing per ruang di SketchUp.

---

## Pembaruan — Multi-lantai penuh (Fase 1.1, SELESAI)

| Kemampuan | Bukti |
|---|---|
| Tangga parametrik: beda elevasi level \u2192 jumlah tanjakan aktual, run, jejak, volume pelat miring + segitiga anak tangga, bekisting | `core/stairs.py` (`compute_stair`), TG-01 demo: 20 \u00d7 166 mm, run 4,75 m |
| Pelat lantai per level (`slab_thickness_mm`, `slab_polygon`/`slab_void`), luas bersih dari ruang level, volume & bekisting | `slab_quantities()`, BOQ grup I `AHSP-BETON-STR`/`AHSP-BEKI-STR` (kartu interior + material M35) |
| Cek benturan void: jejak tangga di luar `slab_void` pelat atas ditolak validator; void hilang = peringatan | `Spec.validate()` bagian tangga+pelat |
| Model 3D: anak tangga sebagai solid `IfcStairFlight`, pelat `IfcSlab` ber-void digambar sebagai bingkai; layer viewer "Kolom & balok" memuat tangga | `scene3d.build_scene`, `viewer3d.js` |
| Demo dua lantai end-to-end (validasi \u2192 BOQ \u2192 pipeline 35 item \u2192 model 3D) | `spec/projects/demo-rumah-dua-lantai.json`, `tests/test_multilantai.py` (9 tes) |
| Editor Spec bisa mengedit tangga & pelat per level | tab Editor Spec: kartu Tangga + Pelat |

Catatan sinkronisasi: kartu harga kini berisi 225 resource / 119 AHSP /
519 komponen (sebelumnya 224/117/511). Angka di landing & `docs/09`
tetap angka database Supabase sampai `tools/sync_supabase.py` dijalankan
ulang dengan kunci publishable.

Sisa Fase 1 yang belum: library komponen `.skp`, tangga di ekstensi
SketchUp Ruby (`ComponentLib`), dan skin finishing per ruang.

---

## Pembaruan — Skin finishing per ruang (Fase 1.4, SELESAI di jalur Python)

| Kemampuan | Bukti |
|---|---|
| Skin 12 mm di sisi dalam polygon tiap ruang, hanya bila `wall_skin` diaktifkan (default mati, model lama tidak berubah) | `scene3d._skin_pieces`, `stats.wall_skins` |
| Dipotong pada bentang bukaan ruang itu (proyeksi offset dinding ke tepi polygon); di bawah ambang/di atas kepala tetap terskin | uji titik tengah pintu/jendela kosong, pita bawah-ambang & atas-kepala ada |
| Dipecah per pita finishing BOQ (`wall_finish` + `wall_finish_lower`) dengan warna per kode finishing | R04: `TIL-3060` sampai 2100 mm, di atasnya `CAT-INT` |
| Tersedia di viewer 3D (checkbox *Skin finishing*, layer Arsitektur) dan ekspor denah\u21923D (checkbox *Skin finishing per ruang*) | `viewer3d.js`, tab Denah\u21923D & Model 3D |

Catatan: skin mengikuti tepi polygon ruang yang sejajar dinding (toleransi
sudut); tepi miring bebas tetap terskin penuh tanpa potongan bukaan bila
bukaannya tidak sejajar. Jalur ekstensi SketchUp Ruby (`builder.rb`) belum
memakai skin \u2014 gambarnya lewat ekspor `.rb` Python.

---

## Pembaruan — Jalur SketchUp Ruby lengkap (Fase 1.1/1.3/1.4, SELESAI)

Tiga item Fase 1 yang tertinggal di jalur Python kini ada di ekstensi Ruby
(`sketchup/interior_autogen/`), teruji lewat mock SketchUp di CI:

| Kemampuan | Bukti |
|---|---|
| Tangga parametrik di `ComponentLib.stair` — geometri identik Python (`PlanGeometry.stair_geometry` + `round_half_even`, supaya jumlah riser tidak meleset satu dari BOQ) | grup `Stair_<id>` di layer `AUTOGEN-TANGGA`, tag IFC `IfcStairFlight`; mock: demo TG-01 = 20 riser × 166 mm, run 4750 mm |
| Library komponen `.skp` — folder `sketchup/components/` + `components.json` memetakan tipe furnitur (atau `fur['component']`) ke berkas; definisi dimuat sekali (`model.definitions.load`) lalu `add_instance` pada posisi & rotasi spec | berkas belum ada → fallback parametrik; takeoff kini juga menghitung instance |
| Skin finishing per ruang di `builder.rb` — algoritma sama persis dengan `scene3d._skin_pieces` (potongan bukaan + pita `wall_finish_lower`), opt-in `wall_skins` (dialog ekstensi: checkbox baru) | material per kode+nama finishing; tag `IfcCovering/CLADDING` |

Batasan yang disengaja: pelat lantai ber-void **belum** digambar builder Ruby
(jalur ekspor Python sudah akurat; tangga Ruby berdiri tanpa pelat), dan
komponen `.skp` biner tetap dibuat manual di SketchUp lalu ditaruh di folder
library (tes memakai stand-in JSON di folder temporer). Sisa Fase 1 yang
belum: **template LayOut manual** (item 5) — sekali kerja manual di SketchUp,
scene untuk viewport-nya sudah selalu dibuat ekstensi (`01-Denah` dst.).

---

## Pembaruan — Clash check ringan (Fase 2.3, SELESAI)

| Kemampuan | Bukti |
|---|---|
| `window_blocked`: furnitur menutupi jendela ruangnya bila tingginya melewati ambang (kabinet rendah di bawah ambang tidak diperingatkan) | `core/clash.py`; spec contoh: wardrobe FUR-13/FUR-15 dilaporkan menutupi OPW-05/OPW-06 |
| `door_blocked`: furnitur menutupi bentang pintu pada garis dinding | patch bukaan setebal dinding dari `geometry.opening_jambs` |
| `outside_room`: sudut footprint di luar poligon ruang (> 10 mm) | `point_in_poly` + jarak ke tepi poligon |
| `furniture_overlap`: dua furnitur tumpang tindih, hanya bila rentang vertikalnya beririsan (kabinet atas di atas kitchen counter aman) | SAT poligon konveks, ambang 5 mm |
| Tersambung ke `Spec.validate()` sebagai warnings — tampil di CLI `validate`, pipeline, dashboard, dan editor spec (`/api/spec/validate`) | 9 tes baru di `tests/test_clash.py` |

Catatan: ini clash *ringan* tingkat denah (footprint 2D), bukan clash geometri
3D penuh — furnitur miring terhadap dinding, ambang pintu eksternal, dan
ayunan daun pintu belum dimodelkan.

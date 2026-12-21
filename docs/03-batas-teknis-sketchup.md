# 03 — Batas teknis SketchUp 2022 (dan cara menyiasatinya)

Dokumen ini ditulis supaya Anda tidak menemukan jebakan ini di tengah proyek berjalan.
Semua nomor di sini **spesifik untuk SketchUp 2022**.

---

## 1. LayOut tidak punya API scripting

**Fakta:** Ruby API SketchUp hanya mengakses model (`.skp`). Tidak ada API untuk membuat/mengedit file
LayOut (`.layout`) — tidak ada objek `Layout::Document`, tidak ada `LayOutObserver`.

**Artinya:** Anda tidak bisa mengotomatiskan pembuatan sheet ber-kop di LayOut lewat skrip.

**Siasat yang dipakai sistem ini:**

| Kebutuhan | Solusi |
|---|---|
| Denah + dimensi + tabel → DWG/DXF/PDF | `dxf_out.py` menggambar langsung dari spec (kop, dimensi, jadwal, rekap). Ini yang dipakai di `out/`. |
| Denah dari model 3D apa adanya | scene `01-Denah` → *File ▸ Export ▸ 2D Model* |
| Presentasi/Fotorealistis | LayOut **manual** sekali, simpan sebagai template `.layout`; tiap proyek baru, ganti `model reference`-nya |

Kalau nanti Anda ingin sheet LayOut yang benar-benar otomatis: buat **satu** template `.layout`
berisi 6–8 halaman kosong dengan viewport yang sudah terhubung ke scene bernama tetap
(`01-Denah`, `02-Plafon`, …, `04-Perspektif`). Skrip kita selalu membuat nama scene itu, sehingga
template otomatis "terisi" — dan itu memang cara kerja studio-studio besar.

## 2. Export IFC

**Fakta:** SketchUp **Pro** (bukan Make/Viewer) punya *File ▸ Export ▸ 3D Model ▸ IFC*. Exporter
membaca kelas IFC dari dictionary/classification pada entity, bukan dari nama grup.

**Yang dilakukan `ifc_tagger.rb`:**

- dictionary `IFC 2x3` dengan kunci `ifc_entity`, `ifc_global_id`, `ifc_name`,
  `ifc_predefined_type`, `ifc_tag`, `ifc_description`;
- dictionary `Pset_WallCommon`, `Pset_DoorWindowCommon`, `Pset_CoveringCommon`;
- dictionary `AutoGen` (khusus kita): `element_id`, `kind`, `level`, `room`, `boq_item`, `thickness_mm`, dst.

**Peringatan jujur:** penamaan kunci dictionary IFC bisa berbeda antar versi SketchUp/skema IFC.
Kalau hasil IFC Anda kosong kelasnya, buka `ifc_tagger.rb`, ubah tabel `TABLE` dan nama kunci — jangan
ubah geometri. Data asli kita tidak pernah hilang karena selalu ada di dictionary `AutoGen`.

Cek cepat setelah export: buka file `.ifc` dengan teks editor dan cari `IFCWALLSTANDARDCASE`. Kalau
tidak ada, pemetaannya belum kena.

## 3. Ruby 2.7, tanpa gem manager

**Fakta:** SketchUp 2022 membundel Ruby 2.7. Tidak ada `gem install` yang aman untuk user akhir.

**Aturan yang dipegang sistem ini:** nol dependensi eksternal. Yang dipakai hanya stdlib
(`json`, `csv`, `digest`) dan API SketchUp.

Kalau terpaksa memakai gem: taruh di dalam folder ekstensi dan `$LOAD_PATH.unshift` — jangan
mengandalkan gem global milik mesin user.

## 4. Boolean (`Group#subtract`) hanya untuk solid

**Fakta:** `subtract`, `union`, `intersect` (SketchUp 2019+) menuntut kedua objek berupa solid
manifold. Satu face yang tidak tertutup dan operasi langsung gagal.

**Siasat:** builder memeriksa `manifold?` dan membungkus pemotongan dengan `rescue`. Kalau gagal,
dinding dibangun ulang dalam mode **segmentasi**: potongan bawah-sill, atas-lintel, dan sisi kiri/kanan
bukaan. Hasil visual identik, kekurangannya hanya volume dinding tidak berupa satu solid.

Log di panel akan memberi tahu `Dinding W0x: boolean gagal -> mode segmentasi.` Kalau ini sering
muncul, biasanya karena koordinat dinding bertumpuk/duplikat di spec.

## 5. Scribble: Layer, Tag, dan `const_width`

- SketchUp 2020+ menamai layer sebagai **Tag**, tetapi API tetap `model.layers` — kode ini kompatibel.
- Sistem membuat 3 tag: `AUTOGEN-DINDING`, `AUTOGEN-FURNITUR`, `AUTOGEN-DIMENSI`.
  Scene `02-Plafon` otomatis menyembunyikan furnitur.
- Jangan rename tag-nya kalau ingin *Generate* ulang tetap bekerja (builder mencari nama tag).

## 6. Dimensi

`entities.add_dimension_linear` menghasilkan dimensi asosiatif yang **ikut berubah** bila geometri
diubah, tetapi tidak membaca spec. Karena itu dimensi dibuat setelah dinding, dan rantai ukur
mengikuti koordinat as dinding di spec. Kalau Anda menggeser dinding secara manual sesudah generate,
dimensi ikut bergeser — tetapi angka di RAB tidak (RAB dari spec). Ini kasus di mana Anda harus
mengubah spec, bukan model.

## 7. Performa

| Kondisi | Rekomendasi |
|---|---|
| < 30 ruang, < 200 furnitur | generate langsung, aman |
| 200–1000 furnitur | matikan opsi "Dimensi" saat uji coba, nyalakan di akhir |
| Banyak kurva (kursi bulat, kran) | turunkan segmen lingkaran di `ComponentLib.cylinder` (default 16) |
| Model > 150 MB | pisahkan per lantai menjadi beberapa `.skp`, gabungkan saat presentasi |

Selalu jalankan generate di dalam `start_operation/commit_operation` (sudah dilakukan builder) supaya
bisa **Ctrl+Z** sekali untuk membatalkan seluruh model.

## 8. Geometri & satuan

- SketchUp menyimpan panjang sebagai **inci** (Float). Semua angka di kode ini ditulis `nilai.mm`
  agar terbaca sebagai milimeter.
- `Length` mendukung `2.0 * 5.mm`. Tetapi **jangan** mencampur Float mentah dengan Length tanpa
  `.mm`/`.to_mm` — inilah sumber bug paling sering pada ekstensi CAD.
- Luas: `Face#area` dikembalikan dalam **inci²**. Konversi benar ke m²:
  `face.area.to_f * 0.00064516` (bukan `to_mm**2`). Bug ini sempat lolos dan tertangkap oleh
  `sketchup/test/run_mock_test.rb`.

## 9. Yang sengaja TIDAK dilakukan (dan alasannya)

| Tidak dilakukan | Alasan |
|---|---|
| Menyimpan parameter di dalam `.skp` (dynamic component) | data jadi terkurung di model; revisi tidak bisa di-diff/version-control |
| Live Components | butuh koneksi Trimble Identity & tidak bisa di-script penuh |
| Auto-nesting/auto-layout furniture | hasilnya selalu terlihat "hasil algoritma"; lebih cepat digeser manusia |
| Menggambar denah 2D di LayOut dari Ruby | tidak ada API-nya (lihat §1) |

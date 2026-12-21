# 02 — Referensi skema `project.spec.json`

File ini adalah kamus lengkap. Skema formal ada di `spec/schema/project.spec.schema.json`
(bisa dipakai untuk autocomplete di VS Code / JetBrains).

> **Aturan emas:** semua panjang **milimeter**. Kalau Anda memasukkan meter, seluruh RAB akan
> meleset 1000× — validator tidak selalu bisa menangkapnya, jadi biasakan menulis `8000` bukan `8`.

---

## 1. Blok `meta`

| Field | Wajib | Keterangan |
|---|---|---|
| `spec_version` | ✔ | `"1.0"` |
| `id` | | kode proyek; dipakai sebagai benih IFC GlobalId |
| `name`, `client`, `location` | | tampil di kop gambar & RAB |
| `unit` | ✔ | `"mm"` |
| `currency` | | default `"IDR"` |
| `rate_file` | | path kartu harga (relatif ke file spec) |
| `source` | | diisi otomatis saat ingest (`dxf`/`pdf`/`raster`) |
| `note` | | catatan bebas |

## 2. Blok `conventions`

| Field | Default | Arti |
|---|---|---|
| `wall_input` | `centerline` | dinding didefinisikan sebagai garis as + ketebalan |
| `wall_height_default` | 3200 | dipakai kalau `level.wall_height` kosong |
| `ceiling_drop_default` | 400 | plafon = tinggi dinding − drop |
| `skirting_height` | 100 | hanya untuk gambar; kuantitas skirting dihitung per meter |

## 3. Blok `cost_policy`

```json
"cost_policy": { "overhead_pct": 8.0, "contingency_pct": 5.0, "ppn_pct": 11.0, "rounding": 1000 }
```

Urutan perhitungan di RAB:

```
subtotal    = Σ (volume × harga satuan)
DPP         = subtotal + overhead% + kontingensi%
PPN         = DPP × ppn%
grand total = DPP + PPN, dibulatkan ke `rounding` rupiah
```

## 4. Blok `finishes` (katalog finishing)

```json
"TL-6060": { "name": "Keramik lantai 60x60 matte",
             "boq_item": "AHSP-FLR-600", "unit": "m2", "waste_pct": 5 }
```

- `boq_item` **harus** ada di `rates.work_items`, kalau tidak validator menolak.
- `waste_pct` hanya boleh untuk item yang memang dipotong (keramik, gypsum, list). Untuk cat dan
  unit (pintu), biarkan 0 supaya tidak dobel dengan koefisien material di AHSP.

## 5. Blok `levels`

```json
{ "id": "L1", "name": "Lantai 1", "elevation": 0, "wall_height": 3200 }
```

`elevation` adalah Z dasar lantai (mm). Lantai 2 misalnya `3300` (3200 dinding + 100 pelat).

## 6. Blok `walls`

| Field | Wajib | Keterangan |
|---|---|---|
| `id` | ✔ | unik, dipakai oleh `openings[].wall` |
| `level` | ✔ | ID level |
| `a`, `b` | ✔ | `[x, y]` mm — titik as (centerline) awal & akhir |
| `thickness` | ✔ | mm (150 eksterior, 100 partisi) |
| `height` | | default dari level |
| `type` | | `exterior` / `interior` / `partition` |
| `ifc_class` | | default `IfcWallStandardCase` |

**Arah A→B penting**: ia menentukan arah positif `offset` bukaan dan sisi normal kiri.

## 7. Blok `openings`

```json
{ "id": "OPD-02", "level": "L1", "wall": "W05", "room": "R03",
  "kind": "door", "type": "pintu_interior",
  "offset": 2200, "width": 800, "height": 2100, "sill": 0,
  "leaf": "single", "boq_item": "AHSP-DR-PNL" }
```

- `offset` = jarak dari titik A dinding ke **tepi kiri** bukaan (mm).
- Posisi tengah bukaan = `offset + width/2`.
- `sill` = tinggi ambang bawah (jendela 900, pintu 0).
- `room` menentukan ruang mana yang area finish-nya dikurangi. **Isi selalu**, kalau tidak area
  bukaan tidak terdeduksi dari cat dinding.
- `boq_item` menentukan cara hitung: kalau satuannya `m2` (mis. jendela aluminium) maka kuantitas =
  lebar × tinggi; kalau `unit`/`titik` maka = 1.

## 8. Blok `rooms`

```json
{ "id": "R04", "level": "L1", "name": "Kamar Mandi",
  "polygon": [[4650,4550],[7925,4550],[7925,6950],[4650,6950]],
  "floor_finish": "TL-3030", "wall_finish": "CAT-INT",
  "wall_finish_lower": { "finish": "TIL-3060", "height": 2100 },
  "ceiling": { "type": "flat", "finish": "GYP-9", "height": 2600,
               "paint": "CAT-PLH", "list": "LIST-GYP" },
  "extras": [ { "boq_item": "AHSP-SAN-FDR", "qty": 2, "unit": "unit" } ] }
```

Aturan penting:

1. **Polygon = sisi dalam dinding (face)**, bukan centerline. Kalau memakai centerline, luas ruang
   dan panjang skirting akan kelebihan.
2. `wall_finish_lower` membuat dua pita finishing tanpa dobel hitung: pita bawah (keramik) dan
   pita atas (cat) dihitung dari `ceiling.height − height pita bawah`.
3. `ceiling.height` menentukan tinggi bidang dinding yang dicat (dinding di atas plafon tidak dicat).
4. `extras` untuk pekerjaan yang tidak bisa dihitung dari geometri: backsplash, floor drain, downlight,
   stopkontak. Kalau bisa dihitung dari geometri, jangan pakai `extras` — biarkan engine yang hitung.

## 9. Blok `furniture`

```json
{ "id": "FUR-04", "room": "R02", "type": "wardrobe", "name": "Wardrobe 2400",
  "model_code": "WRD-240", "measure": "m2_front", "dims": [2400, 600, 2400],
  "position": [5850, 375], "rotation": 0,
  "boq_item": "AHSP-WRD-HPL", "finish": "HPL Oak" }
```

- `type` menentukan bentuk parametrik di SketchUp: `wardrobe`, `wall_cabinet`, `kitchen_base`,
  `tv_cabinet`, `bed`, `sofa`, `desk`, `dining_set`, `vanity`, `closet`, `shower`, `wall_panel`, `generic`.
- `dims` = `[x, y, z]` mm; untuk `bed` sumbu x = panjang (termasuk headboard).
- `position` = titik tengah footprint; `rotation` derajat berlawanan jarum jam.
- `elevation` untuk item yang menempel di dinding (kabinet atas, TV).
- `measure` menentukan kuantitas BOQ: `m1` (per meter lari), `m2` (per m²), `m2_front`
  (lebar × tinggi bidang depan), `unit`, `m3`.

## 10. Blok `project_extras`

Pekerjaan level proyek: proteksi & kebersihan, mobilisasi, cleaning akhir.
Format sama dengan `rooms[].extras`.

---

## 11. Cara menambah pekerjaan baru (5 menit)

Contoh: menambah "Wallpaper dinding".

1. Tambah material di `spec/rates/ahsp-interior.json`:
   ```json
   { "code": "M40", "name": "Wallpaper PVC 1.06 m", "unit": "roll", "price": 320000 }
   ```
2. Tambah pekerjaan:
   ```json
   { "code": "AHSP-WAL-WPR", "group": "C", "name": "Pasang wallpaper", "unit": "m2",
     "ahsp_ref": "custom", "markup_pct": 16,
     "components": [ {"ref":"M40","coef":0.06}, {"ref":"L03","coef":0.15}, {"ref":"L01","coef":0.08} ] }
   ```
3. Daftarkan kode finishing di spec proyek:
   ```json
   "WPR-01": { "name": "Wallpaper abu", "boq_item": "AHSP-WAL-WPR", "unit": "m2", "waste_pct": 8 }
   ```
4. Pakai di ruang: `"wall_finish": "WPR-01"`.

Tidak ada kode program yang perlu diubah. Ini inti desainnya: **katalog pekerjaan adalah data**.

## 12. Pesan validasi yang sering muncul

| Pesan | Penyebab & solusi |
|---|---|
| `Opening OPD-xx: offset+width melebihi panjang dinding` | bukaan melewati ujung dinding — geser `offset` atau perbaiki dinding |
| `Ruang Rxx: tinggi plafon melebihi tinggi dinding` | `ceiling.height` > `wall_height` |
| `Kode pekerjaan 'X' dipakai di spec tapi tidak ada di kartu harga` | tambahkan ke `work_items` |
| `Kode finishing 'Y' tidak didefinisikan` | salah ketik kode di `rooms`/`furniture` |
| `Satuan tidak cocok untuk 'AHSP-xx'` | mis. finishing mendefinisikan `m2` tapi kartu harga memakai `m1` |

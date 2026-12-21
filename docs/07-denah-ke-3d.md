# 07 — Denah (2D) → model 3D di SketchUp

Dokumen ini menjelaskan jalur **gambar denah → geometri 3D otomatis**, apa yang
benar-benar otomatis, dan apa yang tetap harus diputuskan manusia.

---

## 1. Alur satu tarikan

```
  DXF / PDF / PNG / JPG / BMP / TIF / DWG
        │
        ▼  ingest: deteksi dinding (vektor atau raster) + celah dinding = dugaan pintu
  draft spec  (walls, rooms, openings, levels)  ← semua finishing = default
        │
        ▼  VERIFIKASI MANUSIA (wajib): nama ruang, fungsi, tinggi dinding/plafon
  spec terverifikasi
        ├── ▶ model 3D:  .rb (SketchUp native) · .dae (COLLADA) · .obj · pratinjau SVG
        └── ▶ proyek RAB:  manifest → modul interior/struktur/... → XLSX RAB
```

Di dashboard: tab **Denah → 3D** (3 langkah), di terminal:

```bash
cd python
python3 -m autogen.cli ingest --input ../inbox/denah.dxf --out ../out/draft.spec.json --preview ../out/preview.png
python3 -c "from autogen.core import denah; print(denah.to_3d(__import__('json').load(open('../out/draft.spec.json')), '../hasil/3d', 'denah'))"
```

---

## 2. Format masukan (dan kejujurannya)

| Format | Cara baca | Akurasi | Catatan |
|---|---|---|---|
| **DXF** | vektor: rectangle/hatch dinding + double-line dipasangkan | terbaik (skor 1,00 pada denah uji) | jalur yang disarankan |
| **PDF** | vektor PDF, diukur lewat skala plot (default 1:100) atau mm/pt | baik bila skala plot benar | PDF hasil scan = raster (lihat bawah) |
| **PNG/JPG/BMP/TIF** | raster: Otsu + morfologi + deteksi kontur persegi | luas 3–8 % lebih kecil | **wajib kalibrasi skala** |
| **DWG** | butuh ODA File Converter | — | tanpa konverter: simpan sebagai DXF dulu |

### Label pintu/jendela di gambar ikut dibaca

Celah pada garis dinding hanya menangkap pintu. Jendela di gambar kerja biasanya
digambar sebagai simbol di dalam dinding plus label teks (`OPW-01`, "JENDELA",
"WINDOW"). `denah.read_opening_labels()` membaca label itu, `add_label_openings()`
memproyeksikannya ke dinding terdekat (toleransi 600 mm) lalu membuat bukaan:

| Label | Jenis | Ukuran bawaan | Sill | Item harga |
|---|---|---|---|---|
| `OPD-xx` / "PINTU" / "DOOR" | pintu | 900 × 2100 | 0 | `AHSP-DR-PNL` |
| `OPW-xx` / "JENDELA" / "WINDOW" | jendela | 1200 × 1200 | 900 | `AHSP-WN-ALU` |

Bukaan yang posisinya bertabrakan dengan pintu hasil deteksi celah tidak dibuat
dua kali. Setiap bukaan ditandai `_auto: true` + `_note` sehingga jelas mana yang
harus diperiksa; ukurannya bisa disunting langsung di draft spec. Pada denah uji:
**7 pintu + 8 jendela** — model 3D jadi 48 solid / 514 permukaan, dan RAB naik
dari 49 item (Rp 81,1 jt) ke **57 item (Rp 97,8 jt)** karena kusen/kaca jendela
ikut terhitung.

## Furnitur standar otomatis (penyekala ruang)

`denah.auto_furniture(rooms)` memasang massa furnitur standar sesuai **fungsi
ruang** yang diisi pada langkah 2 — kasur 160×200 + lemari + meja samping untuk
kamar tidur, sofa + meja tamu + kabinet TV untuk ruang tamu, meja dapur + meja
makan untuk dapur, kloset + shower + wastafel untuk kamar mandi, mesin cuci +
rak untuk area servis, bangku untuk teras. Potongan hanya dipasang bila muat
(lebar + jarak dinding ≤ ukuran ruang), jadi ruang kecil tidak dipenuhi furnitur.

Statusnya jujur: ini **bukan furnitur yang dibaca dari gambar**, hanya massa
penyekala supaya proporsi ruang terlihat benar saat dibuka di SketchUp. Semua
masuk layer `AUTOGEN-FURNITUR` sehingga bisa dihapus sekali klik, dan tidak
menambah item RAB. Bila draft sudah membawa `furniture` sendiri (mis. dari
`spec/example-project.json`), data itu yang dipakai — tidak ditimpa.

## Keterangan ukuran dipakai untuk menebak satuan

DXF kadang digambar dalam satuan yang tidak sama dengan keterangan ukurannya
(mis. geometri dalam cm, teks dimensi "8000" mm). `denah.read_declared_dimensions()`
membaca teks eksplisit dari entitas `DIMENSION` (`text` ≠ `<>`, atau `dimlfac` ≠ 1)
dan angka murni pada `TEXT`/`MTEXT`, lalu `detect_unit_scale()` mencoba kandidat
faktor (1 · 10 · 100 · 1000 · 0,1 · 0,01 · 0,001 · 25,4 · 2,54) dan memilih faktor
yang paling banyak cocok dengan panjang dinding (toleransi 2 %, minimal 2 kecocokan).

Bila faktor ≠ 1, geometri diskalakan (`_scale_result`) dan catatan
"satuan gambar dikalibrasi dari N keterangan ukuran (faktor 10)" muncul di langkah 2
dashboard serta di `confidence.notes`. Bila tidak ada teks ukuran eksplisit, satuan
mengikuti geometri (mm) dan tidak ada skala yang ditebak.

## Kalibrasi raster (dua cara)

1. **mm/px** — kalau tahu resolusi: hasil scan 1:100 @150 dpi ≈ 17 mm/px.
2. **panjang acuan** — ukur satu dinding yang sudah berlabel di gambar
   (mis. 4.800 mm = 245 px) → dihitung otomatis.

Tanpa salah satu, sistem **menolak** dengan pesan jelas. Sistem tidak menebak skala
karena tebakan skala = RAB yang salah tanpa disadari.

### DWG

DWG adalah format biner tertutup. Bila `ODAFileConverter` terpasang (atau
`ODA_FILE_CONVERTER` di-set), DWG dikonversi otomatis. Kalau tidak, pesan yang
muncul menjelaskan dua pilihan: *Save As → DXF* dari CAD, atau pasang konverter.
Ini batas nyata, bukan kekurangan yang disembunyikan.

---

## 3. Yang otomatis vs yang manual

| Otomatis | Manual (oleh manusia) |
|---|---|
| dinding: posisi, panjang, ketebalan, orientasi | memastikan semua dinding terbaca (cek pratinjau) |
| ruang: poligon, luas, centroid | **nama ruang** & fungsi (fungsi ditebak dari nama, bisa diubah) |
| dugaan pintu/jendela dari celah dinding (lebar 500–3000 mm) | pintu/jendela yang digambar utuh tanpa celah |
| geometri 3D: dinding berlubang, plat lantai, pintu, jendela, furnitur, atap | finishing (keramik, cat, plafon) |
| RAB dari spec terverifikasi | harga & kebijakan biaya (overhead/PPN) |

Nama ruang ikut "ditebak" dari kata kunci saat mengetik: *kamar mandi → bathroom*,
*dapur → kitchen*, *tidur → bedroom*, dst. Tetap bisa dikoreksi.

---

## 4. Kenapa dinding "berlubang" tanpa boolean

Operasi boolean (`subtract`) di SketchUp sering gagal pada solid yang tidak
sempurna. AutoGen memecah dinding menjadi **pier–sill–lintel**:

```
   dinding 4 m, pintu 900 (offset 500), jendela 1200 (offset 2000, sill 800)

   ┌──────┬──────────┬────────┬───────────────┬──────┐  ← lintel di atas bukaan
   │ pier │  pintu   │  pier  │   jendela     │ pier │
   │      │ (0–2100) │        │ (800–1800)    │      │
   └──────┴──────────┴────────┴───────────────┴──────┘

   + ambang (sill) di bawah jendela 0–800
```

Hasilnya: tidak pernah gagal, volume tetap benar, dan bentuknya sama dengan
hitungan RAB (dinding − bukaan). Daun pintu dan kaca jendela menjadi objek
terpisah supaya bisa dijadwalkan/dihitung.

---

## 5. Keluaran 3D

| Berkas | Isi | Cara pakai |
|---|---|---|
| `denah-*.rb` | skrip Ruby native: layer `AUTOGEN-DINDING/-LANTAI/-PINTU/-JENDELA/-FURNITUR/-ATAP`, material, label ruang, 3 scene kamera | SketsaUp → **Window → Ruby Console** → `load 'PATH/denah-xxx.rb'` |
| `denah-*.dae` | COLLADA 1.4.1, meter, Z-up, 1 material per kategori | **File → Import → .dae** |
| `denah-*.obj` + `.mtl` | mesh universal | Blender / Rhino / 3ds Max |
| `denah-*-pratinjau.svg` | isometrik dengan label ruang | dibuka di browser / dashboard |
| `denah-*-scene.json` | data adegan (solid, permukaan, stats) | integrasi lain |
| `spec-terverifikasi.json` | spec hasil verifikasi | dipakai ulang untuk RAB & revisi |

`.rb` adalah jalur terbaik: geometri menjadi objek SketchUp asli (bisa diedit,
diberi tag, di-render), bukan mesh impor.

---

## 6. Bukti bahwa ini berjalan

* `python3 -m pytest tests -q` → **94 tes lulus**, termasuk:
  * `ruby -c` pada berkas `.rb` yang dihasilkan (sintaks valid),
  * menjalankan `.rb` itu di **mock SketchUp API** → jumlah grup dan permukaan
    cocok dengan rencana (54 grup, 550 permukaan pada rumah contoh),
  * COLLADA diparse sebagai XML: jumlah `geometry` = jumlah `node`, satuan meter,
    `Z_UP`,
  * raster tanpa skala → ditolak dengan pesan; raster terkalibrasi → 7 ruang,
    luas dalam rentang wajar terhadap hasil vektor.
* Alur penuh sudah diuji di browser (Playwright): unggah DXF → verifikasi →
  model 3D → "Jadikan proyek & hitung RAB" → dashboard menampilkan **88 item,
  Rp 284.724.000** untuk rumah 88,8 m² dari denah (7 pintu + 8 jendela + 17
  furnitur, ditambah struktur + elektrikal + plumbing otomatis — lihat
  `docs/08-model-3d-interaktif.md`).

---

## 7. Batas teknis (jujur)

1. **Tidak ada AI pengenal simbol arsitektur.** Pintu/jendela hanya dideteksi dari
   celah dinding; pintu yang digambar utuh (blok pintu di atas garis dinding)
   tidak dikenali. Furnitur tidak dibaca dari gambar.
2. **Atap** hanya pelana sederhana dari bounding box (kemiringan & overhang bisa
   diatur). Atap limas/perisai/miring-tunggal belum ada.
3. **Satu lantai per gambar.** Denah bertingkat harus digambar per lantai dan
   digabung manual di spec (`levels`).
4. **Raster selalu butuh kalibrasi**, dan akurasinya 3–8 % di bawah vektor.
5. **Dinding lengkung/tidak ortogonal** belum didukung (yang dideteksi: segmen
   lurus dan persegi panjang).
6. **Tidak ada analisis struktur** dari model 3D; geometri ini untuk RAB, gambar
   kerja, dan presentasi — bukan dasar perhitungan gaya.

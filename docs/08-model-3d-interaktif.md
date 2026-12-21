# Model 3D interaktif, struktur, pembesian, dan jaringan MEP

Dokumen ini menjelaskan tab **Model 3D Interaktif** di dashboard: dari mana
geometrinya, apa yang bisa dilakukan di viewer, dan apa batasnya.

```
denah / spec proyek
   ├─ core/scene3d.py    → arsitektur: dinding, lantai, pintu, jendela, furnitur, atap
   ├─ core/struktur3d.py → pondasi footplat, sloof, kolom, ring balok + PEMBESIAN
   ├─ core/mep3d.py      → elektrikal, plumbing, piping (alat + jalur)
   └─ core/model3d.py    → digabung jadi satu model + manusia + 6 kamera
                              ├─ viewer canvas (orbit 360°) via /api/3d/model
                              └─ .rb / .dae / .obj / .svg / .json via /api/3d/export
```

## 1. Viewer: orbit 360°, kamera, manusia

Viewer dibuat dari nol dengan **canvas 2D + proyeksi perspektif** — tanpa CDN,
tanpa three.js, jadi tetap jalan walau komputer klien offline.

| Kontrol | Fungsi |
|---|---|
| Geser (klik kiri) | orbit 360° (azimut) + elevasi −85°…+89° |
| Roda mouse | zoom (dolly) |
| Shift + geser / klik kanan | geser tampilan (pan) |
| Chip kamera | 6 preset: **Isometrik, Atas (denah), Depan, Samping, Mata manusia (1,6 m), Struktur & pondasi** |
| Putar 360° | orbit otomatis (animasi) |
| Dinding tembus pandang | dinding/atap jadi transparan supaya jalur MEP & pembesian terlihat |
| Lapisan | 9 saklar: dinding & lantai, pintu & jendela, furnitur, atap, pondasi & sloof, kolom & balok, pembesian, elektrikal, plumbing, piping, manusia, label |
| Skala | bar 2 m, sumbu X/Y/Z berwarna, info orbit/elevasi/fps |

**Manusia** digambar sebagai figur berskala **1,7 m** (billboard) di ruang tamu,
satu ruang lain, dan di luar bangunan — supaya proporsi pintu, kolom, dan plafon
langsung terbaca.

## 2. Pekerjaan pondasi & pembesian (struktur3d)

Titik kolom diturunkan dari denah:

* **node utama** = ujung dinding, sudut, dan persilangan dinding → di sini dipasang
  **footplat** (12 titik pada denah contoh)
* **node antara** = dinding lebih panjang dari 3,5 m dipecah → **kolom praktis**
  (29 titik pada denah contoh)

Elemen yang dibangun (dimensi bawaan rumah 1 lantai, bisa diganti spec sendiri):

| Elemen | Dimensi bawaan | Tulangan |
|---|---|---|
| Footplat (P1) | 1000 × 1000 × 250, atas 50 mm di bawah plat lantai | D13–150 dua arah |
| Sloof (S1) | 200 × 350, dari −500 s.d. −120 | 4D13 + 2D10, sengkang D8–150 |
| Kolom praktis (K1) | 200 × 200, dari −120 s.d. atas dinding | 4D13, sengkang D8–200 |
| Ring balok (B1) | 150 × 250 di kepala dinding | 3D10 + 2D10, sengkang D8–200 |

**Pembesian digambar sebagai garis batang** (bukan solid) dengan warna merah
(tulangan utama) dan oranye (sengkang) — 522 garis pada denah contoh. Di SketchUp
garis ini masuk layer `AUTOGEN-PEMBESIAN` sehingga bisa diukur dan dipakai
sebagai acuan penulangan.

Spec struktur bisa dibuat otomatis dari denah (`struktur3d.default_struktur_spec`)
dan langsung dipakai modul RAB struktur — jadi **volume beton, bekisting, berat
besi, dan BBS** berasal dari geometri yang sama dengan yang Anda lihat.

## 3. Jaringan MEP (mep3d)

| Sistem | Yang digambar | Aturan jumlah |
|---|---|---|
| **Elektrikal** | panel, titik lampu (di plafon), saklar (h 1200), stop kontak (h 300), konduit dari panel ke tiap titik | lampu ≈ 1 titik / 12 m² per ruang; stop kontak per fungsi ruang (living 4, dapur 4, kamar 3, kamar mandi 1); saklar 1/ruang |
| **Plumbing** | tandon + kaki penyangga, pipa air bersih 25 mm dari tandon ke ruang basah, cabang ke alat, kloset/wastafel/shower/floor drain/kran/bak cuci, pipa limbah 75–100 mm ke septic tank, resapan, pipa udara | alat saniter memakai **template yang sama** dengan modul plumbing RAB (kamar mandi: 5 alat, dapur/servis: floor drain + kran) |
| **Piping** | line proses NPS 2–6", pipe rack, support, valve | dari spec piping (panjang, jumlah valve, jarak support) |

Contoh hasil pada denah uji: **11 titik lampu, 7 saklar, 20 stop kontak,
1 kloset, 1 wastafel, 1 shower, 3 floor drain, 3 kran**, air bersih 76 m,
limbah 65 m, 1 tandon, 1 septic tank.

## 4. Dari denah langsung jadi proyek 4 modul

Tombol **"Jadikan proyek & hitung RAB"** di tab Denah → 3D sekarang membuat
empat spec turunan otomatis:

1. `spec/projects/<slug>.json` — interior (dari denah)
2. `spec/projects/<slug>-struktur.json` — footplat/sloof/kolom/balok hasil
   `default_struktur_spec`
3. `spec/projects/<slug>-elektrikal.json`
4. `spec/projects/<slug>-plumbing.json`

Hasil pada demo `demo-denah-klien` (88,78 m², 7 ruang):

| Disiplin | Item | Isi penting |
|---|---|---|
| Interior | 57 | lantai, dinding, plafon, pintu, jendela, kusen |
| Struktur | 13 | 14,82 m³ beton K-250, 202,8 m² bekisting, **1.810 kg besi (122 kg/m³)** — footplat, sloof, 29 kolom, ring balok |
| Elektrikal | 7 | 13 titik lampu, 20 stop kontak, 7 saklar, panel 5 grup, feeder, grounding, penangkal petir |
| Plumbing | 11 | closet, wastafel, shower, floor drain, kran, pipa air 27 m, pipa limbah 27 m, pompa, tandon, septic, resapan |
| **Total** | **88 item** | **Rp 284.724.000** (Rp 3,21 jt/m² untuk 4 disiplin) — struktur Rp 103,0 jt · elektrikal Rp 22,7 jt · plumbing Rp 23,3 jt |

## 5. Ekspor ke SketchUp

`POST /api/3d/export` (atau tombol **Siapkan berkas SketchUp**) menulis
`.rb`, `.dae`, `.obj`, `.svg`, dan `.json` ke `out/3d/<slug>/`.
Skrip Ruby memuat **semua** bagian model:

Layer yang dibuat: `AUTOGEN-DINDING`, `-LANTAI`, `-PLAT`, `-PINTU`, `-JENDELA`,
`-FURNITUR`, `-ATAP`, `-PONDASI`, `-SLOOF`, `-KOLOM`, `-BALOK`, `-PEMBESIAN`,
`MEP-ELEKTRIKAL-TITIK`, `MEP-ELEKTRIKAL-JALUR`, `MEP-PLUMBING-ALAT`,
`MEP-PLUMBING-PIPA`, `MEP-PIPING-LINE`, `MEP-PIPING-SUPPORT`, `MEP-PIPING-VALVE`.

## 6. Batas yang jujur

1. **Bukan desain struktur.** Posisi kolom dari denah (jarak maksimum 3,5 m) dan
   dimensi bawaan rumah 1 lantai; tidak ada analisis momen/geser. Ganti dengan
   spec hasil desain (SAP2000/ETABS) bila ada.
2. **Jalur MEP skematik** — routing ortogonal dari panel/tandon ke titik; tidak
   memperhitungkan slope pipa limbah, tekanan, atau tabrakan antar-utilitas.
3. **Viewer memakai painter's algorithm** (bukan z-buffer): pada sudut tertentu
   garis di balik dinding bisa tetap terlihat. Pakai tombol *dinding tembus
   pandang* untuk membaca jaringan, atau ekspor ke SketchUp untuk tampilan pasti.
4. **Tidak ada render fotorealistik/bayangan** — ini viewer teknis, bukan mesin
   render.
5. Verifikasi `.rb` tetap lewat **mock SketchUp API** (SketchUp asli tidak
   tersedia di mesin ini): 160 grup, 0 gagal, 588 edge jaringan, 22 layer.

# 05 — Arsitektur Multi-Disiplin

Dokumen ini menjelaskan bagaimana satu mesin dipakai untuk **sepuluh disiplin**
(interior, eksterior, struktur, GRC, sipil, plumbing, elektrikal, piping, jalan,
jembatan) — dan di mana batas nyatanya.

> **Fase 2 menambahkan integrasi antar-modul.** Model proyek bersama, kontrak port,
> orkestrasi topologis, jejak audit, dan dashboard 4 tab dijelaskan terpisah di
> [`06-integrasi-enterprise.md`](06-integrasi-enterprise.md). Dokumen ini tetap
> berlaku sebagai penjelasan inti mesin + resep menambah disiplin.

---

## 1. Prinsip: satu mesin RAB, banyak modul geometri

```
                ┌──────────────────────────── core ───────────────────────────┐
   spec JSON →  │  units  ·  types (Quantity/ModuleResult)  ·  rates          │
   per disiplin │  nesting  ·  cnc  ·  rab  ·  rab_xlsx  ·  project/pipeline   │
                └───────────────▲──────────────────────────────┬──────────────┘
                                │ Quantity[]                   │ 1 workbook RAB
        ┌───────────────────────┴────────┐                     ▼
        │  modules/                      │            out/<proyek>/RAB-*.xlsx
        │  interior  struktur  grc       │            + gambar DXF/NC per modul
        │  jalan     jembatan            │
        └────────────────────────────────┘
```

Aturan yang membuat ini tetap sederhana:

1. **Modul hanya menghasilkan kuantitas.** Keluarannya `Quantity(boq_item, qty, unit, …)`.
   Modul **tidak** tahu harga, tidak tahu Excel, tidak tahu overhead/PPN.
2. **Harga hanya di `core/rates.py`.** Semua kartu harga digabung menjadi satu
   `RateBook`; kode pekerjaan yang sama dari file berbeda otomatis terdeteksi
   sebagai konflik.
3. **RAB hanya di `core/rab.py`.** Satu fungsi `build_rab(results, ratebook, policy)`
   untuk semua disiplin; total, overhead, kontingensi, PPN, pembulatan dihitung sekali.
4. **Excel hanya di `core/rab_xlsx.py`.** Sheet tetap (00–04) sama untuk semua
   proyek; setiap modul boleh menyumbang sheet tambahan lewat
   `result.extras["sheets"]` (mis. BBS besi, cutlist CNC, neraca galian).
5. **UI/CLI hanya memanggil `core/pipeline.run_project()`.** Angka di layar aplikasi
   dan angka di workbook berasal dari jalur kode yang sama.

Konsekuensinya: menambah disiplin baru (mis. mekanikal, plumbing, landscape)
**tidak menyentuh** core, Excel, CLI, maupun UI.

---

## 2. Struktur folder

```
python/autogen/
├── core/
│   ├── types.py        Quantity, ModuleResult, ModuleInfo   (kontrak)
│   ├── rates.py        RateBook: gabung kartu harga, harga satuan
│   ├── rab.py          build_rab(): harga + rekap per disiplin
│   ├── rab_xlsx.py     workbook RAB detail lintas disiplin
│   ├── nesting.py      shelf nesting part 2D → lembar
│   ├── cnc.py          lembar → DXF + G-code GRBL + cutlist
│   ├── project.py      manifest proyek, kartu harga, daftar proyek
│   └── pipeline.py     orkestrator: modul → RAB → berkas
├── modules/
│   ├── interior.py     adapter pipeline v0.1 (SketchUp intercept)
│   ├── struktur.py     kolom/balok/plat/pondasi → beton, bekisting, BBS
│   ├── grc.py          panel/krawangan → volume, mix, mold, pola CNC
│   ├── jalan.py        galian-timbunan, perkerasan, drainase, marka
│   └── jembatan.py     plat lantai, girder PC, abutment, tiang pancang
└── app/
    ├── server.py       REST API + server statis (stdlib, tanpa dependensi)
    └── static/index.html  antarmuka RAB (satu berkas, tanpa CDN)
```

---

## 3. Menambah disiplin baru (resep 3 langkah)

```python
# python/autogen/modules/mekanikal.py
from ..core.types import ModuleInfo, ModuleResult, Quantity

INFO = ModuleInfo(kind="mekanikal", label="Mekanikal & Plumbing",
                  description="...", icon="≈", outputs=["RAB detail"])

def run(spec_path, ratebook, out_dir=None):
    spec = json.load(open(spec_path))
    res = ModuleResult(kind=INFO.kind, label=spec["meta"]["name"], spec_path=spec_path)
    for duct in spec["ducts"]:
        panjang = duct["length_m"]
        res.quantities.append(Quantity(
            boq_item="AHSP-MEK-DUCT", qty=panjang, unit="m",
            discipline=INFO.kind, element_id=duct["id"], waste_pct=3))
    return res
```

1. Tulis modul dengan pola di atas (tanpa menyentuh core).
2. Daftarkan di `python/autogen/modules/__init__.py`:
   `MODULE_ORDER = [..., "mekanikal"]` dan `MODULES = {..., "mekanikal": mekanikal}`.
3. Tambah kode pekerjaan di `spec/rates/ahsp-mekanikal.json`.

Selesai — modul otomatis muncul di menu aplikasi, di `autogen modules`,
dan bisa dipakai di manifest proyek.

---

## 4. Modul yang tersedia

| kind | Label | Keluaran utama | Kode pekerjaan | Kartu harga |
|---|---|---|---|---|
| `interior` | Interior & Arsitektur | lantai/dinding/plafon/kusen/furnitur, DXF denah & plafon, feed SketchUp | `AHSP-*` interior (27 item) | `ahsp-interior.json` |
| `struktur` | Struktur Beton | beton per mutu, bekisting per tipe, **BBS besi**, detail penulangan DXF | `AHSP-BETON-K250/300/350`, `AHSP-BEKISTING-*`, `AHSP-BESI`, `AHSP-STELTING` | `ahsp-struktur.json` |
| `grc` | GRC & Fasad | volume GRC, mix, mold, angkur, sealant, **pola CNC + G-code** | `AHSP-GRC-BODY/MOLD/CNC/FINISH/REBAR/ANCHOR/SEAL/INSTALL` | `ahsp-grc.json` |
| `jalan` | Jalan Raya | volume lapis perkerasan, neraca cut & fill, saluran, gorong-gorong, marka | `AHSP-JLN-GALIAN/TIMBUNAN/LPA/LPB/AC-WC/AC-BC/PRIME/TACK/DRAIN-*/GORONG/MARKA/MOBILISASI` | `ahsp-jalan.json` |
| `jembatan` | Jembatan | plat lantai, girder PC, abutment/pilar, tiang pancang, bearing, siar muai | `AHSP-JBT-BETON/BEKISTING/BESI/GIRDER-PC/PANCANG/BEARING/EXPANSION/RAILING/WATERPROOF/ASPAL` | `ahsp-jembatan.json` |
| `eksterior` | Eksterior, Atap & Lanskap | atap dari luas ruang, fasad, talang, lisplang, paving, kanstin, kanopi, pagar, taman | `AHSP-EXT-RANGKA-ATAP/ATAP-*/TALANG/LISPLANG/ACI-FASAD/CAT-FASAD/PAVING/KANSTIN/KANOPI/PAGAR-BATA/TAMAN` | `ahsp-eksterior.json` |
| `plumbing` | Plumbing & Sanitair | alat saniter per fungsi ruang, pipa air/limbah, roof drain, tandon, pompa, biofilter, resapan | `AHSP-SA-*`, `AHSP-PL-*`, `AHSP-PK-*` | `ahsp-plumbing.json` |
| `elektrikal` | Elektrikal & Penerangan | titik lampu/stop kontak/saklar dari luas & fungsi ruang, beban, panel, feeder, grounding, petir | `AHSP-EL-*` | `ahsp-elektrikal.json` |
| `sipil` | Sipil & Pekerjaan Tanah | galian–urugan–buang dari data pondasi, lantai kerja, retaining, saluran site, dewatering | `AHSP-SP-*` | `ahsp-sipil.json` |
| `piping` | Piping & Utilitas | takeoff line list: pipa per NPS, support, valve, insulasi, hydrotest | `AHSP-PP-*` | `ahsp-piping.json` |

Total: **108 item pekerjaan**, 142 material, 37 upah di 10 kartu harga.

Setiap modul mendeklarasikan kontrak data di `INFO.provides` / `INFO.requires`;
lihat `docs/06` untuk tabel lengkap dan rantai turunannya.

---

## 5. Batas teknis per disiplin (jujur, bukan pemasaran)

| Disiplin | Bisa dikerjakan mesin ini | **Tidak** dikerjakan (butuh modul/integrator lain) |
|---|---|---|
| Interior | geometri dari denah, BOQ 3 level, RAB, DXF, model SketchUp, dimensi | desain estetika, render fotorealistik |
| Struktur | volume beton, bekisting, berat besi, **BBS**, rasio kg/m³, detail penulangan | **analisis struktur** (momen/geser/lendutan), desain tulangan, output SAP2000/ETABS |
| GRC | luas/volume, mix, kebutuhan mold, angkur, pola CNC + G-code, berat | desain ketahanan panel terhadap angin/gempa, uji lab campuran |
| Jalan | volume lapis, neraca galian-timbunan, saluran, marka, mobilisasi | **alinyemen lengkung + superelevasi**, desain tebal perkerasan dari lalu lintas, volume dari model permukaan tanah |
| Jembatan | volume atas & bawah sederhana, jumlah girder, tiang pancang, berat untuk crane | **analisis & desain struktur**, jembatan skew/lengkung/cable-stayed, daya dukung tiang (PDA/kalendering) |
| CNC | nesting, DXF pola, G-code GRBL, cutlist | post-processor khusus (Fanuc/Siemens/Syntec memerlukan penyesuaian header) |

Prinsipnya: **kuantitas dan RAB bisa otomatis; keputusan rekayasa tetap milik insinyur.**
Modul menerima dimensi/tulangan/tebal dari hasil desain, lalu menghitung bahan,
biaya, dan gambar bantu.

---

## 6. Alur CNC (GRC → mesin)

```
spec panel  →  geometri panel (rect/circle/polygon) + pola lubang
            →  jumlah cetakan = ceil(qty / reuse)
            →  nesting ke lembar (kerf, margin, grain)
            →  DXF per lembar (outline + lubang + label)
            →  G-code GRBL per lembar (multi-Z pass, bor lubang)
            →  cutlist (label, ukuran, qty, lembar)
```

Parameter mesin ada di spec (`material.board`): ukuran lembar, kerf, margin,
diameter tool, feed, plunge, RPM. Tidak ada yang hard-code, karena setiap
bengkel berbeda.

Contoh keluaran (proyek demo GRC): **7 lembar pola, 10 part, utilisasi 53 %,
1 panel (krawangan D1800) dibuatkan lembar khusus** karena lebih besar dari
lembar 2440×1220 mm — sistem memberi peringatan, bukan diam-diam gagal.

---

## 7. Manifest proyek & pipeline

`projects/<slug>/project.json`:

```json
{
  "id": "PRJ-2026-100",
  "name": "Ruko Griya Mastrip",
  "cost_policy": { "overhead_pct": 8, "contingency_pct": 5, "ppn_pct": 11, "rounding": 1000 },
  "modules": [
    { "kind": "interior", "spec": "spec/example-project.json" },
    { "kind": "struktur", "spec": "spec/examples/struktur-project.json" }
  ]
}
```

Kalau `rate_files` tidak diisi, **semua** kartu harga di `spec/rates/*.json`
dipakai, sehingga kode pekerjaan lintas disiplin selalu bisa dihargai.

Perintah:

```bash
cd python
python3 -m autogen.cli modules                       # daftar modul + kartu harga
python3 -m autogen.cli rab --project ../projects/demo-ruko-mastrip/project.json --out ../out/rab
python3 -m autogen.cli rab --project ../projects/demo-jalan-jembatan/project.json --only jalan
python3 -m autogen.cli serve --port 8080             # aplikasi web
```

---

## 8. Aplikasi web (RAB detail langsung dari aplikasi)

`python3 -m autogen.cli serve` menjalankan server stdlib (tanpa Flask/FastAPI)
yang menyajikan UI + API:

| Method | Endpoint | Fungsi |
|---|---|---|
| GET | `/` | antarmuka RAB (HTML tunggal, tanpa CDN) |
| GET | `/api/modules` | daftar modul disiplin + `group`, `version`, `provides`, `requires` |
| GET | `/api/projects` | daftar proyek di `projects/` |
| GET | `/api/projects/<slug>` | detail proyek + modul + hasil terakhir |
| GET | `/api/specs` | spec yang bisa dipilih saat membuat proyek |
| POST | `/api/run` | hitung RAB (`{slug, modules, cost_policy}`) — hasil memuat `integration` (port + jejak audit) |
| POST | `/api/projects` | buat proyek baru (multi-spec) |
| POST | `/api/policy` | ubah overhead/kontingensi/PPN/pembulatan |
| GET | `/api/files?path=` | unduh berkas hasil (XLSX, DXF, NC, JSON) |
| GET | `/api/health` | status server, jumlah modul & proyek |

Semua endpoint juga tersedia berawalan `/api/v1/`.

Alur pemakaian: pilih proyek → centang modul → atur kebijakan biaya →
**Hitung RAB Terintegrasi** → tab Dashboard (kartu modul bergrup), RAB Detail
(semua baris + asal/turunan), Integrasi & Audit (model bersama, kontrak port,
jejak turunan), dan Berkas Keluaran. Semua perhitungan terjadi di server yang
sama dengan CLI — tidak ada rumus harga di browser.

---

## 9. Hasil contoh (dari `tools/make_all.sh`)

| Proyek | Modul | Item | Subtotal | Grand total |
|---|---|---|---|---|
| demo-ruko-mastrip | interior + struktur | 118 | Rp 647.372.481 | **Rp 811.999.000** |
| demo-jalan-jembatan | jalan + jembatan | 38 | Rp 8.872.623.636 | **Rp 11.325.904.000** |
| demo-fasad-masjid | grc | 39 | Rp 107.004.348 | **Rp 136.591.000** |
| demo-rumah-santoso | interior + struktur + eksterior + plumbing + elektrikal + sipil | 141 | Rp 432.956.406 | **Rp 543.057.000** |
| demo-pabrik-utilitas | sipil + elektrikal + piping | 35 | Rp 172.883.819 | **Rp 220.686.000** |

Angka kunci per disiplin (sudah dicek kewajarannya):

- Struktur ruko 2 lantai 192 m²: 73,6 m³ beton, 615,8 m² bekisting, 10,8 ton besi,
  **rasio 147 kg/m³**, Rp 2,48 juta/m² lantai.
- Jalan 1,2 km (6 m): Rp 915 ribu/m² termasuk saluran 2,05 km, **defisit timbunan
  270 m³** (dilaporkan sebagai peringatan).
- Jembatan 30 m × 10 m: 364 m³ beton, girder 30,2 ton/unit, Rp 7,6 juta/m² lantai.
- GRC 128 m²: 2,93 m³ GRC, 5,4 ton, 1.236 lubang pola, Rp 1,05 juta/m².
- Rumah Santoso 96 m² lengkap 6 disiplin: Rp 5,66 juta/m² — dengan **8 tautan
  integrasi** (ruang → atap/fasad → roof drain; ruang → titik lampu; ruang basah →
  saniter; footplat → galian/urugan/buang).
- Pabrik utilitas (tanpa modul struktur): sipil memakai `assumed_footing` dan
  mencatatnya sebagai **asumsi** di jejak audit — bukan diam-diam.

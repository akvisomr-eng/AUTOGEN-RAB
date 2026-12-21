# inbox/

Taruh denah mentah dari klien di sini, lalu jalankan:

```bash
cd python
python -m autogen.cli ingest --input ../inbox/nama-file.dxf --out ../out/draft.spec.json
```

Atau lewat Python:

```python
from autogen.ingest_dxf import ingest
hasil = ingest("../inbox/denah.dxf", preview_path="../out/preview.png")
```

## Checklist agar hasil ingest bagus

1. **Skala diketahui.** Ada teks dimensi di gambar, atau Anda tahu lebar total bangunan.
2. **Dinding digambar sebagai garis ganda / pita terisi**, bukan satu garis tipis.
3. **Layer dipisah** (DINDING, PINTU, JENDELA, FURNITUR, TEKS). Layer furnitur/teks otomatis diabaikan
   untuk DXF; untuk raster semuanya bercampur sehingga akurasi turun.
4. **Denah tidak dirotasi miring.** Luruskan dulu ke sumbu X/Y (toleransi 2°).
5. **Simpan DXF asli** kalau ada — akurasi 99% vs 95% (raster), dan pintu/jendela ikut terbaca.

File hasil ingest **selalu berupa draft**: nama ruang, pintu/jendela, dan finishing belum diisi.
Itu memang disengaja — verifikasi manusia adalah bagian dari desain sistem ini.

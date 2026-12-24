# Library Komponen `.skp`

Folder ini adalah library komponen SketchUp milik sendiri (roadmap Fase 1.3).
Ekstensi memakai isinya untuk mengganti builder furnitur parametrik:

1. `components.json` memetakan **tipe furnitur** di spec ke berkas `.skp`.
   Nama komponen eksplisit di spec — contoh `"component": "sofa-kulit"` pada
   satu item furnitur — didahulukan atas tipe furniturnya.
2. Saat model dibangun, definisi `.skp` dimuat **sekali**
   (`model.definitions.load`), lalu setiap furnitur bertipe itu ditempatkan
   sebagai **instance** (`entities.add_instance`) pada posisi & rotasi yang
   sama persis seperti versi parametrik.
3. Berkas yang **belum ada** di folder ini diabaikan: furnitur tetap dibangun
   parametrik (kotak-kotak ComponentLib), jadi model tidak pernah gagal hanya
   karena library belum diisi.

## Menambah komponen

1. Buat komponen di SketchUp dengan origin di **tengah alas, di lantai**
   (sumbu x/y di tengah footprint, z = 0 di lantai) — konvensi yang sama
   dengan builder parametrik, supaya penempatannya pas.
2. Simpan sebagai `.skp` di folder ini, mis. `sofa.skp`.
3. Daftarkan di `components.json` bila belum ada:

   ```json
   "sofa": { "file": "sofa.skp", "name": "Sofa" }
   ```

   Nilai juga boleh berupa string nama berkas saja: `"sofa": "sofa.skp"`.
   Field `name` membuat definisi yang sudah ter-load dipakai ulang tanpa
   memuat ulang berkasnya.

4. Podium/skala tidak diubah ekstensi: komponen .skp pertama kali dipakai
   apa adanya (skala dari spasinya sendiri di SketchUp). `dims` di spec
   hanya dipakai jalur parametrik.

## Catatan

- Komponen library hanya dipakai oleh **ekstensi SketchUp** (`builder.rb`).
  Ekspor `.rb` dari Python (`scene3d.py`) selalu parametrik, karena berkas
  `.skp` biner tidak bisa dibuat di luar SketchUp.
- Tes otomatis (`sketchup/test/run_mock_test.rb` seksi 9) memakai berkas
  `.skp` stand-in berisi JSON di folder temporer — di SketchUp nyata
  berkas `.skp` biner yang dimuat apa adanya.

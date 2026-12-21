-- AUTOGEN-RAB — seed awal (diterapkan ke Supabase aijsrcgibjevyczcuhea pada 2026-12-21)
-- Harga & koefisien adalah CONTOH Mojokerto/Jatim yang dapat diedit, bukan harga resmi.
-- Jalankan setelah 20261221013200_initial_autogen_rab_schema.sql.

INSERT INTO public.price_library (code,name,unit,category,price,region,source) VALUES
('BH-PC50','Semen Portland 50 kg','sak','Bahan',65000,'Mojokerto / Jatim','Contoh 2026 — edit sesuai survei'),
('BH-PASIR-PASANG','Pasir pasang','m3','Bahan',185000,'Mojokerto / Jatim','Contoh 2026'),
('BH-PASIR-URUG','Pasir urug','m3','Bahan',150000,'Mojokerto / Jatim','Contoh 2026'),
('BH-PASIR-BETON','Pasir beton','m3','Bahan',205000,'Mojokerto / Jatim','Contoh 2026'),
('BH-BATU-KALI','Batu kali / belah','m3','Bahan',255000,'Mojokerto / Jatim','Contoh 2026'),
('BH-BATA','Bata merah','bh','Bahan',1100,'Mojokerto / Jatim','Contoh 2026'),
('BH-KERIKIL','Kerikil / split beton','m3','Bahan',290000,'Mojokerto / Jatim','Contoh 2026'),
('BH-AIR','Air','m3','Bahan',12000,'Mojokerto / Jatim','Contoh 2026'),
('BH-BESI10','Besi beton ulir 10 mm','kg','Bahan',14500,'Mojokerto / Jatim','Contoh 2026'),
('BH-KAWAT','Kawat bendrat','kg','Bahan',25000,'Mojokerto / Jatim','Contoh 2026'),
('BH-TRIPLEK','Triplek bekisting 18 mm','lbr','Bahan',185000,'Mojokerto / Jatim','Contoh 2026'),
('BH-KAYU-BKS','Kayu bekisting / kaso','m3','Bahan',2800000,'Mojokerto / Jatim','Contoh 2026'),
('BH-KERAMIK','Keramik lantai 40x40 cm','m2','Bahan',85000,'Mojokerto / Jatim','Contoh 2026'),
('BH-CAT-DALAM','Cat tembok interior','kg','Bahan',48000,'Mojokerto / Jatim','Contoh 2026'),
('BH-CAT-LUAR','Cat tembok eksterior','kg','Bahan',62000,'Mojokerto / Jatim','Contoh 2026'),
('BH-BATA-RINGAN','Bata ringan AAC','m3','Bahan',680000,'Mojokerto / Jatim','Contoh 2026'),
('BH-PLAMIR','Plamir / dempul','kg','Bahan',18000,'Mojokerto / Jatim','Contoh 2026'),
('BH-PAKU','Paku & sekrup campuran','kg','Bahan',28000,'Mojokerto / Jatim','Contoh 2026'),
('BH-MINYAK-BKS','Minyak bekisting','liter','Bahan',22000,'Mojokerto / Jatim','Contoh 2026'),
('UP-PEKERJA','Pekerja','OH','Upah',110000,'Mojokerto / Jatim','Contoh upah harian 2026'),
('UP-TUKANG-BATU','Tukang batu','OH','Upah',135000,'Mojokerto / Jatim','Contoh upah harian 2026'),
('UP-TUKANG-BETON','Tukang beton','OH','Upah',135000,'Mojokerto / Jatim','Contoh upah harian 2026'),
('UP-TUKANG-KAYU','Tukang kayu','OH','Upah',140000,'Mojokerto / Jatim','Contoh upah harian 2026'),
('UP-TUKANG-BESI','Tukang besi','OH','Upah',140000,'Mojokerto / Jatim','Contoh upah harian 2026'),
('UP-TUKANG-CAT','Tukang cat','OH','Upah',135000,'Mojokerto / Jatim','Contoh upah harian 2026'),
('UP-TUKANG-UBIN','Tukang ubin / keramik','OH','Upah',140000,'Mojokerto / Jatim','Contoh upah harian 2026'),
('UP-KEPALA','Kepala tukang','OH','Upah',165000,'Mojokerto / Jatim','Contoh upah harian 2026'),
('UP-MANDOR','Mandor','OH','Upah',175000,'Mojokerto / Jatim','Contoh upah harian 2026'),
('AL-MOLEN','Beton molen mini (sewa)','hari','Alat',350000,'Mojokerto / Jatim','Contoh sewa'),
('AL-STAMPER','Stamper tanah (sewa)','hari','Alat',300000,'Mojokerto / Jatim','Contoh sewa'),
('AL-VIBRATOR','Vibrator beton (sewa)','hari','Alat',275000,'Mojokerto / Jatim','Contoh sewa')
ON CONFLICT (code) DO NOTHING;

INSERT INTO public.ahsp_templates (code,name,unit,division,description) VALUES
('AHSP-01','Pembersihan lapangan dan pembersihan lokasi','m2','Pekerjaan Persiapan','Contoh AHSP — dapat diedit'),
('AHSP-02','Galian tanah biasa sedalam 1 meter','m3','Tanah & Pondasi','Contoh AHSP — dapat diedit'),
('AHSP-03','Urugan kembali bekas galian','m3','Tanah & Pondasi','Contoh AHSP — dapat diedit'),
('AHSP-04','Urugan pasir di bawah pondasi','m3','Tanah & Pondasi','Contoh AHSP — dapat diedit'),
('AHSP-05','Pondasi batu kali campuran 1 PC : 4 PP','m3','Tanah & Pondasi','Contoh AHSP — dapat diedit'),
('AHSP-06','Beton mutu fc 19,3 MPa (K-225)','m3','Struktur Beton','Contoh AHSP — dapat diedit'),
('AHSP-07','Pembesian beton bertulang per 100 kg','100 kg','Struktur Beton','Contoh AHSP — dapat diedit'),
('AHSP-08','Pasangan dinding bata merah spesi 1:4','m2','Dinding','Contoh AHSP — dapat diedit'),
('AHSP-09','Plesteran dinding spesi 1:4','m2','Dinding','Contoh AHSP — dapat diedit'),
('AHSP-10','Pemasangan keramik lantai 40x40 cm','m2','Lantai','Contoh AHSP — dapat diedit'),
('AHSP-11','Pengecatan dinding tembok','m2','Finishing','Contoh AHSP — dapat diedit')
ON CONFLICT (code) DO NOTHING;

-- Komponen AHSP (57 baris, terhubung ke price_library berdasarkan code) dan
-- verifikasi jumlahnya telah diterapkan ke Supabase pada 2026-12-21.
-- Definisi komponen yang sama (koefisien per komponen) hidup di src/lib/seedData.ts
-- agar aplikasi dapat berjalan dalam mode lokal tanpa Supabase.

-- Desain contoh "Rumah Tinggal Tipe 45 — Contoh Desain" (9 dinding, 6 ruangan, 6 bukaan)
-- juga telah diterapkan ke Supabase pada 2026-12-21 melalui migration design_2d_3d_tables;
-- koordinat yang sama hidup di src/lib/designMath.ts (makeHouseDesign) untuk mode lokal.

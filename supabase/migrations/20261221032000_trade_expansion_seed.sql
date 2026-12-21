-- AUTOGEN-RAB — Perluasan bidang teknis (seed tambahan)
-- Menambahkan harga pustaka, template AHSP (kode 12-39), dan proyek contoh ke-4.
-- Aman dijalankan ulang: memakai ON CONFLICT DO NOTHING pada kolom kode unik.

insert into public.price_library (code,name,unit,category,price,source,region)
values
('BH-PIPA34','Pipa PVC 3/4"','m','Bahan',18500,'Contoh','Jatim (Mojokerto)'),
('BH-LEM-PVC','Lem PVC','kaleng','Bahan',45000,'Contoh','Jatim (Mojokerto)'),
('BH-CLOSET','Closet duduk + tangki set','unit','Bahan',1450000,'Contoh','Jatim (Mojokerto)'),
('BH-WASTAFEL','Wastafel + tiang/kabinet set','unit','Bahan',850000,'Contoh','Jatim (Mojokerto)'),
('BH-KRAN','Kran & fitting sanitair','set','Bahan',185000,'Contoh','Jatim (Mojokerto)'),
('BH-SEPTIC','Septic tank beton pracetak 1500 L','bh','Bahan',2850000,'Contoh','Jatim (Mojokerto)'),
('BH-KABEL-NYM','Kabel NYM 2x2,5 mm²','m','Bahan',12500,'Contoh','Jatim (Mojokerto)'),
('BH-FITTING-LISTRIK','Fitting lampu/stop kontak set','bh','Bahan',65000,'Contoh','Jatim (Mojokerto)'),
('BH-PANEL-DB','Panel box + MCB lengkap','set','Bahan',850000,'Contoh','Jatim (Mojokerto)'),
('BH-GROUNDING','Elektroda grounding tembaga','bh','Bahan',165000,'Contoh','Jatim (Mojokerto)'),
('BH-AGREGAT','Batu agregat lapis pondasi jalan','m3','Bahan',310000,'Contoh','Jatim (Mojokerto)'),
('BH-HOTMIX','Aspal hotmix terhampar tebal 5 cm','m2','Bahan',145000,'Contoh','Jatim (Mojokerto)'),
('BH-CAT-MARKA','Cat marka thermoplastic','kg','Bahan',38000,'Contoh','Jatim (Mojokerto)'),
('BH-RAILING','Railing jembatan galvanis terpasang','m','Bahan',385000,'Contoh','Jatim (Mojokerto)'),
('BH-CAT-ANTIKARAT','Cat anti karat','kg','Bahan',55000,'Contoh','Jatim (Mojokerto)'),
('BH-GRC-PANEL','Panel GRC dinding','m2','Bahan',285000,'Contoh','Jatim (Mojokerto)'),
('BH-GRC-KOLOM','Kolom/ornamen GRC','bh','Bahan',950000,'Contoh','Jatim (Mojokerto)'),
('BH-ANGKER','Sekrup & angker GRC','set','Bahan',25000,'Contoh','Jatim (Mojokerto)'),
('BH-GYPSUM','Gypsum board 9 mm','m2','Bahan',65000,'Contoh','Jatim (Mojokerto)'),
('BH-HOLLOW','Rangka hollow galvanis','m','Bahan',18500,'Contoh','Jatim (Mojokerto)'),
('BH-PARKET','Lantai kayu parket','m2','Bahan',325000,'Contoh','Jatim (Mojokerto)'),
('BH-LEM-KAYU','Lem kayu','kg','Bahan',60000,'Contoh','Jatim (Mojokerto)'),
('BH-ACP','Aluminium composite panel (ACP)','m2','Bahan',385000,'Contoh','Jatim (Mojokerto)'),
('BH-SEALANT','Sealant fasad','tabung','Bahan',55000,'Contoh','Jatim (Mojokerto)'),
('BH-RUMPUT','Rumput taman lembaran (gajah mini)','m2','Bahan',45000,'Contoh','Jatim (Mojokerto)'),
('BH-TANAH-HUMUS','Tanah humus/subur','m3','Bahan',250000,'Contoh','Jatim (Mojokerto)'),
('BH-POHON','Pohon pelindung/hias siap tanam','pohon','Bahan',450000,'Contoh','Jatim (Mojokerto)'),
('BH-AJIR','Ajir bambu penyangga pohon','bh','Bahan',25000,'Contoh','Jatim (Mojokerto)'),
('BH-BATU-TAMAN','Batu taman/koral','m3','Bahan',350000,'Contoh','Jatim (Mojokerto)'),
('BH-BATU-HIAS','Batu hias taman','bh','Bahan',45000,'Contoh','Jatim (Mojokerto)'),
('BH-SPRINKLER','Sprinkler head taman','bh','Bahan',85000,'Contoh','Jatim (Mojokerto)'),
('BH-PIPE-PE','Pipa PE irigasi','m','Bahan',12000,'Contoh','Jatim (Mojokerto)'),
('BH-PAVING','Paving block halaman','m2','Bahan',95000,'Contoh','Jatim (Mojokerto)'),
('BH-GORONG','Gorong-gorong beton Ø600 mm','m','Bahan',285000,'Contoh','Jatim (Mojokerto)'),
('BH-AC1PK','AC split 1 PK + indoor/outdoor','unit','Bahan',4850000,'Contoh','Jatim (Mojokerto)'),
('BH-PIPA-TEMBAGA','Pipa tembaga AC','m','Bahan',45000,'Contoh','Jatim (Mojokerto)'),
('BH-BRACKET-AC','Bracket outdoor AC','set','Bahan',150000,'Contoh','Jatim (Mojokerto)'),
('BH-GENTENG-METAL','Genteng metal berpasir','m2','Bahan',185000,'Contoh','Jatim (Mojokerto)'),
('BH-MEMBRANE','Membrane waterproofing bakar','m2','Bahan',95000,'Contoh','Jatim (Mojokerto)'),
('BH-PRIMER-WP','Primer waterproofing','liter','Bahan',65000,'Contoh','Jatim (Mojokerto)'),
('BH-BAJA-WF','Profil baja WF/H-beam','kg','Bahan',19500,'Contoh','Jatim (Mojokerto)'),
('BH-BAUT','Baut & mur struktur baja','kg','Bahan',35000,'Contoh','Jatim (Mojokerto)'),
('UP-TUKANG-PIPA','Tukang pipa/plumbing','OH','Upah',135000,'Contoh','Jatim (Mojokerto)'),
('UP-TUKANG-LISTRIK','Tukang listrik','OH','Upah',145000,'Contoh','Jatim (Mojokerto)'),
('UP-TUKANG-GRC','Tukang GRC','OH','Upah',150000,'Contoh','Jatim (Mojokerto)'),
('UP-TUKANG-TAMAN','Tukang taman','OH','Upah',125000,'Contoh','Jatim (Mojokerto)'),
('UP-TUKANG-AC','Teknisi AC','OH','Upah',175000,'Contoh','Jatim (Mojokerto)'),
('AL-GILING','Tandem roller/giling aspal (sewa)','hari','Alat',1200000,'Contoh','Jatim (Mojokerto)')
on conflict (code) do nothing;

insert into public.ahsp_templates (code,name,unit,division,description)
values
('AHSP-12','Instalasi pipa PVC air bersih Ø3/4"','m','Plumbing & Sanitasi','Contoh AHSP plumbing per meter'),
('AHSP-13','Pemasangan closet duduk + wastafel set','unit','Plumbing & Sanitasi','Contoh AHSP sanitair'),
('AHSP-14','Septic tank beton pracetak terpasang','unit','Plumbing & Sanitasi','Contoh AHSP septic tank'),
('AHSP-15','Instalasi kabel listrik — titik lampu/stop kontak','titik','Electrical & ELV','Contoh AHSP electrical per titik'),
('AHSP-16','Panel listrik DB lengkap dengan MCB & grounding','unit','Electrical & ELV','Contoh AHSP panel DB'),
('AHSP-17','Lapis pondasi agregat jalan','m3','Jalan','Contoh AHSP lapis pondasi agregat'),
('AHSP-18','Perkerasan aspal hotmix tebal 5 cm','m2','Jalan','Contoh AHSP hotmix'),
('AHSP-19','Marka jalan cat thermoplastic','m2','Jalan','Contoh AHSP marka jalan'),
('AHSP-20','Railing jembatan galvanis terpasang','m','Jembatan','Contoh AHSP railing jembatan'),
('AHSP-21','Pemasangan panel dinding GRC','m2','GRC','Contoh AHSP GRC panel'),
('AHSP-22','Pemasangan kolom & ornamen GRC','bh','GRC','Contoh AHSP GRC kolom/ornamen'),
('AHSP-23','Plafon gypsumboard + rangka hollow','m2','Interior','Contoh AHSP plafon gypsum'),
('AHSP-24','Partisi gypsum dua sisi','m2','Interior','Contoh AHSP partisi gypsum'),
('AHSP-25','Lantai kayu / parket','m2','Interior','Contoh AHSP lantai parket'),
('AHSP-26','Pengecatan dinding eksterior','m2','Eksterior & Fasad','Contoh AHSP cat eksterior'),
('AHSP-27','Fasad aluminium composite panel (ACP)','m2','Eksterior & Fasad','Contoh AHSP fasad ACP'),
('AHSP-28','Penanaman rumput taman','m2','Taman & Lanskap','Contoh AHSP rumput taman'),
('AHSP-29','Penanaman pohon pelindung/hias + ajir','pohon','Taman & Lanskap','Contoh AHSP pohon taman'),
('AHSP-30','Taman kering batu & koral hias','m2','Taman & Lanskap','Contoh AHSP taman kering'),
('AHSP-31','Irigasi taman sprinkler','titik','Taman & Lanskap','Contoh AHSP irigasi sprinkler'),
('AHSP-32','Pemasangan paving block halaman','m2','Sipil & Drainase','Contoh AHSP paving halaman'),
('AHSP-33','Saluran drainase pasangan batu','m3','Sipil & Drainase','Contoh AHSP drainase'),
('AHSP-34','Gorong-gorong beton bertulang Ø600 mm','m','Sipil & Drainase','Contoh AHSP gorong-gorong'),
('AHSP-35','Pondasi telapak beton bertulang','m3','Pondasi & Tanah','Contoh AHSP footplate'),
('AHSP-36','Instalasi AC split 1 PK lengkap','unit','Mekanikal / HVAC','Contoh AHSP mekanikal'),
('AHSP-37','Penutup atap genteng metal + rangka','m2','Atap & Penutup','Contoh AHSP atap genteng metal'),
('AHSP-38','Waterproofing membrane bakar','m2','Atap & Penutup','Contoh AHSP waterproofing'),
('AHSP-39','Struktur baja WF terpasang per 100 kg','100 kg','Konstruksi & Baja','Contoh AHSP struktur baja')
on conflict (code) do nothing;
insert into public.ahsp_components (ahsp_template_id, component_type, name, unit, coefficient, price_library_id, unit_price_snapshot)
select t.id, 'Bahan', 'Pipa PVC 3/4"', 'm', 1.05, pl.id, 18500 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PIPA34' where t.code = 'AHSP-12'
union all
select t.id, 'Bahan', 'Lem PVC', 'kaleng', 0.02, pl.id, 45000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-LEM-PVC' where t.code = 'AHSP-12'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.08, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-12'
union all
select t.id, 'Upah', 'Tukang pipa', 'OH', 0.12, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-PIPA' where t.code = 'AHSP-12'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.01, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-12'
union all
select t.id, 'Bahan', 'Closet duduk + tangki set', 'unit', 1, pl.id, 1450000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-CLOSET' where t.code = 'AHSP-13'
union all
select t.id, 'Bahan', 'Wastafel set', 'unit', 1, pl.id, 850000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-WASTAFEL' where t.code = 'AHSP-13'
union all
select t.id, 'Bahan', 'Kran & fitting sanitair', 'set', 1, pl.id, 185000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-KRAN' where t.code = 'AHSP-13'
union all
select t.id, 'Upah', 'Tukang pipa', 'OH', 0.35, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-PIPA' where t.code = 'AHSP-13'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.2, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-13'
union all
select t.id, 'Bahan', 'Septic tank beton 1500 L', 'bh', 1, pl.id, 2850000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-SEPTIC' where t.code = 'AHSP-14'
union all
select t.id, 'Bahan', 'Pasir pasang', 'm3', 0.08, pl.id, 185000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PASIR-PASANG' where t.code = 'AHSP-14'
union all
select t.id, 'Bahan', 'Semen Portland 50 kg', 'sak', 0.08, pl.id, 65000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PC50' where t.code = 'AHSP-14'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 1.5, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-14'
union all
select t.id, 'Upah', 'Tukang batu', 'OH', 0.4, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-BATU' where t.code = 'AHSP-14'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.05, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-14'
union all
select t.id, 'Bahan', 'Kabel NYM 2x2,5 mm²', 'm', 12, pl.id, 12500 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-KABEL-NYM' where t.code = 'AHSP-15'
union all
select t.id, 'Bahan', 'Fitting lampu/stop kontak', 'bh', 1, pl.id, 65000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-FITTING-LISTRIK' where t.code = 'AHSP-15'
union all
select t.id, 'Upah', 'Tukang listrik', 'OH', 0.35, pl.id, 145000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-LISTRIK' where t.code = 'AHSP-15'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.2, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-15'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.02, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-15'
union all
select t.id, 'Bahan', 'Panel box + MCB lengkap', 'set', 1, pl.id, 850000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PANEL-DB' where t.code = 'AHSP-16'
union all
select t.id, 'Bahan', 'Elektroda grounding', 'bh', 1, pl.id, 165000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-GROUNDING' where t.code = 'AHSP-16'
union all
select t.id, 'Upah', 'Tukang listrik', 'OH', 0.8, pl.id, 145000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-LISTRIK' where t.code = 'AHSP-16'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.3, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-16'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.05, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-16'
union all
select t.id, 'Bahan', 'Batu agregat lapis pondasi', 'm3', 1.2, pl.id, 310000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-AGREGAT' where t.code = 'AHSP-17'
union all
select t.id, 'Alat', 'Stamper tanah (sewa)', 'hari', 0.05, pl.id, 300000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'AL-STAMPER' where t.code = 'AHSP-17'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 1.2, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-17'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.06, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-17'
union all
select t.id, 'Bahan', 'Aspal hotmix 5 cm terhampar', 'm2', 1, pl.id, 145000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-HOTMIX' where t.code = 'AHSP-18'
union all
select t.id, 'Alat', 'Tandem roller (sewa)', 'hari', 0.01, pl.id, 1200000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'AL-GILING' where t.code = 'AHSP-18'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.25, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-18'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.02, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-18'
union all
select t.id, 'Bahan', 'Cat marka thermoplastic', 'kg', 0.7, pl.id, 38000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-CAT-MARKA' where t.code = 'AHSP-19'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.15, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-19'
union all
select t.id, 'Upah', 'Tukang cat', 'OH', 0.1, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-CAT' where t.code = 'AHSP-19'
union all
select t.id, 'Bahan', 'Railing galvanis terpasang', 'm', 1, pl.id, 385000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-RAILING' where t.code = 'AHSP-20'
union all
select t.id, 'Bahan', 'Cat anti karat', 'kg', 0.2, pl.id, 55000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-CAT-ANTIKARAT' where t.code = 'AHSP-20'
union all
select t.id, 'Upah', 'Tukang besi', 'OH', 0.45, pl.id, 140000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-BESI' where t.code = 'AHSP-20'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.3, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-20'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.02, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-20'
union all
select t.id, 'Bahan', 'Panel GRC dinding', 'm2', 1.05, pl.id, 285000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-GRC-PANEL' where t.code = 'AHSP-21'
union all
select t.id, 'Bahan', 'Semen Portland 50 kg', 'sak', 0.05, pl.id, 65000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PC50' where t.code = 'AHSP-21'
union all
select t.id, 'Bahan', 'Sekrup & angker GRC', 'set', 4, pl.id, 25000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-ANGKER' where t.code = 'AHSP-21'
union all
select t.id, 'Upah', 'Tukang GRC', 'OH', 0.3, pl.id, 150000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-GRC' where t.code = 'AHSP-21'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.4, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-21'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.02, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-21'
union all
select t.id, 'Bahan', 'Kolom/ornamen GRC', 'bh', 1, pl.id, 950000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-GRC-KOLOM' where t.code = 'AHSP-22'
union all
select t.id, 'Bahan', 'Semen Portland 50 kg', 'sak', 0.1, pl.id, 65000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PC50' where t.code = 'AHSP-22'
union all
select t.id, 'Bahan', 'Sekrup & angker GRC', 'set', 6, pl.id, 25000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-ANGKER' where t.code = 'AHSP-22'
union all
select t.id, 'Upah', 'Tukang GRC', 'OH', 0.6, pl.id, 150000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-GRC' where t.code = 'AHSP-22'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.5, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-22'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.03, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-22'
union all
select t.id, 'Bahan', 'Gypsum board 9 mm', 'm2', 1.05, pl.id, 65000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-GYPSUM' where t.code = 'AHSP-23'
union all
select t.id, 'Bahan', 'Rangka hollow galvanis', 'm', 2.5, pl.id, 18500 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-HOLLOW' where t.code = 'AHSP-23'
union all
select t.id, 'Bahan', 'Paku & sekrup', 'kg', 0.05, pl.id, 28000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PAKU' where t.code = 'AHSP-23'
union all
select t.id, 'Upah', 'Tukang kayu (gypsum)', 'OH', 0.25, pl.id, 140000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-KAYU' where t.code = 'AHSP-23'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.35, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-23'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.015, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-23'
union all
select t.id, 'Bahan', 'Gypsum board 9 mm (2 sisi)', 'm2', 2.1, pl.id, 65000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-GYPSUM' where t.code = 'AHSP-24'
union all
select t.id, 'Bahan', 'Rangka hollow galvanis', 'm', 3, pl.id, 18500 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-HOLLOW' where t.code = 'AHSP-24'
union all
select t.id, 'Bahan', 'Paku & sekrup', 'kg', 0.06, pl.id, 28000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PAKU' where t.code = 'AHSP-24'
union all
select t.id, 'Upah', 'Tukang kayu (gypsum)', 'OH', 0.3, pl.id, 140000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-KAYU' where t.code = 'AHSP-24'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.4, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-24'
union all
select t.id, 'Bahan', 'Lantai kayu parket', 'm2', 1.05, pl.id, 325000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PARKET' where t.code = 'AHSP-25'
union all
select t.id, 'Bahan', 'Lem kayu', 'kg', 0.15, pl.id, 60000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-LEM-KAYU' where t.code = 'AHSP-25'
union all
select t.id, 'Upah', 'Tukang kayu', 'OH', 0.35, pl.id, 140000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-KAYU' where t.code = 'AHSP-25'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.3, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-25'
union all
select t.id, 'Bahan', 'Cat tembok eksterior', 'kg', 0.35, pl.id, 62000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-CAT-LUAR' where t.code = 'AHSP-26'
union all
select t.id, 'Bahan', 'Plamir / dempul', 'kg', 0.1, pl.id, 18000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PLAMIR' where t.code = 'AHSP-26'
union all
select t.id, 'Upah', 'Tukang cat', 'OH', 0.12, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-CAT' where t.code = 'AHSP-26'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.12, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-26'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.01, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-26'
union all
select t.id, 'Bahan', 'Panel ACP', 'm2', 1.05, pl.id, 385000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-ACP' where t.code = 'AHSP-27'
union all
select t.id, 'Bahan', 'Rangka hollow galvanis', 'm', 2, pl.id, 18500 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-HOLLOW' where t.code = 'AHSP-27'
union all
select t.id, 'Bahan', 'Sealant fasad', 'tabung', 0.15, pl.id, 55000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-SEALANT' where t.code = 'AHSP-27'
union all
select t.id, 'Upah', 'Tukang besi/aluminium', 'OH', 0.3, pl.id, 140000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-BESI' where t.code = 'AHSP-27'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.35, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-27'
union all
select t.id, 'Bahan', 'Rumput taman lembaran', 'm2', 1.05, pl.id, 45000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-RUMPUT' where t.code = 'AHSP-28'
union all
select t.id, 'Bahan', 'Tanah humus', 'm3', 0.08, pl.id, 250000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-TANAH-HUMUS' where t.code = 'AHSP-28'
union all
select t.id, 'Upah', 'Tukang taman', 'OH', 0.08, pl.id, 125000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-TAMAN' where t.code = 'AHSP-28'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.18, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-28'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.01, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-28'
union all
select t.id, 'Bahan', 'Pohon pelindung/hias', 'pohon', 1, pl.id, 450000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-POHON' where t.code = 'AHSP-29'
union all
select t.id, 'Bahan', 'Tanah humus', 'm3', 0.3, pl.id, 250000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-TANAH-HUMUS' where t.code = 'AHSP-29'
union all
select t.id, 'Bahan', 'Ajir bambu', 'bh', 2, pl.id, 25000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-AJIR' where t.code = 'AHSP-29'
union all
select t.id, 'Upah', 'Tukang taman', 'OH', 0.25, pl.id, 125000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-TAMAN' where t.code = 'AHSP-29'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.75, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-29'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.03, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-29'
union all
select t.id, 'Bahan', 'Batu taman/koral', 'm3', 0.18, pl.id, 350000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-BATU-TAMAN' where t.code = 'AHSP-30'
union all
select t.id, 'Bahan', 'Batu hias', 'bh', 3, pl.id, 45000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-BATU-HIAS' where t.code = 'AHSP-30'
union all
select t.id, 'Bahan', 'Pasir alas', 'm3', 0.05, pl.id, 185000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PASIR-PASANG' where t.code = 'AHSP-30'
union all
select t.id, 'Upah', 'Tukang taman', 'OH', 0.2, pl.id, 125000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-TAMAN' where t.code = 'AHSP-30'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.5, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-30'
union all
select t.id, 'Bahan', 'Sprinkler head', 'bh', 1, pl.id, 85000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-SPRINKLER' where t.code = 'AHSP-31'
union all
select t.id, 'Bahan', 'Pipa PE irigasi', 'm', 2, pl.id, 12000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PIPE-PE' where t.code = 'AHSP-31'
union all
select t.id, 'Bahan', 'Lem PVC', 'kaleng', 0.02, pl.id, 45000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-LEM-PVC' where t.code = 'AHSP-31'
union all
select t.id, 'Upah', 'Tukang pipa', 'OH', 0.15, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-PIPA' where t.code = 'AHSP-31'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.2, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-31'
union all
select t.id, 'Bahan', 'Paving block', 'm2', 1.05, pl.id, 95000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PAVING' where t.code = 'AHSP-32'
union all
select t.id, 'Bahan', 'Pasir alas', 'm3', 0.03, pl.id, 185000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PASIR-PASANG' where t.code = 'AHSP-32'
union all
select t.id, 'Upah', 'Tukang batu', 'OH', 0.18, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-BATU' where t.code = 'AHSP-32'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.45, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-32'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.015, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-32'
union all
select t.id, 'Bahan', 'Batu kali', 'm3', 1.1, pl.id, 255000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-BATU-KALI' where t.code = 'AHSP-33'
union all
select t.id, 'Bahan', 'Semen Portland 50 kg', 'sak', 2.6, pl.id, 65000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PC50' where t.code = 'AHSP-33'
union all
select t.id, 'Bahan', 'Pasir pasang', 'm3', 0.45, pl.id, 185000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PASIR-PASANG' where t.code = 'AHSP-33'
union all
select t.id, 'Bahan', 'Air', 'm3', 0.15, pl.id, 12000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-AIR' where t.code = 'AHSP-33'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 1.3, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-33'
union all
select t.id, 'Upah', 'Tukang batu', 'OH', 0.65, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-BATU' where t.code = 'AHSP-33'
union all
select t.id, 'Upah', 'Kepala tukang', 'OH', 0.065, pl.id, 165000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-KEPALA' where t.code = 'AHSP-33'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.065, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-33'
union all
select t.id, 'Bahan', 'Gorong-gorong beton Ø600', 'm', 1, pl.id, 285000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-GORONG' where t.code = 'AHSP-34'
union all
select t.id, 'Bahan', 'Semen Portland 50 kg', 'sak', 0.15, pl.id, 65000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PC50' where t.code = 'AHSP-34'
union all
select t.id, 'Bahan', 'Pasir pasang', 'm3', 0.06, pl.id, 185000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PASIR-PASANG' where t.code = 'AHSP-34'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.6, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-34'
union all
select t.id, 'Upah', 'Tukang beton', 'OH', 0.2, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-BETON' where t.code = 'AHSP-34'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.03, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-34'
union all
select t.id, 'Bahan', 'Semen Portland 50 kg', 'sak', 6.8, pl.id, 65000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PC50' where t.code = 'AHSP-35'
union all
select t.id, 'Bahan', 'Pasir beton', 'm3', 0.45, pl.id, 205000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PASIR-BETON' where t.code = 'AHSP-35'
union all
select t.id, 'Bahan', 'Kerikil / split beton', 'm3', 0.7, pl.id, 290000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-KERIKIL' where t.code = 'AHSP-35'
union all
select t.id, 'Bahan', 'Air', 'm3', 0.2, pl.id, 12000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-AIR' where t.code = 'AHSP-35'
union all
select t.id, 'Bahan', 'Besi beton ulir', 'kg', 60, pl.id, 14500 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-BESI10' where t.code = 'AHSP-35'
union all
select t.id, 'Bahan', 'Kayu bekisting', 'm3', 0.05, pl.id, 2800000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-KAYU-BKS' where t.code = 'AHSP-35'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 1.8, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-35'
union all
select t.id, 'Upah', 'Tukang beton', 'OH', 0.35, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-BETON' where t.code = 'AHSP-35'
union all
select t.id, 'Upah', 'Kepala tukang', 'OH', 0.04, pl.id, 165000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-KEPALA' where t.code = 'AHSP-35'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.09, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-35'
union all
select t.id, 'Bahan', 'AC split 1 PK', 'unit', 1, pl.id, 4850000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-AC1PK' where t.code = 'AHSP-36'
union all
select t.id, 'Bahan', 'Pipa tembaga AC', 'm', 3, pl.id, 45000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PIPA-TEMBAGA' where t.code = 'AHSP-36'
union all
select t.id, 'Bahan', 'Bracket outdoor AC', 'set', 1, pl.id, 150000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-BRACKET-AC' where t.code = 'AHSP-36'
union all
select t.id, 'Upah', 'Teknisi AC', 'OH', 0.5, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-AC' where t.code = 'AHSP-36'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.25, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-36'
union all
select t.id, 'Bahan', 'Genteng metal berpasir', 'm2', 1.05, pl.id, 185000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-GENTENG-METAL' where t.code = 'AHSP-37'
union all
select t.id, 'Bahan', 'Rangka hollow/reng galvanis', 'm', 1.5, pl.id, 18500 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-HOLLOW' where t.code = 'AHSP-37'
union all
select t.id, 'Bahan', 'Sekrup atap', 'kg', 0.2, pl.id, 28000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PAKU' where t.code = 'AHSP-37'
union all
select t.id, 'Upah', 'Tukang kayu (atap)', 'OH', 0.22, pl.id, 140000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-KAYU' where t.code = 'AHSP-37'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.3, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-37'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.015, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-37'
union all
select t.id, 'Bahan', 'Membrane bakar', 'm2', 1.05, pl.id, 95000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-MEMBRANE' where t.code = 'AHSP-38'
union all
select t.id, 'Bahan', 'Primer waterproofing', 'liter', 0.2, pl.id, 65000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-PRIMER-WP' where t.code = 'AHSP-38'
union all
select t.id, 'Upah', 'Tukang beton', 'OH', 0.12, pl.id, 135000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-BETON' where t.code = 'AHSP-38'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 0.18, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-38'
union all
select t.id, 'Bahan', 'Profil baja WF/H-beam', 'kg', 105, pl.id, 19500 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-BAJA-WF' where t.code = 'AHSP-39'
union all
select t.id, 'Bahan', 'Baut & mur struktur', 'kg', 2, pl.id, 35000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-BAUT' where t.code = 'AHSP-39'
union all
select t.id, 'Bahan', 'Cat anti karat', 'kg', 3, pl.id, 55000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'BH-CAT-ANTIKARAT' where t.code = 'AHSP-39'
union all
select t.id, 'Upah', 'Pekerja', 'OH', 4, pl.id, 110000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-PEKERJA' where t.code = 'AHSP-39'
union all
select t.id, 'Upah', 'Tukang besi', 'OH', 3, pl.id, 140000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-TUKANG-BESI' where t.code = 'AHSP-39'
union all
select t.id, 'Upah', 'Mandor', 'OH', 0.3, pl.id, 175000 from public.ahsp_templates t left join public.price_library pl on pl.code = 'UP-MANDOR' where t.code = 'AHSP-39';

insert into public.projects (id,code,name,location,client_name,funding_source,fiscal_year,status,target_segment,ppn_rate,service_rate,contingency_rate,maker_name,checker_name,approver_name,description)
values ('3db52b0b-2cf5-4fd4-bc4f-be20e380e128','RAB-2026-004','Taman Lingkungan, Drainase & Utilitas — Contoh','Mojokerto, Jawa Timur','Contoh: RW / Pemerintah Desa','Swadaya + Dana Desa (contoh)',2026,'Konsep','Semua',11,0,5,'','','','Contoh cakupan banyak bidang: sipil, jalan, jembatan kecil, plumbing/irigasi, electrical taman, GRC, eksterior, dan taman & lanskap. Semua harga contoh dari AHSP/pustaka.')
on conflict (id) do nothing;

insert into public.rab_sections (id,project_id,name,order_index) values
('79d3ce12-66c2-4354-aae0-b9e75c2a800c','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','Sipil & Drainase',0),
('a94b6711-ffa2-4a27-8652-d204b26f0bb2','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','Jalan & Halaman',1),
('f07abab0-636a-4714-a0d6-7611d3f42ec1','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','Jembatan Kecil',2),
('dc909d31-e319-4fe8-b77f-0236345c8407','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','Plumbing, Irigasi & Electrical Taman',3),
('6cd82080-0c7d-443d-a649-147c48bab5d9','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','Taman & Lanskap',4),
('1bca12af-1e7c-4e32-884e-0f821dfd4850','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','GRC & Eksterior',5);

insert into public.rab_items (id,project_id,section_id,code,description,unit,volume,unit_price,source_type,notes,order_index) values
('b68bbc65-b2f0-462f-b201-dc3905a8e2e4','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','79d3ce12-66c2-4354-aae0-b9e75c2a800c','1.1','Saluran drainase pasangan batu kali','m3',18,787400,'AHSP','Dari Generator AHSP',0),
('2cfc81cd-d90f-4259-8ab7-442d62f3af15','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','79d3ce12-66c2-4354-aae0-b9e75c2a800c','1.2','Gorong-gorong beton bertulang Ø600 mm','m',12,404100,'AHSP','Dari Generator AHSP',1),
('dcac75d3-27c5-45b9-8f6e-83b50c0ce8a6','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','a94b6711-ffa2-4a27-8652-d204b26f0bb2','2.1','Lapis pondasi agregat jalan lingkungan','m3',25,529500,'AHSP','Dari Generator AHSP',0),
('349140f0-8e53-4864-a534-e20a9f8bd699','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','a94b6711-ffa2-4a27-8652-d204b26f0bb2','2.2','Perkerasan aspal hotmix tebal 5 cm','m2',180,188000,'AHSP','Dari Generator AHSP',1),
('b50a9537-10ef-4c7c-a607-10306090cded','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','a94b6711-ffa2-4a27-8652-d204b26f0bb2','2.3','Paving block halaman taman','m2',220,181725,'AHSP','Dari Generator AHSP',2),
('c2306709-8006-445c-8809-12451d56ee09','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','f07abab0-636a-4714-a0d6-7611d3f42ec1','3.1','Beton abutmen & wing wall jembatan','m3',6,1064670,'AHSP','Dari Generator AHSP',0),
('7c5b79ca-5fdb-4065-9ba4-ab45cd8817c3','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','f07abab0-636a-4714-a0d6-7611d3f42ec1','3.2','Railing jembatan galvanis + cat anti karat','m',24,495500,'AHSP','Dari Generator AHSP',1),
('7664bd3d-e8ee-4dba-aab0-903efd84ce74','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','dc909d31-e319-4fe8-b77f-0236345c8407','4.1','Instalasi pipa PVC air bersih/irigasi taman','m',60,47075,'AHSP','Dari Generator AHSP',0),
('b2cc612d-3c78-4e78-8acf-b1ae180f19d8','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','dc909d31-e319-4fe8-b77f-0236345c8407','4.2','Irigasi taman sprinkler','titik',12,152150,'AHSP','Dari Generator AHSP',1),
('24834673-fda3-4f44-82e6-9cce79c279d5','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','dc909d31-e319-4fe8-b77f-0236345c8407','4.3','Titik lampu taman & stop kontak','titik',18,291250,'AHSP','Dari Generator AHSP',2),
('92eda7ed-8de1-4104-94dd-afc7cc2360b4','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','dc909d31-e319-4fe8-b77f-0236345c8407','4.4','Panel listrik DB taman lengkap','unit',1,1172750,'AHSP','Dari Generator AHSP',3),
('e8dcfd0b-480b-4346-a255-452b59b3a7fe','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','6cd82080-0c7d-443d-a649-147c48bab5d9','5.1','Penanaman rumput taman','m2',650,98800,'AHSP','Dari Generator AHSP',0),
('599547a2-17ed-4fef-9b48-b3971bb40a39','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','6cd82080-0c7d-443d-a649-147c48bab5d9','5.2','Penanaman pohon pelindung/hias + ajir','pohon',24,694000,'AHSP','Dari Generator AHSP',1),
('0afc10c7-751e-4798-8271-1541979d56f8','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','6cd82080-0c7d-443d-a649-147c48bab5d9','5.3','Taman kering batu & koral hias','m2',45,287250,'AHSP','Dari Generator AHSP',2),
('12191504-c855-413f-bed4-3ce938b32edc','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','1bca12af-1e7c-4e32-884e-0f821dfd4850','6.1','Panel GRC gapura/fasad taman','m2',30,495000,'AHSP','Dari Generator AHSP',0),
('f868491d-3b3a-4138-bb1f-cdde3de4a6ac','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','1bca12af-1e7c-4e32-884e-0f821dfd4850','6.2','Kolom & ornamen GRC','bh',4,1256750,'AHSP','Dari Generator AHSP',1),
('beb418c1-3071-45ce-bff6-77ce560ddf4d','3db52b0b-2cf5-4fd4-bc4f-be20e380e128','1bca12af-1e7c-4e32-884e-0f821dfd4850','6.3','Pengecatan dinding eksterior pagar/gapura','m2',80,54650,'AHSP','Dari Generator AHSP',2);

import type { AhspTemplate, AppState, PriceItem, Project, RabItem, RabSection } from './types';
import { uid } from './utils';
import { seedDesigns } from './designMath';

/* Pustaka harga contoh Mojokerto / Jatim (harga survei contoh 2026 — WAJIB diedit sesuai survei proyek nyata) */
export function seedPrices(): PriceItem[] {
  const rows: Array<[string, string, string, PriceItem['category'], number]> = [
    ['BH-PC50', 'Semen Portland 50 kg', 'sak', 'Bahan', 65000],
    ['BH-PASIR-PASANG', 'Pasir pasang', 'm3', 'Bahan', 185000],
    ['BH-PASIR-URUG', 'Pasir urug', 'm3', 'Bahan', 150000],
    ['BH-PASIR-BETON', 'Pasir beton', 'm3', 'Bahan', 205000],
    ['BH-BATU-KALI', 'Batu kali / belah', 'm3', 'Bahan', 255000],
    ['BH-BATA', 'Bata merah', 'bh', 'Bahan', 1100],
    ['BH-KERIKIL', 'Kerikil / split beton', 'm3', 'Bahan', 290000],
    ['BH-AIR', 'Air', 'm3', 'Bahan', 12000],
    ['BH-BESI10', 'Besi beton ulir 10 mm', 'kg', 'Bahan', 14500],
    ['BH-KAWAT', 'Kawat bendrat', 'kg', 'Bahan', 25000],
    ['BH-TRIPLEK', 'Triplek bekisting 18 mm', 'lbr', 'Bahan', 185000],
    ['BH-KAYU-BKS', 'Kayu bekisting / kaso', 'm3', 'Bahan', 2800000],
    ['BH-KERAMIK', 'Keramik lantai 40x40 cm', 'm2', 'Bahan', 85000],
    ['BH-CAT-DALAM', 'Cat tembok interior', 'kg', 'Bahan', 48000],
    ['BH-CAT-LUAR', 'Cat tembok eksterior', 'kg', 'Bahan', 62000],
    ['BH-BATA-RINGAN', 'Bata ringan AAC', 'm3', 'Bahan', 680000],
    ['BH-PLAMIR', 'Plamir / dempul', 'kg', 'Bahan', 18000],
    ['BH-PAKU', 'Paku & sekrup campuran', 'kg', 'Bahan', 28000],
    ['BH-MINYAK-BKS', 'Minyak bekisting', 'liter', 'Bahan', 22000],
    ['UP-PEKERJA', 'Pekerja', 'OH', 'Upah', 110000],
    ['UP-TUKANG-BATU', 'Tukang batu', 'OH', 'Upah', 135000],
    ['UP-TUKANG-BETON', 'Tukang beton', 'OH', 'Upah', 135000],
    ['UP-TUKANG-KAYU', 'Tukang kayu', 'OH', 'Upah', 140000],
    ['UP-TUKANG-BESI', 'Tukang besi', 'OH', 'Upah', 140000],
    ['UP-TUKANG-CAT', 'Tukang cat', 'OH', 'Upah', 135000],
    ['UP-TUKANG-UBIN', 'Tukang ubin / keramik', 'OH', 'Upah', 140000],
    ['UP-KEPALA', 'Kepala tukang', 'OH', 'Upah', 165000],
    ['UP-MANDOR', 'Mandor', 'OH', 'Upah', 175000],
    ['AL-MOLEN', 'Beton molen mini (sewa)', 'hari', 'Alat', 350000],
    ['AL-STAMPER', 'Stamper tanah (sewa)', 'hari', 'Alat', 300000],
    ['AL-VIBRATOR', 'Vibrator beton (sewa)', 'hari', 'Alat', 275000],
    ['BH-PIPA34', 'Pipa PVC 3/4"', 'm', 'Bahan', 18500],
    ['BH-LEM-PVC', 'Lem PVC', 'kaleng', 'Bahan', 45000],
    ['BH-CLOSET', 'Closet duduk + tangki set', 'unit', 'Bahan', 1450000],
    ['BH-WASTAFEL', 'Wastafel + tiang/kabinet set', 'unit', 'Bahan', 850000],
    ['BH-KRAN', 'Kran & fitting sanitair', 'set', 'Bahan', 185000],
    ['BH-SEPTIC', 'Septic tank beton pracetak 1500 L', 'bh', 'Bahan', 2850000],
    ['BH-KABEL-NYM', 'Kabel NYM 2x2,5 mm²', 'm', 'Bahan', 12500],
    ['BH-FITTING-LISTRIK', 'Fitting lampu/stop kontak set', 'bh', 'Bahan', 65000],
    ['BH-PANEL-DB', 'Panel box + MCB lengkap', 'set', 'Bahan', 850000],
    ['BH-GROUNDING', 'Elektroda grounding tembaga', 'bh', 'Bahan', 165000],
    ['BH-AGREGAT', 'Batu agregat lapis pondasi jalan', 'm3', 'Bahan', 310000],
    ['BH-HOTMIX', 'Aspal hotmix terhampar tebal 5 cm', 'm2', 'Bahan', 145000],
    ['BH-CAT-MARKA', 'Cat marka thermoplastic', 'kg', 'Bahan', 38000],
    ['BH-RAILING', 'Railing jembatan galvanis terpasang', 'm', 'Bahan', 385000],
    ['BH-CAT-ANTIKARAT', 'Cat anti karat', 'kg', 'Bahan', 55000],
    ['BH-GRC-PANEL', 'Panel GRC dinding', 'm2', 'Bahan', 285000],
    ['BH-GRC-KOLOM', 'Kolom/ornamen GRC', 'bh', 'Bahan', 950000],
    ['BH-ANGKER', 'Sekrup & angker GRC', 'set', 'Bahan', 25000],
    ['BH-GYPSUM', 'Gypsum board 9 mm', 'm2', 'Bahan', 65000],
    ['BH-HOLLOW', 'Rangka hollow galvanis', 'm', 'Bahan', 18500],
    ['BH-PARKET', 'Lantai kayu parket', 'm2', 'Bahan', 325000],
    ['BH-LEM-KAYU', 'Lem kayu', 'kg', 'Bahan', 60000],
    ['BH-ACP', 'Aluminium composite panel (ACP)', 'm2', 'Bahan', 385000],
    ['BH-SEALANT', 'Sealant fasad', 'tabung', 'Bahan', 55000],
    ['BH-RUMPUT', 'Rumput taman lembaran (gajah mini)', 'm2', 'Bahan', 45000],
    ['BH-TANAH-HUMUS', 'Tanah humus/subur', 'm3', 'Bahan', 250000],
    ['BH-POHON', 'Pohon pelindung/hias siap tanam', 'pohon', 'Bahan', 450000],
    ['BH-AJIR', 'Ajir bambu penyangga pohon', 'bh', 'Bahan', 25000],
    ['BH-BATU-TAMAN', 'Batu taman/koral', 'm3', 'Bahan', 350000],
    ['BH-BATU-HIAS', 'Batu hias taman', 'bh', 'Bahan', 45000],
    ['BH-SPRINKLER', 'Sprinkler head taman', 'bh', 'Bahan', 85000],
    ['BH-PIPE-PE', 'Pipa PE irigasi', 'm', 'Bahan', 12000],
    ['BH-PAVING', 'Paving block halaman', 'm2', 'Bahan', 95000],
    ['BH-GORONG', 'Gorong-gorong beton Ø600 mm', 'm', 'Bahan', 285000],
    ['BH-AC1PK', 'AC split 1 PK + indoor/outdoor', 'unit', 'Bahan', 4850000],
    ['BH-PIPA-TEMBAGA', 'Pipa tembaga AC', 'm', 'Bahan', 45000],
    ['BH-BRACKET-AC', 'Bracket outdoor AC', 'set', 'Bahan', 150000],
    ['BH-GENTENG-METAL', 'Genteng metal berpasir', 'm2', 'Bahan', 185000],
    ['BH-MEMBRANE', 'Membrane waterproofing bakar', 'm2', 'Bahan', 95000],
    ['BH-PRIMER-WP', 'Primer waterproofing', 'liter', 'Bahan', 65000],
    ['BH-BAJA-WF', 'Profil baja WF/H-beam', 'kg', 'Bahan', 19500],
    ['BH-BAUT', 'Baut & mur struktur baja', 'kg', 'Bahan', 35000],
    ['UP-TUKANG-PIPA', 'Tukang pipa/plumbing', 'OH', 'Upah', 135000],
    ['UP-TUKANG-LISTRIK', 'Tukang listrik', 'OH', 'Upah', 145000],
    ['UP-TUKANG-GRC', 'Tukang GRC', 'OH', 'Upah', 150000],
    ['UP-TUKANG-TAMAN', 'Tukang taman', 'OH', 'Upah', 125000],
    ['UP-TUKANG-AC', 'Teknisi AC', 'OH', 'Upah', 175000],
    ['AL-GILING', 'Tandem roller/giling aspal (sewa)', 'hari', 'Alat', 1200000],
  ];
  return rows.map(([code, name, unit, category, price]) => ({
    id: uid(),
    code,
    name,
    unit,
    category,
    price,
    region: 'Mojokerto / Jatim',
    source: 'Contoh 2026 — edit sesuai survei',
  }));
}

function priceIdByCode(prices: PriceItem[], code: string, fallback: number, map: Map<string, string>) {
  const p = prices.find((x) => x.code === code);
  if (!p) return undefined;
  map.set(`${code}`, p.id);
  void fallback;
  return p.id;
}

export function seedAhspTemplates(prices: PriceItem[]): AhspTemplate[] {
  const map = new Map<string, string>();
  const pid = (code: string) => priceIdByCode(prices, code, 0, map);
  const snap = (code: string, fallback: number) => prices.find((p) => p.code === code)?.price ?? fallback;
  const comp = (
    type: AhspTemplate['components'][number]['type'],
    name: string,
    unit: string,
    coefficient: number,
    code: string,
    fallback: number,
  ): AhspTemplate['components'][number] => ({
    id: uid(),
    type,
    name,
    unit,
    coefficient,
    priceId: pid(code),
    snapshotPrice: snap(code, fallback),
  });

  return [
    {
      id: uid(), code: 'AHSP-01', name: 'Pembersihan lapangan dan pembersihan lokasi', unit: 'm2', division: 'Pekerjaan Persiapan',
      description: 'Contoh AHSP — koefisien dapat diedit di Generator AHSP.',
      components: [
        comp('Upah', 'Pekerja', 'OH', 0.1, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.005, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-02', name: 'Galian tanah biasa sedalam 1 meter', unit: 'm3', division: 'Tanah & Pondasi',
      description: 'Contoh AHSP galian tanah. Sesuaikan dengan kondisi tanah setempat.',
      components: [
        comp('Upah', 'Pekerja', 'OH', 0.75, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang batu (gali)', 'OH', 0.025, 'UP-TUKANG-BATU', 135000),
        comp('Upah', 'Mandor', 'OH', 0.038, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-03', name: 'Urugan kembali bekas galian', unit: 'm3', division: 'Tanah & Pondasi',
      description: 'Contoh AHSP urugan kembali, termasuk pemadatan sederhana.',
      components: [
        comp('Upah', 'Pekerja', 'OH', 0.52, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang batu', 'OH', 0.015, 'UP-TUKANG-BATU', 135000),
        comp('Upah', 'Mandor', 'OH', 0.026, 'UP-MANDOR', 175000),
        comp('Alat', 'Stamper tanah (opsional)', 'hari', 0.02, 'AL-STAMPER', 300000),
      ],
    },
    {
      id: uid(), code: 'AHSP-04', name: 'Urugan pasir di bawah pondasi', unit: 'm3', division: 'Tanah & Pondasi',
      description: 'Contoh AHSP urugan pasir bawah pondasi.',
      components: [
        comp('Bahan', 'Pasir urug', 'm3', 1.2, 'BH-PASIR-URUG', 150000),
        comp('Upah', 'Pekerja', 'OH', 0.3, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.015, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-05', name: 'Pondasi batu kali campuran 1 PC : 4 PP', unit: 'm3', division: 'Tanah & Pondasi',
      description: 'Contoh AHSP pondasi batu kali. Semen 202 kg ≈ 4,04 sak 50 kg.',
      components: [
        comp('Bahan', 'Batu kali', 'm3', 1.2, 'BH-BATU-KALI', 255000),
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 4.04, 'BH-PC50', 65000),
        comp('Bahan', 'Pasir pasang', 'm3', 0.52, 'BH-PASIR-PASANG', 185000),
        comp('Bahan', 'Air', 'm3', 0.23, 'BH-AIR', 12000),
        comp('Upah', 'Pekerja', 'OH', 1.5, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang batu', 'OH', 0.75, 'UP-TUKANG-BATU', 135000),
        comp('Upah', 'Kepala tukang', 'OH', 0.075, 'UP-KEPALA', 165000),
        comp('Upah', 'Mandor', 'OH', 0.075, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-06', name: 'Beton mutu fc 19,3 MPa (K-225)', unit: 'm3', division: 'Struktur Beton',
      description: 'Contoh AHSP beton K-225 site-mix. Untuk ready-mix ganti harga satuan langsung di RAB.',
      components: [
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 7.42, 'BH-PC50', 65000),
        comp('Bahan', 'Pasir beton', 'm3', 0.498, 'BH-PASIR-BETON', 205000),
        comp('Bahan', 'Kerikil / split beton', 'm3', 0.767, 'BH-KERIKIL', 290000),
        comp('Bahan', 'Air', 'm3', 0.215, 'BH-AIR', 12000),
        comp('Upah', 'Pekerja', 'OH', 1.65, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang beton', 'OH', 0.275, 'UP-TUKANG-BETON', 135000),
        comp('Upah', 'Kepala tukang', 'OH', 0.028, 'UP-KEPALA', 165000),
        comp('Upah', 'Mandor', 'OH', 0.083, 'UP-MANDOR', 175000),
        comp('Alat', 'Beton molen mini (bila tidak ready-mix)', 'hari', 0.05, 'AL-MOLEN', 350000),
      ],
    },
    {
      id: uid(), code: 'AHSP-07', name: 'Pembesian beton bertulang per 100 kg', unit: '100 kg', division: 'Struktur Beton',
      description: 'Contoh AHSP pembesian per 100 kg besi terpasang.',
      components: [
        comp('Bahan', 'Besi beton ulir', 'kg', 105, 'BH-BESI10', 14500),
        comp('Bahan', 'Kawat bendrat', 'kg', 1.5, 'BH-KAWAT', 25000),
        comp('Upah', 'Pekerja', 'OH', 3.5, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang besi', 'OH', 1.5, 'UP-TUKANG-BESI', 140000),
        comp('Upah', 'Mandor', 'OH', 0.15, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-08', name: 'Pasangan dinding bata merah spesi 1:4', unit: 'm2', division: 'Dinding',
      description: 'Contoh AHSP pasangan bata merah setengah batu.',
      components: [
        comp('Bahan', 'Bata merah', 'bh', 70, 'BH-BATA', 1100),
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 0.194, 'BH-PC50', 65000),
        comp('Bahan', 'Pasir pasang', 'm3', 0.043, 'BH-PASIR-PASANG', 185000),
        comp('Upah', 'Pekerja', 'OH', 0.3, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang batu', 'OH', 0.1, 'UP-TUKANG-BATU', 135000),
        comp('Upah', 'Kepala tukang', 'OH', 0.01, 'UP-KEPALA', 165000),
        comp('Upah', 'Mandor', 'OH', 0.015, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-09', name: 'Plesteran dinding spesi 1:4', unit: 'm2', division: 'Dinding',
      description: 'Contoh AHSP plesteran dinding.',
      components: [
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 0.125, 'BH-PC50', 65000),
        comp('Bahan', 'Pasir pasang', 'm3', 0.024, 'BH-PASIR-PASANG', 185000),
        comp('Upah', 'Pekerja', 'OH', 0.35, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang batu', 'OH', 0.15, 'UP-TUKANG-BATU', 135000),
        comp('Upah', 'Mandor', 'OH', 0.015, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-10', name: 'Pemasangan keramik lantai 40x40 cm', unit: 'm2', division: 'Lantai',
      description: 'Contoh AHSP pemasangan keramik lantai termasuk spesi adukan.',
      components: [
        comp('Bahan', 'Keramik lantai 40x40 cm', 'm2', 1.05, 'BH-KERAMIK', 85000),
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 0.19, 'BH-PC50', 65000),
        comp('Bahan', 'Pasir pasang', 'm3', 0.03, 'BH-PASIR-PASANG', 185000),
        comp('Upah', 'Pekerja', 'OH', 0.7, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang ubin / keramik', 'OH', 0.35, 'UP-TUKANG-UBIN', 140000),
        comp('Upah', 'Mandor', 'OH', 0.035, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-11', name: 'Pengecatan dinding tembok', unit: 'm2', division: 'Finishing',
      description: 'Contoh AHSP pengecatan dinding (plamir + cat, 2 lapis di harga bahan).',
      components: [
        comp('Bahan', 'Cat tembok interior', 'kg', 0.35, 'BH-CAT-DALAM', 48000),
        comp('Bahan', 'Plamir / dempul', 'kg', 0.1, 'BH-PLAMIR', 18000),
        comp('Upah', 'Pekerja', 'OH', 0.1, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang cat', 'OH', 0.1, 'UP-TUKANG-CAT', 135000),
        comp('Upah', 'Mandor', 'OH', 0.01, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-12', name: 'Instalasi pipa PVC air bersih Ø3/4"', unit: 'm', division: 'Plumbing & Sanitasi',
      description: 'Contoh AHSP plumbing: pipa, lem/fitting, dan upah pasang per meter.',
      components: [
        comp('Bahan', 'Pipa PVC 3/4"', 'm', 1.05, 'BH-PIPA34', 18500),
        comp('Bahan', 'Lem PVC', 'kaleng', 0.02, 'BH-LEM-PVC', 45000),
        comp('Upah', 'Pekerja', 'OH', 0.08, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang pipa', 'OH', 0.12, 'UP-TUKANG-PIPA', 135000),
        comp('Upah', 'Mandor', 'OH', 0.01, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-13', name: 'Pemasangan closet duduk + wastafel set', unit: 'unit', division: 'Plumbing & Sanitasi',
      description: 'Contoh AHSP sanitair per unit set kamar mandi.',
      components: [
        comp('Bahan', 'Closet duduk + tangki set', 'unit', 1, 'BH-CLOSET', 1450000),
        comp('Bahan', 'Wastafel set', 'unit', 1, 'BH-WASTAFEL', 850000),
        comp('Bahan', 'Kran & fitting sanitair', 'set', 1, 'BH-KRAN', 185000),
        comp('Upah', 'Tukang pipa', 'OH', 0.35, 'UP-TUKANG-PIPA', 135000),
        comp('Upah', 'Pekerja', 'OH', 0.2, 'UP-PEKERJA', 110000),
      ],
    },
    {
      id: uid(), code: 'AHSP-14', name: 'Septic tank beton pracetak terpasang', unit: 'unit', division: 'Plumbing & Sanitasi',
      description: 'Contoh AHSP septic tank pracetak termasuk spesi penutup.',
      components: [
        comp('Bahan', 'Septic tank beton 1500 L', 'bh', 1, 'BH-SEPTIC', 2850000),
        comp('Bahan', 'Pasir pasang', 'm3', 0.08, 'BH-PASIR-PASANG', 185000),
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 0.08, 'BH-PC50', 65000),
        comp('Upah', 'Pekerja', 'OH', 1.5, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang batu', 'OH', 0.4, 'UP-TUKANG-BATU', 135000),
        comp('Upah', 'Mandor', 'OH', 0.05, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-15', name: 'Instalasi kabel listrik — titik lampu/stop kontak', unit: 'titik', division: 'Electrical & ELV',
      description: 'Contoh AHSP electrical per titik termasuk kabel ±12 m dan fitting.',
      components: [
        comp('Bahan', 'Kabel NYM 2x2,5 mm²', 'm', 12, 'BH-KABEL-NYM', 12500),
        comp('Bahan', 'Fitting lampu/stop kontak', 'bh', 1, 'BH-FITTING-LISTRIK', 65000),
        comp('Upah', 'Tukang listrik', 'OH', 0.35, 'UP-TUKANG-LISTRIK', 145000),
        comp('Upah', 'Pekerja', 'OH', 0.2, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.02, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-16', name: 'Panel listrik DB lengkap dengan MCB & grounding', unit: 'unit', division: 'Electrical & ELV',
      description: 'Contoh AHSP panel distribusi per unit terpasang.',
      components: [
        comp('Bahan', 'Panel box + MCB lengkap', 'set', 1, 'BH-PANEL-DB', 850000),
        comp('Bahan', 'Elektroda grounding', 'bh', 1, 'BH-GROUNDING', 165000),
        comp('Upah', 'Tukang listrik', 'OH', 0.8, 'UP-TUKANG-LISTRIK', 145000),
        comp('Upah', 'Pekerja', 'OH', 0.3, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.05, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-17', name: 'Lapis pondasi agregat jalan', unit: 'm3', division: 'Jalan',
      description: 'Contoh AHSP lapis pondasi agregat termasuk pemadatan.',
      components: [
        comp('Bahan', 'Batu agregat lapis pondasi', 'm3', 1.2, 'BH-AGREGAT', 310000),
        comp('Alat', 'Stamper tanah (sewa)', 'hari', 0.05, 'AL-STAMPER', 300000),
        comp('Upah', 'Pekerja', 'OH', 1.2, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.06, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-18', name: 'Perkerasan aspal hotmix tebal 5 cm', unit: 'm2', division: 'Jalan',
      description: 'Contoh AHSP hotmix per m² terhampar dan tergiling.',
      components: [
        comp('Bahan', 'Aspal hotmix 5 cm terhampar', 'm2', 1, 'BH-HOTMIX', 145000),
        comp('Alat', 'Tandem roller (sewa)', 'hari', 0.01, 'AL-GILING', 1200000),
        comp('Upah', 'Pekerja', 'OH', 0.25, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.02, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-19', name: 'Marka jalan cat thermoplastic', unit: 'm2', division: 'Jalan',
      description: 'Contoh AHSP marka jalan per m² termasuk glass bead sederhana.',
      components: [
        comp('Bahan', 'Cat marka thermoplastic', 'kg', 0.7, 'BH-CAT-MARKA', 38000),
        comp('Upah', 'Pekerja', 'OH', 0.15, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang cat', 'OH', 0.1, 'UP-TUKANG-CAT', 135000),
      ],
    },
    {
      id: uid(), code: 'AHSP-20', name: 'Railing jembatan galvanis terpasang', unit: 'm', division: 'Jembatan',
      description: 'Contoh AHSP railing jembatan per meter termasuk cat anti karat.',
      components: [
        comp('Bahan', 'Railing galvanis terpasang', 'm', 1, 'BH-RAILING', 385000),
        comp('Bahan', 'Cat anti karat', 'kg', 0.2, 'BH-CAT-ANTIKARAT', 55000),
        comp('Upah', 'Tukang besi', 'OH', 0.45, 'UP-TUKANG-BESI', 140000),
        comp('Upah', 'Pekerja', 'OH', 0.3, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.02, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-21', name: 'Pemasangan panel dinding GRC', unit: 'm2', division: 'GRC',
      description: 'Contoh AHSP GRC (Glass Fibre Reinforced Cement) panel dinding per m².',
      components: [
        comp('Bahan', 'Panel GRC dinding', 'm2', 1.05, 'BH-GRC-PANEL', 285000),
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 0.05, 'BH-PC50', 65000),
        comp('Bahan', 'Sekrup & angker GRC', 'set', 4, 'BH-ANGKER', 25000),
        comp('Upah', 'Tukang GRC', 'OH', 0.3, 'UP-TUKANG-GRC', 150000),
        comp('Upah', 'Pekerja', 'OH', 0.4, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.02, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-22', name: 'Pemasangan kolom & ornamen GRC', unit: 'bh', division: 'GRC',
      description: 'Contoh AHSP kolom/ornamen GRC per buah terpasang.',
      components: [
        comp('Bahan', 'Kolom/ornamen GRC', 'bh', 1, 'BH-GRC-KOLOM', 950000),
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 0.1, 'BH-PC50', 65000),
        comp('Bahan', 'Sekrup & angker GRC', 'set', 6, 'BH-ANGKER', 25000),
        comp('Upah', 'Tukang GRC', 'OH', 0.6, 'UP-TUKANG-GRC', 150000),
        comp('Upah', 'Pekerja', 'OH', 0.5, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.03, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-23', name: 'Plafon gypsumboard + rangka hollow', unit: 'm2', division: 'Interior',
      description: 'Contoh AHSP plafon gypsum per m² termasuk rangka.',
      components: [
        comp('Bahan', 'Gypsum board 9 mm', 'm2', 1.05, 'BH-GYPSUM', 65000),
        comp('Bahan', 'Rangka hollow galvanis', 'm', 2.5, 'BH-HOLLOW', 18500),
        comp('Bahan', 'Paku & sekrup', 'kg', 0.05, 'BH-PAKU', 28000),
        comp('Upah', 'Tukang kayu (gypsum)', 'OH', 0.25, 'UP-TUKANG-KAYU', 140000),
        comp('Upah', 'Pekerja', 'OH', 0.35, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.015, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-24', name: 'Partisi gypsum dua sisi', unit: 'm2', division: 'Interior',
      description: 'Contoh AHSP partisi gypsum per m².',
      components: [
        comp('Bahan', 'Gypsum board 9 mm (2 sisi)', 'm2', 2.1, 'BH-GYPSUM', 65000),
        comp('Bahan', 'Rangka hollow galvanis', 'm', 3, 'BH-HOLLOW', 18500),
        comp('Bahan', 'Paku & sekrup', 'kg', 0.06, 'BH-PAKU', 28000),
        comp('Upah', 'Tukang kayu (gypsum)', 'OH', 0.3, 'UP-TUKANG-KAYU', 140000),
        comp('Upah', 'Pekerja', 'OH', 0.4, 'UP-PEKERJA', 110000),
      ],
    },
    {
      id: uid(), code: 'AHSP-25', name: 'Lantai kayu / parket', unit: 'm2', division: 'Interior',
      description: 'Contoh AHSP lantai parket per m².',
      components: [
        comp('Bahan', 'Lantai kayu parket', 'm2', 1.05, 'BH-PARKET', 325000),
        comp('Bahan', 'Lem kayu', 'kg', 0.15, 'BH-LEM-KAYU', 60000),
        comp('Upah', 'Tukang kayu', 'OH', 0.35, 'UP-TUKANG-KAYU', 140000),
        comp('Upah', 'Pekerja', 'OH', 0.3, 'UP-PEKERJA', 110000),
      ],
    },
    {
      id: uid(), code: 'AHSP-26', name: 'Pengecatan dinding eksterior', unit: 'm2', division: 'Eksterior & Fasad',
      description: 'Contoh AHSP cat eksterior per m² (plamir + cat).',
      components: [
        comp('Bahan', 'Cat tembok eksterior', 'kg', 0.35, 'BH-CAT-LUAR', 62000),
        comp('Bahan', 'Plamir / dempul', 'kg', 0.1, 'BH-PLAMIR', 18000),
        comp('Upah', 'Tukang cat', 'OH', 0.12, 'UP-TUKANG-CAT', 135000),
        comp('Upah', 'Pekerja', 'OH', 0.12, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.01, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-27', name: 'Fasad aluminium composite panel (ACP)', unit: 'm2', division: 'Eksterior & Fasad',
      description: 'Contoh AHSP fasad ACP per m² termasuk rangka & sealant.',
      components: [
        comp('Bahan', 'Panel ACP', 'm2', 1.05, 'BH-ACP', 385000),
        comp('Bahan', 'Rangka hollow galvanis', 'm', 2, 'BH-HOLLOW', 18500),
        comp('Bahan', 'Sealant fasad', 'tabung', 0.15, 'BH-SEALANT', 55000),
        comp('Upah', 'Tukang besi/aluminium', 'OH', 0.3, 'UP-TUKANG-BESI', 140000),
        comp('Upah', 'Pekerja', 'OH', 0.35, 'UP-PEKERJA', 110000),
      ],
    },
    {
      id: uid(), code: 'AHSP-28', name: 'Penanaman rumput taman', unit: 'm2', division: 'Taman & Lanskap',
      description: 'Contoh AHSP taman: rumput lembaran + tanah humus per m².',
      components: [
        comp('Bahan', 'Rumput taman lembaran', 'm2', 1.05, 'BH-RUMPUT', 45000),
        comp('Bahan', 'Tanah humus', 'm3', 0.08, 'BH-TANAH-HUMUS', 250000),
        comp('Upah', 'Tukang taman', 'OH', 0.08, 'UP-TUKANG-TAMAN', 125000),
        comp('Upah', 'Pekerja', 'OH', 0.18, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.01, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-29', name: 'Penanaman pohon pelindung/hias + ajir', unit: 'pohon', division: 'Taman & Lanskap',
      description: 'Contoh AHSP taman per pohon termasuk lubang tanam & ajir.',
      components: [
        comp('Bahan', 'Pohon pelindung/hias', 'pohon', 1, 'BH-POHON', 450000),
        comp('Bahan', 'Tanah humus', 'm3', 0.3, 'BH-TANAH-HUMUS', 250000),
        comp('Bahan', 'Ajir bambu', 'bh', 2, 'BH-AJIR', 25000),
        comp('Upah', 'Tukang taman', 'OH', 0.25, 'UP-TUKANG-TAMAN', 125000),
        comp('Upah', 'Pekerja', 'OH', 0.75, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.03, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-30', name: 'Taman kering batu & koral hias', unit: 'm2', division: 'Taman & Lanskap',
      description: 'Contoh AHSP taman kering per m².',
      components: [
        comp('Bahan', 'Batu taman/koral', 'm3', 0.18, 'BH-BATU-TAMAN', 350000),
        comp('Bahan', 'Batu hias', 'bh', 3, 'BH-BATU-HIAS', 45000),
        comp('Bahan', 'Pasir alas', 'm3', 0.05, 'BH-PASIR-PASANG', 185000),
        comp('Upah', 'Tukang taman', 'OH', 0.2, 'UP-TUKANG-TAMAN', 125000),
        comp('Upah', 'Pekerja', 'OH', 0.5, 'UP-PEKERJA', 110000),
      ],
    },
    {
      id: uid(), code: 'AHSP-31', name: 'Irigasi taman sprinkler', unit: 'titik', division: 'Taman & Lanskap',
      description: 'Contoh AHSP irigasi taman per titik sprinkler termasuk pipa PE.',
      components: [
        comp('Bahan', 'Sprinkler head', 'bh', 1, 'BH-SPRINKLER', 85000),
        comp('Bahan', 'Pipa PE irigasi', 'm', 2, 'BH-PIPE-PE', 12000),
        comp('Bahan', 'Lem PVC', 'kaleng', 0.02, 'BH-LEM-PVC', 45000),
        comp('Upah', 'Tukang pipa', 'OH', 0.15, 'UP-TUKANG-PIPA', 135000),
        comp('Upah', 'Pekerja', 'OH', 0.2, 'UP-PEKERJA', 110000),
      ],
    },
    {
      id: uid(), code: 'AHSP-32', name: 'Pemasangan paving block halaman', unit: 'm2', division: 'Sipil & Drainase',
      description: 'Contoh AHSP paving halaman per m² termasuk pasir alas.',
      components: [
        comp('Bahan', 'Paving block', 'm2', 1.05, 'BH-PAVING', 95000),
        comp('Bahan', 'Pasir alas', 'm3', 0.03, 'BH-PASIR-PASANG', 185000),
        comp('Upah', 'Tukang batu', 'OH', 0.18, 'UP-TUKANG-BATU', 135000),
        comp('Upah', 'Pekerja', 'OH', 0.45, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.015, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-33', name: 'Saluran drainase pasangan batu', unit: 'm3', division: 'Sipil & Drainase',
      description: 'Contoh AHSP drainase pasangan batu kali per m³.',
      components: [
        comp('Bahan', 'Batu kali', 'm3', 1.1, 'BH-BATU-KALI', 255000),
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 2.6, 'BH-PC50', 65000),
        comp('Bahan', 'Pasir pasang', 'm3', 0.45, 'BH-PASIR-PASANG', 185000),
        comp('Bahan', 'Air', 'm3', 0.15, 'BH-AIR', 12000),
        comp('Upah', 'Pekerja', 'OH', 1.3, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang batu', 'OH', 0.65, 'UP-TUKANG-BATU', 135000),
        comp('Upah', 'Kepala tukang', 'OH', 0.065, 'UP-KEPALA', 165000),
        comp('Upah', 'Mandor', 'OH', 0.065, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-34', name: 'Gorong-gorong beton bertulang Ø600 mm', unit: 'm', division: 'Sipil & Drainase',
      description: 'Contoh AHSP gorong-gorong per meter termasuk spesi sambungan.',
      components: [
        comp('Bahan', 'Gorong-gorong beton Ø600', 'm', 1, 'BH-GORONG', 285000),
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 0.15, 'BH-PC50', 65000),
        comp('Bahan', 'Pasir pasang', 'm3', 0.06, 'BH-PASIR-PASANG', 185000),
        comp('Upah', 'Pekerja', 'OH', 0.6, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang beton', 'OH', 0.2, 'UP-TUKANG-BETON', 135000),
        comp('Upah', 'Mandor', 'OH', 0.03, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-35', name: 'Pondasi telapak beton bertulang', unit: 'm3', division: 'Pondasi & Tanah',
      description: 'Contoh AHSP footplate beton bertulang per m³ (termasuk besi & bekisting sederhana).',
      components: [
        comp('Bahan', 'Semen Portland 50 kg', 'sak', 6.8, 'BH-PC50', 65000),
        comp('Bahan', 'Pasir beton', 'm3', 0.45, 'BH-PASIR-BETON', 205000),
        comp('Bahan', 'Kerikil / split beton', 'm3', 0.7, 'BH-KERIKIL', 290000),
        comp('Bahan', 'Air', 'm3', 0.2, 'BH-AIR', 12000),
        comp('Bahan', 'Besi beton ulir', 'kg', 60, 'BH-BESI10', 14500),
        comp('Bahan', 'Kayu bekisting', 'm3', 0.05, 'BH-KAYU-BKS', 2800000),
        comp('Upah', 'Pekerja', 'OH', 1.8, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang beton', 'OH', 0.35, 'UP-TUKANG-BETON', 135000),
        comp('Upah', 'Kepala tukang', 'OH', 0.04, 'UP-KEPALA', 165000),
        comp('Upah', 'Mandor', 'OH', 0.09, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-36', name: 'Instalasi AC split 1 PK lengkap', unit: 'unit', division: 'Mekanikal / HVAC',
      description: 'Contoh AHSP mekanikal per unit AC terpasang termasuk pipa tembaga & bracket.',
      components: [
        comp('Bahan', 'AC split 1 PK', 'unit', 1, 'BH-AC1PK', 4850000),
        comp('Bahan', 'Pipa tembaga AC', 'm', 3, 'BH-PIPA-TEMBAGA', 45000),
        comp('Bahan', 'Bracket outdoor AC', 'set', 1, 'BH-BRACKET-AC', 150000),
        comp('Upah', 'Teknisi AC', 'OH', 0.5, 'UP-TUKANG-AC', 175000),
        comp('Upah', 'Pekerja', 'OH', 0.25, 'UP-PEKERJA', 110000),
      ],
    },
    {
      id: uid(), code: 'AHSP-37', name: 'Penutup atap genteng metal + rangka', unit: 'm2', division: 'Atap & Penutup',
      description: 'Contoh AHSP atap genteng metal per m².',
      components: [
        comp('Bahan', 'Genteng metal berpasir', 'm2', 1.05, 'BH-GENTENG-METAL', 185000),
        comp('Bahan', 'Rangka hollow/reng galvanis', 'm', 1.5, 'BH-HOLLOW', 18500),
        comp('Bahan', 'Sekrup atap', 'kg', 0.2, 'BH-PAKU', 28000),
        comp('Upah', 'Tukang kayu (atap)', 'OH', 0.22, 'UP-TUKANG-KAYU', 140000),
        comp('Upah', 'Pekerja', 'OH', 0.3, 'UP-PEKERJA', 110000),
        comp('Upah', 'Mandor', 'OH', 0.015, 'UP-MANDOR', 175000),
      ],
    },
    {
      id: uid(), code: 'AHSP-38', name: 'Waterproofing membrane bakar', unit: 'm2', division: 'Atap & Penutup',
      description: 'Contoh AHSP waterproofing dak per m².',
      components: [
        comp('Bahan', 'Membrane bakar', 'm2', 1.05, 'BH-MEMBRANE', 95000),
        comp('Bahan', 'Primer waterproofing', 'liter', 0.2, 'BH-PRIMER-WP', 65000),
        comp('Upah', 'Tukang beton', 'OH', 0.12, 'UP-TUKANG-BETON', 135000),
        comp('Upah', 'Pekerja', 'OH', 0.18, 'UP-PEKERJA', 110000),
      ],
    },
    {
      id: uid(), code: 'AHSP-39', name: 'Struktur baja WF terpasang per 100 kg', unit: '100 kg', division: 'Konstruksi & Baja',
      description: 'Contoh AHSP struktur baja per 100 kg terpasang termasuk baut & cat anti karat.',
      components: [
        comp('Bahan', 'Profil baja WF/H-beam', 'kg', 105, 'BH-BAJA-WF', 19500),
        comp('Bahan', 'Baut & mur struktur', 'kg', 2, 'BH-BAUT', 35000),
        comp('Bahan', 'Cat anti karat', 'kg', 3, 'BH-CAT-ANTIKARAT', 55000),
        comp('Upah', 'Pekerja', 'OH', 4, 'UP-PEKERJA', 110000),
        comp('Upah', 'Tukang besi', 'OH', 3, 'UP-TUKANG-BESI', 140000),
        comp('Upah', 'Mandor', 'OH', 0.3, 'UP-MANDOR', 175000),
      ],
    },

  ];
}

function mkProject(partial: Partial<Project> & { name: string }): Project {
  return {
    id: uid(),
    code: partial.code || '',
    name: partial.name,
    location: partial.location || '',
    clientName: partial.clientName || '',
    fundingSource: partial.fundingSource || '',
    fiscalYear: partial.fiscalYear || 2026,
    status: partial.status || 'Perencanaan',
    targetSegment: partial.targetSegment || 'Semua',
    ppnRate: partial.ppnRate ?? 11,
    serviceRate: partial.serviceRate ?? 0,
    contingencyRate: partial.contingencyRate ?? 0,
    makerName: partial.makerName || '',
    checkerName: partial.checkerName || '',
    approverName: partial.approverName || '',
    description: partial.description || '',
    createdAt: new Date().toISOString(),
  };
}

export function seedState(): AppState {
  const prices = seedPrices();
  const ahspTemplates = seedAhspTemplates(prices);
  const byCode = (code: string) => prices.find((p) => p.code === code)?.price || 0;
  const tpl = (code: string) => ahspTemplates.find((t) => t.code === code)!;

  // Hitung harga satuan AHSP contoh dari pustaka (untuk seed RAB)
  const ahspPrice = (code: string) => {
    const t = tpl(code);
    return t.components.reduce((s, c) => {
      const p = c.priceId ? prices.find((x) => x.id === c.priceId)?.price ?? c.snapshotPrice : c.snapshotPrice;
      return s + c.coefficient * p;
    }, 0);
  };

  const projects: Project[] = [];
  const sections: RabSection[] = [];
  const items: RabItem[] = [];

  const addProjectWith = (
    proj: Project,
    secs: Array<{ name: string; its: Array<Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'> & { order: number }> }>,
  ) => {
    projects.push(proj);
    secs.forEach((s, si) => {
      const sec: RabSection = { id: uid(), projectId: proj.id, name: s.name, order: si };
      sections.push(sec);
      s.its.forEach((it) => items.push({ ...it, id: uid(), projectId: proj.id, sectionId: sec.id }));
    });
  };

  // 1) Contoh gedung sekolah — Mojokerto (instansi / HPS)
  addProjectWith(
    mkProject({
      code: 'RAB-2026-001', name: 'Pembangunan Ruang Kelas Baru — Contoh', location: 'Mojokerto, Jawa Timur',
      clientName: 'Contoh: Dinas Pendidikan', fundingSource: 'APBD (contoh)', fiscalYear: 2026,
      status: 'HPS', targetSegment: 'Instansi / PPK (HPS)', ppnRate: 11, serviceRate: 0, contingencyRate: 5,
      description: 'Proyek contoh. Ganti nama, lokasi, volume, dan harga sesuai pekerjaan nyata.',
    }),
    [
      {
        name: 'I. Pekerjaan Persiapan',
        its: [
          { code: '1.1', description: 'Pembersihan lapangan dan pembersihan lokasi', unit: 'm2', volume: 180, unitPrice: ahspPrice('AHSP-01'), sourceType: 'AHSP', ahspCode: 'AHSP-01', notes: 'Dari Generator AHSP', order: 0 },
          { code: '1.2', description: 'Pemasangan bouwplank', unit: 'm2', volume: 180, unitPrice: 9500, sourceType: 'Manual', notes: 'Harga manual contoh', order: 1 },
        ],
      },
      {
        name: 'II. Pekerjaan Tanah & Pondasi',
        its: [
          { code: '2.1', description: 'Galian tanah biasa sedalam 1 meter', unit: 'm3', volume: 42, unitPrice: ahspPrice('AHSP-02'), sourceType: 'AHSP', ahspCode: 'AHSP-02', notes: 'Dari Generator AHSP', order: 0 },
          { code: '2.2', description: 'Urugan pasir di bawah pondasi', unit: 'm3', volume: 18, unitPrice: ahspPrice('AHSP-04'), sourceType: 'AHSP', ahspCode: 'AHSP-04', notes: 'Dari Generator AHSP', order: 1 },
          { code: '2.3', description: 'Pondasi batu kali campuran 1 PC : 4 PP', unit: 'm3', volume: 16, unitPrice: ahspPrice('AHSP-05'), sourceType: 'AHSP', ahspCode: 'AHSP-05', notes: 'Dari Generator AHSP', order: 2 },
          { code: '2.4', description: 'Urugan kembali bekas galian', unit: 'm3', volume: 24, unitPrice: ahspPrice('AHSP-03'), sourceType: 'AHSP', ahspCode: 'AHSP-03', notes: 'Dari Generator AHSP', order: 3 },
        ],
      },
      {
        name: 'III. Pekerjaan Struktur',
        its: [
          { code: '3.1', description: 'Beton mutu fc 19,3 MPa (K-225)', unit: 'm3', volume: 12.5, unitPrice: ahspPrice('AHSP-06'), sourceType: 'AHSP', ahspCode: 'AHSP-06', notes: 'Dari Generator AHSP', order: 0 },
          { code: '3.2', description: 'Pembesian beton bertulang', unit: '100 kg', volume: 9, unitPrice: ahspPrice('AHSP-07'), sourceType: 'AHSP', ahspCode: 'AHSP-07', notes: 'Dari Generator AHSP', order: 1 },
        ],
      },
      {
        name: 'IV. Pekerjaan Dinding & Finishing',
        its: [
          { code: '4.1', description: 'Pasangan dinding bata merah spesi 1:4', unit: 'm2', volume: 145, unitPrice: ahspPrice('AHSP-08'), sourceType: 'AHSP', ahspCode: 'AHSP-08', notes: 'Dari Generator AHSP', order: 0 },
          { code: '4.2', description: 'Plesteran dinding spesi 1:4', unit: 'm2', volume: 145, unitPrice: ahspPrice('AHSP-09'), sourceType: 'AHSP', ahspCode: 'AHSP-09', notes: 'Dari Generator AHSP', order: 1 },
          { code: '4.3', description: 'Pemasangan keramik lantai 40x40 cm', unit: 'm2', volume: 120, unitPrice: ahspPrice('AHSP-10'), sourceType: 'AHSP', ahspCode: 'AHSP-10', notes: 'Dari Generator AHSP', order: 2 },
          { code: '4.4', description: 'Pengecatan dinding tembok', unit: 'm2', volume: 145, unitPrice: ahspPrice('AHSP-11'), sourceType: 'AHSP', ahspCode: 'AHSP-11', notes: 'Dari Generator AHSP', order: 3 },
        ],
      },
    ],
  );

  // 2) Contoh rumah tinggal — umum
  addProjectWith(
    mkProject({
      code: 'RAB-2026-002', name: 'Rumah Tinggal Tipe 45 — Contoh', location: 'Kota Mojokerto',
      clientName: 'Contoh: Pemilik rumah', fundingSource: 'Pribadi (contoh)', fiscalYear: 2026,
      status: 'Perencanaan', targetSegment: 'Umum / Pemilik Rumah', ppnRate: 11, serviceRate: 10, contingencyRate: 5,
      description: 'Contoh estimasi biaya bangun rumah untuk pemilik rumah. Jasa kontraktor 10% contoh.',
    }),
    [
      {
        name: 'Pondasi & Struktur',
        its: [
          { code: '1.1', description: 'Galian tanah pondasi', unit: 'm3', volume: 28, unitPrice: ahspPrice('AHSP-02'), sourceType: 'AHSP', ahspCode: 'AHSP-02', notes: '', order: 0 },
          { code: '1.2', description: 'Pondasi batu kali 1 PC : 4 PP', unit: 'm3', volume: 11, unitPrice: ahspPrice('AHSP-05'), sourceType: 'AHSP', ahspCode: 'AHSP-05', notes: '', order: 1 },
          { code: '1.3', description: 'Beton K-225 (sloof, kolom, ring balok)', unit: 'm3', volume: 9, unitPrice: ahspPrice('AHSP-06'), sourceType: 'AHSP', ahspCode: 'AHSP-06', notes: '', order: 2 },
        ],
      },
      {
        name: 'Dinding & Finishing',
        its: [
          { code: '2.1', description: 'Pasangan bata merah 1:4', unit: 'm2', volume: 160, unitPrice: ahspPrice('AHSP-08'), sourceType: 'AHSP', ahspCode: 'AHSP-08', notes: '', order: 0 },
          { code: '2.2', description: 'Plesteran 1:4', unit: 'm2', volume: 160, unitPrice: ahspPrice('AHSP-09'), sourceType: 'AHSP', ahspCode: 'AHSP-09', notes: '', order: 1 },
          { code: '2.3', description: 'Lantai keramik 40x40', unit: 'm2', volume: 90, unitPrice: ahspPrice('AHSP-10'), sourceType: 'AHSP', ahspCode: 'AHSP-10', notes: '', order: 2 },
          { code: '2.4', description: 'Cat dinding interior', unit: 'm2', volume: 160, unitPrice: ahspPrice('AHSP-11'), sourceType: 'AHSP', ahspCode: 'AHSP-11', notes: '', order: 3 },
          { code: '2.5', description: 'Pekerjaan kusen, pintu, dan jendela (contoh lump sum per unit)', unit: 'unit', volume: 5, unitPrice: 1850000, sourceType: 'Manual', notes: 'Input manual — sesuaikan material kusen', order: 4 },
        ],
      },
    ],
  );

  // 3) Contoh jalan lingkungan — mahasiswa/infra
  addProjectWith(
    mkProject({
      code: 'RAB-2026-003', name: 'Peningkatan Jalan Lingkungan — Contoh', location: 'Kab. Mojokerto',
      clientName: 'Contoh: Pemerintah Desa', fundingSource: 'Dana Desa (contoh)', fiscalYear: 2026,
      status: 'Konsep', targetSegment: 'Mahasiswa / Praktisi', ppnRate: 11, serviceRate: 0, contingencyRate: 5,
      description: 'Contoh pekerjaan infrastruktur untuk pembelajaran. Harga sebagian manual — isi dari pustaka/survei.',
    }),
    [
      {
        name: 'Pekerjaan Tanah',
        its: [
          { code: '1.1', description: 'Galian tanah biasa', unit: 'm3', volume: 210, unitPrice: ahspPrice('AHSP-02'), sourceType: 'AHSP', ahspCode: 'AHSP-02', notes: '', order: 0 },
          { code: '1.2', description: 'Urugan kembali dan pemadatan', unit: 'm3', volume: 85, unitPrice: ahspPrice('AHSP-03'), sourceType: 'AHSP', ahspCode: 'AHSP-03', notes: '', order: 1 },
        ],
      },
      {
        name: 'Pekerjaan Perkerasan',
        its: [
          { code: '2.1', description: 'Lapis pondasi agregat kelas B', unit: 'm3', volume: 120, unitPrice: 385000, sourceType: 'Pustaka Harga', notes: `Dari pustaka (contoh): ${fmtExample(byCode('BH-KERIKIL'))}`, order: 0 },
        ],
      },
    ],
  );


  // 4) Contoh kawasan: taman + sipil/drainase/jalan/jembatan kecil + utilitas + GRC
  addProjectWith(
    mkProject({
      code: 'RAB-2026-004', name: 'Taman Lingkungan, Drainase & Utilitas — Contoh', location: 'Mojokerto, Jawa Timur',
      clientName: 'Contoh: RW / Pemerintah Desa', fundingSource: 'Swadaya + Dana Desa (contoh)', fiscalYear: 2026,
      status: 'Konsep', targetSegment: 'Semua', ppnRate: 11, serviceRate: 0, contingencyRate: 5,
      description: 'Contoh cakupan banyak bidang: sipil, jalan, jembatan kecil, plumbing/irigasi, electrical taman, GRC, eksterior, dan taman & lanskap. Semua harga contoh dari AHSP/pustaka.',
    }),
    [
      {
        name: 'Sipil & Drainase',
        its: [
          { code: '1.1', description: 'Saluran drainase pasangan batu kali', unit: 'm3', volume: 18, unitPrice: ahspPrice('AHSP-33'), sourceType: 'AHSP', ahspCode: 'AHSP-33', notes: 'Dari Generator AHSP', order: 0 },
          { code: '1.2', description: 'Gorong-gorong beton bertulang Ø600 mm', unit: 'm', volume: 12, unitPrice: ahspPrice('AHSP-34'), sourceType: 'AHSP', ahspCode: 'AHSP-34', notes: 'Dari Generator AHSP', order: 1 },
        ],
      },
      {
        name: 'Jalan & Halaman',
        its: [
          { code: '2.1', description: 'Lapis pondasi agregat jalan lingkungan', unit: 'm3', volume: 25, unitPrice: ahspPrice('AHSP-17'), sourceType: 'AHSP', ahspCode: 'AHSP-17', notes: 'Dari Generator AHSP', order: 0 },
          { code: '2.2', description: 'Perkerasan aspal hotmix tebal 5 cm', unit: 'm2', volume: 180, unitPrice: ahspPrice('AHSP-18'), sourceType: 'AHSP', ahspCode: 'AHSP-18', notes: 'Dari Generator AHSP', order: 1 },
          { code: '2.3', description: 'Paving block halaman taman', unit: 'm2', volume: 220, unitPrice: ahspPrice('AHSP-32'), sourceType: 'AHSP', ahspCode: 'AHSP-32', notes: 'Dari Generator AHSP', order: 2 },
        ],
      },
      {
        name: 'Jembatan Kecil',
        its: [
          { code: '3.1', description: 'Beton abutmen & wing wall jembatan', unit: 'm3', volume: 6, unitPrice: ahspPrice('AHSP-06'), sourceType: 'AHSP', ahspCode: 'AHSP-06', notes: 'Dari Generator AHSP', order: 0 },
          { code: '3.2', description: 'Railing jembatan galvanis + cat anti karat', unit: 'm', volume: 24, unitPrice: ahspPrice('AHSP-20'), sourceType: 'AHSP', ahspCode: 'AHSP-20', notes: 'Dari Generator AHSP', order: 1 },
        ],
      },
      {
        name: 'Plumbing, Irigasi & Electrical Taman',
        its: [
          { code: '4.1', description: 'Instalasi pipa PVC air bersih/irigasi taman', unit: 'm', volume: 60, unitPrice: ahspPrice('AHSP-12'), sourceType: 'AHSP', ahspCode: 'AHSP-12', notes: 'Dari Generator AHSP', order: 0 },
          { code: '4.2', description: 'Irigasi taman sprinkler', unit: 'titik', volume: 12, unitPrice: ahspPrice('AHSP-31'), sourceType: 'AHSP', ahspCode: 'AHSP-31', notes: 'Dari Generator AHSP', order: 1 },
          { code: '4.3', description: 'Titik lampu taman & stop kontak', unit: 'titik', volume: 18, unitPrice: ahspPrice('AHSP-15'), sourceType: 'AHSP', ahspCode: 'AHSP-15', notes: 'Dari Generator AHSP', order: 2 },
          { code: '4.4', description: 'Panel listrik DB taman lengkap', unit: 'unit', volume: 1, unitPrice: ahspPrice('AHSP-16'), sourceType: 'AHSP', ahspCode: 'AHSP-16', notes: 'Dari Generator AHSP', order: 3 },
        ],
      },
      {
        name: 'Taman & Lanskap',
        its: [
          { code: '5.1', description: 'Penanaman rumput taman', unit: 'm2', volume: 650, unitPrice: ahspPrice('AHSP-28'), sourceType: 'AHSP', ahspCode: 'AHSP-28', notes: 'Dari Generator AHSP', order: 0 },
          { code: '5.2', description: 'Penanaman pohon pelindung/hias + ajir', unit: 'pohon', volume: 24, unitPrice: ahspPrice('AHSP-29'), sourceType: 'AHSP', ahspCode: 'AHSP-29', notes: 'Dari Generator AHSP', order: 1 },
          { code: '5.3', description: 'Taman kering batu & koral hias', unit: 'm2', volume: 45, unitPrice: ahspPrice('AHSP-30'), sourceType: 'AHSP', ahspCode: 'AHSP-30', notes: 'Dari Generator AHSP', order: 2 },
        ],
      },
      {
        name: 'GRC & Eksterior',
        its: [
          { code: '6.1', description: 'Panel GRC gapura/fasad taman', unit: 'm2', volume: 30, unitPrice: ahspPrice('AHSP-21'), sourceType: 'AHSP', ahspCode: 'AHSP-21', notes: 'Dari Generator AHSP', order: 0 },
          { code: '6.2', description: 'Kolom & ornamen GRC', unit: 'bh', volume: 4, unitPrice: ahspPrice('AHSP-22'), sourceType: 'AHSP', ahspCode: 'AHSP-22', notes: 'Dari Generator AHSP', order: 1 },
          { code: '6.3', description: 'Pengecatan dinding eksterior pagar/gapura', unit: 'm2', volume: 80, unitPrice: ahspPrice('AHSP-26'), sourceType: 'AHSP', ahspCode: 'AHSP-26', notes: 'Dari Generator AHSP', order: 2 },
        ],
      },
    ],
  );

  return { projects, sections, items, prices, ahspTemplates, designs: seedDesigns(projects[0]?.id || '') };
}

function fmtExample(n: number) {
  return n ? `kerikil ${n.toLocaleString('id-ID')}/m3` : '';
}

export const UNITS = ['m2', 'm3', 'm', 'ls', 'unit', 'bh', 'sak', 'kg', '100 kg', 'OH', 'hari', 'liter', 'lbr', 'tabung', 'titik', 'pohon', 'set', 'kaleng'];

export const DIVISION_SUGGESTIONS = [
  'Pekerjaan Persiapan',
  'Pekerjaan Tanah & Pondasi',
  'Pekerjaan Struktur',
  'Pekerjaan Dinding',
  'Pekerjaan Atap',
  'Pekerjaan Lantai',
  'Pekerjaan Finishing',
  'Pekerjaan MEP (Listrik & Air)',
  'Pekerjaan Luar Bangunan',
  'Pekerjaan Sipil & Drainase',
  'Pekerjaan Jalan',
  'Pekerjaan Jembatan',
  'Pekerjaan Plumbing & Sanitasi',
  'Pekerjaan Electrical',
  'Pekerjaan Mekanikal (AC & Ventilasi)',
  'Pekerjaan Interior',
  'Pekerjaan Eksterior & Fasad',
  'Pekerjaan GRC',
  'Pekerjaan Atap',
  'Pekerjaan Taman & Lanskap',
  'Pekerjaan Struktur Baja',
];

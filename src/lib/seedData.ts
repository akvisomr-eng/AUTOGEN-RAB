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

  return { projects, sections, items, prices, ahspTemplates, designs: seedDesigns(projects[0]?.id || '') };
}

function fmtExample(n: number) {
  return n ? `kerikil ${n.toLocaleString('id-ID')}/m3` : '';
}

export const UNITS = ['m2', 'm3', 'm', 'ls', 'unit', 'bh', 'sak', 'kg', '100 kg', 'OH', 'hari', 'liter', 'lbr', 'tabung', 'titik'];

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
];

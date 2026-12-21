/**
 * Taksonomi bidang pekerjaan teknis AUTOGEN-RAB.
 * Setiap bidang punya seksi/divisi baku dan paket template BoQ
 * (item dapat merujuk kode AHSP atau kode harga di Pustaka Harga).
 */
export interface TradeTemplateItem {
  description: string;
  unit: string;
  volume: number;
  ahspCode?: string;
  priceCode?: string; // kode Pustaka Harga bila harga manual
  manualPrice?: number;
  notes?: string;
}

export interface TradeSection {
  name: string;
  items: TradeTemplateItem[];
}

export interface TradeCategory {
  id: string;
  name: string;
  description: string;
  sections: TradeSection[];
}

export const TRADES: TradeCategory[] = [
  {
    id: 'persiapan',
    name: 'Persiapan & Umum',
    description: 'Pembersihan lahan, pengukuran, bouwplank, direksi keet & K3 awal.',
    sections: [
      { name: 'Pekerjaan Persiapan', items: [
        { description: 'Pembersihan lapangan dan pembersihan lokasi', unit: 'm2', volume: 100, ahspCode: 'AHSP-01' },
        { description: 'Pemasangan bouwplank dan patok ukur', unit: 'm2', volume: 100, priceCode: 'BH-KAYU-BKS', manualPrice: 9500, notes: 'Harga contoh — sesuaikan' },
        { description: 'Mobilisasi peralatan dan direksi keet (lump sum)', unit: 'unit', volume: 1, manualPrice: 7500000, notes: 'Harga contoh lump sum' },
        { description: 'Keselamatan & kesehatan kerja (K3): rambu, pagar pengaman, APD', unit: 'ls', volume: 1, manualPrice: 3500000, notes: 'Harga contoh lump sum' },
      ]},
    ],
  },
  {
    id: 'pondasi',
    name: 'Pondasi & Tanah',
    description: 'Galian, urugan, pondasi batu kali dan telapak, lantai kerja.',
    sections: [
      { name: 'Pekerjaan Tanah & Pondasi', items: [
        { description: 'Galian tanah biasa sedalam 1 meter', unit: 'm3', volume: 30, ahspCode: 'AHSP-02' },
        { description: 'Urugan pasir di bawah pondasi', unit: 'm3', volume: 12, ahspCode: 'AHSP-04' },
        { description: 'Pondasi batu kali campuran 1 PC : 4 PP', unit: 'm3', volume: 10, ahspCode: 'AHSP-05' },
        { description: 'Pondasi telapak beton bertulang (footplate)', unit: 'm3', volume: 6, ahspCode: 'AHSP-35' },
        { description: 'Urugan kembali bekas galian', unit: 'm3', volume: 18, ahspCode: 'AHSP-03' },
        { description: 'Lantai kerja beton K-125', unit: 'm3', volume: 2, ahspCode: 'AHSP-06', notes: 'Mutu disesuaikan (contoh memakai AHSP-06)' },
      ]},
    ],
  },
  {
    id: 'konstruksi',
    name: 'Konstruksi & Struktur',
    description: 'Beton bertulang, bekisting, pembesian, dan struktur baja.',
    sections: [
      { name: 'Pekerjaan Struktur Beton', items: [
        { description: 'Beton mutu fc 19,3 MPa (K-225)', unit: 'm3', volume: 10, ahspCode: 'AHSP-06' },
        { description: 'Pembesian beton bertulang', unit: '100 kg', volume: 8, ahspCode: 'AHSP-07' },
        { description: 'Bekisting kolom/balok (sewa + upah pasang)', unit: 'm2', volume: 40, manualPrice: 185000, notes: 'Harga contoh per m² bekisting' },
      ]},
      { name: 'Pekerjaan Struktur Baja', items: [
        { description: 'Struktur baja WF terpasang (kolom & balok)', unit: '100 kg', volume: 20, ahspCode: 'AHSP-39' },
        { description: 'Pengecatan anti karat struktur baja', unit: 'm2', volume: 60, manualPrice: 65000, notes: 'Harga contoh per m²' },
      ]},
    ],
  },
  {
    id: 'sipil',
    name: 'Sipil & Drainase',
    description: 'Saluran drainase, gorong-gorong, pasangan batu sipil.',
    sections: [
      { name: 'Pekerjaan Sipil & Drainase', items: [
        { description: 'Saluran drainase pasangan batu kali + mortar', unit: 'm3', volume: 15, ahspCode: 'AHSP-33' },
        { description: 'Gorong-gorong beton bertulang Ø600 mm', unit: 'm', volume: 12, ahspCode: 'AHSP-34' },
        { description: 'Plesteran saluran drainase', unit: 'm2', volume: 40, ahspCode: 'AHSP-09' },
        { description: 'Pekerjaan tanah galian saluran', unit: 'm3', volume: 25, ahspCode: 'AHSP-02' },
      ]},
    ],
  },
  {
    id: 'jalan',
    name: 'Jalan',
    description: 'Lapis pondasi agregat, perkerasan aspal/beton, paving, marka jalan.',
    sections: [
      { name: 'Pekerjaan Jalan', items: [
        { description: 'Lapis pondasi agregat kelas B', unit: 'm3', volume: 60, ahspCode: 'AHSP-17' },
        { description: 'Perkerasan aspal hotmix tebal 5 cm', unit: 'm2', volume: 300, ahspCode: 'AHSP-18' },
        { description: 'Marka jalan cat thermoplastic', unit: 'm2', volume: 25, ahspCode: 'AHSP-19' },
        { description: 'Pekerjaan bahu jalan / paving halaman', unit: 'm2', volume: 100, ahspCode: 'AHSP-32' },
      ]},
    ],
  },
  {
    id: 'jembatan',
    name: 'Jembatan',
    description: 'Abutmen, lantai/deck, railing dan perlengkapan jembatan kecil-menengah.',
    sections: [
      { name: 'Pekerjaan Jembatan', items: [
        { description: 'Beton abutmen & wing wall fc 19,3 MPa', unit: 'm3', volume: 8, ahspCode: 'AHSP-06' },
        { description: 'Pembesian beton bertulang jembatan', unit: '100 kg', volume: 10, ahspCode: 'AHSP-07' },
        { description: 'Railing jembatan pipa galvanis + cat anti karat', unit: 'm', volume: 24, ahspCode: 'AHSP-20' },
        { description: 'Lantai jembatan (deck) beton bertulang', unit: 'm3', volume: 5, ahspCode: 'AHSP-06' },
      ]},
    ],
  },
  {
    id: 'plumbing',
    name: 'Plumbing & Sanitasi',
    description: 'Pipa air bersih/kotor, sanitair (closet/wastafel), floor drain, septic tank, pompa & toren.',
    sections: [
      { name: 'Pekerjaan Plumbing & Sanitasi', items: [
        { description: 'Instalasi pipa PVC air bersih Ø3/4"', unit: 'm', volume: 60, ahspCode: 'AHSP-12' },
        { description: 'Instalsi pipa air kotor Ø2-3" (contoh memakai AHSP-12)', unit: 'm', volume: 40, ahspCode: 'AHSP-12', notes: 'Diameter lebih besar — sesuaikan harga' },
        { description: 'Pemasangan closet duduk + wastafel set', unit: 'unit', volume: 3, ahspCode: 'AHSP-13' },
        { description: 'Septic tank beton pracetak + bak resapan', unit: 'unit', volume: 1, ahspCode: 'AHSP-14' },
        { description: 'Pompa air bersih + toren (unit set)', unit: 'unit', volume: 1, manualPrice: 4850000, notes: 'Harga contoh 1 set pompa + toren 1000 L' },
      ]},
    ],
  },
  {
    id: 'electrical',
    name: 'Electrical & ELV',
    description: 'Instalasi kabel & titik lampu/stop kontak, panel DB/MCB, grounding, lampu taman/PJU, CCTV & jaringan.',
    sections: [
      { name: 'Pekerjaan Electrical', items: [
        { description: 'Instalasi kabel NYM — titik lampu & stop kontak', unit: 'titik', volume: 24, ahspCode: 'AHSP-15' },
        { description: 'Panel listrik DB lengkap dengan MCB & grounding', unit: 'unit', volume: 1, ahspCode: 'AHSP-16' },
        { description: 'Penerangan jalan/taman (PJU) per titik', unit: 'titik', volume: 6, ahspCode: 'AHSP-15', notes: 'Tiang & armatur menyesuaikan — periksa harga' },
        { description: 'Instalasi CCTV & jaringan data (contoh per titik)', unit: 'titik', volume: 6, manualPrice: 1850000, notes: 'Harga contoh per titik kamera/access point' },
      ]},
    ],
  },
  {
    id: 'mekanikal',
    name: 'Mekanikal / HVAC',
    description: 'Instalasi AC split & ducting, exhaust fan, ventilasi mekanis.',
    sections: [
      { name: 'Pekerjaan Mekanikal (AC & Ventilasi)', items: [
        { description: 'Instalasi AC split 1 PK lengkap', unit: 'unit', volume: 4, ahspCode: 'AHSP-36' },
        { description: 'Ducting galvanis + insulation (contoh per m²)', unit: 'm2', volume: 30, manualPrice: 325000, notes: 'Harga contoh per m² ducting' },
        { description: 'Exhaust fan & ventilasi (unit)', unit: 'unit', volume: 3, manualPrice: 1250000, notes: 'Harga contoh per unit terpasang' },
      ]},
    ],
  },
  {
    id: 'interior',
    name: 'Interior',
    description: 'Plafon & partisi gypsum, lantai kayu, pintu/kusen, wardrobe & kitchen set, finishing interior.',
    sections: [
      { name: 'Pekerjaan Interior', items: [
        { description: 'Plafon gypsumboard + rangka hollow', unit: 'm2', volume: 80, ahspCode: 'AHSP-23' },
        { description: 'Partisi gypsum dua sisi', unit: 'm2', volume: 40, ahspCode: 'AHSP-24' },
        { description: 'Lantai kayu / parket', unit: 'm2', volume: 60, ahspCode: 'AHSP-25' },
        { description: 'Kitchen set / wardrobe custom (contoh per m²)', unit: 'm2', volume: 6, manualPrice: 2850000, notes: 'Harga contoh per m² — sangat tergantung material' },
        { description: 'Pintu panel + kusen (unit set)', unit: 'unit', volume: 5, manualPrice: 2450000, notes: 'Harga contoh per unit' },
      ]},
    ],
  },
  {
    id: 'eksterior',
    name: 'Eksterior & Fasad',
    description: 'Pengecatan eksterior, fasad ACP/cladding, pekerjaan luar bangunan.',
    sections: [
      { name: 'Pekerjaan Eksterior & Fasad', items: [
        { description: 'Pengecatan dinding eksterior', unit: 'm2', volume: 120, ahspCode: 'AHSP-26' },
        { description: 'Fasad aluminium composite panel (ACP)', unit: 'm2', volume: 35, ahspCode: 'AHSP-27' },
        { description: 'Paving halaman + pagar lingkungan (contoh paving)', unit: 'm2', volume: 100, ahspCode: 'AHSP-32' },
      ]},
    ],
  },
  {
    id: 'grc',
    name: 'GRC (Glass Fibre Reinforced Cement)',
    description: 'Panel dinding GRC, kolom/ornamen GRC, lisplang & aksesoris fasad GRC.',
    sections: [
      { name: 'Pekerjaan GRC', items: [
        { description: 'Pemasangan panel dinding GRC', unit: 'm2', volume: 45, ahspCode: 'AHSP-21' },
        { description: 'Kolom & ornamen GRC (gapura/fasad)', unit: 'bh', volume: 4, ahspCode: 'AHSP-22' },
        { description: 'Lisplang & aksesoris GRC (contoh per m)', unit: 'm', volume: 30, manualPrice: 385000, notes: 'Harga contoh per meter terpasang' },
      ]},
    ],
  },
  {
    id: 'atap',
    name: 'Atap & Penutup',
    description: 'Penutup atap genteng metal/beton, rangka atap, waterproofing.',
    sections: [
      { name: 'Pekerjaan Atap', items: [
        { description: 'Penutup atap genteng metal + rangka', unit: 'm2', volume: 90, ahspCode: 'AHSP-37' },
        { description: 'Waterproofing membrane bakar (dak)', unit: 'm2', volume: 40, ahspCode: 'AHSP-38' },
        { description: 'Talang & aksesoris atap (contoh per m)', unit: 'm', volume: 20, manualPrice: 145000, notes: 'Harga contoh per meter talang terpasang' },
      ]},
    ],
  },
  {
    id: 'taman',
    name: 'Taman & Lanskap',
    description: 'Penanaman rumput & pohon, taman kering, batu taman, irigasi sprinkler, lampu & ornamen taman.',
    sections: [
      { name: 'Pekerjaan Taman & Lanskap', items: [
        { description: 'Penanaman rumput taman (gajah mini/lembaran)', unit: 'm2', volume: 250, ahspCode: 'AHSP-28' },
        { description: 'Penanaman pohon pelindung/hias + ajir', unit: 'pohon', volume: 12, ahspCode: 'AHSP-29' },
        { description: 'Taman kering: batu taman, koral & pasir hias', unit: 'm2', volume: 35, ahspCode: 'AHSP-30' },
        { description: 'Irigasi taman sprinkler', unit: 'titik', volume: 16, ahspCode: 'AHSP-31' },
        { description: 'Lampu taman & ornamen (contoh per titik)', unit: 'titik', volume: 10, manualPrice: 685000, notes: 'Harga contoh per titik lampu taman' },
        { description: 'Pemeliharaan taman awal (3 bulan, lump sum)', unit: 'ls', volume: 1, manualPrice: 4500000, notes: 'Harga contoh lump sum' },
      ]},
    ],
  },
  {
    id: 'luar',
    name: 'Pekerjaan Luar & Lainnya',
    description: 'Paving, pagar, saluran keliling, perawatan & pekerjaan penunjang lain.',
    sections: [
      { name: 'Pekerjaan Luar & Lainnya', items: [
        { description: 'Paving block halaman', unit: 'm2', volume: 120, ahspCode: 'AHSP-32' },
        { description: 'Pagar lingkungan pasangan bata + plester (contoh per m)', unit: 'm', volume: 25, ahspCode: 'AHSP-08', notes: 'Memakai AHSP pasangan bata sebagai pendekatan' },
        { description: 'Rambu & marka lingkungan (contoh lump sum)', unit: 'ls', volume: 1, manualPrice: 2750000, notes: 'Harga contoh lump sum' },
      ]},
    ],
  },
];

export function allTradeSections(): string[] {
  const out: string[] = [];
  TRADES.forEach((t) => t.sections.forEach((s) => { if (!out.includes(s.name)) out.push(s.name); }));
  return out;
}

export function tradeById(id: string): TradeCategory | undefined {
  return TRADES.find((t) => t.id === id);
}

export type ProjectStatus =
  | 'Konsep'
  | 'Perencanaan'
  | 'HPS'
  | 'Penawaran'
  | 'Pelaksanaan'
  | 'Selesai'
  | 'Arsip';

export type TargetSegment =
  | 'Kontraktor / Konsultan'
  | 'Instansi / PPK (HPS)'
  | 'Mahasiswa / Praktisi'
  | 'Umum / Pemilik Rumah'
  | 'Semua';

export type SourceType =
  | 'Manual'
  | 'AHSP'
  | 'Import Excel'
  | 'Pustaka Harga'
  | 'Template BoQ'
  | 'Desain 2D/3D';

export type PriceCategory = 'Bahan' | 'Upah' | 'Alat';

export interface Project {
  id: string;
  code: string;
  name: string;
  location: string;
  clientName: string;
  fundingSource: string;
  fiscalYear: number;
  status: ProjectStatus;
  targetSegment: TargetSegment;
  ppnRate: number; // persen, mis. 11
  serviceRate: number; // persen jasa/kontraktor di atas subtotal (sebelum PPN)
  contingencyRate: number; // persen cadangan
  makerName: string;
  checkerName: string;
  approverName: string;
  description: string;
  createdAt: string;
}

export interface RabSection {
  id: string;
  projectId: string;
  name: string;
  order: number;
}

export interface RabItem {
  id: string;
  projectId: string;
  sectionId: string;
  code: string;
  description: string;
  unit: string;
  volume: number;
  unitPrice: number;
  sourceType: SourceType;
  ahspCode?: string;
  notes: string;
  order: number;
}

export interface PriceItem {
  id: string;
  code: string;
  name: string;
  unit: string;
  category: PriceCategory;
  price: number;
  region: string;
  source: string;
}

export interface AhspComponent {
  id: string;
  type: 'Bahan' | 'Upah' | 'Alat';
  name: string;
  unit: string;
  coefficient: number;
  priceId?: string; // ke PriceItem.id, kalau ada harga mengikuti pustaka
  snapshotPrice: number; // fallback bila priceId tidak ditemukan
}

export interface AhspTemplate {
  id: string;
  code: string;
  name: string;
  unit: string;
  division: string;
  description: string;
  components: AhspComponent[];
}

export interface AppState {
  projects: Project[];
  sections: RabSection[];
  items: RabItem[];
  prices: PriceItem[];
  ahspTemplates: AhspTemplate[];
  designs: DesignProject[];
}

export interface RabRecap {
  subtotal: number;
  service: number;
  contingency: number;
  ppnBase: number;
  ppn: number;
  total: number;
  bySection: { section: RabSection; items: RabItem[]; subtotal: number }[];
}

/* ---------- Desain 2D/3D ---------- */
export interface DesignWall {
  id: string;
  x1: number; y1: number; x2: number; y2: number; // meter, asal kiri-atas denah
  thickness: number; // meter
}
export interface DesignRoom {
  id: string;
  name: string;
  x: number; y: number; w: number; h: number; // meter
  floorType: string; // Keramik, Granit, Kayu, Tegel, ...
}
export interface DesignOpening {
  id: string;
  wallId: string;
  type: 'pintu' | 'jendela';
  t: number; // posisi 0..1 sepanjang dinding
  width: number; height: number; sill: number; // meter (sill = tinggi ambang dari lantai)
}
export type RoofType = 'none' | 'datar' | 'pelana' | 'limas';
export interface DesignProject {
  id: string;
  projectId: string; // proyek RAB terkait (boleh kosong)
  name: string;
  wallHeight: number; // meter
  roofType: RoofType;
  roofHeight: number; // meter (tinggi nok dari atas dinding)
  overhang: number; // meter, kelebihan atap dari dinding luar
  walls: DesignWall[];
  rooms: DesignRoom[];
  openings: DesignOpening[];
  createdAt: string;
}
export type DesignSelection =
  | { kind: 'wall'; id: string }
  | { kind: 'room'; id: string }
  | { kind: 'opening'; id: string }
  | null;

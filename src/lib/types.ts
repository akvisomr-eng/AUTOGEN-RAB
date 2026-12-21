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
  | 'Template BoQ';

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

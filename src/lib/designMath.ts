import type { DesignOpening, DesignProject, DesignRoom, DesignWall } from './types';
import { uid } from './utils';

export const wallLen = (w: DesignWall) => Math.hypot(w.x2 - w.x1, w.y2 - w.y1);
export const roomArea = (r: DesignRoom) => Math.max(0, r.w) * Math.max(0, r.h);

export function snapVal(v: number, snap: boolean, step = 0.25): number {
  return snap ? Math.round(v / step) * step : Math.round(v * 100) / 100;
}

export interface Bounds { minX: number; minY: number; maxX: number; maxY: number; w: number; h: number }

export function designBounds(d: DesignProject, pad = 1.2): Bounds {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  const eat = (x: number, y: number) => {
    minX = Math.min(minX, x); minY = Math.min(minY, y);
    maxX = Math.max(maxX, x); maxY = Math.max(maxY, y);
  };
  d.walls.forEach((w) => { eat(w.x1, w.y1); eat(w.x2, w.y2); });
  d.rooms.forEach((r) => { eat(r.x, r.y); eat(r.x + r.w, r.y + r.h); });
  if (!isFinite(minX)) { minX = 0; minY = 0; maxX = 9; maxY = 7; }
  return { minX: minX - pad, minY: minY - pad, maxX: maxX + pad, maxY: maxY + pad, w: maxX - minX + pad * 2, h: maxY - minY + pad * 2 };
}

export function actualFootprint(d: DesignProject): { w: number; h: number } {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  const eat = (x: number, y: number) => { minX = Math.min(minX, x); minY = Math.min(minY, y); maxX = Math.max(maxX, x); maxY = Math.max(maxY, y); };
  d.walls.forEach((w) => { eat(w.x1, w.y1); eat(w.x2, w.y2); });
  if (!isFinite(minX)) return { w: 9, h: 7 };
  return { w: maxX - minX, h: maxY - minY };
}

export function openingCenter(w: DesignWall, o: DesignOpening): { x: number; y: number; angleDeg: number } {
  const x = w.x1 + (w.x2 - w.x1) * o.t;
  const y = w.y1 + (w.y2 - w.y1) * o.t;
  return { x, y, angleDeg: (Math.atan2(w.y2 - w.y1, w.x2 - w.x1) * 180) / Math.PI };
}

/** Proyeksi titik ke dinding terdekat: kembalikan wall + t + jarak. */
export function nearestOnWalls(walls: DesignWall[], x: number, y: number): { wall: DesignWall; t: number; dist: number } | null {
  let best: { wall: DesignWall; t: number; dist: number } | null = null;
  for (const w of walls) {
    const dx = w.x2 - w.x1, dy = w.y2 - w.y1;
    const L2 = dx * dx + dy * dy;
    if (L2 < 1e-9) continue;
    let t = ((x - w.x1) * dx + (y - w.y1) * dy) / L2;
    t = Math.max(0, Math.min(1, t));
    const px = w.x1 + dx * t, py = w.y1 + dy * t;
    const dist = Math.hypot(x - px, y - py);
    if (!best || dist < best.dist) best = { wall: w, t, dist };
  }
  return best;
}

/* ---------- Statistik & QTO ---------- */
export interface QtoAssumptions {
  trenchWidth: number; trenchDepth: number; // galian pondasi (m)
  pondWidth: number; pondHeight: number; // pondasi batu kali (m)
  backfillFactor: number; // urugan kembali = faktor × galian
  plasterFactor: number; // m² plester per m² dinding bersih
  paintFactor: number; // m² cat per m² dinding bersih
  siteWidth: number; siteDepth: number; // luas lahan asumsi untuk taman halaman (m)
}
export const DEFAULT_ASSUMPTIONS: QtoAssumptions = {
  trenchWidth: 0.7, trenchDepth: 0.8, pondWidth: 0.6, pondHeight: 0.5,
  backfillFactor: 0.55, plasterFactor: 1.8, paintFactor: 1.8,
  siteWidth: 12, siteDepth: 10,
};

export interface DesignStats {
  footprintW: number; footprintH: number; footprintArea: number; perimeter: number;
  wallLength: number; wallGrossArea: number; openingArea: number; netWallArea: number;
  floorArea: number; roofArea: number; wallCount: number; roomCount: number; openingCount: number;
}

export function roofAreaCalc(d: DesignProject, fp: { w: number; h: number }): number {
  const ov = d.overhang || 0;
  const W = fp.w + ov * 2, H = fp.h + ov * 2;
  if (d.roofType === 'none') return 0;
  if (d.roofType === 'datar') return W * H;
  if (d.roofType === 'limas') {
    // permukaan limas ≈ keliling alas × tinggi miring rata-rata / 2 (aproksimasi)
    const slope = Math.hypot(Math.min(W, H) / 2, d.roofHeight || 1.5);
    return 2 * (W + H) * slope * 0.6 + W * H * 0.25;
  }
  // pelana: dua bidang miring sepanjang sisi panjang
  const long = Math.max(W, H), shortHalf = Math.min(W, H) / 2;
  const slopeLen = Math.hypot(shortHalf, d.roofHeight || 1.5);
  return 2 * long * slopeLen;
}

export function computeDesignStats(d: DesignProject, a: QtoAssumptions = DEFAULT_ASSUMPTIONS): DesignStats {
  void a;
  const fp = actualFootprint(d);
  const footprintArea = fp.w * fp.h;
  const perimeter = 2 * (fp.w + fp.h);
  const wallLength = d.walls.reduce((s, w) => s + wallLen(w), 0);
  const wallGrossArea = d.walls.reduce((s, w) => s + wallLen(w) * (d.wallHeight || 3.2), 0);
  const openingArea = d.openings.reduce((s, o) => s + o.width * o.height, 0);
  const netWallArea = Math.max(0, wallGrossArea - openingArea);
  const roomSum = d.rooms.reduce((s, r) => s + roomArea(r), 0);
  const floorArea = roomSum > 0 ? roomSum : footprintArea;
  return {
    footprintW: fp.w, footprintH: fp.h, footprintArea, perimeter,
    wallLength, wallGrossArea, openingArea, netWallArea, floorArea,
    roofArea: roofAreaCalc(d, fp),
    wallCount: d.walls.length, roomCount: d.rooms.length, openingCount: d.openings.length,
  };
}

export interface QtoRow {
  key: string;
  description: string;
  unit: string;
  volume: number;
  basis: string;
  ahspCode?: string;
  defaultPrice: number; // Rp bila tidak ada AHSP
}

export function computeQTO(d: DesignProject, a: QtoAssumptions): QtoRow[] {
  const st = computeDesignStats(d, a);
  const P = st.perimeter;
  const galian = P * a.trenchWidth * a.trenchDepth;
  const rows: QtoRow[] = [
    { key: 'persiapan', description: 'Pembersihan lapangan dan pembersihan lokasi', unit: 'm2', volume: round2(st.footprintArea), basis: `Luas tapak ${st.footprintW.toFixed(2)} × ${st.footprintH.toFixed(2)} m`, ahspCode: 'AHSP-01', defaultPrice: 9500 },
    { key: 'galian', description: 'Galian tanah biasa untuk pondasi', unit: 'm3', volume: round2(galian), basis: `Keliling ${P.toFixed(2)} m × lebar ${a.trenchWidth} m × dalam ${a.trenchDepth} m`, ahspCode: 'AHSP-02', defaultPrice: 92500 },
    { key: 'urug-pasir', description: 'Urugan pasir di bawah pondasi', unit: 'm3', volume: round2(P * a.pondWidth * 0.1), basis: `Keliling × lebar pondasi ${a.pondWidth} m × tebal 0,10 m`, ahspCode: 'AHSP-04', defaultPrice: 215000 },
    { key: 'pondasi', description: 'Pondasi batu kali campuran 1 PC : 4 PP', unit: 'm3', volume: round2(P * a.pondWidth * a.pondHeight), basis: `Keliling × ${a.pondWidth} m × ${a.pondHeight} m`, ahspCode: 'AHSP-05', defaultPrice: 680000 },
    { key: 'urug-kembali', description: 'Urugan kembali bekas galian', unit: 'm3', volume: round2(galian * a.backfillFactor), basis: `Faktor ${a.backfillFactor} × volume galian`, ahspCode: 'AHSP-03', defaultPrice: 72000 },
    { key: 'sloof', description: 'Beton sloof mutu fc 19,3 MPa (K-225)', unit: 'm3', volume: round2(P * 0.15 * 0.2), basis: `Keliling × penampang sloof 0,15 × 0,20 m`, ahspCode: 'AHSP-06', defaultPrice: 1150000 },
    { key: 'dinding', description: 'Pasangan dinding bata merah spesi 1:4', unit: 'm2', volume: round2(st.netWallArea), basis: `Dinding kotor ${st.wallGrossArea.toFixed(2)} m² − bukaan ${st.openingArea.toFixed(2)} m²`, ahspCode: 'AHSP-08', defaultPrice: 125000 },
    { key: 'plester', description: 'Plesteran dinding spesi 1:4', unit: 'm2', volume: round2(st.netWallArea * a.plasterFactor), basis: `Dinding bersih × faktor plester ${a.plasterFactor} (dua sisi)`, ahspCode: 'AHSP-09', defaultPrice: 55000 },
    { key: 'lantai', description: 'Pemasangan keramik lantai 40x40 cm', unit: 'm2', volume: round2(st.floorArea), basis: d.rooms.length ? `Jumlah luas ruangan ${st.floorArea.toFixed(2)} m²` : 'Luas tapak bangunan', ahspCode: 'AHSP-10', defaultPrice: 165000 },
    { key: 'cat', description: 'Pengecatan dinding tembok', unit: 'm2', volume: round2(st.netWallArea * a.paintFactor), basis: `Dinding bersih × faktor cat ${a.paintFactor}`, ahspCode: 'AHSP-11', defaultPrice: 45000 },
    { key: 'plafond', description: 'Pekerjaan plafon (gypsum) — harga manual', unit: 'm2', volume: round2(st.floorArea), basis: 'Seluas lantai', defaultPrice: 95000 },
    { key: 'plumbing-pipa', description: 'Instalasi pipa PVC air bersih (plumbing)', unit: 'm', volume: round2(st.wallLength), basis: `Pendekatan: sepanjang dinding ${st.wallLength.toFixed(2)} m`, ahspCode: 'AHSP-12', defaultPrice: 65000 },
    { key: 'electrical-titik', description: 'Instalasi titik listrik lampu/stop kontak (electrical)', unit: 'titik', volume: Math.max(0, d.rooms.length + 2), basis: `1 titik per ruangan (${d.rooms.length}) + 2 titik teras/utilitas`, ahspCode: 'AHSP-15', defaultPrice: 285000 },
    { key: 'taman-rumput', description: 'Penanaman rumput taman halaman (taman & lanskap)', unit: 'm2', volume: round2(Math.max(0, (a.siteWidth || 0) * (a.siteDepth || 0) - st.footprintArea)), basis: `Luas lahan asumsi ${(a.siteWidth || 0).toFixed(1)} × ${(a.siteDepth || 0).toFixed(1)} m − tapak bangunan ${st.footprintArea.toFixed(2)} m²`, ahspCode: 'AHSP-28', defaultPrice: 85000 },
    { key: 'paving-halaman', description: 'Paving halaman (sipil/eksterior)', unit: 'm2', volume: round2(Math.max(0, ((a.siteWidth || 0) * (a.siteDepth || 0) - st.footprintArea) * 0.35)), basis: '35% dari sisa lahan asumsi untuk halaman/paving', ahspCode: 'AHSP-32', defaultPrice: 145000 },
  ];
  if (d.roofType === 'datar') {
    rows.push({ key: 'atap', description: 'Dak beton atap datar — harga manual', unit: 'm2', volume: round2(st.roofArea), basis: `Tapak + overtag ${d.overhang} m (atap datar)`, defaultPrice: 650000 });
  } else if (d.roofType === 'pelana' || d.roofType === 'limas') {
    rows.push({ key: 'atap', description: `Atap ${d.roofType === 'pelana' ? 'pelana' : 'limas'} genteng/kayu — harga manual`, unit: 'm2', volume: round2(st.roofArea), basis: `Luas bidang miring atap (overstek ${d.overhang} m, tinggi nok ${d.roofHeight} m)`, defaultPrice: 215000 });
  }
  return rows;
}

export function round2(n: number): number { return Math.round((n || 0) * 100) / 100; }

/* ---------- Preset ---------- */
function rectWalls(x: number, y: number, w: number, h: number, t = 0.15): DesignWall[] {
  const mk = (x1: number, y1: number, x2: number, y2: number) => ({ id: uid(), x1, y1, x2, y2, thickness: t });
  return [mk(x, y, x + w, y), mk(x + w, y, x + w, y + h), mk(x + w, y + h, x, y + h), mk(x, y + h, x, y)];
}

export function makeHouseDesign(projectId = ''): DesignProject {
  const walls: DesignWall[] = [
    ...rectWalls(0, 0, 9, 7, 0.15),
    { id: uid(), x1: 3.6, y1: 0, x2: 3.6, y2: 3.8, thickness: 0.12 },
    { id: uid(), x1: 6.4, y1: 0, x2: 6.4, y2: 2.6, thickness: 0.12 },
    { id: uid(), x1: 6.4, y1: 2.6, x2: 9, y2: 2.6, thickness: 0.12 },
    { id: uid(), x1: 0, y1: 3.8, x2: 6.4, y2: 3.8, thickness: 0.12 },
    { id: uid(), x1: 6.4, y1: 3.8, x2: 9, y2: 3.8, thickness: 0.12 },
  ];
  const op = (wall: DesignWall, type: DesignOpening['type'], t: number, width: number, height: number, sill: number): DesignOpening =>
    ({ id: uid(), wallId: wall.id, type, t, width, height, sill });
  const openings: DesignOpening[] = [
    op(walls[2], 'pintu', 0.8, 0.9, 2.1, 0),
    op(walls[2], 'jendela', 0.5, 1.5, 1.2, 0.9),
    op(walls[2], 'jendela', 0.14, 1.2, 1.2, 0.9),
    op(walls[0], 'jendela', 0.2, 1.2, 1.2, 0.9),
    op(walls[0], 'jendela', 0.55, 1.2, 1.2, 0.9),
    op(walls[1], 'jendela', 0.19, 0.6, 0.6, 1.5),
    op(walls[4], 'pintu', 0.53, 0.8, 2.1, 0),
    op(walls[7], 'pintu', 0.72, 0.9, 2.1, 0),
  ];
  const rooms: DesignRoom[] = [
    { id: uid(), name: 'Kamar Tidur Utama', x: 0.15, y: 0.15, w: 3.3, h: 3.5, floorType: 'Keramik' },
    { id: uid(), name: 'Kamar Tidur Anak', x: 3.75, y: 0.15, w: 2.5, h: 3.5, floorType: 'Keramik' },
    { id: uid(), name: 'Kamar Mandi', x: 6.55, y: 0.15, w: 2.3, h: 2.35, floorType: 'Keramik' },
    { id: uid(), name: 'Dapur', x: 6.55, y: 2.75, w: 2.3, h: 0.95, floorType: 'Keramik' },
    { id: uid(), name: 'Ruang Keluarga', x: 0.15, y: 3.95, w: 6.1, h: 2.9, floorType: 'Granit' },
    { id: uid(), name: 'Ruang Makan', x: 6.55, y: 3.95, w: 2.3, h: 2.9, floorType: 'Tegel' },
  ];
  return {
    id: uid(), projectId, name: 'Rumah Tinggal Tipe 45 — Contoh Desain',
    wallHeight: 3.2, roofType: 'pelana', roofHeight: 1.8, overhang: 0.8,
    walls, rooms, openings, createdAt: new Date().toISOString(),
  };
}

export function makeKosDesign(projectId = ''): DesignProject {
  const walls = rectWalls(0, 0, 10, 4.5, 0.15);
  walls.push({ id: uid(), x1: 3.33, y1: 0, x2: 3.33, y2: 4.5, thickness: 0.12 });
  walls.push({ id: uid(), x1: 6.66, y1: 0, x2: 6.66, y2: 4.5, thickness: 0.12 });
  const op = (wall: DesignWall, type: DesignOpening['type'], t: number, width: number, height: number, sill: number): DesignOpening =>
    ({ id: uid(), wallId: wall.id, type, t, width, height, sill });
  const openings: DesignOpening[] = [
    op(walls[2], 'pintu', 0.83, 0.8, 2.1, 0), op(walls[2], 'pintu', 0.5, 0.8, 2.1, 0), op(walls[2], 'pintu', 0.17, 0.8, 2.1, 0),
    op(walls[0], 'jendela', 0.17, 1.2, 1.2, 0.9), op(walls[0], 'jendela', 0.5, 1.2, 1.2, 0.9), op(walls[0], 'jendela', 0.83, 1.2, 1.2, 0.9),
  ];
  const rooms: DesignRoom[] = [
    { id: uid(), name: 'Kamar 1', x: 0.15, y: 0.15, w: 3.0, h: 4.2, floorType: 'Keramik' },
    { id: uid(), name: 'Kamar 2', x: 3.48, y: 0.15, w: 3.0, h: 4.2, floorType: 'Keramik' },
    { id: uid(), name: 'Kamar 3', x: 6.81, y: 0.15, w: 3.0, h: 4.2, floorType: 'Keramik' },
  ];
  return {
    id: uid(), projectId, name: 'Kos 3 Kamar — Template',
    wallHeight: 3.0, roofType: 'datar', roofHeight: 0, overhang: 0.5,
    walls, rooms, openings, createdAt: new Date().toISOString(),
  };
}

export function makeEmptyDesign(projectId = ''): DesignProject {
  return {
    id: uid(), projectId, name: 'Desain Baru',
    wallHeight: 3.2, roofType: 'pelana', roofHeight: 1.8, overhang: 0.8,
    walls: [], rooms: [], openings: [], createdAt: new Date().toISOString(),
  };
}

export function seedDesigns(projectId = ''): DesignProject[] {
  return [makeHouseDesign(projectId)];
}

export const FLOOR_COLORS: Record<string, string> = {
  Keramik: '#dbeafe', Granit: '#e7e5e4', Kayu: '#fde68a', Tegel: '#ccfbf1', Marmer: '#f1f5f9', Tanah: '#fef3c7',
};
export const FLOOR_TYPES = ['Keramik', 'Granit', 'Kayu', 'Tegel', 'Marmer', 'Tanah'];

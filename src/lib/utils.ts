import type { AhspTemplate, PriceItem, RabItem, RabRecap, RabSection } from './types';

export function uid(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) return crypto.randomUUID();
  return `id-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

const idr = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 0 });
const idr2 = new Intl.NumberFormat('id-ID', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function fmtIDR(n: number): string {
  return `Rp ${idr.format(Math.round(n || 0))}`;
}
export function fmtNum(n: number): string {
  return idr2.format(n || 0);
}
export function fmtInt(n: number): string {
  return idr.format(n || 0);
}

export function parseNum(v: string | number | null | undefined): number {
  if (typeof v === 'number') return Number.isFinite(v) ? v : 0;
  if (v == null) return 0;
  const s = String(v).replace(/[^0-9,.\-]/g, '');
  if (!s) return 0;
  // Format Indonesia: 1.250.000,00  -> titik ribuan, koma desimal
  let t = s;
  if (/,\d{1,2}$/.test(t) && !/\.\d{3}/.test(t.slice(t.lastIndexOf(',')))) {
    t = t.replace(',', '.');
  } else if (t.includes(',') && t.includes('.')) {
    t = t.replace(/\./g, '').replace(',', '.');
  } else if (/^\d{1,3}(\.\d{3})+$/.test(t)) {
    t = t.replace(/\./g, '');
  } else if (t.includes(',')) {
    t = t.replace(',', '.');
  }
  const n = Number(t);
  return Number.isFinite(n) ? n : 0;
}

/* ---------- Terbilang (Bahasa Indonesia) ---------- */
const SATUAN = ['', 'Satu', 'Dua', 'Tiga', 'Empat', 'Lima', 'Enam', 'Tujuh', 'Delapan', 'Sembilan', 'Sepuluh', 'Sebelas'];

function terbilang300(n: number): string {
  n = Math.floor(n);
  if (n < 12) return SATUAN[n];
  if (n < 20) return `${SATUAN[n - 10]} Belas`;
  if (n < 100) {
    const puluh = Math.floor(n / 10);
    const sisa = n % 10;
    return `${SATUAN[puluh]} Puluh${sisa ? ' ' + SATUAN[sisa] : ''}`;
  }
  if (n < 200) {
    const sisa = n - 100;
    return `Seratus${sisa ? ' ' + terbilang300(sisa) : ''}`;
  }
  const ratus = Math.floor(n / 100);
  const sisa = n % 100;
  return `${SATUAN[ratus]} Ratus${sisa ? ' ' + terbilang300(sisa) : ''}`;
}

export function terbilang(n: number): string {
  n = Math.floor(Math.abs(n));
  if (n === 0) return 'Nol';
  const levels = ['', 'Ribu', 'Juta', 'Miliar', 'Triliun'];
  const groups: number[] = [];
  let x = n;
  while (x > 0) {
    groups.push(x % 1000);
    x = Math.floor(x / 1000);
  }
  const parts: string[] = [];
  for (let i = groups.length - 1; i >= 0; i--) {
    const g = groups[i];
    if (g === 0) continue;
    let words: string;
    if (i === 1 && g === 1) words = 'Seribu';
    else words = `${terbilang300(g)}${levels[i] ? ' ' + levels[i] : ''}`;
    parts.push(words);
  }
  return parts.join(' ');
}

export function terbilangRupiah(n: number): string {
  return `${terbilang(n)} Rupiah`;
}

/* ---------- Perhitungan RAB ---------- */
export function itemAmount(it: RabItem): number {
  return (it.volume || 0) * (it.unitPrice || 0);
}

export function computeRecap(
  project: { ppnRate: number; serviceRate: number; contingencyRate: number },
  sections: RabSection[],
  items: RabItem[],
): RabRecap {
  const projectItems = items.filter((i) => i.projectId === (project as any).id || true);
  void projectItems;
  const bySection = sections
    .slice()
    .sort((a, b) => a.order - b.order)
    .map((section) => {
      const its = items
        .filter((i) => i.sectionId === section.id)
        .sort((a, b) => a.order - b.order);
      return { section, items: its, subtotal: its.reduce((s, i) => s + itemAmount(i), 0) };
    });
  const subtotal = bySection.reduce((s, g) => s + g.subtotal, 0);
  const service = (subtotal * (project.serviceRate || 0)) / 100;
  const contingency = (subtotal * (project.contingencyRate || 0)) / 100;
  const ppnBase = subtotal + service + contingency;
  const ppn = (ppnBase * (project.ppnRate || 0)) / 100;
  return { subtotal, service, contingency, ppnBase, ppn, total: ppnBase + ppn, bySection };
}

export function projectTotalFor(
  projectId: string,
  project: { ppnRate: number; serviceRate: number; contingencyRate: number },
  sections: RabSection[],
  items: RabItem[],
): number {
  const secs = sections.filter((s) => s.projectId === projectId);
  const its = items.filter((i) => i.projectId === projectId);
  return computeRecap({ ...project, id: projectId } as any, secs, its).total;
}

/* ---------- AHSP ---------- */
export function componentPrice(c: AhspTemplate['components'][number], prices: PriceItem[]): number {
  if (c.priceId) {
    const p = prices.find((x) => x.id === c.priceId);
    if (p) return p.price;
  }
  return c.snapshotPrice || 0;
}

export function ahspUnitPrice(tpl: AhspTemplate, prices: PriceItem[]): {
  total: number;
  bahan: number;
  upah: number;
  alat: number;
  rows: { c: AhspTemplate['components'][number]; price: number; amount: number }[];
} {
  let bahan = 0, upah = 0, alat = 0;
  const rows = tpl.components.map((c) => {
    const price = componentPrice(c, prices);
    const amount = c.coefficient * price;
    if (c.type === 'Bahan') bahan += amount;
    else if (c.type === 'Upah') upah += amount;
    else alat += amount;
    return { c, price, amount };
  });
  return { total: bahan + upah + alat, bahan, upah, alat, rows };
}

export function ahspBreakdownText(tpl: AhspTemplate, prices: PriceItem[], volume: number): string {
  const calc = ahspUnitPrice(tpl, prices);
  const lines = calc.rows
    .map((r) => `- [${r.c.type}] ${r.c.name}: ${r.c.coefficient} ${r.c.unit} x ${fmtIDR(r.price)} = ${fmtIDR(r.amount)}`)
    .join('\n');
  return `AHSP ${tpl.code} — ${tpl.name} (${tpl.unit})\nBahan: ${fmtIDR(calc.bahan)} | Upah: ${fmtIDR(calc.upah)} | Alat: ${fmtIDR(calc.alat)}\nHarga satuan pekerjaan: ${fmtIDR(calc.total)}\nVolume dalam RAB: ${volume} ${tpl.unit} -> ${fmtIDR(calc.total * volume)}\nKomponen:\n${lines}`;
}

export function downloadText(filename: string, text: string, mime = 'text/plain;charset=utf-8') {
  const blob = new Blob([text], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function slug(s: string): string {
  return s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'rab';
}

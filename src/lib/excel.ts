import * as XLSX from 'xlsx';
import type { Project, RabSection, RabItem, PriceItem } from './types';
import { computeRecap, fmtIDR, itemAmount, slug, terbilangRupiah } from './utils';

export function exportRabToExcel(project: Project, sections: RabSection[], items: RabItem[]) {
  const recap = computeRecap(project, sections, items.filter((i) => i.projectId === project.id));
  const wb = XLSX.utils.book_new();

  const head = [
    ['RENCANA ANGGARAN BIAYA (RAB)'],
    ['AUTOGEN-RAB'],
    [],
    ['Nama Proyek', project.name],
    ['Kode', project.code],
    ['Lokasi', project.location],
    ['Pemilik / Pengguna Anggaran', project.clientName],
    ['Sumber Dana', project.fundingSource],
    ['Tahun Anggaran', project.fiscalYear],
    [],
  ];

  const rows: any[][] = [...head, ['No', 'Uraian Pekerjaan', 'Sat.', 'Volume', 'Harga Satuan (Rp)', 'Jumlah (Rp)', 'Sumber']];
  let no = 0;
  recap.bySection.forEach((g) => {
    rows.push([g.section.name, '', '', '', '', g.subtotal, '']);
    g.items.forEach((it) => {
      no += 1;
      rows.push([no, it.description, it.unit, it.volume, Math.round(it.unitPrice), Math.round(itemAmount(it)), it.sourceType]);
    });
  });
  rows.push([]);
  rows.push(['Subtotal', '', '', '', '', Math.round(recap.subtotal)]);
  if (project.serviceRate) rows.push([`Jasa / keuntungan (${project.serviceRate}%)`, '', '', '', '', Math.round(recap.service)]);
  if (project.contingencyRate) rows.push([`Cadangan (${project.contingencyRate}%)`, '', '', '', '', Math.round(recap.contingency)]);
  rows.push([`Dasar PPN`, '', '', '', '', Math.round(recap.ppnBase)]);
  rows.push([`PPN ${project.ppnRate}%`, '', '', '', '', Math.round(recap.ppn)]);
  rows.push(['TOTAL RAB', '', '', '', '', Math.round(recap.total)]);
  rows.push([]);
  rows.push(['Terbilang', terbilangRupiah(recap.total)]);

  const ws = XLSX.utils.aoa_to_sheet(rows);
  ws['!cols'] = [{ wch: 8 }, { wch: 58 }, { wch: 10 }, { wch: 14 }, { wch: 20 }, { wch: 22 }, { wch: 16 }];
  XLSX.utils.book_append_sheet(wb, ws, 'RAB');

  const rekap = [
    ['REKAP RAB'],
    [project.name],
    [],
    ['Uraian', 'Jumlah (Rp)', 'Bobot (%)'],
    ...recap.bySection.map((g) => [g.section.name, Math.round(g.subtotal), recap.subtotal ? Number(((g.subtotal / recap.subtotal) * 100).toFixed(2)) : 0]),
    ['Subtotal', Math.round(recap.subtotal)],
    [`PPN ${project.ppnRate}%`, Math.round(recap.ppn)],
    ['TOTAL', Math.round(recap.total)],
    [],
    ['Terbilang', terbilangRupiah(recap.total)],
  ];
  const ws2 = XLSX.utils.aoa_to_sheet(rekap);
  ws2['!cols'] = [{ wch: 45 }, { wch: 22 }, { wch: 14 }];
  XLSX.utils.book_append_sheet(wb, ws2, 'Rekap');

  XLSX.writeFile(wb, `${slug(project.name)}-rab.xlsx`);
}

export function exportRabToCsv(project: Project, sections: RabSection[], items: RabItem[]) {
  const recap = computeRecap(project, sections, items.filter((i) => i.projectId === project.id));
  const lines: string[] = [];
  const q = (v: any) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  lines.push(`RENCANA ANGGARAN BIAYA — ${project.name}`);
  lines.push(`Lokasi: ${project.location} | Tahun: ${project.fiscalYear}`);
  lines.push(['No', 'Uraian', 'Satuan', 'Volume', 'Harga Satuan', 'Jumlah', 'Sumber'].join(';'));
  let no = 0;
  recap.bySection.forEach((g) => {
    lines.push([ '', q(g.section.name), '', '', '', Math.round(g.subtotal), ''].join(';'));
    g.items.forEach((it) => {
      no += 1;
      lines.push([no, q(it.description), it.unit, String(it.volume).replace('.', ','), Math.round(it.unitPrice), Math.round(itemAmount(it)), it.sourceType].join(';'));
    });
  });
  lines.push(`Subtotal;;;;;${Math.round(recap.subtotal)};`);
  lines.push(`PPN ${project.ppnRate}%;;;;;${Math.round(recap.ppn)};`);
  lines.push(`TOTAL;;;;;${Math.round(recap.total)};`);
  lines.push(`Terbilang;${q(terbilangRupiah(recap.total))}`);
  const blob = new Blob(['\ufeff' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${slug(project.name)}-rab.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export function exportPriceLibrary(prices: PriceItem[]) {
  const wb = XLSX.utils.book_new();
  const rows = [
    ['Kode', 'Nama', 'Satuan', 'Kategori', 'Harga', 'Wilayah', 'Sumber'],
    ...prices.map((p) => [p.code, p.name, p.unit, p.category, p.price, p.region, p.source]),
  ];
  const ws = XLSX.utils.aoa_to_sheet(rows);
  ws['!cols'] = [{ wch: 16 }, { wch: 42 }, { wch: 10 }, { wch: 12 }, { wch: 16 }, { wch: 20 }, { wch: 30 }];
  XLSX.utils.book_append_sheet(wb, ws, 'Pustaka Harga');
  XLSX.writeFile(wb, 'autogen-rab-pustaka-harga.xlsx');
}

export function downloadBoqTemplate() {
  const wb = XLSX.utils.book_new();
  const rows = [
    ['Kode', 'Divisi / Kelompok', 'Uraian Pekerjaan', 'Satuan', 'Volume', 'Harga Satuan'],
    ['1.1', 'Pekerjaan Persiapan', 'Pembersihan lapangan', 'm2', 100, 8500],
    ['2.1', 'Pekerjaan Pondasi', 'Galian tanah biasa', 'm3', 25, 92500],
    ['2.2', 'Pekerjaan Pondasi', 'Pondasi batu kali 1 PC : 4 PP', 'm3', 10, 680000],
    ['', 'Catatan: baris contoh — hapus/ganti dengan BoQ proyek Anda.', '', '', '', ''],
    ['', `Kolom yang dikenali otomatis: Uraian/Pekerjaan, Satuan/Sat, Volume/Qty, Harga Satuan/Harga, Divisi/Kelompok, Kode/No.`, '', '', '', ''],
  ];
  const ws = XLSX.utils.aoa_to_sheet(rows);
  ws['!cols'] = [{ wch: 10 }, { wch: 28 }, { wch: 48 }, { wch: 10 }, { wch: 14 }, { wch: 18 }];
  XLSX.utils.book_append_sheet(wb, ws, 'Template BoQ');
  XLSX.writeFile(wb, 'template-boq-autogen-rab.xlsx');
}

export interface ParsedTable {
  headers: string[];
  rows: Record<string, any>[];
  sheetName: string;
}

export async function parseSpreadsheet(file: File): Promise<ParsedTable> {
  const buf = await file.arrayBuffer();
  const wb = XLSX.read(buf, { type: 'array' });
  const sheetName = wb.SheetNames[0] || '';
  const ws = wb.Sheets[sheetName];
  const rows: any[][] = XLSX.utils.sheet_to_json(ws, { header: 1, defval: '' }) as any[][];
  // Cari baris header: baris dengan kata kunci uraian/pekerjaan/nama/harga/volume
  let headerIdx = 0;
  const keywords = ['uraian', 'pekerjaan', 'nama', 'harga', 'volume', 'qty', 'satuan'];
  for (let i = 0; i < Math.min(rows.length, 12); i++) {
    const joined = (rows[i] || []).join(' ').toLowerCase();
    if (keywords.filter((k) => joined.includes(k)).length >= 2) { headerIdx = i; break; }
  }
  const headers = (rows[headerIdx] || []).map((h: any, i: number) => String(h || `Kolom ${i + 1}`).trim());
  const out = rows.slice(headerIdx + 1)
    .filter((r) => r && r.some((c: any) => String(c).trim() !== ''))
    .map((r) => {
      const obj: Record<string, any> = {};
      headers.forEach((h, i) => { obj[h] = r[i] ?? ''; });
      return obj;
    });
  return { headers, rows: out, sheetName };
}

export function guessColumn(headers: string[], candidates: string[]): string | null {
  const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, ' ');
  for (const cand of candidates) {
    const hit = headers.find((h) => norm(h).includes(norm(cand)));
    if (hit) return hit;
  }
  return null;
}

export { fmtIDR };

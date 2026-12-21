import { createClient, type SupabaseClient } from '@supabase/supabase-js';
import type { AppState } from './types';

// Publishable key bersifat publik untuk browser; keamanan diatur RLS di Supabase.
// Nilai default = project AUTOGEN-RAB (aijsrcgibjevyczcuhea). Bisa dioverride lewat .env.
const url = (import.meta as any).env?.VITE_SUPABASE_URL || 'https://aijsrcgibjevyczcuhea.supabase.co';
const key =
  (import.meta as any).env?.VITE_SUPABASE_ANON_KEY ||
  'sb_publishable_V8hcgs--Mialf7wXhSkyfA_0ZXHf085';

export const SUPABASE_URL = url;
export const SUPABASE_PROJECT_REF = 'aijsrcgibjevyczcuhea';
export const supabase: SupabaseClient | null = url && key ? createClient(url, key) : null;

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export const isUuid = (s: string) => UUID_RE.test(s);

/** Tes koneksi: hitung baris price_library di Supabase. */
export async function testSupabaseConnection(): Promise<{ ok: boolean; message: string; priceCount?: number }> {
  if (!supabase) return { ok: false, message: 'URL/key Supabase tidak terisi.' };
  try {
    const { count, error } = await supabase
      .from('price_library')
      .select('*', { count: 'exact', head: true });
    if (error) return { ok: false, message: error.message };
    return { ok: true, message: `Terhubung ke Supabase (${SUPABASE_PROJECT_REF}).`, priceCount: count ?? undefined };
  } catch (e: any) {
    return { ok: false, message: e?.message || 'Gagal terhubung.' };
  }
}

/**
 * Sinkronkan state lokal ke Supabase (upsert best-effort).
 * - projects/sections/items memakai id UUID lokal apa adanya.
 * - price_library di-upsert berdasarkan `code` agar seed tidak duplikat.
 * - AHSP templates/components di-upsert; komponen tanpa priceId -> snapshot.
 * Mengembalikan ringkasan jumlah baris yang tertulis + error pertama bila ada.
 */
export async function syncToSupabase(state: AppState): Promise<{ ok: boolean; message: string; synced: number }> {
  if (!supabase) return { ok: false, message: 'Supabase tidak terkonfigurasi.', synced: 0 };
  let synced = 0;
  const errors: string[] = [];

  // 1) Pustaka harga — upsert by code
  if (state.prices.length) {
    const rows = state.prices.map((p) => ({
      code: p.code || null,
      name: p.name,
      unit: p.unit,
      category: p.category,
      price: p.price,
      region: p.region,
      source: p.source,
    }));
    const { error, count } = await supabase.from('price_library').upsert(rows, { onConflict: 'code', count: 'exact' });
    if (error) errors.push(`pustaka: ${error.message}`);
    else synced += count ?? rows.length;
    // Petakan code -> id database untuk referensi komponen AHSP
    const { data } = await supabase.from('price_library').select('id,code');
    var priceIdByCode = new Map<string, string>((data || []).map((d: any) => [d.code, d.id] as [string, string]));
  } else {
    var priceIdByCode = new Map<string, string>();
  }

  // 2) Proyek
  const projRows = state.projects.filter((p) => isUuid(p.id)).map((p) => ({
    id: p.id,
    code: p.code,
    name: p.name,
    location: p.location,
    client_name: p.clientName,
    funding_source: p.fundingSource,
    fiscal_year: p.fiscalYear,
    status: p.status,
    target_segment: p.targetSegment,
    ppn_rate: p.ppnRate,
    service_rate: p.serviceRate,
    contingency_rate: p.contingencyRate,
    maker_name: p.makerName,
    checker_name: p.checkerName,
    approver_name: p.approverName,
    description: p.description,
  }));
  if (projRows.length) {
    const { error, count } = await supabase.from('projects').upsert(projRows, { count: 'exact' });
    if (error) errors.push(`proyek: ${error.message}`);
    else synced += count ?? projRows.length;
  }

  // 2b) Desain 2D/3D — projects -> walls/rooms -> openings
  const designRows = (state.designs || []).filter((d) => isUuid(d.id)).map((d) => ({
    id: d.id,
    project_id: d.projectId && isUuid(d.projectId) ? d.projectId : null,
    name: d.name,
    wall_height: d.wallHeight,
    roof_type: d.roofType,
    roof_height: d.roofHeight,
    overhang: d.overhang,
  }));
  const designIds = new Set(designRows.map((d) => d.id));
  if (designRows.length) {
    const { error, count } = await supabase.from('design_projects').upsert(designRows, { count: 'exact' });
    if (error) errors.push(`desain: ${error.message}`);
    else synced += count ?? designRows.length;
  }
  const wallRows = (state.designs || []).filter((d) => designIds.has(d.id)).flatMap((d) =>
    d.walls.filter((w) => isUuid(w.id)).map((w, idx) => ({ id: w.id, design_id: d.id, x1: w.x1, y1: w.y1, x2: w.x2, y2: w.y2, thickness: w.thickness, order_index: idx })));
  if (wallRows.length) {
    const { error, count } = await supabase.from('design_walls').upsert(wallRows, { count: 'exact' });
    if (error) errors.push(`dinding desain: ${error.message}`);
    else synced += count ?? wallRows.length;
  }
  const roomRows = (state.designs || []).filter((d) => designIds.has(d.id)).flatMap((d) =>
    d.rooms.filter((r) => isUuid(r.id)).map((r) => ({ id: r.id, design_id: d.id, name: r.name, x: r.x, y: r.y, w: r.w, h: r.h, floor_type: r.floorType })));
  if (roomRows.length) {
    const { error, count } = await supabase.from('design_rooms').upsert(roomRows, { count: 'exact' });
    if (error) errors.push(`ruangan desain: ${error.message}`);
    else synced += count ?? roomRows.length;
  }
  const openingRows = (state.designs || []).filter((d) => designIds.has(d.id)).flatMap((d) =>
    d.openings.filter((o) => isUuid(o.id)).map((o) => ({ id: o.id, design_id: d.id, wall_id: isUuid(o.wallId) && wallRows.some((w) => w.id === o.wallId) ? o.wallId : null, opening_type: o.type, t: o.t, width: o.width, height: o.height, sill: o.sill })));
  if (openingRows.length) {
    const { error, count } = await supabase.from('design_openings').upsert(openingRows, { count: 'exact' });
    if (error) errors.push(`bukaan desain: ${error.message}`);
    else synced += count ?? openingRows.length;
  }

  // 3) Seksi + item
  const secRows = state.sections.filter((s) => isUuid(s.id) && isUuid(s.projectId)).map((s) => ({
    id: s.id, project_id: s.projectId, name: s.name, order_index: s.order,
  }));
  if (secRows.length) {
    const { error, count } = await supabase.from('rab_sections').upsert(secRows, { count: 'exact' });
    if (error) errors.push(`seksi: ${error.message}`);
    else synced += count ?? secRows.length;
  }
  const priceById = new Map(state.prices.map((p) => [p.id, p]));
  const itemRows = state.items.filter((i) => isUuid(i.id) && isUuid(i.projectId)).map((i) => ({
    id: i.id,
    project_id: i.projectId,
    section_id: isUuid(i.sectionId) ? i.sectionId : null,
    code: i.code,
    description: i.description,
    unit: i.unit,
    volume: i.volume,
    unit_price: i.unitPrice,
    amount: i.volume * i.unitPrice,
    source_type: i.sourceType,
    notes: i.notes,
    order_index: i.order,
  }));
  void priceById;
  if (itemRows.length) {
    const { error, count } = await supabase.from('rab_items').upsert(itemRows, { count: 'exact' });
    if (error) errors.push(`item RAB: ${error.message}`);
    else synced += count ?? itemRows.length;
  }

  // 4) AHSP templates + components (komponen lama per template dihapus lalu ditulis ulang agar tidak duplikat)
  const tplRows = state.ahspTemplates.filter((t) => t.code).map((t) => ({
    code: t.code, name: t.name, unit: t.unit, division: t.division, description: t.description,
  }));
  if (tplRows.length) {
    const { error } = await supabase.from('ahsp_templates').upsert(tplRows, { onConflict: 'code' });
    if (error) {
      errors.push(`AHSP: ${error.message}`);
    } else {
      synced += tplRows.length;
      const { data: tplData } = await supabase.from('ahsp_templates').select('id,code');
      const tplIdByCode = new Map<string, string>((tplData || []).map((d: any) => [d.code, d.id] as [string, string]));
      const priceCodeById = new Map(state.prices.map((p) => [p.id, p.code] as [string, string]));
      for (const t of state.ahspTemplates) {
        const dbTplId = tplIdByCode.get(t.code);
        if (!dbTplId) continue;
        await supabase.from('ahsp_components').delete().eq('ahsp_template_id', dbTplId);
        const compRows = t.components.map((c, idx) => {
          const code = c.priceId ? priceCodeById.get(c.priceId) : undefined;
          const dbPriceId = code ? priceIdByCode.get(code) : undefined;
          const priceItem = c.priceId ? state.prices.find((p) => p.id === c.priceId) : undefined;
          return {
            ahsp_template_id: dbTplId,
            component_type: c.type,
            name: c.name,
            unit: c.unit,
            coefficient: c.coefficient,
            price_library_id: dbPriceId && isUuid(dbPriceId) ? dbPriceId : null,
            unit_price_snapshot: priceItem?.price ?? c.snapshotPrice ?? 0,
            order_index: idx,
          };
        });
        if (compRows.length) {
          const { error: cErr, count } = await supabase.from('ahsp_components').insert(compRows, { count: 'exact' });
          if (cErr) errors.push(`komponen ${t.code}: ${cErr.message}`);
          else synced += count ?? compRows.length;
        }
      }
    }
  }

  if (errors.length) {
    return { ok: false, synced, message: `Sebagian gagal: ${errors.join(' | ')}` };
  }
  return { ok: true, synced, message: `Sinkronisasi selesai — ${synced} baris tertulis ke Supabase.` };
}

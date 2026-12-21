import { useEffect, useMemo, useState } from 'react';
import { PenTool, Box, Calculator, Plus, Trash2, Copy, Home, Building2, Sparkles, ArrowRight } from 'lucide-react';
import type { AppState, DesignProject, DesignSelection, RabItem, RoofType } from '../lib/types';
import {
  computeQTO, computeDesignStats, DEFAULT_ASSUMPTIONS, makeHouseDesign, makeKosDesign, makeEmptyDesign,
  roomArea, wallLen, FLOOR_TYPES, type QtoAssumptions,
} from '../lib/designMath';
import { ahspUnitPrice, fmtIDR, fmtNum, parseNum, uid } from '../lib/utils';
import Design2D from './Design2D';
import Design3D from './Design3D';

type ViewMode = 'split' | '2d' | '3d';

export default function DesignView(props: {
  state: AppState;
  designs: DesignProject[];
  onUpsertDesign: (d: DesignProject) => void;
  onDeleteDesign: (id: string) => void;
  onAddToRab: (projectId: string, sectionName: string, items: Array<Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'>>) => number;
  onOpenProject: (projectId: string) => void;
  preferredProjectId?: string;
  focusDesignId?: string;
  showToast: (m: string, e?: boolean) => void;
}) {
  const { state, designs } = props;
  const [activeId, setActiveId] = useState(designs[0]?.id || '');
  const [mode, setMode] = useState<ViewMode>('split');
  const [selection, setSelection] = useState<DesignSelection>(null);
  const [assumptions, setAssumptions] = useState<QtoAssumptions>(DEFAULT_ASSUMPTIONS);
  const [targetProjectId, setTargetProjectId] = useState('');
  const [sectionName, setSectionName] = useState('');
  const [included, setIncluded] = useState<Record<string, boolean>>({});
  const [priceOverrides, setPriceOverrides] = useState<Record<string, number>>({});
  const [volumeOverrides, setVolumeOverrides] = useState<Record<string, number>>({});

  const design = designs.find((d) => d.id === activeId) || designs[0];

  useEffect(() => {
    if (!design) return;
    setSelection(null);
    setIncluded({});
    setPriceOverrides({});
    setVolumeOverrides({});
    setSectionName(`Pekerjaan Desain — ${design.name}`);
    setTargetProjectId(design.projectId || props.preferredProjectId || state.projects[0]?.id || '');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [design?.id]);

  useEffect(() => {
    if (props.focusDesignId && designs.some((d) => d.id === props.focusDesignId)) setActiveId(props.focusDesignId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [props.focusDesignId]);

  const stats = useMemo(() => (design ? computeDesignStats(design, assumptions) : null), [design, assumptions]);
  const qtoRows = useMemo(() => (design ? computeQTO(design, assumptions) : []), [design, assumptions]);

  if (!design || !stats) {
    return (
      <div className="card center" style={{ padding: 36 }}>
        <PenTool size={36} style={{ color: '#94a3b8' }} />
        <h3 className="mt12">Belum ada desain</h3>
        <p className="muted">Muat template atau mulai dari denah kosong, lalu gambar denahnya.</p>
        <div className="rowflex center mt12" style={{ justifyContent: 'center' }}>
          <button className="btn btn-primary" onClick={() => { const d = makeHouseDesign(props.preferredProjectId || state.projects[0]?.id || ''); props.onUpsertDesign(d); setActiveId(d.id); }}><Home size={16} /> Template Rumah Tipe 45</button>
          <button className="btn" onClick={() => { const d = makeKosDesign(props.preferredProjectId || state.projects[0]?.id || ''); props.onUpsertDesign(d); setActiveId(d.id); }}><Building2 size={16} /> Template Kos 3 Kamar</button>
          <button className="btn" onClick={() => { const d = makeEmptyDesign(props.preferredProjectId || state.projects[0]?.id || ''); props.onUpsertDesign(d); setActiveId(d.id); }}><Plus size={16} /> Desain Kosong</button>
        </div>
      </div>
    );
  }

  const update = (patch: Partial<DesignProject>) => props.onUpsertDesign({ ...design, ...patch });

  function createFrom(kind: 'house' | 'kos' | 'empty') {
    const pid = targetProjectId || design.projectId || props.preferredProjectId || state.projects[0]?.id || '';
    const d = kind === 'house' ? makeHouseDesign(pid) : kind === 'kos' ? makeKosDesign(pid) : makeEmptyDesign(pid);
    props.onUpsertDesign(d);
    setActiveId(d.id);
    props.showToast(`Desain “${d.name}” dibuat. Gambar atau ubah denahnya di bawah.`);
  }

  function ahspPrice(code?: string): number {
    if (!code) return 0;
    const t = state.ahspTemplates.find((x) => x.code === code);
    return t ? ahspUnitPrice(t, state.prices).total : 0;
  }
  const effPrice = (key: string, code: string | undefined, def: number) => priceOverrides[key] ?? (code ? ahspPrice(code) : def);
  const effVolume = (key: string, vol: number) => volumeOverrides[key] ?? vol;

  const includedRows = qtoRows.filter((r) => included[r.key] !== false);
  const qtoTotal = includedRows.reduce((s, r) => s + effVolume(r.key, r.volume) * effPrice(r.key, r.ahspCode, r.defaultPrice), 0);

  // Kebutuhan material dari komponen AHSP item-item QTO terpilih
  const materials = useMemo(() => {
    const map = new Map<string, { name: string; unit: string; type: string; qty: number }>();
    includedRows.forEach((r) => {
      if (!r.ahspCode) return;
      const tpl = state.ahspTemplates.find((x) => x.code === r.ahspCode);
      if (!tpl) return;
      const vol = effVolume(r.key, r.volume);
      tpl.components.forEach((c) => {
        const k = `${c.type}|${c.name}|${c.unit}`;
        const prev = map.get(k);
        map.set(k, { name: c.name, unit: c.unit, type: c.type, qty: (prev?.qty || 0) + c.coefficient * vol });
      });
    });
    return [...map.values()].sort((a, b) => b.qty - a.qty);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [includedRows, state.ahspTemplates, state.prices, volumeOverrides]);

  function addToRab() {
    if (!targetProjectId) { props.showToast('Pilih proyek tujuan RAB dulu.', true); return; }
    if (!includedRows.length) { props.showToast('Centang minimal satu pekerjaan QTO.', true); return; }
    const items: Array<Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'>> = includedRows.map((r) => {
      const vol = effVolume(r.key, r.volume);
      const price = effPrice(r.key, r.ahspCode, r.defaultPrice);
      return {
        code: '',
        description: r.description,
        unit: r.unit,
        volume: vol,
        unitPrice: Math.round(price * 100) / 100,
        sourceType: 'Desain 2D/3D' as RabItem['sourceType'],
        ahspCode: r.ahspCode,
        notes: `Dari QTO desain “${design!.name}”. Dasar: ${r.basis}`,
      };
    });
    const n = props.onAddToRab(targetProjectId, sectionName.trim() || `Pekerjaan Desain — ${design.name}`, items);
    if (targetProjectId && targetProjectId !== design.projectId) update({ projectId: targetProjectId });
    props.showToast(`${n} pekerjaan dari desain 2D/3D dimasukkan ke RAB (${fmtIDR(qtoTotal)}). Klik “Buka Proyek & RAB” untuk melanjutkan hitungannya.`);
  }

  const selWall = selection?.kind === 'wall' ? design.walls.find((w) => w.id === selection.id) : undefined;
  const selRoom = selection?.kind === 'room' ? design.rooms.find((r) => r.id === selection.id) : undefined;
  const selOpening = selection?.kind === 'opening' ? design.openings.find((o) => o.id === selection.id) : undefined;
  const selOpeningWall = selOpening ? design.walls.find((w) => w.id === selOpening.wallId) : undefined;

  const aNum = (label: string, keyName: keyof QtoAssumptions, step = '0.05') => (
    <div key={keyName}>
      <label>{label}</label>
      <input type="number" step={step} value={assumptions[keyName]}
        onChange={(e) => setAssumptions({ ...assumptions, [keyName]: parseNum(e.target.value) })} />
    </div>
  );

  return (
    <>
      <div className="rowflex spread mb16">
        <div>
          <h2 style={{ fontSize: 24 }}>Desain 2D &amp; 3D</h2>
          <p className="muted" style={{ margin: '5px 0 0' }}>Gambar denah 2D → model 3D terbentuk otomatis → volume pekerjaan dihitung (QTO) → masuk ke RAB proyek.</p>
        </div>
        <div className="seg-control">
          {(['split', '2d', '3d'] as ViewMode[]).map((m) => (
            <button key={m} className={mode === m ? 'active' : ''} onClick={() => setMode(m)}>
              {m === 'split' ? '2D + 3D' : m === '2d' ? '2D saja' : '3D saja'}
            </button>
          ))}
        </div>
      </div>

      <div className="rowflex spread mb16" style={{ alignItems: 'flex-start' }}>
        <div className="design-pills">
          {designs.map((d) => (
            <button key={d.id} className={`design-pill ${d.id === design.id ? 'active' : ''}`} onClick={() => setActiveId(d.id)}>{d.name}</button>
          ))}
        </div>
        <div className="rowflex">
          <button className="btn btn-sm" onClick={() => createFrom('house')}><Home size={15} /> Rumah 45</button>
          <button className="btn btn-sm" onClick={() => createFrom('kos')}><Building2 size={15} /> Kos 3 Kmr</button>
          <button className="btn btn-sm" onClick={() => createFrom('empty')}><Plus size={15} /> Kosong</button>
          <button className="btn btn-red btn-sm" onClick={() => { if (confirm(`Hapus desain “${design.name}”?`)) { const rest = designs.find((d) => d.id !== design.id); props.onDeleteDesign(design.id); if (rest) setActiveId(rest.id); } }}>
            <Trash2 size={15} /> Hapus Desain
          </button>
        </div>
      </div>

      <div className="card mb16">
        <div className="form-grid cols4">
          <div><label>Nama desain</label><input value={design.name} onChange={(e) => update({ name: e.target.value })} /></div>
          <div><label>Proyek RAB terhubung</label>
            <select value={design.projectId} onChange={(e) => { update({ projectId: e.target.value }); setTargetProjectId(e.target.value); }}>
              <option value="">— tidak terhubung —</option>
              {state.projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
          <div><label>Tinggi dinding (m)</label><input type="number" step="0.1" value={design.wallHeight} onChange={(e) => update({ wallHeight: parseNum(e.target.value) || 3.2 })} /></div>
          <div><label>Jenis atap</label>
            <select value={design.roofType} onChange={(e) => update({ roofType: e.target.value as RoofType })}>
              <option value="none">Tanpa atap</option>
              <option value="datar">Datar (dak beton)</option>
              <option value="pelana">Pelana (gable)</option>
              <option value="limas">Limas (piramida)</option>
            </select>
          </div>
          <div><label>Tinggi nok atap (m)</label><input type="number" step="0.1" disabled={design.roofType === 'none' || design.roofType === 'datar'} value={design.roofHeight} onChange={(e) => update({ roofHeight: parseNum(e.target.value) })} /></div>
          <div><label>Overstek / overhang atap (m)</label><input type="number" step="0.1" value={design.overhang} onChange={(e) => update({ overhang: parseNum(e.target.value) })} /></div>
        </div>
        <div className="rowflex mt12">
          <span className="pill blue">Terhubung ke: {state.projects.find((p) => p.id === design.projectId)?.name || '— belum terhubung —'}</span>
          {design.projectId && <button className="btn btn-navy btn-sm" onClick={() => props.onOpenProject(design.projectId)}><ArrowRight size={15} /> Buka Proyek &amp; RAB</button>}
          {!design.projectId && props.preferredProjectId && <button className="btn btn-sm" onClick={() => { update({ projectId: props.preferredProjectId as string }); setTargetProjectId(props.preferredProjectId as string); }}>Hubungkan ke proyek aktif</button>}
          <span className="muted small">Desain terhubung tampil di panel \u201cDesain Terkait\u201d pada proyeknya.</span>
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: mode === 'split' ? 'repeat(auto-fit,minmax(360px,1fr))' : '1fr' }}>
        {mode !== '3d' && (
          <div className="card">
            <div className="rowflex spread"><h3><PenTool size={17} style={{ verticalAlign: -3 }} /> Denah 2D</h3><span className="pill gray">{stats.footprintW.toFixed(2)} × {stats.footprintH.toFixed(2)} m</span></div>
            <div className="mt12">
              <Design2D design={design} onChange={props.onUpsertDesign} selection={selection} onSelectionChange={setSelection} />
            </div>
          </div>
        )}
        {mode !== '2d' && (
          <div className="card">
            <div className="rowflex spread"><h3><Box size={17} style={{ verticalAlign: -3 }} /> Model 3D</h3><span className="pill gray">Tapak {fmtNum(stats.footprintArea)} m²</span></div>
            <div className="mt12"><Design3D design={design} key={design.id} /></div>
          </div>
        )}
      </div>

      <div className="grid grid2 mt16">
        {/* Properti pilihan */}
        <div className="card">
          <h3>Properti {selWall ? 'Dinding' : selRoom ? 'Ruangan' : selOpening ? 'Bukaan (pintu/jendela)' : '— Statistik Desain'}</h3>
          {!selWall && !selRoom && !selOpening && (
            <div className="mt12">
              <p className="muted small">Klik dinding, ruangan, atau bukaan pada denah 2D untuk menyunting propertinya di sini. Ringkasan model saat ini:</p>
              <table style={{ marginTop: 8 }}><tbody>
                <tr><td>Lebar × kedalaman tapak</td><td className="right"><b>{stats.footprintW.toFixed(2)} × {stats.footprintH.toFixed(2)} m</b></td></tr>
                <tr><td>Luas tapak / keliling</td><td className="right"><b>{fmtNum(stats.footprintArea)} m² · {fmtNum(stats.perimeter)} m</b></td></tr>
                <tr><td>Dinding ({stats.wallCount}) — panjang total</td><td className="right"><b>{fmtNum(stats.wallLength)} m</b></td></tr>
                <tr><td>Luas dinding kotor / bersih</td><td className="right"><b>{fmtNum(stats.wallGrossArea)} → {fmtNum(stats.netWallArea)} m²</b></td></tr>
                <tr><td>Bukaan ({stats.openingCount}) — luas terpotong</td><td className="right"><b>{fmtNum(stats.openingArea)} m²</b></td></tr>
                <tr><td>Luas lantai ({stats.roomCount} ruangan)</td><td className="right"><b>{fmtNum(stats.floorArea)} m²</b></td></tr>
                <tr><td>Luas bidang atap</td><td className="right"><b>{fmtNum(stats.roofArea)} m²</b></td></tr>
              </tbody></table>
            </div>
          )}

          {selWall && (
            <div className="mt12">
              <div className="form-grid cols2">
                <div><label>Ketebalan dinding</label>
                  <select value={selWall.thickness} onChange={(e) => update({ walls: design.walls.map((w) => w.id === selWall.id ? { ...w, thickness: parseNum(e.target.value) } : w) })}>
                    <option value={0.1}>10 cm (½ bata)</option>
                    <option value={0.12}>12 cm</option>
                    <option value={0.15}>15 cm (1 bata)</option>
                    <option value={0.2}>20 cm</option>
                    <option value={0.3}>30 cm</option>
                  </select>
                </div>
                <div><label>Panjang dinding</label><input value={`${wallLen(selWall).toFixed(2)} m`} readOnly /></div>
                <div><label>Titik A — X (m)</label><input type="number" step="0.05" value={selWall.x1} onChange={(e) => update({ walls: design.walls.map((w) => w.id === selWall.id ? { ...w, x1: parseNum(e.target.value) } : w) })} /></div>
                <div><label>Titik A — Y (m)</label><input type="number" step="0.05" value={selWall.y1} onChange={(e) => update({ walls: design.walls.map((w) => w.id === selWall.id ? { ...w, y1: parseNum(e.target.value) } : w) })} /></div>
                <div><label>Titik B — X (m)</label><input type="number" step="0.05" value={selWall.x2} onChange={(e) => update({ walls: design.walls.map((w) => w.id === selWall.id ? { ...w, x2: parseNum(e.target.value) } : w) })} /></div>
                <div><label>Titik B — Y (m)</label><input type="number" step="0.05" value={selWall.y2} onChange={(e) => update({ walls: design.walls.map((w) => w.id === selWall.id ? { ...w, y2: parseNum(e.target.value) } : w) })} /></div>
              </div>
              <div className="rowflex mt12">
                <button className="btn btn-sm" onClick={() => { const copy = { ...selWall, id: uid(), x1: selWall.x1 + 0.5, y1: selWall.y1 + 0.5, x2: selWall.x2 + 0.5, y2: selWall.y2 + 0.5 }; update({ walls: [...design.walls, copy] }); setSelection({ kind: 'wall', id: copy.id }); }}><Copy size={14} /> Duplikat</button>
                <button className="btn btn-red btn-sm" onClick={() => { update({ walls: design.walls.filter((w) => w.id !== selWall.id), openings: design.openings.filter((o) => o.wallId !== selWall.id) }); setSelection(null); }}><Trash2 size={14} /> Hapus dinding (+bukaannya)</button>
              </div>
            </div>
          )}

          {selRoom && (
            <div className="mt12">
              <div className="form-grid cols2">
                <div><label>Nama ruangan</label><input value={selRoom.name} onChange={(e) => update({ rooms: design.rooms.map((r) => r.id === selRoom.id ? { ...r, name: e.target.value } : r) })} /></div>
                <div><label>Lantai</label>
                  <select value={selRoom.floorType} onChange={(e) => update({ rooms: design.rooms.map((r) => r.id === selRoom.id ? { ...r, floorType: e.target.value } : r) })}>
                    {FLOOR_TYPES.map((f) => <option key={f}>{f}</option>)}
                  </select>
                </div>
                <div><label>Posisi X (m)</label><input type="number" step="0.05" value={selRoom.x} onChange={(e) => update({ rooms: design.rooms.map((r) => r.id === selRoom.id ? { ...r, x: parseNum(e.target.value) } : r) })} /></div>
                <div><label>Posisi Y (m)</label><input type="number" step="0.05" value={selRoom.y} onChange={(e) => update({ rooms: design.rooms.map((r) => r.id === selRoom.id ? { ...r, y: parseNum(e.target.value) } : r) })} /></div>
                <div><label>Lebar (m)</label><input type="number" step="0.05" value={selRoom.w} onChange={(e) => update({ rooms: design.rooms.map((r) => r.id === selRoom.id ? { ...r, w: parseNum(e.target.value) } : r) })} /></div>
                <div><label>Kedalaman (m)</label><input type="number" step="0.05" value={selRoom.h} onChange={(e) => update({ rooms: design.rooms.map((r) => r.id === selRoom.id ? { ...r, h: parseNum(e.target.value) } : r) })} /></div>
              </div>
              <p className="small mt8">Luas ruangan: <b>{fmtNum(roomArea(selRoom))} m²</b></p>
              <div className="rowflex mt8">
                <button className="btn btn-sm" onClick={() => { const copy = { ...selRoom, id: uid(), name: `${selRoom.name} (salinan)`, x: selRoom.x + 0.5, y: selRoom.y + 0.5 }; update({ rooms: [...design.rooms, copy] }); setSelection({ kind: 'room', id: copy.id }); }}><Copy size={14} /> Duplikat</button>
                <button className="btn btn-red btn-sm" onClick={() => { update({ rooms: design.rooms.filter((r) => r.id !== selRoom.id) }); setSelection(null); }}><Trash2 size={14} /> Hapus ruangan</button>
              </div>
            </div>
          )}

          {selOpening && (
            <div className="mt12">
              <div className="form-grid cols2">
                <div><label>Jenis bukaan</label>
                  <select value={selOpening.type} onChange={(e) => update({ openings: design.openings.map((o) => o.id === selOpening.id ? { ...o, type: e.target.value as any } : o) })}>
                    <option value="pintu">Pintu</option><option value="jendela">Jendela</option>
                  </select>
                </div>
                <div><label>Panjang dinding</label><input value={selOpeningWall ? `${wallLen(selOpeningWall).toFixed(2)} m` : '—'} readOnly /></div>
                <div><label>Lebar (m)</label><input type="number" step="0.05" value={selOpening.width} onChange={(e) => update({ openings: design.openings.map((o) => o.id === selOpening.id ? { ...o, width: Math.max(0.1, parseNum(e.target.value)) } : o) })} /></div>
                <div><label>Tinggi (m)</label><input type="number" step="0.05" value={selOpening.height} onChange={(e) => update({ openings: design.openings.map((o) => o.id === selOpening.id ? { ...o, height: Math.max(0.1, parseNum(e.target.value)) } : o) })} /></div>
                <div><label>Ambang dari lantai / sill (m)</label><input type="number" step="0.05" value={selOpening.sill} onChange={(e) => update({ openings: design.openings.map((o) => o.id === selOpening.id ? { ...o, sill: Math.max(0, parseNum(e.target.value)) } : o) })} /></div>
                <div><label>Posisi sepanjang dinding: {Math.round(selOpening.t * 100)}%</label>
                  <input type="range" min={0} max={1} step={0.01} value={selOpening.t} onChange={(e) => update({ openings: design.openings.map((o) => o.id === selOpening.id ? { ...o, t: parseNum(e.target.value) } : o) })} />
                </div>
              </div>
              <p className="small mt8">Luas bukaan memotong dinding: <b>{fmtNum(selOpening.width * selOpening.height)} m²</b>. Seret bukaannya langsung di denah untuk memindahkannya.</p>
              <button className="btn btn-red btn-sm mt8" onClick={() => { update({ openings: design.openings.filter((o) => o.id !== selOpening.id) }); setSelection(null); }}><Trash2 size={14} /> Hapus bukaan</button>
            </div>
          )}
        </div>

        {/* Kebutuhan material */}
        <div className="card">
          <h3>Kebutuhan Material (estimasi dari AHSP)</h3>
          <p className="muted small">Dijumlahkan dari komponen AHSP pekerjaan QTO yang dicentang, dikali volumenya. Cocok untuk belanja bahan awal.</p>
          {materials.length === 0 ? (
            <p className="muted small mt12">Belum ada komponen AHSP — centang pekerjaan QTO di bawah atau gambar denahnya dulu.</p>
          ) : (
            <div className="table-wrap mt12" style={{ maxHeight: 330, overflowY: 'auto' }}>
              <table>
                <thead><tr><th>Komponen</th><th>Jenis</th><th className="right">Kebutuhan</th></tr></thead>
                <tbody>
                  {materials.slice(0, 24).map((m) => (
                    <tr key={`${m.type}-${m.name}-${m.unit}`}><td>{m.name}</td><td><span className={`pill ${m.type === 'Bahan' ? 'blue' : m.type === 'Upah' ? 'amber' : 'gray'}`}>{m.type}</span></td><td className="right">{fmtNum(m.qty)} {m.unit}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {materials.length > 24 && <p className="muted small mt8">…dan {materials.length - 24} komponen lain.</p>}
          <div className="notice blue mt12">
            <Sparkles size={15} style={{ verticalAlign: -2 }} /> Ubah harga di tab <b>Pustaka Harga</b> dan volume terhitung ulang otomatis di QTO maupun RAB pada saat item dimasukkan.
          </div>
        </div>
      </div>

      {/* QTO */}
      <div className="card mt16">
        <div className="rowflex spread">
          <h3><Calculator size={17} style={{ verticalAlign: -3 }} /> Hitung Volume (QTO) → RAB</h3>
          <span className="pill amber">Total tercentang: {fmtIDR(qtoTotal)}</span>
        </div>
        <p className="muted small">Volume dihitung dari denah. Sesuaikan asumsi di bawah dengan kondisi proyek nyata, centang pekerjaan yang dipakai, lalu masukkan ke RAB.</p>
        <div className="form-grid cols4 mt12">
          {aNum('Lebar galian pondasi (m)', 'trenchWidth')}
          {aNum('Kedalaman galian (m)', 'trenchDepth')}
          {aNum('Lebar pondasi batu kali (m)', 'pondWidth')}
          {aNum('Tinggi pondasi (m)', 'pondHeight')}
          {aNum('Faktor urugan kembali', 'backfillFactor', '0.05')}
          {aNum('Faktor plesteran (× dinding bersih)', 'plasterFactor', '0.1')}
          {aNum('Faktor pengecatan (× dinding bersih)', 'paintFactor', '0.1')}
          {aNum('Lebar lahan asumsi utk taman (m)', 'siteWidth', '0.5')}
          {aNum('Kedalaman lahan asumsi utk taman (m)', 'siteDepth', '0.5')}
        </div>

        <div className="table-wrap mt16">
          <table>
            <thead><tr><th style={{ width: 44 }} className="center">Pakai</th><th>Pekerjaan</th><th style={{ width: 80 }}>Sat.</th><th style={{ width: 130 }}>Volume</th><th style={{ width: 170 }}>Harga Satuan (Rp)</th><th className="right" style={{ width: 170 }}>Jumlah</th></tr></thead>
            <tbody>
              {qtoRows.map((r) => {
                const price = effPrice(r.key, r.ahspCode, r.defaultPrice);
                const vol = effVolume(r.key, r.volume);
                const isInc = included[r.key] !== false;
                return (
                  <tr key={r.key} style={{ opacity: isInc ? 1 : 0.45 }}>
                    <td className="center"><input type="checkbox" style={{ width: 'auto' }} checked={isInc} onChange={(e) => setIncluded({ ...included, [r.key]: e.target.checked })} /></td>
                    <td>
                      <b>{r.description}</b>
                      {r.ahspCode ? <span className="pill blue" style={{ marginLeft: 8 }}>{r.ahspCode}</span> : <span className="pill gray" style={{ marginLeft: 8 }}>Manual</span>}
                      <div className="muted small">{r.basis}</div>
                    </td>
                    <td>{r.unit}</td>
                    <td><input type="number" step="any" value={vol} onChange={(e) => setVolumeOverrides({ ...volumeOverrides, [r.key]: parseNum(e.target.value) })} /></td>
                    <td><input type="number" step="any" value={Math.round(price * 100) / 100} onChange={(e) => setPriceOverrides({ ...priceOverrides, [r.key]: parseNum(e.target.value) })} /></td>
                    <td className="right" style={{ fontWeight: 800 }}>{fmtIDR(vol * price)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        <div className="form-grid cols2 mt16">
          <div><label>Proyek RAB tujuan</label>
            <select value={targetProjectId} onChange={(e) => setTargetProjectId(e.target.value)}>
              <option value="">— pilih proyek —</option>
              {state.projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
          <div><label>Nama seksi di RAB</label><input value={sectionName} onChange={(e) => setSectionName(e.target.value)} /></div>
        </div>
        <div className="rowflex mt12">
          <button className="btn btn-primary" disabled={stats.wallCount === 0} onClick={addToRab}>
            <Plus size={16} /> Masukkan {includedRows.length} pekerjaan ke RAB ({fmtIDR(qtoTotal)})
          </button>
          <button className="btn btn-navy" disabled={!targetProjectId} onClick={() => props.onOpenProject(targetProjectId)}>
            Buka Proyek &amp; RAB <ArrowRight size={16} />
          </button>
          <span className="muted small">Harga satuan baris AHSP mengikuti Generator AHSP/Pustaka saat ini; ubah langsung di tabel bila perlu.</span>
        </div>
        {stats.wallCount === 0 && <div className="notice amber mt12">Gambar minimal satu dinding di denah 2D agar volume pondasi/dinding/atap bisa dihitung.</div>}
      </div>
    </>
  );
}

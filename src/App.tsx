import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import {
  Calculator, LayoutDashboard, FolderKanban, Hammer, BookOpen, Upload, Download, Plus, Trash2, Copy,
  Printer, FileSpreadsheet, RefreshCw, Database, LogIn, LogOut, Search, Building2, Landmark,
  GraduationCap, Home, CheckCircle2, X, ClipboardList, Sparkles, AlertTriangle, FileText, DraftingCompass, Layers,
} from 'lucide-react';
import type {
  AhspComponent, AhspTemplate, AppState, PriceItem, Project, ProjectStatus, RabItem, SourceType, TargetSegment,
} from './lib/types';
import { seedState, UNITS, DIVISION_SUGGESTIONS } from './lib/seedData';
import {
  uid, fmtIDR, fmtInt, fmtNum, parseNum, terbilangRupiah, itemAmount, computeRecap, ahspUnitPrice,
  ahspBreakdownText, slug,
} from './lib/utils';
import { supabase, testSupabaseConnection, syncToSupabase, SUPABASE_PROJECT_REF } from './lib/supabase';
import { exportRabToExcel, exportRabToCsv, exportPriceLibrary, downloadBoqTemplate, parseSpreadsheet, guessColumn } from './lib/excel';
import DesignView from './components/DesignView';
import { seedDesigns, makeHouseDesign, makeKosDesign, makeEmptyDesign } from './lib/designMath';
import { TRADES, allTradeSections, tradeById } from './lib/trades';

const LS_KEY = 'autogen-rab:v1';
type Tab = 'dashboard' | 'proyek' | 'desain' | 'ahsp' | 'pustaka' | 'import';

const STATUSES: ProjectStatus[] = ['Konsep', 'Perencanaan', 'HPS', 'Penawaran', 'Pelaksanaan', 'Selesai', 'Arsip'];
const SEGMENTS: TargetSegment[] = ['Kontraktor / Konsultan', 'Instansi / PPK (HPS)', 'Mahasiswa / Praktisi', 'Umum / Pemilik Rumah', 'Semua'];
const SOURCE_TYPES: SourceType[] = ['Manual', 'AHSP', 'Import Excel', 'Pustaka Harga', 'Template BoQ', 'Desain 2D/3D'];

function loadState(): AppState {
  try {
    const raw = localStorage.getItem(LS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && Array.isArray(parsed.projects) && Array.isArray(parsed.prices)) {
        const st = parsed as AppState;
        if (!Array.isArray(st.designs)) st.designs = seedDesigns(st.projects[0]?.id || '');
        // Lengkapi data bawaan baru (bidang teknis: harga, AHSP, proyek contoh) tanpa menimpa data pengguna.
        try {
          const fresh = seedState();
          const priceByCode = new Map(st.prices.map((x) => [x.code, x] as [string, PriceItem]));
          fresh.prices.forEach((x) => { if (x.code && !priceByCode.has(x.code)) { st.prices.push(x); priceByCode.set(x.code, x); } });
          const freshPriceCodeById = new Map(fresh.prices.map((x) => [x.id, x.code] as [string, string]));
          const tplCodes = new Set(st.ahspTemplates.map((x) => x.code));
          fresh.ahspTemplates.forEach((t) => {
            if (tplCodes.has(t.code)) return;
            const remapped: AhspTemplate = {
              ...t,
              components: t.components.map((c) => {
                const code = c.priceId ? freshPriceCodeById.get(c.priceId) : undefined;
                const cur = code ? priceByCode.get(code) : undefined;
                return cur ? { ...c, priceId: cur.id, snapshotPrice: cur.price } : c;
              }),
            };
            st.ahspTemplates.push(remapped); tplCodes.add(t.code);
          });
          const projKeys = new Set(st.projects.map((x) => x.code || x.name));
          fresh.projects.forEach((fp) => {
            const key = fp.code || fp.name;
            if (projKeys.has(key) || projKeys.has(fp.name)) return;
            st.projects.push(fp);
            st.sections.push(...fresh.sections.filter((x) => x.projectId === fp.id));
            st.items.push(...fresh.items.filter((x) => x.projectId === fp.id));
          });
        } catch { /* data lama tetap dipakai apa adanya */ }
        return st;
      }
    }
  } catch { /* abaikan */ }
  return seedState();
}

export default function App() {
  const [state, setState] = useState<AppState>(() => loadState());
  const [tab, setTab] = useState<Tab>('dashboard');
  const [selectedProjectId, setSelectedProjectId] = useState<string>('');
  const [focusDesignId, setFocusDesignId] = useState<string>('');
  const [toast, setToast] = useState<{ msg: string; error?: boolean } | null>(null);
  const [showNewProject, setShowNewProject] = useState(false);
  const [showAuth, setShowAuth] = useState(false);
  const [userEmail, setUserEmail] = useState<string>('');
  const [supaStatus, setSupaStatus] = useState<string>('Memeriksa Supabase…');
  const [supaOk, setSupaOk] = useState<boolean | null>(null);
  const [syncing, setSyncing] = useState(false);
  const toastTimer = useRef<number | undefined>(undefined);

  useEffect(() => {
    try { localStorage.setItem(LS_KEY, JSON.stringify(state)); } catch { /* penuh */ }
  }, [state]);

  useEffect(() => {
    if (!state.projects.find((p) => p.id === selectedProjectId)) {
      setSelectedProjectId(state.projects[0]?.id || '');
    }
  }, [state.projects, selectedProjectId]);

  useEffect(() => {
    let alive = true;
    testSupabaseConnection().then((r) => {
      if (!alive) return;
      setSupaOk(r.ok);
      setSupaStatus(r.ok ? `Supabase terhubung${r.priceCount != null ? ` · ${r.priceCount} harga di pustaka DB` : ''}` : `Mode lokal (${r.message})`);
    });
    if (supabase) {
      supabase.auth.getSession().then(({ data }) => setUserEmail(data.session?.user?.email || ''));
      const { data: sub } = supabase.auth.onAuthStateChange((_e, session) => {
        setUserEmail(session?.user?.email || '');
      });
      return () => { alive = false; sub.subscription.unsubscribe(); };
    }
    return () => { alive = false; };
  }, []);

  function showToast(msg: string, error = false) {
    setToast({ msg, error });
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(null), 5200);
  }

  const totalOf = (p: Project) =>
    computeRecap(p, state.sections.filter((s) => s.projectId === p.id), state.items.filter((i) => i.projectId === p.id)).total;

  /* ---------- mutasi proyek ---------- */
  function addProject(data: Omit<Project, 'id' | 'createdAt'>) {
    const p: Project = { ...data, id: uid(), createdAt: new Date().toISOString() };
    setState((s) => ({ ...s, projects: [p, ...s.projects] }));
    setSelectedProjectId(p.id);
    setTab('proyek');
    showToast(`Proyek “${p.name}” dibuat. Tambahkan seksi & item di bawah.`);
    return p;
  }
  function updateProject(id: string, patch: Partial<Project>) {
    setState((s) => ({ ...s, projects: s.projects.map((p) => (p.id === id ? { ...p, ...patch } : p)) }));
  }
  function deleteProject(id: string) {
    const p = state.projects.find((x) => x.id === id);
    if (!p || !confirm(`Hapus proyek “${p.name}” beserta seluruh RAB-nya?`)) return;
    setState((s) => ({
      ...s,
      projects: s.projects.filter((x) => x.id !== id),
      sections: s.sections.filter((x) => x.projectId !== id),
      items: s.items.filter((x) => x.projectId !== id),
    }));
    showToast('Proyek dihapus.');
  }
  function duplicateProject(id: string) {
    const src = state.projects.find((p) => p.id === id);
    if (!src) return;
    const newId = uid();
    const secMap = new Map<string, string>();
    const newSections = state.sections.filter((s) => s.projectId === id).map((s) => {
      const nid = uid(); secMap.set(s.id, nid);
      return { ...s, id: nid, projectId: newId };
    });
    const newItems = state.items.filter((i) => i.projectId === id).map((i) => ({
      ...i, id: uid(), projectId: newId, sectionId: secMap.get(i.sectionId) || i.sectionId,
    }));
    const copy: Project = { ...src, id: newId, name: `${src.name} (salinan)`, code: src.code ? `${src.code}-SAL` : '', createdAt: new Date().toISOString() };
    setState((s) => ({ ...s, projects: [copy, ...s.projects], sections: [...s.sections, ...newSections], items: [...s.items, ...newItems] }));
    setSelectedProjectId(newId);
    showToast('Proyek digandakan.');
  }

  /* ---------- mutasi seksi & item ---------- */
  function addSection(projectId: string, name: string) {
    const trimmed = name.trim();
    if (!trimmed) return null;
    const existing = state.sections.find((s) => s.projectId === projectId && s.name.toLowerCase() === trimmed.toLowerCase());
    if (existing) return existing.id;
    const sec = { id: uid(), projectId, name: trimmed, order: state.sections.filter((s) => s.projectId === projectId).length };
    setState((s) => ({ ...s, sections: [...s.sections, sec] }));
    return sec.id;
  }
  function deleteSection(id: string) {
    if (!confirm('Hapus seksi ini beserta seluruh item di dalamnya?')) return;
    setState((s) => ({ ...s, sections: s.sections.filter((x) => x.id !== id), items: s.items.filter((x) => x.sectionId !== id) }));
  }
  function addItem(projectId: string, sectionId: string, data: Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'>) {
    const order = state.items.filter((i) => i.sectionId === sectionId).length;
    const it: RabItem = { ...data, id: uid(), projectId, sectionId, order };
    setState((s) => ({ ...s, items: [...s.items, it] }));
    return it;
  }
  function addItemsBulk(projectId: string, sectionId: string, datas: Array<Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'> & { order?: number }>) {
    const base = state.items.filter((i) => i.sectionId === sectionId).length;
    const its: RabItem[] = datas.map((d, idx) => ({ ...d, id: uid(), projectId, sectionId, order: d.order ?? base + idx }));
    setState((s) => ({ ...s, items: [...s.items, ...its] }));
    return its.length;
  }
  function updateItem(id: string, patch: Partial<RabItem>) {
    setState((s) => ({ ...s, items: s.items.map((i) => (i.id === id ? { ...i, ...patch } : i)) }));
  }
  function deleteItem(id: string) {
    setState((s) => ({ ...s, items: s.items.filter((i) => i.id !== id) }));
  }
  function duplicateItem(id: string) {
    const src = state.items.find((i) => i.id === id);
    if (!src) return;
    addItem(src.projectId, src.sectionId, { code: src.code, description: src.description, unit: src.unit, volume: src.volume, unitPrice: src.unitPrice, sourceType: src.sourceType, ahspCode: src.ahspCode, notes: src.notes });
  }

  /* ---------- pustaka harga ---------- */
  function addPrice(data: Omit<PriceItem, 'id'>) {
    const p: PriceItem = { ...data, id: uid() };
    setState((s) => ({ ...s, prices: [p, ...s.prices] }));
    return p;
  }
  function updatePrice(id: string, patch: Partial<PriceItem>) {
    setState((s) => ({ ...s, prices: s.prices.map((p) => (p.id === id ? { ...p, ...patch } : p)) }));
  }
  function deletePrice(id: string) {
    setState((s) => ({ ...s, prices: s.prices.filter((p) => p.id !== id) }));
  }

  /* ---------- AHSP ---------- */
  function addAhspTemplate(tpl: AhspTemplate) {
    setState((s) => ({ ...s, ahspTemplates: [...s.ahspTemplates, tpl] }));
  }
  function updateAhspComponent(tplId: string, compId: string, patch: Partial<AhspComponent>) {
    setState((s) => ({
      ...s,
      ahspTemplates: s.ahspTemplates.map((t) =>
        t.id === tplId ? { ...t, components: t.components.map((c) => (c.id === compId ? { ...c, ...patch } : c)) } : t,
      ),
    }));
  }
  function deleteAhspTemplate(id: string) {
    setState((s) => ({ ...s, ahspTemplates: s.ahspTemplates.filter((t) => t.id !== id) }));
  }

  /* ---------- desain 2D/3D ---------- */
  function upsertDesign(d: import('./lib/types').DesignProject) {
    setState((s) => {
      const exists = s.designs.some((x) => x.id === d.id);
      return { ...s, designs: exists ? s.designs.map((x) => (x.id === d.id ? d : x)) : [d, ...s.designs] };
    });
  }
  function deleteDesign(id: string) {
    setState((s) => ({ ...s, designs: s.designs.filter((x) => x.id !== id) }));
  }
  function createDesignForProject(projectId: string, kind: 'house' | 'kos' | 'empty') {
    const d = kind === 'house' ? makeHouseDesign(projectId) : kind === 'kos' ? makeKosDesign(projectId) : makeEmptyDesign(projectId);
    upsertDesign(d);
    setFocusDesignId(d.id);
    setTab('desain');
    showToast(`Desain \u201c${d.name}\u201d dibuat untuk proyek ini. Gambar denahnya, lalu masukkan QTO ke RAB.`);
  }
  function openDesign(id: string) {
    setFocusDesignId(id);
    setTab('desain');
  }
  function addDesignToRab(projectId: string, sectionName: string, datas: Array<Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'>>): number {
    const existing = state.sections.find((x) => x.projectId === projectId && x.name.toLowerCase() === sectionName.trim().toLowerCase());
    const newSec = existing ? null : { id: uid(), projectId, name: sectionName.trim() || 'Pekerjaan Desain', order: state.sections.filter((x) => x.projectId === projectId).length };
    const secId = newSec ? newSec.id : (existing as import('./lib/types').RabSection).id;
    const base = state.items.filter((i) => i.sectionId === secId).length;
    const its: RabItem[] = datas.map((d2, idx) => ({ ...d2, id: uid(), projectId, sectionId: secId, order: base + idx }));
    setState((s) => ({ ...s, sections: newSec ? [...s.sections, newSec] : s.sections, items: [...s.items, ...its] }));
    setSelectedProjectId(projectId);
    return its.length;
  }

  async function handleSync() {
    setSyncing(true);
    try {
      const r = await syncToSupabase(state);
      showToast(r.message, !r.ok);
      if (r.ok) setSupaStatus('Supabase terhubung · sinkron terakhir berhasil');
    } catch (e: any) {
      showToast(`Sinkronisasi gagal: ${e?.message || e}`, true);
    } finally { setSyncing(false); }
  }

  function resetAll() {
    if (!confirm('Reset seluruh data aplikasi ke data contoh awal? Data lokal saat ini akan diganti.')) return;
    const fresh = seedState();
    setState(fresh);
    setSelectedProjectId(fresh.projects[0]?.id || '');
    showToast('Data direset ke contoh awal.');
  }

  const selectedProject = state.projects.find((p) => p.id === selectedProjectId) || state.projects[0];
  const linkedDesignCount = state.designs.filter((d) => d.projectId === selectedProject?.id).length;

  const nav: Array<{ id: Tab; label: string; icon: any }> = [
    { id: 'dashboard', label: 'Ringkasan', icon: LayoutDashboard },
    { id: 'proyek', label: 'Proyek & RAB', icon: FolderKanban },
    { id: 'desain', label: 'Desain 2D/3D', icon: DraftingCompass },
    { id: 'ahsp', label: 'Generator AHSP', icon: Hammer },
    { id: 'pustaka', label: 'Pustaka Harga', icon: BookOpen },
    { id: 'import', label: 'Import Excel/CSV', icon: Upload },
  ];

  return (
    <>
      <header className="topbar no-print">
        <div className="topbar-inner">
          <div className="logo">
            <div className="logo-badge"><Calculator size={24} strokeWidth={2.4} /></div>
            <div>
              <h1>AUTOGEN-RAB</h1>
              <p>Generator RAB · AHSP · BoQ · HPS — Mojokerto / Jatim</p>
            </div>
          </div>
          <div className="top-actions">
            <span className={`pill ${supaOk ? 'green' : supaOk === false ? 'amber' : ''}`} title={supaStatus}>
              <Database size={14} /> {supaOk ? 'Supabase aktif' : 'Mode lokal'}
            </span>
            {userEmail ? (
              <>
                <span className="pill">{userEmail}</span>
                <button className="btn btn-sm" onClick={async () => { await supabase?.auth.signOut(); setUserEmail(''); showToast('Anda telah keluar.'); }}>
                  <LogOut size={15} /> Keluar
                </button>
              </>
            ) : (
              <button className="btn btn-sm" onClick={() => setShowAuth(true)}><LogIn size={15} /> Masuk / Daftar</button>
            )}
            <button className="btn btn-primary btn-sm" onClick={() => { setShowNewProject(true); }}>
              <Plus size={16} /> Proyek Baru
            </button>
          </div>
        </div>
        <nav className="tabs">
          <div className="tabs-inner">
            {nav.map((n) => {
              const Icon = n.icon;
              return (
                <button key={n.id} className={`tab ${tab === n.id ? 'active' : ''}`} onClick={() => setTab(n.id)}>
                  <Icon size={17} /> {n.label}
                  {n.id === 'desain' && linkedDesignCount > 0 && <span className="pill blue" style={{ marginLeft: 7 }}>{linkedDesignCount}</span>}
                </button>
              );
            })}
          </div>
        </nav>
      </header>

      <main className="container no-print">
        {tab === 'dashboard' && (
          <DashboardView
            state={state}
            totalOf={totalOf}
            supaStatus={supaStatus}
            supaOk={supaOk}
            syncing={syncing}
            onSync={handleSync}
            onReset={resetAll}
            onOpenProject={(id) => { setSelectedProjectId(id); setTab('proyek'); }}
            onOpenDesign={openDesign}
            goTab={setTab}
            onNewProject={() => setShowNewProject(true)}
          />
        )}

        {tab === 'proyek' && (
          <ProjectsView
            state={state}
            selectedProject={selectedProject}
            onSelect={setSelectedProjectId}
            totalOf={totalOf}
            onUpdateProject={updateProject}
            onDeleteProject={deleteProject}
            onDuplicateProject={duplicateProject}
            onNewProject={() => setShowNewProject(true)}
            onAddSection={addSection}
            onDeleteSection={deleteSection}
            onUpdateSection={(id, name) => setState((s) => ({ ...s, sections: s.sections.map((x) => x.id === id ? { ...x, name } : x) }))}
            onAddItem={addItem}
            onAddItemsBulk={addItemsBulk}
            onUpdateItem={updateItem}
            onDeleteItem={deleteItem}
            onDuplicateItem={duplicateItem}
            showToast={showToast}
            goTab={setTab}
            goAhsp={() => setTab('ahsp')}
            goImport={() => setTab('import')}
            onCreateDesign={createDesignForProject}
            onOpenDesign={openDesign}
          />
        )}

        {tab === 'desain' && (
          <DesignView
            state={state}
            designs={state.designs}
            onUpsertDesign={upsertDesign}
            onDeleteDesign={deleteDesign}
            onAddToRab={addDesignToRab}
            onOpenProject={(id) => { setSelectedProjectId(id); setTab('proyek'); }}
            preferredProjectId={selectedProject?.id || ''}
            focusDesignId={focusDesignId}
            showToast={showToast}
          />
        )}

        {tab === 'ahsp' && (
          <AhspView
            state={state}
            onUpdateComponent={updateAhspComponent}
            onAddTemplate={addAhspTemplate}
            onDeleteTemplate={deleteAhspTemplate}
            onAddToRab={(projectId, sectionId, item) => { addItem(projectId, sectionId, item); }}
            ensureSection={addSection}
            showToast={showToast}
            initialProjectId={selectedProject?.id || ''}
            onOpenProject={(id) => { setSelectedProjectId(id); setTab('proyek'); }}
          />
        )}

        {tab === 'pustaka' && (
          <PriceView
            prices={state.prices}
            ahspTemplates={state.ahspTemplates}
            onAdd={addPrice}
            onUpdate={updatePrice}
            onDelete={deletePrice}
            onBulkAdd={(rows) => { rows.forEach((r) => addPrice(r)); showToast(`${rows.length} harga ditambahkan ke pustaka.`); }}
            onResetPrices={() => {
              const fresh = seedState();
              setState((s) => {
                const oldCodeById = new Map(s.prices.map((p) => [p.id, p.code] as [string, string]));
                const newIdByCode = new Map(fresh.prices.map((p) => [p.code, p.id] as [string, string]));
                const remapped = s.ahspTemplates.map((t) => ({
                  ...t,
                  components: t.components.map((c) => {
                    const code = c.priceId ? oldCodeById.get(c.priceId) : undefined;
                    const newId = code ? newIdByCode.get(code) : undefined;
                    const freshPrice = newId ? fresh.prices.find((p) => p.id === newId) : undefined;
                    return newId ? { ...c, priceId: newId, snapshotPrice: freshPrice?.price ?? c.snapshotPrice } : c;
                  }),
                }));
                return { ...s, prices: fresh.prices, ahspTemplates: remapped };
              });
              showToast('Pustaka contoh Mojokerto/Jatim dipulihkan dan referensi AHSP dipetakan ulang berdasarkan kode harga.');
            }}
            showToast={showToast}
          />
        )}

        {tab === 'import' && (
          <ImportView
            state={state}
            selectedProjectId={selectedProject?.id || ''}
            onImport={(projectId, sectionName, grouped) => {
              // grouped: Record<sectionName, itemData[]>
              let count = 0;
              Object.entries(grouped).forEach(([secName, datas]) => {
                let secId = sectionName && datas.length && secName === '__target__' ? '' : '';
                void secId;
                const sid = addSection(projectId, secName);
                if (sid && datas.length) {
                  const base = state.items.filter((i) => i.sectionId === sid).length;
                  const its: RabItem[] = datas.map((d: any, idx: number) => ({ ...d, id: uid(), projectId, sectionId: sid, order: base + idx }));
                  count += its.length;
                  setState((s) => ({ ...s, items: [...s.items, ...its] }));
                }
              });
              setSelectedProjectId(projectId);
              showToast(`${count} item berhasil diimport ke proyek terpilih.`);
              setTab('proyek');
            }}
            showToast={showToast}
          />
        )}
      </main>

      {selectedProject && tab === 'proyek' && (
        <PrintArea project={selectedProject} sections={state.sections.filter((s) => s.projectId === selectedProject.id)} items={state.items} />
      )}

      {showNewProject && (
        <ProjectFormModal
          onClose={() => setShowNewProject(false)}
          onSave={(data) => { addProject(data); setShowNewProject(false); }}
        />
      )}
      {showAuth && <AuthModal onClose={() => setShowAuth(false)} onDone={(email) => { setUserEmail(email); setShowAuth(false); showToast(`Selamat datang, ${email}`); }} />}
      {toast && <div className={`toast ${toast.error ? 'error' : ''}`}>{toast.msg}</div>}
    </>
  );
}

/* ================= DASHBOARD ================= */
function DashboardView(props: {
  state: AppState; totalOf: (p: Project) => number; supaStatus: string; supaOk: boolean | null;
  syncing: boolean; onSync: () => void; onReset: () => void;
  onOpenProject: (id: string) => void; onOpenDesign: (id: string) => void; goTab: (t: Tab) => void; onNewProject: () => void;
}) {
  const { state } = props;
  const active = state.projects.filter((p) => p.status !== 'Arsip');
  const totalAll = active.reduce((s, p) => s + props.totalOf(p), 0);
  const totalItems = state.items.length;
  const byStatus = STATUSES.map((st) => ({ st, n: state.projects.filter((p) => p.status === st).length })).filter((x) => x.n > 0);
  const maxStatus = Math.max(1, ...byStatus.map((x) => x.n));

  const workstreams = [
    { icon: ClipboardList, title: 'BoQ Manual → RAB', desc: 'Input item, volume, harga satuan per seksi; rekap + PPN otomatis.', tab: 'proyek' as Tab },
    { icon: Hammer, title: 'Generator AHSP', desc: '39 template AHSP semua bidang (pondasi s.d. taman), koefisien & harga dari pustaka.', tab: 'ahsp' as Tab },
    { icon: Upload, title: 'Import Excel / CSV', desc: 'Upload BoQ yang sudah ada, petakan kolom, masukkan ke proyek.', tab: 'import' as Tab },
    { icon: BookOpen, title: 'Pustaka Harga Jatim', desc: '78 harga bahan/upah/alat Mojokerto-Jatim (contoh) semua bidang, bisa diedit & diimport.', tab: 'pustaka' as Tab },
    { icon: Layers, title: '15 Bidang Pekerjaan Teknis', desc: 'Pondasi, plumbing, electrical, sipil, konstruksi, jalan, jembatan, GRC, interior-eksterior, taman & lainnya — template BoQ per bidang.', tab: 'proyek' as Tab },
    { icon: DraftingCompass, title: 'Desain 2D/3D → QTO → RAB', desc: 'Gambar denah, lihat model 3D, hitung volume otomatis, masukkan ke RAB.', tab: 'desain' as Tab },
  ];
  const segmentIcon = (seg: TargetSegment) =>
    seg.includes('Instansi') ? <Landmark size={16} /> : seg.includes('Mahasiswa') ? <GraduationCap size={16} /> : seg.includes('Umum') ? <Home size={16} /> : <Building2 size={16} />;

  return (
    <>
      <div className="rowflex spread mb16">
        <div>
          <h2 style={{ fontSize: 26 }}>Ringkasan AUTOGEN-RAB</h2>
          <p className="muted" style={{ margin: '6px 0 0' }}>
            Semua jalur pekerjaan dikerjakan paralel: kontraktor/konsultan, HPS instansi, mahasiswa/praktisi, dan pemilik rumah.
          </p>
        </div>
        <button className="btn btn-primary" onClick={props.onNewProject}><Plus size={17} /> Proyek Baru</button>
      </div>

      <div className="grid grid4">
        <div className="card"><div className="kpi-label">Total Proyek Aktif</div><div className="kpi-num">{fmtInt(active.length)}</div><div className="muted small">dari {state.projects.length} proyek tersimpan</div></div>
        <div className="card"><div className="kpi-label">Nilai RAB Aktif (incl. PPN)</div><div className="kpi-num" style={{ fontSize: 21 }}>{fmtIDR(totalAll)}</div><div className="muted small">Kecuali status Arsip</div></div>
        <div className="card"><div className="kpi-label">Item Pekerjaan</div><div className="kpi-num">{fmtInt(totalItems)}</div><div className="muted small">di seluruh proyek &amp; seksi</div></div>
        <div className="card"><div className="kpi-label">Pustaka &amp; AHSP</div><div className="kpi-num">{state.prices.length} · {state.ahspTemplates.length}</div><div className="muted small">harga · template AHSP</div></div>
      </div>

      <div className="grid grid3 mt16">
        {workstreams.map((w) => {
          const Icon = w.icon;
          return (
            <button key={w.title} className="card project-card" style={{ textAlign: 'left' }} onClick={() => props.goTab(w.tab)}>
              <div className="icon-box"><Icon size={20} /></div>
              <h3 className="mt12">{w.title}</h3>
              <p className="muted small" style={{ margin: 0 }}>{w.desc}</p>
              <span className="small" style={{ fontWeight: 800, color: '#92400e' }}>Buka →</span>
            </button>
          );
        })}
        <div className="card">
          <div className="icon-box"><Database size={20} /></div>
          <h3 className="mt12">Supabase &amp; Sinkronisasi</h3>
          <p className="muted small" style={{ margin: '0 0 8px' }}>{props.supaStatus}<br />Project ref: <b>{SUPABASE_PROJECT_REF}</b> (ap-southeast-1)</p>
          <button className="btn btn-navy btn-sm" onClick={props.onSync} disabled={props.syncing}>
            <RefreshCw size={15} /> {props.syncing ? 'Menyinkronkan…' : 'Sinkronkan ke Supabase'}
          </button>
          <p className="muted small mt8">Data aplikasi tetap tersimpan lokal (browser) sehingga bisa dipakai tanpa login. Tombol ini menulis proyek, RAB, pustaka, AHSP, dan desain ke tabel Supabase.</p>
        </div>
        <div className="card">
          <div className="kpi-label">Proyek per Status</div>
          <div style={{ display: 'grid', gap: 9, marginTop: 12 }}>
            {byStatus.length === 0 && <p className="muted small">Belum ada proyek.</p>}
            {byStatus.map((x) => (
              <div key={x.st}>
                <div className="rowflex spread"><span className="small" style={{ fontWeight: 700 }}>{x.st}</span><span className="small muted">{x.n} proyek</span></div>
                <div className="bar-track"><div className="bar-fill" style={{ width: `${(x.n / maxStatus) * 100}%` }} /></div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="card mt16">
        <div className="rowflex spread">
          <h3>Proyek Terakhir</h3>
          <button className="btn btn-sm" onClick={() => props.goTab('proyek')}>Lihat semua</button>
        </div>
        <div className="table-wrap mt12">
          <table>
            <thead><tr><th>Proyek</th><th>Segmen</th><th>Status</th><th>Lokasi</th><th className="right">Total RAB</th><th /></tr></thead>
            <tbody>
              {state.projects.slice(0, 8).map((p) => (
                <tr key={p.id} className="project-card" onClick={() => props.onOpenProject(p.id)}>
                  <td><b>{p.name}</b><div className="muted small">{p.code} · {p.fiscalYear}</div></td>
                  <td><span className="rowflex" style={{ gap: 6 }}>{segmentIcon(p.targetSegment)}{p.targetSegment}</span></td>
                  <td><span className="pill gray">{p.status}</span></td>
                  <td>{p.location || '—'}</td>
                  <td className="right" style={{ fontWeight: 800 }}>{fmtIDR(props.totalOf(p))}</td>
                  <td className="right"><span className="small" style={{ fontWeight: 800 }}>Buka →</span></td>
                </tr>
              ))}
              {state.projects.length === 0 && <tr><td colSpan={6} className="center muted">Belum ada proyek. Klik “Proyek Baru”.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card mt16">
        <div className="rowflex spread">
          <h3><DraftingCompass size={17} style={{ verticalAlign: -3 }} /> Desain 2D/3D Terhubung ke Proyek</h3>
          <button className="btn btn-sm" onClick={() => props.goTab('desain')}>Buka Desain 2D/3D</button>
        </div>
        {state.designs.length === 0 ? (
          <p className="muted small mt8">Belum ada desain. Buat dari tab Desain 2D/3D atau dari panel \u201cDesain Terkait\u201d di editor proyek — volumenya (QTO) langsung masuk ke RAB proyek terkait.</p>
        ) : (
          <div className="table-wrap mt12">
            <table>
              <thead><tr><th>Desain</th><th>Proyek Terhubung</th><th>Isi Denah</th><th className="right">Item RAB dari Desain</th><th /></tr></thead>
              <tbody>
                {state.designs.slice(0, 6).map((d) => {
                  const proj = state.projects.find((p) => p.id === d.projectId);
                  const nItems = proj ? state.items.filter((i) => i.projectId === proj.id && i.sourceType === 'Desain 2D/3D').length : 0;
                  return (
                    <tr key={d.id}>
                      <td><button style={{ fontWeight: 800, color: '#92400e', background: 'none', border: 'none', cursor: 'pointer', padding: 0, fontSize: 14 }} onClick={() => props.onOpenDesign(d.id)}>{d.name}</button></td>
                      <td>{proj ? <button style={{ fontWeight: 700, background: 'none', border: 'none', cursor: 'pointer', padding: 0, fontSize: 14 }} onClick={() => props.onOpenProject(proj.id)}>{proj.name}</button> : <span className="muted">— belum terhubung —</span>}</td>
                      <td className="muted small">{d.walls.length} dinding · {d.rooms.length} ruang · {d.openings.length} bukaan</td>
                      <td className="right"><span className="pill blue">{nItems} item</span></td>
                      <td className="right"><button className="btn btn-sm" onClick={() => props.onOpenDesign(d.id)}>Buka Desain →</button></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="notice amber mt16">
        <b>Catatan data contoh:</b> harga di pustaka (Mojokerto/Jatim) dan koefisien AHSP adalah <b>contoh yang dapat diedit</b> —
        bukan harga resmi. Lakukan survei harga setempat &amp; verifikasi koefisien terhadap standar yang berlaku di instansi/proyek Anda sebelum memakai RAB/HPS untuk penawaran resmi.
      </div>

      <div className="rowflex mt16">
        <button className="btn btn-red btn-sm" onClick={props.onReset}><RefreshCw size={15} /> Reset ke data contoh awal</button>
        <span className="muted small">Reset mengganti data lokal browser dengan proyek contoh bawaan.</span>
      </div>
    </>
  );
}

/* ================= PROYEK & RAB ================= */
function ProjectsView(props: {
  state: AppState; selectedProject?: Project; onSelect: (id: string) => void; totalOf: (p: Project) => number;
  onUpdateProject: (id: string, patch: Partial<Project>) => void; onDeleteProject: (id: string) => void;
  onDuplicateProject: (id: string) => void; onNewProject: () => void;
  onAddSection: (projectId: string, name: string) => string | null;
  onDeleteSection: (id: string) => void; onUpdateSection: (id: string, name: string) => void;
  onAddItem: (projectId: string, sectionId: string, data: Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'>) => RabItem;
  onAddItemsBulk: (projectId: string, sectionId: string, datas: Array<Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'> & { order?: number }>) => number;
  onUpdateItem: (id: string, patch: Partial<RabItem>) => void; onDeleteItem: (id: string) => void; onDuplicateItem: (id: string) => void;
  showToast: (m: string, e?: boolean) => void; goTab: (t: Tab) => void; goAhsp: () => void; goImport: () => void;
  onCreateDesign: (projectId: string, kind: 'house' | 'kos' | 'empty') => void; onOpenDesign: (id: string) => void;
}) {
  const { state, selectedProject: project } = props;
  const [q, setQ] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('Semua');
  const [newSectionName, setNewSectionName] = useState('');

  const filtered = state.projects.filter((p) => {
    const okStatus = statusFilter === 'Semua' || p.status === statusFilter;
    const okQ = !q || `${p.name} ${p.code} ${p.location}`.toLowerCase().includes(q.toLowerCase());
    return okStatus && okQ;
  });

  if (!project) {
    return (
      <div className="card center" style={{ padding: 40 }}>
        <h3>Belum ada proyek</h3>
        <p className="muted">Buat proyek pertama Anda untuk mulai menyusun RAB.</p>
        <button className="btn btn-primary" onClick={props.onNewProject}><Plus size={16} /> Proyek Baru</button>
      </div>
    );
  }

  const projId: string = project.id;
  const pSections = state.sections.filter((s) => s.projectId === project.id).sort((a, b) => a.order - b.order);
  const pItems = state.items.filter((i) => i.projectId === project.id);
  const recap = computeRecap(project, pSections, pItems);
  const linkedDesigns = state.designs.filter((d) => d.projectId === project.id);
  const designItems = pItems.filter((i) => i.sourceType === 'Desain 2D/3D').length;
  const designCountByProject = new Map<string, number>();
  state.designs.forEach((d) => { if (d.projectId) designCountByProject.set(d.projectId, (designCountByProject.get(d.projectId) || 0) + 1); });
  const update = (patch: Partial<Project>) => props.onUpdateProject(project.id, patch);

  function addBoqTemplate(kind: 'gedung' | 'jalan') {
    const priceOf = (code: string) => state.prices.find((x) => x.code === code)?.price || 0;
    const ahspPrice = (code: string) => {
      const t = state.ahspTemplates.find((x) => x.code === code);
      if (!t) return 0;
      return ahspUnitPrice(t, state.prices).total;
    };
    void priceOf;
    const groups: Array<{ name: string; its: Array<Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'> & { order: number }> }> =
      kind === 'gedung'
        ? [
            { name: 'Pekerjaan Persiapan', its: [{ code: '', description: 'Pembersihan lapangan dan pembersihan lokasi', unit: 'm2', volume: 100, unitPrice: ahspPrice('AHSP-01'), sourceType: 'Template BoQ', ahspCode: 'AHSP-01', notes: 'Template gedung — sesuaikan volume', order: 0 }] },
            { name: 'Pekerjaan Tanah & Pondasi', its: [
              { code: '', description: 'Galian tanah biasa sedalam 1 meter', unit: 'm3', volume: 30, unitPrice: ahspPrice('AHSP-02'), sourceType: 'Template BoQ', ahspCode: 'AHSP-02', notes: '', order: 0 },
              { code: '', description: 'Pondasi batu kali 1 PC : 4 PP', unit: 'm3', volume: 10, unitPrice: ahspPrice('AHSP-05'), sourceType: 'Template BoQ', ahspCode: 'AHSP-05', notes: '', order: 1 },
            ]},
            { name: 'Pekerjaan Struktur', its: [{ code: '', description: 'Beton mutu fc 19,3 MPa (K-225)', unit: 'm3', volume: 10, unitPrice: ahspPrice('AHSP-06'), sourceType: 'Template BoQ', ahspCode: 'AHSP-06', notes: '', order: 0 }] },
            { name: 'Pekerjaan Dinding & Finishing', its: [
              { code: '', description: 'Pasangan dinding bata merah spesi 1:4', unit: 'm2', volume: 100, unitPrice: ahspPrice('AHSP-08'), sourceType: 'Template BoQ', ahspCode: 'AHSP-08', notes: '', order: 0 },
              { code: '', description: 'Pengecatan dinding tembok', unit: 'm2', volume: 100, unitPrice: ahspPrice('AHSP-11'), sourceType: 'Template BoQ', ahspCode: 'AHSP-11', notes: '', order: 1 },
            ]},
          ]
        : [
            { name: 'Pekerjaan Tanah', its: [
              { code: '', description: 'Galian tanah biasa', unit: 'm3', volume: 100, unitPrice: ahspPrice('AHSP-02'), sourceType: 'Template BoQ', ahspCode: 'AHSP-02', notes: 'Template jalan — sesuaikan volume', order: 0 },
              { code: '', description: 'Urugan kembali bekas galian', unit: 'm3', volume: 40, unitPrice: ahspPrice('AHSP-03'), sourceType: 'Template BoQ', ahspCode: 'AHSP-03', notes: '', order: 1 },
            ]},
            { name: 'Pekerjaan Perkerasan', its: [
              { code: '', description: 'Lapis pondasi agregat (contoh manual)', unit: 'm3', volume: 50, unitPrice: 385000, sourceType: 'Template BoQ', notes: 'Harga contoh — ganti dari pustaka/survei', order: 0 },
            ]},
          ];
    groups.forEach((g) => {
      const sid = props.onAddSection(projId, g.name);
      if (sid) props.onAddItemsBulk(projId, sid, g.its);
    });
    props.showToast(`Template BoQ ${kind} ditambahkan. Sesuaikan volume & harga.`);
  }

  return (
    <>
      <div className="rowflex spread mb16">
        <div>
          <h2 style={{ fontSize: 24 }}>Proyek &amp; RAB</h2>
          <p className="muted" style={{ margin: '5px 0 0' }}>Pilih proyek, sunting metadata, lalu susun seksi &amp; item. Semua hitungan &amp; rekap terupdate otomatis.</p>
        </div>
        <div className="rowflex">
          <button className="btn" onClick={props.goImport}><Upload size={16} /> Import BoQ</button>
          <button className="btn btn-primary" onClick={props.onNewProject}><Plus size={16} /> Proyek Baru</button>
        </div>
      </div>

      <div className="form-grid cols3 mb16">
        <div><label>Cari proyek</label><input placeholder="Nama / kode / lokasi…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <div><label>Status</label>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option>Semua</option>{STATUSES.map((s) => <option key={s}>{s}</option>)}
          </select>
        </div>
        <div style={{ display: 'flex', alignItems: 'flex-end' }}><span className="muted small">{filtered.length} proyek ditampilkan</span></div>
      </div>

      <div className="grid grid2">
        {filtered.map((p) => (
          <div key={p.id} className={`card project-card ${p.id === project.id ? 'selected' : ''}`} onClick={() => props.onSelect(p.id)}>
            <div className="rowflex spread">
              <b>{p.name}</b><span className="rowflex" style={{ gap: 6 }}><span className="pill gray">{p.status}</span>{(designCountByProject.get(p.id) || 0) > 0 && <span className="pill blue">{designCountByProject.get(p.id)} desain</span>}</span>
            </div>
            <div className="muted small mt8">{p.code || '—'} · {p.location || '—'} · {p.fiscalYear}</div>
            <div className="muted small">{p.targetSegment} · {p.clientName || '—'}</div>
            <div style={{ fontWeight: 900, marginTop: 8, color: 'var(--navy)' }}>{fmtIDR(props.totalOf(p))} <span className="muted small" style={{ fontWeight: 400 }}>incl. PPN</span></div>
          </div>
        ))}
        {filtered.length === 0 && <div className="card center muted">Tidak ada proyek yang cocok.</div>}
      </div>

      {/* ---------- Editor proyek terpilih ---------- */}
      <div className="card mt24" key={project.id}>
        <div className="rowflex spread" style={{ alignItems: 'flex-start' }}>
          <div>
            <h3 style={{ fontSize: 18 }}>{project.name}</h3>
            <p className="muted small" style={{ margin: '4px 0 0' }}>{project.code} · {project.location} · Total saat ini <b>{fmtIDR(recap.total)}</b></p>
          </div>
          <div className="rowflex">
            <button className="btn btn-sm" onClick={() => props.onDuplicateProject(project.id)}><Copy size={15} /> Duplikat</button>
            <button className="btn btn-red btn-sm" onClick={() => props.onDeleteProject(project.id)}><Trash2 size={15} /> Hapus Proyek</button>
          </div>
        </div>

        <div className="form-grid cols3 mt16">
          <div><label>Nama proyek</label><input value={project.name} onChange={(e) => update({ name: e.target.value })} /></div>
          <div><label>Kode proyek</label><input value={project.code} onChange={(e) => update({ code: e.target.value })} placeholder="RAB-2026-001" /></div>
          <div><label>Lokasi</label><input value={project.location} onChange={(e) => update({ location: e.target.value })} placeholder="Mojokerto, Jawa Timur" /></div>
          <div><label>Pemilik / Pengguna Anggaran</label><input value={project.clientName} onChange={(e) => update({ clientName: e.target.value })} /></div>
          <div><label>Sumber dana</label><input value={project.fundingSource} onChange={(e) => update({ fundingSource: e.target.value })} placeholder="APBD / Dana Desa / Pribadi…" /></div>
          <div><label>Tahun anggaran</label><input type="number" value={project.fiscalYear} onChange={(e) => update({ fiscalYear: parseNum(e.target.value) })} /></div>
          <div><label>Status</label>
            <select value={project.status} onChange={(e) => update({ status: e.target.value as ProjectStatus })}>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select>
          </div>
          <div><label>Segmen pengguna</label>
            <select value={project.targetSegment} onChange={(e) => update({ targetSegment: e.target.value as TargetSegment })}>{SEGMENTS.map((s) => <option key={s}>{s}</option>)}</select>
          </div>
          <div><label>PPN (%)</label><input type="number" step="0.01" value={project.ppnRate} onChange={(e) => update({ ppnRate: parseNum(e.target.value) })} /></div>
          <div><label>Jasa / keuntungan (%)</label><input type="number" step="0.01" value={project.serviceRate} onChange={(e) => update({ serviceRate: parseNum(e.target.value) })} /></div>
          <div><label>Cadangan / contingency (%)</label><input type="number" step="0.01" value={project.contingencyRate} onChange={(e) => update({ contingencyRate: parseNum(e.target.value) })} /></div>
          <div><label>Keterangan</label><input value={project.description} onChange={(e) => update({ description: e.target.value })} /></div>
        </div>
        <div className="form-grid cols3 mt12">
          <div><label>Dibuat oleh (tanda tangan cetak)</label><input value={project.makerName} onChange={(e) => update({ makerName: e.target.value })} placeholder="Nama pembuat RAB" /></div>
          <div><label>Diperiksa oleh</label><input value={project.checkerName} onChange={(e) => update({ checkerName: e.target.value })} placeholder="Nama pemeriksa" /></div>
          <div><label>Disetujui oleh</label><input value={project.approverName} onChange={(e) => update({ approverName: e.target.value })} placeholder="Nama penyetuju / PPK" /></div>
        </div>

        <div className="rowflex mt16">
          <button className="btn btn-green btn-sm" onClick={() => exportRabToExcel(project, pSections, pItems)}><FileSpreadsheet size={15} /> Export Excel</button>
          <button className="btn btn-sm" onClick={() => exportRabToCsv(project, pSections, pItems)}><Download size={15} /> Export CSV</button>
          <button className="btn btn-navy btn-sm" onClick={() => window.print()}><Printer size={15} /> Cetak / Simpan PDF</button>
          <button className="btn btn-sm" onClick={() => addBoqTemplate('gedung')}><Sparkles size={15} /> + Template BoQ Gedung</button>
          <button className="btn btn-sm" onClick={() => addBoqTemplate('jalan')}><Sparkles size={15} /> + Template BoQ Jalan</button>
          <TradeTemplatePicker projectId={project.id} prices={state.prices} ahspTemplates={state.ahspTemplates} onAddSection={props.onAddSection} onAddItemsBulk={props.onAddItemsBulk} showToast={props.showToast} />
          <button className="btn btn-sm" onClick={props.goAhsp}><Hammer size={15} /> Tambah dari AHSP</button>
        </div>
      </div>

      {/* ---------- Desain 2D/3D terkait proyek ini ---------- */}
      <div className="card mt16">
        <div className="rowflex spread">
          <h3><DraftingCompass size={17} style={{ verticalAlign: -3 }} /> Desain 2D/3D Terkait Proyek Ini</h3>
          <span className="pill gray">{linkedDesigns.length} desain · {designItems} item RAB dari desain</span>
        </div>
        {linkedDesigns.length === 0 ? (
          <p className="muted small mt8">Proyek ini belum memiliki desain. Buat desain dari template atau denah kosong di bawah — gambarannya dibuat di tab Desain 2D/3D, lalu volume (QTO) dapat dimasukkan ke RAB proyek ini.</p>
        ) : (
          <div style={{ display: 'grid', gap: 8, marginTop: 12 }}>
            {linkedDesigns.map((d) => (
              <div key={d.id} className="rowflex spread" style={{ border: '1px solid var(--line)', borderRadius: 10, padding: '10px 12px' }}>
                <div>
                  <b>{d.name}</b>
                  <div className="muted small">{d.walls.length} dinding · {d.rooms.length} ruangan · {d.openings.length} bukaan · atap {d.roofType}</div>
                </div>
                <button className="btn btn-navy btn-sm" onClick={() => props.onOpenDesign(d.id)}><DraftingCompass size={15} /> Buka di Desain 2D/3D</button>
              </div>
            ))}
          </div>
        )}
        <div className="rowflex mt12">
          <span className="small muted" style={{ fontWeight: 700 }}>+ Desain baru untuk proyek ini:</span>
          <button className="btn btn-sm btn-primary" onClick={() => props.onCreateDesign(project.id, 'house')}><Home size={15} /> Rumah Tipe 45</button>
          <button className="btn btn-sm" onClick={() => props.onCreateDesign(project.id, 'kos')}><Building2 size={15} /> Kos 3 Kamar</button>
          <button className="btn btn-sm" onClick={() => props.onCreateDesign(project.id, 'empty')}><Plus size={15} /> Denah Kosong</button>
        </div>
        <p className="muted small" style={{ margin: '8px 0 0' }}>Alur: gambar denah di Desain 2D/3D → volume dihitung (QTO) → \u201cMasukkan ke RAB\u201d menempatkan item bersumber <b>Desain 2D/3D</b> ke seksi proyek ini.</p>
      </div>

      {/* Seksi & item */}
      <div className="card mt16">
        <h3>Daftar Pekerjaan (BoQ)</h3>
        <p className="muted small">Klik kolom uraian/volume/harga untuk menyunting langsung. Pilih “dari pustaka” untuk mengisi harga satuan otomatis.</p>

        <div className="rowflex mt12">
          <div style={{ flex: '1 1 280px' }}>
            <label>Seksi / divisi baru</label>
            <input list="division-suggestions" placeholder="mis. Pekerjaan Atap" value={newSectionName} onChange={(e) => setNewSectionName(e.target.value)} />
            <datalist id="division-suggestions">{allTradeSections().map((d) => <option key={d} value={d} />)}</datalist>
          </div>
          <button className="btn btn-primary btn-sm" style={{ marginTop: 18 }} onClick={() => { if (props.onAddSection(project.id, newSectionName)) { setNewSectionName(''); props.showToast('Seksi ditambahkan.'); } }}>
            <Plus size={15} /> Tambah Seksi
          </button>
        </div>

        {recap.bySection.map((group) => (
          <div key={group.section.id} className="mt16">
            <div className="rowflex spread">
              <input
                value={group.section.name}
                style={{ maxWidth: 420, fontWeight: 800 }}
                onChange={(e) => props.onUpdateSection(group.section.id, e.target.value)}
                aria-label="Nama seksi"
              />
              <div className="rowflex">
                <span className="pill gray">Subtotal {fmtIDR(group.subtotal)}</span>
                <button className="btn btn-red btn-sm" onClick={() => props.onDeleteSection(group.section.id)}><Trash2 size={14} /> Hapus seksi</button>
              </div>
            </div>
            <div className="table-wrap mt8">
              <table>
                <thead>
                  <tr>
                    <th style={{ width: 44 }}>No</th><th>Uraian Pekerjaan</th><th style={{ width: 96 }}>Sat.</th>
                    <th style={{ width: 120 }}>Volume</th><th style={{ width: 165 }}>Harga Satuan</th><th style={{ width: 165 }} className="right">Jumlah</th>
                    <th style={{ width: 150 }}>Sumber</th><th style={{ width: 92 }}>Aksi</th>
                  </tr>
                </thead>
                <tbody>
                  {group.items.map((it, idx) => (
                    <tr key={it.id}>
                      <td className="muted">{it.code || idx + 1}</td>
                      <td>
                        <input value={it.description} onChange={(e) => props.onUpdateItem(it.id, { description: e.target.value })} />
                        {it.notes && <div className="muted small" style={{ whiteSpace: 'pre-line', marginTop: 4 }}>{it.notes}</div>}
                        <div className="mt8" style={{ maxWidth: 280 }}>
                          <select
                            aria-label="Pilih dari pustaka harga"
                            defaultValue=""
                            onChange={(e) => {
                              const pr = state.prices.find((x) => x.id === e.target.value);
                              if (pr) props.onUpdateItem(it.id, { unitPrice: pr.price, sourceType: 'Pustaka Harga', notes: `Dari pustaka: ${pr.name} (${pr.code})` });
                              e.target.value = '';
                            }}
                          >
                            <option value="">Ambil harga dari pustaka…</option>
                            {state.prices.map((pr) => <option key={pr.id} value={pr.id}>{pr.category}: {pr.name} — {fmtIDR(pr.price)}/{pr.unit}</option>)}
                          </select>
                        </div>
                      </td>
                      <td>
                        <select value={it.unit} onChange={(e) => props.onUpdateItem(it.id, { unit: e.target.value })}>
                          {Array.from(new Set([it.unit, ...UNITS])).map((u) => <option key={u}>{u}</option>)}
                        </select>
                      </td>
                      <td><input type="number" step="any" value={it.volume} onChange={(e) => props.onUpdateItem(it.id, { volume: parseNum(e.target.value) })} /></td>
                      <td><input type="number" step="any" value={it.unitPrice} onChange={(e) => props.onUpdateItem(it.id, { unitPrice: parseNum(e.target.value) })} /></td>
                      <td className="right" style={{ fontWeight: 800 }}>{fmtIDR(itemAmount(it))}</td>
                      <td>
                        <select value={it.sourceType} onChange={(e) => props.onUpdateItem(it.id, { sourceType: e.target.value as SourceType })}>
                          {SOURCE_TYPES.map((s) => <option key={s}>{s}</option>)}
                        </select>
                        {it.ahspCode && <div className="muted small mt8">{it.ahspCode}</div>}
                      </td>
                      <td>
                        <div className="rowflex" style={{ gap: 6 }}>
                          <button className="btn btn-sm" title="Duplikat item" onClick={() => props.onDuplicateItem(it.id)}><Copy size={14} /></button>
                          <button className="btn btn-red btn-sm" title="Hapus item" onClick={() => props.onDeleteItem(it.id)}><Trash2 size={14} /></button>
                        </div>
                      </td>
                    </tr>
                  ))}
                  {group.items.length === 0 && <tr><td colSpan={8} className="center muted">Belum ada item di seksi ini — gunakan formulir tambah item di bawah.</td></tr>}
                </tbody>
              </table>
            </div>
            <AddItemForm
              projectId={project.id}
              sectionId={group.section.id}
              prices={state.prices}
              ahspTemplates={state.ahspTemplates}
              onAdd={(data) => props.onAddItem(project.id, group.section.id, data)}
              showToast={props.showToast}
            />
          </div>
        ))}

        {pSections.length === 0 && (
          <div className="notice blue mt12">Belum ada seksi. Tambahkan seksi baru di atas, atau klik “+ Template BoQ Gedung/Jalan”.</div>
        )}
      </div>

      {/* Rekap */}
      <div className="grid grid2 mt16">
        <div className="card">
          <h3>Rekap RAB — {project.name}</h3>
          <div className="table-wrap mt12">
            <table>
              <thead><tr><th>Seksi</th><th className="right">Subtotal</th><th className="right">Bobot</th></tr></thead>
              <tbody>
                {recap.bySection.map((g) => (
                  <tr key={g.section.id}><td>{g.section.name}</td><td className="right">{fmtIDR(g.subtotal)}</td><td className="right">{recap.subtotal ? fmtNum((g.subtotal / recap.subtotal) * 100) : '0,00'}%</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="notice blue mt12">
            <b>Terbilang:</b> {terbilangRupiah(recap.total)}
          </div>
        </div>
        <div className="card">
          <h3>Rincian Total</h3>
          <table style={{ marginTop: 10 }}>
            <tbody>
              <tr><td>Subtotal pekerjaan</td><td className="right">{fmtIDR(recap.subtotal)}</td></tr>
              {project.serviceRate !== 0 && <tr><td>Jasa / keuntungan ({fmtNum(project.serviceRate)}%)</td><td className="right">{fmtIDR(recap.service)}</td></tr>}
              {project.contingencyRate !== 0 && <tr><td>Cadangan ({fmtNum(project.contingencyRate)}%)</td><td className="right">{fmtIDR(recap.contingency)}</td></tr>}
              <tr><td>Dasar PPN</td><td className="right">{fmtIDR(recap.ppnBase)}</td></tr>
              <tr><td>PPN ({fmtNum(project.ppnRate)}%)</td><td className="right">{fmtIDR(recap.ppn)}</td></tr>
              <tr className="total-row"><td>TOTAL RAB</td><td className="right" style={{ fontSize: 17 }}>{fmtIDR(recap.total)}</td></tr>
            </tbody>
          </table>
          <p className="muted small mt12">Untuk HPS instansi: samakan komponen jasa/cadangan/PPN dengan ketentuan pengadaan yang berlaku, lalu cetak/export.</p>
        </div>
      </div>
    </>
  );
}

function TradeTemplatePicker(props: {
  projectId: string; prices: PriceItem[]; ahspTemplates: AhspTemplate[];
  onAddSection: (projectId: string, name: string) => string | null;
  onAddItemsBulk: (projectId: string, sectionId: string, datas: Array<Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'> & { order?: number }>) => number;
  showToast: (m: string, e?: boolean) => void;
}) {
  const [tradeId, setTradeId] = useState('taman');
  const trade = tradeById(tradeId) || TRADES[0];
  const itemCount = trade.sections.reduce((sum, x) => sum + x.items.length, 0);

  function insert() {
    let total = 0;
    trade.sections.forEach((sec) => {
      const sid = props.onAddSection(props.projectId, sec.name);
      if (!sid) return;
      const datas = sec.items.map((it, idx) => {
        let unitPrice = it.manualPrice || 0;
        let sourceType: RabItem['sourceType'] = 'Template BoQ';
        if (it.ahspCode) {
          const t = props.ahspTemplates.find((x) => x.code === it.ahspCode);
          if (t) { unitPrice = ahspUnitPrice(t, props.prices).total; sourceType = 'AHSP'; }
        } else if (it.priceCode) {
          const pr = props.prices.find((x) => x.code === it.priceCode);
          if (pr) { unitPrice = pr.price; sourceType = 'Pustaka Harga'; }
        }
        return {
          code: '', description: it.description, unit: it.unit, volume: it.volume,
          unitPrice: Math.round(unitPrice * 100) / 100, sourceType,
          ahspCode: it.ahspCode, notes: it.notes || `Template bidang ${trade.name}`, order: idx,
        };
      });
      total += props.onAddItemsBulk(props.projectId, sid, datas);
    });
    props.showToast(`${total} item template bidang \u201c${trade.name}\u201d dimasukkan ke proyek. Sesuaikan volume & harga.`);
  }

  return (
    <div className="notice blue" style={{ flexBasis: '100%', width: '100%' }}>
      <div className="rowflex spread">
        <b><Layers size={15} style={{ verticalAlign: -2 }} /> Template per Bidang Pekerjaan Teknis</b>
        <span className="pill gray">{TRADES.length} bidang · {itemCount} item pada bidang ini</span>
      </div>
      <div className="form-grid cols2 mt8">
        <div><label>Bidang pekerjaan</label>
          <select value={tradeId} onChange={(e) => setTradeId(e.target.value)}>
            {TRADES.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </div>
        <div style={{ display: 'flex', alignItems: 'flex-end' }}>
          <button className="btn btn-navy btn-sm" style={{ width: '100%' }} onClick={insert}>
            <Plus size={15} /> Masukkan template {trade.name} ke proyek ini
          </button>
        </div>
      </div>
      <p className="small" style={{ margin: '8px 0 0' }}>{trade.description}</p>
    </div>
  );
}

function AddItemForm(props: {
  projectId: string; sectionId: string; prices: PriceItem[]; ahspTemplates: AhspTemplate[];
  onAdd: (data: Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'>) => RabItem;
  showToast: (m: string, e?: boolean) => void;
}) {
  const [open, setOpen] = useState(false);
  const [desc, setDesc] = useState('');
  const [unit, setUnit] = useState('m2');
  const [volume, setVolume] = useState('1');
  const [price, setPrice] = useState('0');
  const [source, setSource] = useState<SourceType>('Manual');
  const [ahspId, setAhspId] = useState('');
  const [priceId, setPriceId] = useState('');

  function reset() { setDesc(''); setUnit('m2'); setVolume('1'); setPrice('0'); setSource('Manual'); setAhspId(''); setPriceId(''); }

  function onPickAhsp(id: string) {
    setAhspId(id);
    const t = props.ahspTemplates.find((x) => x.id === id);
    if (!t) return;
    const calc = ahspUnitPrice(t, props.prices);
    setDesc(t.name); setUnit(t.unit); setPrice(String(Math.round(calc.total * 100) / 100)); setSource('AHSP');
  }
  function onPickPrice(id: string) {
    setPriceId(id);
    const p = props.prices.find((x) => x.id === id);
    if (!p) return;
    setDesc(p.name); setUnit(p.unit); setPrice(String(p.price)); setSource('Pustaka Harga');
  }

  function submit() {
    if (!desc.trim()) { props.showToast('Uraian pekerjaan wajib diisi.', true); return; }
    const tpl = props.ahspTemplates.find((x) => x.id === ahspId);
    const vol = parseNum(volume);
    const notes = tpl ? ahspBreakdownText(tpl, props.prices, vol) : (priceId ? `Dari pustaka harga` : '');
    props.onAdd({
      code: '', description: desc.trim(), unit: unit || 'ls', volume: vol, unitPrice: parseNum(price),
      sourceType: source, ahspCode: tpl?.code, notes,
    });
    reset();
    props.showToast('Item ditambahkan ke RAB.');
  }

  if (!open) return <button className="btn btn-sm mt8" onClick={() => setOpen(true)}><Plus size={15} /> Tambah item ke seksi ini</button>;

  return (
    <div className="notice blue mt8">
      <div className="rowflex spread"><b>Tambah item baru</b><button className="btn btn-ghost btn-sm" onClick={() => setOpen(false)}><X size={16} /></button></div>
      <div className="form-grid cols3 mt12">
        <div><label>Dari pustaka harga (opsional)</label>
          <select value={priceId} onChange={(e) => onPickPrice(e.target.value)}>
            <option value="">— manual / isi sendiri —</option>
            {props.prices.map((p) => <option key={p.id} value={p.id}>{p.category}: {p.name} ({fmtIDR(p.price)}/{p.unit})</option>)}
          </select>
        </div>
        <div><label>Dari AHSP (opsional)</label>
          <select value={ahspId} onChange={(e) => onPickAhsp(e.target.value)}>
            <option value="">— tidak pakai AHSP —</option>
            {props.ahspTemplates.map((t) => <option key={t.id} value={t.id}>{t.code}: {t.name}</option>)}
          </select>
        </div>
        <div><label>Sumber</label>
          <select value={source} onChange={(e) => setSource(e.target.value as SourceType)}>{SOURCE_TYPES.map((s) => <option key={s}>{s}</option>)}</select>
        </div>
        <div style={{ gridColumn: 'span 1' }}><label>Uraian pekerjaan *</label><input value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="mis. Pasangan dinding bata merah…" /></div>
        <div><label>Satuan</label>
          <input list="unit-suggestions" value={unit} onChange={(e) => setUnit(e.target.value)} />
          <datalist id="unit-suggestions">{UNITS.map((u) => <option key={u} value={u} />)}</datalist>
        </div>
        <div><label>Volume</label><input type="number" step="any" value={volume} onChange={(e) => setVolume(e.target.value)} /></div>
        <div><label>Harga satuan (Rp)</label><input type="number" step="any" value={price} onChange={(e) => setPrice(e.target.value)} /></div>
      </div>
      <div className="rowflex mt12">
        <span className="muted small">Jumlah: <b>{fmtIDR(parseNum(volume) * parseNum(price))}</b></span>
        <button className="btn btn-primary btn-sm" onClick={submit}><Plus size={15} /> Tambahkan ke RAB</button>
      </div>
    </div>
  );
}

/* ================= AHSP ================= */
function AhspView(props: {
  state: AppState;
  onUpdateComponent: (tplId: string, compId: string, patch: Partial<AhspComponent>) => void;
  onAddTemplate: (tpl: AhspTemplate) => void;
  onDeleteTemplate: (id: string) => void;
  onAddToRab: (projectId: string, sectionId: string, item: Omit<RabItem, 'id' | 'projectId' | 'sectionId' | 'order'>) => void;
  ensureSection: (projectId: string, name: string) => string | null;
  showToast: (m: string, e?: boolean) => void;
  initialProjectId: string;
  onOpenProject: (id: string) => void;
}) {
  const { state } = props;
  const [q, setQ] = useState('');
  const [tplId, setTplId] = useState(state.ahspTemplates[0]?.id || '');
  const [targetProjectId, setTargetProjectId] = useState(props.initialProjectId || state.projects[0]?.id || '');
  useEffect(() => { if (props.initialProjectId) setTargetProjectId(props.initialProjectId); }, [props.initialProjectId]);
  const [newSectionName, setNewSectionName] = useState('');
  const [volume, setVolume] = useState('1');
  const [showCustom, setShowCustom] = useState(false);

  const tpl = state.ahspTemplates.find((t) => t.id === tplId) || state.ahspTemplates[0];
  const [divFilter, setDivFilter] = useState('Semua');
  const divisions = useMemo(() => [...new Set(state.ahspTemplates.map((t) => t.division))].sort(), [state.ahspTemplates]);
  const filtered = state.ahspTemplates.filter((t) => (divFilter === 'Semua' || t.division === divFilter) && (!q || `${t.code} ${t.name} ${t.division}`.toLowerCase().includes(q.toLowerCase())));
  const calc = tpl ? ahspUnitPrice(tpl, state.prices) : null;
  const targetSections = state.sections.filter((s) => s.projectId === targetProjectId);
  const [sectionId, setSectionId] = useState('');

  useEffect(() => {
    const first = state.sections.find((s) => s.projectId === targetProjectId);
    setSectionId(first?.id || '');
  }, [targetProjectId, state.sections.length]); // eslint-disable-line

  function addToRab() {
    if (!tpl || !calc) return;
    if (!targetProjectId) { props.showToast('Pilih proyek tujuan dulu.', true); return; }
    let sid = sectionId;
    if (newSectionName.trim()) {
      sid = props.ensureSection(targetProjectId, newSectionName.trim()) || '';
    }
    if (!sid) { props.showToast('Pilih seksi tujuan atau isi nama seksi baru.', true); return; }
    const vol = parseNum(volume) || 1;
    props.onAddToRab(targetProjectId, sid, {
      code: '', description: tpl.name, unit: tpl.unit, volume: vol,
      unitPrice: Math.round(calc.total * 100) / 100, sourceType: 'AHSP', ahspCode: tpl.code,
      notes: ahspBreakdownText(tpl, state.prices, vol),
    });
    props.showToast(`AHSP ${tpl.code} ditambahkan ke RAB (${fmtIDR(calc.total * vol)}). Buka tab Proyek & RAB untuk melihatnya.`);
  }

  if (!tpl || !calc) return <div className="card">Belum ada template AHSP. Tambahkan AHSP kustom di bawah.</div>;

  return (
    <>
      <div className="rowflex spread mb16">
        <div>
          <h2 style={{ fontSize: 24 }}>Generator AHSP</h2>
          <p className="muted" style={{ margin: '5px 0 0' }}>Koefisien contoh dapat diedit. Harga komponen mengikuti Pustaka Harga — ubah harga di sana, hitungan AHSP ikut berubah.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowCustom((v) => !v)}><Plus size={16} /> AHSP Kustom Baru</button>
      </div>

      {showCustom && (
        <CustomAhspForm
          prices={state.prices}
          onSave={(t) => { props.onAddTemplate(t); setTplId(t.id); setShowCustom(false); props.showToast(`AHSP kustom ${t.code} dibuat.`); }}
          onCancel={() => setShowCustom(false)}
        />
      )}

      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(300px,1fr))' }}>
        <div className="card">
          <label>Cari AHSP</label>
          <input placeholder="Kode / nama / divisi…" value={q} onChange={(e) => setQ(e.target.value)} />
          <div className="mt8"><label>Bidang / divisi</label>
            <select value={divFilter} onChange={(e) => setDivFilter(e.target.value)}>
              <option>Semua</option>{divisions.map((d) => <option key={d}>{d}</option>)}
            </select>
          </div>
          <div style={{ display: 'grid', gap: 8, marginTop: 12 }}>
            {filtered.map((t) => {
              const c = ahspUnitPrice(t, state.prices);
              return (
                <button
                  key={t.id}
                  className={`card project-card ${t.id === tpl.id ? 'selected' : ''}`}
                  style={{ textAlign: 'left', padding: 12 }}
                  onClick={() => setTplId(t.id)}
                >
                  <div className="small muted">{t.code} · {t.division}</div>
                  <b style={{ fontSize: 14 }}>{t.name}</b>
                  <div className="small muted">{fmtIDR(c.total)} / {t.unit}</div>
                </button>
              );
            })}
            {filtered.length === 0 && <p className="muted small">Tidak ada AHSP yang cocok.</p>}
          </div>
        </div>

        <div style={{ display: 'grid', gap: 16, alignContent: 'start' }}>
          <div className="card">
            <div className="rowflex spread">
              <div>
                <div className="muted small">{tpl.code} · {tpl.division} · satuan {tpl.unit}</div>
                <h3 style={{ fontSize: 18, marginTop: 4 }}>{tpl.name}</h3>
                <p className="muted small" style={{ margin: '4px 0 0' }}>{tpl.description}</p>
              </div>
              {tpl.code.startsWith('AHSP-CUS') && (
                <button className="btn btn-red btn-sm" onClick={() => { if (confirm('Hapus AHSP kustom ini?')) props.onDeleteTemplate(tpl.id); }}><Trash2 size={14} /> Hapus</button>
              )}
            </div>

            <div className="table-wrap mt12">
              <table>
                <thead><tr><th>Jenis</th><th>Komponen</th><th style={{ width: 120 }}>Koefisien</th><th style={{ width: 90 }}>Sat.</th><th style={{ width: 230 }}>Harga (dari pustaka)</th><th className="right" style={{ width: 160 }}>Jumlah</th></tr></thead>
                <tbody>
                  {calc.rows.map(({ c, price, amount }) => (
                    <tr key={c.id}>
                      <td><span className={`pill ${c.type === 'Bahan' ? 'blue' : c.type === 'Upah' ? 'amber' : 'gray'}`}>{c.type}</span></td>
                      <td><input value={c.name} onChange={(e) => props.onUpdateComponent(tpl.id, c.id, { name: e.target.value })} /></td>
                      <td><input type="number" step="any" value={c.coefficient} onChange={(e) => props.onUpdateComponent(tpl.id, c.id, { coefficient: parseNum(e.target.value) })} /></td>
                      <td><input value={c.unit} onChange={(e) => props.onUpdateComponent(tpl.id, c.id, { unit: e.target.value })} /></td>
                      <td>
                        <select
                          value={c.priceId || ''}
                          onChange={(e) => {
                            const pr = state.prices.find((x) => x.id === e.target.value);
                            props.onUpdateComponent(tpl.id, c.id, pr ? { priceId: pr.id, snapshotPrice: pr.price, unit: pr.unit || c.unit } : { priceId: undefined });
                          }}
                        >
                          <option value="">Snapshot: {fmtIDR(price)}</option>
                          {state.prices.filter((p) => p.category === c.type || c.type === 'Alat').map((p) => (
                            <option key={p.id} value={p.id}>{p.name} — {fmtIDR(p.price)}/{p.unit}</option>
                          ))}
                          {c.type !== 'Alat' && state.prices.filter((p) => p.category !== c.type).slice(0, 5).map((p) => (
                            <option key={p.id} value={p.id}>{p.name} — {fmtIDR(p.price)}/{p.unit}</option>
                          ))}
                        </select>
                      </td>
                      <td className="right" style={{ fontWeight: 700 }}>{fmtIDR(amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="grid grid3 mt16">
              <div className="card" style={{ background: '#eff6ff' }}><div className="kpi-label">Bahan</div><div style={{ fontWeight: 900, fontSize: 18 }}>{fmtIDR(calc.bahan)}</div></div>
              <div className="card" style={{ background: '#fffbeb' }}><div className="kpi-label">Upah</div><div style={{ fontWeight: 900, fontSize: 18 }}>{fmtIDR(calc.upah)}</div></div>
              <div className="card" style={{ background: '#f0fdf4' }}><div className="kpi-label">Alat + Total</div><div style={{ fontWeight: 900, fontSize: 18 }}>{fmtIDR(calc.alat)}</div><div className="small">Harga satuan: <b>{fmtIDR(calc.total)}</b> / {tpl.unit}</div></div>
            </div>
          </div>

          <div className="card">
            <h3>Tambahkan ke RAB Proyek</h3>
            <div className="form-grid cols3 mt12">
              <div><label>Proyek tujuan</label>
                <select value={targetProjectId} onChange={(e) => setTargetProjectId(e.target.value)}>
                  {state.projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </div>
              <div><label>Seksi yang ada</label>
                <select value={sectionId} onChange={(e) => { setSectionId(e.target.value); setNewSectionName(''); }}>
                  <option value="">— buat baru di samping —</option>
                  {targetSections.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
              </div>
              <div><label>Atau seksi baru</label><input placeholder="mis. Pekerjaan Struktur" value={newSectionName} onChange={(e) => setNewSectionName(e.target.value)} /></div>
              <div><label>Volume (× satuan AHSP)</label><input type="number" step="any" value={volume} onChange={(e) => setVolume(e.target.value)} /></div>
            </div>
            <div className="rowflex mt12">
              <span className="muted small">Nilai item: <b>{fmtIDR(calc.total * (parseNum(volume) || 0))}</b> — rincian komponen ikut tersimpan sebagai catatan item.</span>
              <button className="btn btn-navy" disabled={!targetProjectId} onClick={() => props.onOpenProject(targetProjectId)}>Buka Proyek &amp; RAB →</button>
              <button className="btn btn-primary" onClick={addToRab}><Plus size={16} /> Tambahkan ke RAB</button>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}

function CustomAhspForm(props: { prices: PriceItem[]; onSave: (t: AhspTemplate) => void; onCancel: () => void }) {
  const [name, setName] = useState('');
  const [unit, setUnit] = useState('m2');
  const [division, setDivision] = useState('Umum');
  const [desc, setDesc] = useState('');
  const [rows, setRows] = useState<Array<{ type: AhspComponent['type']; name: string; unit: string; coefficient: string; priceId: string }>>([
    { type: 'Bahan', name: '', unit: '', coefficient: '1', priceId: '' },
    { type: 'Upah', name: '', unit: 'OH', coefficient: '0.1', priceId: '' },
  ]);

  function save() {
    if (!name.trim()) return;
    const components: AhspComponent[] = rows.filter((r) => r.name.trim()).map((r) => {
      const pr = props.prices.find((x) => x.id === r.priceId);
      return {
        id: uid(), type: r.type, name: r.name.trim(), unit: r.unit || pr?.unit || '',
        coefficient: parseNum(r.coefficient), priceId: pr?.id, snapshotPrice: pr?.price || 0,
      };
    });
    props.onSave({
      id: uid(), code: `AHSP-CUS-${Date.now().toString().slice(-6)}`, name: name.trim(), unit: unit || 'ls',
      division: division || 'Umum', description: desc, components,
    });
  }

  return (
    <div className="card mb16">
      <h3>Buat AHSP Kustom</h3>
      <div className="form-grid cols3 mt12">
        <div><label>Nama pekerjaan *</label><input value={name} onChange={(e) => setName(e.target.value)} placeholder="mis. Pemasangan paving block" /></div>
        <div><label>Satuan hasil</label><input value={unit} onChange={(e) => setUnit(e.target.value)} /></div>
        <div><label>Divisi</label><input list="division-suggestions" value={division} onChange={(e) => setDivision(e.target.value)} /></div>
        <div><label>Keterangan</label><input value={desc} onChange={(e) => setDesc(e.target.value)} /></div>
      </div>
      <div className="mt12" style={{ display: 'grid', gap: 8 }}>
        {rows.map((r, i) => (
          <div key={i} className="form-grid" style={{ gridTemplateColumns: '110px 1fr 90px 110px 1fr 40px' }}>
            <select value={r.type} onChange={(e) => setRows(rows.map((x, j) => j === i ? { ...x, type: e.target.value as any } : x))}>
              <option>Bahan</option><option>Upah</option><option>Alat</option>
            </select>
            <input placeholder="Nama komponen" value={r.name} onChange={(e) => setRows(rows.map((x, j) => j === i ? { ...x, name: e.target.value } : x))} />
            <input type="number" step="any" placeholder="Koef." value={r.coefficient} onChange={(e) => setRows(rows.map((x, j) => j === i ? { ...x, coefficient: e.target.value } : x))} />
            <input placeholder="Satuan" value={r.unit} onChange={(e) => setRows(rows.map((x, j) => j === i ? { ...x, unit: e.target.value } : x))} />
            <select value={r.priceId} onChange={(e) => setRows(rows.map((x, j) => j === i ? { ...x, priceId: e.target.value } : x))}>
              <option value="">Harga manual (0) / pilih pustaka…</option>
              {props.prices.map((p) => <option key={p.id} value={p.id}>{p.category}: {p.name} — {fmtIDR(p.price)}</option>)}
            </select>
            <button className="btn btn-red btn-sm" onClick={() => setRows(rows.filter((_, j) => j !== i))}><Trash2 size={14} /></button>
          </div>
        ))}
      </div>
      <div className="rowflex mt12">
        <button className="btn btn-sm" onClick={() => setRows([...rows, { type: 'Bahan', name: '', unit: '', coefficient: '1', priceId: '' }])}><Plus size={14} /> Komponen</button>
        <button className="btn btn-primary btn-sm" onClick={save}>Simpan AHSP Kustom</button>
        <button className="btn btn-sm" onClick={props.onCancel}>Batal</button>
      </div>
    </div>
  );
}

/* ================= PUSTAKA HARGA ================= */
function PriceView(props: {
  prices: PriceItem[];
  ahspTemplates?: AhspTemplate[];
  onAdd: (d: Omit<PriceItem, 'id'>) => void;
  onUpdate: (id: string, patch: Partial<PriceItem>) => void;
  onDelete: (id: string) => void;
  onBulkAdd: (rows: Array<Omit<PriceItem, 'id'> & { id: string }>) => void;
  onResetPrices: () => void;
  showToast: (m: string, e?: boolean) => void;
}) {
  const [q, setQ] = useState('');
  const [cat, setCat] = useState('Semua');
  const [form, setForm] = useState({ code: '', name: '', unit: 'bh', category: 'Bahan' as PriceItem['category'], price: '0', region: 'Mojokerto / Jatim', source: 'Input manual' });
  const fileRef = useRef<HTMLInputElement>(null);

  const filtered = props.prices.filter((p) =>
    (cat === 'Semua' || p.category === cat) &&
    (!q || `${p.code} ${p.name} ${p.region}`.toLowerCase().includes(q.toLowerCase())),
  );
  const counts = (['Bahan', 'Upah', 'Alat'] as const).map((c) => ({ c, n: props.prices.filter((p) => p.category === c).length }));
  const usageByPrice = new Map<string, number>();
  (props.ahspTemplates || []).forEach((t) => t.components.forEach((c) => { if (c.priceId) usageByPrice.set(c.priceId, (usageByPrice.get(c.priceId) || 0) + 1); }));

  async function onPriceFile(file: File) {
    try {
      const parsed = await parseSpreadsheet(file);
      const cName = guessColumn(parsed.headers, ['nama', 'uraian', 'item']) || parsed.headers[1] || parsed.headers[0];
      const cPrice = guessColumn(parsed.headers, ['harga', 'price']) || parsed.headers[parsed.headers.length - 1];
      const cUnit = guessColumn(parsed.headers, ['satuan', 'sat', 'unit']) || '__none__';
      const cCat = guessColumn(parsed.headers, ['kategori', 'category', 'jenis']) || '__none__';
      const cCode = guessColumn(parsed.headers, ['kode', 'code']) || '__none__';
      const rows = parsed.rows
        .filter((r) => String(r[cName] || '').trim())
        .map((r) => ({
          id: uid(),
          code: String(r[cCode] || '').trim() || `IMP-${Date.now().toString().slice(-5)}-${Math.floor(Math.random() * 999)}`,
          name: String(r[cName]).trim(),
          unit: String(r[cUnit] || 'bh').trim() || 'bh',
          category: (['Bahan', 'Upah', 'Alat'].includes(String(r[cCat] || '')) ? String(r[cCat]) : 'Bahan') as PriceItem['category'],
          price: parseNum(r[cPrice]),
          region: 'Import',
          source: `Import ${file.name}`,
        }));
      if (!rows.length) { props.showToast('Tidak ada baris harga terbaca dari file.', true); return; }
      props.onBulkAdd(rows as any);
    } catch (e: any) {
      props.showToast(`Gagal membaca file: ${e?.message || e}`, true);
    }
  }

  return (
    <>
      <div className="rowflex spread mb16">
        <div>
          <h2 style={{ fontSize: 24 }}>Pustaka Harga</h2>
          <p className="muted" style={{ margin: '5px 0 0' }}>Bahan, upah &amp; alat. Ubah harga di sini → AHSP &amp; item yang mengambil dari pustaka ikut berubah saat dipilih ulang.</p>
        </div>
        <div className="rowflex">
          <button className="btn btn-sm" onClick={() => exportPriceLibrary(props.prices)}><Download size={15} /> Export Pustaka</button>
          <button className="btn btn-sm" onClick={() => props.onResetPrices()}><RefreshCw size={15} /> Pulihkan Contoh Jatim</button>
        </div>
      </div>

      <div className="grid grid3 mb16">
        {counts.map((x) => <div key={x.c} className="card"><div className="kpi-label">{x.c}</div><div className="kpi-num">{x.n}</div></div>)}
      </div>

      <div className="card mb16">
        <h3>Tambah Harga Manual</h3>
        <div className="form-grid cols4 mt12">
          <div><label>Kode</label><input value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} placeholder="BH-…" /></div>
          <div><label>Nama *</label><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
          <div><label>Satuan</label><input value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} /></div>
          <div><label>Kategori</label>
            <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value as PriceItem['category'] })}><option>Bahan</option><option>Upah</option><option>Alat</option></select>
          </div>
          <div><label>Harga (Rp)</label><input type="number" step="any" value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} /></div>
          <div><label>Wilayah</label><input value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} /></div>
          <div><label>Sumber</label><input value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} /></div>
          <div style={{ display: 'flex', alignItems: 'flex-end' }}>
            <button className="btn btn-primary" style={{ width: '100%' }} onClick={() => {
              if (!form.name.trim()) { props.showToast('Nama harga wajib diisi.', true); return; }
              props.onAdd({ code: form.code || `MAN-${Date.now().toString().slice(-6)}`, name: form.name.trim(), unit: form.unit || 'bh', category: form.category, price: parseNum(form.price), region: form.region, source: form.source });
              setForm({ code: '', name: '', unit: 'bh', category: 'Bahan', price: '0', region: 'Mojokerto / Jatim', source: 'Input manual' });
              props.showToast('Harga ditambahkan ke pustaka.');
            }}><Plus size={15} /> Tambah</button>
          </div>
        </div>
        <div className="rowflex mt12">
          <input ref={fileRef} type="file" accept=".xlsx,.xls,.csv" style={{ display: 'none' }} onChange={(e) => { const f = e.target.files?.[0]; if (f) void onPriceFile(f); e.target.value = ''; }} />
          <button className="btn btn-sm" onClick={() => fileRef.current?.click()}><Upload size={15} /> Import Pustaka Excel/CSV</button>
          <span className="muted small">Kolom dikenali: Nama, Harga, Satuan, Kategori, Kode.</span>
        </div>
      </div>

      <div className="form-grid cols2 mb16">
        <div><label>Cari</label><input placeholder="Nama / kode / wilayah…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <div><label>Kategori</label>
          <select value={cat} onChange={(e) => setCat(e.target.value)}><option>Semua</option><option>Bahan</option><option>Upah</option><option>Alat</option></select>
        </div>
      </div>

      <div className="table-wrap">
        <table>
          <thead><tr><th>Kode</th><th>Nama</th><th style={{ width: 86 }}>Sat.</th><th style={{ width: 110 }}>Kategori</th><th style={{ width: 170 }}>Harga</th><th style={{ width: 170 }}>Wilayah / Sumber</th><th style={{ width: 56 }}>Aksi</th></tr></thead>
          <tbody>
            {filtered.map((p) => (
              <tr key={p.id}>
                <td className="muted small">{p.code}</td>
                <td><input value={p.name} onChange={(e) => props.onUpdate(p.id, { name: e.target.value })} /><div className="muted small mt8">{(usageByPrice.get(p.id) || 0) > 0 ? <>Dipakai di <b>{usageByPrice.get(p.id)}</b> komponen AHSP</> : 'Belum dipakai AHSP'}</div></td>
                <td><input value={p.unit} onChange={(e) => props.onUpdate(p.id, { unit: e.target.value })} /></td>
                <td>
                  <select value={p.category} onChange={(e) => props.onUpdate(p.id, { category: e.target.value as PriceItem['category'] })}>
                    <option>Bahan</option><option>Upah</option><option>Alat</option>
                  </select>
                </td>
                <td><input type="number" step="any" value={p.price} onChange={(e) => props.onUpdate(p.id, { price: parseNum(e.target.value) })} /></td>
                <td>
                  <input value={p.region} onChange={(e) => props.onUpdate(p.id, { region: e.target.value })} />
                  <div className="muted small mt8">{p.source}</div>
                </td>
                <td><button className="btn btn-red btn-sm" onClick={() => { if (confirm(`Hapus “${p.name}” dari pustaka?`)) props.onDelete(p.id); }}><Trash2 size={14} /></button></td>
              </tr>
            ))}
            {filtered.length === 0 && <tr><td colSpan={7} className="center muted">Tidak ada harga yang cocok.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}

/* ================= IMPORT BOQ ================= */
function ImportView(props: {
  state: AppState; selectedProjectId: string;
  onImport: (projectId: string, sectionName: string, grouped: Record<string, any[]>) => void;
  showToast: (m: string, e?: boolean) => void;
}) {
  const [headers, setHeaders] = useState<string[]>([]);
  const [rows, setRows] = useState<Record<string, any>[]>([]);
  const [fileName, setFileName] = useState('');
  const [drag, setDrag] = useState(false);
  const [projectId, setProjectId] = useState(props.selectedProjectId || props.state.projects[0]?.id || '');
  const [sectionName, setSectionName] = useState('BoQ Hasil Import');
  const [map, setMap] = useState({ desc: '', unit: '', volume: '', price: '', division: '', code: '' });
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => { if (!projectId && props.state.projects[0]) setProjectId(props.state.projects[0].id); }, [props.state.projects]); // eslint-disable-line

  async function handleFile(file: File) {
    try {
      const parsed = await parseSpreadsheet(file);
      setHeaders(parsed.headers);
      setRows(parsed.rows);
      setFileName(file.name);
      setMap({
        desc: guessColumn(parsed.headers, ['uraian', 'pekerjaan', 'description', 'nama pekerjaan', 'item']) || parsed.headers[0] || '',
        unit: guessColumn(parsed.headers, ['satuan', 'sat', 'unit']) || '',
        volume: guessColumn(parsed.headers, ['volume', 'qty', 'kuantitas']) || '',
        price: guessColumn(parsed.headers, ['harga satuan', 'harga', 'price', 'unit price']) || parsed.headers[parsed.headers.length - 1] || '',
        division: guessColumn(parsed.headers, ['divisi', 'kelompok', 'section', 'tahap']) || '',
        code: guessColumn(parsed.headers, ['kode', 'no', 'code']) || '',
      });
      props.showToast(`File terbaca: ${parsed.rows.length} baris data (${parsed.sheetName}). Periksa pemetaan kolom lalu import.`);
    } catch (e: any) {
      props.showToast(`Gagal membaca file: ${e?.message || e}`, true);
    }
  }

  function doImport() {
    if (!rows.length) { props.showToast('Pilih file BoQ dulu (Excel/CSV).', true); return; }
    if (!projectId) { props.showToast('Pilih proyek tujuan.', true); return; }
    if (!map.desc) { props.showToast('Kolom uraian belum dipilih.', true); return; }
    const grouped: Record<string, any[]> = {};
    let skipped = 0;
    rows.forEach((r, idx) => {
      const desc = String(r[map.desc] || '').trim();
      if (!desc) { skipped += 1; return; }
      const sec = map.division ? (String(r[map.division] || '').trim() || sectionName || 'BoQ Hasil Import') : (sectionName.trim() || 'BoQ Hasil Import');
      const item = {
        code: map.code ? String(r[map.code] || '').trim() : '',
        description: desc,
        unit: map.unit ? (String(r[map.unit] || '').trim() || 'ls') : 'ls',
        volume: map.volume ? parseNum(r[map.volume]) : 0,
        unitPrice: map.price ? parseNum(r[map.price]) : 0,
        sourceType: 'Import Excel' as SourceType,
        notes: `Import dari ${fileName} baris ${idx + 2}`,
        order: idx,
      };
      (grouped[sec] ||= []).push(item);
    });
    if (skipped) props.showToast(`${skipped} baris kosong/uraian kosong dilewati.`);
    props.onImport(projectId, sectionName, grouped);
  }

  const colSelect = (label: string, keyName: keyof typeof map) => (
    <div>
      <label>{label}</label>
      <select value={(map as any)[keyName]} onChange={(e) => setMap({ ...map, [keyName]: e.target.value })}>
        <option value="">— tidak digunakan —</option>
        {headers.map((h) => <option key={h} value={h}>{h}</option>)}
      </select>
    </div>
  );

  const validCount = rows.filter((r) => String(r[map.desc] || '').trim()).length;

  return (
    <>
      <h2 style={{ fontSize: 24 }} className="mb16">Import BoQ dari Excel / CSV</h2>
      <p className="muted" style={{ marginTop: -6 }}>Unggah BoQ/RAB yang sudah ada → petakan kolom → masukkan sebagai item RAB. Kolom jumlah/total di file akan dihitung ulang dari volume × harga satuan.</p>

      <div className="grid grid2 mt16">
        <div className="card">
          <h3>1 · Pilih File</h3>
          <div
            className={`dropzone mt12 ${drag ? 'drag' : ''}`}
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files?.[0]; if (f) void handleFile(f); }}
          >
            <Upload size={34} style={{ color: '#94a3b8' }} />
            <p style={{ margin: '10px 0 4px', fontWeight: 800 }}>Seret file ke sini atau pilih file</p>
            <p className="muted small">.xlsx · .xls · .csv — sheet pertama yang dibaca</p>
            <input ref={fileRef} type="file" accept=".xlsx,.xls,.csv" style={{ display: 'none' }} onChange={(e) => { const f = e.target.files?.[0]; if (f) void handleFile(f); e.target.value = ''; }} />
            <button className="btn btn-navy btn-sm mt8" onClick={() => fileRef.current?.click()}>Pilih File…</button>
            {fileName && <div className="small mt8" style={{ fontWeight: 700 }}>{fileName} · {rows.length} baris</div>}
          </div>
          <div className="rowflex mt12">
            <button className="btn btn-sm" onClick={downloadBoqTemplate}><Download size={15} /> Unduh Template BoQ (.xlsx)</button>
          </div>
          <div className="notice blue mt12">
            Format ideal: <b>Kode | Divisi/Kelompok | Uraian Pekerjaan | Satuan | Volume | Harga Satuan</b>. Pemetaan kolom dikenali otomatis dan bisa diubah manual.
          </div>
        </div>

        <div className="card">
          <h3>2 · Tujuan &amp; Pemetaan Kolom</h3>
          <div className="form-grid cols2 mt12">
            <div><label>Proyek tujuan</label>
              <select value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                <option value="">— pilih proyek —</option>
                {props.state.projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </div>
            <div><label>Nama seksi (bila tak ada kolom divisi)</label><input value={sectionName} onChange={(e) => setSectionName(e.target.value)} /></div>
            {colSelect('Kolom uraian *', 'desc')}
            {colSelect('Kolom volume', 'volume')}
            {colSelect('Kolom harga satuan', 'price')}
            {colSelect('Kolom satuan', 'unit')}
            {colSelect('Kolom divisi / kelompok', 'division')}
            {colSelect('Kolom kode / no', 'code')}
          </div>
          <div className="rowflex mt16">
            <button className="btn btn-primary" disabled={!rows.length || !validCount} onClick={doImport}>
              <Upload size={16} /> Import {validCount ? `${validCount} item` : ''} ke RAB
            </button>
            <span className="muted small">Item hasil import bisa disunting lagi di tab Proyek &amp; RAB.</span>
          </div>
        </div>
      </div>

      {rows.length > 0 && (
        <div className="card mt16">
          <h3>Pratinjau ({rows.length} baris — menampilkan 10 pertama)</h3>
          <div className="table-wrap mt12">
            <table>
              <thead><tr>{headers.map((h) => <th key={h}>{h}</th>)}</tr></thead>
              <tbody>
                {rows.slice(0, 10).map((r, i) => (
                  <tr key={i}>{headers.map((h) => <td key={h}>{String(r[h] ?? '')}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </>
  );
}

/* ================= MODAL ================= */
function ProjectFormModal(props: { onClose: () => void; onSave: (d: Omit<Project, 'id' | 'createdAt'>) => void }) {
  const [f, setF] = useState({
    code: '', name: '', location: 'Mojokerto, Jawa Timur', clientName: '', fundingSource: '',
    fiscalYear: 2026, status: 'Perencanaan' as ProjectStatus, targetSegment: 'Semua' as TargetSegment,
    ppnRate: 11, serviceRate: 0, contingencyRate: 5, makerName: '', checkerName: '', approverName: '', description: '',
  });
  return (
    <div className="modal-backdrop" onClick={props.onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="rowflex spread"><h3 style={{ fontSize: 19 }}>Proyek Baru</h3><button className="btn btn-ghost btn-sm" onClick={props.onClose}><X size={18} /></button></div>
        <div className="form-grid cols2 mt16">
          <div><label>Nama proyek *</label><input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="mis. Pembangunan Gedung …" /></div>
          <div><label>Kode</label><input value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} placeholder="RAB-2026-###" /></div>
          <div><label>Lokasi</label><input value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} /></div>
          <div><label>Pemilik / Pengguna Anggaran</label><input value={f.clientName} onChange={(e) => setF({ ...f, clientName: e.target.value })} /></div>
          <div><label>Sumber dana</label><input value={f.fundingSource} onChange={(e) => setF({ ...f, fundingSource: e.target.value })} /></div>
          <div><label>Tahun</label><input type="number" value={f.fiscalYear} onChange={(e) => setF({ ...f, fiscalYear: parseNum(e.target.value) })} /></div>
          <div><label>Status</label><select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value as ProjectStatus })}>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select></div>
          <div><label>Segmen pengguna</label><select value={f.targetSegment} onChange={(e) => setF({ ...f, targetSegment: e.target.value as TargetSegment })}>{SEGMENTS.map((s) => <option key={s}>{s}</option>)}</select></div>
          <div><label>PPN (%)</label><input type="number" step="0.01" value={f.ppnRate} onChange={(e) => setF({ ...f, ppnRate: parseNum(e.target.value) })} /></div>
          <div><label>Jasa (%)</label><input type="number" step="0.01" value={f.serviceRate} onChange={(e) => setF({ ...f, serviceRate: parseNum(e.target.value) })} /></div>
          <div><label>Cadangan (%)</label><input type="number" step="0.01" value={f.contingencyRate} onChange={(e) => setF({ ...f, contingencyRate: parseNum(e.target.value) })} /></div>
          <div><label>Keterangan</label><input value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></div>
        </div>
        <div className="rowflex mt16 spread">
          <span className="muted small">Setelah dibuat, tambahkan seksi &amp; item — atau pakai template BoQ / import Excel.</span>
          <button className="btn btn-primary" disabled={!f.name.trim()} onClick={() => props.onSave(f)}>Buat Proyek</button>
        </div>
      </div>
    </div>
  );
}

function AuthModal(props: { onClose: () => void; onDone: (email: string) => void }) {
  const [mode, setMode] = useState<'in' | 'up'>('in');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  async function submit() {
    if (!supabase) { setErr('Supabase tidak terkonfigurasi.'); return; }
    setBusy(true); setErr('');
    try {
      if (mode === 'in') {
        const { data, error } = await supabase.auth.signInWithPassword({ email, password });
        if (error) throw error;
        props.onDone(data.user?.email || email);
      } else {
        const { data, error } = await supabase.auth.signUp({ email, password });
        if (error) throw error;
        if (data.session) props.onDone(data.user?.email || email);
        else props.onDone(email);
      }
    } catch (e: any) {
      setErr(e?.message || 'Gagal masuk/daftar.');
    } finally { setBusy(false); }
  }

  return (
    <div className="modal-backdrop" onClick={props.onClose}>
      <div className="modal" style={{ maxWidth: 440 }} onClick={(e) => e.stopPropagation()}>
        <div className="rowflex spread"><h3>{mode === 'in' ? 'Masuk ke AUTOGEN-RAB' : 'Daftar Akun Baru'}</h3><button className="btn btn-ghost btn-sm" onClick={props.onClose}><X size={18} /></button></div>
        <p className="muted small mt8">Login Supabase bersifat opsional — aplikasi tetap dapat dipakai penuh dalam mode lokal (data browser) sebelum login.</p>
        <div className="form-grid mt12">
          <div><label>Email</label><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="nama@email.id" /></div>
          <div><label>Kata sandi</label><input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" /></div>
        </div>
        {err && <div className="notice amber mt12"><AlertTriangle size={15} style={{ verticalAlign: -2 }} /> {err}</div>}
        <button className="btn btn-primary mt16" style={{ width: '100%' }} disabled={busy || !email || !password} onClick={submit}>
          {busy ? 'Memproses…' : mode === 'in' ? 'Masuk' : 'Daftar & Masuk'}
        </button>
        <button className="btn btn-ghost btn-sm mt8" style={{ width: '100%' }} onClick={() => setMode(mode === 'in' ? 'up' : 'in')}>
          {mode === 'in' ? 'Belum punya akun? Daftar di sini' : 'Sudah punya akun? Masuk di sini'}
        </button>
      </div>
    </div>
  );
}

/* ================= AREA CETAK ================= */
function PrintArea(props: { project: Project; sections: AppState['sections']; items: RabItem[] }) {
  const { project } = props;
  const recap = computeRecap(project, props.sections, props.items.filter((i) => i.projectId === project.id));
  let counter = 0;
  return (
    <div id="print-area">
      <h1>RENCANA ANGGARAN BIAYA</h1>
      <h2>( {project.name} )</h2>
      <table className="kop"><tbody>
        <tr><td style={{ width: 170 }}>Nama Proyek</td><td>: {project.name}</td></tr>
        <tr><td>Lokasi</td><td>: {project.location}</td></tr>
        <tr><td>Pemilik / Pengguna Anggaran</td><td>: {project.clientName}</td></tr>
        <tr><td>Sumber Dana</td><td>: {project.fundingSource}</td></tr>
        <tr><td>Tahun Anggaran</td><td>: {project.fiscalYear}</td></tr>
      </tbody></table>
      <table>
        <thead><tr>
          <th style={{ width: 36 }}>No.</th><th>Uraian Pekerjaan</th><th style={{ width: 60 }}>Sat.</th>
          <th style={{ width: 90 }}>Volume</th><th style={{ width: 130 }}>Harga Satuan (Rp)</th><th style={{ width: 150 }}>Jumlah (Rp)</th>
        </tr></thead>
        <tbody>
          {recap.bySection.map((g) => (
            <Fragment key={g.section.id}>
              <tr><td>{g.section.name}</td><td colSpan={4} /><td className="right">{fmtInt(g.subtotal)}</td></tr>
              {g.items.map((it) => {
                counter += 1;
                return (
                  <tr key={it.id}>
                    <td className="center">{counter}</td><td>{it.description}</td><td className="center">{it.unit}</td>
                    <td className="right">{fmtNum(it.volume)}</td><td className="right">{fmtInt(it.unitPrice)}</td><td className="right">{fmtInt(itemAmount(it))}</td>
                  </tr>
                );
              })}
            </Fragment>
          ))}
        </tbody>
      </table>
      <table style={{ marginTop: 12, width: '55%', marginLeft: 'auto' }}>
        <tbody>
          <tr><td>Subtotal</td><td className="right" style={{ width: 160 }}>{fmtInt(recap.subtotal)}</td></tr>
          {project.serviceRate !== 0 && <tr><td>Jasa / keuntungan ({fmtNum(project.serviceRate)}%)</td><td className="right">{fmtInt(recap.service)}</td></tr>}
          {project.contingencyRate !== 0 && <tr><td>Cadangan ({fmtNum(project.contingencyRate)}%)</td><td className="right">{fmtInt(recap.contingency)}</td></tr>}
          <tr><td>Dasar PPN</td><td className="right">{fmtInt(recap.ppnBase)}</td></tr>
          <tr><td>PPN ({fmtNum(project.ppnRate)}%)</td><td className="right">{fmtInt(recap.ppn)}</td></tr>
          <tr><td><b>TOTAL RAB</b></td><td className="right"><b>{fmtInt(recap.total)}</b></td></tr>
        </tbody>
      </table>
      <p style={{ marginTop: 14 }}><b>Terbilang: {terbilangRupiah(recap.total)}</b></p>
      <div className="signatures">
        <div>Dibuat oleh<div className="line">({project.makerName || '…………………'})</div></div>
        <div>Diperiksa oleh<div className="line">({project.checkerName || '…………………'})</div></div>
        <div>Disetujui oleh<div className="line">({project.approverName || '…………………'})</div></div>
      </div>
      <p style={{ marginTop: 18, fontSize: 10 }} className="muted">Dicetak dari AUTOGEN-RAB — {slug(project.name)} · Periksa kembali volume, harga, dan ketentuan PPN/jasa sebelum digunakan resmi.</p>
    </div>
  );
}

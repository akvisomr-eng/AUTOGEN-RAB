import { useEffect, useRef, useState } from 'react';
import {
  MousePointer2, Minus, Square, DoorOpen, AppWindow, Magnet, LayoutGrid,
  ZoomIn, ZoomOut, Maximize, Trash2, Download,
} from 'lucide-react';
import type { DesignProject, DesignSelection, DesignWall } from '../lib/types';
import {
  designBounds, openingCenter, nearestOnWalls, roomArea, snapVal, wallLen, FLOOR_COLORS,
} from '../lib/designMath';
import { uid } from '../lib/utils';

type Tool = 'select' | 'wall' | 'room' | 'pintu' | 'jendela';
type Drag =
  | { kind: 'wall-move'; id: string; start: { x: number; y: number }; orig: DesignWall }
  | { kind: 'wall-end'; id: string; end: 'a' | 'b' }
  | { kind: 'room-move'; id: string; start: { x: number; y: number }; origX: number; origY: number }
  | { kind: 'opening-move'; id: string; wallId: string }
  | null;

export default function Design2D(props: {
  design: DesignProject;
  onChange: (d: DesignProject) => void;
  selection: DesignSelection;
  onSelectionChange: (s: DesignSelection) => void;
}) {
  const { design, onChange, selection, onSelectionChange } = props;
  const [tool, setTool] = useState<Tool>('select');
  const [snapOn, setSnapOn] = useState(true);
  const [gridOn, setGridOn] = useState(true);
  const [zoom, setZoom] = useState(1);
  const [hover, setHover] = useState<{ x: number; y: number } | null>(null);
  const [wallStart, setWallStart] = useState<{ x: number; y: number } | null>(null);
  const [roomDraw, setRoomDraw] = useState<{ x1: number; y1: number; x2: number; y2: number } | null>(null);
  const dragRef = useRef<Drag>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  const bounds = designBounds(design, 1.4);
  const cx = (bounds.minX + bounds.maxX) / 2;
  const cy = (bounds.minY + bounds.maxY) / 2;
  const vbW = Math.max(2, bounds.w / zoom);
  const vbH = Math.max(2, bounds.h / zoom);
  const vbX = cx - vbW / 2;
  const vbY = cy - vbH / 2;
  const fs = Math.max(0.16, vbW * 0.024);
  const actual = designBounds(design, 0);

  function getPos(e: React.PointerEvent): { x: number; y: number } {
    const svg = svgRef.current;
    if (!svg) return { x: 0, y: 0 };
    const rect = svg.getBoundingClientRect();
    const x = vbX + ((e.clientX - rect.left) / rect.width) * vbW;
    const y = vbY + ((e.clientY - rect.top) / rect.height) * vbH;
    return { x, y };
  }
  const snapped = (p: { x: number; y: number }) => ({ x: snapVal(p.x, snapOn), y: snapVal(p.y, snapOn) });

  function patch(partial: Partial<DesignProject>) { onChange({ ...design, ...partial }); }

  function deleteSelection() {
    if (!selection) return;
    if (selection.kind === 'wall') {
      patch({
        walls: design.walls.filter((w) => w.id !== selection.id),
        openings: design.openings.filter((o) => o.wallId !== selection.id),
      });
    } else if (selection.kind === 'room') {
      patch({ rooms: design.rooms.filter((r) => r.id !== selection.id) });
    } else {
      patch({ openings: design.openings.filter((o) => o.id !== selection.id) });
    }
    onSelectionChange(null);
  }

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t && ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName)) return;
      if ((e.key === 'Delete' || e.key === 'Backspace') && selection) { e.preventDefault(); deleteSelection(); }
      if (e.key === 'Escape') { setWallStart(null); setRoomDraw(null); onSelectionChange(null); }
    };
    window.addEventListener('keydown', h);
    return () => window.removeEventListener('keydown', h);
  });

  function onPointerDown(e: React.PointerEvent) {
    const raw = getPos(e);
    const pos = snapped(raw);
    if (tool === 'wall') {
      if (!wallStart) { setWallStart(pos); onSelectionChange(null); return; }
      const len = Math.hypot(pos.x - wallStart.x, pos.y - wallStart.y);
      if (len < 0.1) { setWallStart(null); return; }
      const wall: DesignWall = { id: uid(), x1: wallStart.x, y1: wallStart.y, x2: pos.x, y2: pos.y, thickness: 0.15 };
      patch({ walls: [...design.walls, wall] });
      onSelectionChange({ kind: 'wall', id: wall.id });
      setWallStart(pos); // lanjutkan menggambar berantai setelah titik ini
    } else if (tool === 'room') {
      setRoomDraw({ x1: pos.x, y1: pos.y, x2: pos.x, y2: pos.y });
    } else if (tool === 'pintu' || tool === 'jendela') {
      const found = nearestOnWalls(design.walls, raw.x, raw.y);
      const threshold = Math.max(0.7, vbW * 0.035);
      if (!found || found.dist > threshold) return;
      const opening = tool === 'pintu'
        ? { id: uid(), wallId: found.wall.id, type: 'pintu' as const, t: Math.round(found.t * 100) / 100, width: 0.9, height: 2.1, sill: 0 }
        : { id: uid(), wallId: found.wall.id, type: 'jendela' as const, t: Math.round(found.t * 100) / 100, width: 1.2, height: 1.2, sill: 0.9 };
      patch({ openings: [...design.openings, opening] });
      onSelectionChange({ kind: 'opening', id: opening.id });
      setTool('select');
    } else {
      onSelectionChange(null);
    }
  }

  function onPointerMove(e: React.PointerEvent) {
    const raw = getPos(e);
    const pos = snapped(raw);
    setHover(pos);
    const drag = dragRef.current;
    if (roomDraw && tool === 'room') {
      setRoomDraw({ ...roomDraw, x2: pos.x, y2: pos.y });
      return;
    }
    if (!drag) return;
    if (drag.kind === 'wall-move') {
      const dx = snapVal(pos.x - drag.start.x, snapOn);
      const dy = snapVal(pos.y - drag.start.y, snapOn);
      patch({ walls: design.walls.map((w) => w.id === drag.id ? { ...w, x1: drag.orig.x1 + dx, y1: drag.orig.y1 + dy, x2: drag.orig.x2 + dx, y2: drag.orig.y2 + dy } : w) });
    } else if (drag.kind === 'wall-end') {
      patch({ walls: design.walls.map((w) => {
        if (w.id !== drag.id) return w;
        return drag.end === 'a' ? { ...w, x1: pos.x, y1: pos.y } : { ...w, x2: pos.x, y2: pos.y };
      }) });
    } else if (drag.kind === 'room-move') {
      const dx = snapVal(pos.x - drag.start.x, snapOn);
      const dy = snapVal(pos.y - drag.start.y, snapOn);
      patch({ rooms: design.rooms.map((r) => r.id === drag.id ? { ...r, x: drag.origX + dx, y: drag.origY + dy } : r) });
    } else if (drag.kind === 'opening-move') {
      const wall = design.walls.find((w) => w.id === drag.wallId);
      if (!wall) return;
      const found = nearestOnWalls([wall], raw.x, raw.y);
      if (!found) return;
      patch({ openings: design.openings.map((o) => o.id === drag.id ? { ...o, t: Math.round(found.t * 1000) / 1000 } : o) });
    }
  }

  function onPointerUp() {
    if (roomDraw && tool === 'room') {
      const x = Math.min(roomDraw.x1, roomDraw.x2), y = Math.min(roomDraw.y1, roomDraw.y2);
      const w = Math.abs(roomDraw.x2 - roomDraw.x1), h = Math.abs(roomDraw.y2 - roomDraw.y1);
      if (w >= 0.3 && h >= 0.3) {
        const room = { id: uid(), name: `Ruangan ${design.rooms.length + 1}`, x, y, w, h, floorType: 'Keramik' };
        patch({ rooms: [...design.rooms, room] });
        onSelectionChange({ kind: 'room', id: room.id });
        setTool('select');
      }
      setRoomDraw(null);
    }
    dragRef.current = null;
  }

  function downloadSvg() {
    const svg = svgRef.current;
    if (!svg) return;
    const clone = svg.cloneNode(true) as SVGSVGElement;
    clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    const blob = new Blob([new XMLSerializer().serializeToString(clone)], { type: 'image/svg+xml' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = `${design.name.replace(/[^a-z0-9]+/gi, '-').toLowerCase()}-denah.svg`;
    a.click(); URL.revokeObjectURL(url);
  }

  const selWall = selection?.kind === 'wall' ? design.walls.find((w) => w.id === selection.id) : undefined;
  const toolBtn = (id: Tool, label: string, Icon: any) => (
    <button key={id} className={`btn btn-sm ${tool === id ? 'btn-primary' : ''}`} onClick={() => { setTool(id); setWallStart(null); setRoomDraw(null); }}>
      <Icon size={15} /> {label}
    </button>
  );

  const hints: Record<Tool, string> = {
    select: 'Klik dinding/ruangan/bukaan untuk memilih, lalu seret untuk memindahkan. Titik ujung dinding bisa diseret. Tekan Delete untuk menghapus.',
    wall: wallStart ? `Titik pertama terkunci (${wallStart.x.toFixed(2)}, ${wallStart.y.toFixed(2)}) — klik titik kedua. Klik berantai untuk sambungan, Esc untuk berhenti.` : 'Klik titik awal dinding, lalu klik titik akhirnya (terkunci ke grid).',
    room: 'Klik dan seret untuk membuat kotak ruangan, lalu lepaskan.',
    pintu: 'Klik di dekat dinding untuk menaruh pintu (lebar 0,90 m, tinggi 2,10 m — bisa diubah di panel properti).',
    jendela: 'Klik di dekat dinding untuk menaruh jendela (1,20 × 1,20 m, ambang 0,90 m — bisa diubah di panel properti).',
  };

  const gridLinesV: number[] = [];
  for (let x = Math.ceil(actual.minX); x <= actual.maxX; x += 1) gridLinesV.push(x);
  const gridLinesH: number[] = [];
  for (let y = Math.ceil(actual.minY); y <= actual.maxY; y += 1) gridLinesH.push(y);

  return (
    <div>
      <div className="rowflex mb8" style={{ gap: 6 }}>
        {toolBtn('select', 'Pilih', MousePointer2)}
        {toolBtn('wall', 'Dinding', Minus)}
        {toolBtn('room', 'Ruangan', Square)}
        {toolBtn('pintu', 'Pintu', DoorOpen)}
        {toolBtn('jendela', 'Jendela', AppWindow)}
        <span style={{ width: 8 }} />
        <button className={`btn btn-sm ${snapOn ? 'btn-navy' : ''}`} onClick={() => setSnapOn((v) => !v)} title="Kunci ke grid 0,25 m"><Magnet size={15} /> Snap 0,25</button>
        <button className={`btn btn-sm ${gridOn ? 'btn-navy' : ''}`} onClick={() => setGridOn((v) => !v)}><LayoutGrid size={15} /> Grid</button>
        <span style={{ width: 8 }} />
        <button className="btn btn-sm" onClick={() => setZoom((z) => Math.max(0.5, +(z - 0.25).toFixed(2)))}><ZoomOut size={15} /></button>
        <button className="btn btn-sm" onClick={() => setZoom((z) => Math.min(3, +(z + 0.25).toFixed(2)))}><ZoomIn size={15} /></button>
        <button className="btn btn-sm" onClick={() => setZoom(1)}><Maximize size={15} /> Pas</button>
        <button className="btn btn-sm" onClick={downloadSvg}><Download size={15} /> SVG</button>
        <button className="btn btn-red btn-sm" disabled={!selection} onClick={deleteSelection}><Trash2 size={15} /> Hapus</button>
      </div>
      <p className="muted small" style={{ margin: '2px 0 8px' }}>{hints[tool]}{hover && tool !== 'select' ? ` · Posisi: ${hover.x.toFixed(2)}, ${hover.y.toFixed(2)} m` : ''}</p>

      <div className="design-canvas-wrap">
        <svg
          ref={svgRef}
          viewBox={`${vbX} ${vbY} ${vbW} ${vbH}`}
          style={{ width: '100%', height: 'auto', aspectRatio: `${vbW}/${vbH}`, cursor: tool === 'select' ? 'default' : 'crosshair', touchAction: 'none', display: 'block' }}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerLeave={() => { setHover(null); }}
        >
          <defs>
            <pattern id="dgrid" width="1" height="1" patternUnits="userSpaceOnUse">
              <path d="M 1 0 H 0 V 1" fill="none" stroke="#e2e8f0" strokeWidth={vbW * 0.0012} />
            </pattern>
          </defs>
          <rect x={vbX} y={vbY} width={vbW} height={vbH} fill="#fcfdff" />
          {gridOn && <rect x={actual.minX} y={actual.minY} width={actual.w} height={actual.h} fill="url(#dgrid)" />}

          {/* label grid bawah & kiri */}
          {gridOn && gridLinesV.map((x) => (
            <text key={`gx${x}`} x={x} y={actual.maxY + fs * 2.1} fontSize={fs * 0.62} fill="#94a3b8" textAnchor="middle">{x}</text>
          ))}
          {gridOn && gridLinesH.map((y) => (
            <text key={`gy${y}`} x={actual.minX - fs * 0.55} y={y + fs * 0.22} fontSize={fs * 0.62} fill="#94a3b8" textAnchor="end">{y}</text>
          ))}

          {/* ruangan */}
          {design.rooms.map((r) => {
            const sel = selection?.kind === 'room' && selection.id === r.id;
            return (
              <g key={r.id}>
                <rect
                  x={r.x} y={r.y} width={r.w} height={r.h}
                  fill={FLOOR_COLORS[r.floorType] || '#dbeafe'} fillOpacity={0.55}
                  stroke={sel ? '#f59e0b' : '#64748b'} strokeWidth={sel ? fs * 0.16 : fs * 0.07}
                  strokeDasharray={sel ? undefined : `${fs * 0.5} ${fs * 0.32}`}
                  style={{ cursor: tool === 'select' ? 'grab' : 'crosshair' }}
                  onPointerDown={(e) => {
                    if (tool !== 'select') return;
                    e.stopPropagation();
                    const p = getPos(e);
                    onSelectionChange({ kind: 'room', id: r.id });
                    dragRef.current = { kind: 'room-move', id: r.id, start: p, origX: r.x, origY: r.y };
                  }}
                />
                <text x={r.x + r.w / 2} y={r.y + r.h / 2 - fs * 0.35} fontSize={fs} fontWeight={700} fill="#1e293b" textAnchor="middle" pointerEvents="none">{r.name}</text>
                <text x={r.x + r.w / 2} y={r.y + r.h / 2 + fs * 0.55} fontSize={fs * 0.72} fill="#475569" textAnchor="middle" pointerEvents="none">
                  {r.w.toFixed(2)} × {r.h.toFixed(2)} m · {roomArea(r).toFixed(2)} m²
                </text>
              </g>
            );
          })}

          {/* dinding */}
          {design.walls.map((w) => {
            const sel = selection?.kind === 'wall' && selection.id === w.id;
            const hitW = Math.max(w.thickness * 2.4, vbW * 0.014);
            return (
              <g key={w.id}>
                {sel && <line x1={w.x1} y1={w.y1} x2={w.x2} y2={w.y2} stroke="#f59e0b" strokeWidth={hitW} strokeLinecap="square" opacity={0.45} />}
                <line x1={w.x1} y1={w.y1} x2={w.x2} y2={w.y2} stroke="#334155" strokeWidth={w.thickness} strokeLinecap="square" pointerEvents="none" />
                <line x1={w.x1} y1={w.y1} x2={w.x2} y2={w.y2} stroke="#f8fafc" strokeWidth={Math.max(0.02, w.thickness * 0.42)} strokeLinecap="square" pointerEvents="none" />
                <line
                  x1={w.x1} y1={w.y1} x2={w.x2} y2={w.y2} stroke="transparent" strokeWidth={hitW}
                  style={{ cursor: tool === 'select' ? 'grab' : 'crosshair' }}
                  onPointerDown={(e) => {
                    if (tool !== 'select') return;
                    e.stopPropagation();
                    const p = getPos(e);
                    onSelectionChange({ kind: 'wall', id: w.id });
                    dragRef.current = { kind: 'wall-move', id: w.id, start: p, orig: w };
                  }}
                />
                {sel && (
                  <>
                    <circle cx={w.x1} cy={w.y1} r={Math.max(0.09, vbW * 0.009)} fill="#fff" stroke="#b45309" strokeWidth={fs * 0.12}
                      style={{ cursor: 'grab' }}
                      onPointerDown={(e) => { e.stopPropagation(); dragRef.current = { kind: 'wall-end', id: w.id, end: 'a' }; }} />
                    <circle cx={w.x2} cy={w.y2} r={Math.max(0.09, vbW * 0.009)} fill="#fff" stroke="#b45309" strokeWidth={fs * 0.12}
                      style={{ cursor: 'grab' }}
                      onPointerDown={(e) => { e.stopPropagation(); dragRef.current = { kind: 'wall-end', id: w.id, end: 'b' }; }} />
                  </>
                )}
              </g>
            );
          })}

          {/* bukaan */}
          {design.openings.map((o) => {
            const wall = design.walls.find((w) => w.id === o.wallId);
            if (!wall) return null;
            const c = openingCenter(wall, o);
            const sel = selection?.kind === 'opening' && selection.id === o.id;
            const th = wall.thickness;
            return (
              <g
                key={o.id}
                transform={`translate(${c.x} ${c.y}) rotate(${c.angleDeg})`}
                style={{ cursor: tool === 'select' ? 'grab' : 'crosshair' }}
                onPointerDown={(e) => {
                  if (tool !== 'select') return;
                  e.stopPropagation();
                  onSelectionChange({ kind: 'opening', id: o.id });
                  dragRef.current = { kind: 'opening-move', id: o.id, wallId: wall.id };
                }}
              >
                {sel && <rect x={-o.width / 2 - 0.07} y={-(th / 2 + 0.11)} width={o.width + 0.14} height={th + 0.22} fill="none" stroke="#f59e0b" strokeWidth={Math.max(0.03, fs * 0.12)} strokeDasharray={`${fs * 0.4} ${fs * 0.25}`} />}
                <rect x={-o.width / 2} y={-(th / 2 + 0.045)} width={o.width} height={th + 0.09} fill="#ffffff" />
                {o.type === 'pintu' ? (
                  <>
                    <path d={`M ${-o.width / 2} ${-o.width * 0.72} A ${o.width} ${o.width} 0 0 1 ${-o.width / 2 + o.width} 0`} fill="none" stroke="#93c5fd" strokeWidth={Math.max(0.02, fs * 0.08)} strokeDasharray={`${fs * 0.3} ${fs * 0.2}`} />
                    <line x1={-o.width / 2} y1={0} x2={-o.width / 2 + o.width * 0.28} y2={-o.width * 0.68} stroke="#1d4ed8" strokeWidth={Math.max(0.03, fs * 0.13)} />
                    <circle cx={-o.width / 2 + o.width * 0.22} cy={-o.width * 0.55} r={Math.max(0.035, fs * 0.2)} fill="#1d4ed8" />
                  </>
                ) : (
                  <>
                    <line x1={-o.width / 2} y1={-th / 4} x2={o.width / 2} y2={-th / 4} stroke="#334155" strokeWidth={Math.max(0.03, fs * 0.12)} />
                    <line x1={-o.width / 2} y1={th / 4} x2={o.width / 2} y2={th / 4} stroke="#334155" strokeWidth={Math.max(0.03, fs * 0.12)} />
                    <line x1={0} y1={-(th / 2)} x2={0} y2={th / 2} stroke="#64748b" strokeWidth={Math.max(0.02, fs * 0.09)} />
                  </>
                )}
              </g>
            );
          })}

          {/* pratinjau */}
          {tool === 'wall' && wallStart && hover && (
            <line x1={wallStart.x} y1={wallStart.y} x2={hover.x} y2={hover.y} stroke="#f59e0b" strokeWidth={0.13} strokeDasharray={`${fs * 0.6} ${fs * 0.35}`} pointerEvents="none" />
          )}
          {tool === 'room' && roomDraw && (
            <rect x={Math.min(roomDraw.x1, roomDraw.x2)} y={Math.min(roomDraw.y1, roomDraw.y2)}
              width={Math.abs(roomDraw.x2 - roomDraw.x1)} height={Math.abs(roomDraw.y2 - roomDraw.y1)}
              fill="#f59e0b" fillOpacity={0.18} stroke="#f59e0b" strokeWidth={fs * 0.1} strokeDasharray={`${fs * 0.5} ${fs * 0.3}`} pointerEvents="none" />
          )}

          {/* dimensi total */}
          {design.walls.length > 0 && (
            <>
              <line x1={actual.minX} y1={actual.maxY + fs * 1.1} x2={actual.maxX} y2={actual.maxY + fs * 1.1} stroke="#475569" strokeWidth={fs * 0.07} />
              <line x1={actual.minX} y1={actual.maxY + fs * 0.8} x2={actual.minX} y2={actual.maxY + fs * 1.4} stroke="#475569" strokeWidth={fs * 0.07} />
              <line x1={actual.maxX} y1={actual.maxY + fs * 0.8} x2={actual.maxX} y2={actual.maxY + fs * 1.4} stroke="#475569" strokeWidth={fs * 0.07} />
              <text x={(actual.minX + actual.maxX) / 2} y={actual.maxY + fs * 0.95} fontSize={fs * 0.85} fontWeight={700} fill="#334155" textAnchor="middle">
                {actual.w.toFixed(2)} m
              </text>
              <line x1={actual.minX - fs * 1.1} y1={actual.minY} x2={actual.minX - fs * 1.1} y2={actual.maxY} stroke="#475569" strokeWidth={fs * 0.07} />
              <line x1={actual.minX - fs * 1.4} y1={actual.minY} x2={actual.minX - fs * 0.8} y2={actual.minY} stroke="#475569" strokeWidth={fs * 0.07} />
              <line x1={actual.minX - fs * 1.4} y1={actual.maxY} x2={actual.minX - fs * 0.8} y2={actual.maxY} stroke="#475569" strokeWidth={fs * 0.07} />
              <text x={actual.minX - fs * 1.35} y={(actual.minY + actual.maxY) / 2} fontSize={fs * 0.85} fontWeight={700} fill="#334155" textAnchor="middle"
                transform={`rotate(-90 ${actual.minX - fs * 1.35} ${(actual.minY + actual.maxY) / 2})`}>
                {actual.h.toFixed(2)} m
              </text>
            </>
          )}

          {design.walls.length === 0 && design.rooms.length === 0 && (
            <text x={cx} y={cy} fontSize={fs} fill="#94a3b8" textAnchor="middle" pointerEvents="none">
              Denah kosong — pilih tool “Dinding”, lalu klik dua titik untuk menggambar.
            </text>
          )}
          {selWall && (
            <text x={(selWall.x1 + selWall.x2) / 2} y={(selWall.y1 + selWall.y2) / 2 - fs * 0.9} fontSize={fs * 0.8} fontWeight={700} fill="#92400e" textAnchor="middle" pointerEvents="none">
              {wallLen(selWall).toFixed(2)} m
            </text>
          )}
        </svg>
      </div>
    </div>
  );
}

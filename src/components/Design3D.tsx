import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { Camera, RotateCw, RefreshCw, ImageDown, Eye, EyeOff } from 'lucide-react';
import type { DesignProject, DesignWall } from '../lib/types';
import { actualFootprint, wallLen } from '../lib/designMath';

const WALL_MAT = new THREE.MeshStandardMaterial({ color: 0xf3ead9, roughness: 0.92, metalness: 0.02 });
const WALL_INNER = new THREE.MeshStandardMaterial({ color: 0xe9dfc9, roughness: 0.95, metalness: 0.02 });
const ROOF_MAT = new THREE.MeshStandardMaterial({ color: 0xb45309, roughness: 0.85, metalness: 0.05, flatShading: true });
const ROOF_FLAT_MAT = new THREE.MeshStandardMaterial({ color: 0x9aa5b1, roughness: 0.9, metalness: 0.05 });
const SLAB_MAT = new THREE.MeshStandardMaterial({ color: 0xcbd5e1, roughness: 0.95 });
const floorMats: Record<string, THREE.MeshStandardMaterial> = {
  Keramik: new THREE.MeshStandardMaterial({ color: 0xbfdbfe, roughness: 0.6 }),
  Granit: new THREE.MeshStandardMaterial({ color: 0xd6d3d1, roughness: 0.45 }),
  Kayu: new THREE.MeshStandardMaterial({ color: 0xd97706, roughness: 0.8 }),
  Tegel: new THREE.MeshStandardMaterial({ color: 0x99f6e4, roughness: 0.7 }),
  Marmer: new THREE.MeshStandardMaterial({ color: 0xf1f5f9, roughness: 0.35 }),
  Tanah: new THREE.MeshStandardMaterial({ color: 0xdec9a3, roughness: 1 }),
};
const DOOR_MAT = new THREE.MeshStandardMaterial({ color: 0x7c4a21, roughness: 0.7 });
const WIN_MAT = new THREE.MeshStandardMaterial({ color: 0x7dd3fc, roughness: 0.15, metalness: 0.4, transparent: true, opacity: 0.75 });

function box(w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number, rotY = 0): THREE.Mesh {
  const m = new THREE.Mesh(new THREE.BoxGeometry(Math.max(0.01, w), Math.max(0.01, h), Math.max(0.01, d)), mat);
  m.position.set(x, y, z);
  m.rotation.y = rotY;
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

/** Segmen dinding di sepanjang sumbu lokal X (0..L), dengan lubang bukaan. */
function buildWall3D(wall: DesignWall, design: DesignProject): THREE.Group {
  const g = new THREE.Group();
  const L = wallLen(wall);
  if (L < 0.02) return g;
  const H = design.wallHeight || 3.2;
  const th = wall.thickness || 0.15;
  const dx = (wall.x2 - wall.x1) / L;
  const dy = (wall.y2 - wall.y1) / L;
  const rotY = Math.atan2(dy, dx); // peta: 3D x = x2d, 3D z = y2d → rotY = atan2(-dz,dx) dengan dz=dy
  const ops = design.openings
    .filter((o) => o.wallId === wall.id)
    .map((o) => ({ ...o, a: Math.max(0, o.t * L - o.width / 2), b: Math.min(L, o.t * L + o.width / 2) }))
    .sort((p, q) => p.a - q.a);

  const addSeg = (a: number, b: number, y0: number, y1: number, mat: THREE.Material) => {
    if (b - a < 0.01 || y1 - y0 < 0.01) return;
    const mid = (a + b) / 2;
    const cx = wall.x1 + dx * mid;
    const cz = wall.y1 + dy * mid;
    const seg = box(b - a, y1 - y0, th, mat, cx, (y0 + y1) / 2 + 0.15, cz, -rotY);
    g.add(seg);
  };

  let cursor = 0;
  for (const o of ops) {
    if (o.a > cursor) addSeg(cursor, o.a, 0, H, WALL_MAT);
    // di bawah bukaan (ambang jendela / kusen bawah)
    if (o.sill > 0.01) addSeg(o.a, o.b, 0, o.sill, WALL_MAT);
    // di atas bukaan (lintel)
    const topY = o.sill + o.height;
    if (topY < H - 0.01) addSeg(o.a, o.b, topY, H, WALL_MAT);
    // daun pintu / kaca jendela
    const mid = (o.a + o.b) / 2;
    const cx = wall.x1 + dx * mid, cz = wall.y1 + dy * mid;
    const panel = box(Math.max(0.02, o.b - o.a - 0.06), o.height, 0.04, o.type === 'pintu' ? DOOR_MAT : WIN_MAT, cx, o.sill + o.height / 2 + 0.15, cz, -rotY);
    g.add(panel);
    cursor = o.b;
  }
  if (cursor < L) addSeg(cursor, L, 0, H, WALL_MAT);
  void WALL_INNER;
  return g;
}

function prismGeometry(W: number, H: number, ridgeY: number, alongX: boolean): THREE.BufferGeometry {
  // Prisma atap pelana: alas persegi W×H di y=0, nok di tengah.
  const x0 = -W / 2, x1 = W / 2, z0 = -H / 2, z1 = H / 2;
  const quad = (a: number[], b: number[], c: number[], d: number[]) => [...a, ...b, ...c, ...a, ...c, ...d];
  let tris: number[] = [];
  if (alongX) {
    tris = [
      ...quad([x0, 0, z0], [x1, 0, z0], [x1, ridgeY, 0], [x0, ridgeY, 0]),
      ...quad([x1, 0, z1], [x0, 0, z1], [x0, ridgeY, 0], [x1, ridgeY, 0]),
      ...[x0, 0, z1, x0, 0, z0, x0, ridgeY, 0],
      ...[x1, 0, z0, x1, 0, z1, x1, ridgeY, 0],
    ];
  } else {
    tris = [
      ...quad([x0, 0, z1], [x0, 0, z0], [0, ridgeY, z0], [0, ridgeY, z1]),
      ...quad([x1, 0, z0], [x1, 0, z1], [0, ridgeY, z1], [0, ridgeY, z0]),
      ...[x0, 0, z0, x1, 0, z0, 0, ridgeY, z0],
      ...[x1, 0, z1, x0, 0, z1, 0, ridgeY, z1],
    ];
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(tris, 3));
  geo.computeVertexNormals();
  return geo;
}

function pyramidGeometry(W: number, H: number, apexY: number): THREE.BufferGeometry {
  const x0 = -W / 2, x1 = W / 2, z0 = -H / 2, z1 = H / 2;
  const apex = [0, apexY, 0];
  const tris = [
    x0, 0, z0, x1, 0, z0, ...apex,
    x1, 0, z0, x1, 0, z1, ...apex,
    x1, 0, z1, x0, 0, z1, ...apex,
    x0, 0, z1, x0, 0, z0, ...apex,
  ];
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(tris, 3));
  geo.computeVertexNormals();
  return geo;
}

export default function Design3D(props: { design: DesignProject }) {
  const { design } = props;
  const mountRef = useRef<HTMLDivElement>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const groupRef = useRef<THREE.Group | null>(null);
  const [showRoof, setShowRoof] = useState(design.roofType !== 'none');
  const [autoRotate, setAutoRotate] = useState(false);
  const [ready, setReady] = useState(false);

  useEffect(() => { setShowRoof(design.roofType !== 'none'); }, [design.id, design.roofType]);

  // Inisialisasi renderer sekali
  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    mount.appendChild(renderer.domElement);
    renderer.domElement.style.display = 'block';
    renderer.domElement.style.width = '100%';
    renderer.domElement.style.height = '100%';

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xe8f0f7);
    scene.fog = new THREE.Fog(0xe8f0f7, 60, 140);

    const camera = new THREE.PerspectiveCamera(48, 1, 0.1, 400);
    camera.position.set(11, 9, 13);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.maxPolarAngle = Math.PI * 0.495;
    controls.target.set(4.5, 1.2, 3.5);

    const amb = new THREE.AmbientLight(0xffffff, 0.75);
    scene.add(amb);
    const sun = new THREE.DirectionalLight(0xfff2d9, 2.1);
    sun.position.set(14, 20, 8);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.camera.left = -18; sun.shadow.camera.right = 18;
    sun.shadow.camera.top = 18; sun.shadow.camera.bottom = -18;
    sun.shadow.camera.far = 70;
    sun.shadow.bias = -0.0004;
    scene.add(sun);
    const fill = new THREE.DirectionalLight(0xdbeafe, 0.5);
    fill.position.set(-10, 8, -12);
    scene.add(fill);

    const ground = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.MeshStandardMaterial({ color: 0xdfe8d8, roughness: 1 }));
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = -0.02;
    ground.receiveShadow = true;
    scene.add(ground);
    const grid = new THREE.GridHelper(80, 80, 0x9db38f, 0xc4d2bb);
    grid.position.y = 0.001;
    scene.add(grid);

    rendererRef.current = renderer;
    sceneRef.current = scene;
    cameraRef.current = camera;
    controlsRef.current = controls;
    setReady(true);

    let raf = 0;
    const loop = () => { controls.update(); renderer.render(scene, camera); raf = requestAnimationFrame(loop); };
    loop();

    const resize = () => {
      const w = mount.clientWidth || 600, h = mount.clientHeight || 420;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(mount);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      controls.dispose();
      renderer.dispose();
      if (renderer.domElement.parentElement === mount) mount.removeChild(renderer.domElement);
      rendererRef.current = null; sceneRef.current = null; cameraRef.current = null; controlsRef.current = null;
      groupRef.current = null;
      setReady(false);
    };
  }, []);

  // Bangun ulang model setiap desain berubah (debounce singkat)
  useEffect(() => {
    if (!ready) return;
    const t = window.setTimeout(() => {
      const scene = sceneRef.current;
      if (!scene || !cameraRef.current || !controlsRef.current) return;
      if (groupRef.current) {
        scene.remove(groupRef.current);
        groupRef.current.traverse((obj: any) => {
          if (obj.geometry) obj.geometry.dispose();
        });
      }
      const group = new THREE.Group();
      const fp = actualFootprint(design);
      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      design.walls.forEach((w) => {
        minX = Math.min(minX, w.x1, w.x2); maxX = Math.max(maxX, w.x1, w.x2);
        minY = Math.min(minY, w.y1, w.y2); maxY = Math.max(maxY, w.y1, w.y2);
      });
      if (!isFinite(minX)) { minX = 0; minY = 0; maxX = fp.w; maxY = fp.h; }
      const cx = (minX + maxX) / 2, cz = (minY + maxY) / 2;

      // lantai / pondasi plat
      const slab = box(fp.w + 0.7, 0.3, fp.h + 0.7, SLAB_MAT, cx, 0, cz);
      slab.position.y = 0.0; slab.position.y += 0.0;
      slab.geometry.translate(0, 0, 0);
      group.add(slab);

      // lantai ruangan
      design.rooms.forEach((r) => {
        const mat = floorMats[r.floorType] || floorMats.Keramik;
        const f = box(Math.max(0.05, r.w - 0.06), 0.05, Math.max(0.05, r.h - 0.06), mat, r.x + r.w / 2, 0.18, r.y + r.h / 2);
        f.castShadow = false;
        group.add(f);
      });

      design.walls.forEach((w) => group.add(buildWall3D(w, design)));

      // atap
      if (showRoof && design.roofType !== 'none') {
        const ov = design.overhang || 0;
        const W = fp.w + ov * 2, Hh = fp.h + ov * 2;
        const baseY = 0.15 + (design.wallHeight || 3.2);
        if (design.roofType === 'datar') {
          const slabRoof = box(W, 0.18, Hh, ROOF_FLAT_MAT, cx, baseY + 0.09, cz);
          group.add(slabRoof);
        } else if (design.roofType === 'pelana') {
          const geo = prismGeometry(W, Hh, design.roofHeight || 1.8, fp.w >= fp.h);
          const roof = new THREE.Mesh(geo, ROOF_MAT);
          roof.position.set(cx, baseY, cz);
          roof.castShadow = true; roof.receiveShadow = true;
          group.add(roof);
        } else {
          const geo = pyramidGeometry(W, Hh, design.roofHeight || 1.8);
          const roof = new THREE.Mesh(geo, ROOF_MAT);
          roof.position.set(cx, baseY, cz);
          roof.castShadow = true; roof.receiveShadow = true;
          group.add(roof);
        }
      }

      scene.add(group);
      groupRef.current = group;

      // sesuaikan target kamera ke tengah bangunan (tanpa mengubah posisi bila sudah digeser pengguna)
      controlsRef.current.target.set(cx, 1.1, cz);
    }, 180);
    return () => window.clearTimeout(t);
  }, [design, showRoof, ready]);

  useEffect(() => {
    if (controlsRef.current) controlsRef.current.autoRotate = autoRotate;
  }, [autoRotate, ready]);

  function setView(mode: 'perspektif' | 'atas' | 'depan') {
    const cam = cameraRef.current, ctl = controlsRef.current;
    if (!cam || !ctl) return;
    const fp = actualFootprint(design);
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    design.walls.forEach((w) => { minX = Math.min(minX, w.x1, w.x2); maxX = Math.max(maxX, w.x1, w.x2); minY = Math.min(minY, w.y1, w.y2); maxY = Math.max(maxY, w.y1, w.y2); });
    if (!isFinite(minX)) { minX = 0; minY = 0; maxX = fp.w; maxY = fp.h; }
    const cx = (minX + maxX) / 2, cz = (minY + maxY) / 2;
    const dist = Math.max(fp.w, fp.h) * 1.55 + 4;
    ctl.target.set(cx, 1.1, cz);
    if (mode === 'perspektif') cam.position.set(cx + dist * 0.75, dist * 0.72, cz + dist * 0.85);
    if (mode === 'atas') cam.position.set(cx, dist * 1.35, cz + 0.01);
    if (mode === 'depan') cam.position.set(cx, 2.2, cz + dist);
    cam.lookAt(cx, 1.1, cz);
    ctl.update();
  }

  function screenshot() {
    const r = rendererRef.current;
    if (!r) return;
    r.render(sceneRef.current!, cameraRef.current!);
    const url = r.domElement.toDataURL('image/png');
    const a = document.createElement('a');
    a.href = url;
    a.download = `${design.name.replace(/[^a-z0-9]+/gi, '-').toLowerCase()}-3d.png`;
    a.click();
  }

  return (
    <div>
      <div className="rowflex" style={{ gap: 6, marginBottom: 8 }}>
        <button className="btn btn-sm" onClick={() => setView('perspektif')}><Camera size={15} /> Perspektif</button>
        <button className="btn btn-sm" onClick={() => setView('atas')}><Camera size={15} /> Atas</button>
        <button className="btn btn-sm" onClick={() => setView('depan')}><Camera size={15} /> Depan</button>
        <button className={`btn btn-sm ${autoRotate ? 'btn-navy' : ''}`} onClick={() => setAutoRotate((v) => !v)}><RotateCw size={15} /> Putar otomatis</button>
        <button className="btn btn-sm" onClick={() => setShowRoof((v) => !v)}>{showRoof ? <EyeOff size={15} /> : <Eye size={15} />} {showRoof ? 'Sembunyikan atap' : 'Tampilkan atap'}</button>
        <button className="btn btn-sm" onClick={() => setView('perspektif')}><RefreshCw size={15} /> Atur ulang kamera</button>
        <button className="btn btn-navy btn-sm" onClick={screenshot}><ImageDown size={15} /> Unduh PNG 3D</button>
      </div>
      <div ref={mountRef} className="design-3d-mount" />
      <p className="muted small" style={{ margin: '6px 0 0' }}>Seret untuk memutar · gulir untuk zoom · klik kanan seret untuk menggeser. Model mengikuti denah 2D di kiri secara langsung (termasuk pintu &amp; jendela).</p>
    </div>
  );
}

/* =====================================================================
   AutoGen RAB — viewer 3D interaktif tanpa dependensi.
   Canvas 2D + proyeksi perspektif + painter's algorithm.

   Fitur:
     * orbit 360° (geser), zoom (roda/dua jari), pan (klik kanan / Shift)
     * preset kamera dari server (isometrik, atas, depan, samping,
       mata manusia 1,6 m, struktur & pondasi)
     * lapisan: arsitektur / struktur / pembesian / elektrikal / plumbing /
       piping / furnitur / atap / manusia / label
     * dinding tembus pandang supaya jaringan MEP terlihat
     * putar otomatis + skala bar + sumbu arah

   Data model (dari /api/3d/model) memakai satuan milimeter, Z ke atas.
   ===================================================================== */
(function (global) {
  "use strict";

  const MM = 0.001;                     // mm -> m
  const DEG = Math.PI / 180;

  // kelompok layer -> daftar jenis (kind) benda/garis
  const LAYER_KINDS = {
    arsitektur: ["wall", "floor", "ceiling", "wall_skin"],
    bukaan: ["door", "window"],
    furnitur: ["furniture"],
    atap: ["roof"],
    pondasi: ["footing", "pile", "sloof"],
    kolom: ["column", "beam", "slab", "stair"],
    besi: ["rebar"],
    elektrikal: ["lampu", "saklar", "stop_kontak", "panel", "conduit"],
    plumbing: ["tandon", "tandon_kaki", "septic", "resapan", "pipe",
               "saniter_closet", "saniter_washbasin", "saniter_shower",
               "saniter_floor_drain", "saniter_tap"],
    piping: ["support", "valve", "process", "rack"],
  };

  const LAYER_LABEL = {
    arsitektur: "Dinding & lantai", bukaan: "Pintu & jendela", furnitur: "Furnitur",
    atap: "Atap", pondasi: "Pondasi & sloof", kolom: "Kolom & balok",
    besi: "Pembesian", elektrikal: "Elektrikal", plumbing: "Plumbing",
    piping: "Piping", manusia: "Manusia (1,7 m)", label: "Label ruang",
  };

  function v3(p) { return [p[0] * MM, p[1] * MM, p[2] * MM]; }
  function sub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
  function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
  function cross(a, b) {
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]];
  }
  function norm(a) {
    const l = Math.hypot(a[0], a[1], a[2]) || 1;
    return [a[0] / l, a[1] / l, a[2] / l];
  }
  function shade(col, k) {
    const c = Math.max(0.08, Math.min(1.35, k));
    return `rgb(${Math.min(255, col[0] * c) | 0},${Math.min(255, col[1] * c) | 0},${
      Math.min(255, col[2] * c) | 0})`;
  }

  class Viewer {
    constructor(canvas, opts) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.opts = opts || {};
      this.model = null;
      this.target = [0, 0, 1.5];
      this.yaw = -50 * DEG;
      this.pitch = 28 * DEG;
      this.dist = 22;
      this.fov = 45;
      this.layers = {};
      this.ghost = false;                // dinding tembus pandang (opsional)
      this.autorotate = false;
      this.showGround = true;
      this.showAxes = true;
      this.pixelRatio = Math.min(2, global.devicePixelRatio || 1);
      this._drag = null;
      this._dirty = true;
      this._fps = 0;
      this._t0 = performance.now();
      this._frames = 0;
      this._bindEvents();
      this._resize();
      this._loop();
    }

    // ------------------------------------------------------------- events --
    _bindEvents() {
      const c = this.canvas;
      c.style.touchAction = "none";
      c.addEventListener("pointerdown", (e) => {
        c.setPointerCapture(e.pointerId);
        this._drag = {
          x: e.clientX, y: e.clientY,
          mode: (e.button === 2 || e.shiftKey) ? "pan" : "orbit",
        };
      });
      c.addEventListener("pointermove", (e) => {
        if (!this._drag) return;
        const dx = e.clientX - this._drag.x;
        const dy = e.clientY - this._drag.y;
        this._drag.x = e.clientX;
        this._drag.y = e.clientY;
        if (this._drag.mode === "orbit") {
          this.yaw -= dx * 0.008;
          this.pitch = Math.max(-85 * DEG, Math.min(89 * DEG, this.pitch + dy * 0.006));
        } else {
          const s = this.dist * 0.0016;
          const r = this._basis().right;
          const u = this._basis().up;
          this.target = [
            this.target[0] - (r[0] * dx - u[0] * dy) * s,
            this.target[1] - (r[1] * dx - u[1] * dy) * s,
            this.target[2] - (r[2] * dx - u[2] * dy) * s,
          ];
        }
        this._dirty = true;
      });
      const stop = () => { this._drag = null; };
      c.addEventListener("pointerup", stop);
      c.addEventListener("pointercancel", stop);
      c.addEventListener("contextmenu", (e) => e.preventDefault());
      c.addEventListener("wheel", (e) => {
        e.preventDefault();
        this.dist = Math.max(1.2, Math.min(400, this.dist * (1 + Math.sign(e.deltaY) * 0.12)));
        this._dirty = true;
      }, { passive: false });
      global.addEventListener("resize", () => { this._resize(); this._dirty = true; });
    }

    _resize() {
      const rect = this.canvas.getBoundingClientRect();
      const w = Math.max(320, rect.width || this.canvas.clientWidth || 640);
      const h = Math.max(260, rect.height || this.canvas.clientHeight || 420);
      this.canvas.width = Math.round(w * this.pixelRatio);
      this.canvas.height = Math.round(h * this.pixelRatio);
      this.w = w;
      this.h = h;
    }

    // -------------------------------------------------------------- basis --
    _basis() {
      const eye = [
        this.target[0] + this.dist * Math.cos(this.pitch) * Math.cos(this.yaw),
        this.target[1] + this.dist * Math.cos(this.pitch) * Math.sin(this.yaw),
        this.target[2] + this.dist * Math.sin(this.pitch),
      ];
      const fwd = norm(sub(this.target, eye));
      const right = norm(cross(fwd, [0, 0, 1]));
      const up = cross(right, fwd);
      return { eye, fwd, right, up };
    }

    // ---------------------------------------------------------- data masuk --
    setModel(model) {
      this.model = model;
      const kinds = new Set();
      (model.solids || []).forEach((s) => {
        (LAYER_KINDS_OWNER(s.kind) || []).forEach((k) => kinds.add(k));
      });
      (model.lines || []).forEach((l) => {
        (LAYER_KINDS_OWNER(l.kind) || []).forEach((k) => kinds.add(k));
      });
      this.available = Object.keys(LAYER_KINDS).filter((k) => kinds.has(k));
      if (model.humans && model.humans.length) this.available.push("manusia");
      this.layers = {};
      Object.keys(LAYER_KINDS).forEach((k) => { this.layers[k] = kinds.has(k); });
      this.layers.manusia = true;
      this.layers.label = true;
      if (model.cameras && model.cameras.length) this.setCamera(model.cameras[0]);
      else this.fit();
      this._dirty = true;
    }

    fit() {
      const b = (this.model && this.model.bounds) || [[0, 0, 0], [8000, 8000, 3000]];
      const lo = v3(b[0]);
      const hi = v3(b[1]);
      this.target = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2 + 0.4];
      const span = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], 2);
      this.dist = span * 1.25;
      this.yaw = -50 * DEG;
      this.pitch = 26 * DEG;
      this._dirty = true;
    }

    setCamera(cam) {
      if (!cam) return;
      const eye = v3(cam.eye);
      const tg = v3(cam.target);
      const d = sub(eye, tg);
      this.dist = Math.max(0.8, Math.hypot(d[0], d[1], d[2]));
      this.yaw = Math.atan2(d[1], d[0]);
      this.pitch = Math.asin(Math.max(-0.99, Math.min(0.99, d[2] / this.dist)));
      this.target = tg;
      this.fov = cam.fov || 45;
      this._dirty = true;
    }

    orbitTo(yawDeg, pitchDeg, dist) {
      if (yawDeg != null) this.yaw = yawDeg * DEG;
      if (pitchDeg != null) this.pitch = pitchDeg * DEG;
      if (dist != null) this.dist = dist;
      this._dirty = true;
    }

    // -------------------------------------------------------------- render --
    _loop() {
      const tick = () => {
        if (this.autorotate) {
          this.yaw += 0.004;
          this._dirty = true;
        }
        if (this._dirty) {
          this._render();
          this._dirty = false;
          this._frames++;
          const now = performance.now();
          if (now - this._t0 > 500) {
            this._fps = Math.round((this._frames * 1000) / (now - this._t0));
            this._frames = 0;
            this._t0 = now;
          }
        }
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }

    _render() {
      const ctx = this.ctx;
      const W = this.w, H = this.h;
      const mod = this.model;
      ctx.setTransform(this.pixelRatio, 0, 0, this.pixelRatio, 0, 0);
      ctx.clearRect(0, 0, W, H);
      // latar langit sederhana
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#0a1526");
      g.addColorStop(1, "#0d1b2e");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, W, H);
      if (!mod) {
        ctx.fillStyle = "#8fa4c8";
        ctx.font = "14px system-ui, sans-serif";
        ctx.fillText("Pilih proyek lalu tekan Muat model 3D", 20, 32);
        return;
      }
      const b = this._basis();
      const foc = (H / 2) / Math.tan((this.fov * DEG) / 2);
      const cx = W / 2, cy = H / 2;
      this._proj = (p) => {
        const v = sub(p, b.eye);
        const z = dot(v, b.fwd);
        if (z <= 0.05) return null;
        return [cx + (dot(v, b.right) / z) * foc, cy - (dot(v, b.up) / z) * foc, z];
      };
      this._foc = foc;

      const items = [];

      // ------- kisi lantai
      if (this.showGround) {
        const lo = v3(mod.bounds[0]), hi = v3(mod.bounds[1]);
        const x0 = Math.floor(lo[0]) - 2, x1 = Math.ceil(hi[0]) + 2;
        const y0 = Math.floor(lo[1]) - 2, y1 = Math.ceil(hi[1]) + 2;
        const step = Math.max(1, Math.round((x1 - x0) / 16));
        ctx.lineWidth = 1;
        for (let x = x0; x <= x1; x += step) {
          const a = this._proj([x, y0, -1.35]), c = this._proj([x, y1, -1.35]);
          if (a && c) {
            ctx.strokeStyle = "rgba(90,120,160,.18)";
            ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(c[0], c[1]); ctx.stroke();
          }
        }
        for (let y = y0; y <= y1; y += step) {
          const a = this._proj([x0, y, -1.35]), c = this._proj([x1, y, -1.35]);
          if (a && c) {
            ctx.strokeStyle = "rgba(90,120,160,.18)";
            ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(c[0], c[1]); ctx.stroke();
          }
        }
      }

      // ------- solid
      (mod.solids || []).forEach((s) => {
        const owner = LAYER_KINDS_OWNER(s.kind);
        if (!owner || !owner.some((k) => this.layers[k])) return;
        const ghost = this.ghost && (s.kind === "wall" || s.kind === "roof" ||
          s.kind === "ceiling");
        (s.faces || []).forEach((face) => {
          if (face.length < 3) return;
          const pts = face.map((p) => this._proj(v3(p)));
          if (pts.some((p) => !p)) return;
          const zavg = pts.reduce((a, p) => a + p[2], 0) / pts.length;
          const w0 = v3(face[0]), w1 = v3(face[1]), w2 = v3(face[2]);
          const n = norm(cross(sub(w1, w0), sub(w2, w0)));
          const k = 0.62 + 0.38 * Math.abs(dot(n, norm([0.35, -0.5, 0.79])));
          items.push({ z: zavg, type: "face", pts, color: shade(s.color, k), ghost });
        });
      });

      // ------- garis (pembesian & MEP)
      (mod.lines || []).forEach((l) => {
        const owner = LAYER_KINDS_OWNER(l.kind);
        if (!owner || !owner.some((k) => this.layers[k])) return;
        const pts = [];
        let zsum = 0, ok = true;
        l.pts.forEach((p) => {
          const q = this._proj(v3(p));
          if (!q) { ok = false; return; }
          pts.push(q); zsum += q[2];
        });
        if (!ok || pts.length < 2) return;
        const z = zsum / pts.length;
        const px = Math.max(1.2, (l.width_mm * MM * this._foc) / Math.max(z, 0.5));
        items.push({ z, type: "line", pts, color: `rgb(${l.color.join(",")})`,
                     width: Math.min(14, px) });
      });

      // ------- manusia (billboard)
      (mod.humans || []).forEach((hm) => {
        if (!this.layers.manusia) return;
        const base = this._proj(v3([hm.x, hm.y, 0]));
        const head = this._proj(v3([hm.x, hm.y, 1700]));
        if (!base || !head) return;
        items.push({ z: base[2], type: "human", base, head });
      });

      items.sort((a, b2) => b2.z - a.z);

      items.forEach((it) => {
        if (it.type === "face") {
          ctx.beginPath();
          ctx.moveTo(it.pts[0][0], it.pts[0][1]);
          for (let i = 1; i < it.pts.length; i++) ctx.lineTo(it.pts[i][0], it.pts[i][1]);
          ctx.closePath();
          ctx.globalAlpha = it.ghost ? 0.30 : 1;
          ctx.fillStyle = it.color;
          ctx.fill();
          ctx.globalAlpha = 1;
          if (!it.ghost) {
            ctx.strokeStyle = "rgba(20,28,40,.35)";
            ctx.lineWidth = 0.6;
            ctx.stroke();
          }
        } else if (it.type === "line") {
          ctx.beginPath();
          ctx.moveTo(it.pts[0][0], it.pts[0][1]);
          for (let i = 1; i < it.pts.length; i++) ctx.lineTo(it.pts[i][0], it.pts[i][1]);
          ctx.strokeStyle = it.color;
          ctx.lineWidth = it.width;
          ctx.lineCap = "round";
          ctx.stroke();
        } else if (it.type === "human") {
          const hpx = Math.abs(it.base[1] - it.head[1]);
          if (hpx < 3) return;
          drawHuman(ctx, it.base[0], it.base[1], hpx);
        }
      });

      // ------- label
      if (this.layers.label) {
        ctx.font = "600 11px system-ui, sans-serif";
        ctx.textAlign = "center";
        const placed = [];
        (mod.labels || []).forEach((l) => {
          if (l.kind === "structure" && !(this.layers.pondasi || this.layers.kolom)) return;
          const p = this._proj(v3([l.x, l.y, l.z]));
          if (!p) return;
          const tw = ctx.measureText(l.text).width;
          const box = [p[0] - tw / 2 - 4, p[1] - 12, tw + 8, 16];
          // hindari label bertumpuk: lewati yang menabrak label lain
          const clash = placed.some((q) => !(box[0] > q[0] + q[2] || box[0] + box[2] < q[0] ||
            box[1] > q[1] + q[3] || box[1] + box[3] < q[1]));
          if (clash) return;
          placed.push(box);
          ctx.fillStyle = "rgba(8,16,28,.66)";
          roundRect(ctx, box[0], box[1], box[2], box[3], 5);
          ctx.fill();
          ctx.fillStyle = l.kind === "structure" ? "#ffd479" : "#e8f0ff";
          ctx.fillText(l.text, p[0], p[1]);
        });
        ctx.textAlign = "start";
      }

      this._drawHud(ctx, W, H, b);
    }

    _drawHud(ctx, W, H, b) {
      const mod = this.model || {};
      // sumbu arah
      if (this.showAxes) {
        const o = [W - 62, H - 52];
        const axes = [["X", [1, 0, 0], "#ff7b72"], ["Y", [0, 1, 0], "#7ee787"], ["Z", [0, 0, 1], "#79c0ff"]];
        axes.forEach(([nm, d, col]) => {
          const v = sub([d[0] + 0, d[1], d[2]], [0, 0, 0]);
          const sx = dot(v, b.right) * 34;
          const sy = -dot(v, b.up) * 34;
          ctx.strokeStyle = col;
          ctx.lineWidth = 2;
          ctx.beginPath(); ctx.moveTo(o[0], o[1]); ctx.lineTo(o[0] + sx, o[1] + sy); ctx.stroke();
          ctx.fillStyle = col;
          ctx.font = "700 10px system-ui, sans-serif";
          ctx.fillText(nm, o[0] + sx * 1.18 - 3, o[1] + sy * 1.18 + 3);
        });
      }
      // skala bar (2 m)
      const p0 = this._proj ? this._proj([0, 0, 0]) : null;
      if (p0) {
        const p1 = this._proj([2, 0, 0]);
        if (p1) {
          const len = Math.abs(p1[0] - p0[0]);
          if (len > 8) {
            ctx.strokeStyle = "rgba(200,215,240,.75)";
            ctx.lineWidth = 2;
            const y = H - 26, x = 18;
            ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + len, y);
            ctx.moveTo(x, y - 5); ctx.lineTo(x, y + 5);
            ctx.moveTo(x + len, y - 5); ctx.lineTo(x + len, y + 5); ctx.stroke();
            ctx.fillStyle = "rgba(200,215,240,.9)";
            ctx.font = "600 11px system-ui, sans-serif";
            ctx.fillText("2 m", x + len / 2 - 10, y - 9);
          }
        }
      }
      // info kanan atas
      ctx.fillStyle = "rgba(200,215,240,.86)";
      ctx.font = "600 11px system-ui, sans-serif";
      const st = mod.stats || {};
      const txt = `${st.solids || 0} benda · ${(mod.lines || []).length} garis · ` +
        `orbit ${Math.round(((-this.yaw / DEG) % 360 + 360) % 360)}° · ` +
        `elevasi ${Math.round(this.pitch / DEG)}° · ${this._fps} fps`;
      ctx.textAlign = "right";
      ctx.fillText(txt, W - 14, 20);
      ctx.textAlign = "start";
    }
  }

  // kind -> layer yang mengatur
  function LAYER_KINDS_OWNER(kind) {
    const out = [];
    Object.keys(LAYER_KINDS).forEach((lay) => {
      if (LAYER_KINDS[lay].indexOf(kind) >= 0) out.push(lay);
    });
    if (kind === "rebar") return ["besi"];
    return out.length ? out : null;
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function drawHuman(ctx, x, y, hpx) {
    // figur ringkas: kepala + badan + kaki, tinggi total = hpx
    const head = hpx * 0.16, bodyH = hpx * 0.42, legH = hpx * 0.42;
    ctx.save();
    ctx.fillStyle = "rgba(255,214,120,.92)";
    ctx.beginPath();
    ctx.arc(x, y - hpx + head / 2, head / 2, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "rgba(120,206,255,.92)";
    const bw = Math.max(4, hpx * 0.20);
    ctx.beginPath();
    ctx.moveTo(x - bw / 2, y - hpx + head);
    ctx.lineTo(x + bw / 2, y - hpx + head);
    ctx.lineTo(x + bw / 2, y - hpx + head + bodyH);
    ctx.lineTo(x - bw / 2, y - hpx + head + bodyH);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = "rgba(120,206,255,.92)";
    ctx.lineWidth = Math.max(1.4, hpx * 0.055);
    ctx.beginPath();
    ctx.moveTo(x - bw * 0.25, y - hpx + head + bodyH);
    ctx.lineTo(x - bw * 0.25, y);
    ctx.moveTo(x + bw * 0.25, y - hpx + head + bodyH);
    ctx.lineTo(x + bw * 0.25, y);
    ctx.stroke();
    ctx.restore();
    void legH;
  }

  global.AutoGenViewer = {
    mount(canvas, opts) { return new Viewer(canvas, opts); },
    LAYER_LABEL,
    LAYER_KINDS,
  };
})(window);

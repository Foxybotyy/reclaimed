import * as THREE from 'three';
import { MeshBuilder } from '../util/geo.js';
import { RNG } from '../util/rng.js';

// Facade texture tile: 8 bays x 8 floors over 26 m, so one floor is 3.25 m tall.
const FLOOR = 26 / 8;

/** Hazy distant towers that surround the playable district. */
export class Skyline {
  constructor(ctx) { this.ctx = ctx; }

  facadeTexture() {
    const S = 2048, C = S / 8;
    const cv = document.createElement('canvas');
    cv.width = S; cv.height = S;
    const g = cv.getContext('2d');
    const rng = new RNG(12);
    g.fillStyle = '#b3afa5'; g.fillRect(0, 0, S, S);
    // precast panels with slightly different tones
    for (let fy = 0; fy < 8; fy++) for (let bx = 0; bx < 8; bx++) {
      const t = rng.range(-14, 14);
      g.fillStyle = `rgb(${172 + t},${168 + t},${158 + t})`;
      g.fillRect(bx * C, fy * C, C, C);
      g.fillStyle = 'rgba(40,38,34,0.35)'; g.fillRect(bx * C, fy * C, 2, C);
    }
    // per-column balcony strip and per-bay window states
    const balconyCol = Array.from({ length: 8 }, () => rng.chance(0.3));
    for (let fy = 0; fy < 8; fy++) {
      // floor slab line
      g.fillStyle = 'rgba(70,66,58,0.55)'; g.fillRect(0, fy * C, S, 10);
      g.fillStyle = 'rgba(230,225,215,0.25)'; g.fillRect(0, fy * C + 10, S, 4);
      for (let bx = 0; bx < 8; bx++) {
        const x = bx * C + 34, y = fy * C + 62, w = C - 68, h = 132;
        // frame
        g.fillStyle = '#6b6a64'; g.fillRect(x - 8, y - 8, w + 16, h + 16);
        g.fillStyle = 'rgba(230,228,220,0.5)'; g.fillRect(x - 8, y + h + 4, w + 16, 6); // sill
        const v = rng.next();
        if (v < 0.14) { // broken out, dark room behind
          g.fillStyle = '#0d0e0d'; g.fillRect(x, y, w, h);
          g.fillStyle = 'rgba(80,80,75,0.5)';
          for (let k = 0; k < 4; k++) g.fillRect(x + rng.next() * w, y + rng.next() * h, 6 + rng.next() * 18, 3);
        } else {
          // glass: sky reflection fading into the dim room
          const grd = g.createLinearGradient(x, y, x, y + h);
          const sky = rng.range(0, 1);
          grd.addColorStop(0, `rgb(${90 + sky * 60},${100 + sky * 60},${108 + sky * 60})`);
          grd.addColorStop(1, `rgb(${30 + sky * 20},${34 + sky * 20},${36 + sky * 20})`);
          g.fillStyle = grd; g.fillRect(x, y, w, h);
          if (v < 0.4) { // curtains
            g.fillStyle = ['#a59a83', '#8d7f6c', '#6e7468', '#b1a68e'][Math.floor(rng.next() * 4)];
            const cw = w * rng.range(0.25, 0.5);
            g.fillRect(x, y, cw, h); if (rng.chance(0.5)) g.fillRect(x + w - cw * 0.8, y, cw * 0.8, h);
          } else if (v < 0.55) { // blinds
            g.fillStyle = 'rgba(200,195,180,0.75)';
            const bh = h * rng.range(0.3, 1);
            for (let yy = 0; yy < bh; yy += 8) g.fillRect(x, y + yy, w, 5);
          }
          // mullion and transom
          g.fillStyle = '#5c5b55'; g.fillRect(x + w / 2 - 3, y, 6, h); g.fillRect(x, y + 40, w, 5);
          if (rng.chance(0.08)) { // cracked pane
            g.strokeStyle = 'rgba(220,225,225,0.6)'; g.lineWidth = 2; g.beginPath();
            const cx = x + rng.next() * w, cy = y + rng.next() * h;
            for (let k = 0; k < 6; k++) { g.moveTo(cx, cy); const a = rng.next() * 6.28; g.lineTo(cx + Math.cos(a) * 40, cy + Math.sin(a) * 40); }
            g.stroke();
          }
        }
        if (balconyCol[bx]) { // balcony railing across the lower part of the window
          g.fillStyle = 'rgba(120,118,110,0.95)'; g.fillRect(x - 14, y + h - 46, w + 28, 8);
          g.fillStyle = 'rgba(90,88,82,0.9)';
          for (let xx = x - 10; xx < x + w + 14; xx += 14) g.fillRect(xx, y + h - 40, 4, 46);
          g.fillStyle = 'rgba(70,68,62,0.85)'; g.fillRect(x - 14, y + h + 6, w + 28, 12);
        } else if (rng.chance(0.25)) { // AC unit with a rust streak below
          const ax = x + rng.range(0, w - 70), ay = y + h + 18;
          g.fillStyle = '#c8c5bb'; g.fillRect(ax, ay, 70, 46);
          g.fillStyle = '#8f8c84'; for (let k = 0; k < 5; k++) g.fillRect(ax + 6, ay + 6 + k * 8, 58, 3);
          const rs = g.createLinearGradient(0, ay + 46, 0, ay + 46 + 160);
          rs.addColorStop(0, 'rgba(110,70,40,0.5)'); rs.addColorStop(1, 'rgba(110,70,40,0)');
          g.fillStyle = rs; g.fillRect(ax + 20, ay + 46, 16, 160);
        }
        // grime dripping from the sill
        const gs = g.createLinearGradient(0, y + h + 10, 0, y + h + 10 + rng.range(40, 120));
        gs.addColorStop(0, 'rgba(50,46,38,0.35)'); gs.addColorStop(1, 'rgba(50,46,38,0)');
        g.fillStyle = gs; g.fillRect(x + rng.range(0, w - 30), y + h + 10, rng.range(10, 40), 120);
      }
    }
    // long weathering streaks and patches over the whole tile
    for (let i = 0; i < 140; i++) {
      const x = rng.next() * S;
      const len = 300 + rng.next() * 1200;
      const y0 = rng.next() * S;
      const grd = g.createLinearGradient(0, y0, 0, y0 + len);
      grd.addColorStop(0, 'rgba(55,50,42,0.22)'); grd.addColorStop(1, 'rgba(55,50,42,0)');
      g.fillStyle = grd; g.fillRect(x, y0, 3 + rng.next() * 18, len);
    }
    for (let i = 0; i < 30; i++) {
      g.fillStyle = rng.chance(0.5) ? 'rgba(70,85,45,0.18)' : 'rgba(40,36,30,0.14)';
      g.beginPath(); g.ellipse(rng.next() * S, rng.next() * S, 40 + rng.next() * 160, 30 + rng.next() * 120, 0, 0, 6.28); g.fill();
    }
    const t = new THREE.CanvasTexture(cv);
    t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 8;
    t.repeat.set(1 / 26, 1 / 26);
    return t;
  }

  /** One tower: a stack of setback tiers with floor slabs, corner piers and rooftop clutter. */
  tower(mb, trim, rng, x, z, w, d, floors, c, low = false) {
    const kind = rng.next();
    const tiers = [];
    if (low || kind < 0.35) tiers.push({ w, d, f: floors });
    else if (kind < 0.7) { // podium + slimmer tower
      const pf = 2 + Math.floor(rng.next() * 3);
      tiers.push({ w: w * 1.25, d: d * 1.25, f: pf }, { w, d, f: floors - pf });
    } else { // wedding-cake setbacks
      const a = Math.floor(floors * rng.range(0.5, 0.65)), b = Math.floor((floors - a) * rng.range(0.5, 0.7));
      tiers.push({ w, d, f: a }, { w: w * 0.8, d: d * 0.8, f: b }, { w: w * 0.6, d: d * 0.6, f: floors - a - b });
    }
    const slabs = !low && rng.chance(0.55); // balcony slabs on every floor, else ledges every 4th
    const piers = !low && rng.chance(0.5);
    const tc = c.clone().multiplyScalar(0.9);
    let y = 0;
    tiers.forEach((t, ti) => {
      if (t.f <= 0) return;
      const h = t.f * FLOOR;
      const uo = rng.next() * 50;
      mb.box(new THREE.Matrix4().makeTranslation(x, y + h / 2, z), t.w, h, t.d, c, { faces: 'px nx pz nz', uvOffset: uo });
      for (let f = 1; f <= t.f; f++) {
        if (!slabs && f % 4 && f !== t.f) continue;
        const o = slabs ? 0.7 : 0.35;
        trim.box(new THREE.Matrix4().makeTranslation(x, y + f * FLOOR - 0.15, z), t.w + o, 0.3, t.d + o, tc, { faces: 'py ny px nx pz nz' });
      }
      if (piers) for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
        trim.box(new THREE.Matrix4().makeTranslation(x + sx * t.w / 2, y + h / 2, z + sz * t.d / 2), 1.4, h, 1.4, tc, { faces: 'px nx pz nz' });
      }
      y += h;
      // roof slab and parapet of this tier
      trim.box(new THREE.Matrix4().makeTranslation(x, y + 0.2, z), t.w + 0.4, 0.4, t.d + 0.4, tc, { faces: 'py' });
      for (const [px, pz, pw, pd] of [[0, t.d / 2, t.w, 0.3], [0, -t.d / 2, t.w, 0.3], [t.w / 2, 0, 0.3, t.d], [-t.w / 2, 0, 0.3, t.d]]) {
        trim.box(new THREE.Matrix4().makeTranslation(x + px, y + 0.75, z + pz), pw + 0.3, 1.1, pd + 0.3, tc, { faces: 'py px nx pz nz' });
      }
      if (ti === tiers.length - 1 || rng.chance(0.3)) this.rooftop(trim, rng, x, y, z, t.w, t.d, c);
    });
    return y;
  }

  rooftop(trim, rng, x, y, z, w, d, c) {
    const grey = new THREE.Color(0.32, 0.31, 0.29);
    // stair / lift housing
    if (rng.chance(0.8)) {
      const hw = w * rng.range(0.2, 0.35), hd = d * rng.range(0.2, 0.35);
      trim.box(new THREE.Matrix4().makeTranslation(x + rng.range(-w / 5, w / 5), y + 2, z + rng.range(-d / 5, d / 5)), hw, 4, hd, c, { faces: 'py px nx pz nz' });
    }
    // water tanks on stilts
    for (let i = 0, n = Math.floor(rng.range(0, 3)); i < n; i++) {
      const tx = x + rng.range(-w / 3, w / 3), tz = z + rng.range(-d / 3, d / 3);
      trim.box(new THREE.Matrix4().makeTranslation(tx, y + 1.5, tz), 2.6, 3, 2.6, grey, { faces: 'px nx pz nz' });
      trim.box(new THREE.Matrix4().makeTranslation(tx, y + 4.2, tz), 3.4, 2.4, 3.4, new THREE.Color(0.38, 0.3, 0.24), { faces: 'py px nx pz nz' });
    }
    // AC units / junk boxes
    for (let i = 0, n = Math.floor(rng.range(2, 8)); i < n; i++) {
      trim.box(new THREE.Matrix4().makeTranslation(x + rng.range(-w / 2.4, w / 2.4), y + 0.6, z + rng.range(-d / 2.4, d / 2.4)), rng.range(1, 2.5), 1.2, rng.range(1, 2.5), grey, { faces: 'py px nx pz nz' });
    }
    // antenna mast
    if (rng.chance(0.3)) {
      const ah = rng.range(10, 30);
      trim.box(new THREE.Matrix4().makeTranslation(x + rng.range(-w / 4, w / 4), y + ah / 2, z + rng.range(-d / 4, d / 4)), 0.5, ah, 0.5, grey, { faces: 'px nx pz nz' });
    }
  }

  build() {
    const rng = new RNG(9001);
    const mb = new MeshBuilder();
    const trim = new MeshBuilder();
    const placed = [];
    for (let i = 0; i < 260 && placed.length < 110; i++) {
      const a = rng.next() * Math.PI * 2;
      const r = rng.range(360, 900);
      const x = Math.cos(a) * r, z = 30 + Math.sin(a) * r * 0.85;
      if (x > -540 && x < 540 && z > -210 && z < 460) continue;
      if (z > -78 && z < -28) continue; // keep the canal corridor open
      if (x > 300 && z < 0) continue; // the sea
      const w = rng.range(18, 42), d = rng.range(18, 42);
      if (placed.some((p) => Math.abs(p.x - x) < (p.w + w) / 2 * 1.25 + 4 && Math.abs(p.z - z) < (p.d + d) / 2 * 1.25 + 4)) continue;
      const floors = Math.round(rng.range(40, 150) * (r > 500 ? 1.3 : 1) / FLOOR);
      placed.push({ x, z, w, d });
      const c = new THREE.Color().setHSL(rng.range(0.05, 0.15), rng.range(0.03, 0.14), rng.range(0.5, 0.8));
      this.tower(mb, trim, rng, x, z, w, d, floors, c);
    }
    // low and mid-rise blocks packed between the towers so the skyline stands in a city, not on bare ground
    for (let gz = -720; gz < 820; gz += 34) for (let gx = -960; gx < 960; gx += 34) {
      const x = gx + rng.range(-6, 6), z = gz + rng.range(-6, 6);
      if (x > -560 && x < 560 && z > -225 && z < 475) continue;
      if (z > -82 && z < -24) continue;
      if (x > 290 && z < 10) continue;
      if (rng.chance(0.18)) continue; // gaps read as streets and empty lots
      const w = rng.range(16, 30), d = rng.range(16, 30);
      if (placed.some((p) => Math.abs(p.x - x) < (p.w * 1.25 + w) / 2 + 3 && Math.abs(p.z - z) < (p.d * 1.25 + d) / 2 + 3)) continue;
      const far = Math.hypot(x, z - 30) > 650;
      const floors = Math.round(rng.range(3, far ? 14 : 10));
      const c = new THREE.Color().setHSL(rng.range(0.03, 0.14), rng.range(0.04, 0.2), rng.range(0.42, 0.75));
      this.tower(mb, trim, rng, x, z, w, d, floors, c, true);
    }
    const M = this.ctx.materials;
    this.texture = this.facadeTexture();
    this.ctx.generatedTextures.skyline = this.texture;
    const mat = new THREE.MeshStandardMaterial({ map: this.texture, vertexColors: true, roughness: 0.85 });
    mat.userData.def = { kind: 'skyline' };
    M.register(mat, [M.weatherPatch({ moss: 0.4, grime: 1, mossHeight: 6 })]);
    const rmat = M.pbr('dirty_concrete', { vertexColors: true, weather: { moss: 1, grime: 0.5 } });
    for (const [b, m] of [[mb, mat], [trim, rmat]]) {
      const mesh = new THREE.Mesh(b.build(), m);
      mesh.castShadow = false;
      mesh.receiveShadow = true;
      this.ctx.group.add(mesh);
    }
  }
}

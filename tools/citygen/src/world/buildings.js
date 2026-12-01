import * as THREE from 'three';
import { MeshBuilder, Frame } from '../util/geo.js';
import { RNG } from '../util/rng.js';
import { BLOCKS, isOpenGround, CANAL, LOW_ZONES, VACANT, inRect, PLAY_BOUNDS } from './layout.js';
import { Interiors, minusRect } from './interiors.js';

const UP = new THREE.Vector3(0, 1, 0);

const PLASTER_TINTS = [
  [0.96, 0.92, 0.84], [0.82, 0.9, 0.82], [0.95, 0.82, 0.78], [0.78, 0.86, 0.92], [0.86, 0.86, 0.84],
  [0.98, 0.9, 0.7], [0.9, 0.88, 0.95], [0.75, 0.82, 0.78], [1, 1, 1], [0.92, 0.75, 0.65],
];
const FRAME_TINTS = [[0.85, 0.85, 0.82], [0.55, 0.57, 0.58], [0.25, 0.42, 0.33], [0.42, 0.3, 0.22], [0.75, 0.73, 0.68], [0.2, 0.22, 0.24]];
const ENCL_TINTS = [[0.93, 0.93, 0.9], [0.7, 0.82, 0.86], [0.88, 0.82, 0.62], [0.72, 0.8, 0.7], [0.85, 0.7, 0.65]];

const STYLES = {
  kowloon: { groundH: 4.2, fh: 2.95, floors: [8, 17], bay: [3.0, 3.8], win: [1.3, 1.9], winH: [1.25, 1.5], sill: 0.95, reveal: 0.16 },
  brick: { groundH: 4.0, fh: 3.3, floors: [4, 7], bay: [2.5, 3.0], win: [1.05, 1.25], winH: [1.8, 2.0], sill: 0.8, reveal: 0.22 },
  tower: { groundH: 5.2, fh: 3.5, floors: [18, 38], bay: [2.8, 3.4], win: [2.1, 2.6], winH: [1.9, 2.2], sill: 0.85, reveal: 0.2 },
};

/** Collects merged geometry per material for one chunk of the city. */
class Chunk {
  constructor() { this.b = new Map(); }
  mb(key) {
    if (!this.b.has(key)) this.b.set(key, key === 'glass' ? new MeshBuilder({ aWin: 4, aRoom: 4 }) : new MeshBuilder());
    return this.b.get(key);
  }
}

export class CityBuilder {
  constructor(ctx) {
    this.ctx = ctx; // { materials, instancer, colliders, signs, spots, group }
    this.rng = new RNG(2024);
    this.buildings = [];
    this.mats = this.createMaterials();
    ctx.cityMats = this.mats;
    this.interiors = new Interiors(ctx);
    this.climbDone = false;
  }

  createMaterials() {
    const M = this.ctx.materials;
    const wall = { moss: 0.55, grime: 0.9, mossHeight: 1.6 };
    return {
      plaster: M.pbr('worn_plaster_wall', { vertexColors: true, antiTile: true, weather: wall }),
      plaster2: M.pbr('peeling_painted_wall', { vertexColors: true, antiTile: true, weather: wall }),
      plaster3: M.pbr('painted_plaster_wall', { vertexColors: true, antiTile: true, weather: wall }),
      brick: M.pbr('red_brick_03', { vertexColors: true, weather: { moss: 0.5, grime: 1.0, mossHeight: 1.4 } }),
      brick2: M.pbr('worn_brick_wall', { vertexColors: true, weather: { moss: 0.5, grime: 0.9, mossHeight: 1.4 } }),
      concrete: M.pbr('concrete_wall_008', { vertexColors: true, antiTile: true, weather: { moss: 0.6, grime: 1.0, mossHeight: 1.8 } }),
      tile: M.pbr('concrete_tile_facade', { vertexColors: true, weather: { moss: 0.5, grime: 0.8, mossHeight: 1.5 } }),
      trim: M.pbr('precast_concrete_wall', { vertexColors: true, weather: { moss: 0.9, grime: 0.8 } }),
      roof: M.pbr('dirty_concrete', { vertexColors: true, antiTile: true, weather: { moss: 1.0, grime: 0.6, mossHeight: 0.5 } }),
      frame: M.plain({ vertexColors: true, roughness: 0.55, metalness: 0.1, weather: { moss: 0.2, grime: 1.0 } }),
      glass: M.glass(),
      corrugated: M.pbr('rusty_corrugated_iron', { vertexColors: true, side: THREE.DoubleSide, weather: { moss: 0.6, grime: 0.4 } }),
      louver: M.pbr('green_metal_rust', { vertexColors: true, weather: { moss: 0.3, grime: 0.8 } }),
      wood: M.pbr('weathered_planks', { vertexColors: true, weather: { moss: 0.4, grime: 0.6 } }),
      metal: M.pbr('rusty_metal_02', { vertexColors: true, weather: { moss: 0.2, grime: 0.5 } }),
      ...Interiors.materials(M, this.ctx),
    };
  }

  build() {
    const chunks = [];
    for (const block of BLOCKS) {
      const lots = this.subdivide(block);
      // chunk each block (big blocks get split so frustum culling works)
      const chunkMap = new Map();
      for (const lot of lots) {
        const key = Math.floor((lot.x0 + lot.x1) / 2 / 70) + ',' + Math.floor((lot.z0 + lot.z1) / 2 / 70);
        if (!chunkMap.has(key)) chunkMap.set(key, new Chunk());
        this.buildLot(lot, block, chunkMap.get(key));
      }
      chunks.push(...chunkMap.values());
    }
    this.emit(chunks);
    return this.buildings;
  }

  subdivide(block) {
    const rng = this.rng;
    const out = [];
    const minW = block.style === 'tower' ? 18 : 11, maxW = block.style === 'tower' ? 34 : 24;
    const split = (r, depth) => {
      const w = r.x1 - r.x0, d = r.z1 - r.z0;
      if ((w <= maxW && d <= maxW) || depth > 9) { out.push(r); return; }
      const alongX = w > d ? true : w < d ? false : rng.chance(0.5);
      const len = alongX ? w : d;
      if (len < minW * 2) { out.push(r); return; }
      const t = rng.range(Math.max(0.3, minW / len), Math.min(0.7, 1 - minW / len));
      if (alongX) {
        const x = Math.round((r.x0 + w * t) * 2) / 2;
        split({ x0: r.x0, z0: r.z0, x1: x, z1: r.z1 }, depth + 1);
        split({ x0: x, z0: r.z0, x1: r.x1, z1: r.z1 }, depth + 1);
      } else {
        const z = Math.round((r.z0 + d * t) * 2) / 2;
        split({ x0: r.x0, z0: r.z0, x1: r.x1, z1: z }, depth + 1);
        split({ x0: r.x0, z0: z, x1: r.x1, z1: r.z1 }, depth + 1);
      }
    };
    split({ x0: block.x0, z0: block.z0, x1: block.x1, z1: block.z1 }, 0);
    return out;
  }

  pickStyle(lot, block) {
    const rng = this.rng;
    const touchesAlley = (Math.abs(lot.z1 - 16) < 0.01 || Math.abs(lot.z0 - 23) < 0.01) && lot.x0 >= 12.9 && lot.x1 <= 76.1;
    if (touchesAlley) return 'brick';
    switch (block.style) {
      case 'kowloon': return rng.weighted([['kowloon', 85], ['tower', 15]]);
      case 'brick': return rng.weighted([['brick', 85], ['kowloon', 15]]);
      case 'mixed': return rng.weighted([['kowloon', 50], ['brick', 30], ['tower', 20]]);
      case 'tower': return rng.weighted([['tower', 70], ['kowloon', 30]]);
      case 'canalside': {
        const front = lot.z1 > -75;
        return front ? rng.weighted([['kowloon', 80], ['tower', 20]]) : rng.weighted([['kowloon', 40], ['tower', 60]]);
      }
    }
    return 'kowloon';
  }

  buildLot(lot, block, chunk) {
    const rng = this.rng;
    const cx = (lot.x0 + lot.x1) / 2, cz = (lot.z0 + lot.z1) / 2;
    if (VACANT.some((v) => inRect(cx, cz, v))) {
      this.ctx.spots.vacant.push(lot);
      return;
    }
    const low = LOW_ZONES.some((z) => inRect(cx, cz, z));
    const style = low ? rng.weighted([['brick', 60], ['kowloon', 40]]) : this.pickStyle(lot, block);
    const S = STYLES[style];
    let floors = low ? rng.int(2, 4) : rng.int(S.floors[0], S.floors[1]);
    if (block.style === 'canalside') floors += Math.floor(Math.max(0, (-75 - lot.z1)) / 8);
    if (style === 'tower' && Math.abs((lot.x0 + lot.x1) / 2) < 50 && !low) floors += 6;
    // the one skyscraper that can be climbed all the way to the roof: the first tower in the block east of the avenue
    const climb = !this.climbDone && style === 'tower' && block.x0 === 13 && block.z0 === 72 && floors >= 20 && Math.min(lot.x1 - lot.x0, lot.z1 - lot.z0) >= 14;
    if (climb) { this.climbDone = true; floors += 8; }
    const height = S.groundH + (floors - 1) * S.fh;
    const tintArr = rng.pick(PLASTER_TINTS);
    const b = {
      ...lot, style, floors, height, S,
      wallKey: style === 'brick' ? rng.weighted([['brick', 70], ['brick2', 30]])
        : style === 'tower' ? rng.weighted([['concrete', 55], ['tile', 45]])
          : rng.weighted([['plaster', 45], ['plaster2', 25], ['plaster3', 20], ['concrete', 10]]),
      tint: style === 'brick' ? new THREE.Color().setRGB(...[0.92 + rng.next() * 0.1, 0.88 + rng.next() * 0.1, 0.86 + rng.next() * 0.1])
        : new THREE.Color().setRGB(...tintArr).multiplyScalar(0.92 + rng.next() * 0.12),
      frameTint: new THREE.Color().setRGB(...rng.pick(FRAME_TINTS)),
      bands: style === 'kowloon' && rng.chance(0.55),
      seed: rng.next(),
    };
    // about a quarter of the buildings in the explorable city can be entered (own RNG so the city layout stays the same)
    const inPlay = cx > PLAY_BOUNDS.x0 && cx < PLAY_BOUNDS.x1 && cz > PLAY_BOUNDS.z0 && cz < PLAY_BOUNDS.z1;
    b.climb = climb;
    b.enter = climb || (inPlay && floors >= 2 && Math.min(lot.x1 - lot.x0, lot.z1 - lot.z0) >= 10 && new RNG(Math.floor(b.seed * 1e6) + 991).chance(floors <= 12 ? 0.25 : 0.07));
    b.sides = [];
    b.holes = [];
    this.buildings.push(b);
    if (!b.enter) this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(lot.x0, -1, lot.z0), new THREE.Vector3(lot.x1, height, lot.z1)));

    // four sides
    const sides = [
      { o: new THREE.Vector3(lot.x0, 0, lot.z1), t: new THREE.Vector3(1, 0, 0), n: new THREE.Vector3(0, 0, 1), len: lot.x1 - lot.x0 },
      { o: new THREE.Vector3(lot.x1, 0, lot.z0), t: new THREE.Vector3(-1, 0, 0), n: new THREE.Vector3(0, 0, -1), len: lot.x1 - lot.x0 },
      { o: new THREE.Vector3(lot.x1, 0, lot.z1), t: new THREE.Vector3(0, 0, -1), n: new THREE.Vector3(1, 0, 0), len: lot.z1 - lot.z0 },
      { o: new THREE.Vector3(lot.x0, 0, lot.z0), t: new THREE.Vector3(0, 0, 1), n: new THREE.Vector3(-1, 0, 0), len: lot.z1 - lot.z0 },
    ];
    for (const s of sides) {
      const f = new Frame(s.o, s.t, s.n);
      b.sides.push({ f, len: s.len });
      const open = this.sideIsOpen(f, s.len);
      if (open) this.facade(b, f, s.len, chunk, open);
      // back and side walls get real windows too (only tiny sheds keep a blank party wall)
      else if (b.floors >= 2) this.facade(b, f, s.len, chunk, 'back');
      else this.plainFacade(b, f, s.len, chunk);
    }
    if (b.enter) this.interiors.build(b, chunk);
    this.roof(b, chunk);
  }

  sideIsOpen(f, len) {
    let hits = 0;
    for (let i = 1; i <= 5; i++) {
      const p = f.at((len * i) / 6, 0, 3.5);
      if (isOpenGround(p.x, p.z)) hits++;
      else if (p.z > CANAL.zTop0 - 1 && p.z < CANAL.zTop1 + 1 && Math.abs(p.x) < CANAL.x1) hits++;
    }
    return hits >= 2 ? (hits >= 4 ? 'street' : 'partial') : null;
  }

  wallColor(b, rng, k = 0.1) {
    return b.tint.clone().multiplyScalar(1 - k + rng.next() * k * 2);
  }

  /** Detailed street-facing facade with real openings. */
  facade(b, f, len, chunk, open) {
    const rng = new RNG(Math.floor(b.seed * 1e6) + Math.floor(len * 13) + Math.floor(f.o.x * 7 + f.o.z * 3));
    const S = b.S;
    const wall = chunk.mb(b.wallKey);
    const uvOff = rng.range(0, 10);
    const bay = rng.range(S.bay[0], S.bay[1]);
    const nb = Math.max(1, Math.floor((len - 0.6) / bay));
    const margin = (len - nb * bay) / 2;
    const ww = Math.min(bay - 0.5, rng.range(S.win[0], S.win[1]));
    const wh = rng.range(S.winH[0], S.winH[1]);
    const sill = S.sill;
    const color = this.wallColor(b, rng, 0.02);

    // column stack types (Kowloon enclosures / balconies stack vertically)
    const cols = [];
    for (let c = 0; c < nb; c++) {
      let type = 'window';
      if (b.style === 'kowloon') type = rng.weighted([['window', 55], ['encl', 33], ['balc', 12]]);
      else if (b.style === 'tower') type = rng.weighted([['window', 85], ['balc', 15]]);
      cols.push({ type, frameTint: rng.chance(0.75) ? b.frameTint : new THREE.Color().setRGB(...rng.pick(FRAME_TINTS)), enclTint: new THREE.Color().setRGB(...rng.pick(ENCL_TINTS)) });
    }
    // symmetric-ish: mirror column types sometimes
    if (rng.chance(0.5)) for (let c = 0; c < nb / 2; c++) cols[nb - 1 - c].type = cols[c].type;

    // ground floor
    this.groundFloor(b, f, len, chunk, rng, bay, nb, margin, color, open);

    const back = open === 'back';
    const terraceEvery = !back && b.style === 'tower' && rng.chance(0.6) ? rng.int(5, 9) : 0;
    for (let fl = 1; fl < b.floors; fl++) {
      const y0 = S.groundH + (fl - 1) * S.fh;
      const y1 = y0 + S.fh;
      const terrace = terraceEvery && fl % terraceEvery === 0 && fl < b.floors - 1;
      // openings on this floor
      const ops = [];
      for (let c = 0; c < nb; c++) {
        const col = cols[c];
        const cx = margin + (c + 0.5) * bay;
        let kind = col.type;
        if (terrace) kind = 'terrace';
        else if (kind === 'window' && rng.chance(0.05)) kind = 'blank';
        if (kind === 'window' || kind === 'balc' || kind === 'terrace') {
          const w = kind === 'window' ? ww : Math.min(bay - 0.4, ww + 0.6);
          const h = kind === 'window' ? wh : Math.min(S.fh - 0.45, 2.2);
          const sl = kind === 'window' ? sill : 0.05;
          ops.push({ a: cx - w / 2, b: y0 + sl, w, h, kind, col, cx });
        } else ops.push({ kind, col, cx });
      }
      // wall bands
      const holes = ops.filter((o) => o.w);
      const minB = holes.length ? Math.min(...holes.map((o) => o.b)) : y1;
      const maxT = holes.length ? Math.max(...holes.map((o) => o.b + o.h)) : y1;
      wall.frameQuad(f, 0, y0, len, minB, 0, color, null, uvOff);
      wall.frameQuad(f, 0, maxT, len, y1, 0, color, null, uvOff);
      // window band between openings (handle differing heights by filling above/below)
      let u = 0;
      for (const o of holes) {
        if (o.a > u) wall.frameQuad(f, u, minB, o.a, maxT, 0, color, null, uvOff);
        if (o.b > minB) wall.frameQuad(f, o.a, minB, o.a + o.w, o.b, 0, color, null, uvOff);
        if (o.b + o.h < maxT) wall.frameQuad(f, o.a, o.b + o.h, o.a + o.w, maxT, 0, color, null, uvOff);
        u = o.a + o.w;
      }
      if (u < len) wall.frameQuad(f, u, minB, len, maxT, 0, color, null, uvOff);

      if (b.enter) b.holes.push({ side: b.sides.find((sd) => sd.f === f), level: fl, ops: holes.map((o) => ({ a: o.a, b: o.b, w: o.w, h: o.h, pass: o.kind !== 'window' })) });
      for (const o of ops) {
        if (o.w) this.opening(b, f, o, chunk, rng, S, color, uvOff, fl);
        if (o.kind === 'encl') this.enclosure(b, f, o.cx, bay, y0, chunk, rng, o.col);
        if (o.kind === 'balc') this.balcony(b, f, o.cx, bay, y0, chunk, rng, o.col);
        if (o.kind === 'terrace') this.terraceLedge(b, f, o.cx, bay, y0, chunk, rng);
        if (o.kind === 'window') this.windowExtras(b, f, o, chunk, rng, S);
      }
      // floor slab bands
      if (b.bands) chunk.mb('trim').box(f.matrix(len / 2, y0 + 0.06, 0.06), len, 0.14, 0.14, color.clone().multiplyScalar(0.9), { faces: 'pz py ny px nx' });
      if (b.style === 'brick' && fl === 1) chunk.mb('trim').box(f.matrix(len / 2, y0 - 0.12, 0.08), len, 0.24, 0.18, new THREE.Color(0.8, 0.78, 0.74), { faces: 'pz py ny px nx' });
    }
    // corner pilasters for towers / cornice for brick
    if (b.style === 'brick') {
      chunk.mb('trim').box(f.matrix(len / 2, b.height - 0.25, 0.22), len + 0.4, 0.5, 0.45, new THREE.Color(0.75, 0.72, 0.68), { faces: 'pz py ny px nx' });
      chunk.mb('trim').box(f.matrix(len / 2, b.height - 0.6, 0.1), len + 0.1, 0.18, 0.2, new THREE.Color(0.75, 0.72, 0.68), { faces: 'pz py ny px nx' });
    }
    // fire escapes on brick facades
    if (b.style === 'brick' && b.floors >= 3 && rng.chance(0.85)) {
      const n = len > 18 ? 2 : 1;
      for (let i = 0; i < n; i++) {
        const u = n === 1 ? len * rng.range(0.35, 0.65) : len * (0.27 + i * 0.46);
        this.ctx.fireEscapes.push({ f, u, b });
      }
    }
    // vines along the roof edge / down the facade
    const vines = back ? Math.floor(len / 14) : Math.floor(len / 6) + (b.style === 'tower' ? 3 : 0);
    for (let i = 0; i < vines; i++) {
      if (!rng.chance(back ? 0.3 : b.style === 'brick' ? 0.45 : 0.6)) continue;
      const u = rng.range(0.5, len - 0.5);
      const top = rng.chance(0.5) ? b.height : S.groundH + rng.int(1, b.floors - 1) * S.fh;
      this.ctx.spots.vines.push({ p: f.at(u, top, 0.08), n: f.n.clone(), t: f.t.clone(), len: Math.min(top - 0.2, rng.range(3, top)) });
    }
    // ivy climbing from the ground
    for (let i = 0; i < Math.floor(len / (back ? 16 : 8)); i++) {
      if (rng.chance(0.45)) this.ctx.spots.ivy.push({ p: f.at(rng.range(1, len - 1), 0, 0.06), n: f.n.clone(), t: f.t.clone(), h: rng.range(2.5, b.style === 'brick' ? 11 : 8) });
    }
  }

  opening(b, f, o, chunk, rng, S, color, uvOff, fl) {
    const d = S.reveal + (o.kind === 'balc' ? 0.6 : 0);
    const wall = chunk.mb(b.wallKey);
    const { a, w, h } = o;
    const yb = o.b;
    // reveals
    const P = (u, v, ww) => f.at(u, v, ww);
    const tn = f.t.clone(), ntn = f.t.clone().negate(), yn = f.y.clone(), nyn = f.y.clone().negate();
    wall.quadAuto(P(a, yb, 0), P(a, yb, -d), P(a, yb + h, -d), P(a, yb + h, 0), tn, [0, yb, d, yb, d, yb + h, 0, yb + h], color);
    wall.quadAuto(P(a + w, yb, 0), P(a + w, yb + h, 0), P(a + w, yb + h, -d), P(a + w, yb, -d), ntn, [0, yb, 0, yb + h, d, yb + h, d, yb], color);
    wall.quadAuto(P(a, yb + h, 0), P(a, yb + h, -d), P(a + w, yb + h, -d), P(a + w, yb + h, 0), nyn, [a, 0, a, d, a + w, d, a + w, 0], color.clone().multiplyScalar(0.85));
    wall.quadAuto(P(a, yb, 0), P(a + w, yb, 0), P(a + w, yb, -d), P(a, yb, -d), yn, [a, 0, a + w, 0, a + w, d, a, d], color);

    const boarded = o.kind === 'window' && rng.chance(0.06);
    if (boarded) {
      const wood = chunk.mb('wood');
      const n = Math.max(2, Math.round(h / 0.32));
      for (let i = 0; i < n; i++) {
        const m = f.matrix(a + w / 2, yb + (i + 0.5) * (h / n), -d + 0.08);
        m.multiply(new THREE.Matrix4().makeRotationZ(rng.range(-0.08, 0.08)));
        wood.box(m, w + 0.1, h / n - 0.03, 0.03, new THREE.Color(0.9, 0.85, 0.8).multiplyScalar(rng.range(0.7, 1.05)), { faces: 'pz px nx py ny', uvOffset: rng.next() * 5 });
      }
      return;
    }
    const gw = -d + 0.03;
    if (b.enter) {
      // walk-in building: shopfronts are smashed open, windows keep a few jagged shards
      if (o.kind !== 'shop') {
        const sh = chunk.mb('shards');
        const cell = rng.int(0, 15), cu = (cell % 4) / 4, cv = Math.floor(cell / 4) / 4;
        const gz = -d + 0.03;
        sh.quad(f.at(a, yb, gz), f.at(a + w, yb, gz), f.at(a + w, yb + h, gz), f.at(a, yb + h, gz), f.n, [cu, cv + 0.25, cu + 0.25, cv + 0.25, cu + 0.25, cv, cu, cv]);
      }
    } else {
    // glass with interior mapping
    const glass = chunk.mb('glass');
    const seed = rng.next();
    const room = [seed, rng.range(3, 6.5), rng.range(0.4, 1.6), o.kind === 'window' ? S.sill : 0.05];
    const q = [f.at(a, yb, gw), f.at(a + w, yb, gw), f.at(a + w, yb + h, gw), f.at(a, yb + h, gw)];
    const wins = [[0, 0, w, h], [w, 0, w, h], [w, h, w, h], [0, h, w, h]];
    for (let i = 0; i < 4; i++) {
      glass._vert(q[i], f.n, [0, 0, 1, 0, 1, 1, 0, 1][i * 2], [0, 0, 1, 0, 1, 1, 0, 1][i * 2 + 1], null, { aWin: wins[i], aRoom: room });
    }
    const base = glass.count - 4;
    glass.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
    }

    // frames
    const fr = chunk.mb('frame');
    const ft = o.col.frameTint.clone().multiplyScalar(rng.range(0.85, 1.05));
    const fw = 0.055, fd = 0.07, fz = gw + fd / 2;
    fr.box(f.matrix(a + fw / 2, yb + h / 2, fz), fw, h, fd, ft, { faces: 'pz px nx' });
    fr.box(f.matrix(a + w - fw / 2, yb + h / 2, fz), fw, h, fd, ft, { faces: 'pz px nx' });
    fr.box(f.matrix(a + w / 2, yb + h - fw / 2, fz), w, fw, fd, ft, { faces: 'pz ny' });
    fr.box(f.matrix(a + w / 2, yb + fw / 2, fz), w, fw, fd, ft, { faces: 'pz py' });
    const mullions = Math.max(1, Math.round(w / 0.7)) - 1;
    for (let i = 1; i <= mullions; i++) fr.box(f.matrix(a + (w * i) / (mullions + 1), yb + h / 2, fz), 0.045, h, fd, ft, { faces: 'pz px nx' });
    if (h > 1.2 && rng.chance(0.7)) fr.box(f.matrix(a + w / 2, yb + h * 0.68, fz), w, 0.045, fd, ft, { faces: 'pz py ny' });

    // sill & lintel
    const trim = chunk.mb('trim');
    if (o.kind === 'window') {
      trim.box(f.matrix(a + w / 2, yb - 0.04, 0.05), w + 0.18, 0.08, 0.2, color.clone().multiplyScalar(0.95), { faces: 'pz py ny px nx' });
      if (b.style === 'brick') trim.box(f.matrix(a + w / 2, yb + h + 0.11, 0.03), w + 0.24, 0.22, 0.06, new THREE.Color(0.82, 0.8, 0.76), { faces: 'pz py ny px nx' });
    }
  }

  windowExtras(b, f, o, chunk, rng, S) {
    const inst = this.ctx.instancer;
    const { a, w, h } = o;
    const yb = o.b;
    const rot = Math.atan2(f.n.x, f.n.z);
    // security cage (kowloon)
    if (b.style === 'kowloon' && rng.chance(0.32)) {
      const depth = rng.range(0.3, 0.55);
      const p = f.at(a + w / 2, yb - 0.08, depth / 2);
      const m = new THREE.Matrix4().compose(p, new THREE.Quaternion().setFromAxisAngle(UP, rot), new THREE.Vector3(w + 0.2, h + 0.2, depth));
      inst.add('cage', m);
      if (rng.chance(0.4)) this.ctx.spots.pots.push({ p: f.at(a + w / 2 + rng.range(-0.3, 0.3), yb - 0.05, depth * 0.6), r: rot });
    } else if (b.style !== 'tower' && rng.chance(0.13)) {
      // corrugated awning
      const m = f.matrix(a + w / 2, yb + h + 0.25, 0.35);
      m.multiply(new THREE.Matrix4().makeRotationX(0.35));
      chunk.mb('corrugated').box(m, w + 0.5, 0.03, 0.8, new THREE.Color(1, 1, 1).multiplyScalar(rng.range(0.7, 1)), { faces: 'py ny' });
    }
    // AC unit below/next to window
    if (b.style !== 'tower' ? rng.chance(0.3) : rng.chance(0.1)) {
      const side = rng.chance(0.6) ? 0 : (rng.chance(0.5) ? -1 : 1);
      const u = side === 0 ? a + w / 2 : side < 0 ? a - 0.55 : a + w + 0.55;
      if (u > 0.5) {
        const p = f.at(u, yb - (side === 0 ? 0.62 : -0.2), 0.0);
        inst.add(rng.chance(0.6) ? 'ac' : 'ac2', new THREE.Matrix4().compose(p, new THREE.Quaternion().setFromAxisAngle(UP, rot), new THREE.Vector3(0.95, 0.95, 0.95)));
      }
    }
  }

  /** Kowloon-style projecting enclosed balcony. */
  enclosure(b, f, cx, bay, y0, chunk, rng, col) {
    const depth = rng.range(0.7, 1.1);
    const w = bay - 0.16;
    const S = b.S;
    const h = S.fh - 0.08;
    const tint = col.enclTint.clone().multiplyScalar(rng.range(0.88, 1.05));
    const wall = chunk.mb(b.wallKey);
    const trim = chunk.mb('trim');
    const glassB = chunk.mb('glass');
    // slab
    trim.box(f.matrix(cx, y0 + 0.06, depth / 2), w + 0.1, 0.14, depth, tint.clone().multiplyScalar(0.9), { faces: 'pz py ny px nx' });
    // lower parapet (front + sides)
    const ph = rng.range(0.9, 1.1);
    wall.box(f.matrix(cx, y0 + 0.12 + ph / 2, depth - 0.06), w, ph, 0.12, tint, { faces: 'pz py px nx', uvOffset: rng.next() * 4 });
    wall.box(f.matrix(cx - w / 2 + 0.06, y0 + 0.12 + ph / 2, depth / 2), 0.12, ph, depth - 0.12, tint, { faces: 'nx px py' });
    wall.box(f.matrix(cx + w / 2 - 0.06, y0 + 0.12 + ph / 2, depth / 2), 0.12, ph, depth - 0.12, tint, { faces: 'nx px py' });
    // upper: glass panels or louvers
    const top = y0 + h - 0.05;
    const gy0 = y0 + 0.12 + ph;
    const gh = top - gy0 - 0.08;
    const louvers = rng.chance(0.35);
    if (louvers) {
      const lv = chunk.mb('louver');
      const lt = new THREE.Color().setRGB(...rng.pick(ENCL_TINTS)).multiplyScalar(0.9);
      for (let y = gy0 + 0.05; y < top - 0.1; y += 0.11) {
        const m = f.matrix(cx, y, depth - 0.08);
        m.multiply(new THREE.Matrix4().makeRotationX(-0.6));
        lv.box(m, w - 0.12, 0.012, 0.12, lt, { faces: 'py ny' });
      }
      // dark interior behind louvers
      const g = f.at(0, 0, 0);
      void g;
      chunk.mb('frame').box(f.matrix(cx, gy0 + gh / 2, depth - 0.2), w - 0.14, gh, 0.02, new THREE.Color(0.04, 0.04, 0.04), { faces: 'pz' });
    } else {
      const seed = rng.next();
      const gw = depth - 0.1;
      const a = cx - w / 2 + 0.08, ww = w - 0.16;
      const room = [seed, depth + rng.range(2.5, 5), 0.2, ph];
      const q = [f.at(a, gy0, gw), f.at(a + ww, gy0, gw), f.at(a + ww, gy0 + gh, gw), f.at(a, gy0 + gh, gw)];
      const wins = [[0, 0, ww, gh], [ww, 0, ww, gh], [ww, gh, ww, gh], [0, gh, ww, gh]];
      for (let i = 0; i < 4; i++) glassB._vert(q[i], f.n, 0, 0, null, { aWin: wins[i], aRoom: room });
      const base = glassB.count - 4;
      glassB.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
      const fr = chunk.mb('frame');
      const ft = col.frameTint;
      const n = Math.max(2, Math.round(ww / 0.6));
      for (let i = 0; i <= n; i++) fr.box(f.matrix(a + (ww * i) / n, gy0 + gh / 2, gw + 0.03), 0.045, gh, 0.06, ft, { faces: 'pz px nx' });
      fr.box(f.matrix(cx, gy0 + gh * 0.62, gw + 0.03), ww, 0.04, 0.06, ft, { faces: 'pz py ny' });
      fr.box(f.matrix(cx, top - 0.04, gw + 0.03), ww, 0.06, 0.07, ft, { faces: 'pz ny' });
      // side glass (dark, simple)
      fr.box(f.matrix(cx - w / 2 + 0.04, gy0 + gh / 2, depth / 2), 0.04, gh, depth - 0.1, ft.clone().multiplyScalar(0.6), { faces: 'nx px' });
      fr.box(f.matrix(cx + w / 2 - 0.04, gy0 + gh / 2, depth / 2), 0.04, gh, depth - 0.1, ft.clone().multiplyScalar(0.6), { faces: 'nx px' });
    }
    // roof: corrugated sheet sloping outward
    const m = f.matrix(cx, top + 0.12, depth / 2 + 0.12);
    m.multiply(new THREE.Matrix4().makeRotationX(0.2));
    chunk.mb('corrugated').box(m, w + 0.3, 0.025, depth + 0.4, new THREE.Color(1, 1, 1).multiplyScalar(rng.range(0.65, 1)), { faces: 'py ny' });
    if (rng.chance(0.25)) this.ctx.spots.pots.push({ p: f.at(cx + rng.range(-0.5, 0.5), top + 0.18, depth * 0.5), r: Math.atan2(f.n.x, f.n.z), roof: true });
    if (rng.chance(0.18)) this.ctx.spots.vines.push({ p: f.at(cx + rng.range(-0.6, 0.6), y0, depth + 0.02), n: f.n.clone(), t: f.t.clone(), len: Math.min(y0, rng.range(2, 9)) });
  }

  balcony(b, f, cx, bay, y0, chunk, rng) {
    const depth = rng.range(1.0, 1.4);
    const w = bay - 0.1;
    const trim = chunk.mb('trim');
    const col = this.wallColor(b, rng, 0.05);
    trim.box(f.matrix(cx, y0 + 0.08, depth / 2), w, 0.16, depth, col, { faces: 'pz py ny px nx' });
    if (b.enter) {
      const p0 = f.at(cx - w / 2, 0, 0), p1 = f.at(cx + w / 2, 0, depth);
      this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(Math.min(p0.x, p1.x), y0, Math.min(p0.z, p1.z)), new THREE.Vector3(Math.max(p0.x, p1.x), y0 + 0.16, Math.max(p0.z, p1.z))));
      const r0 = f.at(cx - w / 2, 0, depth - 0.12), r1 = f.at(cx + w / 2, 0, depth + 0.02);
      this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(Math.min(r0.x, r1.x), y0, Math.min(r0.z, r1.z)), new THREE.Vector3(Math.max(r0.x, r1.x), y0 + 1.2, Math.max(r0.z, r1.z))));
      for (const sx of [-1, 1]) {
        const s0 = f.at(cx + sx * w / 2 - 0.06, 0, 0), s1 = f.at(cx + sx * w / 2 + 0.06, 0, depth);
        this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(Math.min(s0.x, s1.x), y0, Math.min(s0.z, s1.z)), new THREE.Vector3(Math.max(s0.x, s1.x), y0 + 1.2, Math.max(s0.z, s1.z))));
      }
    }
    // railing: posts + rails
    const fr = chunk.mb('frame');
    const rc = new THREE.Color(0.25, 0.25, 0.24).multiplyScalar(rng.range(0.6, 1.6));
    if (b.style === 'tower' || rng.chance(0.5)) {
      chunk.mb(b.wallKey).box(f.matrix(cx, y0 + 0.16 + 0.5, depth - 0.05), w, 1.0, 0.1, col, { faces: 'pz nz py px nx' });
    } else {
      fr.box(f.matrix(cx, y0 + 1.1, depth - 0.05), w, 0.05, 0.05, rc, { faces: 'pz py ny nz' });
      for (let u = -w / 2 + 0.05; u <= w / 2; u += 0.14) fr.box(f.matrix(cx + u, y0 + 0.63, depth - 0.05), 0.022, 0.94, 0.022, rc, { faces: 'pz nz px nx' });
    }
    this.ctx.spots.pots.push({ p: f.at(cx + rng.range(-w / 3, w / 3), y0 + 0.16, depth * 0.55), r: Math.atan2(f.n.x, f.n.z), big: true });
    if (rng.chance(0.35)) this.ctx.spots.vines.push({ p: f.at(cx + rng.range(-w / 3, w / 3), y0 + 0.1, depth + 0.03), n: f.n.clone(), t: f.t.clone(), len: Math.min(y0 - 0.5, rng.range(2, 8)) });
  }

  terraceLedge(b, f, cx, bay, y0, chunk, rng) {
    const depth = 1.6;
    chunk.mb('trim').box(f.matrix(cx, y0 + 0.1, depth / 2), bay + 0.02, 0.2, depth, this.wallColor(b, rng, 0.05), { faces: 'pz py ny px nx' });
    if (b.enter) {
      const p0 = f.at(cx - bay / 2, 0, 0), p1 = f.at(cx + bay / 2, 0, depth);
      this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(Math.min(p0.x, p1.x), y0, Math.min(p0.z, p1.z)), new THREE.Vector3(Math.max(p0.x, p1.x), y0 + 0.2, Math.max(p0.z, p1.z))));
      const r0 = f.at(cx - bay / 2, 0, depth - 0.16), r1 = f.at(cx + bay / 2, 0, depth);
      this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(Math.min(r0.x, r1.x), y0, Math.min(r0.z, r1.z)), new THREE.Vector3(Math.max(r0.x, r1.x), y0 + 1.1, Math.max(r0.z, r1.z))));
    }
    chunk.mb(b.wallKey).box(f.matrix(cx, y0 + 0.65, depth - 0.08), bay + 0.02, 0.9, 0.16, b.tint, { faces: 'pz nz py' });
    this.ctx.spots.terraces.push({ p: f.at(cx, y0 + 0.2, depth * 0.45), r: Math.atan2(f.n.x, f.n.z), w: bay });
    if (rng.chance(0.5)) this.ctx.spots.vines.push({ p: f.at(cx + rng.range(-1, 1), y0 + 0.5, depth + 0.02), n: f.n.clone(), t: f.t.clone(), len: Math.min(y0, rng.range(4, 16)) });
  }

  groundFloor(b, f, len, chunk, rng, bay, nb, margin, color, open) {
    const S = b.S;
    const H = S.groundH;
    const wall = chunk.mb(b.wallKey);
    const inst = this.ctx.instancer;
    const rot = Math.atan2(f.n.x, f.n.z);
    const shopTop = H - 0.75;
    if (open === 'back') {
      // service side: plain wall with the odd steel door, no shopfronts or signs
      wall.frameQuad(f, 0, 0, len, H, 0, color, null, 0);
      chunk.mb('trim').box(f.matrix(len / 2, 0.25, 0.04), len, 0.5, 0.08, new THREE.Color(0.65, 0.63, 0.6), { faces: 'pz py px nx' });
      if (rng.chance(0.5)) chunk.mb('metal').box(f.matrix(rng.range(1.2, len - 1.2), 1.1, 0.03), 1.0, 2.2, 0.06, new THREE.Color(0.75, 0.75, 0.75), { faces: 'pz px nx py' });
      return;
    }
    const ops = [];
    for (let c = 0; c < nb; c++) {
      const cx = margin + (c + 0.5) * bay;
      if (rng.chance(0.07)) continue;
      ops.push({ a: cx - bay / 2 + 0.25, w: bay - 0.5, cx, kind: b.style === 'brick' ? rng.weighted([['door', 30], ['shopwin', 45], ['shutter', 25]]) : rng.weighted([['shutter', 50], ['shop', 50]]) });
    }
    if (b.enter) {
      // walk-in: half the shutters were forced open; make sure every street side has a way in
      for (const o of ops) if (o.kind === 'shutter' && rng.chance(0.5)) o.kind = 'shop';
      if (ops.length && !ops.some((o) => o.kind === 'shop' || o.kind === 'door')) ops[Math.floor(ops.length / 2)].kind = b.style === 'brick' ? 'door' : 'shop';
      const top = (o) => (o.kind === 'door' ? 2.4 : shopTop);
      b.holes.push({ side: b.sides.find((sd) => sd.f === f), level: 0, ops: ops.filter((o) => o.kind !== 'shutter').map((o) => {
        const bottom = o.kind === 'shopwin' ? 0.7 : 0.02;
        return { a: o.a, b: bottom, w: o.w, h: top(o) - bottom, pass: o.kind === 'shop' || o.kind === 'door' };
      }) });
    }
    // wall above openings & piers
    wall.frameQuad(f, 0, shopTop, len, H, 0, color, null, 0);
    let u = 0;
    for (const o of ops) {
      const top = o.kind === 'door' ? 2.4 : shopTop;
      if (o.a > u) wall.frameQuad(f, u, 0, o.a, shopTop, 0, color, null, 0);
      if (top < shopTop) wall.frameQuad(f, o.a, top, o.a + o.w, shopTop, 0, color, null, 0);
      if (o.kind === 'shopwin') wall.frameQuad(f, o.a, 0, o.a + o.w, 0.7, 0, color, null, 0);
      u = o.a + o.w;
    }
    if (u < len) wall.frameQuad(f, u, 0, len, shopTop, 0, color, null, 0);
    // base plinth
    chunk.mb('trim').box(f.matrix(len / 2, 0.25, 0.04), len, 0.5, 0.08, new THREE.Color(0.65, 0.63, 0.6), { faces: 'pz py px nx' });

    for (const o of ops) {
      const bottom = o.kind === 'shopwin' ? 0.7 : 0.02;
      const top = o.kind === 'door' ? 2.4 : shopTop;
      const ob = { a: o.a, b: bottom, w: o.w, h: top - bottom, kind: o.kind === 'door' ? 'balc' : 'shop', col: { frameTint: new THREE.Color(0.2, 0.2, 0.2) } };
      if (o.kind === 'shutter') {
        // reveal + shutter model
        const d = 0.25;
        wall.quadAuto(f.at(o.a, 0, 0), f.at(o.a, 0, -d), f.at(o.a, top, -d), f.at(o.a, top, 0), f.t.clone(), [0, 0, d, 0, d, top, 0, top], color);
        wall.quadAuto(f.at(o.a + o.w, 0, 0), f.at(o.a + o.w, top, 0), f.at(o.a + o.w, top, -d), f.at(o.a + o.w, 0, -d), f.t.clone().negate(), [0, 0, 0, top, d, top, d, 0], color);
        wall.quadAuto(f.at(o.a, top, 0), f.at(o.a, top, -d), f.at(o.a + o.w, top, -d), f.at(o.a + o.w, top, 0), f.y.clone().negate(), [0, 0, 0, d, o.w, d, o.w, 0], color);
        const t = inst.get('shutter');
        if (t) {
          const p = f.at(o.cx, 0, -d + 0.02);
          inst.add(rng.chance(0.55) ? 'shutter' : 'shutterG', new THREE.Matrix4().compose(p, new THREE.Quaternion().setFromAxisAngle(UP, rot), new THREE.Vector3(o.w / t.size.x, top / t.size.y, 1)));
        }
      } else {
        this.opening(b, f, { ...ob, kind: 'window' === ob.kind ? 'window' : 'shop' }, chunk, rng, { ...S, reveal: 0.25, sill: 0.02 }, color, 0, 0);
      }
    }
    // signboard over the shops
    if (b.style !== 'brick' || rng.chance(0.4)) {
      const sw = Math.min(len - 1, rng.range(3, 9));
      const su = rng.range(sw / 2 + 0.5, len - sw / 2 - 0.5);
      this.ctx.signs.push({ f, u: su, v: shopTop + 0.37, w: sw, h: 0.75, out: 0.12, vertical: false });
    }
    // projecting vertical signs in narrow kowloon streets
    if (b.style === 'kowloon' && open === 'street') {
      const n = Math.floor(len / 9);
      for (let i = 0; i < n; i++) {
        if (!rng.chance(0.55)) continue;
        const fl = rng.int(1, Math.min(4, b.floors - 1));
        this.ctx.signs.push({ f, u: rng.range(1, len - 1), v: S.groundH + (fl - 1) * S.fh + rng.range(0.5, 1.5), w: rng.range(0.9, 1.4), h: rng.range(3, 4.5), out: rng.range(0.9, 1.6), vertical: true });
      }
    }
    // shop awning
    if (b.style !== 'tower' && rng.chance(0.4)) {
      const m = f.matrix(len / 2, shopTop - 0.1, 0.9);
      m.multiply(new THREE.Matrix4().makeRotationX(0.25));
      chunk.mb('corrugated').box(m, Math.min(len - 0.6, rng.range(4, 12)), 0.03, 1.8, new THREE.Color(1, 1, 1).multiplyScalar(rng.range(0.6, 0.95)), { faces: 'py ny' });
    }
  }

  /** Blank party wall (sometimes with a few windows high up). */
  plainFacade(b, f, len, chunk) {
    const rng = new RNG(Math.floor(b.seed * 1e5) + 17);
    const wall = chunk.mb(b.wallKey === 'brick' || b.wallKey === 'brick2' ? b.wallKey : 'concrete');
    const color = b.wallKey.startsWith('brick') ? b.tint : new THREE.Color(0.85, 0.85, 0.83).multiplyScalar(rng.range(0.85, 1.05));
    const lite = b.floors > 8 && rng.chance(0.6);
    if (!lite) {
      wall.frameQuad(f, 0, 0, len, b.height, 0, color, null, rng.range(0, 10));
    } else {
      // windows only above floor 4: flush glass, cheap
      const S = b.S;
      const yStart = S.groundH + 3 * S.fh;
      wall.frameQuad(f, 0, 0, len, yStart, 0, color, null, 0);
      const bay = 3.2, nb = Math.max(1, Math.floor(len / bay)), margin = (len - nb * bay) / 2;
      const ww = 1.3, wh = 1.3;
      for (let fl = 4; fl < b.floors; fl++) {
        const y0 = S.groundH + (fl - 1) * S.fh;
        const sb = y0 + 0.9;
        wall.frameQuad(f, 0, y0, len, sb, 0, color, null, 0);
        wall.frameQuad(f, 0, sb + wh, len, y0 + S.fh, 0, color, null, 0);
        let u = 0;
        for (let c = 0; c < nb; c++) {
          const a = margin + (c + 0.5) * bay - ww / 2;
          wall.frameQuad(f, u, sb, a, sb + wh, 0, color, null, 0);
          const glass = chunk.mb('glass');
          const room = [rng.next(), 4, 0.8, 0.9];
          const q = [f.at(a, sb, 0.01), f.at(a + ww, sb, 0.01), f.at(a + ww, sb + wh, 0.01), f.at(a, sb + wh, 0.01)];
          const wins = [[0, 0, ww, wh], [ww, 0, ww, wh], [ww, wh, ww, wh], [0, wh, ww, wh]];
          for (let i = 0; i < 4; i++) glass._vert(q[i], f.n, 0, 0, null, { aWin: wins[i], aRoom: room });
          const base = glass.count - 4;
          glass.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
          u = a + ww;
        }
        wall.frameQuad(f, u, sb, len, sb + wh, 0, color, null, 0);
      }
    }
    if (rng.chance(0.5)) this.ctx.spots.ivy.push({ p: f.at(rng.range(1, len - 1), 0, 0.06), n: f.n.clone(), t: f.t.clone(), h: rng.range(4, 14), big: true });
  }

  roof(b, chunk) {
    const rng = new RNG(Math.floor(b.seed * 1e7) + 5);
    const { x0, z0, x1, z1, height } = b;
    const roof = chunk.mb('roof');
    const c = new THREE.Color(0.85, 0.85, 0.82).multiplyScalar(rng.range(0.8, 1.05));
    for (const r of b.roofHole ? minusRect({ x0, x1, z0, z1 }, b.roofHole) : [{ x0, x1, z0, z1 }]) {
      roof.quad(new THREE.Vector3(r.x0, height, r.z1), new THREE.Vector3(r.x1, height, r.z1), new THREE.Vector3(r.x1, height, r.z0), new THREE.Vector3(r.x0, height, r.z0), UP, [r.x0, r.z1, r.x1, r.z1, r.x1, r.z0, r.x0, r.z0], c);
    }
    // parapet
    const ph = b.style === 'brick' ? 0.9 : rng.range(0.9, 1.3);
    const wall = chunk.mb(b.wallKey === 'tile' ? 'concrete' : b.wallKey);
    const t = 0.25;
    const pc = b.tint.clone().multiplyScalar(0.95);
    const cxm = (x0 + x1) / 2, czm = (z0 + z1) / 2, wx = x1 - x0, wz = z1 - z0;
    const M = (x, y, z) => new THREE.Matrix4().makeTranslation(x, y, z);
    wall.box(M(cxm, height + ph / 2, z1 - t / 2), wx, ph, t, pc, { faces: 'pz nz py' });
    wall.box(M(cxm, height + ph / 2, z0 + t / 2), wx, ph, t, pc, { faces: 'pz nz py' });
    wall.box(M(x1 - t / 2, height + ph / 2, czm), t, ph, wz - 2 * t, pc, { faces: 'px nx py' });
    wall.box(M(x0 + t / 2, height + ph / 2, czm), t, ph, wz - 2 * t, pc, { faces: 'px nx py' });

    const inst = this.ctx.instancer;
    // stair / lift house
    if (rng.chance(0.75) && !b.enter) {
      const sw = rng.range(3, 5), sd = rng.range(3, 5), sh = rng.range(2.6, 3.4);
      const sx = rng.range(x0 + sw / 2 + 1, x1 - sw / 2 - 1), sz = rng.range(z0 + sd / 2 + 1, z1 - sd / 2 - 1);
      if (x1 - x0 > sw + 2 && z1 - z0 > sd + 2) {
        wall.box(M(sx, height + sh / 2, sz), sw, sh, sd, pc, { faces: 'px nx pz nz' });
        roof.box(M(sx, height + sh + 0.05, sz), sw + 0.2, 0.1, sd + 0.2, c, { faces: 'py px nx pz nz' });
        if (rng.chance(0.6)) inst.place('tank', sx + rng.range(-0.5, 0.5), height + sh + 0.1, sz, rng.next() * 6, rng.range(0.9, 1.3));
      }
    }
    // clutter: tanks, dishes, antennas, AC units
    const area = (x1 - x0) * (z1 - z0);
    const n = Math.floor(area / 70);
    for (let i = 0; i < n; i++) {
      const x = rng.range(x0 + 1.2, x1 - 1.2), z = rng.range(z0 + 1.2, z1 - 1.2);
      const k = rng.weighted([['tank', 2], ['dish', 3], ['antenna', 3], ['ac', 2], ['shrub', 3], ['nothing', 2]]);
      if (k === 'tank') inst.place('tank', x, height, z, rng.next() * 6, rng.range(0.8, 1.2));
      if (k === 'dish') inst.place('dish', x, height, z, rng.next() * 6, rng.range(0.8, 1.4));
      if (k === 'antenna') inst.place('antenna', x, height, z, rng.next() * 6, rng.range(0.8, 1.5));
      if (k === 'ac') inst.place(rng.chance(0.5) ? 'ac' : 'ac2', x, height, z, rng.next() * 6, 1);
      if (k === 'shrub') this.ctx.spots.roofs.push({ p: new THREE.Vector3(x, height, z), big: rng.chance(0.2) });
    }
    // dishes on parapets facing the sky
    for (let i = 0; i < 3; i++) {
      if (!rng.chance(0.5)) continue;
      const side = rng.int(0, 3);
      const x = side < 2 ? rng.range(x0 + 1, x1 - 1) : side === 2 ? x1 - 0.3 : x0 + 0.3;
      const z = side >= 2 ? rng.range(z0 + 1, z1 - 1) : side === 0 ? z1 - 0.3 : z0 + 0.3;
      inst.place('dish', x, height + ph, z, rng.next() * 6, rng.range(0.7, 1.0));
    }
    // rooftop billboards on some kowloon/tower buildings
    if (b.style !== 'brick' && rng.chance(0.12)) {
      this.ctx.billboards.push({ x: (x0 + x1) / 2, z: (z0 + z1) / 2, y: height, w: Math.min(x1 - x0, z1 - z0) * 0.8, yaw: rng.pick([0, Math.PI / 2, Math.PI, -Math.PI / 2]) });
    }
    this.ctx.spots.roofEdges.push({ x0, z0, x1, z1, y: height + ph });
  }

  emit(chunks) {
    const group = this.ctx.group;
    let tris = 0;
    for (const ch of chunks) {
      for (const [key, mb] of ch.b) {
        if (mb.empty) continue;
        const geo = mb.build();
        const mesh = new THREE.Mesh(geo, this.mats[key]);
        mesh.castShadow = key !== 'glass';
        mesh.receiveShadow = true;
        mesh.matrixAutoUpdate = false;
        group.add(mesh);
        tris += geo.index.count / 3;
      }
    }
    this.tris = tris;
  }
}

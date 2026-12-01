import * as THREE from 'three';
import { templateFromGLTF } from '../util/instancer.js';
import { MeshBuilder } from '../util/geo.js';
import { RNG, fbm } from '../util/rng.js';
import { foliagePatch, globalUniforms } from './materials.js';
import { isOpenGround, onSidewalk, streetAt, STREETS, CANAL, PLAY_BOUNDS, PARK, inRect, inPond } from './layout.js';
import { createVineTextures, createLitterTexture } from './textures.js';

const UP = new THREE.Vector3(0, 1, 0);
const BASE = import.meta.env.BASE_URL + 'assets/';

export const PLANTS = {
  shrub01: ['shrub_01', () => true],
  shrub02a: ['shrub_02', (n) => n === 'shrub_02_a'], shrub02b: ['shrub_02', (n) => n === 'shrub_02_b'],
  shrub02c: ['shrub_02', (n) => n === 'shrub_02_c'], shrub02d: ['shrub_02', (n) => n === 'shrub_02_d'],
  shrub04: ['shrub_04', () => true],
  shrub03a: ['shrub_03', (n) => n === 'shrub_03_a'], shrub03b: ['shrub_03', (n) => n === 'shrub_03_b'],
  fernB: ['fern_02', (n) => n === 'fern_02_b'], fernC: ['fern_02', (n) => n === 'fern_02_c'], fernA: ['fern_02', (n) => n === 'fern_02_a'],
  grassTallA: ['grass_medium_01', (n) => n.startsWith('grass_medium_01_tall_a')], grassTallB: ['grass_medium_01', (n) => n.startsWith('grass_medium_01_tall_b')],
  grassLarge: ['grass_medium_01', (n) => n.startsWith('grass_medium_01_large_b')], grassMid: ['grass_medium_01', (n) => n.startsWith('grass_medium_01_mid_b')],
  grass2d: ['grass_medium_02', (n) => n === 'grass_medium_02_d'], grass2e: ['grass_medium_02', (n) => n === 'grass_medium_02_e'],
  nettleA: ['nettle_plant', (n) => n.startsWith('nettle_plant_tall_a')], nettleB: ['nettle_plant', (n) => n.startsWith('nettle_plant_tall_b')],
  weedA: ['weed_plant_02', (n) => n.startsWith('weed_plant_02_a')], weedB: ['weed_plant_02', (n) => n.startsWith('weed_plant_02_b')],
  celA: ['celandine_01', (n) => n.startsWith('celandine_01_a')], celC: ['celandine_01', (n) => n.startsWith('celandine_01_c')],
  dandA: ['dandelion_01', (n) => n.startsWith('dandelion_01_a')], dandB: ['dandelion_01', (n) => n.startsWith('dandelion_01_b')],
};

export class Vegetation {
  constructor(ctx) {
    this.ctx = ctx;
    this.rng = new RNG(555);
    this.trees = [];
    this.grassChunks = [];
  }

  async load() {
    const { assets, materials, instancer } = this.ctx;
    const ids = ['island_tree_01', 'island_tree_02', 'island_tree_03'];
    const [l0, l1] = await Promise.all([Promise.all(ids.map((i) => assets.gltf(i))), Promise.all(ids.map((i) => assets.gltf(i + '_lod1')))]);
    this.species = ids.map((id, i) => {
      const t0 = templateFromGLTF(l0[i], { center: false });
      const t1 = templateFromGLTF(l1[i], { center: false });
      const h = t0.size.y;
      const conv = (tpl) => {
        for (const p of tpl.parts) {
          const leaves = /leaves/.test(p.material.name);
          p.material = materials.foliage(p.material, { bend: leaves ? 0.05 : 0.05, flutter: leaves ? 0.012 : 0, height: h, translucency: leaves ? 0.7 : 0, tint: leaves ? 0xf2ffe6 : 0xffffff });
          if (!leaves) {
            // trunks get a mossy coat too
            p.material.userData.mossy = true;
          }
        }
        return tpl;
      };
      return { id, lod0: conv(t0), lod1: conv(t1), height: h };
    });
    // small plants
    const models = [...new Set(Object.values(PLANTS).map((d) => d[0]))];
    const loaded = {};
    await Promise.all(models.map(async (m) => { loaded[m] = await assets.gltf(m); }));
    for (const [name, [model, filter]] of Object.entries(PLANTS)) {
      const tpl = templateFromGLTF(loaded[model], { filter, center: true });
      if (!tpl.parts.length) { console.warn('empty plant', name); continue; }
      const grassy = /^(grass|nettle|weed)/.test(name);
      for (const p of tpl.parts) p.material = materials.foliage(p.material, { bend: 0.06, flutter: 0.01, height: tpl.size.y, translucency: 0.55, tint: grassy ? 0x9fb08a : 0xe8f0e0 });
      instancer.define(name, tpl, { castShadow: tpl.size.y > 0.5 });
    }
    // 3D hanging vines and ivy patches built from real leaf cards (tools/ue/vines_blender.py)
    const v3 = await assets.gltf('vines_3d');
    for (const L of [2, 4, 7, 12]) for (const k of [0, 1]) this.defineVine(v3, `hang_${L}_${k}`, true);
    for (const z of ['s', 'm', 'l']) for (const k of [0, 1]) this.defineVine(v3, `ivy_${z}_${k}`, false);
    const leafUrl = BASE + 'misc/leaves.png';
    [this.vineTex, this.litterTex] = await Promise.all([createVineTextures(leafUrl), createLitterTexture(leafUrl)]);
    Object.assign(this.ctx.generatedTextures, { vine: this.vineTex.vine, ivy: this.vineTex.ivy, litter: this.litterTex });
  }

  build() {
    this.placeTrees();
    this.placePlants();
    this.buildGrass();
    this.buildVines();
    this.buildLitter();
    this.buildRubble();
  }

  // ---------- trees -------------------------------------------------------
  placeTrees() {
    const rng = this.rng.fork(1);
    const S = this.ctx.spots;
    const add = (x, y, z, sp, scale) => {
      const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromAxisAngle(UP, rng.next() * Math.PI * 2), new THREE.Vector3(scale, scale * rng.range(0.9, 1.1), scale));
      this.trees.push({ sp, m, pos: new THREE.Vector3(x, y + 3, z) });
      if (y < 1) this.ctx.obbs.push({ m: new THREE.Matrix4().makeTranslation(x, 2, z), size: new THREE.Vector3(0.6, 4, 0.6) });
    };
    for (const t of S.streetTrees) {
      const sp = t.big ? rng.weighted([[0, 60], [1, 40]]) : rng.weighted([[1, 50], [2, 50]]);
      const target = t.big ? rng.range(8.5, 12.5) : rng.range(5, 8);
      add(t.x, 0.15, t.z, sp, target / this.species[sp].height);
      this.ctx.spots.planters.push({ x: t.x, z: t.z });
    }
    // wild trees in the reclaimed avenue
    const og = this.ctx.overgrowth;
    for (let i = 0; i < 120; i++) {
      const x = rng.range(-8, 8), z = rng.range(-20, 236);
      if ((z > 52 && z < 80) || (z > 146 && z < 170)) continue;
      if (og.sample(x, z)[0] < 0.75) continue;
      if (this.trees.some((t) => Math.hypot(t.pos.x - x, t.pos.z - z) < 7)) continue;
      const sp = rng.pick([0, 1, 2]);
      add(x, 0, z, sp, rng.range(6, 11) / this.species[sp].height);
    }
    // the park forest
    for (const t of S.parkTrees ?? []) {
      const sp = rng.pick([0, 1, 2]);
      add(t.x, 0, t.z, sp, t.s / this.species[sp].height);
    }
    // rooftops & terraces
    for (const r of S.roofs) if (r.big && rng.chance(0.5)) add(r.p.x, r.p.y, r.p.z, 2, rng.range(1.0, 1.8));
    for (const t of S.terraces) if (rng.chance(0.45)) add(t.p.x, t.p.y, t.p.z, rng.pick([1, 2]), rng.range(0.9, 1.5));

    // build instanced meshes per species / lod / part
    this.treeMeshes = this.species.map((sp, si) => {
      const list = this.trees.filter((t) => t.sp === si);
      const mk = (tpl) => tpl.parts.map((p) => {
        const im = new THREE.InstancedMesh(p.geometry, p.material, Math.max(1, list.length));
        im.count = 0;
        im.castShadow = true;
        im.receiveShadow = true;
        im.frustumCulled = false;
        this.ctx.group.add(im);
        return im;
      });
      return { list, lod0: mk(sp.lod0), lod1: mk(sp.lod1) };
    });
    this.updateTreeLOD(new THREE.Vector3(0, 0, 0), true);
  }

  updateTreeLOD(cam, force = false) {
    if (!this.treeMeshes) return;
    const near = this.ctx.quality.treeNear;
    for (const tm of this.treeMeshes) {
      let n0 = 0, n1 = 0;
      for (const t of tm.list) {
        const d = t.pos.distanceTo(cam);
        if (d < near) { for (const im of tm.lod0) im.setMatrixAt(n0, t.m); n0++; }
        else { for (const im of tm.lod1) im.setMatrixAt(n1, t.m); n1++; }
      }
      for (const im of tm.lod0) { if (force || im.count !== n0 || n0) { im.count = n0; im.instanceMatrix.needsUpdate = true; } }
      for (const im of tm.lod1) { if (force || im.count !== n1 || n1) { im.count = n1; im.instanceMatrix.needsUpdate = true; } }
    }
  }

  // ---------- shrubs, ferns, weeds ------------------------------------------
  placePlants() {
    const rng = this.rng.fork(2);
    const inst = this.ctx.instancer;
    const og = this.ctx.overgrowth;
    const S = this.ctx.spots;
    const put = (name, x, y, z, s) => inst.place(name, x, y, z, rng.next() * Math.PI * 2, s);
    const groundY = (x, z) => (onSidewalk(x, z) || (z > CANAL.walkN[0] && z < CANAL.walkN[1]) || (z > CANAL.walkS[0] && z < CANAL.walkS[1]) ? 0.15 : 0);
    // scatter over open ground by overgrowth
    for (let x = -186; x < 186; x += 1.1) {
      for (let z = -68; z < 146; z += 1.1) {
        const jx = x + rng.range(-0.5, 0.5), jz = z + rng.range(-0.5, 0.5);
        if (!isOpenGround(jx, jz)) continue;
        const g = og.sample(jx, jz)[0];
        if (g < 0.25) continue;
        const r = rng.next();
        const y = groundY(jx, jz);
        if (r < g * 0.05) put(rng.pick(['shrub02a', 'shrub02b', 'shrub02c', 'shrub02d', 'shrub04', 'shrub01']), jx, y, jz, rng.range(0.6, 1.2));
        else if (r < g * 0.13) put(rng.pick(['fernB', 'fernC', 'fernA']), jx, y, jz, rng.range(1.0, 1.8));
        else if (r < g * 0.3) put(rng.pick(['grassTallA', 'grassTallB', 'grassLarge', 'grass2d', 'grass2e']), jx, y, jz, rng.range(1.3, 2.3));
        else if (r < g * 0.4) put(rng.pick(['nettleA', 'nettleB', 'shrub03a', 'shrub03b']), jx, y, jz, rng.range(1.8, 3.2));
        else if (r < g * 0.48) put(rng.pick(['celA', 'celC', 'dandA', 'dandB', 'weedA', 'weedB']), jx, y, jz, rng.range(1.2, 2.2));
      }
    }
    // park undergrowth: shrubs, ferns and tall grass between the trees, reeds at the pond edge
    for (let x = PARK.x0; x < PARK.x1; x += 1.6) {
      for (let z = PARK.z0; z < PARK.z1; z += 1.6) {
        const jx = x + rng.range(-0.7, 0.7), jz = z + rng.range(-0.7, 0.7);
        if (inPond(jx, jz, 1) || !isOpenGround(jx, jz)) continue;
        const r = rng.next();
        if (r < 0.05) put(rng.pick(['shrub02a', 'shrub02b', 'shrub02c', 'shrub02d', 'shrub04', 'shrub01']), jx, 0, jz, rng.range(0.8, 1.5));
        else if (r < 0.14) put(rng.pick(['fernB', 'fernC', 'fernA']), jx, 0, jz, rng.range(1.2, 2.2));
        else if (r < 0.3) put(rng.pick(['grassTallA', 'grassTallB', 'grassLarge', 'grass2d', 'grass2e']), jx, 0, jz, rng.range(1.4, 2.6));
        else if (r < 0.36) put(rng.pick(['nettleA', 'nettleB', 'shrub03a', 'shrub03b']), jx, 0, jz, rng.range(1.8, 3.2));
        else if (r < 0.42) put(rng.pick(['celA', 'celC', 'dandA', 'dandB', 'weedA', 'weedB']), jx, 0, jz, rng.range(1.2, 2.2));
      }
    }
    // weeds along wall bases and curbs (sparser, everywhere)
    for (let i = 0; i < 2600; i++) {
      const s = rng.pick(STREETS);
      const alongZ = s.axis === 'z';
      const t = rng.next();
      const along = alongZ ? s.z0 + t * (s.z1 - s.z0) : s.x0 + t * (s.x1 - s.x0);
      const side = rng.chance(0.5);
      const off = rng.chance(0.6) ? rng.range(0.05, 0.35) : (s.walk ? s.walk + rng.range(-0.15, 0.15) : rng.range(0.05, 0.4));
      const across = side ? (alongZ ? s.x0 : s.z0) + off : (alongZ ? s.x1 : s.z1) - off;
      const [x, z] = alongZ ? [across, along] : [along, across];
      if (!isOpenGround(x, z)) continue;
      put(rng.pick(['grassTallA', 'grassMid', 'nettleA', 'weedA', 'weedB', 'celA', 'dandA', 'grass2d', 'fernA', 'shrub03a']), x, groundY(x, z), z, rng.range(1.1, 2.2));
    }
    // planters under street trees: dense shrubs
    for (const p of S.planters) for (let k = 0; k < 6; k++) put(rng.pick(['fernB', 'fernC', 'shrub03a', 'grassLarge', 'grass2e', 'nettleA']), p.x + rng.range(-1.2, 1.2), 0.15, p.z + rng.range(-1.2, 1.2), rng.range(1.3, 2.6));
    // around wrecks
    for (const w of S.wrecks) for (let k = 0; k < 8; k++) {
      const a = rng.next() * Math.PI * 2, r = w.r * rng.range(0.5, 1.3);
      put(rng.pick(['shrub02a', 'shrub02c', 'fernB', 'grassTallA', 'grass2e', 'nettleB']), w.x + Math.cos(a) * r, 0, w.z + Math.sin(a) * r, rng.range(0.8, 2.4));
    }
    // balconies, roofs, terraces
    for (const p of S.pots) put(rng.pick(['shrub02b', 'shrub04', 'fernB', 'shrub01', 'grass2e']), p.p.x, p.p.y, p.p.z, p.big ? rng.range(0.6, 1.0) : rng.range(0.35, 0.6));
    for (const r of S.roofs) put(rng.pick(['shrub02a', 'shrub02c', 'shrub01', 'shrub04', 'fernC']), r.p.x, r.p.y, r.p.z, rng.range(0.7, 1.3));
    for (const t of S.terraces) for (let k = 0; k < 3; k++) put(rng.pick(['shrub02a', 'shrub02b', 'shrub04', 'fernB']), t.p.x + rng.range(-t.w / 3, t.w / 3), t.p.y, t.p.z, rng.range(0.6, 1.0));
    // roof edges: weeds & shrubs on parapets
    for (const e of S.roofEdges) {
      const n = Math.floor(((e.x1 - e.x0) + (e.z1 - e.z0)) / 4);
      for (let k = 0; k < n; k++) {
        if (!rng.chance(0.45)) continue;
        const side = rng.int(0, 3);
        const x = side < 2 ? rng.range(e.x0, e.x1) : side === 2 ? e.x0 + 0.12 : e.x1 - 0.12;
        const z = side >= 2 ? rng.range(e.z0, e.z1) : side === 0 ? e.z0 + 0.12 : e.z1 - 0.12;
        put(rng.pick(['grassTallA', 'grass2e', 'shrub03a', 'fernA', 'shrub02b']), x, e.y, z, rng.range(0.8, 2.0) * (rng.chance(0.2) ? 0.5 : 1));
      }
    }
  }

  // ---------- grass blades ----------------------------------------------------
  buildGrass() {
    const q = this.ctx.quality.grass;
    const rng = this.rng.fork(3);
    const og = this.ctx.overgrowth;
    // clump geometry: 7 curved blades
    const blades = 7, segs = 4;
    const pos = [], nor = [], uv = [], col = [], idx = [];
    for (let b = 0; b < blades; b++) {
      const a = rng.next() * Math.PI * 2;
      const ox = Math.cos(a) * rng.range(0, 0.16), oz = Math.sin(a) * rng.range(0, 0.16);
      const facing = rng.next() * Math.PI;
      const fx = Math.cos(facing), fz = Math.sin(facing);
      const lean = rng.range(0.1, 0.45);
      const h = rng.range(0.65, 1.0);
      const w = rng.range(0.025, 0.045);
      const base = pos.length / 3;
      for (let s = 0; s <= segs; s++) {
        const t = s / segs;
        const bend = lean * t * t;
        const cx = ox + fz * bend, cz = oz - fx * bend;
        const ww = w * (1 - t * 0.92);
        pos.push(cx - fx * ww, t * h, cz - fz * ww, cx + fx * ww, t * h, cz + fz * ww);
        const n = new THREE.Vector3(fz, 0.6, -fx).normalize();
        nor.push(n.x, n.y, n.z, n.x, n.y, n.z);
        uv.push(0, t, 1, t);
        const c0 = [0.11, 0.17, 0.05], c1 = [0.42, 0.48, 0.17];
        const c = c0.map((v, i) => v + (c1[i] - v) * t);
        col.push(...c, ...c);
      }
      for (let s = 0; s < segs; s++) {
        const i0 = base + s * 2;
        idx.push(i0, i0 + 1, i0 + 3, i0, i0 + 3, i0 + 2);
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    geo.setIndex(idx);
    const mat = new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide, roughness: 0.85, metalness: 0 });
    const u = { uBend: { value: 0.16 }, uFlutter: { value: 0.012 }, uHeight: { value: 1 }, uTranslucency: { value: 0.6 }, uFoliageTint: { value: new THREE.Color(1, 1, 1) } };
    this.ctx.materials.register(mat, [foliagePatch(u)]);

    const CH = 12;
    const chunks = new Map();
    const step = 0.42 / Math.sqrt(Math.max(q, 0.2));
    for (let x = PLAY_BOUNDS.x0; x < PLAY_BOUNDS.x1; x += step) {
      for (let z = -68; z < PLAY_BOUNDS.z1; z += step) {
        const jx = x + rng.range(-step * 0.5, step * 0.5), jz = z + rng.range(-step * 0.5, step * 0.5);
        const g = og.sample(jx, jz)[0];
        if (g < 0.2) continue;
        const n = fbm(jx * 0.9, jz * 0.9, 2);
        const dens = THREE.MathUtils.smoothstep(g + (n - 0.5) * 0.45, 0.35, 0.7);
        if (rng.next() > dens) continue;
        if (!isOpenGround(jx, jz)) continue;
        if (inRect(jx, jz, PARK) && rng.next() < 0.6) continue; // the park meadow is mostly plants, fewer blades
        const key = Math.floor(jx / CH) + ',' + Math.floor(jz / CH);
        if (!chunks.has(key)) chunks.set(key, []);
        const y = onSidewalk(jx, jz) || (jz > CANAL.walkN[0] && jz < CANAL.walkN[1]) || (jz > CANAL.walkS[0] && jz < CANAL.walkS[1]) ? 0.15 : 0;
        const h = (0.35 + dens * 0.55) * rng.range(0.7, 1.3) * (streetAt(jx, jz)?.kind === 'avenue' ? 1.15 : 0.85);
        const tint = new THREE.Color().setHSL(0.2 + rng.range(-0.04, 0.05), rng.range(0.35, 0.6), rng.range(0.4, 0.6)).multiplyScalar(1.6);
        if (rng.chance(0.12)) tint.setRGB(1.25, 1.1, 0.6); // dry blades
        chunks.get(key).push({ x: jx, y, z: jz, h, r: rng.next() * Math.PI * 2, c: tint, o: rng.next() });
      }
    }
    const m = new THREE.Matrix4(), qq = new THREE.Quaternion();
    this.grassData = { geo, items: [] };
    for (const items of chunks.values()) for (const it of items) {
      qq.setFromAxisAngle(UP, it.r);
      this.grassData.items.push({ m: new THREE.Matrix4().compose(new THREE.Vector3(it.x, it.y, it.z), qq, new THREE.Vector3(1, it.h, 1)), c: it.c });
    }
    for (const [key, items] of chunks) {
      items.sort((a, b) => a.o - b.o); // random order so partial counts are uniform subsets
      const im = new THREE.InstancedMesh(geo, mat, items.length);
      items.forEach((it, i) => {
        qq.setFromAxisAngle(UP, it.r);
        m.compose(new THREE.Vector3(it.x, it.y, it.z), qq, new THREE.Vector3(1, it.h, 1));
        im.setMatrixAt(i, m);
        im.setColorAt(i, it.c);
      });
      im.castShadow = false;
      im.receiveShadow = true;
      im.computeBoundingSphere();
      const [cx, cz] = key.split(',').map(Number);
      this.grassChunks.push({ im, total: items.length, center: new THREE.Vector3((cx + 0.5) * CH, 0, (cz + 0.5) * CH) });
      this.ctx.group.add(im);
    }
  }

  updateGrass(cam) {
    for (const c of this.grassChunks) {
      const d = Math.max(0, c.center.distanceTo(cam) - 8);
      const f = d < 22 ? 1 : d < 55 ? 0.45 : d < 110 ? 0.14 : 0;
      c.im.count = Math.floor(c.total * f);
      c.im.visible = c.im.count > 0;
    }
  }

  defineVine(gltf, name, hang) {
    const tpl = templateFromGLTF(gltf, { filter: (n) => n === name, center: false, ground: false });
    if (!tpl.parts.length) { console.warn('empty vine', name); return; }
    for (const p of tpl.parts) p.material = this.ctx.materials.foliage(p.material, { bend: hang ? 0.12 : 0.02, flutter: hang ? 0.02 : 0.008, height: hang ? 1 : tpl.size.y, translucency: 0.6, tint: 0xf0f8e8, hang });
    this.ctx.instancer.define(name, tpl, { castShadow: true });
  }

  // ---------- vines & ivy -------------------------------------------------------
  // Real 3D plants (one template per spot) replace the old flat strips / cards: hanging vines trail down from roof
  // edges, sills and balconies; ivy climbs from the ground. Their lengths are matched to the spot by picking the
  // nearest template and stretching it a little.
  buildVines() {
    const rng3 = this.rng.fork(14);
    const inst = this.ctx.instancer;
    const vy = (n) => Math.atan2(n.x, n.z);
    if (inst.has('hang_2_0')) {
      for (const v of this.ctx.spots.vines) {
        if (v.len < 1.2 || rng3.chance(0.3)) continue;
        const L = [2, 4, 7, 12].reduce((a, b) => (Math.abs(b - v.len) < Math.abs(a - v.len) ? b : a));
        const sy = Math.min(1.35, Math.max(0.7, v.len / L));
        const m = new THREE.Matrix4().compose(v.p.clone().addScaledVector(v.n, 0.02), new THREE.Quaternion().setFromAxisAngle(UP, vy(v.n) + rng3.range(-0.1, 0.1)),
          new THREE.Vector3(rng3.range(0.85, 1.2), sy, 1));
        inst.add(`hang_${L}_${rng3.int(0, 1)}`, m);
      }
      for (const s of this.ctx.spots.ivy) {
        const cols = s.big ? rng3.int(2, 3) : 1;
        for (let c = 0; c < cols; c++) {
          const h = s.h * rng3.range(0.75, 1.05);
          const z = h < 3 ? 's' : h < 5.5 ? 'm' : 'l';
          const th = { s: 2.2, m: 4.0, l: 7.0 }[z];
          const sy = Math.min(1.6, Math.max(0.7, h / th));
          const p = s.p.clone().addScaledVector(s.t, (c - (cols - 1) / 2) * 2.6 + rng3.range(-0.4, 0.4)).addScaledVector(s.n, 0.02);
          p.y = 0;
          const m = new THREE.Matrix4().compose(p, new THREE.Quaternion().setFromAxisAngle(UP, vy(s.n)), new THREE.Vector3(rng3.range(0.9, 1.15), sy, 1));
          inst.add(`ivy_${z}_${rng3.int(0, 1)}`, m);
        }
      }
      this.vineItems = [];
      this.ivyItems = [];
      return;
    }
    this.buildFlatVines();
  }

  buildFlatVines() {
    const rng = this.rng.fork(4);
    const M = this.ctx.materials;
    const { vine, ivy } = this.vineTex;
    // hanging vine strips
    const vg = new THREE.PlaneGeometry(1, 1, 1, 8).translate(0, -0.5, 0);
    const vmat = new THREE.MeshStandardMaterial({ map: vine, alphaTest: 0.45, side: THREE.DoubleSide, roughness: 0.8 });
    vmat.defines = { RC_HANG: '' };
    const vu = { uBend: { value: 0.35 }, uFlutter: { value: 0.03 }, uHeight: { value: 1 }, uTranslucency: { value: 0.6 }, uFoliageTint: { value: new THREE.Color(0.95, 1, 0.9) } };
    M.register(vmat, [foliagePatch(vu), {
      key: 'vineuv',
      fn: (shader) => {
        shader.vertexShader = shader.vertexShader.replace('#include <uv_vertex>', `#include <uv_vertex>
          #ifdef USE_INSTANCING
            float rcSy = length(instanceMatrix[1].xyz);
            float rcSx = length(instanceMatrix[0].xyz);
            vMapUv.y = vMapUv.y * rcSy / (rcSx * 4.0) + fract(instanceMatrix[3].x * 0.37);
          #endif`);
      },
    }]);
    const vineItems = [];
    for (const v of this.ctx.spots.vines) {
      const strands = rng.int(2, 5);
      for (let k = 0; k < strands; k++) {
        const w = rng.range(0.45, 0.9);
        const len = v.len * rng.range(0.4, 1.0);
        if (len < 1) continue;
        const p = v.p.clone().addScaledVector(v.t, rng.range(-0.8, 0.8)).addScaledVector(v.n, rng.range(0.02, 0.18));
        const yaw = Math.atan2(v.n.x, v.n.z) + rng.range(-0.25, 0.25);
        const m = new THREE.Matrix4().compose(p, new THREE.Quaternion().setFromAxisAngle(UP, yaw), new THREE.Vector3(w, len, 1));
        vineItems.push(m);
      }
    }
    this.vineItems = vineItems;
    const vim = new THREE.InstancedMesh(vg, vmat, Math.max(1, vineItems.length));
    vineItems.forEach((m, i) => vim.setMatrixAt(i, m));
    vim.count = vineItems.length;
    vim.castShadow = true; vim.receiveShadow = true;
    vim.computeBoundingSphere();
    this.ctx.group.add(vim);

    // ivy clusters climbing walls
    const ig = new THREE.PlaneGeometry(1, 1).translate(0, 0.5, 0);
    const imat = new THREE.MeshStandardMaterial({ map: ivy, alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.8 });
    const iu = { uBend: { value: 0.02 }, uFlutter: { value: 0.008 }, uHeight: { value: 1 }, uTranslucency: { value: 0.5 }, uFoliageTint: { value: new THREE.Color(0.9, 1, 0.88) } };
    M.register(imat, [foliagePatch(iu)]);
    const ivyItems = [];
    for (const s of this.ctx.spots.ivy) {
      let y = 0;
      const cols = s.big ? rng.int(2, 4) : 1;
      for (let c = 0; c < cols; c++) {
        y = 0;
        const du = (c - (cols - 1) / 2) * rng.range(1.5, 2.5);
        while (y < s.h) {
          const size = rng.range(1.6, 3.2) * (s.big ? 1.4 : 1) * (1 - (y / s.h) * 0.45);
          const p = s.p.clone().addScaledVector(s.t, du + rng.range(-0.6, 0.6)).addScaledVector(s.n, rng.range(0.03, 0.14));
          p.y = y;
          const q = new THREE.Quaternion().setFromAxisAngle(UP, Math.atan2(s.n.x, s.n.z)).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), rng.range(-0.4, 0.4)));
          ivyItems.push(new THREE.Matrix4().compose(p, q, new THREE.Vector3(size, size, 1)));
          y += size * rng.range(0.45, 0.7);
        }
      }
    }
    this.ivyItems = ivyItems;
    const iim = new THREE.InstancedMesh(ig, imat, Math.max(1, ivyItems.length));
    ivyItems.forEach((m, i) => iim.setMatrixAt(i, m));
    iim.count = ivyItems.length;
    iim.castShadow = true; iim.receiveShadow = true;
    iim.computeBoundingSphere();
    this.ctx.group.add(iim);
  }

  // ---------- litter ------------------------------------------------------------
  buildLitter() {
    const rng = this.rng.fork(5);
    const q = this.ctx.quality.litter;
    const geo = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
    const cells = new Float32Array(Math.ceil(9000 * q));
    const mat = new THREE.MeshStandardMaterial({ map: this.litterTex, alphaTest: 0.5, roughness: 0.9, side: THREE.DoubleSide });
    this.ctx.materials.register(mat, [{
      key: 'litter',
      fn: (shader) => {
        shader.vertexShader = shader.vertexShader
          .replace('#include <common>', '#include <common>\nattribute float aCell;')
          .replace('#include <uv_vertex>', `#include <uv_vertex>
            vMapUv = (vMapUv + vec2(mod(aCell, 4.0), 3.0 - floor(aCell / 4.0))) / 4.0;`);
      },
    }, this.ctx.materials.weatherPatch({ moss: 0.1, grime: 0.3 })]);
    const items = [];
    const n = cells.length;
    for (let i = 0; i < n * 3 && items.length < n; i++) {
      const s = rng.pick(STREETS.concat([{ x0: -186, x1: 186, z0: CANAL.walkS[0], z1: CANAL.walkS[1], axis: 'x', walk: 0 }, { x0: -186, x1: 186, z0: CANAL.walkN[0], z1: CANAL.walkN[1], axis: 'x', walk: 0 }]));
      let x = rng.range(s.x0, s.x1), z = rng.range(s.z0, s.z1);
      // bias toward walls and curbs
      if (rng.chance(0.55)) {
        if (s.axis === 'z') x = rng.chance(0.5) ? s.x0 + rng.range(0, 1.6) : s.x1 - rng.range(0, 1.6);
        else z = rng.chance(0.5) ? s.z0 + rng.range(0, 1.6) : s.z1 - rng.range(0, 1.6);
      }
      if (!isOpenGround(x, z)) continue;
      const g = this.ctx.overgrowth.sample(x, z)[0];
      if (g > 0.75 && rng.chance(0.8)) continue;
      const y = (onSidewalk(x, z) || (z > CANAL.walkN[0] && z < CANAL.walkN[1]) || (z > CANAL.walkS[0] && z < CANAL.walkS[1]) ? 0.15 : 0) + 0.012 + rng.next() * 0.01;
      const cell = rng.chance(0.88) ? rng.int(0, 7) : rng.int(8, 15);
      const sc = cell < 8 ? rng.range(0.35, 0.7) : rng.range(0.18, 0.32);
      const qn = new THREE.Quaternion().setFromEuler(new THREE.Euler(rng.range(-0.15, 0.15), rng.next() * 6.28, rng.range(-0.15, 0.15)));
      items.push({ m: new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), qn, new THREE.Vector3(sc, 1, sc)), cell, c: new THREE.Color(1, 1, 1).multiplyScalar(cell < 8 ? rng.range(0.6, 1.0) : rng.range(0.4, 0.65)) });
    }
    items.forEach((it, i) => { cells[i] = it.cell; });
    this.litterItems = items;
    geo.setAttribute('aCell', new THREE.InstancedBufferAttribute(cells, 1));
    const im = new THREE.InstancedMesh(geo, mat, Math.max(1, items.length));
    items.forEach((it, i) => { im.setMatrixAt(i, it.m); im.setColorAt(i, it.c); });
    im.count = items.length;
    im.receiveShadow = true;
    im.computeBoundingSphere();
    this.ctx.group.add(im);
  }

  // ---------- rubble ------------------------------------------------------------
  buildRubble() {
    const rng = this.rng.fork(6);
    const M = this.ctx.materials;
    const mb = new MeshBuilder();
    const chunks = new MeshBuilder();
    const ico = new THREE.IcosahedronGeometry(1, 3);
    for (const r of this.ctx.spots.rubble) {
      const g = ico.clone();
      const p = g.attributes.position;
      for (let i = 0; i < p.count; i++) {
        const v = new THREE.Vector3().fromBufferAttribute(p, i);
        const k = 1 + (fbm(v.x * 2 + r.x, v.z * 2 + r.z, 3) - 0.5) * 0.7;
        v.multiplyScalar(k);
        v.y = Math.max(v.y, -0.05) * 0.42;
        p.setXYZ(i, v.x, v.y, v.z);
      }
      g.computeVertexNormals();
      const uvs = g.attributes.uv;
      for (let i = 0; i < p.count; i++) uvs.setXY(i, p.getX(i) * r.r + r.x, p.getZ(i) * r.r + r.z);
      mb.geometry(g, new THREE.Matrix4().compose(new THREE.Vector3(r.x, 0.1, r.z), new THREE.Quaternion(), new THREE.Vector3(r.r, r.r, r.r)));
      for (let k = 0; k < 10; k++) {
        const m = new THREE.Matrix4().compose(new THREE.Vector3(r.x + rng.range(-r.r, r.r), rng.range(0.1, r.r * 0.35), r.z + rng.range(-r.r, r.r)),
          new THREE.Quaternion().setFromEuler(new THREE.Euler(rng.next() * 3, rng.next() * 3, rng.next() * 3)), new THREE.Vector3(1, 1, 1));
        chunks.box(m, rng.range(0.2, 0.7), rng.range(0.1, 0.35), rng.range(0.2, 0.6), new THREE.Color(0.6, 0.59, 0.56).multiplyScalar(rng.range(0.7, 1)), { uvOffset: rng.next() * 5 });
      }
    }
    // loose chunks scattered on streets
    for (let i = 0; i < 260; i++) {
      const s = rng.pick(STREETS);
      const x = rng.range(s.x0, s.x1), z = rng.range(s.z0, s.z1);
      if (!isOpenGround(x, z)) continue;
      const y = onSidewalk(x, z) ? 0.15 : 0;
      const sz = rng.range(0.05, 0.2);
      const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y + sz * 0.3, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rng.next() * 0.6, rng.next() * 3, rng.next() * 0.6)), new THREE.Vector3(1, 1, 1));
      chunks.box(m, sz * rng.range(1, 2), sz * 0.6, sz * rng.range(1, 1.6), new THREE.Color(0.55, 0.54, 0.5).multiplyScalar(rng.range(0.6, 1)));
    }
    const rubbleMat = M.pbr('rubble', { weather: { moss: 0.6, grime: 0.3, mossHeight: 0.3 } });
    const chunkMat = M.pbr('cracked_concrete_wall', { vertexColors: true, weather: { moss: 0.5, grime: 0.4 } });
    for (const [b, mat] of [[mb, rubbleMat], [chunks, chunkMat]]) {
      if (b.empty) continue;
      const mesh = new THREE.Mesh(b.build(), mat);
      mesh.castShadow = true; mesh.receiveShadow = true;
      this.ctx.group.add(mesh);
    }
  }

  update(cam) {
    this.updateGrass(cam);
    this._lodTimer = (this._lodTimer ?? 0) + 1;
    if (this._lodTimer % 10 === 0) this.updateTreeLOD(cam);
    void globalUniforms;
  }
}

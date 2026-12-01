// Level baker: generates the district and writes everything the Godot game needs into game/.
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { Assets } from './core/assets.js';
import { World } from './world/world.js';
import { GLB } from './world/props.js';
import { PLANTS } from './world/vegetation.js';
import * as L from './world/layout.js';
import { bakeSkies } from './bake/skies.js';
import { bakeAudio } from './bake/audio.js';

const logEl = document.getElementById('log');
const log = (t) => { logEl.textContent += t + '\n'; console.log(t); };

export async function put(path, data) {
  const r = await fetch('/__bake/' + path, { method: 'POST', body: data });
  if (!r.ok) throw new Error('write failed ' + path);
}

// ---------------------------------------------------------------- materials
const matDefs = {};
const matIds = new Map();
function matId(mat, model = null) {
  const key = mat;
  if (matIds.has(key)) return matIds.get(key);
  const def = JSON.parse(JSON.stringify(mat.userData.def ?? {}));
  if (mat.isMeshBasicMaterial) def.kind = 'unlit';
  if (!def.kind) def.kind = mat.map?.userData?.tex ? 'pbr' : 'plain';
  if (def.kind === 'ph' || def.kind === 'foliage') { def.model = model; def.src = def.src ?? mat.name; }
  if (def.color === undefined && mat.color) def.color = mat.color.getHex();
  if (def.roughness === undefined) def.roughness = mat.roughness;
  if (def.metalness === undefined) def.metalness = mat.metalness;
  def.vertexColors = !!mat.vertexColors;
  def.double = mat.side === THREE.DoubleSide;
  if (mat.transparent) { def.transparent = true; def.opacity = mat.opacity; }
  if (mat.alphaTest) def.alphaTest = mat.alphaTest;
  const id = `M${String(Object.keys(matDefs).length).padStart(3, '0')}_${def.kind}`;
  matDefs[id] = def;
  matIds.set(key, id);
  return id;
}

// ---------------------------------------------------------------- geometry helpers
function normGeo(src, { glass = false } = {}) {
  const g = new THREE.BufferGeometry();
  const n = src.attributes.position.count;
  const copy = (name, size, fill) => {
    const a = src.attributes[name];
    const arr = new Float32Array(n * size);
    if (a) for (let i = 0; i < n; i++) for (let k = 0; k < size; k++) arr[i * size + k] = k < a.itemSize ? a.getComponent(i, k) : fill;
    else arr.fill(fill);
    return new THREE.BufferAttribute(arr, size);
  };
  g.setAttribute('position', copy('position', 3, 0));
  if (src.attributes.normal) g.setAttribute('normal', copy('normal', 3, 0));
  if (glass) {
    // interior-mapping data: UV = (u,v) metres in window, UV2 = (width,height), COLOR = (seed, depth/10, side/3, sill/3)
    const w = src.attributes.aWin, r = src.attributes.aRoom;
    const uv = new Float32Array(n * 2), uv1 = new Float32Array(n * 2), col = new Float32Array(n * 4);
    for (let i = 0; i < n; i++) {
      uv[i * 2] = w.getX(i); uv[i * 2 + 1] = w.getY(i);
      uv1[i * 2] = w.getZ(i); uv1[i * 2 + 1] = w.getW(i);
      col[i * 4] = r.getX(i); col[i * 4 + 1] = r.getY(i) / 10; col[i * 4 + 2] = r.getZ(i) / 3; col[i * 4 + 3] = r.getW(i) / 3;
    }
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    g.setAttribute('uv1', new THREE.BufferAttribute(uv1, 2));
    g.setAttribute('color', new THREE.BufferAttribute(col, 4));
  } else {
    g.setAttribute('uv', copy('uv', 2, 0));
    g.setAttribute('color', copy('color', 3, 1));
  }
  if (src.index) g.setIndex(new THREE.BufferAttribute(Uint32Array.from(src.index.array), 1));
  else g.setIndex(new THREE.BufferAttribute(Uint32Array.from({ length: n }, (_, i) => i), 1));
  if (!g.attributes.normal) g.computeVertexNormals();
  return g;
}

const placeholder = new Map();
function phMat(id) {
  if (!placeholder.has(id)) placeholder.set(id, new THREE.MeshStandardMaterial({ name: id }));
  return placeholder.get(id);
}

async function exportGLB(object, path) {
  const exporter = new GLTFExporter();
  const buf = await exporter.parseAsync(object, { binary: true, onlyVisible: false });
  await put(path, buf);
  return buf.byteLength;
}

/** Godot MultiMesh buffer layout: 12 floats (3x4 row-major basis+origin) + 4 colour (+ 4 custom). */
function packInstances(items, { custom = false } = {}) {
  const stride = custom ? 20 : 16;
  const out = new Float32Array(items.length * stride);
  items.forEach((it, i) => {
    const e = it.m.elements, o = i * stride;
    out.set([e[0], e[4], e[8], e[12], e[1], e[5], e[9], e[13], e[2], e[6], e[10], e[14]], o);
    const c = it.c ?? { r: 1, g: 1, b: 1 };
    out.set([c.r, c.g, c.b, 1], o + 12);
    if (custom) out.set(it.custom ?? [0, 0, 0, 0], o + 16);
  });
  return out.buffer;
}

async function exportTexture(tex, path) {
  let canvas = tex.image;
  if (tex.isDataTexture) {
    canvas = document.createElement('canvas');
    canvas.width = tex.image.width; canvas.height = tex.image.height;
    const ctx = canvas.getContext('2d');
    const img = ctx.createImageData(canvas.width, canvas.height);
    img.data.set(tex.image.data);
    ctx.putImageData(img, 0, 0);
  }
  const blob = await new Promise((r) => canvas.toBlob(r, 'image/png'));
  await put(path, blob);
}

// ---------------------------------------------------------------- main
async function main() {
  const t0 = performance.now();
  const fakeRenderer = { capabilities: { getMaxAnisotropy: () => 8 } };
  const assets = new Assets(fakeRenderer);
  const world = new World(assets);
  await world.build(async (label, fn) => { const s = performance.now(); await fn(); log(`${label}: ${(performance.now() - s).toFixed(0)} ms`); });
  const ctx = world.ctx;

  // --- static city meshes, split into files of ~350k vertices
  const statics = [];
  world.group.updateMatrixWorld(true);
  world.group.traverse((o) => { if (o.isMesh && !o.isInstancedMesh && o.geometry.attributes.position.count) statics.push(o); });
  let file = [], fileVerts = 0, fileIdx = 0, totalTris = 0;
  const flush = async () => {
    if (!file.length) return;
    const grp = new THREE.Group();
    for (const o of file) grp.add(o);
    const bytes = await exportGLB(grp, `level/static_${String(fileIdx).padStart(2, '0')}.glb`);
    log(`static_${fileIdx}: ${file.length} meshes, ${(bytes / 1e6).toFixed(1)} MB`);
    file = []; fileVerts = 0; fileIdx++;
  };
  for (const [i, o] of statics.entries()) {
    const id = matId(o.material);
    const glass = matDefs[id].kind === 'glass';
    const g = normGeo(o.geometry, { glass });
    g.applyMatrix4(o.matrixWorld);
    const m = new THREE.Mesh(g, phMat(id));
    m.name = `s${i}_${o.castShadow ? 'cs' : 'ns'}`;
    totalTris += g.index.count / 3;
    file.push(m);
    fileVerts += g.attributes.position.count;
    if (fileVerts > 350000) await flush();
  }
  await flush();
  log(`static total: ${statics.length} meshes, ${(totalTris / 1e6).toFixed(2)} M tris`);

  // --- instanced templates
  const templates = {};
  const GAMEPLAY = ['jerrycan', 'generator', 'radio', 'rat', 'crate'];
  for (const [name, t] of ctx.instancer.templates) {
    if (!t.items.length && !GAMEPLAY.includes(name)) continue;
    const vine3d = /^(hang|ivy)_/.test(name);
    const model = GLB[name]?.[0] ?? PLANTS[name]?.[0] ?? (vine3d ? 'vines_3d' : null);
    const geos = [], mats = [];
    for (const p of t.template.parts) {
      geos.push(normGeo(p.geometry));
      mats.push(phMat(matId(p.material, model)));
    }
    const merged = mergeGeometries(geos, true);
    const mesh = new THREE.Mesh(merged, mats);
    mesh.name = name;
    await exportGLB(mesh, `level/templates/${name}.glb`);
    if (t.items.length) await put(`level/instances/${name}.bin`, packInstances(t.items));
    templates[name] = { count: t.items.length, castShadow: t.castShadow, size: t.template.size.toArray(), plant: !!PLANTS[name] || vine3d };
  }
  log(`templates: ${Object.keys(templates).length}`);

  // --- trees (individual instances, Godot does per-tree LOD)
  const veg = world.veg;
  const species = [];
  for (const [si, sp] of veg.species.entries()) {
    const geos = [], mats = [];
    for (const p of sp.lod0.parts) { geos.push(normGeo(p.geometry)); mats.push(phMat(matId(p.material, sp.id))); }
    const mesh = new THREE.Mesh(mergeGeometries(geos, true), mats);
    mesh.name = sp.id;
    await exportGLB(mesh, `level/templates/tree_${si}.glb`);
    species.push({ id: sp.id, height: sp.height });
  }
  const trees = veg.trees.map((t) => ({ s: t.sp, t: Array.from(new Float32Array(packInstances([{ m: t.m }])).slice(0, 12)) }));

  // --- grass, vines, ivy, litter
  const gg = normGeo(veg.grassData.geo);
  await exportGLB(new THREE.Mesh(gg, phMat('grass')), 'level/templates/grass_clump.glb');
  await put('level/instances/grass.bin', packInstances(veg.grassData.items));
  await put('level/instances/vines.bin', packInstances(veg.vineItems.map((m) => ({ m }))));
  await put('level/instances/ivy.bin', packInstances(veg.ivyItems.map((m) => ({ m }))));
  await put('level/instances/litter.bin', packInstances(veg.litterItems.map((it) => ({ m: it.m, c: it.c, custom: [it.cell, 0, 0, 0] })), { custom: true }));
  log(`grass ${veg.grassData.items.length}, vines ${veg.vineItems.length}, ivy ${veg.ivyItems.length}, litter ${veg.litterItems.length}, trees ${trees.length}`);

  // --- sky visibility map (ambient occlusion of the street canyons) at 0 m, 15 m and 40 m above ground
  {
    const X0 = ctx.overgrowth.x0, Z0 = ctx.overgrowth.z0, EXT = ctx.overgrowth.extent, N = 256;
    const HR = 1; // heightmap resolution (m)
    const HW = Math.ceil(EXT / HR);
    const hm = new Float32Array(HW * HW);
    for (const b of world.buildings) {
      for (let z = Math.floor((b.z0 - Z0) / HR); z < Math.ceil((b.z1 - Z0) / HR); z++) for (let x = Math.floor((b.x0 - X0) / HR); x < Math.ceil((b.x1 - X0) / HR); x++) {
        if (x >= 0 && z >= 0 && x < HW && z < HW) hm[z * HW + x] = Math.max(hm[z * HW + x], b.height);
      }
    }
    // distant skyline ring outside the map counts as a 60 m wall
    const hAt = (x, z) => { const i = Math.floor((x - X0) / HR), j = Math.floor((z - Z0) / HR); return (i < 0 || j < 0 || i >= HW || j >= HW) ? 45 : hm[j * HW + i]; };
    const cv = document.createElement('canvas'); cv.width = cv.height = N;
    const g2 = cv.getContext('2d'); const img = g2.createImageData(N, N);
    const dirs = 16, heights = [0, 15, 40];
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const x = X0 + (i + 0.5) / N * EXT, z = Z0 + (j + 0.5) / N * EXT;
      const ground = hAt(x, z);
      for (let k = 0; k < 3; k++) {
        const y = Math.max(heights[k], ground > 0 ? ground : 0);
        let vis = 0;
        for (let d = 0; d < dirs; d++) {
          const a = d / dirs * Math.PI * 2, dx = Math.cos(a), dz = Math.sin(a);
          let maxT = 0;
          for (let s = 1.5; s < 90; s *= 1.18) {
            const h = hAt(x + dx * s, z + dz * s) - y;
            if (h > 0) maxT = Math.max(maxT, h / s);
          }
          const el = Math.atan(maxT);
          vis += Math.cos(el) * Math.cos(el);
        }
        img.data[(j * N + i) * 4 + k] = Math.round(255 * vis / dirs);
      }
      img.data[(j * N + i) * 4 + 3] = 255;
    }
    g2.putImageData(img, 0, 0);
    await put('assets/generated/skyvis.png', await new Promise((r) => cv.toBlob(r, 'image/png')));
  }

  // --- generated textures
  const gt = ctx.generatedTextures;
  for (const [name, tex] of Object.entries(gt)) await exportTexture(tex, `assets/generated/${name}.png`);
  await exportTexture(ctx.overgrowth.texture, 'assets/generated/overgrowth.png');

  // --- colliders + markers + level description
  const obbs = world.collision.obbs.map((o) => {
    const e = o.m;
    return { t: [e[0], e[4], e[8], e[12], e[1], e[5], e[9], e[13], e[2], e[6], e[10], e[14]], s: o.size };
  });
  const level = {
    version: 1,
    statics: fileIdx,
    materials: matDefs,
    templates, species, trees,
    colliders: { boxes: world.collision.boxes, obbs },
    overgrowth: { x0: ctx.overgrowth.x0, z0: ctx.overgrowth.z0, extent: ctx.overgrowth.extent },
    markers: {
      spawn: { pos: L.SPAWN.pos.toArray(), yaw: L.SPAWN.yaw },
      relay: L.RELAY.toArray(),
      cans: [
        { pos: [44.2, 0, 16.75], yaw: 0.4, hint: 'Back alley, by the dumpsters' },
        { pos: [-11.9, 0.15, 74.5], yaw: 1.2, hint: 'Avenue, west sidewalk, by the subway steps' },
        { pos: [-65.0, 0.15, 6], yaw: 2.1, hint: 'Market street, under the signs' },
        { pos: [-58, 0.15, -66.6], yaw: -0.6, hint: 'North canal walkway' },
      ],
      rats: (ctx.ratSpots ?? []).map((v) => v.toArray()),
      loot: ctx.spots.loot ?? [],
      enterable: ctx.enterable ?? [],
      streets: L.STREETS, canal: L.CANAL, bridge: L.BRIDGE, footbridge: L.FOOTBRIDGE, vacant: L.VACANT, bounds: L.PLAY_BOUNDS,
    },
    tile: (await import('./world/materials.js')).TILE,
  };
  await put('level/level.json', JSON.stringify(level));
  log(`colliders: ${level.colliders.boxes.length} boxes, ${obbs.length} obbs; materials: ${Object.keys(matDefs).length}`);

  // --- skies and audio
  await bakeSkies(put, log);
  await bakeAudio(put, log);
  log(`DONE in ${((performance.now() - t0) / 1000).toFixed(1)} s`);
  window.__bakeDone = true;
}

main().catch((e) => { log('ERROR ' + e.stack); window.__bakeError = String(e); });

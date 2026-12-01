// Converts the baked Godot level (game/level + game/assets) into an Unreal-ready package in ue_export/.
//
// Coordinates: Godot / glTF are right-handed, Y-up, metres. Unreal's glTF importer maps a glTF point
// (x, y, z) to (x, z, y) * 100 (left-handed, Z-up, centimetres) - verified with tools/ue/test_axis.py.
// Instance transforms are converted the same way: M_ue = C * M_gd * C with C = swap(Y, Z).
//
// Mesh preprocessing: vertex colours are copied into UV2 (rg) and UV3 (ba) so materials read the exact
// float values (Unreal stores vertex colours as sRGB bytes); UV1 always exists (glass pane size).
import { Document, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import fs from 'node:fs';
import path from 'node:path';

const OUT = 'ue_export';
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const level = JSON.parse(fs.readFileSync('game/level/level.json', 'utf8'));
const sky = JSON.parse(fs.readFileSync('game/level/sky.json', 'utf8'));
const abs = (p) => path.resolve(p).replace(/\\/g, '/');
const r4 = (v) => Math.round(v * 1e4) / 1e4;

fs.mkdirSync(`${OUT}/meshes/statics`, { recursive: true });
fs.mkdirSync(`${OUT}/meshes/templates`, { recursive: true });
fs.mkdirSync(`${OUT}/instances`, { recursive: true });

// ------------------------------------------------------------------ coordinate conversion
const P = (x, y, z) => [r4(x * 100), r4(z * 100), r4(y * 100)];

// Godot 3x4 row-major (basis rows + origin column) -> UE {loc, quat, scale}
function convertXform(a, o = 0) {
  const A = [[a[o], a[o + 1], a[o + 2]], [a[o + 4], a[o + 5], a[o + 6]], [a[o + 8], a[o + 9], a[o + 10]]];
  // M = C A C : swap rows 1/2 and columns 1/2
  const idx = [0, 2, 1];
  const M = idx.map((r) => idx.map((c) => A[r][c]));
  const sc = [0, 1, 2].map((c) => Math.hypot(M[0][c], M[1][c], M[2][c]) || 1e-6);
  const R = M.map((row) => row.map((v, c) => v / sc[c]));
  const det = R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1]) - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0]) + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0]);
  if (det < 0) { sc[0] = -sc[0]; for (let r = 0; r < 3; r++) R[r][0] = -R[r][0]; }
  return { loc: P(a[o + 3], a[o + 7], a[o + 11]), q: quatFromMat(orthonormalize(R)), s: sc.map(r4) };
}

function orthonormalize(R) {
  // Gram-Schmidt on columns
  const col = (c) => [R[0][c], R[1][c], R[2][c]];
  const norm = (v) => { const l = Math.hypot(...v) || 1; return v.map((x) => x / l); };
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const x = norm(col(0));
  let y = col(1); const d = dot(x, y); y = norm(y.map((v, i) => v - d * x[i]));
  const z = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]];
  return [[x[0], y[0], z[0]], [x[1], y[1], z[1]], [x[2], y[2], z[2]]];
}

function quatFromMat(m) {
  const t = m[0][0] + m[1][1] + m[2][2];
  let x, y, z, w;
  if (t > 0) {
    const s = 0.5 / Math.sqrt(t + 1);
    w = 0.25 / s; x = (m[2][1] - m[1][2]) * s; y = (m[0][2] - m[2][0]) * s; z = (m[1][0] - m[0][1]) * s;
  } else if (m[0][0] > m[1][1] && m[0][0] > m[2][2]) {
    const s = 2 * Math.sqrt(1 + m[0][0] - m[1][1] - m[2][2]);
    w = (m[2][1] - m[1][2]) / s; x = 0.25 * s; y = (m[0][1] + m[1][0]) / s; z = (m[0][2] + m[2][0]) / s;
  } else if (m[1][1] > m[2][2]) {
    const s = 2 * Math.sqrt(1 + m[1][1] - m[0][0] - m[2][2]);
    w = (m[0][2] - m[2][0]) / s; x = (m[0][1] + m[1][0]) / s; y = 0.25 * s; z = (m[1][2] + m[2][1]) / s;
  } else {
    const s = 2 * Math.sqrt(1 + m[2][2] - m[0][0] - m[1][1]);
    w = (m[1][0] - m[0][1]) / s; x = (m[0][2] + m[2][0]) / s; y = (m[1][2] + m[2][1]) / s; z = 0.25 * s;
  }
  return [r4(x), r4(y), r4(z), r4(w)];
}

// ------------------------------------------------------------------ mesh preprocessing
function prepPrimitive(doc, prim) {
  const buf = doc.getRoot().listBuffers()[0];
  const n = prim.getAttribute('POSITION').getCount();
  const mk = (arr) => doc.createAccessor().setType('VEC2').setArray(arr).setBuffer(buf);
  if (!prim.getAttribute('TEXCOORD_0')) prim.setAttribute('TEXCOORD_0', mk(new Float32Array(n * 2)));
  if (!prim.getAttribute('TEXCOORD_1')) prim.setAttribute('TEXCOORD_1', mk(new Float32Array(n * 2)));
  const col = prim.getAttribute('COLOR_0');
  const rg = new Float32Array(n * 2).fill(1), ba = new Float32Array(n * 2).fill(1);
  if (col) {
    const e = [];
    const comps = col.getElementSize();
    for (let i = 0; i < n; i++) {
      col.getElement(i, e);
      rg[i * 2] = e[0]; rg[i * 2 + 1] = e[1]; ba[i * 2] = e[2]; ba[i * 2 + 1] = comps > 3 ? e[3] : 1;
    }
  }
  prim.setAttribute('TEXCOORD_2', mk(rg));
  prim.setAttribute('TEXCOORD_3', mk(ba));
}

async function prepGlb(src, dst, renameMeshes) {
  const doc = await io.read(src);
  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh();
    if (!mesh) continue;
    if (renameMeshes) mesh.setName(renameMeshes(node.getName()));
    for (const prim of mesh.listPrimitives()) prepPrimitive(doc, prim);
  }
  await io.write(dst, doc);
}

// a quad / plane built the way Godot's QuadMesh / PlaneMesh build them (in glTF space)
async function writeQuad(dst, name, { plane = false, offset = [0, 0, 0], subdiv = 0, mat }) {
  const doc = new Document(); const buf = doc.createBuffer();
  const pos = [], nrm = [], uv = [], idx = [];
  const rows = subdiv + 2;
  for (let j = 0; j < rows; j++) {
    for (let i = 0; i < 2; i++) {
      const u = i, v = j / (rows - 1);
      if (plane) { pos.push(u - 0.5 + offset[0], offset[1], v - 0.5 + offset[2]); nrm.push(0, 1, 0); }
      else { pos.push(u - 0.5 + offset[0], 0.5 - v + offset[1], offset[2]); nrm.push(0, 0, 1); }
      uv.push(u, v);
    }
  }
  for (let j = 0; j < rows - 1; j++) {
    const a = j * 2, b = a + 1, c = a + 2, d = a + 3;
    if (plane) idx.push(a, c, b, b, c, d); else idx.push(a, c, b, b, c, d);
  }
  const acc = (arr, type, Ctor = Float32Array) => doc.createAccessor().setType(type).setArray(new Ctor(arr)).setBuffer(buf);
  const prim = doc.createPrimitive().setAttribute('POSITION', acc(pos, 'VEC3')).setAttribute('NORMAL', acc(nrm, 'VEC3'))
    .setAttribute('TEXCOORD_0', acc(uv, 'VEC2')).setIndices(acc(idx, 'SCALAR', Uint16Array)).setMaterial(doc.createMaterial(mat));
  // make sure the winding faces the normal (front face = +normal)
  const p = (k) => pos.slice(idx[k] * 3, idx[k] * 3 + 3);
  const [p0, p1, p2] = [p(0), p(1), p(2)];
  const e1 = p1.map((v, i) => v - p0[i]), e2 = p2.map((v, i) => v - p0[i]);
  const cr = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
  const nn = nrm.slice(0, 3);
  if (cr[0] * nn[0] + cr[1] * nn[1] + cr[2] * nn[2] < 0) {
    for (let k = 0; k < idx.length; k += 3) [idx[k + 1], idx[k + 2]] = [idx[k + 2], idx[k + 1]];
    prim.setIndices(acc(idx, 'SCALAR', Uint16Array));
  }
  doc.createScene().addChild(doc.createNode(name).setMesh(doc.createMesh(name).addPrimitive(prim)));
  prepPrimitive(doc, prim);
  await io.write(dst, doc);
}

// ------------------------------------------------------------------ textures
const textures = {}; // key -> {path, kind}
function addTex(key, file, kind) {
  if (!fs.existsSync(file)) { console.warn('missing texture', file); return null; }
  textures[key] = { path: abs(file), kind };
  return key;
}
// prefer the 4K / 2K scans from tools/ue/fetch_hires.py when present
const HI = `${OUT}/hires`;
const hiTex = (id, map) => { for (const e of ['jpg', 'png']) { const f = `${HI}/tex/${id}/${map}.${e}`; if (fs.existsSync(f)) return f; } return null; };
const texSet = (id) => ({
  Albedo: addTex(`${id}_D`, hiTex(id, 'diff') ?? `game/assets/textures/${id}/diff.jpg`, 'color'),
  Normal: addTex(`${id}_N`, hiTex(id, 'nor') ?? `game/assets/textures/${id}/nor.jpg`, 'normal'),
  ARM: addTex(`${id}_ARM`, hiTex(id, 'arm') ?? `game/assets/textures/${id}/arm.jpg`, 'masks'),
  Disp: hiTex(id, 'disp') ? addTex(`${id}_DISP`, hiTex(id, 'disp'), 'masks') : null,
});
// 2K model textures, matched by normalised name (e.g. shrub_01_diff -> shrub_01_diff_2k.jpg)
const norm = (n) => n.toLowerCase().replace(/\.(jpg|png)$/, '').replace(/_2k$/, '').replace(/[^a-z0-9]/g, '_');
function hiModelTex(model, name) {
  const dir = `${HI}/models/${model}`;
  if (!fs.existsSync(dir)) return null;
  const files = fs.readdirSync(dir);
  const want = norm(name);
  // base colours that carry merged alpha must stay RGBA
  if (want.endsWith('_diff')) { const a = files.find((x) => x.startsWith(name + '_') && x.endsWith('_alpha.png')); if (a) return `${dir}/${a}`; }
  // glTF metallic-roughness (G = rough, B = metal) -> Poly Haven ARM has the same channel layout
  const mr = want.match(/^(.*?)_(metal|metallic|rough)/);
  if (mr && (want.includes('rough'))) { const a = files.find((x) => norm(x) === mr[1] + '_arm'); if (a) return `${dir}/${a}`; }
  const f = files.find((x) => norm(x) === want);
  return f ? `${dir}/${f}` : null;
}
const gen = (name, kind = 'color') => addTex(`gen_${name}`, `game/assets/generated/${name}.png`, kind);

// Poly Haven model materials (textures live next to the model .glb)
const phDocs = {};
async function phMaterial(model, src) {
  if (!phDocs[model]) phDocs[model] = await io.read(`game/assets/models/${model}.glb`);
  const doc = phDocs[model];
  const m = doc.getRoot().listMaterials().find((x) => x.getName() === src);
  if (!m) { console.warn('missing ph material', model, src); return null; }
  const texKey = (tex, suffix, kind) => {
    if (!tex) return null;
    // textures are embedded in the .glb: write them out once
    const ti = doc.getRoot().listTextures().indexOf(tex);
    const ext = tex.getMimeType() === 'image/png' ? 'png' : 'jpg';
    const base = `${model}_${(tex.getName() || 'tex' + ti).replace(/[^A-Za-z0-9_]/g, '_')}`;
    const file = `${OUT}/textures/ph/${base}.${ext}`;
    if (!fs.existsSync(file)) { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, tex.getImage()); }
    return addTex(base + suffix, hiModelTex(model, tex.getName() || '') ?? file, kind);
  };
  const info = m.getBaseColorTextureInfo();
  const tt = info?.getExtension('KHR_texture_transform');
  return {
    albedo: texKey(m.getBaseColorTexture(), '', 'color'),
    normal: texKey(m.getNormalTexture(), '', 'normal'),
    mr: texKey(m.getMetallicRoughnessTexture(), '', 'masks'),
    occ: texKey(m.getOcclusionTexture(), '', 'masks'),
    color: m.getBaseColorFactor(),
    metal: m.getMetallicFactor(),
    rough: m.getRoughnessFactor(),
    alphaMode: m.getAlphaMode(),
    alphaCutoff: m.getAlphaCutoff(),
    doubleSided: m.getDoubleSided(),
    uvScale: tt ? tt.getScale() : [1, 1],
    uvOffset: tt ? tt.getOffset() : [0, 0],
  };
}

const hex = (v) => { const h = v == null ? 0xffffff : v; return [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255, 1]; };
const srgbToLin = (c) => c.map((v, i) => (i === 3 ? v : v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)));

// ------------------------------------------------------------------ materials
const moss = texSet('concrete_moss');
// Nanite tessellation depth per texture set, in cm (bricks get real mortar depth)
// larger tiles for patterns that read as camouflage when repeated small on big walls
// metres per texture repeat; walls now project in world space with patchy peeling, so the textures stay at real scale
const TILE_OVERRIDE = { peeling_painted_wall: 2.2, worn_plaster_wall: 2.4 };
const PATCHY = { peeling_painted_wall: 0.8, worn_plaster_wall: 0.65, painted_plaster_wall: 0.3, cracked_concrete_wall: 0.45, concrete_wall_008: 0.35, dirty_concrete: 0.3 };
const DISP = { red_brick_03: 2.2, worn_brick_wall: 2.0, concrete_tile_facade: 0.8, rusty_corrugated_iron: 1.2, weathered_planks: 1.0, rubble: 3.0,
  concrete_wall_008: 0.6, precast_concrete_wall: 0.6, peeling_painted_wall: 0.5, worn_plaster_wall: 0.5, painted_plaster_wall: 0.4 };
const materials = {};
const translucentIds = new Set();

function weatherParams(w) {
  if (!w) return { Weather: 0 };
  return { Weather: 1, Moss: w.moss, Grime: w.grime, MossHeight: w.mossHeight, GroundY: w.groundY, WetLevel: w.wetLevel, Damp: w.damp ?? 0, Dust: w.dust ?? 0 };
}

async function buildMaterial(id, d) {
  const kind = d.kind;
  const base = { two_sided: !!d.double };
  switch (kind) {
    case 'pbr': case 'plain': case 'carpaint': case 'signs': case 'skyline': {
      const s = { ...weatherParams(d.weather), PlainRough: d.roughness ?? 0.8, MetalMul: d.metalness ?? 0, AOStrength: d.ao ?? 0.8, NormalDepth: d.normalScale ?? 1, UseVColor: d.vertexColors ? 1 : 0 };
      const t = { MossAlb: moss.Albedo, MossNrm: moss.Normal };
      if (kind === 'plain') s.UseTex = 0;
      if (kind === 'pbr' || kind === 'carpaint') {
        Object.assign(t, texSet(d.tex));
        s.Tile = (TILE_OVERRIDE[d.tex] ?? level.tile[d.tex]) ?? 2; s.RoughMul = d.roughness ?? 1; s.AntiTile = d.antiTile ? 1 : 0;
        if (kind === 'pbr') { s.WorldUV = 1; s.Patchy = PATCHY[d.tex] ?? 0; }
        if (t.Disp) s.DispScale = DISP[d.tex] ?? 1.0; else delete t.Disp;
      }
      if (kind === 'carpaint') { s.CarPaint = 1; s.Rust = d.rust ?? 0.5; s.UseInstColor = 1; }
      if (kind === 'signs') { t.Albedo = gen('signs'); s.AtlasFlip = 1; s.RoughMul = 0.6; s.MetalMul = 0.1; }
      if (kind === 'skyline') { t.Albedo = gen('skyline'); s.Tile = 26; s.RoughMul = 0.85; }
      return { ...base, parent: 'M_Weathered', scalars: s, vectors: { BaseColor: srgbToLin(hex(d.color)) }, textures: t };
    }
    case 'ph': {
      const ph = await phMaterial(d.model, d.src);
      if (!ph) return { ...base, parent: 'M_Weathered', scalars: { UseTex: 0 }, vectors: { BaseColor: [0.5, 0.5, 0.5, 1] }, textures: {} };
      if (d.transparent || ph.alphaMode === 'BLEND') {
        translucentIds.add(id);
        return { ...base, parent: 'M_PropGlass', scalars: { Opacity: d.opacity ?? 0.35, Roughness: 0.08 }, vectors: {}, textures: {} };
      }
      const s = { ...weatherParams(d.weather), PropMode: 1, UseVColor: 1, UseInstColor: 1, AOStrength: ph.occ ? 1 : 0, NormalFlipY: 1,
        UVScaleX: ph.uvScale[0], UVScaleY: ph.uvScale[1], UVOffsetX: ph.uvOffset[0], UVOffsetY: ph.uvOffset[1],
        RoughMul: ph.rough, MetalMul: ph.metal, UseMR: ph.mr ? 1 : 0, UseNormal: ph.normal ? 1 : 0 };
      const t = { MossAlb: moss.Albedo, MossNrm: moss.Normal };
      if (ph.albedo) t.Albedo = ph.albedo; else s.UseTex = 0;
      if (ph.normal) t.Normal = ph.normal;
      if (ph.mr) t.ARM = ph.mr;
      if (ph.occ) t.Occ = ph.occ;
      let bc = ph.color.slice();
      if (d.src.includes('aircon_unit') && d.src.endsWith('_02')) bc = [0.16, 0.16, 0.16, 1];
      // Blender-built bins (bins_blender.py): rough weathered plastic / paint so the dark albedo doesn't mirror the
      // sky, almost no moss, and the scanned green_metal_rust pulled towards a deeper bin green
      if (d.model === 'wheelie_bin' || d.model === 'dumpster_hq') Object.assign(s, { RoughMul: 1.5, Moss: 0.04, Grime: 0.35, MossHeight: 0.3 });
      // the vehicles carry their own baked weathering
      if (d.model.startsWith('veh_')) Object.assign(s, { Moss: 0.03, Grime: 0.25, MossHeight: 0.3, UseInstColor: 0 });
      if (d.src === 'dumpster_body') bc = [0.62, 0.85, 0.62, 1];
      const masked = ph.alphaMode === 'MASK' || (d.src.includes('aircon_unit') && d.src.endsWith('_02'));
      return { ...base, two_sided: true, parent: masked ? 'M_WeatheredMasked' : 'M_Weathered', scalars: { ...s, AlphaCut: ph.alphaCutoff ?? 0.5 }, vectors: { BaseColor: bc }, textures: t };
    }
    case 'foliage': {
      const ph = await phMaterial(d.model, d.src);
      const s = { Bend: d.bend ?? 0.06, Flutter: d.flutter ?? 0.01, Height: d.height ?? 1, Translucency: d.translucency ?? 0.5, AlphaCut: 0.5, Hang: d.hang ? 1 : 0,
        UseNormal: ph?.normal ? 1 : 0, UseRough: ph?.mr ? 1 : 0, UVScaleX: ph?.uvScale[0] ?? 1, UVScaleY: ph?.uvScale[1] ?? 1, UVOffsetX: ph?.uvOffset[0] ?? 0, UVOffsetY: ph?.uvOffset[1] ?? 0 };
      const t = {};
      if (ph?.albedo) t.Albedo = ph.albedo;
      if (ph?.normal) t.Normal = ph.normal;
      if (ph?.mr) t.RoughTex = ph.mr;
      const alpha = ph && ph.alphaMode !== 'OPAQUE';
      return { two_sided: true, parent: alpha ? 'M_Foliage' : 'M_Bark', scalars: s, vectors: { Tint: srgbToLin(hex(d.tint ?? 0xffffff)), AlbedoColor: ph ? ph.color : [1, 1, 1, 1] }, textures: t };
    }
    case 'ground': {
      const b = texSet(d.tex), g = texSet('leafy_grass');
      return { ...base, parent: 'M_Ground', scalars: { Tile: level.tile[d.tex] ?? 3, GrassAmt: d.grassAmt ?? 1 }, vectors: {},
        textures: { ...(b.Disp ? { BaseDisp: b.Disp } : {}), BaseAlb: b.Albedo, BaseNrm: b.Normal, BaseARM: b.ARM, GrassAlb: g.Albedo, GrassNrm: g.Normal, DirtAlb: texSet('brown_mud_leaves_01').Albedo, MossAlb: moss.Albedo, Overgrowth: gen('overgrowth', 'data') } };
    }
    case 'glass': return { ...base, parent: 'M_Glass', scalars: {}, vectors: {}, textures: {} };
    case 'lily': return { two_sided: true, parent: 'M_Foliage', scalars: { Bend: 0, Flutter: 0.003, Translucency: 0.35, AlphaCut: 0.4, Height: 1 },
      vectors: { Tint: [1, 1, 1, 1], AlbedoColor: [1, 1, 1, 1] }, textures: { Albedo: gen('lily') } };
    case 'shards': return { two_sided: true, parent: 'M_WeatheredMasked', scalars: { Weather: 0, PropMode: 1, UseVColor: 0, UseInstColor: 0, UseNormal: 0, UseMR: 0,
      AOStrength: 0, NormalFlipY: 1, UVScaleX: 1, UVScaleY: 1, UVOffsetX: 0, UVOffsetY: 0, RoughMul: 0.08, MetalMul: 0, AlphaCut: 0.5 },
      vectors: { BaseColor: [1, 1, 1, 1] }, textures: { MossAlb: moss.Albedo, MossNrm: moss.Normal, Albedo: gen('shards') } };
    case 'water': return { ...base, parent: 'M_Water', scalars: {}, vectors: {}, textures: { WaveNrm: addTex('waternormals', 'game/assets/textures/misc/waternormals.jpg', 'normal') } };
    case 'marking': return { ...base, parent: 'M_Marking', scalars: {}, vectors: {}, textures: { Tex: gen('paint') } };
    case 'cage': return { two_sided: true, parent: 'M_Cage', scalars: {}, vectors: {}, textures: { Tex: gen('cage') } };
    case 'unlit': return { ...base, parent: 'M_Unlit', scalars: {}, vectors: { BaseColor: [0.004, 0.004, 0.004, 1] }, textures: {} };
    default: console.warn('unknown material kind', kind); return { ...base, parent: 'M_Weathered', scalars: { UseTex: 0 }, vectors: {}, textures: {} };
  }
}

for (const [id, d] of Object.entries(level.materials)) materials[id] = await buildMaterial(id, d);
// procedural layers that are not in level.json
materials.grass = { two_sided: true, parent: 'M_Grass', scalars: {}, vectors: {}, textures: {} };
materials.vine = { two_sided: true, parent: 'M_Foliage', scalars: { Bend: 0.35, Flutter: 0.03, Translucency: 0.6, AlphaCut: 0.45, Hang: 1, VineUV: 1, Height: 1 }, vectors: { Tint: [0.95, 1, 0.9, 1], AlbedoColor: [1, 1, 1, 1] }, textures: { Albedo: gen('vine') } };
materials.ivy = { two_sided: true, parent: 'M_Foliage', scalars: { Bend: 0.02, Flutter: 0.008, Translucency: 0.5, AlphaCut: 0.5, Height: 1 }, vectors: { Tint: [0.9, 1, 0.88, 1], AlbedoColor: [1, 1, 1, 1] }, textures: { Albedo: gen('ivy') } };
materials.VEH_burnt = { two_sided: true, parent: 'M_Weathered', scalars: { Weather: 1, Moss: 0.35, Grime: 1, MossHeight: 0.6, GroundY: 0, WetLevel: -1000,
  PlainRough: 0.9, MetalMul: 0.4, AOStrength: 0.9, NormalDepth: 1.3, UseVColor: 1, Tile: 1.4, RoughMul: 1, AntiTile: 1 },
  vectors: { BaseColor: [0.2, 0.17, 0.15, 1] }, textures: { MossAlb: moss.Albedo, MossNrm: moss.Normal, ...(({ Disp, ...t }) => t)(texSet('rust_coarse_01')) } };
materials.litter = { two_sided: true, parent: 'M_Litter', scalars: {}, vectors: {}, textures: { Tex: gen('litter') } };

// ------------------------------------------------------------------ meshes
const statics = [];
for (let i = 0; i < level.statics; i++) {
  const dst = `${OUT}/meshes/statics/static_${String(i).padStart(2, '0')}.glb`;
  const doc = await io.read(`game/level/static_${String(i).padStart(2, '0')}.glb`);
  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh();
    if (!mesh) continue;
    const nm = node.getName();
    mesh.setName(`SM_${nm}`);
    for (const prim of mesh.listPrimitives()) prepPrimitive(doc, prim);
    statics.push({ mesh: nm, shadow: !nm.endsWith('_ns'), material: mesh.listPrimitives()[0].getMaterial()?.getName() });
  }
  await io.write(dst, doc);
}
console.log('statics', statics.length);

const templates = {};
const tplNames = [...Object.keys(level.templates), ...level.species.map((_, i) => `tree_${i}`), 'grass_clump'];
for (const name of tplNames) {
  const src = `game/level/templates/${name}.glb`;
  if (!fs.existsSync(src)) { console.warn('missing template', src); continue; }
  const dst = `${OUT}/meshes/templates/${name}.glb`;
  const doc = await io.read(src);
  const slots = [];
  for (const node of doc.getRoot().listNodes()) {
    const mesh = node.getMesh();
    if (!mesh) continue;
    mesh.setName(`SM_${name}`); node.setName(`SM_${name}`);
    for (const prim of mesh.listPrimitives()) { prepPrimitive(doc, prim); slots.push(prim.getMaterial()?.getName() || 'grass'); }
  }
  await io.write(dst, doc);
  const t = level.templates[name] || {};
  const translucent = slots.some((s) => translucentIds.has(s));
  const plant = !!t.plant;
  templates[name] = { mesh: name, slots, count: t.count ?? 0, shadow: t.castShadow !== false && (t.size ? t.size[1] > 0.35 : true), plant,
    nanite: !translucent && name !== 'grass_clump', size: t.size };
}
// (the older vehicles_blender.py vans / trucks / buses were replaced by the cars_blender.py props: veh_*.glb)
await writeQuad(`${OUT}/meshes/templates/vine_quad.glb`, 'SM_vine_quad', { offset: [0, -0.5, 0], subdiv: 8, mat: 'vine' });
await writeQuad(`${OUT}/meshes/templates/ivy_quad.glb`, 'SM_ivy_quad', { offset: [0, 0.5, 0], mat: 'ivy' });
await writeQuad(`${OUT}/meshes/templates/litter_plane.glb`, 'SM_litter_plane', { plane: true, mat: 'litter' });
templates.vine_quad = { mesh: 'vine_quad', slots: ['vine'], shadow: true, plant: true, nanite: false };
templates.ivy_quad = { mesh: 'ivy_quad', slots: ['ivy'], shadow: true, plant: true, nanite: false };
templates.litter_plane = { mesh: 'litter_plane', slots: ['litter'], shadow: false, plant: true, nanite: false };

// ------------------------------------------------------------------ instances
// each record: loc(3) quat(4) scale(3) custom(4)
function writeInstances(file, floats, stride, colorAt, customAt = -1) {
  const out = [];
  const n = floats.length / stride;
  for (let i = 0; i < n; i++) {
    const x = convertXform(floats, i * stride);
    const c = [floats[i * stride + colorAt], floats[i * stride + colorAt + 1], floats[i * stride + colorAt + 2]];
    const extra = customAt >= 0 ? floats[i * stride + customAt] : floats[i * stride + colorAt + 3];
    out.push(...x.loc, ...x.q, ...x.s, r4(c[0]), r4(c[1]), r4(c[2]), r4(extra));
  }
  fs.writeFileSync(`${OUT}/instances/${file}.json`, JSON.stringify({ n, stride: 14, data: out }));
  return n;
}
async function meshHeight(file) {
  const doc = await io.read(file);
  let hi = -1e9, lo = 1e9;
  for (const m of doc.getRoot().listMeshes()) for (const p of m.listPrimitives()) { const a = p.getAttribute('POSITION'); const e = []; for (let i = 0; i < a.getCount(); i++) { a.getElement(i, e); hi = Math.max(hi, e[1]); lo = Math.min(lo, e[1]); } }
  return hi - lo;
}
const readF = (f) => { const b = fs.readFileSync(f); return new Float32Array(b.buffer, b.byteOffset, b.byteLength / 4); };
const placements = {};
for (const name of Object.keys(level.templates)) {
  const f = `game/level/instances/${name}.bin`;
  if (!fs.existsSync(f) || !level.templates[name].count) continue;
  placements[name] = { template: name, n: writeInstances(name, readF(f), 16, 12) };
}
{
  // the Godot build used flat-coloured procedural blade clumps; in Unreal use the scanned Poly Haven grass meshes
  const g = readF('game/level/instances/grass.bin');
  const clumpH = await meshHeight('game/level/templates/grass_clump.glb');
  const kinds = [['grass2e', 1.15], ['grass2d', 1.1], ['grassLarge', 1.0]];
  const parts = kinds.map(() => []);
  for (let i = 0; i < g.length / 16; i++) parts[i % 3].push(...g.slice(i * 16, i * 16 + 16));
  kinds.forEach(([tpl, mul], k) => {
    const h = level.templates[tpl].size[1];
    const f = new Float32Array(parts[k]);
    const sc = (clumpH / h) * mul;
    for (let i = 0; i < f.length / 16; i++) for (const r of [0, 1, 2, 4, 5, 6, 8, 9, 10]) f[i * 16 + r] *= sc;
    placements[`grass_${k}`] = { template: tpl, n: writeInstances(`grass_${k}`, f, 16, 12), cull: [5000, 8000] };
  });
}
placements.vines = { template: 'vine_quad', n: writeInstances('vines', readF('game/level/instances/vines.bin'), 16, 12), cull: [22000, 26000] };
placements.ivy = { template: 'ivy_quad', n: writeInstances('ivy', readF('game/level/instances/ivy.bin'), 16, 12), cull: [22000, 26000] };
placements.litter = { template: 'litter_plane', n: writeInstances('litter', readF('game/level/instances/litter.bin'), 20, 12, 16), cull: [6000, 7000] };
// trees: one placement per species
level.species.forEach((sp, si) => {
  const fl = [];
  for (const t of level.trees) if (t.s === si) fl.push(...t.t, 1, 1, 1, 1);
  placements[`trees_${si}`] = { template: `tree_${si}`, n: writeInstances(`trees_${si}`, new Float32Array(fl), 16, 12) };
});

// ------------------------------------------------------------------ colliders
const colliders = [];
for (const b of level.colliders.boxes) colliders.push({ loc: P(b[0], b[1], b[2]), q: [0, 0, 0, 1], ext: [r4(Math.max(b[3], 0.02) * 50), r4(Math.max(b[5], 0.02) * 50), r4(Math.max(b[4], 0.02) * 50)] });
for (const o of level.colliders.obbs) {
  const x = convertXform(o.t, 0);
  colliders.push({ loc: x.loc, q: x.q, ext: [r4(o.s[0] * 50), r4(o.s[2] * 50), r4(o.s[1] * 50)] });
}

// ------------------------------------------------------------------ markers + sun
const mk = level.markers;
const yawUE = (y) => r4((Math.atan2(-Math.cos(y), -Math.sin(y)) * 180) / Math.PI);
const markers = {
  spawn: { loc: P(...mk.spawn.pos), yaw: yawUE(mk.spawn.yaw) },
  relay: P(...mk.relay),
  cans: mk.cans.map((c) => ({ loc: P(...c.pos), yaw: yawUE(c.yaw), hint: c.hint })),
  rats: mk.rats.map((r) => P(...r)),
  // searchable furniture inside the walk-in buildings, plus the bottom / top of the climbable tower
  loot: (mk.loot ?? []).map((l) => ({ loc: P(...l.p), kind: l.kind })),
  enterable: (mk.enterable ?? []).map((e) => ({ min: P(e.x0, 0, e.z0), max: P(e.x1, e.h, e.z1), climb: e.climb })),
  canal: mk.canal, bounds: mk.bounds,
};
const sunPresets = {};
for (const [k, s] of Object.entries(sky)) {
  const d = [s.sun[0], s.sun[2], s.sun[1]]; // toward the sun, UE axes
  const f = d.map((v) => -v); // light direction
  sunPresets[k] = { pitch: r4((Math.asin(f[2]) * 180) / Math.PI), yaw: r4((Math.atan2(f[1], f[0]) * 180) / Math.PI), color: s.sunColor, intensity: s.sunIntensity };
}

fs.writeFileSync(`${OUT}/manifest.json`, JSON.stringify({ root: abs(OUT), textures, materials, statics, templates, placements, colliders, markers, sun: sunPresets,
  overgrowth: level.overgrowth }, null, 1));
console.log('textures', Object.keys(textures).length, 'materials', Object.keys(materials).length, 'templates', Object.keys(templates).length,
  'placements', Object.values(placements).reduce((a, p) => a + p.n, 0), 'colliders', colliders.length);

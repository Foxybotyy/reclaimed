import * as THREE from 'three';
import { templateFromGLTF } from '../util/instancer.js';
import { MeshBuilder, catenaryPoints, addTube } from '../util/geo.js';
import { RNG } from '../util/rng.js';
import { STREETS, CANAL, BRIDGE, FOOTBRIDGE, onSidewalk } from './layout.js';
import { makeVehicle, makeTrafficLight, makeCone, makeTank, makeDish, makeAntenna, makeCage, paintPatch } from './procgen.js';
import { createSignAtlas, createCageTexture } from './textures.js';

const UP = new THREE.Vector3(0, 1, 0);
const all = () => true;

// insulator tops on the Poly Haven pole presets (pole base at the origin, crossarms along local x): top crossarm with
// three conductors, lower arm with two, and the clamp for the low cable bundle. Measured from the glTF.
const POLE_ANCHORS = {
  pole1: { top: [[-0.45, 5.82, 0.11], [0, 5.82, 0.11], [0.45, 5.82, 0.11]], low: [[-0.2, 4.72, 0.12], [0.2, 4.72, 0.12]], clamp: [[0, 3.87, 0.15]] },
  pole2: { top: [[-0.45, 5.82, 0.11], [0, 5.82, 0.11], [0.45, 5.82, 0.11]], low: [[-0.2, 4.72, 0.12], [0.2, 4.72, 0.12]], clamp: [[0, 3.87, 0.15]] },
  pole3: { top: [[-0.7, 5.82, 0.11], [-0.25, 5.82, 0.11], [0.2, 5.82, 0.11]], low: [[-0.2, 4.72, -0.12], [0.2, 4.72, -0.12]], clamp: [[0, 3.87, 0.15]] },
};
const poleAnchors = (p, group) => POLE_ANCHORS[p.kind][group].map((l) => new THREE.Vector3(...l).multiplyScalar(p.scale).applyAxisAngle(UP, p.yaw).add(p.pos));

// Blender-built abandoned vehicles (tools/ue/cars_blender.py): baked weathered paint per colour plus a burnt wreck
export const VEHICLES = {
  sedan: { red: [0.33, 0.035, 0.03], white: [0.62, 0.61, 0.57], blue: [0.05, 0.1, 0.24], green: [0.07, 0.16, 0.1], black: [0.025, 0.025, 0.027] },
  hatch: { silver: [0.4, 0.41, 0.41], yellow: [0.55, 0.36, 0.04], red: [0.38, 0.06, 0.04], teal: [0.1, 0.25, 0.27], beige: [0.42, 0.35, 0.24] },
  van: { white: [0.6, 0.6, 0.56], red: [0.36, 0.05, 0.035], blue: [0.08, 0.17, 0.32] },
  truck: { white: [0.62, 0.62, 0.58], orange: [0.55, 0.22, 0.04] },
  bus: { teal: [0.08, 0.25, 0.3], red: [0.38, 0.07, 0.05] },
};

export const GLB = {
  ac: ['exterior_aircon_unit', (n) => n === 'exterior_aircon_unit', { center: true, back: true }],
  ac2: ['exterior_aircon_unit', (n) => n === 'exterior_aircon_unit_rusted', { center: true, back: true }],
  shutter: ['rollershutter_door', (n) => n === 'rollershutter_door', { center: true, back: true }],
  shutterG: ['rollershutter_door', (n) => n === 'rollershutter_door_graffiti', { center: true, back: true }],
  feP: ['modular_fire_escape', (n) => n === 'modular_fire_escape_platform_middle', { center: true, back: true }],
  feR: ['modular_fire_escape', (n) => n === 'modular_fire_escape_railing_middle', { center: true, back: true }],
  feS: ['modular_fire_escape', (n) => n === 'modular_fire_escape_stairs', { center: true, back: true }],
  feL: ['modular_fire_escape', (n) => n === 'modular_fire_escape_ladder_bottom', { center: true, back: true }],
  pole1: ['modular_electricity_poles', (n) => n.startsWith('preset_01_'), { originNode: 'preset_01_pole' }],
  pole2: ['modular_electricity_poles', (n) => n.startsWith('preset_02_'), { originNode: 'preset_02_pole' }],
  pole3: ['modular_electricity_poles', (n) => n.startsWith('preset_03_'), { originNode: 'preset_03_pole' }],
  lamp: ['street_lamp_01', all, {}],
  wallLamp: ['street_lamp_02', all, { ground: false }],
  trashcan: ['metal_trash_can', (n) => n.startsWith('metal_trash_can') && !n.includes('rust'), { center: true }],
  trashcan2: ['metal_trash_can', (n) => n.includes('rust'), { center: true }],
  hydrant: ['fire_hydrant', (n) => !n.includes('aged'), { center: true }],
  hydrant2: ['fire_hydrant', (n) => n.includes('aged'), { center: true }],
  utilbox: ['utility_box_01', all, { center: true }],
  barrier: ['concrete_road_barrier', all, { center: true }],
  manhole: ['water_manhole_cover', all, { center: true, ground: false }],
  trashbag: ['trashbag', all, { center: true }],
  // Blender-built bins (tools/ue/bins_blender.py): council wheelie bins and a front-load dumpster on the scanned
  // green_metal_rust set. Their fronts face -Z, so placements add a half turn where it matters
  wheelieG: ['wheelie_bin', (n) => n === 'wheelie_green', { center: true }],
  wheelieGa: ['wheelie_bin', (n) => n === 'wheelie_green_ajar', { center: true }],
  wheelieK: ['wheelie_bin', (n) => n === 'wheelie_grey', { center: true }],
  wheelieKa: ['wheelie_bin', (n) => n === 'wheelie_grey_ajar', { center: true }],
  dumpster: ['dumpster_hq', (n) => n.startsWith('dumpster_closed'), { center: true }],
  dumpsterO: ['dumpster_hq', (n) => n.startsWith('dumpster_open'), { center: true }],
  cardbox: ['cardboard_box_01', all, { center: true }],
  barrel: ['Barrel_01', all, { center: true }],
  barrel2: ['barrel_03', all, { center: true }],
  crate: ['wooden_crate_01', all, { center: true }],
  pcrate: ['plastic_crate_01', all, { center: true }],
  tyre: ['old_tyre', all, { center: true }],
  rim: ['rusted_wheel_rim_01', all, { center: true }],
  coveredCar: ['covered_car', all, { center: true }],
  payphone: ['korean_public_payphone_01', all, { center: true }],
  generator: ['portable_generator', all, { center: true }],
  jerrycan: ['metal_jerrycan', all, { center: true }],
  radio: ['vintage_radio_transceiver', (n) => !n.includes('cable_curve'), { center: true }],
  secLight: ['security_light', all, { center: true, back: true, ground: false }],
  duct: ['modular_airduct_circular_01', (n) => n === 'modular_airduct_rectangular_converter' || n === 'modular_airduct_rectangular_vent_fan', { center: true }],
  rock1: ['rock_moss_set_01', (n) => n === 'rock_moss_set_01_rock01', { center: true }],
  rock2: ['rock_moss_set_01', (n) => n === 'rock_moss_set_01_rock04', { center: true }],
  rock3: ['rock_moss_set_01', (n) => n === 'rock_moss_set_01_rock05', { center: true }],
  deadTrunk: ['dead_tree_trunk', all, { center: true }],
  roots: ['root_cluster_01', all, { center: true }],
  rat: ['street_rat', all, { center: true }],
  fence: ['modular_chainlink_fence', (n) => n === 'modular_chainlink_fence_double', { center: true }],
  fencePost: ['modular_chainlink_fence', (n) => n === 'modular_chainlink_fence_post', { center: true }],
  // building interiors
  f_sofa: ['sofa_02', all, { center: true }],
  f_sofa2: ['Sofa_01', all, { center: true }],
  f_arm: ['ArmChair_01', all, { center: true }],
  f_bed: ['old_bed_frame', all, { center: true }],
  f_bookshelf: ['wooden_bookshelf_worn', all, { center: true }],
  f_cabinet: ['painted_wooden_cabinet_02', all, { center: true }],
  f_drawers: ['drawer_cabinet', all, { center: true }],
  f_shelves: ['steel_frame_shelves_02', all, { center: true }],
  f_pchair: ['plastic_monobloc_chair_01', all, { center: true }],
  f_schair: ['SchoolChair_01', all, { center: true }],
  f_tv: ['Television_01', all, { center: true }],
  f_micro: ['vintage_microwave', all, { center: true }],
  f_case: ['vintage_suitcase', all, { center: true }],
  f_table: ['WoodenTable_01', all, { center: true }],
  f_dchair: ['dining_chair_02', all, { center: true }],
  f_wchair: ['WoodenChair_01', all, { center: true }],
  f_ctable: ['CoffeeTable_01', all, { center: true }],
  f_desk: ['metal_office_desk', all, { center: true }],
  f_night: ['ClassicNightstand_01', all, { center: true }],
  f_stove: ['electric_stove', all, { center: true }],
  f_fan: ['ceiling_fan', all, { center: true }],
  f_frame: ['hanging_picture_frame_01', all, { center: true, back: true, ground: false }],
  f_clock: ['wall_clock', all, { center: true, back: true, ground: false }],
  f_stool: ['metal_stool_01', all, { center: true }],
  f_pshelves: ['painted_wooden_shelves', all, { center: true }],
  f_stable: ['small_wooden_table_01', all, { center: true }],
  f_side: ['side_table_01', all, { center: true }],
};for (const [kind, cols] of Object.entries(VEHICLES)) {
  for (const c of [...Object.keys(cols), 'burnt']) GLB[`${kind}_${c}`] = [`veh_${kind}`, (n) => n === `${kind}_${c}`, { center: true }];
}


export class Props {
  constructor(ctx) {
    this.ctx = ctx;
    this.rng = new RNG(31337);
  }

  async loadTemplates() {
    const { assets, materials, instancer } = this.ctx;
    const models = [...new Set(Object.values(GLB).map((d) => d[0]))];
    const loaded = {};
    await Promise.all(models.map(async (m) => { loaded[m] = await assets.gltf(m); }));
    const matCache = new Map();
    const mapMat = (m) => {
      if (matCache.has(m)) return matCache.get(m);
      let out = m;
      if (/aircon_unit(_rusted)?_02/.test(m.name)) { out = m.clone(); out.color.setScalar(0.18); out.alphaTest = 0.5; out.transparent = false; }
      if (/glass/.test(m.name)) { out = m.clone(); out.transparent = true; out.opacity = 0.35; out.depthWrite = false; out.roughness = 0.1; }
      if (/chainlink.*wire/.test(m.name)) { out = m.clone(); out.alphaTest = 0.5; out.transparent = false; out.side = THREE.DoubleSide; }
      if (out.transparent && out.opacity >= 0.99) out.transparent = false;
      // bins get emptied and hosed and the cars carry their own baked weathering: almost no extra moss
      // (roughness / tint overrides live in export_ue.mjs)
      const bin = /wheelie|dumpster|^(sedan|hatch|van|truck|bus)_/.test(m.name);
      materials.imported(out, { weather: /glass/.test(m.name) ? null : bin ? { moss: 0.04, grime: 0.35, mossHeight: 0.3 } : { moss: 0.3, grime: 0.4, mossHeight: 0.6 } });
      matCache.set(m, out);
      return out;
    };
    for (const [name, [model, filter, opts]] of Object.entries(GLB)) {
      const tpl = templateFromGLTF(loaded[model], { filter, materialMap: mapMat, ...opts });
      if (!tpl.parts.length) { console.warn('empty template', name); continue; }
      const small = ['trashbag', 'cardbox', 'jerrycan', 'radio', 'rat', 'manhole', 'tyre', 'rim'].includes(name);
      instancer.define(name, tpl, { castShadow: !['manhole'].includes(name), chunked: !small || true });
    }
    this.tyreTpl = instancer.get('tyre');
    this.buildProcTemplates();
  }

  buildProcTemplates() {
    const { materials: M, instancer } = this.ctx;
    const rustSet = M.textureSet('rust_coarse_01');
    const paint = M.register(new THREE.MeshStandardMaterial({ map: rustSet.map, normalMap: rustSet.normalMap, roughnessMap: rustSet.arm, roughness: 1, metalness: 0 }),
      [M.weatherPatch({ moss: 0.7, grime: 0.5, mossHeight: 0.5 }), paintPatch(0.55)]);
    const vglass = M.plain({ color: 0x0b0c0c, roughness: 0.12, metalness: 0.0, weather: { moss: 0.15, grime: 1.0 } });
    const trim = M.plain({ color: 0x151515, roughness: 0.75, weather: { moss: 0.3, grime: 0.6 } });
    const light = M.plain({ vertexColors: true, roughness: 0.2, weather: { moss: 0, grime: 0.8 } });
    const interior = new THREE.MeshBasicMaterial({ color: 0x050505 });
    const vm = { paint, glass: vglass, trim, light, interior };


    const poleMat = M.register(new THREE.MeshStandardMaterial({ map: rustSet.map, normalMap: rustSet.normalMap, roughnessMap: rustSet.arm, color: 0xffffff }),
      [M.weatherPatch({ moss: 0.3, grime: 0.5 }), paintPatch(0.35)]);
    instancer.define('traffic', makeTrafficLight({ pole: poleMat, head: M.plain({ color: 0x2a2c2a, roughness: 0.6 }), lens: M.plain({ vertexColors: true, roughness: 0.15, weather: { moss: 0, grime: 0.6 } }) }));
    instancer.define('cone', makeCone({ orange: M.plain({ color: 0xc8440f, roughness: 0.6, weather: { moss: 0.3, grime: 1 } }), white: M.plain({ color: 0xd8d8d0, roughness: 0.4, weather: { moss: 0.1, grime: 1 } }) }));
    instancer.define('tank', makeTank(M.pbr('rusty_metal_02', { weather: { moss: 0.4, grime: 0.5 } })));
    instancer.define('dish', makeDish({ dish: M.plain({ color: 0xc9c7c0, roughness: 0.55, side: THREE.DoubleSide, weather: { moss: 0.4, grime: 1 } }), metal: M.plain({ color: 0x55524c, roughness: 0.6, metalness: 0.5 }) }));
    instancer.define('antenna', makeAntenna(M.plain({ color: 0x3a3936, roughness: 0.55, metalness: 0.6, weather: { moss: 0, grime: 0.4 } })));
    const cageTex = createCageTexture();
    this.ctx.generatedTextures.cage = cageTex;
    const cageMat = new THREE.MeshStandardMaterial({ map: cageTex, alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.65, metalness: 0.4 });
    cageMat.userData.def = { kind: 'cage' };
    M.register(cageMat);
    instancer.define('cage', makeCage(cageMat));
  }

  placeAll() {
    this.vacantLots();
    this.avenue();
    this.canalSide();
    this.narrowStreets();
    this.alley();
    this.fireEscapes();
    this.signs();
    this.wires();
  }

  obb(x, z, yaw, sx, sy, sz, y = 0) {
    const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y + sy / 2, z), new THREE.Quaternion().setFromAxisAngle(UP, yaw), new THREE.Vector3(1, 1, 1));
    this.ctx.obbs.push({ m, size: new THREE.Vector3(sx, sy, sz) });
  }

  vehicle(kind, x, z, yaw, color) {
    const inst = this.ctx.instancer;
    if (kind === 'coveredCar') {
      inst.place('coveredCar', x, 0, z, yaw + Math.PI / 2, 1, color);
      this.obb(x, z, yaw, 4.3, 1.4, 1.8);
      return;
    }
    // pick the baked paint closest to the colour asked for; one in eight is a burnt-out wreck
    let name = kind;
    if (VEHICLES[kind]) {
      const want = color ?? new THREE.Color(0.5, 0.5, 0.5);
      let best = 1e9;
      for (const [c, rgb] of Object.entries(VEHICLES[kind])) {
        const d = (rgb[0] - want.r) ** 2 + (rgb[1] - want.g) ** 2 + (rgb[2] - want.b) ** 2;
        if (d < best) { best = d; name = `${kind}_${c}`; }
      }
      this.vrng ??= new RNG(4242);  // own stream: variant picks must not shift the other placements
      if (this.vrng.next() < 0.125) name = `${kind}_burnt`;
    }
    const t = inst.get(name);
    inst.place(name, x, 0, z, yaw, 1, new THREE.Color(1, 1, 1).multiplyScalar(0.92 + 0.08 * (this.vrng?.next() ?? 1)));
    this.obb(x, z, yaw, t.size.x - 0.1, t.size.y, t.size.z - 0.1);
    // overgrowth around wrecks
    this.ctx.spots.wrecks.push({ x, z, r: Math.max(t.size.x, t.size.z) * 0.6 });
  }

  carColor(rng) {
    return new THREE.Color(...rng.pick([[0.45, 0.07, 0.05], [0.72, 0.71, 0.66], [0.45, 0.46, 0.46], [0.09, 0.16, 0.33], [0.12, 0.26, 0.17], [0.55, 0.45, 0.3], [0.06, 0.06, 0.06], [0.68, 0.48, 0.08], [0.3, 0.42, 0.5]]));
  }

  avenue() {
    const rng = this.rng.fork(1);
    const inst = this.ctx.instancer;
    const av = STREETS[0];
    // vehicles
    const lanes = [-6.3, -2.2, 2.2, 6.3];
    const used = [];
    const free = (x, z, r) => used.every((u) => Math.hypot(u[0] - x, u[1] - z) > r + u[2]);
    const tries = 60;
    for (let i = 0; i < tries && used.length < 22; i++) {
      const z = rng.range(-26, 140);
      if ((z > 52 && z < 80) || (z > 12 && z < 27 && false)) continue;
      const lane = rng.pick(lanes);
      const x = lane + rng.range(-0.8, 0.8);
      const kind = rng.weighted([['sedan', 30], ['hatch', 18], ['coveredCar', 16], ['van', 14], ['truck', 9], ['bus', 5]]);
      const r = kind === 'bus' ? 6 : kind === 'truck' ? 4.5 : 3;
      if (!free(x, z, r)) continue;
      used.push([x, z, r]);
      const dir = lane < 0 ? Math.PI / 2 : -Math.PI / 2;
      const crash = rng.chance(0.25) ? rng.range(-0.9, 0.9) : rng.range(-0.15, 0.15);
      this.vehicle(kind, x, z, dir + crash, kind === 'coveredCar' ? new THREE.Color(1, 1, 1).multiplyScalar(rng.range(0.6, 1.1)) : this.carColor(rng));
    }
    // bus across the intersection and a truck near the bridge
    this.vehicle('bus', -3, 66, 0.25, new THREE.Color(0.2, 0.36, 0.42));
    this.vehicle('truck', 5.5, -22, -Math.PI / 2 + 0.2, new THREE.Color(0.75, 0.74, 0.7));

    // sidewalk trees/lamps/clutter
    for (const side of [-1, 1]) {
      for (let z = av.z0 + 6; z < av.z1 - 4; z += 14) {
        if (z > 54 && z < 78) continue;
        if (side > 0 && z > 12 && z < 27) continue;
        this.ctx.spots.streetTrees.push({ x: side * 10.7 + rng.range(-0.3, 0.3), z: z + rng.range(-1, 1), big: true });
      }
      for (let z = av.z0 + 13; z < av.z1 - 4; z += 28) {
        if (z > 54 && z < 78) continue;
        if (side > 0 && z > 12 && z < 27) continue;
        inst.place('lamp', side * 9.0, 0.15, z, side > 0 ? -Math.PI / 2 : Math.PI / 2, 1.55);
        this.obb(side * 9.0, z, 0, 0.3, 6, 0.3);
      }
      for (let z = av.z0 + 4; z < av.z1 - 4; z += rng.range(6, 14)) {
        if (z > 54 && z < 78) continue;
        const x = side * rng.range(11.8, 12.6);
        const k = rng.weighted([['trashbag', 4], ['cardbox', 2], ['trashcan', 1], ['trashcan2', 1], ['wheelie', 2], ['utilbox', 1], ['hydrant2', 1], ['barrel', 1], ['pcrate', 1]]);
        this.clutter(k, x, z, rng);
      }
    }
    // traffic lights at the cross street
    inst.place('traffic', -10.6, 0.15, 56.5, 0, 1);
    inst.place('traffic', 10.6, 0.15, 75.5, Math.PI, 1);
    inst.place('traffic', 10.6, 0.15, 56.5, Math.PI, 0.85);
    for (const [x, z] of [[-10.6, 56.5], [10.6, 75.5], [10.6, 56.5]]) this.obb(x, z, 0, 0.3, 6, 0.3);
    // checkpoint near the bridge
    for (let i = 0; i < 4; i++) {
      inst.place('barrier', -7.5 + i * 2.6, 0, -29.5 + (i % 2) * 0.6, rng.range(-0.15, 0.15), 1);
      this.obb(-7.5 + i * 2.6, -29.5 + (i % 2) * 0.6, 0, 2.2, 1, 0.7);
    }
    for (let i = 0; i < 9; i++) inst.place('cone', rng.range(-8, 8), 0, rng.range(-32, -24), rng.next() * 6, 1);
    // barricade at the far south end
    for (let x = -12; x <= 12; x += 2.4) {
      const bz = 144 + rng.range(-0.3, 0.3), yaw = rng.range(-0.1, 0.1);
      inst.place('barrier', x, 0, bz, yaw, 1);
      this.obb(x, bz, yaw, 2.2, 1, 0.7);
    }
    this.vehicle('bus', 0, 139, 0.12, new THREE.Color(0.55, 0.12, 0.1));
    // payphone, manholes
    inst.place('payphone', -12.0, 0.15, 40, Math.PI / 2, 1);
    this.obb(-12, 40, 0, 1, 2.2, 1);
    for (let z = -20; z < 140; z += 23) inst.place('manhole', rng.range(-6, 6), 0.012, z, rng.next() * 6, 1.3);
    // rubble piles
    for (let i = 0; i < 6; i++) this.ctx.spots.rubble.push({ x: rng.pick([-11, 11]) + rng.range(-1, 1), z: rng.range(-20, 140), r: rng.range(1.2, 2.6) });
  }

  vacantLots() {
    const rng = this.rng.fork(7);
    const inst = this.ctx.instancer;
    const F = inst.get('fence');
    for (const v of this.ctx.spots.vacant) {
      // chain-link fence along the avenue side with a torn-open gap
      const len = v.z1 - v.z0;
      const seg = F ? F.size.x : 1.9;
      const gapAt = Math.floor(len / seg / 2);
      for (let i = 0, z = v.z0 + seg / 2; z < v.z1; z += seg, i++) {
        inst.place('fencePost', v.x1 - 0.2, 0, z - seg / 2, 0, 1);
        if (i === gapAt || i === gapAt + 1) continue;
        const lean = rng.chance(0.25) ? rng.range(-0.25, 0.25) : 0;
        const m = new THREE.Matrix4().compose(new THREE.Vector3(v.x1 - 0.2, 0, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(0, Math.PI / 2, lean)), new THREE.Vector3(1, 1, 1));
        inst.add('fence', m);
        this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(v.x1 - 0.35, 0, z - seg / 2), new THREE.Vector3(v.x1 - 0.05, 2.4, z + seg / 2)));
      }
      // junk inside
      for (let i = 0; i < 10; i++) {
        const x = rng.range(v.x0 + 2, v.x1 - 2), z = rng.range(v.z0 + 2, v.z1 - 2);
        this.clutter(rng.pick(['tyre', 'trashbag', 'cardbox', 'barrel2', 'pcrate', 'rim', 'crate']), x, z, rng, 0);
      }
      this.ctx.spots.rubble.push({ x: rng.range(v.x0 + 4, v.x1 - 6), z: rng.range(v.z0 + 4, v.z1 - 4), r: rng.range(2.2, 3.4) });
      this.vehicle('sedan', rng.range(v.x0 + 5, v.x1 - 6), rng.range(v.z0 + 4, v.z1 - 4), rng.next() * 6, this.carColor(rng));
      for (let i = 0; i < 4; i++) this.ctx.spots.streetTrees.push({ x: rng.range(v.x0 + 2, v.x1 - 3), z: rng.range(v.z0 + 2, v.z1 - 2), big: true, wild: true });
    }
  }

  /** A front-load dumpster facing yaw (proc-dumpster convention, front at +z); open ones overflow with bags. */
  dumpster(x, z, yaw, rng, y = 0) {
    const inst = this.ctx.instancer;
    const open = rng.chance(0.5);
    inst.place(open ? 'dumpsterO' : 'dumpster', x, y, z, yaw + Math.PI, 1, new THREE.Color(1, 1, 1).multiplyScalar(rng.range(0.8, 1)));
    this.obb(x, z, yaw, 1.95, 1.45, 1.2, y);
    const c = Math.cos(yaw), s = Math.sin(yaw);
    if (open) for (let i = 0, n = rng.int(3, 6); i < n; i++) {
      inst.place('trashbag', x + rng.range(-0.7, 0.7) * c, y + rng.range(0.95, 1.2), z - rng.range(-0.7, 0.7) * s + rng.range(-0.25, 0.25), rng.next() * 6, rng.range(0.7, 1.0));
    }
    for (let i = 0, n = rng.int(1, 4); i < n; i++) {
      // bags dumped beside it, mostly in front
      const a = rng.range(-1.1, 1.1), d = rng.range(0.9, 1.5);
      inst.place('trashbag', x + a * c + d * s, y, z - a * s + d * c, rng.next() * 6, rng.range(0.75, 1.2));
    }
  }

  clutter(k, x, z, rng, y = 0.15) {
    const inst = this.ctx.instancer;
    if (k === 'wheelie') k = rng.pick(['wheelieG', 'wheelieGa', 'wheelieK', 'wheelieKa', 'wheelieG', 'wheelieK']);
    if (k === 'dumpster') { this.dumpster(x, z, rng.next() * 6.28, rng, y); return; }
    if (k === 'trashbag') {
      const n = rng.int(1, 5);
      for (let i = 0; i < n; i++) inst.place('trashbag', x + rng.range(-0.6, 0.6), y, z + rng.range(-0.6, 0.6), rng.next() * 6, rng.range(0.8, 1.25));
      return;
    }
    if (k === 'cardbox') {
      const n = rng.int(1, 4);
      for (let i = 0; i < n; i++) {
        const m = new THREE.Matrix4().compose(new THREE.Vector3(x + rng.range(-0.6, 0.6), y + (rng.chance(0.3) ? 0.05 : 0), z + rng.range(-0.6, 0.6)),
          new THREE.Quaternion().setFromEuler(new THREE.Euler(rng.chance(0.3) ? rng.range(-1.5, 1.5) : 0, rng.next() * 6, 0)), new THREE.Vector3(1, 1, 1).multiplyScalar(rng.range(0.9, 1.3)));
        inst.add('cardbox', m);
      }
      return;
    }
    const wheelie = k.startsWith('wheelie');
    if (k === 'trashcan' || k === 'trashcan2' || wheelie) {
      // bins are never neat: knocked over and spilling, or overflowing with bags heaped around them
      const yaw = rng.next() * 6.28;
      const dir = new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw));
      if (rng.chance(0.35)) {
        const r = wheelie ? inst.get(k).size.x / 2 : inst.get(k).size.z / 2;
        const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y + r, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(0, yaw, Math.PI / 2 + rng.range(-0.05, 0.05), 'YXZ')), new THREE.Vector3(1, 1, 1));
        inst.add(k, m);
        // lying on its side the bin's base stays at (x, z) and its open top points along -dir
        const h = inst.get(k).size.y;
        this.obb(x - dir.x * h / 2, z - dir.z * h / 2, yaw, 0.9, 0.55, 0.6, y);
        // the spill: bags and a box tumbling out of the open top
        for (let i = 0, n = rng.int(1, 3); i < n; i++) {
          const d = h + 0.3 + i * 0.45;
          inst.place('trashbag', x - dir.x * d + rng.range(-0.3, 0.3), y, z - dir.z * d + rng.range(-0.3, 0.3), rng.next() * 6, rng.range(0.6, 0.95));
        }
        if (rng.chance(0.5)) this.clutter('cardbox', x - dir.x * (h + 1.4), z - dir.z * (h + 1.4), rng, y);
        return;
      }
      inst.place(k, x, y, z, yaw, 1);
      if (wheelie) this.obb(x, z, yaw, 0.62, 1.05, 0.78, y);
      else this.obb(x, z, 0, 0.55, 1, 0.55, y);
      if (wheelie && !k.endsWith('a')) {
        // lid shut: bags piled against it instead
        for (let i = 0, n = rng.int(0, 3); i < n; i++) {
          const a = rng.next() * 6.28;
          inst.place('trashbag', x + Math.cos(a) * rng.range(0.6, 0.95), y, z + Math.sin(a) * rng.range(0.6, 0.95), rng.next() * 6, rng.range(0.7, 1.1));
        }
        return;
      }
      // overflow: a bag sitting in the open top, more bags against the sides
      if (rng.chance(0.6)) inst.place('trashbag', x + rng.range(-0.08, 0.08), y + inst.get(k).size.y * 0.82, z + rng.range(-0.08, 0.08), rng.next() * 6, rng.range(0.55, 0.75));
      for (let i = 0, n = rng.int(1, 4); i < n; i++) {
        const a = rng.next() * 6.28;
        inst.place('trashbag', x + Math.cos(a) * rng.range(0.55, 0.9), y, z + Math.sin(a) * rng.range(0.55, 0.9), rng.next() * 6, rng.range(0.7, 1.15));
      }
      return;
    }
    inst.place(k, x, y, z, rng.next() * 6, 1);
    if (['utilbox', 'barrel', 'barrel2'].includes(k)) this.obb(x, z, 0, 0.55, 1, 0.55, y);
  }

  canalSide() {
    const rng = this.rng.fork(2);
    const inst = this.ctx.instancer;
    const poles = { s: [], n: [] };
    // north poles stand 1.6 m off the facades so their crossarms clear the walls and blade signs
    for (const [key, zPole, zTree, sgn] of [['s', -34.3, -36.6, 1], ['n', -66.5, -64.0, -1]]) {
      for (let x = -182; x < 182; x += 28) {
        const px = x + rng.range(-2, 2);
        if (px > BRIDGE.x0 - 2 && px < BRIDGE.x1 + 2) continue;
        const kind = rng.pick(['pole1', 'pole2', 'pole3']);
        // crossarm across the line of poles (the line runs along x), its long side (local -x) out over the canal
        const yaw = sgn > 0 ? -Math.PI / 2 : Math.PI / 2;
        inst.place(kind, px, 0.15, zPole, yaw, 1.65);
        poles[key].push({ kind, yaw, scale: 1.65, pos: new THREE.Vector3(px, 0.15, zPole), side: -sgn });
        this.obb(px, zPole, 0, 0.35, 10, 0.35);
      }
      for (let x = -178; x < 178; x += rng.range(14, 22)) {
        if (x > BRIDGE.x0 - 3 && x < BRIDGE.x1 + 3) continue;
        if (x > FOOTBRIDGE.x0 - 3 && x < FOOTBRIDGE.x1 + 3) continue;
        this.ctx.spots.streetTrees.push({ x, z: zTree + rng.range(-0.4, 0.4), big: rng.chance(0.6) });
      }
      for (let x = -170; x < 170; x += 31) {
        if (x > BRIDGE.x0 - 3 && x < BRIDGE.x1 + 3) continue;
        inst.place('lamp', x, 0.15, sgn > 0 ? -38.2 : -61.8, sgn > 0 ? Math.PI : 0, 1.5);
      }
      for (let x = -180; x < 180; x += rng.range(5, 12)) {
        const k = rng.weighted([['trashbag', 3], ['cardbox', 1], ['barrel2', 1], ['pcrate', 1], ['tyre', 1], ['nothing', 4]]);
        if (k !== 'nothing') this.clutter(k, x, zPole + sgn * rng.range(-0.5, 0.8), rng);
      }
    }
    this.polesS = poles.s; this.polesN = poles.n;
    // relay camp on the bridge
    const R = this.ctx.relay;
    inst.place('crate', R.x - 0.3, 0.15, R.z + 0.6, 0.2, 1.2);
    inst.place('crate', R.x - 0.3, 0.15 + 0.38, R.z + 0.6, -0.1, 1.2);
    inst.place('pcrate', R.x + 1.4, 0.15, R.z + 1.6, 0.6, 1);
    inst.place('barrel2', R.x + 1.6, 0.15, R.z - 1.2, 0, 1);
    this.obb(R.x - 0.3, R.z + 0.6, 0.2, 1.1, 0.8, 0.6);
  }

  narrowStreets() {
    const rng = this.rng.fork(3);
    const inst = this.ctx.instancer;
    for (const [si, s] of STREETS.filter((s) => s.kind === 'narrow').entries()) {
      const alongZ = s.axis === 'z';
      const len = alongZ ? s.z1 - s.z0 : s.x1 - s.x0;
      // parked cars on one side
      for (let t = 6; t < len - 6; t += rng.range(7, 16)) {
        if (!rng.chance(0.55)) continue;
        const along = (alongZ ? s.z0 : s.x0) + t;
        if (!alongZ && Math.abs(along) < 16) continue;
        if (alongZ && along > 56) continue;
        const across = (alongZ ? s.x1 : s.z1) - s.walk - 1.3;
        const kind = rng.weighted([['sedan', 4], ['hatch', 3], ['coveredCar', 3], ['van', 2]]);
        const yaw = (alongZ ? -Math.PI / 2 : 0) + rng.range(-0.12, 0.12) + (rng.chance(0.5) ? Math.PI : 0);
        const [x, z] = alongZ ? [across, along] : [along, across];
        this.vehicle(kind, x, z, yaw, kind === 'coveredCar' ? new THREE.Color(1, 1, 1).multiplyScalar(rng.range(0.6, 1.1)) : this.carColor(rng));
      }
      // clutter against the walls
      for (let t = 2; t < len - 2; t += rng.range(3, 8)) {
        const along = (alongZ ? s.z0 : s.x0) + t;
        const side = rng.chance(0.5) ? 0 : 1;
        const across = side ? (alongZ ? s.x1 : s.z1) - 0.6 : (alongZ ? s.x0 : s.z0) + 0.6;
        const [x, z] = alongZ ? [across, along] : [along, across];
        if (!onSidewalk(x, z)) continue;
        const k = rng.weighted([['trashbag', 5], ['cardbox', 3], ['pcrate', 2], ['crate', 1], ['trashcan2', 1], ['wheelie', 3], ['barrel2', 1], ['tyre', 1], ['utilbox', 1], ['nothing', 3]]);
        if (k !== 'nothing') this.clutter(k, x, z, rng);
      }
      // poles along one side
      for (let t = 10; t < len - 8; t += 24) {
        const along = (alongZ ? s.z0 : s.x0) + t;
        if (!alongZ && Math.abs(along) < 16) continue;
        const across = (alongZ ? s.x0 : s.z0) + s.walk - 0.5;
        const [x, z] = alongZ ? [across, along] : [along, across];
        const kind = rng.pick(['pole1', 'pole2', 'pole3']), yaw = alongZ ? 0 : Math.PI / 2;
        inst.place(kind, x, 0.15, z, yaw, 1.7);
        this.obb(x, z, 0, 0.35, 10, 0.35);
        // side -1: the facade behind the pole is towards the street's low edge
        this.ctx.spots.streetPoles.push({ kind, yaw, scale: 1.7, pos: new THREE.Vector3(x, 0.15, z), street: si, alongZ, side: -1 });
      }
    }
  }

  alley() {
    const rng = this.rng.fork(4);
    const inst = this.ctx.instancer;
    const A = STREETS.find((s) => s.kind === 'alley');
    // hero van (sunset alley)
    this.vehicle('van', 33, 21.3, Math.PI + 0.08, new THREE.Color(0.55, 0.08, 0.05));
    this.vehicle('sedan', 61, 17.6, 0.05, new THREE.Color(0.3, 0.42, 0.5));
    // dumpsters
    for (const [x, z, yaw] of [[22, 17.3, 0], [45, 22.0, Math.PI], [52, 17.2, 0.05], [70, 22.0, Math.PI - 0.1]]) this.dumpster(x, z, yaw, rng, 0);
    for (let x = A.x0 + 3; x < A.x1 - 2; x += rng.range(1.5, 4)) {
      const z = rng.chance(0.5) ? A.z0 + rng.range(0.4, 0.9) : A.z1 - rng.range(0.4, 0.9);
      if (Math.abs(x - 33) < 3.5 && z > 19.5) continue;
      const k = rng.weighted([['trashbag', 6], ['cardbox', 4], ['trashcan', 2], ['trashcan2', 2], ['wheelie', 3], ['barrel', 1], ['barrel2', 1], ['crate', 1], ['pcrate', 2], ['tyre', 1], ['rim', 1]]);
      this.clutter(k, x, z, rng, 0);
    }
    // wall lamps, security lights, ducts
    for (let x = A.x0 + 6; x < A.x1 - 3; x += rng.range(8, 13)) {
      const north = rng.chance(0.5);
      const z = north ? A.z0 : A.z1;
      inst.place('wallLamp', x, rng.range(3.4, 4.2), z, north ? 0 : Math.PI, 1.1);
      if (rng.chance(0.5)) inst.place('secLight', x + rng.range(2, 4), rng.range(2.8, 3.5), north ? A.z1 : A.z0, north ? Math.PI : 0, 1);
      if (rng.chance(0.6)) {
        const m = new THREE.Matrix4().compose(new THREE.Vector3(x + rng.range(-3, 3), rng.range(2.5, 6), north ? A.z1 - 0.25 : A.z0 + 0.25), new THREE.Quaternion().setFromAxisAngle(UP, north ? Math.PI : 0), new THREE.Vector3(1.4, 1.4, 1.4));
        inst.add('duct', m);
      }
    }
    // a couple of rats
    this.ctx.ratSpots = [new THREE.Vector3(40, 0, 16.4), new THREE.Vector3(57, 0, 22.6), new THREE.Vector3(26, 0, 22.5)];
  }

  fireEscapes() {
    const inst = this.ctx.instancer;
    const P = inst.get('feP'), R = inst.get('feR'), S = inst.get('feS'), L = inst.get('feL');
    if (!P) return;
    for (const { f, u, b } of this.ctx.fireEscapes) {
      const rot = Math.atan2(f.n.x, f.n.z);
      const q = new THREE.Quaternion().setFromAxisAngle(UP, rot);
      const sx = 3.6 / P.size.x;
      for (let fl = 1; fl < b.floors; fl++) {
        const y = b.S.groundH + (fl - 1) * b.S.fh;
        const p = f.at(u, y - P.size.y + 0.1, 0.02);
        inst.add('feP', new THREE.Matrix4().compose(p, q, new THREE.Vector3(sx, 1, 1)));
        if (R) inst.add('feR', new THREE.Matrix4().compose(f.at(u, y + 0.05, 0.02), q, new THREE.Vector3(3.6 / R.size.x, 1.05 / R.size.y, 1)));
        if (S && fl > 1) {
          const sy = b.S.fh / S.size.y;
          const ps = f.at(u - 0.4, y - b.S.fh + 0.1, 0.04);
          inst.add('feS', new THREE.Matrix4().compose(ps, q, new THREE.Vector3(1, sy, 0.95)));
        }
      }
      if (L) inst.add('feL', new THREE.Matrix4().compose(f.at(u + 1.4, b.S.groundH - L.size.y * 0.55, 0.9), q, new THREE.Vector3(1, 0.55, 1)));
    }
  }

  signs() {
    const atlas = createSignAtlas();
    this.ctx.signAtlas = atlas;
    this.ctx.generatedTextures.signs = atlas.texture;
    const M = this.ctx.materials;
    const faceMat = new THREE.MeshStandardMaterial({ map: atlas.texture, roughness: 0.6, metalness: 0.1 });
    faceMat.userData.def = { kind: 'signs' };
    M.register(faceMat, [M.weatherPatch({ moss: 0.15, grime: 0.6 })]);
    const backMat = M.pbr('rusty_metal_02', { vertexColors: true, weather: { moss: 0.3, grime: 0.6 } });
    const face = new MeshBuilder(), back = new MeshBuilder();
    const rng = this.rng.fork(5);
    const all = [...this.ctx.signs];
    for (const s of all) {
      const { f } = s;
      if (!s.vertical) {
        const r = rng.pick(atlas.rects.h);
        const w = s.w, h = s.h;
        const a = f.at(s.u - w / 2, s.v - h / 2, s.out + 0.01), b = f.at(s.u + w / 2, s.v - h / 2, s.out + 0.01), c = f.at(s.u + w / 2, s.v + h / 2, s.out + 0.01), d = f.at(s.u - w / 2, s.v + h / 2, s.out + 0.01);
        face.quad(a, b, c, d, f.n, [r[0], r[1], r[0] + r[2], r[1], r[0] + r[2], r[1] + r[3], r[0], r[1] + r[3]]);
        back.box(f.matrix(s.u, s.v, s.out / 2), w + 0.06, h + 0.06, s.out, new THREE.Color(0.6, 0.6, 0.6), { faces: 'px nx py ny pz' });
      } else {
        // projecting sign perpendicular to facade, readable from both directions along the street
        const r = rng.pick(atlas.rects.v);
        const w = s.w, h = s.h;
        const base = f.at(s.u, s.v, 0);
        const n = f.n, t = f.t;
        for (const side of [1, -1]) {
          const nn = t.clone().multiplyScalar(side);
          const off = nn.clone().multiplyScalar(0.08);
          const P = (k, y) => base.clone().addScaledVector(n, 0.25 + k * w).addScaledVector(UP, y).add(off);
          const uv = side > 0 ? [r[0], r[1], r[0] + r[2], r[1], r[0] + r[2], r[1] + r[3], r[0], r[1] + r[3]] : [r[0] + r[2], r[1], r[0], r[1], r[0], r[1] + r[3], r[0] + r[2], r[1] + r[3]];
          face.quadAuto(P(0, 0), P(1, 0), P(1, h), P(0, h), nn, uv);
        }
        const m = new THREE.Matrix4().makeBasis(t, UP, n).setPosition(base.clone().addScaledVector(n, 0.25 + w / 2).addScaledVector(UP, h / 2));
        back.box(m, 0.14, h + 0.08, w + 0.08, new THREE.Color(0.5, 0.5, 0.5), { faces: 'py ny pz nz' });
        // bracket
        const mb2 = new THREE.Matrix4().makeBasis(t, UP, n).setPosition(base.clone().addScaledVector(n, 0.15).addScaledVector(UP, h * 0.85));
        back.box(mb2, 0.06, 0.06, 0.3, new THREE.Color(0.4, 0.4, 0.4));
      }
    }
    // rooftop billboards
    for (const bb of this.ctx.billboards) {
      const r = rng.pick(atlas.rects.h);
      const w = Math.min(14, Math.max(6, bb.w)), h = w / 4;
      const q = new THREE.Quaternion().setFromAxisAngle(UP, bb.yaw);
      const t = new THREE.Vector3(1, 0, 0).applyQuaternion(q), n = new THREE.Vector3(0, 0, 1).applyQuaternion(q);
      const c = new THREE.Vector3(bb.x, bb.y + 2.2 + h / 2, bb.z);
      const P = (du, dv) => c.clone().addScaledVector(t, du).addScaledVector(UP, dv).addScaledVector(n, 0.12);
      face.quad(P(-w / 2, -h / 2), P(w / 2, -h / 2), P(w / 2, h / 2), P(-w / 2, h / 2), n, [r[0], r[1], r[0] + r[2], r[1], r[0] + r[2], r[1] + r[3], r[0], r[1] + r[3]]);
      const m = new THREE.Matrix4().makeBasis(t, UP, n).setPosition(c);
      back.box(m, w + 0.3, h + 0.3, 0.2, new THREE.Color(0.55, 0.55, 0.55), { faces: 'px nx py ny nz' });
      for (const du of [-w / 3, 0, w / 3]) {
        const mm = new THREE.Matrix4().makeBasis(t, UP, n).setPosition(c.clone().addScaledVector(t, du).addScaledVector(UP, -h / 2 - 1.1).addScaledVector(n, -0.6));
        back.box(mm, 0.18, 2.4, 0.18, new THREE.Color(0.45, 0.45, 0.45));
      }
    }
    for (const [mb, mat] of [[face, faceMat], [back, backMat]]) {
      if (mb.empty) continue;
      const mesh = new THREE.Mesh(mb.build(), mat);
      mesh.castShadow = true; mesh.receiveShadow = true;
      this.ctx.group.add(mesh);
    }
  }

  wires() {
    const M = this.ctx.materials;
    const mat = M.plain({ color: 0x0d0d0d, roughness: 0.55, weather: false });
    const mb = new MeshBuilder();
    const rng = this.rng.fork(6);
    // building walls to fix cables to: tall collider boxes only (not clutter)
    const walls = this.ctx.colliders.filter((b) => b.max.y - b.min.y > 3 && b.max.y > 5);
    const ray = new THREE.Ray(), hit = new THREE.Vector3();
    const wallHit = (o, dir, maxDist) => {
      ray.set(o, dir);
      let best = null, bd = maxDist;
      for (const w of walls) {
        if (ray.intersectBox(w, hit)) {
          const d = hit.distanceTo(o);
          if (d > 0.05 && d < bd) { bd = d; best = hit.clone(); }
        }
      }
      return best;
    };
    // a cable fixed to a wall ends in a small bracket
    const bracket = (p, dir) => mb.box(new THREE.Matrix4().makeTranslation(p.x - dir.x * 0.04, p.y, p.z - dir.z * 0.04), 0.07, 0.07, 0.07, null);
    const cable = (pa, pb, sag, r = 0.016) => addTube(mb, catenaryPoints(pa, pb, sag, 14), r, null, 4);
    // join two poles: each group's insulators paired across the line, so conductors never cross
    const joinPoles = (a, b) => {
      const perp = new THREE.Vector3().subVectors(b.pos, a.pos).setY(0).normalize().cross(UP);
      const span = a.pos.distanceTo(b.pos);
      const order = (p, list) => list.sort((u, v) => u.clone().sub(p.pos).dot(perp) - v.clone().sub(p.pos).dot(perp));
      for (const [group, sagK, r] of [['top', 0.028, 0.016], ['low', 0.034, 0.014], ['clamp', 0.05, 0.03]]) {
        const la = order(a, poleAnchors(a, group)), lb = order(b, poleAnchors(b, group));
        for (let i = 0; i < Math.min(la.length, lb.length); i++) cable(la[i], lb[i], span * sagK * rng.range(0.85, 1.2), r);
      }
    };
    // service drop from a pole's lower arm to the facade on its side (skipped when no wall is in reach)
    const drop = (p, side, alongDir) => {
      const lows = poleAnchors(p, 'low');
      const from = lows[rng.chance(0.5) ? 0 : 1];
      const dir = side.clone().normalize();
      const o = from.clone().add(alongDir.clone().multiplyScalar(rng.range(-6, 6)));
      o.y = rng.range(5.5, 8.5);
      const w = wallHit(o.clone().sub(dir.clone().multiplyScalar(2)), dir, 14);
      if (!w) return;
      cable(from, w, 0.5, 0.012);
      bracket(w, dir);
    };
    // pole chains along the canal
    for (const list of [this.polesS, this.polesN]) {
      if (!list) continue;
      const sorted = [...list].sort((a, b) => a.pos.x - b.pos.x);
      for (let i = 0; i < sorted.length - 1; i++) {
        const a = sorted[i], b = sorted[i + 1];
        if (b.pos.x - a.pos.x > 60) continue;
        joinPoles(a, b);
      }
      for (const p of sorted) if (rng.chance(0.6)) drop(p, new THREE.Vector3(0, 0, p.side), new THREE.Vector3(1, 0, 0));
    }
    // poles in narrow streets: chain the poles of each street, with drops to the facades behind them
    const sp = this.ctx.spots.streetPoles;
    for (let i = 0; i < sp.length - 1; i++) {
      const a = sp[i], b = sp[i + 1];
      if (a.street !== b.street || a.pos.distanceTo(b.pos) > 30) continue;
      joinPoles(a, b);
    }
    for (const p of sp) {
      if (!rng.chance(0.5)) continue;
      const across = p.alongZ ? new THREE.Vector3(p.side, 0, 0) : new THREE.Vector3(0, 0, p.side);
      drop(p, across, p.alongZ ? new THREE.Vector3(0, 0, 1) : new THREE.Vector3(1, 0, 0));
    }
    // cables strung across narrow streets and the alley, fixed to the facades on both sides
    for (const s of STREETS.filter((s) => s.kind !== 'avenue')) {
      const alongZ = s.axis === 'z';
      const len = alongZ ? s.z1 - s.z0 : s.x1 - s.x0;
      const mid = alongZ ? (s.x0 + s.x1) / 2 : (s.z0 + s.z1) / 2, half = (alongZ ? s.x1 - s.x0 : s.z1 - s.z0) / 2;
      const across = alongZ ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 0, 1);
      const n = Math.floor(len / (s.kind === 'alley' ? 2.6 : 4.5));
      for (let i = 0; i < n; i++) {
        const along = (alongZ ? s.z0 : s.x0) + rng.range(2, len - 2);
        if (!alongZ && Math.abs(along) < 16) continue;
        const ya = rng.range(4.2, s.kind === 'alley' ? 11 : 14), yb = ya + rng.range(-2, 2);
        const t2 = along + rng.range(-5, 5);
        const at = (t, y) => (alongZ ? new THREE.Vector3(mid, y, t) : new THREE.Vector3(t, y, mid));
        const wa = wallHit(at(along, ya), across.clone().negate(), half + 2);
        const wb = wallHit(at(t2, yb), across, half + 2);
        if (!wa || !wb) continue;
        const bundle = rng.chance(0.3) ? 3 : 1, r = rng.range(0.01, 0.022), sag = rng.range(0.3, 1.4);
        for (let k = 0; k < bundle; k++) {
          const off = new THREE.Vector3(0, k * 0.09, 0);
          cable(wa.clone().add(off), wb.clone().add(off), sag, r);
        }
        bracket(wa, across.clone().negate());
        bracket(wb, across);
      }
    }
    const mesh = new THREE.Mesh(mb.build(), mat);
    mesh.castShadow = true;
    mesh.receiveShadow = false;
    this.ctx.group.add(mesh);
  }
}

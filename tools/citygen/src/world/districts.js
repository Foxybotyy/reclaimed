import * as THREE from 'three';
import { MeshBuilder } from '../util/geo.js';
import { RNG } from '../util/rng.js';
import { PARK, HARBOUR, INDUSTRIAL, SUBWAY, CANAL, inPond } from './layout.js';

// The expansion around the old city: an overgrown park with a pond, playground and collapsed glasshouse (west),
// a flooded harbour with a container quay, cranes and sunken boats (east), an industrial zone with factory halls,
// warehouses, a chimney, a water tower and a rail yard (south), and a subway line under the avenue with two
// stations whose stairs come up on the sidewalks.

const UP = new THREE.Vector3(0, 1, 0);
const T = (x, y, z) => new THREE.Matrix4().makeTranslation(x, y, z);
const RY = (x, y, z, yaw) => new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromAxisAngle(UP, yaw), new THREE.Vector3(1, 1, 1));
const EUL = (x, y, z, rx, ry, rz) => new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz, 'YXZ')), new THREE.Vector3(1, 1, 1));
const col = (r, g, b) => new THREE.Color(r, g, b);

export class Districts {
  constructor(ctx) {
    this.ctx = ctx;
    this.rng = new RNG(5150);
    this.b = new Map();
    const M = ctx.materials;
    const city = ctx.cityMats;
    this.mats = {
      concrete: M.pbr('concrete_wall_008', { vertexColors: true, antiTile: true, weather: { moss: 0.7, grime: 1.0, mossHeight: 1.2 } }),
      precast: M.pbr('precast_concrete_wall', { vertexColors: true, weather: { moss: 0.6, grime: 0.9 } }),
      quay: M.pbr('dirty_concrete', { vertexColors: true, antiTile: true, weather: { moss: 0.8, grime: 0.8, groundY: -4.6, wetLevel: -3.8, mossHeight: 1.5 } }),
      corrugated: M.pbr('rusty_corrugated_iron', { vertexColors: true, side: THREE.DoubleSide, weather: { moss: 0.4, grime: 0.6 } }),
      steel: M.pbr('green_metal_rust', { vertexColors: true, weather: { moss: 0.2, grime: 0.7 } }),
      rust: M.pbr('rust_coarse_01', { vertexColors: true, weather: { moss: 0.3, grime: 0.6 } }),
      paint: M.pbr('rusty_metal_02', { vertexColors: true, weather: { moss: 0.3, grime: 0.8 } }),
      brick: M.pbr('red_brick_03', { vertexColors: true, weather: { moss: 0.6, grime: 1.0, mossHeight: 1.4 } }),
      wood: M.pbr('weathered_planks', { vertexColors: true, weather: { moss: 0.5, grime: 0.6 } }),
      gravel: M.pbr('rubble', { vertexColors: true, weather: false }),
      asphalt: M.pbr('asphalt_02', { vertexColors: true, weather: { moss: 0.6, grime: 0.6 } }),
      path: M.pbr('concrete_pavement', { vertexColors: true, weather: { moss: 1.0, grime: 0.5, mossHeight: 0.3 } }),
      tiles: M.pbr('concrete_tile_facade', { vertexColors: true, weather: { moss: 0.2, grime: 1.0 } }),
      mud: ctx.outerGroundMat,
      water: ctx.water.material,
      shards: city.shards,
      lily: ctx.lilyMat,
    };
  }

  mb(key) {
    if (!this.b.has(key)) this.b.set(key, new MeshBuilder());
    return this.b.get(key);
  }

  box(x0, y0, z0, x1, y1, z1) {
    this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(Math.min(x0, x1), Math.min(y0, y1), Math.min(z0, z1)), new THREE.Vector3(Math.max(x0, x1), Math.max(y0, y1), Math.max(z0, z1))));
  }

  obb(m, sx, sy, sz) { this.ctx.obbs.push({ m: m.clone(), size: new THREE.Vector3(sx, sy, sz) }); }

  /** solid box: geometry + collider */
  solid(key, x0, y0, z0, x1, y1, z1, c, faces) {
    this.mb(key).box(T((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), x1 - x0, y1 - y0, z1 - z0, c, faces ? { faces } : {});
    this.box(x0, y0, z0, x1, y1, z1);
  }

  loot(x, y, z, kind) { this.ctx.spots.loot.push({ p: [x, y, z], kind }); }

  build() {
    this.park();
    this.harbour();
    this.industrial();
    this.subway();
    for (const [key, mb] of this.b) {
      if (mb.empty) continue;
      const mesh = new THREE.Mesh(mb.build(), this.mats[key]);
      mesh.castShadow = !['water', 'lily', 'mud'].includes(key);
      mesh.receiveShadow = true;
      mesh.matrixAutoUpdate = false;
      this.ctx.group.add(mesh);
    }
  }

  // ======================================================================================== park
  park() {
    const rng = this.rng.fork(1);
    const P = PARK, inst = this.ctx.instancer;
    const pond = P.pond;
    // footpaths: a loop round the pond and paths in from the park road
    const paths = [];
    const loop = 40;
    for (let i = 0; i < loop; i++) {
      const a0 = (i / loop) * Math.PI * 2, a1 = ((i + 1) / loop) * Math.PI * 2;
      paths.push([pond.cx + Math.cos(a0) * (pond.rx + 9), pond.cz + Math.sin(a0) * (pond.rz + 9), pond.cx + Math.cos(a1) * (pond.rx + 9), pond.cz + Math.sin(a1) * (pond.rz + 9)]);
    }
    for (const [ex, ez, tx, tz] of [[-304, 20, pond.cx + pond.rx + 9, pond.cz - 6], [-304, 160, pond.cx + 22, pond.cz + pond.rz + 6], [-304, 245, P.glasshouse.x + 16, P.glasshouse.z], [P.playground.x - 10, P.playground.z, pond.cx, pond.cz - pond.rz - 9], [P.glasshouse.x, P.glasshouse.z - 9, pond.cx - 10, pond.cz + pond.rz + 8]]) {
      paths.push([ex, ez, tx, tz]);
    }
    this.pathLines = paths;
    const pm = this.mb('path');
    for (const [x0, z0, x1, z1] of paths) {
      const d = new THREE.Vector3(x1 - x0, 0, z1 - z0), L = d.length();
      d.normalize();
      const n = new THREE.Vector3(-d.z, 0, d.x).multiplyScalar(1.3);
      const y = 0.02;
      pm.quad(new THREE.Vector3(x0 - n.x, y, z0 - n.z), new THREE.Vector3(x0 + n.x, y, z0 + n.z), new THREE.Vector3(x1 + n.x, y, z1 + n.z), new THREE.Vector3(x1 - n.x, y, z1 - n.z), UP,
        [0, x0 * 0.5, 2.6, x0 * 0.5, 2.6, x0 * 0.5 + L, 0, x0 * 0.5 + L], col(0.9, 0.9, 0.88).multiplyScalar(rng.range(0.8, 1)));
    }
    const nearPath = (x, z, r) => paths.some(([x0, z0, x1, z1]) => {
      const dx = x1 - x0, dz = z1 - z0, L2 = dx * dx + dz * dz;
      const t = Math.max(0, Math.min(1, ((x - x0) * dx + (z - z0) * dz) / L2));
      return Math.hypot(x - (x0 + t * dx), z - (z0 + t * dz)) < r;
    });

    // pond: a muddy bowl with water, reeds and lily pads
    const bank = this.mb('mud');
    const hx0 = pond.cx - pond.rx - 8, hx1 = pond.cx + pond.rx + 8, hz0 = pond.cz - pond.rz - 8, hz1 = pond.cz + pond.rz + 8;
    const H = (x, z) => {
      const r = Math.hypot((x - pond.cx) / pond.rx, (z - pond.cz) / pond.rz);
      return -0.05 - 1.8 * THREE.MathUtils.smoothstep(1.2 - r, 0, 0.65);
    };
    const step = 1;
    for (let x = hx0; x < hx1; x += step) for (let z = hz0; z < hz1; z += step) {
      const a = new THREE.Vector3(x, H(x, z + step), z + step), b = new THREE.Vector3(x + step, H(x + step, z + step), z + step);
      const c = new THREE.Vector3(x + step, H(x + step, z), z), d = new THREE.Vector3(x, H(x, z), z);
      const n = new THREE.Vector3().crossVectors(c.clone().sub(a), d.clone().sub(b)).normalize();
      if (n.y < 0) n.negate();
      bank.quad(a, b, c, d, n, [x, z + step, x + step, z + step, x + step, z, x, z]);
    }
    for (let x = hx0; x < hx1; x += 2) for (let z = hz0; z < hz1; z += 2) this.box(x, H(x + 1, z + 1) - 1, z, x + 2, H(x + 1, z + 1), z + 2);
    const wy = -0.6;
    const wm = this.mb('water');
    const seg = 48;
    for (let i = 0; i < seg; i++) {
      const a0 = (i / seg) * Math.PI * 2, a1 = ((i + 1) / seg) * Math.PI * 2;
      const k = 1.06;
      const c = new THREE.Vector3(pond.cx, wy, pond.cz);
      wm.quad(c, c, new THREE.Vector3(pond.cx + Math.cos(a0) * pond.rx * k, wy, pond.cz + Math.sin(a0) * pond.rz * k), new THREE.Vector3(pond.cx + Math.cos(a1) * pond.rx * k, wy, pond.cz + Math.sin(a1) * pond.rz * k), UP, [0, 0, 0, 0, 0, 0, 0, 0]);
    }
    // the water quads above wind the wrong way round for some segments; keep both sides by adding the reverse
    for (let i = 0; i < seg; i++) {
      const a0 = (i / seg) * Math.PI * 2, a1 = ((i + 1) / seg) * Math.PI * 2;
      const k = 1.06;
      const c = new THREE.Vector3(pond.cx, wy, pond.cz);
      wm.quad(c, c, new THREE.Vector3(pond.cx + Math.cos(a1) * pond.rx * k, wy, pond.cz + Math.sin(a1) * pond.rz * k), new THREE.Vector3(pond.cx + Math.cos(a0) * pond.rx * k, wy, pond.cz + Math.sin(a0) * pond.rz * k), UP, [0, 0, 0, 0, 0, 0, 0, 0]);
    }
    this.lilies(rng, (x, z) => inPond(x, z) && !inPond(x, z, -6), pond.cx, pond.cz, pond.rx, pond.rz, wy, 260);
    const reeds = ['grassTallA', 'grassTallB', 'weedA', 'weedB'].filter((n) => inst.has(n));
    for (let i = 0; i < 700; i++) {
      const a = rng.next() * Math.PI * 2, r = rng.range(0.82, 1.08);
      const x = pond.cx + Math.cos(a) * pond.rx * r, z = pond.cz + Math.sin(a) * pond.rz * r;
      const y = H(x, z), name = rng.pick(reeds), t = inst.get(name);
      const h = Math.max(0.9, wy - y + rng.range(0.6, 1.5));
      inst.add(name, EUL(x, y, z, rng.range(-0.08, 0.08), rng.next() * 6.28, rng.range(-0.08, 0.08)).multiply(new THREE.Matrix4().makeScale(h / t.size.y, h / t.size.y, h / t.size.y)));
    }

    // trees: a young forest that took the lawns, thinner along the paths
    this.ctx.spots.parkTrees ??= [];
    for (let i = 0; i < 900 && this.ctx.spots.parkTrees.length < 330; i++) {
      const x = rng.range(P.x0 + 3, P.x1 - 4), z = rng.range(P.z0 + 3, P.z1 - 3);
      if (inPond(x, z, 6) || nearPath(x, z, 3.5)) continue;
      if (Math.hypot(x - P.playground.x, z - P.playground.z) < 16) continue;
      if (Math.abs(x - P.glasshouse.x) < 18 && Math.abs(z - P.glasshouse.z) < 10) continue;
      if (this.ctx.spots.parkTrees.some((t) => Math.hypot(t.x - x, t.z - z) < 6.5)) continue;
      this.ctx.spots.parkTrees.push({ x, z, s: rng.range(7, 14) });
    }
    // trees grew up through the glasshouse roof
    for (const [dx, dz] of [[-8, 1], [4, -2], [10, 2]]) this.ctx.spots.parkTrees.push({ x: P.glasshouse.x + dx, z: P.glasshouse.z + dz, s: rng.range(9, 13) });

    // benches and lamps along the paths
    for (const [x0, z0, x1, z1] of paths) {
      const L = Math.hypot(x1 - x0, z1 - z0);
      const yaw = Math.atan2(x1 - x0, z1 - z0);
      const nx = Math.cos(yaw), nz = -Math.sin(yaw);
      for (let t = 6; t < L; t += rng.range(22, 40)) {
        const f = t / L, side = rng.chance(0.5) ? 1 : -1;
        const x = x0 + (x1 - x0) * f + nx * 2.1 * side, z = z0 + (z1 - z0) * f + nz * 2.1 * side;
        if (rng.chance(0.6)) this.bench(x, z, yaw + (side > 0 ? -Math.PI / 2 : Math.PI / 2), rng);
        else if (inst.has('lamp')) inst.place('lamp', x, 0, z, yaw + (side > 0 ? -Math.PI / 2 : Math.PI / 2), 1.3);
      }
    }
    this.playground(P.playground.x, P.playground.z, rng);
    this.glasshouse(P.glasshouse.x, P.glasshouse.z, rng);
    // rusty chain-link fence along the park road with gaps for the paths
    if (inst.has('fence')) {
      const t = inst.get('fence'), seg = t.size.x;
      for (let z = P.z0; z < P.z1 - seg; z += seg) {
        if ([20, 160, 245].some((g) => Math.abs(z + seg / 2 - g) < 4)) continue;
        const lean = rng.chance(0.15) ? rng.range(-0.25, 0.25) : 0;
        inst.add('fence', EUL(P.x1 - 0.6, 0, z + seg / 2, lean, Math.PI / 2, 0));
        this.box(P.x1 - 0.8, 0, z, P.x1 - 0.4, 2.0, z + seg);
      }
    }
  }

  bench(x, z, yaw, rng) {
    const m = RY(x, 0, z, yaw);
    const wood = this.mb('wood'), steel = this.mb('steel');
    const c = col(0.8, 0.72, 0.6).multiplyScalar(rng.range(0.7, 1));
    for (let i = 0; i < 4; i++) wood.box(m.clone().multiply(T(0, 0.45, -0.18 + i * 0.13)), 1.8, 0.04, 0.1, c);
    for (let i = 0; i < 3; i++) wood.box(m.clone().multiply(T(0, 0.6 + i * 0.13, -0.3).multiply(new THREE.Matrix4().makeRotationX(-0.25))), 1.8, 0.1, 0.035, c);
    for (const sx of [-0.75, 0.75]) {
      steel.box(m.clone().multiply(T(sx, 0.22, 0.12)), 0.06, 0.44, 0.06, col(0.3, 0.32, 0.3));
      steel.box(m.clone().multiply(T(sx, 0.45, -0.32)), 0.06, 0.9, 0.06, col(0.3, 0.32, 0.3));
    }
    this.obb(m.clone().multiply(T(0, 0.45, -0.08)), 1.8, 0.9, 0.55);
  }

  playground(cx, cz, rng) {
    const steel = this.mb('paint'), wood = this.mb('wood');
    const faded = [col(0.7, 0.25, 0.2), col(0.8, 0.65, 0.2), col(0.25, 0.4, 0.65), col(0.3, 0.55, 0.3)];
    // sand pit
    this.mb('gravel').quad(new THREE.Vector3(cx - 14, 0.03, cz + 12), new THREE.Vector3(cx + 14, 0.03, cz + 12), new THREE.Vector3(cx + 14, 0.03, cz - 12), new THREE.Vector3(cx - 14, 0.03, cz - 12), UP,
      [0, 6, 7, 6, 7, 0, 0, 0], col(1, 0.9, 0.75));
    // slide: tower with platform, ladder, chute
    const sx = cx - 6, sz = cz - 4, ph = 1.8;
    for (const [dx, dz] of [[-0.8, -0.8], [0.8, -0.8], [-0.8, 0.8], [0.8, 0.8]]) steel.box(T(sx + dx, (ph + 1.1) / 2, sz + dz), 0.1, ph + 1.1, 0.1, faded[0]);
    wood.box(T(sx, ph, sz), 1.7, 0.08, 1.7, col(0.8, 0.7, 0.55));
    this.box(sx - 0.85, ph - 0.1, sz - 0.85, sx + 0.85, ph + 0.05, sz + 0.85);
    for (let i = 0; i < 6; i++) steel.box(T(sx, 0.3 + i * 0.3, sz - 1.25 + i * 0.07), 0.6, 0.04, 0.04, faded[1]);
    steel.box(EUL(sx, ph / 2, sz - 1.1, -0.2, 0, 0), 0.05, ph + 0.4, 0.05, faded[1]);
    const chute = EUL(sx, ph / 2 + 0.05, sz + 2.2, 0.62, 0, 0);
    steel.box(chute, 0.6, 0.04, 3.6, faded[2]);
    this.obb(chute, 0.6, 0.15, 3.6);
    // swings: A-frame, one seat hanging by a single chain
    const wx = cx + 5, wz = cz - 5;
    for (const ex of [-2, 2]) for (const s of [-1, 1]) steel.box(EUL(wx + ex, 1.2, wz + s * 0.6, s * 0.45, 0, 0), 0.08, 2.6, 0.08, faded[3]);
    steel.box(T(wx, 2.35, wz), 4.2, 0.1, 0.1, faded[3]);
    for (const [ox, broken] of [[-0.9, false], [0.9, true]]) {
      const len = broken ? 1.5 : 1.8;
      steel.box(T(wx + ox - 0.2, 2.35 - len / 2, wz), 0.02, len, 0.02, col(0.4, 0.35, 0.3));
      if (!broken) steel.box(T(wx + ox + 0.2, 2.35 - len / 2, wz), 0.02, len, 0.02, col(0.4, 0.35, 0.3));
      wood.box(broken ? EUL(wx + ox, 2.35 - len - 0.1, wz, 0, 0, 1.2) : T(wx + ox, 2.35 - len - 0.02, wz), 0.45, 0.04, 0.18, col(0.5, 0.2, 0.15));
    }
    this.box(wx - 2.2, 0, wz - 0.9, wx - 1.9, 2.4, wz + 0.9);
    this.box(wx + 1.9, 0, wz - 0.9, wx + 2.2, 2.4, wz + 0.9);
    // climbing frame (monkey bars)
    const mx = cx + 2, mz = cz + 6;
    for (let i = 0; i <= 4; i++) for (let j = 0; j <= 2; j++) steel.box(T(mx - 2 + i, 1.0, mz - 1 + j), 0.05, 2.0, 0.05, faded[i % 4]);
    for (let j = 0; j <= 2; j++) steel.box(T(mx, 2.0, mz - 1 + j), 4.1, 0.05, 0.05, faded[2]);
    for (let i = 0; i <= 4; i++) steel.box(T(mx - 2 + i, 2.0, mz), 0.05, 0.05, 2.1, faded[1]);
    this.box(mx - 2.05, 0, mz - 1.05, mx + 2.05, 2.05, mz + 1.05);
    // seesaw, tipped down on one end
    const tx = cx - 6, tz = cz + 6;
    steel.box(T(tx, 0.3, tz), 0.2, 0.6, 0.3, faded[0]);
    wood.box(EUL(tx, 0.45, tz, 0, 0.3, 0.17), 3.4, 0.06, 0.3, col(0.7, 0.6, 0.45));
    // grass and weeds taking the sand
    const inst = this.ctx.instancer;
    for (let i = 0; i < 60; i++) {
      const name = rng.pick(['grassTallA', 'grass2d', 'weedA', 'dandA', 'celA'].filter((n) => inst.has(n)));
      inst.place(name, cx + rng.range(-13, 13), 0.03, cz + rng.range(-11, 11), rng.next() * 6.28, rng.range(1.0, 2.0));
    }
  }

  /** Victorian glasshouse: arched iron ribs on a brick plinth, most panes smashed, part of the roof fallen in. */
  glasshouse(cx, cz, rng) {
    const L = 30, W = 13, Hw = 3.2, R = W / 2, plinth = 0.8;
    const x0 = cx - L / 2, x1 = cx + L / 2, z0 = cz - W / 2, z1 = cz + W / 2;
    const brick = this.mb('brick'), steel = this.mb('steel'), glass = this.mb('shards');
    // brick plinth with door gaps in both gable ends
    this.solid('brick', x0, 0, z0, x1, plinth, z0 + 0.35, col(1, 1, 1));
    this.solid('brick', x0, 0, z1 - 0.35, x1, plinth, z1, col(1, 1, 1));
    for (const ex of [x0, x1 - 0.35]) {
      this.solid('brick', ex, 0, z0, ex + 0.35, plinth, cz - 1.2, col(1, 1, 1));
      this.solid('brick', ex, 0, cz + 1.2, ex + 0.35, plinth, z1, col(1, 1, 1));
    }
    const ribs = 11;
    const pane = (a, b, c, d, n) => {
      if (rng.chance(0.55)) return; // gone
      const cell = rng.int(0, 15), cu = (cell % 4) / 4, cv = Math.floor(cell / 4) / 4;
      glass.quad(a, b, c, d, n, [cu, cv + 0.25, cu + 0.25, cv + 0.25, cu + 0.25, cv, cu, cv]);
    };
    const prof = (t) => { // wall up to Hw, then a half circle roof
      if (t < 0.25) return [z0, plinth + (Hw - plinth) * (t / 0.25)];
      if (t > 0.75) return [z1, plinth + (Hw - plinth) * ((1 - t) / 0.25)];
      const a = Math.PI * (1 - (t - 0.25) / 0.5);
      return [cz + Math.cos(a) * R, Hw + Math.sin(a) * R * 0.8];
    };
    const N = 16;
    for (let r = 0; r <= ribs; r++) {
      const x = x0 + (L * r) / ribs;
      const fallen = r >= 6 && r <= 8;
      for (let i = 0; i < N; i++) {
        const [za, ya] = prof(i / N), [zb, yb] = prof((i + 1) / N);
        if (fallen && i > 3 && i < N - 4) continue;
        const mid = new THREE.Vector3(x, (ya + yb) / 2, (za + zb) / 2), len = Math.hypot(zb - za, yb - ya);
        const m = new THREE.Matrix4().lookAt(new THREE.Vector3(x, ya, za), new THREE.Vector3(x, yb, zb), new THREE.Vector3(1, 0, 0));
        m.setPosition(mid);
        steel.box(m, 0.08, 0.08, len, col(0.28, 0.36, 0.32));
      }
      if (r < ribs) for (let i = 0; i < N; i++) {
        if (fallen && i > 2 && i < N - 3) continue;
        const [za, ya] = prof(i / N), [zb, yb] = prof((i + 1) / N);
        const xa = x + 0.05, xb = x + L / ribs - 0.05;
        const n = new THREE.Vector3(0, zb - za, -(yb - ya)).normalize();
        pane(new THREE.Vector3(xa, ya, za), new THREE.Vector3(xb, ya, za), new THREE.Vector3(xb, yb, zb), new THREE.Vector3(xa, yb, zb), n);
      }
    }
    // ridge purlins
    for (const t of [0.25, 0.4, 0.5, 0.6, 0.75]) {
      const [z, y] = prof(t);
      steel.box(T(cx - L / 4 - 2, y, z), L / 2 - 4, 0.07, 0.07, col(0.28, 0.36, 0.32));
      steel.box(T(cx + L / 3 + 0.5, y, z), L / 3 - 1, 0.07, 0.07, col(0.28, 0.36, 0.32));
    }
    // the collapsed bay: ribs and a heap of frames on the floor
    for (let i = 0; i < 6; i++) steel.box(EUL(cx + rng.range(-3, 6), 0.4, cz + rng.range(-4, 4), rng.range(-0.4, 0.4), rng.next() * 3, rng.range(-0.3, 0.3)), 0.08, 0.08, rng.range(3, 6), col(0.28, 0.36, 0.32));
    // potting benches and broken pots inside, everything overgrown
    const inst = this.ctx.instancer;
    for (const s of [-1, 1]) for (let x = x0 + 2; x < x1 - 2; x += 3.2) {
      this.mb('wood').box(T(x + 1.4, 0.8, cz + s * (R - 1.4)), 2.9, 0.05, 1.0, col(0.7, 0.62, 0.5));
      for (const dx of [0.2, 2.6]) for (const dz of [-0.4, 0.4]) this.mb('wood').box(T(x + dx, 0.4, cz + s * (R - 1.4) + dz), 0.06, 0.8, 0.06, col(0.6, 0.5, 0.4));
      if (rng.chance(0.4)) this.loot(x + 1.4, 0.9, cz + s * (R - 1.4), 'bench');
    }
    for (let i = 0; i < 160; i++) {
      const name = rng.pick(['fernA', 'fernB', 'fernC', 'shrub02a', 'shrub04', 'grassTallA', 'nettleA', 'shrub03a'].filter((n) => inst.has(n)));
      inst.place(name, rng.range(x0 + 0.6, x1 - 0.6), 0, rng.range(z0 + 0.6, z1 - 0.6), rng.next() * 6.28, rng.range(0.8, 2.2));
    }
  }

  /** Lily pads and the odd white flower on a stretch of water. */
  lilies(rng, ok, cx, cz, rx, rz, y, n) {
    const pads = this.mb('lily');
    for (let k = 0; k < n; k++) {
      const a = rng.next() * Math.PI * 2, d = Math.sqrt(rng.next());
      const px = cx + Math.cos(a) * rx * d, pz = cz + Math.sin(a) * rz * d;
      if (!ok(px, pz)) continue;
      for (let j = 0, m = rng.int(3, 12); j < m; j++) {
        const x = px + rng.range(-1.5, 1.5), z = pz + rng.range(-1.5, 1.5), r = rng.range(0.15, 0.4), rot = rng.next() * 6.28;
        const segs = 16, notch = 0.32, yy = y + 0.012 + rng.next() * 0.006;
        const c = new THREE.Color(1, 1, 1).multiplyScalar(rng.range(0.75, 1.05));
        for (let i = 0; i < segs; i++) {
          const a0 = notch / 2 + (i / segs) * (Math.PI * 2 - notch), a1 = notch / 2 + ((i + 1) / segs) * (Math.PI * 2 - notch);
          const p = (aa) => new THREE.Vector3(x + Math.cos(aa + rot) * r, yy + 0.02, z + Math.sin(aa + rot) * r);
          const uv = (aa) => [0.25 + Math.cos(aa) * 0.24, 0.5 + Math.sin(aa) * 0.48];
          const ctr = new THREE.Vector3(x, yy, z);
          pads.quad(ctr, ctr, p(a1), p(a0), UP, [0.25, 0.5, 0.25, 0.5, ...uv(a1), ...uv(a0)], c);
        }
        if (rng.chance(0.07)) {
          const fc = rng.chance(0.6) ? col(1, 1, 1) : col(1, 0.75, 0.85);
          for (let i = 0; i < 8; i++) {
            const aa = (i / 8) * Math.PI * 2;
            const dir = new THREE.Vector3(Math.cos(aa), 0, Math.sin(aa)), side = new THREE.Vector3(-dir.z, 0, dir.x).multiplyScalar(0.03);
            const base = new THREE.Vector3(x, yy + 0.02, z), tip = base.clone().addScaledVector(dir, 0.12).add(new THREE.Vector3(0, 0.06, 0));
            pads.quad(base.clone().sub(side), base.clone().add(side), tip.clone().add(side), tip.clone().sub(side), UP, [0.55, 0.1, 0.95, 0.1, 0.95, 0.9, 0.55, 0.9], fc);
          }
        }
      }
    }
  }

  // ======================================================================================== harbour
  harbour() {
    const rng = this.rng.fork(2);
    const Hb = HARBOUR, B = Hb.basin, F = Hb.flooded, inst = this.ctx.instancer;
    const WY = CANAL.water, BED = -10;
    // sea water to the horizon and the basin bed
    this.mb('water').quad(new THREE.Vector3(B.x0, WY, B.z1), new THREE.Vector3(1500, WY, B.z1), new THREE.Vector3(1500, WY, -1500), new THREE.Vector3(B.x0, WY, -1500), UP, [0, 0, 0, 0, 0, 0, 0, 0]);
    this.box(B.x0, BED - 2, -1500, 1500, BED, B.z1);
    // quay walls: west edge (broken by the canal mouth) and the south edge
    const qc = col(0.85, 0.84, 0.8);
    const wall = (x0, z0, x1, z1, nx, nz) => {
      const q = this.mb('quay');
      const a = new THREE.Vector3(x0, 0.15, z0), b = new THREE.Vector3(x1, 0.15, z1);
      const L = a.distanceTo(b);
      q.quadAuto(new THREE.Vector3(x0, BED, z0), new THREE.Vector3(x1, BED, z1), new THREE.Vector3(x1, 0.15, z1), new THREE.Vector3(x0, 0.15, z0), new THREE.Vector3(nx, 0, nz), [0, BED, L, BED, L, 0.15, 0, 0.15], qc);
      this.box(Math.min(x0, x1) - (nx < 0 ? 0.6 : 0), -12, Math.min(z0, z1) - (nz < 0 ? 0.6 : 0), Math.max(x0, x1) + (nx > 0 ? 0.6 : 0), 0, Math.max(z0, z1) + (nz > 0 ? 0.6 : 0));
      // coping, a safety rail (collider) and bollards / fenders along the edge
      this.mb('precast').box(T((x0 + x1) / 2 + nx * 0.25, 0.25, (z0 + z1) / 2 + nz * 0.25), Math.abs(x1 - x0) + 0.5 * Math.abs(nz), 0.3, Math.abs(z1 - z0) + 0.5 * Math.abs(nx), qc);
      this.box(Math.min(x0, x1) - 0.1, 0, Math.min(z0, z1) - 0.1, Math.max(x0, x1) + 0.1, 1.3, Math.max(z0, z1) + 0.1);
      for (let t = 4; t < L; t += 14) {
        const x = x0 + ((x1 - x0) * t) / L, z = z0 + ((z1 - z0) * t) / L;
        const bm = this.mb('rust');
        bm.box(T(x - nx * 0.6, 0.55, z - nz * 0.6), 0.45, 0.8, 0.45, col(0.4, 0.35, 0.3));
        bm.box(T(x - nx * 0.6, 0.98, z - nz * 0.6), 0.6, 0.1, 0.6, col(0.4, 0.35, 0.3));
        if (inst.has('tyre') && rng.chance(0.7)) inst.add('tyre', EUL(x + nx * 0.25, -1.2, z + nz * 0.25, Math.PI / 2, Math.atan2(nx, nz), 0));
        if (rng.chance(0.25)) for (let y = -4.4; y < 0; y += 0.35) this.mb('rust').box(T(x + nx * 0.12 + 1.5 * nz, y, z + nz * 0.12 + 1.5 * nx), 0.5, 0.04, 0.04, col(0.45, 0.3, 0.2));
      }
    };
    wall(B.x0, -190, B.x0, CANAL.zTop0, -1, 0);
    wall(B.x0, CANAL.zTop1, B.x0, B.z1, -1, 0);
    wall(B.x0, B.z1, 900, B.z1, 0, -1);
    // west bank north of the canal mouth: concrete apron
    this.mb('quay').quad(new THREE.Vector3(250, 0.14, CANAL.zTop0), new THREE.Vector3(B.x0, 0.14, CANAL.zTop0), new THREE.Vector3(B.x0, 0.14, -190), new THREE.Vector3(250, 0.14, -190), UP, [250, -61, 316, -61, 316, -190, 250, -190], qc);

    // the drowned street between the quay and the yard: road sunk 0.45 m under brown water
    const fy = F.y, fw = -0.12;
    this.mb('asphalt').quad(new THREE.Vector3(F.x0 + 4, fy, F.z1), new THREE.Vector3(1500, fy, F.z1), new THREE.Vector3(1500, fy, F.z0), new THREE.Vector3(F.x0 + 4, fy, F.z0), UP, [F.x0, F.z1, 1500, F.z1, 1500, F.z0, F.x0, F.z0], col(0.8, 0.8, 0.8));
    this.mb('asphalt').quad(new THREE.Vector3(F.x0, -0.02, F.z1), new THREE.Vector3(F.x0 + 4, fy, F.z1), new THREE.Vector3(F.x0 + 4, fy, F.z0), new THREE.Vector3(F.x0, -0.02, F.z0), new THREE.Vector3(0.1, 1, 0).normalize(), [F.x0, F.z1, F.x0 + 4, F.z1, F.x0 + 4, F.z0, F.x0, F.z0], col(0.8, 0.8, 0.8));
    this.mb('water').quad(new THREE.Vector3(F.x0 + 1.5, fw, F.z1), new THREE.Vector3(1500, fw, F.z1), new THREE.Vector3(1500, fw, F.z0), new THREE.Vector3(F.x0 + 1.5, fw, F.z0), UP, [0, 0, 0, 0, 0, 0, 0, 0]);
    this.box(F.x0 + 4, fy - 2, F.z0, 1500, fy, F.z1);
    this.obb(EUL(F.x0 + 2, fy / 2 - 0.1, (F.z0 + F.z1) / 2, 0, 0, -Math.atan2(-fy, 4)), 4.2, 0.2, F.z1 - F.z0);
    // drowned cars and a bus in the water, rubbish floating
    for (let i = 0; i < 9; i++) {
      const x = rng.range(F.x0 + 10, 495), z = rng.range(F.z0 + 3, F.z1 - 3);
      let kind = rng.weighted([['car', 4], ['van_burnt', 1], ['coveredCar', 2]]);
      if (kind === 'car') kind = rng.pick(['sedan_red', 'sedan_blue', 'sedan_white', 'hatch_teal', 'hatch_silver', 'sedan_burnt']);
      if (inst.has(kind)) {
        inst.add(kind, EUL(x, fy - 0.05, z, rng.range(-0.04, 0.04), rng.next() * 6.28, rng.range(-0.06, 0.06)));
        this.obb(RY(x, fy + 0.7, z, 0), 4.2, 1.4, 1.8);
      }
    }
    if (inst.has('bus_burnt')) { inst.add('bus_burnt', EUL(440, fy - 0.1, 8, 0, 1.45, 0.05)); this.obb(RY(440, fy + 1.4, 8, 1.45), 2.6, 3, 11); }
    for (let i = 0; i < 70; i++) {
      const k = rng.weighted([['trashbag', 4], ['cardbox', 2], ['pcrate', 2], ['tyre', 1]]);
      if (inst.has(k)) inst.add(k, EUL(rng.range(F.x0 + 6, 498), fw - 0.12, rng.range(F.z0 + 1, F.z1 - 1), rng.range(-0.3, 0.3), rng.next() * 6.28, rng.range(-0.3, 0.3)));
    }

    // container yard
    const yard = { x0: 312, x1: 494, z0: F.z1 + 6, z1: 250 };
    this.mb('asphalt').quad(new THREE.Vector3(304, 0.01, yard.z1 + 14), new THREE.Vector3(500, 0.01, yard.z1 + 14), new THREE.Vector3(500, 0.01, F.z1), new THREE.Vector3(304, 0.01, F.z1), UP, [304, 264, 500, 264, 500, 22, 304, 22], col(0.75, 0.75, 0.73));
    const tints = [col(0.62, 0.18, 0.12), col(0.15, 0.3, 0.52), col(0.2, 0.42, 0.25), col(0.8, 0.45, 0.12), col(0.55, 0.55, 0.52), col(0.45, 0.2, 0.35)];
    for (let row = 0; row < 7; row++) {
      const z = yard.z0 + 8 + row * 26;
      if (z > yard.z1 - 10) break;
      for (let x = yard.x0 + 6; x < yard.x1 - 70; x += 7.2) {
        if (rng.chance(0.18)) continue;
        const h = rng.int(1, 4);
        for (let k = 0; k < h; k++) this.container(x, k * 2.6, z + rng.range(-0.15, 0.15), rng.range(-0.03, 0.03), rng.pick(tints), rng, k === 0 && rng.chance(0.25));
        this.box(x - 1.22, 0, z - 3.03, x + 1.22, h * 2.6, z + 3.03);
      }
    }
    // a toppled stack
    for (let k = 0; k < 3; k++) this.container(470 + k * 1.4, 1.3, 120 + k * 6.6, Math.PI / 2 * 0.98, rng.pick(tints), rng, false, Math.PI / 2);
    // gantry cranes on rails along the quay
    for (const gx of [350, 420]) this.crane(gx, rng);
    // sheds at the back of the yard
    this.shed(426, 150, 494, 248, 9, rng, { doors: [['x0', 0.3], ['x0', 0.7]], kind: 'warehouse' });
    // sunken boats in the basin
    this.boat(360, -60, 0.35, 0.22, 26, rng, col(0.55, 0.15, 0.12));
    this.boat(410, -120, -1.1, -0.35, 18, rng, col(0.2, 0.3, 0.45));
    this.boat(460, -40, 2.4, 0.15, 30, rng, col(0.85, 0.85, 0.8));
    this.boat(338, -150, 0.9, Math.PI - 0.3, 14, rng, col(0.3, 0.45, 0.3)); // capsized
    // floating junk in the basin
    for (let i = 0; i < 90; i++) {
      const k = rng.weighted([['trashbag', 4], ['pcrate', 2], ['barrel2', 1], ['tyre', 1], ['cardbox', 1]]);
      if (!inst.has(k)) continue;
      const x = rng.range(B.x0 + 2, 500), z = rng.chance(0.6) ? rng.range(B.z1 - 6, B.z1 - 0.8) : rng.range(-190, B.z1);
      inst.add(k, EUL(x, WY - 0.15, z, rng.range(-0.3, 0.3), rng.next() * 6.28, k === 'barrel2' ? Math.PI / 2 : rng.range(-0.3, 0.3)));
    }
    this.lilies(rng, (x, z) => x > B.x0 + 1 && z < B.z1 - 1, B.x0 + 30, B.z1 - 12, 28, 10, WY, 40);
  }

  container(x, y, z, yaw, tint, rng, open, roll = 0) {
    const L = 6.06, W = 2.44, Hc = 2.59;
    const m = EUL(x, y + Hc / 2, z, 0, yaw, roll);
    const c = tint.clone().multiplyScalar(rng.range(0.75, 1.05));
    const shell = this.mb('corrugated');
    shell.box(m, W, Hc, L, c, { faces: open ? 'px nx py ny nz' : 'px nx py ny pz nz', uvScale: 1 });
    // corner posts and door bars
    const st = this.mb('rust');
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) st.box(m.clone().multiply(T(sx * (W / 2 - 0.08), 0, sz * (L / 2 - 0.08))), 0.17, Hc + 0.02, 0.17, c.clone().multiplyScalar(0.7));
    for (const sx of [-0.7, -0.25, 0.25, 0.7]) st.box(m.clone().multiply(T(sx, 0, L / 2 + 0.02)), 0.05, Hc - 0.2, 0.05, col(0.35, 0.3, 0.28));
    if (open) {
      // doors swung wide; dark inside with a few boxes worth searching
      for (const s of [-1, 1]) shell.box(m.clone().multiply(EUL(s * (W / 2 + 0.55), 0, L / 2 + 0.6, 0, s * 1.2, 0)), 1.2, Hc - 0.1, 0.05, c);
      this.mb('wood').box(m.clone().multiply(T(0, -Hc / 2 + 0.05, 0)), W - 0.1, 0.04, L - 0.1, col(0.5, 0.4, 0.3));
      const p = new THREE.Vector3(0, 0, 1.5).applyMatrix4(m);
      this.loot(p.x, y + 0.4, p.z, 'container');
      const inst = this.ctx.instancer;
      if (inst.has('cardbox')) for (let i = 0; i < 3; i++) inst.place('cardbox', x + rng.range(-0.6, 0.6), y + 0.05, z + rng.range(-2, 1.5), rng.next() * 6, 1);
    }
  }

  crane(x, rng) {
    const s = this.mb('paint');
    const y0 = col(0.85, 0.62, 0.15);
    const legs = [[-7, 4], [7, 4], [-7, 18], [7, 18]];
    for (const [dx, z] of legs) { s.box(T(x + dx, 16, z), 1.2, 32, 1.2, y0); this.box(x + dx - 0.6, -1, z - 0.6, x + dx + 0.6, 32, z + 0.6); }
    for (const z of [4, 18]) s.box(T(x, 31.5, z), 15.4, 1.6, 1.4, y0);
    for (const dx of [-7, 7]) s.box(T(x + dx, 31.5, 11), 1.4, 1.6, 15.4, y0);
    // boom out over the basin, and the back reach
    s.box(T(x, 33.2, -14), 3, 2, 64, y0);
    s.box(T(x, 34.5, -6), 4, 4, 5, col(0.75, 0.72, 0.68));
    // lattice bracing on the legs
    for (const [dx, z] of legs) for (let y = 3; y < 30; y += 6) s.box(EUL(x + dx * 0.5, y + 1.5, z, 0, 0, Math.sign(dx) * 0.9), 0.25, 9, 0.25, y0.clone().multiplyScalar(0.85));
    // hook and cable
    s.box(T(x, 20, -30), 0.08, 26, 0.08, col(0.2, 0.2, 0.2));
    this.mb('rust').box(T(x, 6.6, -30), 1.2, 1.4, 0.6, col(0.4, 0.35, 0.3));
  }

  /** Simple lofted hull, sunk to the given roll and heading; a deckhouse sits on the bigger ones. */
  boat(x, z, roll, yaw, L, rng, tint) {
    const capsized = Math.abs(yaw) > 2;
    const W = L * 0.28, D = L * 0.12;
    const hull = this.mb('paint');
    const m = EUL(x, CANAL.water - D * (capsized ? 0.2 : 0.55), z, 0, yaw, roll + (capsized ? Math.PI : 0));
    const N = 10, ring = (t) => {
      const w = W / 2 * Math.sin(Math.PI * Math.min(1, t * 1.15)) ** 0.6, d = D * (0.6 + 0.4 * Math.sin(Math.PI * t));
      return [[-w, 0], [-w * 0.8, -d * 0.7], [0, -d], [w * 0.8, -d * 0.7], [w, 0]];
    };
    for (let i = 0; i < N; i++) {
      const za = -L / 2 + (L * i) / N, zb = za + L / N;
      const ra = ring(i / N), rb = ring((i + 1) / N);
      for (let k = 0; k < 4; k++) {
        const a = new THREE.Vector3(ra[k][0], ra[k][1], za).applyMatrix4(m), b = new THREE.Vector3(ra[k + 1][0], ra[k + 1][1], za).applyMatrix4(m);
        const c = new THREE.Vector3(rb[k + 1][0], rb[k + 1][1], zb).applyMatrix4(m), d = new THREE.Vector3(rb[k][0], rb[k][1], zb).applyMatrix4(m);
        const n = new THREE.Vector3().crossVectors(c.clone().sub(a), b.clone().sub(d)).normalize();
        const k2 = k === 0 || k === 3 ? tint : col(0.3, 0.12, 0.08);
        hull.quad(a, b, c, d, n, [za, k, zb, k, zb, k + 1, za, k + 1], k2);
        hull.quad(a, d, c, b, n.clone().negate(), [za, k, zb, k, zb, k + 1, za, k + 1], k2);
      }
    }
    if (!capsized) {
      hull.box(m.clone().multiply(T(0, 0, 0)), W * 0.95, 0.12, L * 0.9, col(0.45, 0.4, 0.35));
      if (L > 16) {
        hull.box(m.clone().multiply(T(0, 1.5, -L * 0.15)), W * 0.6, 3, L * 0.25, col(0.85, 0.85, 0.8));
        const g = new THREE.Vector3(0, 2.2, -L * 0.03).applyMatrix4(m);
        void g;
        this.mb('rust').box(m.clone().multiply(T(0, 4.5, -L * 0.18)), 0.2, 3, 0.2, col(0.4, 0.4, 0.4));
      }
    }
  }

  /**
   * A big corrugated hall or warehouse on a brick plinth with a sawtooth (or shallow) roof, broken skylights,
   * steel columns, door openings you can walk through and some contents.
   */
  shed(x0, z0, x1, z1, H, rng, opts) {
    const plinth = 1.2, t = 0.25;
    const corr = col(1, 1, 1).multiplyScalar(rng.range(0.6, 0.95));
    const doorW = 6, doorH = 5.2;
    const sides = { x0: [[x0, z0], [x0, z1]], x1: [[x1, z1], [x1, z0]], z0: [[x1, z0], [x0, z0]], z1: [[x0, z1], [x1, z1]] };
    for (const [key, [[ax, az], [bx, bz]]] of Object.entries(sides)) {
      const L = Math.hypot(bx - ax, bz - az);
      const dx = (bx - ax) / L, dz = (bz - az) / L;
      const doors = (opts.doors ?? []).filter(([k]) => k === key).map(([, f]) => [L * f - doorW / 2, L * f + doorW / 2]);
      let u = 0;
      const segs = [];
      for (const [d0, d1] of doors) { segs.push([u, d0, false]); segs.push([d0, d1, true]); u = d1; }
      segs.push([u, L, false]);
      for (const [u0, u1, door] of segs) {
        if (u1 - u0 < 0.05) continue;
        const p0 = [ax + dx * u0, az + dz * u0], p1 = [ax + dx * u1, az + dz * u1];
        const cx = (p0[0] + p1[0]) / 2, cz = (p0[1] + p1[1]) / 2, len = u1 - u0;
        const sx = Math.abs(dx) > 0.5 ? len : t, sz = Math.abs(dx) > 0.5 ? t : len;
        if (door) {
          this.mb('corrugated').box(T(cx, (doorH + H) / 2, cz), sx, H - doorH, sz, corr);
          this.box(cx - sx / 2, doorH, cz - sz / 2, cx + sx / 2, H, cz + sz / 2);
          continue;
        }
        this.mb('brick').box(T(cx, plinth / 2, cz), sx + 0.1, plinth, sz + 0.1, col(1, 1, 1));
        this.mb('corrugated').box(T(cx, (plinth + H) / 2, cz), sx, H - plinth, sz, corr);
        // strip of broken windows high up
        const wy0 = H - 2.6, wy1 = H - 1.2;
        const n = new THREE.Vector3(-dz, 0, dx);
        for (let w = u0 + 1; w < u1 - 2; w += 2.4) {
          const a = new THREE.Vector3(ax + dx * w, wy0, az + dz * w).addScaledVector(n, -0.14), b = new THREE.Vector3(ax + dx * (w + 2), wy0, az + dz * (w + 2)).addScaledVector(n, -0.14);
          const cell = rng.int(0, 15), cu = (cell % 4) / 4, cv = Math.floor(cell / 4) / 4;
          this.mb('shards').quad(a, b, new THREE.Vector3(b.x, wy1, b.z), new THREE.Vector3(a.x, wy1, a.z), n.clone().negate(), [cu, cv + 0.25, cu + 0.25, cv + 0.25, cu + 0.25, cv, cu, cv]);
        }
        this.box(cx - sx / 2, -1, cz - sz / 2, cx + sx / 2, H, cz + sz / 2);
      }
    }
    // roof: sawtooth bays with broken north lights, or one shallow pitch
    const roofC = col(1, 1, 1).multiplyScalar(rng.range(0.55, 0.85));
    const bays = Math.max(1, Math.round((z1 - z0) / 9));
    const bw = (z1 - z0) / bays;
    for (let i = 0; i < bays; i++) {
      const za = z0 + i * bw, zb = za + bw;
      const ridge = H + 2.4;
      const slope = new THREE.Vector3(0, zb - za, -(ridge - H)).normalize();
      this.mb('corrugated').quad(new THREE.Vector3(x0, H, za), new THREE.Vector3(x1, H, za), new THREE.Vector3(x1, ridge, zb - 0.6), new THREE.Vector3(x0, ridge, zb - 0.6), slope.clone().negate().multiplyScalar(-1), [x0, 0, x1, 0, x1, bw, x0, bw], roofC);
      // underside sheet for the view from inside: sunk 6 cm and facing down. Coplanar with the top sheet (two-sided
      // material) it z-fought and flickered dark stripes across the roof
      const dn = slope.clone().multiplyScalar(-0.06);
      this.mb('corrugated').quad(new THREE.Vector3(x0, ridge, zb - 0.6).add(dn), new THREE.Vector3(x1, ridge, zb - 0.6).add(dn), new THREE.Vector3(x1, H, za).add(dn), new THREE.Vector3(x0, H, za).add(dn), slope.clone().negate(), [x0, 0, x1, 0, x1, bw, x0, bw], roofC);
      for (let x = x0; x < x1 - 2.5; x += 3) {
        if (rng.chance(0.35)) continue;
        const cell = rng.int(0, 15), cu = (cell % 4) / 4, cv = Math.floor(cell / 4) / 4;
        this.mb('shards').quad(new THREE.Vector3(x, H, zb), new THREE.Vector3(x + 3, H, zb), new THREE.Vector3(x + 3, ridge, zb - 0.6), new THREE.Vector3(x, ridge, zb - 0.6), new THREE.Vector3(0, 0.2, 1).normalize(), [cu, cv + 0.25, cu + 0.25, cv + 0.25, cu + 0.25, cv, cu, cv]);
      }
      this.mb('steel').box(T((x0 + x1) / 2, H - 0.2, zb), x1 - x0, 0.4, 0.3, col(0.35, 0.4, 0.38));
    }
    // floor, columns and an overhead crane beam
    this.mb('gravel').quad(new THREE.Vector3(x0, 0.02, z1), new THREE.Vector3(x1, 0.02, z1), new THREE.Vector3(x1, 0.02, z0), new THREE.Vector3(x0, 0.02, z0), UP, [x0, z1, x1, z1, x1, z0, x0, z0], col(0.55, 0.55, 0.52));
    for (let x = x0 + 8; x < x1 - 4; x += 8) for (let z = z0 + bw; z < z1 - 1; z += bw) this.solid('steel', x - 0.2, 0, z - 0.2, x + 0.2, H, z + 0.2, col(0.35, 0.4, 0.38));
    this.mb('paint').box(T((x0 + x1) / 2, H - 1.4, (z0 + z1) / 2), x1 - x0 - 1, 0.8, 0.6, col(0.8, 0.6, 0.15));
    // contents: machines and racks in halls, pallets and crates in warehouses
    const inst = this.ctx.instancer;
    for (let i = 0; i < Math.floor(((x1 - x0) * (z1 - z0)) / 80); i++) {
      const x = rng.range(x0 + 3, x1 - 3), z = rng.range(z0 + 3, z1 - 3);
      if (opts.kind === 'hall' && rng.chance(0.5)) {
        const w = rng.range(2, 5), d = rng.range(1.5, 3), h = rng.range(1.2, 2.8);
        this.solid('paint', x - w / 2, 0, z - d / 2, x + w / 2, h, z + d / 2, rng.pick([col(0.3, 0.42, 0.35), col(0.5, 0.45, 0.25), col(0.35, 0.35, 0.4)]));
        this.mb('steel').box(T(x, h + 0.4, z), w * 0.3, 0.8, d * 0.4, col(0.3, 0.3, 0.3));
        continue;
      }
      const k = rng.weighted([['crate', 3], ['pcrate', 2], ['barrel', 2], ['barrel2', 2], ['cardbox', 2], ['f_shelves', 2], ['f_cabinet', 1], ['f_drawers', 1]]);
      if (!inst.has(k)) continue;
      inst.place(k, x, 0.02, z, rng.next() * 6.28, 1);
      if (k.startsWith('f_') || k === 'crate') this.loot(x, 0.8, z, k.replace('f_', ''));
    }
  }

  // ======================================================================================== industrial
  industrial() {
    const rng = this.rng.fork(3);
    const I = INDUSTRIAL, inst = this.ctx.instancer;
    // yard surfaces: cracked concrete everywhere in the zone that is not street
    for (const [x0, z0, x1, z1] of [[-290, 252, -150, 330], [-136, 252, -13, 330], [13, 252, 136, 330], [150, 252, 290, 330], [-290, 344, -150, 384], [-136, 344, -13, 384], [13, 344, 136, 384], [150, 344, 290, 384]]) {
      this.mb('quay').quad(new THREE.Vector3(x0, 0.01, z1), new THREE.Vector3(x1, 0.01, z1), new THREE.Vector3(x1, 0.01, z0), new THREE.Vector3(x0, 0.01, z0), UP, [x0, z1, x1, z1, x1, z0, x0, z0], col(0.78, 0.77, 0.74));
    }
    this.shed(-284, 258, -156, 324, 13, rng, { doors: [['z1', 0.25], ['z1', 0.7], ['x1', 0.5]], kind: 'hall' });
    this.shed(-130, 258, -19, 324, 11, rng, { doors: [['z1', 0.3], ['x1', 0.6]], kind: 'hall' });
    this.shed(19, 258, 130, 324, 10, rng, { doors: [['z1', 0.5], ['x0', 0.4]], kind: 'warehouse' });
    this.shed(156, 258, 284, 324, 12, rng, { doors: [['z1', 0.2], ['z1', 0.6], ['x0', 0.5]], kind: 'hall' });
    this.shed(-130, 350, -19, 380, 8, rng, { doors: [['z0', 0.5]], kind: 'warehouse' });
    this.shed(19, 350, 100, 380, 8, rng, { doors: [['z0', 0.35]], kind: 'warehouse' });
    this.chimney(-220, 364, rng);
    this.waterTower(220, 362, rng);
    for (const [x, z] of [[170, 358], [262, 374]]) this.tank(x, z, rng);
    // pallets, drums and skips in the yards
    for (let i = 0; i < 140; i++) {
      const x = rng.range(-288, 288), z = rng.range(344, 383);
      if ((x > -136 && x < -13) || (x > 13 && x < 100) || Math.abs(x) < 13) continue;
      if (Math.hypot(x + 220, z - 364) < 6 || Math.hypot(x - 220, z - 362) < 9) continue;
      const k = rng.weighted([['crate', 2], ['pcrate', 2], ['barrel', 2], ['barrel2', 2], ['tyre', 1], ['dumpster', 1], ['cardbox', 1]]);
      if (inst.has(k)) inst.place(k, x, 0.01, z, rng.next() * 6.28, 1);
    }
    this.railYard(rng);
    // the zone ends at a fence along the rail yard
    if (inst.has('fence')) {
      const t = inst.get('fence'), seg = t.size.x;
      for (let x = -300; x < 300; x += seg) inst.add('fence', RY(x + seg / 2, 0, I.z1 - 0.4, 0));
    }
  }

  chimney(x, z, rng) {
    const H = 48, r0 = 2.4, r1 = 1.6;
    const brick = this.mb('brick');
    const seg = 20;
    for (let i = 0; i < seg; i++) {
      const a0 = (i / seg) * Math.PI * 2, a1 = ((i + 1) / seg) * Math.PI * 2;
      const p = (a, y, r) => new THREE.Vector3(x + Math.cos(a) * r, y, z + Math.sin(a) * r);
      const n = new THREE.Vector3(Math.cos((a0 + a1) / 2), 0.02, Math.sin((a0 + a1) / 2));
      const L = r0 * (a1 - a0);
      brick.quad(p(a1, 0, r0), p(a0, 0, r0), p(a0, H, r1), p(a1, H, r1), n, [(i + 1) * L, 0, i * L, 0, i * L, H, (i + 1) * L, H], col(1, 1, 1));
    }
    this.mb('precast').box(T(x, H + 0.3, z), r1 * 2.3, 0.6, r1 * 2.3, col(0.6, 0.58, 0.55));
    for (let y = 0.5; y < H - 1; y += 0.4) this.mb('rust').box(T(x + r0 - (r0 - r1) * (y / H) + 0.18, y, z), 0.05, 0.04, 0.5, col(0.4, 0.3, 0.25));
    this.box(x - r0 * 0.8, 0, z - r0 * 0.8, x + r0 * 0.8, H, z + r0 * 0.8);
    void rng;
  }

  waterTower(x, z, rng) {
    const s = this.mb('steel'), H = 24;
    for (const [dx, dz] of [[-4, -4], [4, -4], [-4, 4], [4, 4]]) {
      s.box(T(x + dx, H / 2, z + dz), 0.5, H, 0.5, col(0.4, 0.42, 0.4));
      this.box(x + dx - 0.25, 0, z + dz - 0.25, x + dx + 0.25, H, z + dz + 0.25);
    }
    for (let y = 5; y < H; y += 6) {
      s.box(T(x, y, z - 4), 8, 0.25, 0.25, col(0.4, 0.42, 0.4));
      s.box(T(x, y, z + 4), 8, 0.25, 0.25, col(0.4, 0.42, 0.4));
      s.box(T(x - 4, y, z), 0.25, 0.25, 8, col(0.4, 0.42, 0.4));
      s.box(T(x + 4, y, z), 0.25, 0.25, 8, col(0.4, 0.42, 0.4));
      for (const dz of [-4, 4]) s.box(EUL(x, y - 3, z + dz, 0, 0, 0.64), 0.15, 9.4, 0.15, col(0.38, 0.4, 0.38));
    }
    const tank = this.mb('paint'), R = 5.5, th = 7, seg = 24;
    for (let i = 0; i < seg; i++) {
      const a0 = (i / seg) * Math.PI * 2, a1 = ((i + 1) / seg) * Math.PI * 2;
      const p = (a, y, r) => new THREE.Vector3(x + Math.cos(a) * r, y, z + Math.sin(a) * r);
      const n = new THREE.Vector3(Math.cos((a0 + a1) / 2), 0, Math.sin((a0 + a1) / 2));
      const L = R * (a1 - a0);
      tank.quad(p(a1, H, R), p(a0, H, R), p(a0, H + th, R), p(a1, H + th, R), n, [(i + 1) * L, 0, i * L, 0, i * L, th, (i + 1) * L, th], col(0.62, 0.6, 0.55));
      tank.quad(p(a1, H + th, R), p(a0, H + th, R), p(a0, H + th + 2.5, 0.3), p(a1, H + th + 2.5, 0.3), n.clone().setY(0.8).normalize(), [0, 0, 1, 0, 1, 1, 0, 1], col(0.5, 0.48, 0.44));
      tank.quad(p(a0, H, R), p(a1, H, R), new THREE.Vector3(x, H, z), new THREE.Vector3(x, H, z), new THREE.Vector3(0, -1, 0), [0, 0, 1, 0, 1, 1, 0, 1], col(0.5, 0.48, 0.44));
    }
    void rng;
  }

  tank(x, z, rng) {
    const m = this.mb('paint'), R = 6, H = 9, seg = 28;
    for (let i = 0; i < seg; i++) {
      const a0 = (i / seg) * Math.PI * 2, a1 = ((i + 1) / seg) * Math.PI * 2;
      const p = (a, y, r) => new THREE.Vector3(x + Math.cos(a) * r, y, z + Math.sin(a) * r);
      const n = new THREE.Vector3(Math.cos((a0 + a1) / 2), 0, Math.sin((a0 + a1) / 2));
      const L = R * (a1 - a0);
      m.quad(p(a1, 0, R), p(a0, 0, R), p(a0, H, R), p(a1, H, R), n, [(i + 1) * L, 0, i * L, 0, i * L, H, (i + 1) * L, H], col(0.72, 0.7, 0.66).multiplyScalar(rng.range(0.9, 1)));
      m.quad(p(a1, H, R), p(a0, H, R), p(a0, H + 1.2, 0.2), p(a1, H + 1.2, 0.2), new THREE.Vector3(n.x, 3, n.z).normalize(), [0, 0, 1, 0, 1, 1, 0, 1], col(0.6, 0.58, 0.54));
    }
    this.box(x - R * 0.85, 0, z - R * 0.85, x + R * 0.85, H, z + R * 0.85);
  }

  railYard(rng) {
    const R = INDUSTRIAL.rail, inst = this.ctx.instancer;
    const x0 = -300, x1 = 300;
    this.mb('gravel').quad(new THREE.Vector3(x0, 0.25, R.z1), new THREE.Vector3(x1, 0.25, R.z1), new THREE.Vector3(x1, 0.25, R.z0), new THREE.Vector3(x0, 0.25, R.z0), UP, [x0, R.z1, x1, R.z1, x1, R.z0, x0, R.z0], col(0.7, 0.68, 0.64));
    this.mb('gravel').quad(new THREE.Vector3(x0, 0, R.z0), new THREE.Vector3(x1, 0, R.z0), new THREE.Vector3(x1, 0.25, R.z0 + 1), new THREE.Vector3(x0, 0.25, R.z0 + 1), new THREE.Vector3(0, 1, -0.25).normalize(), [0, 0, 1, 0, 1, 1, 0, 1], col(0.7, 0.68, 0.64));
    this.box(x0, -1, R.z0, x1, 0.25, R.z1);
    const tracks = [R.z0 + 6, R.z0 + 13, R.z0 + 20, R.z0 + 27];
    const wood = this.mb('wood'), st = this.mb('rust');
    for (const tz of tracks) {
      for (let x = x0; x < x1; x += 0.65) wood.box(T(x, 0.31, tz), 0.24, 0.12, 2.6, col(0.45, 0.38, 0.3).multiplyScalar(rng.range(0.7, 1.1)));
      for (const s of [-0.72, 0.72]) st.box(T(0, 0.45, tz + s), x1 - x0, 0.15, 0.08, col(0.45, 0.35, 0.28));
    }
    // weeds through the ballast
    for (let i = 0; i < 1400; i++) {
      const name = rng.pick(['grassTallA', 'grass2d', 'weedA', 'weedB', 'celA', 'dandA', 'grassMid'].filter((n) => inst.has(n)));
      inst.place(name, rng.range(x0, x1), 0.25, rng.range(R.z0 + 1, R.z1 - 1), rng.next() * 6.28, rng.range(0.9, 2.0));
    }
    // freight cars standing where the trains stopped
    const tints = [col(0.45, 0.2, 0.12), col(0.25, 0.28, 0.32), col(0.55, 0.45, 0.2), col(0.3, 0.35, 0.3)];
    for (const tz of tracks) {
      let x = rng.range(-290, -200);
      while (x < 280) {
        const n = rng.int(2, 6);
        for (let i = 0; i < n && x < 285; i++) {
          const kind = rng.weighted([['box', 4], ['tank', 2], ['flat', 1]]);
          const derail = rng.chance(0.06);
          this.freightCar(x, tz, kind, rng.pick(tints), rng, derail);
          x += 15.5;
        }
        x += rng.range(20, 80);
      }
    }
  }

  freightCar(x, z, kind, tint, rng, derail) {
    const L = 14.5, W = 2.9;
    const roll = derail ? rng.range(0.15, 0.35) : 0, yaw = derail ? rng.range(-0.15, 0.15) : 0;
    const m = EUL(x, 0.5, z + (derail ? 0.8 : 0), 0, yaw, roll);
    const st = this.mb('rust'), body = kind === 'tank' ? this.mb('paint') : this.mb('corrugated');
    // bogies and underframe
    for (const bz of [-L / 2 + 2.2, L / 2 - 2.2]) {
      st.box(m.clone().multiply(T(bz, 0.35, 0)), 2.6, 0.5, 2.0, col(0.25, 0.22, 0.2));
      for (const wx of [-0.75, 0.75]) for (const wz of [-0.72, 0.72]) st.box(m.clone().multiply(T(bz + wx, 0.35, wz)), 0.85, 0.85, 0.12, col(0.22, 0.2, 0.18));
    }
    st.box(m.clone().multiply(T(0, 0.85, 0)), L, 0.3, W * 0.95, col(0.25, 0.22, 0.2));
    const c = tint.clone().multiplyScalar(rng.range(0.8, 1.05));
    if (kind === 'box') {
      body.box(m.clone().multiply(T(0, 2.75, 0)), L - 0.2, 3.5, W, c);
      if (rng.chance(0.35)) {
        const p = new THREE.Vector3(0, 1.2, W / 2 + 0.6).applyMatrix4(m);
        this.loot(p.x, p.y, p.z, 'boxcar');
      }
    } else if (kind === 'tank') {
      const seg = 14, R = 1.35;
      for (let i = 0; i < seg; i++) {
        const a0 = (i / seg) * Math.PI * 2, a1 = ((i + 1) / seg) * Math.PI * 2;
        const P = (xx, a) => new THREE.Vector3(xx, 2.5 + Math.sin(a) * R, Math.cos(a) * R).applyMatrix4(m);
        const n = new THREE.Vector3(0, Math.sin((a0 + a1) / 2), Math.cos((a0 + a1) / 2)).transformDirection(m);
        body.quad(P(-L / 2 + 0.6, a0), P(L / 2 - 0.6, a0), P(L / 2 - 0.6, a1), P(-L / 2 + 0.6, a1), n, [0, 0, L, 0, L, 1, 0, 1], c);
      }
      for (const s of [-1, 1]) body.box(m.clone().multiply(T(s * (L / 2 - 0.6), 2.5, 0)), 0.1, R * 1.8, R * 1.8, c);
    } else {
      st.box(m.clone().multiply(T(0, 1.05, 0)), L, 0.1, W, col(0.4, 0.35, 0.3));
      if (rng.chance(0.6)) this.container(x, 1.1, z, Math.PI / 2 + yaw, c, rng, false);
    }
    const cm = m.clone().multiply(T(0, 2.2, 0));
    this.obb(cm, L, 3.8, W);
  }

  // ======================================================================================== subway
  subway() {
    const rng = this.rng.fork(4);
    const S = SUBWAY, F = S.floor, Cl = S.ceil;
    const tiles = this.mb('tiles'), conc = this.mb('concrete');
    const cTile = col(0.85, 0.86, 0.82), cConc = col(0.6, 0.6, 0.58);
    const platH = F + 1.1;
    const inStation = (z) => S.stations.some((s) => z >= s.z0 && z <= s.z1);
    // doorways in the tunnel walls where the entrance passages come through (side -1 = x0 wall, 1 = x1 wall)
    const gaps = S.entrances.map((e) => [e.x0 < 0 ? -1 : 1, ...this.passageSpan(e, platH)]);
    const wallQuad = (side, za, zb, ya, yb, wm, c) => {
      if (side < 0) wm.quadAuto(new THREE.Vector3(S.x0, ya, zb), new THREE.Vector3(S.x0, ya, za), new THREE.Vector3(S.x0, yb, za), new THREE.Vector3(S.x0, yb, zb), new THREE.Vector3(1, 0, 0), [zb, ya, za, ya, za, yb, zb, yb], c);
      else wm.quadAuto(new THREE.Vector3(S.x1, ya, za), new THREE.Vector3(S.x1, ya, zb), new THREE.Vector3(S.x1, yb, zb), new THREE.Vector3(S.x1, yb, za), new THREE.Vector3(-1, 0, 0), [za, ya, zb, ya, zb, yb, za, yb], c);
    };
    // walls, ceiling and track bed along the whole line
    const step = 6;
    for (let z = S.z0; z < S.z1; z += step) {
      const z1 = Math.min(z + step, S.z1);
      const st = inStation(z + step / 2);
      const wm = st ? tiles : conc, c = st ? cTile : cConc;
      for (const side of [-1, 1]) {
        // split the segment at the doorways: full height between them, below and above the opening across them
        let za = z;
        for (const [, g0, g1] of gaps.filter((g) => g[0] === side && g[2] > z && g[1] < z1).sort((a, b) => a[1] - b[1])) {
          const a = Math.max(g0, z), b = Math.min(g1, z1);
          if (a > za) wallQuad(side, za, a, F, Cl, wm, c);
          wallQuad(side, a, b, F, platH, wm, c);
          wallQuad(side, a, b, platH + 2.6, Cl, wm, c);
          za = b;
        }
        if (z1 > za) wallQuad(side, za, z1, F, Cl, wm, c);
      }
      conc.quad(new THREE.Vector3(S.x0, Cl, z), new THREE.Vector3(S.x1, Cl, z), new THREE.Vector3(S.x1, Cl, z1), new THREE.Vector3(S.x0, Cl, z1), new THREE.Vector3(0, -1, 0), [S.x0, z, S.x1, z, S.x1, z1, S.x0, z1], col(0.45, 0.45, 0.44));
      this.mb('gravel').quad(new THREE.Vector3(S.x0, F, z1), new THREE.Vector3(S.x1, F, z1), new THREE.Vector3(S.x1, F, z), new THREE.Vector3(S.x0, F, z), UP, [S.x0, z1, S.x1, z1, S.x1, z, S.x0, z], col(0.5, 0.48, 0.45));
    }
    this.box(S.x0 - 1, F - 1, S.z0, S.x1 + 1, F, S.z1);
    for (const side of [-1, 1]) {
      const [bx0, bx1] = side < 0 ? [S.x0 - 0.6, S.x0] : [S.x1, S.x1 + 0.6];
      let za = S.z0;
      for (const [, g0, g1] of gaps.filter((g) => g[0] === side).sort((a, b) => a[1] - b[1])) {
        this.box(bx0, F, za, bx1, Cl, g0);
        this.box(bx0, platH + 2.6, g0, bx1, Cl, g1);
        za = g1;
      }
      this.box(bx0, F, za, bx1, Cl, S.z1);
    }
    // track: two rails and sleepers down the middle
    for (let z = S.z0 + 1; z < S.z1 - 1; z += 0.7) this.mb('wood').box(T(0, F + 0.07, z), 2.6, 0.14, 0.24, col(0.35, 0.3, 0.25));
    for (const s of [-0.72, 0.72]) this.mb('rust').box(T(s, F + 0.22, (S.z0 + S.z1) / 2), 0.08, 0.15, S.z1 - S.z0 - 2, col(0.4, 0.33, 0.28));
    // stations: platforms on both sides with columns, benches, signs, rubbish
    for (const s of S.stations) {
      for (const [px0, px1, edge] of [[S.x0, -3.2, -3.2], [3.2, S.x1, 3.2]]) {
        this.solid('concrete', px0, F, s.z0, px1, platH, s.z1, cConc);
        tiles.quad(new THREE.Vector3(px0, platH + 0.005, s.z1), new THREE.Vector3(px1, platH + 0.005, s.z1), new THREE.Vector3(px1, platH + 0.005, s.z0), new THREE.Vector3(px0, platH + 0.005, s.z0), UP, [px0, s.z1, px1, s.z1, px1, s.z0, px0, s.z0], col(0.7, 0.68, 0.62));
        this.mb('paint').box(T(edge + (edge < 0 ? -0.25 : 0.25), platH + 0.006, (s.z0 + s.z1) / 2), 0.35, 0.01, s.z1 - s.z0, col(0.75, 0.62, 0.15));
        for (let z = s.z0 + 5; z < s.z1 - 3; z += 8) {
          const cx = (px0 + px1) / 2 + (edge < 0 ? 1.2 : -1.2);
          this.solid('tiles', cx - 0.3, platH, z - 0.3, cx + 0.3, Cl, z + 0.3, cTile);
          if (rng.chance(0.6)) this.bench(cx + (edge < 0 ? -1.4 : 1.4), z + 3.5, edge < 0 ? Math.PI / 2 : -Math.PI / 2, rng);
        }
      }
      // steps down from each platform end to the tracks (to walk the tunnel)
      for (const [px0, px1] of [[S.x0 + 0.5, -4.5], [4.5, S.x1 - 0.5]]) for (const [zEnd, dir] of [[s.z0, -1], [s.z1, 1]]) {
        for (let i = 0; i < 6; i++) this.mb('concrete').box(T((px0 + px1) / 2, F + 1.1 - (i + 1) * 0.18 + 0.09, zEnd + dir * (0.15 + i * 0.3)), px1 - px0, 0.18, 0.3, cConc);
        this.obb(EUL((px0 + px1) / 2, F + 0.5, zEnd + dir * 0.9, Math.atan2(1.1, 1.8) * dir, 0, 0), px1 - px0, 0.2, 2.2);
      }
      // abandoned train in the first station, doors open
      if (s === S.stations[0]) this.subwayCar(0, (s.z0 + s.z1) / 2, rng);
      const inst = this.ctx.instancer;
      for (let i = 0; i < 18; i++) {
        const k = rng.weighted([['trashbag', 3], ['cardbox', 2], ['f_pchair', 1], ['pcrate', 1]]);
        if (inst.has(k)) inst.place(k, rng.chance(0.5) ? rng.range(S.x0 + 1, -4) : rng.range(4, S.x1 - 1), platH, rng.range(s.z0 + 2, s.z1 - 2), rng.next() * 6.28, 1);
      }
      this.loot(S.x0 + 1.2, platH + 0.6, s.z0 + 10, 'kiosk');
      this.solid('paint', S.x0 + 0.3, platH, s.z0 + 8.5, S.x0 + 2.1, platH + 1.1, s.z0 + 11.5, col(0.55, 0.2, 0.15));
    }
    // both tunnel ends caved in
    for (const zEnd of [S.z0, S.z1]) {
      for (let i = 0; i < 40; i++) {
        const k = rng.pick(['crate', 'barrier', 'tyre'].filter((n) => this.ctx.instancer.has(n)));
        if (k) this.ctx.instancer.place(k, rng.range(S.x0 + 0.5, S.x1 - 0.5), F, zEnd + (zEnd === S.z0 ? rng.range(0.5, 4) : -rng.range(0.5, 4)), rng.next() * 6, 1);
      }
      this.solid('concrete', S.x0, F, zEnd === S.z0 ? zEnd - 1 : zEnd, S.x1, Cl, zEnd === S.z0 ? zEnd : zEnd + 1, cConc);
      this.mb('gravel').box(EUL(0, F + 1.4, zEnd + (zEnd === S.z0 ? 2.5 : -2.5), (zEnd === S.z0 ? -1 : 1) * 0.5, 0, 0), S.x1 - S.x0, 0.6, 7, col(0.6, 0.55, 0.5));
    }
    // entrances: stairs from the sidewalk down to platform level, a passage through the tunnel wall
    for (const e of S.entrances) this.entrance(e, platH, rng);
  }

  // z extent of an entrance's landing and passage into the station
  passageSpan(e, platH) {
    const drop = 0.15 - platH, n = Math.ceil(drop / 0.175), tread = (e.z1 - e.z0 - 2.5) / n;
    const zl0 = (e.down > 0 ? e.z0 : e.z1) + e.down * n * tread, zl1 = e.down > 0 ? e.z1 + 3 : e.z0 - 3;
    return [Math.min(zl0, zl1), Math.max(zl0, zl1)];
  }

  entrance(e, platH, rng) {
    const S = SUBWAY;
    const top = 0.15, drop = top - platH;
    const rise = 0.175, n = Math.ceil(drop / rise), r = drop / n, tread = (e.z1 - e.z0 - 2.5) / n;
    const c = col(0.6, 0.6, 0.58);
    // steps descend along z (towards +z when down = 1)
    const zs = e.down > 0 ? e.z0 : e.z1;
    for (let i = 0; i < n; i++) {
      const y = top - (i + 1) * r;
      const za = zs + e.down * i * tread, zb = za + e.down * tread;
      this.mb('concrete').box(T((e.x0 + e.x1) / 2, (y + platH - 0.3) / 2, (za + zb) / 2), e.x1 - e.x0, y - platH + 0.3, Math.abs(tread), c, { faces: 'py pz nz' });
    }
    const L = Math.hypot(n * tread, drop), ang = Math.atan2(drop, n * tread);
    this.obb(EUL((e.x0 + e.x1) / 2, (top + platH) / 2 - 0.12, zs + e.down * n * tread / 2, e.down * ang, 0, 0), e.x1 - e.x0, 0.2, L + 0.4);
    // landing and passage into the station
    const zl0 = zs + e.down * n * tread, zl1 = e.down > 0 ? e.z1 + 3 : e.z0 - 3;
    const pz0 = Math.min(zl0, zl1), pz1 = Math.max(zl0, zl1);
    const px0 = Math.min(e.x0, S.x0), px1 = Math.max(e.x1, S.x1) ;
    const x0 = e.x0 < 0 ? e.x0 : S.x1, x1 = e.x0 < 0 ? S.x0 : e.x1;
    void px0; void px1;
    this.solid('concrete', Math.min(x0, x1), platH - 0.3, pz0, Math.max(x0, x1), platH, pz1, c);
    this.mb('tiles').quad(new THREE.Vector3(Math.min(x0, x1), platH + 0.005, pz1), new THREE.Vector3(Math.max(x0, x1), platH + 0.005, pz1), new THREE.Vector3(Math.max(x0, x1), platH + 0.005, pz0), new THREE.Vector3(Math.min(x0, x1), platH + 0.005, pz0), UP, [0, 0, 1, 0, 1, 1, 0, 1], col(0.7, 0.68, 0.62));
    // stair well walls (both long sides) and the far end, from street level down
    const wt = 0.25;
    const zEnd = e.down > 0 ? e.z0 - wt : e.z1;
    for (const [wx0, wx1] of [[e.x0 - wt, e.x0], [e.x1, e.x1 + wt]]) this.solid('tiles', wx0, platH - 0.3, Math.min(e.z0, e.z1) - wt, wx1, top, Math.max(e.z0, e.z1) + wt, col(0.82, 0.84, 0.8));
    this.solid('tiles', e.x0, platH - 0.3, zEnd, e.x1, top, zEnd + wt, col(0.82, 0.84, 0.8));
    // passage ceiling and its side walls
    this.mb('concrete').quad(new THREE.Vector3(Math.min(x0, x1), platH + 2.6, pz0), new THREE.Vector3(Math.max(x0, x1), platH + 2.6, pz0), new THREE.Vector3(Math.max(x0, x1), platH + 2.6, pz1), new THREE.Vector3(Math.min(x0, x1), platH + 2.6, pz1), new THREE.Vector3(0, -1, 0), [0, 0, 1, 0, 1, 1, 0, 1], col(0.45, 0.45, 0.44));
    // the wall on the stair side of the passage stops at the stairwell (it used to run straight across the
    // bottom of the stairs and blocked the way into the station); the far wall runs the full length
    const [sx0, sx1] = e.x0 < 0 ? [e.x1, S.x0] : [S.x1, e.x0];
    const nearZ = zl0 === pz0 ? [pz0 - wt, pz0] : [pz1, pz1 + wt], farZ = zl0 === pz0 ? [pz1, pz1 + wt] : [pz0 - wt, pz0];
    this.solid('tiles', Math.min(sx0, sx1), platH, nearZ[0], Math.max(sx0, sx1), platH + 2.6, nearZ[1], col(0.82, 0.84, 0.8));
    this.solid('tiles', Math.min(x0, x1), platH, farZ[0], Math.max(x0, x1), platH + 2.6, farZ[1], col(0.82, 0.84, 0.8));
    // the outer end of the passage past the stairwell (else it opens onto the void under the street)
    const [ex0, ex1] = e.x0 < 0 ? [e.x0 - wt, e.x0] : [e.x1, e.x1 + wt];
    const [ez0, ez1] = e.down > 0 ? [Math.max(e.z0, e.z1) + wt, pz1 + wt] : [pz0 - wt, Math.min(e.z0, e.z1) - wt];
    this.solid('tiles', ex0, platH - 0.3, ez0, ex1, platH + 2.6, ez1, col(0.82, 0.84, 0.8));
    // railings round the opening on the sidewalk, open at the top of the stairs
    const rc = col(0.3, 0.33, 0.3);
    const rail = (ax, az, bx, bz) => {
      const L2 = Math.hypot(bx - ax, bz - az);
      this.mb('steel').box(T((ax + bx) / 2, top + 1.0, (az + bz) / 2), Math.abs(bx - ax) + 0.05, 0.05, Math.abs(bz - az) + 0.05, rc);
      for (let t = 0; t <= L2; t += 1.2) this.mb('steel').box(T(ax + ((bx - ax) * t) / L2, top + 0.5, az + ((bz - az) * t) / L2), 0.05, 1.0, 0.05, rc);
      this.box(Math.min(ax, bx) - 0.05, top, Math.min(az, bz) - 0.05, Math.max(ax, bx) + 0.05, top + 1.1, Math.max(az, bz) + 0.05);
    };
    const zFar = e.down > 0 ? e.z1 : e.z0;
    rail(e.x0, e.z0, e.x0, e.z1);
    rail(e.x1, e.z0, e.x1, e.z1);
    rail(e.x0, zFar, e.x1, zFar);
    // the old sign post at the top of the stairs
    const sx = e.x0 < 0 ? e.x0 - 0.4 : e.x1 + 0.4;
    this.mb('steel').box(T(sx, 1.4, e.down > 0 ? e.z0 - 0.4 : e.z1 + 0.4), 0.12, 2.8, 0.12, rc);
    this.mb('paint').box(T(sx, 2.9, e.down > 0 ? e.z0 - 0.4 : e.z1 + 0.4), 0.9, 0.9, 0.12, col(0.15, 0.3, 0.6));
    void rng;
  }

  subwayCar(x, z, rng) {
    const L = 19, W = 2.9, Hc = 3.3;
    const F = SUBWAY.floor + 0.25;
    const body = this.mb('paint');
    const c = col(0.72, 0.72, 0.7);
    // floor, roof, end walls
    body.box(T(x, F + 0.6, z), W, 0.2, L, col(0.35, 0.33, 0.3));
    body.box(T(x, F + Hc, z), W, 0.15, L, c);
    for (const s of [-1, 1]) body.box(T(x, F + 0.7 + Hc / 2 - 0.35, z + s * L / 2), W, Hc - 0.6, 0.1, c);
    this.box(x - W / 2, F, z - L / 2, x + W / 2, F + 0.7, z + L / 2);
    // side walls: window band and door gaps (two doors stuck open per side)
    for (const s of [-1, 1]) {
      const wx = x + s * W / 2;
      const doors = [z - 4.5, z + 4.5];
      let zz = z - L / 2;
      for (const d of [...doors, z + L / 2 + 0.7]) {
        const za = zz, zb = Math.min(d - 0.7, z + L / 2);
        if (zb > za) {
          body.box(T(wx, F + 0.7 + 0.5, (za + zb) / 2), 0.08, 1.0, zb - za, c);
          body.box(T(wx, F + Hc - 0.35, (za + zb) / 2), 0.08, 0.6, zb - za, c);
          for (let w = za + 0.2; w < zb - 1.2; w += 1.6) {
            const cell = rng.int(0, 15), cu = (cell % 4) / 4, cv = Math.floor(cell / 4) / 4;
            const n = new THREE.Vector3(s, 0, 0);
            const y0 = F + 1.7, y1 = F + Hc - 0.65;
            this.mb('shards').quad(new THREE.Vector3(wx, y0, w), new THREE.Vector3(wx, y0, w + 1.4), new THREE.Vector3(wx, y1, w + 1.4), new THREE.Vector3(wx, y1, w), n, [cu, cv + 0.25, cu + 0.25, cv + 0.25, cu + 0.25, cv, cu, cv]);
          }
          this.box(wx - 0.05, F + 0.7, za, wx + 0.05, F + Hc, zb);
        }
        zz = d + 0.7;
      }
    }
    // seats inside
    for (const s of [-1, 1]) for (let zz = z - L / 2 + 1; zz < z + L / 2 - 1; zz += 2.2) {
      if (Math.abs(zz - (z - 4.5)) < 1 || Math.abs(zz - (z + 4.5)) < 1) continue;
      this.mb('paint').box(T(x + s * (W / 2 - 0.35), F + 1.15, zz), 0.55, 0.12, 1.8, col(0.25, 0.35, 0.55));
    }
    this.loot(x, F + 1.2, z, 'train');
  }
}

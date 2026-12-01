import * as THREE from 'three';
import { MeshBuilder } from '../util/geo.js';
import { RNG } from '../util/rng.js';
import { STREETS, CANAL, CANAL_X, CANAL_E, CANAL_STAIRS, OUTFALLS, BRIDGE, FOOTBRIDGE, GROUND_HOLES, SUBWAY, rectsMinus } from './layout.js';
import { globalUniforms, injectWorldVaryings } from './materials.js';
import { createPaintTexture } from './textures.js';

export const RES = 0.5;
export const GX0 = -520, GZ0 = -200, GX1 = 520, GZ1 = 440;
const CURB = 0.15;

const NONE = 0, ROAD = 1, WALK = 2;

const GROUND_PARS = /* glsl */ `
uniform sampler2D uOver;
uniform vec3 uOverRect;
uniform sampler2D uGrassMap;
uniform sampler2D uDirtMap;
uniform sampler2D uMossMap2;
uniform float uGrassAmt;
float rcPuddle = 0.0;
float rcGrass = 0.0;
`;
const GROUND_COLOR = /* glsl */ `
{
  vec2 ouv = (vWPos.xz - uOverRect.xy) / uOverRect.z;
  vec3 ov = texture2D(uOver, ouv).rgb;
  float n = rc_fbm3(vWPos.xz * 0.9);
  float n2 = rc_vnoise(vWPos.xz * 3.1);
  rcGrass = smoothstep(0.32, 0.62, ov.r * uGrassAmt + (n - 0.5) * 0.45 + (n2 - 0.5) * 0.12);
  vec3 grassCol = texture2D(uGrassMap, vWPos.xz * 0.5).rgb;
  vec3 dirtCol = texture2D(uDirtMap, vWPos.xz / 1.3).rgb;
  vec3 mossCol = texture2D(uMossMap2, vWPos.xz / 3.0).rgb;
  vec3 over = mix(dirtCol, grassCol, smoothstep(0.3, 0.8, n2 * 0.6 + ov.r * 0.6));
  diffuseColor.rgb = mix(diffuseColor.rgb, mossCol, smoothstep(0.5, 0.9, ov.g * 0.8 + n * 0.3) * 0.55 * (1.0 - rcGrass));
  diffuseColor.rgb = mix(diffuseColor.rgb, over, rcGrass);
  // dark dirt accumulation next to grass
  diffuseColor.rgb *= 1.0 - 0.25 * smoothstep(0.0, 0.5, rcGrass) * (1.0 - rcGrass);
  rcPuddle = smoothstep(0.35, 0.6, ov.b + (n - 0.5) * 0.3) * (1.0 - rcGrass);
  diffuseColor.rgb *= mix(1.0, 0.45, rcPuddle);
}
`;
const GROUND_ROUGH = /* glsl */ `
roughnessFactor = mix(roughnessFactor, 0.95, rcGrass);
roughnessFactor = mix(roughnessFactor, 0.03, rcPuddle);
`;
const GROUND_NORMAL = /* glsl */ `
normal = normalize(mix(normal, normalize(vNormal), clamp(rcPuddle * 1.2 + rcGrass * 0.3, 0.0, 1.0)));
`;

const WATER_PARS = /* glsl */ `
uniform float uTime;
`;
const WATER_NORMAL = /* glsl */ `
{
  vec3 n1 = texture2D(normalMap, vWPos.xz * 0.07 + uTime * vec2(0.012, 0.004)).xyz * 2.0 - 1.0;
  vec3 n2 = texture2D(normalMap, vWPos.xz * 0.16 - uTime * vec2(0.006, 0.013)).xyz * 2.0 - 1.0;
  vec3 mapN = normalize(vec3(n1.xy + n2.xy, n1.z * n2.z));
  mapN.xy *= normalScale;
  normal = normalize(tbn * mapN);
}
`;

export class GroundBuilder {
  constructor(ctx) {
    this.ctx = ctx;
    this.rng = new RNG(808);
    const W = Math.round((GX1 - GX0) / RES), H = Math.round((GZ1 - GZ0) / RES);
    this.W = W; this.H = H;
    this.grid = new Uint8Array(W * H);
  }

  classify() {
    const { W, H, grid } = this;
    const streets = [...STREETS, { x0: BRIDGE.x0, z0: CANAL.walkN[0], x1: BRIDGE.x1, z1: CANAL.walkS[1], walk: 4.5, axis: 'z', kind: 'bridge' }];
    for (let j = 0; j < H; j++) {
      const z = GZ0 + (j + 0.5) * RES;
      for (let i = 0; i < W; i++) {
        const x = GX0 + (i + 0.5) * RES;
        let c = NONE;
        const inCanal = z > CANAL.zTop0 && z < CANAL.zTop1;
        if (!inCanal && ((z >= CANAL.walkS[0] && z <= CANAL.walkS[1]) || (z >= CANAL.walkN[0] && z <= CANAL.walkN[1])) && x > GX0 && x < CANAL_E) c = WALK;
        for (const s of streets) {
          if (x < s.x0 || x > s.x1 || z < s.z0 || z > s.z1) continue;
          if (inCanal && s.kind !== 'bridge') continue;
          const w = s.walk || 0;
          const inWalk = s.axis === 'z' ? (x < s.x0 + w || x > s.x1 - w) : (z < s.z0 + w || z > s.z1 - w);
          if (!inWalk) { c = ROAD; break; }
          if (c === NONE) c = WALK;
        }
        if (inCanal && x > FOOTBRIDGE.x0 && x < FOOTBRIDGE.x1) c = NONE; // footbridge is its own mesh
        if (SUBWAY.entrances.some((e) => x > e.x0 && x < e.x1 && z > e.z0 && z < e.z1)) c = NONE; // stair wells
        grid[j * W + i] = c;
      }
    }
  }

  cell(i, j) {
    if (i < 0 || j < 0 || i >= this.W || j >= this.H) return NONE;
    return this.grid[j * this.W + i];
  }

  build() {
    this.classify();
    const { W, H } = this;
    const road = new MeshBuilder(), walk = new MeshBuilder(), curb = new MeshBuilder();
    const up = new THREE.Vector3(0, 1, 0);
    // greedy rows
    for (let j = 0; j < H; j++) {
      let i = 0;
      while (i < W) {
        const c = this.cell(i, j);
        if (c === NONE) { i++; continue; }
        let k = i;
        while (k < W && this.cell(k, j) === c) k++;
        const x0 = GX0 + i * RES, x1 = GX0 + k * RES, z0 = GZ0 + j * RES, z1 = z0 + RES;
        const y = c === WALK ? CURB : 0;
        const mb = c === WALK ? walk : road;
        mb.quad(new THREE.Vector3(x0, y, z1), new THREE.Vector3(x1, y, z1), new THREE.Vector3(x1, y, z0), new THREE.Vector3(x0, y, z0), up, [x0, z1, x1, z1, x1, z0, x0, z0]);
        i = k;
      }
    }
    // curb faces: walk cell next to road/none
    const col = new THREE.Color(0.8, 0.79, 0.76);
    for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) {
      if (this.cell(i, j) !== WALK) continue;
      const x0 = GX0 + i * RES, z0 = GZ0 + j * RES, x1 = x0 + RES, z1 = z0 + RES;
      const nb = [[1, 0], [-1, 0], [0, 1], [0, -1]];
      for (const [di, dj] of nb) {
        if (this.cell(i + di, j + dj) === WALK) continue;
        const n = new THREE.Vector3(di, 0, dj);
        let a, b;
        if (di === 1) { a = new THREE.Vector3(x1, 0, z1); b = new THREE.Vector3(x1, 0, z0); }
        if (di === -1) { a = new THREE.Vector3(x0, 0, z0); b = new THREE.Vector3(x0, 0, z1); }
        if (dj === 1) { a = new THREE.Vector3(x0, 0, z1); b = new THREE.Vector3(x1, 0, z1); }
        if (dj === -1) { a = new THREE.Vector3(x1, 0, z0); b = new THREE.Vector3(x0, 0, z0); }
        const yb = this.cell(i + di, j + dj) === NONE ? -0.6 : 0;
        const u0 = (a.x + a.z), u1 = (b.x + b.z);
        curb.quadAuto(new THREE.Vector3(a.x, yb, a.z), new THREE.Vector3(b.x, yb, b.z), new THREE.Vector3(b.x, CURB, b.z), new THREE.Vector3(a.x, CURB, a.z), n, [u0, yb, u1, yb, u1, CURB, u0, CURB], col);
      }
    }
    const M = this.ctx.materials;
    const groundPatch = (amt) => this.groundPatch(amt);
    const roadMat = M.register(new THREE.MeshStandardMaterial(Object.assign(this.pbrParams('asphalt_02'), {})), [groundPatch(1.0)]);
    const walkMat = M.register(new THREE.MeshStandardMaterial(this.pbrParams('concrete_pavement')), [groundPatch(0.9)]);
    const curbMat = M.pbr('concrete_wall_008', { vertexColors: true, weather: { moss: 0.8, grime: 0.8, mossHeight: 0.4 } });
    this.add(road.build(), roadMat, false);
    this.add(walk.build(), walkMat, false);
    this.add(curb.build(), curbMat, true);

    // big outer ground (beyond the city)
    // outer ground beyond the streets, split so it never covers the canal
    const outerMat = M.pbr('brown_mud_leaves_01', { weather: false });
    const outerRects = rectsMinus({ x0: -1500, x1: 1500, z0: -1500, z1: 1500 }, [{ x0: -CANAL_X, x1: CANAL_X, z0: CANAL.zTop0, z1: CANAL.zTop1 }, ...GROUND_HOLES]);
    for (const r of outerRects) {
      const g = new THREE.PlaneGeometry(r.x1 - r.x0, r.z1 - r.z0).rotateX(-Math.PI / 2).translate((r.x0 + r.x1) / 2, -0.05, (r.z0 + r.z1) / 2);
      const uv = g.attributes.uv, p = g.attributes.position;
      for (let i = 0; i < uv.count; i++) uv.setXY(i, p.getX(i), p.getZ(i));
      const outer = new THREE.Mesh(g, outerMat);
      outer.receiveShadow = true;
      this.ctx.group.add(outer);
    }
    this.ctx.outerGroundMat = outerMat;
    // dark slab under blocks so gaps never show the void
    this.markings();
    this.canal();
  }

  pbrParams(id) {
    const set = this.ctx.materials.textureSet(id);
    return { map: set.map, normalMap: set.normalMap, roughnessMap: set.arm, metalnessMap: set.arm, aoMap: set.arm, metalness: 1, roughness: 1 };
  }

  groundPatch(amount) {
    const A = this.ctx.assets;
    const grass = A.texture('tex/leafy_grass/diff.jpg', { srgb: true });
    const dirt = A.texture('tex/brown_mud_leaves_01/diff.jpg', { srgb: true });
    const moss = A.texture('tex/concrete_moss/diff.jpg', { srgb: true });
    const og = this.ctx.overgrowth;
    const u = {
      uOver: { value: og.texture }, uOverRect: { value: new THREE.Vector3(og.x0, og.z0, og.extent) },
      uGrassMap: { value: grass }, uDirtMap: { value: dirt }, uMossMap2: { value: moss }, uGrassAmt: { value: amount },
    };
    return {
      key: 'ground',
      def: { kind: 'ground', grassAmt: amount },
      fn: (shader) => {
        Object.assign(shader.uniforms, u);
        injectWorldVaryings(shader);
        shader.fragmentShader = shader.fragmentShader
          .replace('#include <common>', '#include <common>\n' + GROUND_PARS)
          .replace('#include <map_fragment>', '#include <map_fragment>\n' + GROUND_COLOR)
          .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n' + GROUND_ROUGH)
          .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + GROUND_NORMAL);
      },
    };
  }

  add(geo, mat, cast) {
    const m = new THREE.Mesh(geo, mat);
    m.receiveShadow = true;
    m.castShadow = cast;
    m.matrixAutoUpdate = false;
    this.ctx.group.add(m);
    return m;
  }

  markings() {
    const paint = createPaintTexture();
    this.ctx.generatedTextures.paint = paint;
    const mat = new THREE.MeshStandardMaterial({ color: 0xffffff, alphaMap: paint, alphaTest: 0.35, roughness: 0.75, vertexColors: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    mat.userData.def = { kind: 'marking' };
    this.ctx.materials.register(mat, [this.ctx.materials.weatherPatch({ moss: 0.4, grime: 0.6 })]);
    const mb = new MeshBuilder();
    const white = new THREE.Color(0.85, 0.84, 0.8), yellow = new THREE.Color(0.85, 0.65, 0.2);
    const up = new THREE.Vector3(0, 1, 0);
    const rect = (x0, z0, x1, z1, c) => mb.quad(new THREE.Vector3(x0, 0.01, z1), new THREE.Vector3(x1, 0.01, z1), new THREE.Vector3(x1, 0.01, z0), new THREE.Vector3(x0, 0.01, z0), up, [x0 * 0.25, z1 * 0.25, x1 * 0.25, z1 * 0.25, x1 * 0.25, z0 * 0.25, x0 * 0.25, z0 * 0.25], c);
    const av = STREETS[0];
    // avenue: double yellow centre, dashed lanes
    for (let z = av.z0 + 2; z < av.z1 - 2; z += 0.5) {
      const z2 = Math.min(z + 0.5, av.z1 - 2);
      if (z > 58 && z < 74) continue;
      rect(-0.22, z, -0.1, z2, yellow); rect(0.1, z, 0.22, z2, yellow);
    }
    for (const lx of [-4.25, 4.25]) for (let z = av.z0 + 3; z < av.z1 - 3; z += 9) {
      if (z > 56 && z < 74) continue;
      rect(lx - 0.07, z, lx + 0.07, z + 3, white);
    }
    // crossings
    const zebra = (x0, x1, z0, z1, alongX) => {
      if (alongX) for (let x = x0; x < x1; x += 1.0) rect(x, z0, x + 0.5, z1, white);
      else for (let z = z0; z < z1; z += 1.0) rect(x0, z, x1, z + 0.5, white);
    };
    zebra(-8.5, 8.5, 54, 57.5, true);
    zebra(-8.5, 8.5, 74.5, 78, true);
    zebra(-8.5, 8.5, -30, -27, true);
    zebra(13, 16.5, 16.5, 22.5, false);
    // narrow streets centre dashes
    for (const s of STREETS.filter((s) => s.kind === 'narrow')) {
      if (s.axis === 'z') { const cx = (s.x0 + s.x1) / 2; for (let z = s.z0 + 2; z < s.z1 - 14; z += 6) rect(cx - 0.06, z, cx + 0.06, z + 2.5, white); }
      else { const cz = (s.z0 + s.z1) / 2; for (let x = s.x0 + 16; x < s.x1 - 16; x += 6) { if (Math.abs(x) < 16) continue; rect(x, cz - 0.06, x + 2.5, cz + 0.06, white); } }
    }
    const mesh = this.add(mb.build(), mat, false);
    mesh.renderOrder = 1;
  }

  canal() {
    const M = this.ctx.materials;
    const C = CANAL;
    const wallMat = M.pbr('concrete_wall_008', { vertexColors: true, antiTile: true, weather: { moss: 0.9, grime: 1.0, mossHeight: 1.0, groundY: C.water, wetLevel: C.water + 0.4 } });
    const bedMat = M.pbr('rubble', { weather: false });
    const mb = new MeshBuilder();
    const bed = new MeshBuilder();
    const c = new THREE.Color(0.86, 0.85, 0.82);
    const X0 = -CANAL_X, X1 = CANAL_E;
    const run = 1.6; // horizontal run of the sloped wall
    // south wall (faces -z, i.e. towards the canal), north wall (faces +z)
    const sTop = C.zTop1, nTop = C.zTop0;
    const slopeN = new THREE.Vector3(0, run, -(0 - C.bottom)).normalize();
    // south wall: from (z=sTop, y=0) down to (z=sTop-run, y=bottom)
    const ns = new THREE.Vector3(0, run, -(-C.bottom)).normalize().multiply(new THREE.Vector3(1, 1, 1));
    ns.set(0, run / Math.hypot(run, C.bottom), -(-C.bottom) / Math.hypot(run, C.bottom));
    ns.set(0, run, C.bottom).normalize(); // z component negative -> faces -z
    const nn = new THREE.Vector3(0, run, -C.bottom).normalize(); // faces +z
    void slopeN;
    const seg = 40;
    for (let x = X0; x < X1; x += seg) {
      const xa = x, xb = Math.min(x + seg, X1);
      const L = Math.hypot(run, C.bottom);
      mb.quadAuto(new THREE.Vector3(xa, C.bottom, sTop - run), new THREE.Vector3(xb, C.bottom, sTop - run), new THREE.Vector3(xb, 0, sTop), new THREE.Vector3(xa, 0, sTop), ns, [xa, 0, xb, 0, xb, L, xa, L], c);
      mb.quadAuto(new THREE.Vector3(xa, C.bottom, nTop + run), new THREE.Vector3(xa, 0, nTop), new THREE.Vector3(xb, 0, nTop), new THREE.Vector3(xb, C.bottom, nTop + run), nn, [xa, 0, xa, L, xb, L, xb, 0], c);
      bed.quad(new THREE.Vector3(xa, C.bottom, sTop - run), new THREE.Vector3(xb, C.bottom, sTop - run), new THREE.Vector3(xb, C.bottom, nTop + run), new THREE.Vector3(xa, C.bottom, nTop + run), new THREE.Vector3(0, 1, 0), [xa, sTop, xb, sTop, xb, nTop, xa, nTop]);
      // walkway beyond the play area (continues visually)
      if (xb <= GX0 || xa >= GX1) {
        for (const [z0, z1] of [C.walkS, C.walkN]) {
          const y = CURB;
          mb.quad(new THREE.Vector3(xa, y, z1), new THREE.Vector3(xb, y, z1), new THREE.Vector3(xb, y, z0), new THREE.Vector3(xa, y, z0), new THREE.Vector3(0, 1, 0), [xa, z1, xb, z1, xb, z0, xa, z0], c);
        }
      }
    }
    // coping along both edges
    const trim = new MeshBuilder();
    for (let x = X0; x < X1; x += seg) {
      const sl = Math.min(seg, X1 - x);
      for (const [z, s] of [[sTop + 0.2, 1], [nTop - 0.2, -1]]) {
        trim.box(new THREE.Matrix4().makeTranslation(x + sl / 2, 0.22, z), sl, 0.45, 0.42, c.clone().multiplyScalar(0.95), { faces: 'py pz nz' });
        void s;
      }
    }
    this.add(mb.build(), wallMat, true);
    this.add(trim.build(), wallMat, true);
    this.add(bed.build(), bedMat, false);

    // water
    const wn = this.ctx.assets.texture('misc/waternormals.jpg');
    const water = new THREE.MeshStandardMaterial({ color: new THREE.Color(0.035, 0.05, 0.035), roughness: 0.04, metalness: 0, normalMap: wn, normalScale: new THREE.Vector2(0.35, 0.35), envMapIntensity: 0.75 });
    M.register(water, [{
      key: 'water',
      fn: (shader) => {
        shader.uniforms.uTime = globalUniforms.uTime;
        injectWorldVaryings(shader);
        shader.fragmentShader = shader.fragmentShader
          .replace('#include <common>', '#include <common>\n' + WATER_PARS)
          .replace('#include <normal_fragment_maps>', WATER_NORMAL);
      },
    }]);
    const wg = new THREE.PlaneGeometry(X1 - X0, sTop - nTop).rotateX(-Math.PI / 2).translate((X0 + X1) / 2, C.water, (sTop + nTop) / 2);
    const wm = new THREE.Mesh(wg, water);
    wm.receiveShadow = true;
    this.ctx.group.add(wm);
    this.ctx.water = wm;

    // collision: the sloped walls (so nobody slips inside them) and the bed
    // the plates' length (local Y) must follow the wall face: about 16 degrees off vertical. This used atan2(depth, run)
    // (~74 degrees), which laid them almost flat as invisible shelves 2-3.5 m down, reaching 3 m into the canal
    const L = Math.hypot(run, -C.bottom), ang = Math.atan2(run, -C.bottom);
    for (const [zc, sgn] of [[sTop - run / 2, 1], [nTop + run / 2, -1]]) {
      const m = new THREE.Matrix4().compose(new THREE.Vector3((X0 + X1) / 2, C.bottom / 2, zc + sgn * 0.25),
        new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), sgn * ang), new THREE.Vector3(1, 1, 1));
      this.ctx.obbs.push({ m, size: new THREE.Vector3(X1 - X0, L, 0.5) });
    }
    this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(X0, C.bottom - 2, nTop), new THREE.Vector3(X1, C.bottom, sTop)));

    this.pipes();
    this.bridges();
    this.railings();
    this.stairs(wallMat);
    this.outfalls();
    this.canalLife();
  }

  /** Concrete steps running down along the wall into the water, with a rusty handrail. */
  stairs(wallMat) {
    const C = CANAL;
    const mb = new MeshBuilder();
    const rail = new MeshBuilder();
    const conc = new THREE.Color(0.8, 0.79, 0.76);
    const rc = new THREE.Color(0.45, 0.4, 0.36);
    const rise = 0.18, tread = 0.32, W = 1.7;
    const D = -C.bottom, N = Math.ceil(D / rise);
    // the canal walls lean: their face moves RUN metres into the canal over the full depth. Each step sits against
    // the wall at its own height, so the flight angles slightly away from the wall as it goes down (it used to run
    // along the top edge and the lower half ended up buried inside the sloped wall and its collider)
    const RUN = 1.6;
    for (const s of CANAL_STAIRS) {
      const sgn = s.wall === 'S' ? -1 : 1; // direction from the wall into the canal
      const zTop = s.wall === 'S' ? C.zTop1 : C.zTop0;
      const zWall = (y) => zTop + sgn * RUN * Math.min(1, Math.max(0, -y / -C.bottom));
      // walking line 25 cm clear of the wall's collider; the steps themselves reach back to the wall face
      const zAt = (y) => zWall(y) + sgn * (W / 2 + 0.31);
      const BACK = 0.3;
      for (let i = 0; i < N; i++) {
        const top = -(i + 1) * rise + 0.15;
        const x0 = s.x + i * tread;
        const zc = zAt(top);
        mb.box(new THREE.Matrix4().makeTranslation(x0 + tread / 2, (top + C.bottom) / 2, zc - sgn * BACK / 2), tread, top - C.bottom, W + BACK, conc.clone().multiplyScalar(0.92 + (i % 3) * 0.03), { faces: 'py px nx pz nz' });
      }
      // landing at the top, level with the walkway, bridging from the wall edge to the first step
      const zFar = zAt(0) + sgn * (W / 2), zLo = Math.min(zTop, zFar), zHi = Math.max(zTop, zFar);
      mb.box(new THREE.Matrix4().makeTranslation(s.x - 0.65, 0.0, (zLo + zHi) / 2), 1.3, 0.3, zHi - zLo, conc, { faces: 'py px nx pz nz' });
      this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(s.x - 1.3, -0.15, zLo), new THREE.Vector3(s.x + 0.02, 0.15, zHi)));
      // landing at the bottom and the handrail on the canal side
      const xEnd = s.x + N * tread;
      const zBot = zAt(C.bottom);
      mb.box(new THREE.Matrix4().makeTranslation(xEnd + 0.8, C.bottom + 0.1, zBot - sgn * BACK / 2), 1.6, 0.2, W + BACK, conc, { faces: 'py px nx pz nz' });
      const railZ = (y) => zAt(y) + sgn * (W / 2 - 0.08);
      for (let i = 0; i <= N; i += 4) {
        const x = s.x + i * tread, y = -i * rise + 0.15;
        rail.box(new THREE.Matrix4().makeTranslation(x, y + 0.5, railZ(y)), 0.05, 1.0, 0.05, rc);
      }
      // the flight as a straight 3D line from the top nosing to the bottom one
      const p0 = new THREE.Vector3(s.x, 0.15, zAt(0.15 - rise)), p1 = new THREE.Vector3(xEnd, 0.15 - N * rise, zAt(0.15 - N * rise));
      const ex = p1.clone().sub(p0).normalize();
      const ez = ex.clone().cross(new THREE.Vector3(0, 1, 0)).normalize();
      const ey = ez.clone().cross(ex).normalize();
      const len = p0.distanceTo(p1);
      const along = (centre) => new THREE.Matrix4().makeBasis(ex, ey, ez).setPosition(centre);
      const mid = p0.clone().add(p1).multiplyScalar(0.5);
      const off = new THREE.Vector3(0, 0, sgn * (W / 2 - 0.08));
      rail.box(along(mid.clone().add(off).add(new THREE.Vector3(0, 1.0, 0))), len, 0.05, 0.05, rc);
      // ramp collider through the step nosings (walkable slope) and a rail collider on the canal side
      this.ctx.obbs.push({ m: along(mid.clone().addScaledVector(ey, -0.1)), size: new THREE.Vector3(len + 0.6, 0.2, W - 0.1) });
      this.ctx.obbs.push({ m: along(mid.clone().add(off).add(new THREE.Vector3(0, 0.5, 0))), size: new THREE.Vector3(len, 1.0, 0.1) });
      // the landing is walkable too (it is under the waterline: wade out from it)
      this.ctx.obbs.push({ m: new THREE.Matrix4().makeTranslation(xEnd + 0.8, C.bottom + 0.1, zBot), size: new THREE.Vector3(1.6, 0.2, W) });
    }
    this.add(mb.build(), wallMat, true);
    this.add(rail.build(), this.ctx.materials.pbr('rust_coarse_01', { vertexColors: true, weather: { moss: 0.2, grime: 0.6 } }), true);
  }

  /** Rusty drain pipes sticking out of the walls, with an algae stain running down to the water. */
  outfalls() {
    const C = CANAL;
    const pipe = new MeshBuilder();
    const stain = new MeshBuilder();
    const cyl = new THREE.CylinderGeometry(1, 1, 1, 20, 1, true);
    const lip = new THREE.CylinderGeometry(1, 1, 1, 20, 1, false);
    const run = 1.6;
    for (const o of OUTFALLS) {
      const sgn = o.wall === 'S' ? -1 : 1;
      const zw = o.wall === 'S' ? C.zTop1 : C.zTop0;
      const y = -2.6, zAtY = zw + sgn * run * (-y / -C.bottom);
      const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), Math.PI / 2);
      const r = 0.45;
      pipe.geometry(this.scaledUV(cyl, 1.2, r), new THREE.Matrix4().compose(new THREE.Vector3(o.x, y, zAtY + sgn * 0.3), q, new THREE.Vector3(r, 1.2, r)), new THREE.Color(0.7, 0.6, 0.5));
      pipe.geometry(lip, new THREE.Matrix4().compose(new THREE.Vector3(o.x, y, zAtY + sgn * 0.88), q, new THREE.Vector3(r * 1.15, 0.08, r * 1.15)), new THREE.Color(0.55, 0.48, 0.42));
      // dark streak on the sloped wall from the pipe down to the waterline
      const n = new THREE.Vector3(0, run, sgn * -C.bottom).normalize();
      const off = n.clone().multiplyScalar(0.02);
      const za = zAtY, zb = zw + sgn * run * ((C.water - 0) / C.bottom);
      const w0 = 0.5, w1 = 1.1;
      stain.quad(new THREE.Vector3(o.x - w1, C.water, zb).add(off), new THREE.Vector3(o.x + w1, C.water, zb).add(off),
        new THREE.Vector3(o.x + w0, y, za).add(off), new THREE.Vector3(o.x - w0, y, za).add(off), n, [0, 0, 1, 0, 1, 1, 0, 1], new THREE.Color(0.16, 0.2, 0.1));
      // drain grate collision so the pipe can be stood on
      this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(o.x - r, y - r, Math.min(zAtY, zAtY + sgn * 0.9)), new THREE.Vector3(o.x + r, y + r, Math.max(zAtY, zAtY + sgn * 0.9))));
    }
    const M = this.ctx.materials;
    const pm = M.pbr('rust_coarse_01', { vertexColors: true, side: THREE.DoubleSide, weather: { moss: 0.6, grime: 1 } });
    pm.userData.def.double = true; // open pipe ends: the inside must render
    this.add(pipe.build(), pm, true);
    const sm = new THREE.MeshStandardMaterial({ roughness: 0.4, vertexColors: true, polygonOffset: true, polygonOffsetFactor: -2 });
    sm.userData.def = { kind: 'plain', vertexColors: true, roughness: 0.35, color: 0xffffff };
    M.register(sm, []);
    this.add(stain.build(), sm, false);
  }

  /**
   * What lives in and floats on the canal: reeds at the foot of the walls, lily pad colonies with a few
   * flowers, and garbage caught against the walls, the pipes and the bridge piers.
   */
  canalLife() {
    const C = CANAL;
    const rng = new RNG(4242);
    const inst = this.ctx.instancer;
    const footS = C.zTop1 - 1.6, footN = C.zTop0 + 1.6; // where the sloped walls meet the bed
    const depth = C.water - C.bottom;
    const m4 = (x, y, z, rx, ry, rz, s) => new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz, 'YXZ')), new THREE.Vector3(s, s, s));
    // reeds: clusters standing in the shallows along both walls
    const reeds = ['grassTallA', 'grassTallB', 'weedA', 'weedB'].filter((n) => inst.has(n));
    for (let x = -300; x < 300; x += rng.range(5, 14)) {
      if (Math.abs(x) < 16 || (x > 78 && x < 88)) continue;
      const foot = rng.chance(0.5) ? footS : footN, side = foot === footS ? -1 : 1;
      for (let i = 0, n = Math.floor(rng.range(4, 14)); i < n; i++) {
        const name = rng.pick(reeds), t = inst.get(name);
        const h = depth + rng.range(0.7, 1.7);
        const s = h / Math.max(0.3, t.size.y);
        inst.add(name, m4(x + rng.range(-2.5, 2.5), C.bottom, foot + side * rng.range(0.1, 1.8), rng.range(-0.08, 0.08), rng.next() * 6.28, rng.range(-0.08, 0.08), s));
      }
    }
    // lily pads: generated mesh (pads + flowers) with its own texture
    const pads = new MeshBuilder();
    const up = new THREE.Vector3(0, 1, 0);
    const pad = (cx, cz, r, rot) => {
      const seg = 18, notch = 0.32;
      const y = C.water + 0.012 + rng.next() * 0.006;
      const c = new THREE.Color(1, 1, 1).multiplyScalar(rng.range(0.75, 1.05));
      for (let i = 0; i < seg; i++) {
        const a0 = notch / 2 + (i / seg) * (Math.PI * 2 - notch), a1 = notch / 2 + ((i + 1) / seg) * (Math.PI * 2 - notch);
        const p = (a, rr) => new THREE.Vector3(cx + Math.cos(a + rot) * rr, y + (rr / r) * 0.025, cz + Math.sin(a + rot) * rr);
        const uv = (a, rr) => [0.25 + Math.cos(a) * 0.24 * rr / r, 0.5 + Math.sin(a) * 0.48 * rr / r];
        const ctr = new THREE.Vector3(cx, y, cz);
        pads.quad(ctr, ctr, p(a1, r), p(a0, r), up, [0.25, 0.5, 0.25, 0.5, ...uv(a1, r), ...uv(a0, r)], c);
      }
    };
    const flower = (cx, cz) => {
      const y = C.water + 0.03;
      const c = rng.chance(0.6) ? new THREE.Color(1, 1, 1) : new THREE.Color(1, 0.75, 0.85);
      for (let ring = 0; ring < 2; ring++) for (let i = 0; i < 8; i++) {
        const a = (i / 8) * Math.PI * 2 + ring * 0.4, len = ring ? 0.09 : 0.13, lift = ring ? 0.09 : 0.05;
        const dir = new THREE.Vector3(Math.cos(a), 0, Math.sin(a)), side = new THREE.Vector3(-dir.z, 0, dir.x).multiplyScalar(0.03);
        const base = new THREE.Vector3(cx, y, cz), tip = base.clone().addScaledVector(dir, len).add(new THREE.Vector3(0, lift, 0));
        const n = new THREE.Vector3(0, 1, 0);
        pads.quad(base.clone().sub(side), base.clone().add(side), tip.clone().add(side), tip.clone().sub(side), n, [0.55, 0.1, 0.95, 0.1, 0.95, 0.9, 0.55, 0.9], c);
      }
    };
    for (let k = 0; k < 70; k++) {
      const x = rng.range(-290, 290);
      if (Math.abs(x) < 15 || (x > 78 && x < 88)) continue;
      // colonies cling to the calm water near the walls
      const nearN = rng.chance(0.5);
      const z0 = nearN ? footN + rng.range(0.5, 4) : footS - rng.range(0.5, 4);
      const R = rng.range(1.2, 4.5);
      for (let i = 0, n = Math.floor(R * R * 3); i < n; i++) {
        const a = rng.next() * 6.28, d = Math.sqrt(rng.next()) * R;
        const cx = x + Math.cos(a) * d * 1.6, cz = z0 + Math.sin(a) * d * 0.6;
        if (cz < footN + 0.2 || cz > footS - 0.2) continue;
        pad(cx, cz, rng.range(0.14, 0.38), rng.next() * 6.28);
        if (rng.chance(0.06)) flower(cx + rng.range(-0.1, 0.1), cz + rng.range(-0.1, 0.1));
      }
    }
    const lilyMat = new THREE.MeshStandardMaterial({ map: this.lilyTexture(), vertexColors: true, roughness: 0.5, side: THREE.DoubleSide });
    lilyMat.userData.def = { kind: 'lily' };
    this.ctx.materials.register(lilyMat, []);
    this.add(pads.build(), lilyMat, false);
    this.ctx.lilyMat = lilyMat;

    // floating garbage: caught against the walls, the pipes and drifting in slicks
    const junk = [['trashbag', 5, -0.18], ['cardbox', 2, -0.12], ['pcrate', 2, -0.12], ['tyre', 2, -0.05], ['barrel2', 1, -0.3]].filter(([n]) => inst.has(n));
    const pipeZ = [C.zTop1 - 3.0 - 1.2, C.zTop1 - 5.4 - 1.2, C.zTop1 - 7.4 - 0.8];
    for (let k = 0; k < 120; k++) {
      const x = rng.range(-300, 300);
      if (Math.abs(x) < 14 || (x > 78 && x < 88)) continue;
      const zc = rng.weighted([[footN + 0.6, 3], [footS - 0.6, 2], [rng.pick(pipeZ), 3], [rng.range(footN + 2, footS - 9), 2]]);
      for (let i = 0, n = Math.floor(rng.range(1, 6)); i < n; i++) {
        const [name, , dy] = rng.weighted(junk.map((j) => [j, j[1]]));
        const t = inst.get(name);
        const px = x + rng.range(-1.5, 1.5), pz = zc + rng.range(-0.6, 0.6);
        let rx = rng.range(-0.35, 0.35), rz = rng.range(-0.35, 0.35);
        if (name === 'barrel2') rz = Math.PI / 2 + rng.range(-0.2, 0.2);
        if (name === 'tyre') { rx = rng.range(-0.15, 0.15); rz = rng.range(-0.15, 0.15); }
        const s = rng.range(0.85, 1.1);
        // sink each piece so roughly its lower third is under water
        const sink = name === 'barrel2' ? -(t.size.x * s) / 2 * 0.6 : dy - t.size.y * s * 0.2;
        inst.add(name, m4(px, C.water + sink, pz, rx, rng.next() * 6.28, rz, s));
      }
    }
  }

  lilyTexture() {
    const cv = document.createElement('canvas');
    cv.width = 1024; cv.height = 512;
    const g = cv.getContext('2d');
    const rng = new RNG(31);
    g.clearRect(0, 0, 1024, 512);
    // pad (left half): waxy green disc with radial veins and yellowed, nibbled edges
    const cx = 256, cy = 256, R = 250;
    const grd = g.createRadialGradient(cx, cy, 10, cx, cy, R);
    grd.addColorStop(0, '#5f7f2c'); grd.addColorStop(0.7, '#4c6d23'); grd.addColorStop(0.93, '#6b7430'); grd.addColorStop(1, '#8a6a33');
    g.fillStyle = grd; g.beginPath(); g.arc(cx, cy, R, 0, Math.PI * 2); g.fill();
    g.strokeStyle = 'rgba(150,175,90,0.45)'; g.lineWidth = 3;
    for (let i = 0; i < 26; i++) { const a = (i / 26) * Math.PI * 2; g.beginPath(); g.moveTo(cx, cy); g.lineTo(cx + Math.cos(a) * R * 0.95, cy + Math.sin(a) * R * 0.95); g.stroke(); }
    for (let i = 0; i < 40; i++) {
      g.fillStyle = rng.chance(0.5) ? 'rgba(120,90,40,0.35)' : 'rgba(40,60,20,0.3)';
      g.beginPath(); g.arc(cx + rng.range(-R, R) * 0.8, cy + rng.range(-R, R) * 0.8, rng.range(4, 26), 0, 6.28); g.fill();
    }
    // petals (right half): white to soft pink with a yellow base
    const pg = g.createLinearGradient(560, 0, 980, 0);
    pg.addColorStop(0, '#e8d27a'); pg.addColorStop(0.25, '#f7f2ea'); pg.addColorStop(1, '#f4e6ea');
    g.fillStyle = pg; g.beginPath(); g.ellipse(770, 256, 210, 200, 0, 0, Math.PI * 2); g.fill();
    const t = new THREE.CanvasTexture(cv);
    t.colorSpace = THREE.SRGBColorSpace;
    this.ctx.generatedTextures.lily = t;
    return t;
  }

  pipes() {
    const M = this.ctx.materials;
    const pipeMat = M.pbr('rusty_metal_02', { vertexColors: true, roughness: 0.9, weather: { moss: 0.7, grime: 1.0, groundY: CANAL.water, mossHeight: 0.9, wetLevel: CANAL.water + 0.25 } });
    const mb = new MeshBuilder();
    const supp = new MeshBuilder();
    const C = CANAL;
    const defs = [
      { z: C.zTop1 - 3.0, r: 1.0, y: C.water + 0.55 },
      { z: C.zTop1 - 5.4, r: 1.0, y: C.water + 0.55 },
      { z: C.zTop1 - 7.4, r: 0.65, y: C.water + 0.35 },
    ];
    const cyl = new THREE.CylinderGeometry(1, 1, 1, 28, 1, true).rotateZ(Math.PI / 2);
    const ring = new THREE.CylinderGeometry(1, 1, 1, 28, 1, false).rotateZ(Math.PI / 2);
    const rng = this.rng;
    const bolts = new MeshBuilder();
    const X = CANAL_X - 20, XE = CANAL_E - 2;
    // the pipe nearest the south wall is cut where a stairway comes down to the water (the stairs and their
    // walkable ramp used to run straight through it)
    const flight = Math.ceil(-C.bottom / 0.18) * 0.32;
    const stairGaps = CANAL_STAIRS.filter((s) => s.wall === 'S').map((s) => [s.x - 1.5, s.x + flight + 3.0]);
    const capGeo = new THREE.CylinderGeometry(1, 1, 1, 28, 1, false).rotateZ(Math.PI / 2);
    for (const d of defs) {
      const L = 12;
      const gaps = d === defs[0] ? stairGaps : [];
      const cut = (x) => gaps.some(([a, b]) => x + L > a && x < b);
      const runs = [];
      for (let x = -X; x < XE - L; x += L) {
        if (cut(x)) {
          // open, rusted pipe ends either side of the gap
          if (!cut(x - L)) mb.geometry(capGeo, new THREE.Matrix4().compose(new THREE.Vector3(x - 0.05, d.y, d.z), new THREE.Quaternion(), new THREE.Vector3(0.1, d.r * 1.25, d.r * 1.25)), new THREE.Color(0.3, 0.24, 0.2));
          if (!cut(x + L)) mb.geometry(capGeo, new THREE.Matrix4().compose(new THREE.Vector3(x + L + 0.05, d.y, d.z), new THREE.Quaternion(), new THREE.Vector3(0.1, d.r * 1.25, d.r * 1.25)), new THREE.Color(0.3, 0.24, 0.2));
          continue;
        }
        if (runs.length && runs[runs.length - 1][1] === x) runs[runs.length - 1][1] = x + L; else runs.push([x, x + L]);
        // old painted steel: grey-green or brown paint, darker where it rusted through
        const paint = rng.chance(0.5) ? new THREE.Color(0.42, 0.45, 0.4) : new THREE.Color(0.48, 0.38, 0.3);
        const tint = paint.multiplyScalar(rng.range(0.75, 1.0));
        const m = new THREE.Matrix4().compose(new THREE.Vector3(x + L / 2, d.y, d.z), new THREE.Quaternion(), new THREE.Vector3(L, d.r, d.r));
        mb.geometry(this.scaledUV(cyl, L, d.r), m, tint);
        // bolted flange joint: two collars and a ring of bolt heads
        for (const dx of [-0.07, 0.07]) {
          const mr = new THREE.Matrix4().compose(new THREE.Vector3(x + dx, d.y, d.z), new THREE.Quaternion(), new THREE.Vector3(0.12, d.r * 1.2, d.r * 1.2));
          mb.geometry(ring, mr, tint.clone().multiplyScalar(0.8));
        }
        for (let b = 0; b < 12; b++) {
          const a = (b / 12) * Math.PI * 2;
          bolts.box(new THREE.Matrix4().makeTranslation(x, d.y + Math.cos(a) * d.r * 1.1, d.z + Math.sin(a) * d.r * 1.1), 0.36, 0.07, 0.07, new THREE.Color(0.35, 0.3, 0.26));
        }
        // concrete saddle
        supp.box(new THREE.Matrix4().makeTranslation(x + L / 2, (C.bottom + d.y) / 2 - d.r * 0.3, d.z), 0.8, d.y - C.bottom - d.r * 0.4, d.r * 2.2, new THREE.Color(0.8, 0.8, 0.78), { faces: 'px nx pz nz py' });
      }
      // the pipes can be walked along (one collider per uncut run)
      for (const [a, b] of runs) this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(a, d.y - d.r * 0.9, d.z - d.r * 0.8), new THREE.Vector3(b, d.y + d.r * 0.9, d.z + d.r * 0.8)));
    }
    this.add(mb.build(), pipeMat, true);
    this.add(bolts.build(), M.pbr('rust_coarse_01', { vertexColors: true, weather: { moss: 0.3, grime: 0.8 } }), true);
    this.add(supp.build(), M.pbr('dirty_concrete', { vertexColors: true, weather: { moss: 1, grime: 0.5, groundY: C.water, wetLevel: C.water + 0.3 } }), true);
  }

  scaledUV(g, L, r) {
    const c = g.clone();
    const uv = c.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * Math.PI * 2 * r, uv.getY(i) * L);
    return c;
  }

  bridges() {
    const M = this.ctx.materials;
    const C = CANAL;
    const deck = new MeshBuilder();
    const conc = new THREE.Color(0.82, 0.81, 0.78);
    // main avenue bridge: deck slab under the road grid (the road surface comes from the street grid)
    const zc = (C.zTop0 + C.zTop1) / 2, span = C.zTop1 - C.zTop0 + 2;
    deck.box(new THREE.Matrix4().makeTranslation(0, -0.75, zc), BRIDGE.x1 - BRIDGE.x0, 1.5, span, conc, { faces: 'px nx ny' });
    // girders and piers
    for (const x of [-9, -3, 3, 9]) deck.box(new THREE.Matrix4().makeTranslation(x, -1.9, zc), 0.8, 1.0, span, conc.clone().multiplyScalar(0.9), { faces: 'px nx ny' });
    for (const z of [zc - 5, zc + 5]) deck.box(new THREE.Matrix4().makeTranslation(0, (C.bottom - 2.4) / 2, z), 22, -C.bottom - 2.4 + 0.1, 1.4, conc.clone().multiplyScalar(0.85), { faces: 'px nx pz nz' });
    // parapets
    for (const x of [BRIDGE.x0 + 0.2, BRIDGE.x1 - 0.2]) deck.box(new THREE.Matrix4().makeTranslation(x, CURB + 0.55, zc), 0.4, 1.1, span - 2, conc, { faces: 'px nx py pz nz' });
    this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(BRIDGE.x0 - 0.2, 0, C.zTop0), new THREE.Vector3(BRIDGE.x0 + 0.4, 1.4, C.zTop1)));
    this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(BRIDGE.x1 - 0.4, 0, C.zTop0), new THREE.Vector3(BRIDGE.x1 + 0.2, 1.4, C.zTop1)));

    // footbridge (steel truss) carrying the east street across
    const steel = new MeshBuilder();
    const fx0 = FOOTBRIDGE.x0, fx1 = FOOTBRIDGE.x1, fxc = (fx0 + fx1) / 2;
    const fw = fx1 - fx0;
    const sc = new THREE.Color(0.32, 0.38, 0.34);
    deck.box(new THREE.Matrix4().makeTranslation(fxc, CURB - 0.2, zc), fw, 0.4, span, conc, { faces: 'py px nx ny' });
    for (const x of [fx0 + 0.1, fx1 - 0.1]) {
      steel.box(new THREE.Matrix4().makeTranslation(x, 1.2, zc), 0.2, 0.18, span, sc);
      steel.box(new THREE.Matrix4().makeTranslation(x, 2.6, zc), 0.25, 0.25, span, sc);
      for (let z = C.zTop0 - 1; z <= C.zTop1 + 1; z += 2.4) {
        steel.box(new THREE.Matrix4().makeTranslation(x, 1.4, z), 0.16, 2.5, 0.16, sc);
        const m = new THREE.Matrix4().makeTranslation(x, 1.4, z + 1.2).multiply(new THREE.Matrix4().makeRotationX(Math.atan2(2.4, 2.5)));
        steel.box(m, 0.1, 3.4, 0.1, sc);
      }
      this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(x - 0.2, 0, C.zTop0), new THREE.Vector3(x + 0.2, 2.8, C.zTop1)));
    }
    for (let z = C.zTop0 - 1; z <= C.zTop1 + 1; z += 4.8) steel.box(new THREE.Matrix4().makeTranslation(fxc, 2.7, z), fw, 0.14, 0.14, sc);
    this.ctx.footbridgeDeck = new THREE.Box3(new THREE.Vector3(fx0, -0.4, C.zTop0 - 1), new THREE.Vector3(fx1, CURB, C.zTop1 + 1));
    this.add(deck.build(), M.pbr('concrete_wall_008', { vertexColors: true, weather: { moss: 0.7, grime: 1, groundY: C.water } }), true);
    this.add(steel.build(), M.pbr('green_metal_rust', { vertexColors: true, weather: { moss: 0.2, grime: 0.7 } }), true);
  }

  railings() {
    const M = this.ctx.materials;
    const C = CANAL;
    const mb = new MeshBuilder();
    const col = new THREE.Color(0.55, 0.62, 0.56);
    const rng = this.rng;
    for (const [z, wall] of [[C.zTop1 + 0.25, 'S'], [C.zTop0 - 0.25, 'N']]) {
      const gaps = [[BRIDGE.x0, BRIDGE.x1], [FOOTBRIDGE.x0, FOOTBRIDGE.x1]];
      for (const s of CANAL_STAIRS) if (s.wall === wall) gaps.push([s.x - 1.4, s.x + 0.6]);
      gaps.sort((a, b) => a[0] - b[0]);
      for (let x = -CANAL_X; x < CANAL_E; x += 2) {
        const xm = x + 1;
        if (gaps.some(([a, b]) => xm > a - 0.5 && xm < b + 0.5)) continue;
        const bent = rng.chance(0.03);
        const c = col.clone().multiplyScalar(rng.range(0.85, 1.1));
        mb.box(new THREE.Matrix4().makeTranslation(x, 0.45 + 0.55, z), 0.06, 1.1, 0.06, c);
        if (bent) continue;
        mb.box(new THREE.Matrix4().makeTranslation(xm, 0.45 + 1.05, z), 2, 0.05, 0.06, c, { faces: 'py ny pz nz' });
        mb.box(new THREE.Matrix4().makeTranslation(xm, 0.45 + 0.6, z), 2, 0.04, 0.04, c, { faces: 'py ny pz nz' });
      }
      // colliders (segments between gaps)
      const edges = [-CANAL_X, ...gaps.flat(), CANAL_E];
      for (let i = 0; i < edges.length; i += 2) {
        this.ctx.colliders.push(new THREE.Box3(new THREE.Vector3(edges[i], 0, z - 0.3), new THREE.Vector3(edges[i + 1], 1.6, z + 0.3)));
      }
    }
    this.add(mb.build(), M.pbr('green_metal_rust', { vertexColors: true, weather: { moss: 0.3, grime: 0.6 } }), true);
  }
}

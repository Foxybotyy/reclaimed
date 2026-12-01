import * as THREE from 'three';
import { Frame } from '../util/geo.js';
import { RNG } from '../util/rng.js';

// Walk-in buildings: every floor gets a slab, a scissor stair core that runs all the way to the roof, partition
// walls with doorways and abandoned furniture. Collision is built from boxes that leave the doors, the stair
// well and the roof hatch open (the solid lot collider is not used for these buildings).

const UP = new THREE.Vector3(0, 1, 0);
const SLAB = 0.25;
const RISE = 0.175, TREAD = 0.28, FLIGHT_W = 1.25, LANDING = 1.3, STAIR_T = 0.25;
const WALL_T = 0.12, DOOR_W = 0.95, DOOR_H = 2.1;

const WALL_TINTS = [[0.92, 0.9, 0.84], [0.82, 0.88, 0.84], [0.9, 0.82, 0.76], [0.78, 0.84, 0.9], [0.95, 0.92, 0.78], [0.86, 0.8, 0.86], [0.8, 0.8, 0.78]];

// what a room can be furnished as: [template, weight, placement] where placement is 'wall' (back against a wall),
// 'centre' (free standing) or 'hang' (on a wall at eye height)
const ROOMS = {
  living: [['f_sofa', 3, 'wall'], ['f_sofa2', 2, 'wall'], ['f_arm', 3, 'wall'], ['f_ctable', 3, 'centre'], ['f_tv', 2, 'wall'], ['f_bookshelf', 2, 'wall'],
    ['f_pshelves', 1, 'wall'], ['f_side', 2, 'wall'], ['f_frame', 2, 'hang'], ['f_clock', 1, 'hang'], ['f_pchair', 1, 'centre']],
  bedroom: [['f_bed', 5, 'wall'], ['f_night', 3, 'wall'], ['f_drawers', 3, 'wall'], ['f_cabinet', 3, 'wall'], ['f_case', 2, 'centre'], ['f_frame', 2, 'hang'], ['f_wchair', 1, 'wall']],
  kitchen: [['f_stove', 4, 'wall'], ['f_table', 4, 'centre'], ['f_dchair', 4, 'centre'], ['f_cabinet', 3, 'wall'], ['f_micro', 2, 'wall'], ['f_shelves', 2, 'wall'], ['f_stool', 2, 'centre'], ['f_clock', 1, 'hang']],
  office: [['f_desk', 6, 'centre'], ['f_schair', 4, 'centre'], ['f_shelves', 3, 'wall'], ['f_drawers', 3, 'wall'], ['f_pchair', 2, 'centre'], ['f_stable', 1, 'wall']],
  shop: [['f_shelves', 6, 'wall'], ['f_pshelves', 3, 'wall'], ['f_cabinet', 2, 'wall'], ['f_stable', 2, 'centre'], ['f_pchair', 1, 'centre']],
  storage: [['f_shelves', 4, 'wall'], ['f_drawers', 2, 'wall'], ['f_case', 2, 'centre']],
};
// templates that can be searched for supplies (survival)
const LOOT = new Set(['f_cabinet', 'f_drawers', 'f_night', 'f_shelves', 'f_pshelves', 'f_desk', 'f_stove', 'f_micro', 'f_bookshelf', 'f_case', 'f_side']);
// a heap of fallen plaster: a flattened, lumpy half sphere (scaled per heap)
const HEAP = (() => {
  const g = new THREE.SphereGeometry(1, 14, 6, 0, Math.PI * 2, 0, Math.PI / 2);
  const p = g.attributes.position, rng = new RNG(5);
  for (let i = 0; i < p.count; i++) {
    const k = 0.75 + rng.next() * 0.45;
    if (p.getY(i) > 0.02) p.setXYZ(i, p.getX(i) * k, p.getY(i) * (0.6 + rng.next() * 0.7), p.getZ(i) * k);
  }
  g.computeVertexNormals();
  return g;
})();
// wall and floor finishes per storey type: abandoned flats keep their wallpaper, offices and kitchens their paint,
// shops and stores are stripped back to plaster and brick
const FINISH = {
  living: (r) => ({ wall: r.weighted([['iwallPaper', 3], ['iwallMould', 1], ['iwall', 1]]), floor: r.weighted([['ifloorWood', 3], ['ifloorLam', 2], ['ifloorCarpet', 2]]) }),
  bedroom: (r) => ({ wall: r.weighted([['iwallPaper', 3], ['iwallMould', 2]]), floor: r.weighted([['ifloorCarpet', 2], ['ifloorWood', 2], ['ifloorLam', 1]]) }),
  kitchen: (r) => ({ wall: r.weighted([['iwallMould', 2], ['iwallPaint', 2], ['iwallPaper', 1]]), floor: r.weighted([['ifloorChecker', 2], ['ifloorLino', 2], ['ifloorTile', 2]]) }),
  office: (r) => ({ wall: r.weighted([['iwallPaint', 3], ['iwallMould', 1], ['iwall', 1]]), floor: r.weighted([['ifloorCarpet', 2], ['ifloorLino', 2], ['ifloorConc', 1]]) }),
  shop: (r) => ({ wall: r.weighted([['iwall', 2], ['iwallPaint', 2], ['iwallMould', 1]]), floor: r.weighted([['ifloorTile', 2], ['ifloorChecker', 1], ['ifloorConc', 2]]) }),
  storage: (r) => ({ wall: r.weighted([['iwall', 3], ['iwallPaint', 1]]), floor: 'ifloorConc' }),
};
const DEBRIS = [['cardbox', 4], ['trashbag', 3], ['crate', 1], ['pcrate', 2], ['f_pchair', 1]];

export class Interiors {
  constructor(ctx) {
    this.ctx = ctx;
    ctx.spots.loot ??= [];
    ctx.enterable ??= [];
  }

  /** Material keys this module adds to a chunk; CityBuilder creates the materials. */
  static materials(M, ctx) {
    // abandoned for years: damp tide-marks and mould on walls and ceilings (damp), dust and grit on floors (dust)
    const inside = { moss: 0.05, grime: 0.8, mossHeight: 0.25, damp: 1.0 };
    const floor = { moss: 0.06, grime: 0.6, mossHeight: 0.2, dust: 1.0 };
    return {
      iwall: M.pbr('damaged_plaster', { vertexColors: true, weather: inside }),  // no anti-tile rotation on patterned finishes (bricks, stripes, blocks)
      iwallPaper: M.pbr('decrepit_wallpaper', { vertexColors: true, weather: inside }),
      iwallPaint: M.pbr('concrete_wall_004', { vertexColors: true, weather: inside }),
      iwallMould: M.pbr('concrete_wall_003', { vertexColors: true, antiTile: true, weather: inside }),
      iceil: M.pbr('grey_plaster_02', { vertexColors: true, antiTile: true, weather: { ...inside, grime: 0.5 } }),
      ifloorWood: M.pbr('dark_wooden_planks', { vertexColors: true, weather: floor }),
      ifloorLam: M.pbr('laminate_floor', { vertexColors: true, weather: floor }),
      ifloorTile: M.pbr('dirty_tiles', { vertexColors: true, weather: floor }),
      ifloorLino: M.pbr('linoleum_brown', { vertexColors: true, antiTile: true, weather: floor }),
      ifloorCarpet: M.pbr('dirty_carpet', { vertexColors: true, antiTile: true, weather: floor }),
      ifloorChecker: M.pbr('floor_tiles_06', { vertexColors: true, weather: floor }),
      ifloorConc: M.pbr('garage_floor', { vertexColors: true, antiTile: true, weather: floor }),
      irubble: M.pbr('rubble', { vertexColors: true, weather: { moss: 0.02, grime: 0.4, mossHeight: 0.1 } }),
      stair: M.pbr('concrete_wall_008', { vertexColors: true, antiTile: true, weather: { moss: 0.2, grime: 1.0 } }),
      shards: shardMaterial(M, ctx.generatedTextures.shards = ctxTex()),
    };
  }

  build(b, chunk) {
    const rng = new RNG(Math.floor(b.seed * 9e6) + 77);
    const S = b.S, d = S.reveal;
    const ix0 = b.x0 + d, ix1 = b.x1 - d, iz0 = b.z0 + d, iz1 = b.z1 - d;
    // storey levels (floor tops); the last entry is the roof
    const levels = [0.02];
    for (let k = 1; k < b.floors; k++) levels.push(S.groundH + (k - 1) * S.fh);
    levels.push(b.height);
    const maxH = Math.max(...levels.slice(1).map((y, i) => y - levels[i]));
    const run = Math.ceil(maxH / 2 / RISE) * TREAD;
    const cw = FLIGHT_W * 2 + WALL_T, cd = LANDING * 2 + run;
    // the stair core sits in a corner; its depth runs along the longer side
    const alongZ = iz1 - iz0 >= ix1 - ix0;
    const core = alongZ ? { x0: ix0, x1: ix0 + cw, z0: iz0, z1: iz0 + cd } : { x0: ix0, x1: ix0 + cd, z0: iz0, z1: iz0 + cw };
    // u = across the core (two flights side by side), w = along it (depth)
    const C = (u, w) => (alongZ ? [core.x0 + u, core.z0 + w] : [core.x0 + w, core.z0 + u]);
    const hole = alongZ ? { x0: core.x0, x1: core.x1, z0: core.z0 + LANDING, z1: core.z1 } : { x0: core.x0 + LANDING, x1: core.x1, z0: core.z0, z1: core.z1 };
    this.ctx.enterable.push({ x0: b.x0, z0: b.z0, x1: b.x1, z1: b.z1, h: b.height, climb: !!b.climb, core: { ...core } });
    b.roofHole = hole;

    const tint = new THREE.Color().setRGB(...rng.pick(WALL_TINTS)).lerp(new THREE.Color(1, 1, 1), 0.45);
    // each storey is its own flat / office / shop: its room type picks the wallpaper or paint and the floor
    const types = levels.slice(0, -1).map((_, k) => this.roomType(b, k, rng));
    const fin = types.map((t) => FINISH[t](rng));
    const floorKeyAt = (k) => fin[Math.min(k, fin.length - 1)].floor;
    const boxes = this.ctx.colliders;
    const box = (x0, y0, z0, x1, y1, z1) => boxes.push(new THREE.Box3(new THREE.Vector3(Math.min(x0, x1), y0, Math.min(z0, z1)), new THREE.Vector3(Math.max(x0, x1), y1, Math.max(z0, z1))));

    this.exteriorWalls(b, chunk, levels, box, fin);

    for (let k = 0; k < levels.length; k++) {
      const y = levels[k];
      const top = k === levels.length - 1;
      // slab (k > 0): floor on top, ceiling of the storey below underneath, a hole over the stairs
      if (k > 0) {
        const rects = minusRect({ x0: ix0, x1: ix1, z0: iz0, z1: iz1 }, hole);
        for (const r of rects) {
          if (!top) quadUp(chunk.mb(floorKeyAt(k)), r, y, rng, 0.9);
          quadDown(chunk.mb('iceil'), r, y - SLAB, new THREE.Color(0.9, 0.88, 0.84));
          box(r.x0, y - SLAB, r.z0, r.x1, y, r.z1);
        }
        // the slab edge around the stair well
        edgeStrips(chunk.mb('stair'), hole, y - SLAB, y);
      } else {
        quadUp(chunk.mb(floorKeyAt(0)), { x0: ix0, x1: ix1, z0: iz0, z1: iz1 }, y, rng, 0.85);
      }
      if (top) { this.roofHouse(b, chunk, core, hole, alongZ, y, box, tint); break; }
      const h = levels[k + 1] - y;
      this.stairs(chunk, C, alongZ, y, h, run, cd, box);
      this.coreWalls(chunk, C, alongZ, y, h, cw, cd, box, tint);
      if (k === 0 && b.climb) { const [px, pz] = C(cw / 2, LANDING / 2); this.ctx.spots.loot.push({ p: [px, y + 0.1, pz], kind: 'climb' }); }
      // rooms: partitions with doorways, then furniture
      const doors = [C(cw + 0.6, LANDING / 2)];
      const rooms = this.partitions(b, chunk, rng, { x0: ix0, x1: ix1, z0: iz0, z1: iz1 }, core, alongZ, y, h, box, tint, doors, fin[k].wall);
      for (const r of rooms) r.doors = doors;
      const type = types[k];
      const full = b.climb ? k <= 3 || k % 4 === 0 : k <= 4;
      for (const room of rooms) {
        this.furnish(b, rng, room, type, y, h, full);
        this.decay(chunk, rng, room, y);
      }
    }
  }

  /** Years of neglect: heaps of plaster fallen from the ceiling and walls, with loose chunks around them. */
  decay(chunk, rng, room, y) {
    const mb = chunk.mb('irubble');
    const w = room.x1 - room.x0, d = room.z1 - room.z0;
    if (w < 1.8 || d < 1.8) return;
    const heaps = rng.int(0, 2) + (w * d > 20 ? 1 : 0);
    for (let i = 0; i < heaps; i++) {
      // mostly against a wall, where it collects
      const edge = rng.chance(0.7);
      const x = edge ? (rng.chance(0.5) ? room.x0 + rng.range(0.3, 0.8) : room.x1 - rng.range(0.3, 0.8)) : rng.range(room.x0 + 0.8, room.x1 - 0.8);
      const z = edge ? rng.range(room.z0 + 0.4, room.z1 - 0.4) : rng.range(room.z0 + 0.8, room.z1 - 0.8);
      const r = rng.range(0.35, 0.9), hh = rng.range(0.08, 0.22);
      const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y - 0.01, z), new THREE.Quaternion().setFromAxisAngle(UP, rng.next() * 6.28),
        new THREE.Vector3(r, hh, r * rng.range(0.6, 1.0)));
      mb.geometry(HEAP, m, new THREE.Color(1, 1, 1).multiplyScalar(rng.range(0.75, 1.0)));
      for (let k = rng.int(3, 8); k > 0; k--) {
        const a = rng.next() * 6.28, rr = r + rng.range(0.05, 0.6), s = rng.range(0.04, 0.12);
        const mm = new THREE.Matrix4().compose(new THREE.Vector3(x + Math.cos(a) * rr, y + s * 0.2, z + Math.sin(a) * rr),
          new THREE.Quaternion().setFromEuler(new THREE.Euler(rng.range(-0.5, 0.5), rng.next() * 6.28, rng.range(-0.5, 0.5))),
          new THREE.Vector3(s, s * 0.45, s * rng.range(0.6, 1.2)));
        mb.box(mm, 1, 1, 1, new THREE.Color(1, 1, 1).multiplyScalar(rng.range(0.7, 1.0)));
      }
    }
  }

  roomType(b, k, rng) {
    if (k === 0) return b.style === 'tower' ? rng.weighted([['shop', 2], ['office', 1], ['storage', 1]]) : rng.weighted([['shop', 3], ['storage', 1]]);
    if (b.style === 'tower') return rng.weighted([['office', 5], ['storage', 1], ['living', 1]]);
    return rng.weighted([['living', 3], ['bedroom', 3], ['kitchen', 2], ['storage', 1]]);
  }

  /** Inside faces of the facades (with the window holes) and the wall colliders, open at doors and balconies. */
  exteriorWalls(b, chunk, levels, box, fin) {
    const d = b.S.reveal;
    const color = new THREE.Color(0.86, 0.84, 0.8);
    for (const side of b.sides) {
      const { f, len } = side;
      const fi = new Frame(f.at(len, 0, -d), f.t.clone().negate(), f.n.clone().negate());
      for (let k = 0; k < levels.length - 1; k++) {
        const y0 = k === 0 ? 0 : levels[k], y1 = levels[k + 1] - SLAB;
        const holes = (b.holes.filter((h) => h.side === side && h.level === k).flatMap((h) => h.ops))
          .map((o) => ({ a: len - (o.a + o.w), b: o.b, w: o.w, h: o.h, pass: o.pass }))
          .filter((o) => o.b < y1 && o.b + o.h > y0)
          .sort((p, q) => p.a - q.a);
        const iw = chunk.mb(fin[Math.min(k, fin.length - 1)].wall);
        for (const r of rectsMinusHoles(d, len - d, y0, y1, holes)) iw.frameQuad(fi, r.u0, r.v0, r.u1, r.v1, 0, color, null, 0);
        // walk-through openings (doors, balcony doors) on this storey
        side.pass ??= [];
        side.pass[k] = holes.filter((o) => o.pass).map((o) => [len - (o.a + o.w), len - o.a, o.b + o.h]).sort((p, q) => p[0] - q[0]);
      }
      // colliders: storeys without walk-through openings merge into one tall box; the others leave gaps
      const wallBox = (u0, u1, y0, y1) => {
        if (u1 - u0 < 0.02 || y1 - y0 < 0.02) return;
        const p0 = f.at(u0, 0, -d), p1 = f.at(u1, 0, 0.05);
        box(p0.x, y0, p0.z, p1.x, y1, p1.z);
      };
      let runStart = null;
      for (let k = 0; k <= levels.length - 1; k++) {
        const gaps = k < levels.length - 1 ? side.pass[k] : null;
        const solid = gaps && !gaps.length;
        if (solid && runStart === null) runStart = k;
        if (!solid && runStart !== null) { wallBox(0, len, runStart === 0 ? -1 : levels[runStart] - SLAB, levels[k]); runStart = null; }
        if (gaps && gaps.length) {
          const y0 = k === 0 ? -1 : levels[k] - SLAB, y1 = levels[k + 1];
          let u = 0;
          for (const [g0, g1, gTop] of gaps) { wallBox(u, g0, y0, y1); wallBox(g0, g1, gTop, y1); u = g1; }
          wallBox(u, len, y0, y1);
        }
      }
      // parapet collision on the roof
      const p0 = f.at(0, 0, -0.3), p1 = f.at(len, 0, 0.05);
      box(p0.x, b.height, p0.z, p1.x, b.height + 1.0, p1.z);
    }
  }

  /** Two flights per storey (scissor stair) with a landing half way, and ramp colliders over the steps. */
  stairs(chunk, C, alongZ, y, h, run, cd, box) {
    const mb = chunk.mb('stair');
    const n = Math.max(1, Math.round(h / 2 / RISE));
    const rise = h / 2 / n;
    const c = new THREE.Color(0.82, 0.8, 0.76);
    const tr = run / Math.ceil(n);
    const flight = (uA, uB, wStart, dir, yStart) => {
      for (let i = 0; i < n; i++) {
        const wa = wStart + dir * i * tr, wb = wa + dir * tr;
        const top = yStart + (i + 1) * rise;
        const [x0, z0] = C(uA, Math.min(wa, wb)), [x1, z1] = C(uB, Math.max(wa, wb));
        // each step is a block of the stepped stair slab (not solid down to the floor: the next storey's flight
        // runs right over this one, and solid blocks hung into the head room of whoever climbs below)
        const bot = Math.max(y - 0.05, top - rise - STAIR_T);
        mb.box(new THREE.Matrix4().makeTranslation((x0 + x1) / 2, (top + bot) / 2, (z0 + z1) / 2), Math.abs(x1 - x0), top - bot, Math.abs(z1 - z0), c);
      }
      // ramp collider along the nosings
      const wEnd = wStart + dir * n * tr;
      const L = Math.hypot(n * tr, n * rise), ang = Math.atan2(n * rise, n * tr);
      const [cx, cz] = C((uA + uB) / 2, (wStart + wEnd) / 2);
      const along = alongZ ? new THREE.Vector3(0, 0, dir) : new THREE.Vector3(dir, 0, 0);
      const across = new THREE.Vector3().crossVectors(UP, along).normalize();
      const q = new THREE.Quaternion().setFromAxisAngle(across, -ang);
      const m = new THREE.Matrix4().compose(new THREE.Vector3(cx, yStart + n * rise / 2 - 0.1, cz), q, new THREE.Vector3(1, 1, 1));
      // local x of the box runs along the flight
      const basis = new THREE.Matrix4().makeBasis(along, UP, across.clone().negate());
      m.multiply(basis);
      this.ctx.obbs.push({ m, size: new THREE.Vector3(L + 0.3, 0.2, FLIGHT_W) });
    };
    // flight A up the first half, mid landing at the far end, flight B back to the next floor
    flight(0, FLIGHT_W, LANDING, 1, y);
    const wMid = LANDING + run;
    const [lx0, lz0] = C(0, wMid), [lx1, lz1] = C(FLIGHT_W * 2 + WALL_T, cd);
    mb.box(new THREE.Matrix4().makeTranslation((lx0 + lx1) / 2, y + h / 2 - 0.1, (lz0 + lz1) / 2), Math.abs(lx1 - lx0), 0.2, Math.abs(lz1 - lz0), c);
    box(lx0, y + h / 2 - 0.2, lz0, lx1, y + h / 2, lz1);
    flight(FLIGHT_W + WALL_T, FLIGHT_W * 2 + WALL_T, wMid, -1, y + h / 2);
  }

  /** Stair well walls: the divider between the flights, the long side and the far end (open at the landing). */
  coreWalls(chunk, C, alongZ, y, h, cw, cd, box, tint) {
    const mb = chunk.mb('iwall');
    const top = y + h - SLAB;
    const wall = (u0, w0, u1, w1) => {
      const [x0, z0] = C(u0, w0), [x1, z1] = C(u1, w1);
      const sx = Math.abs(x1 - x0), sz = Math.abs(z1 - z0);
      mb.box(new THREE.Matrix4().makeTranslation((x0 + x1) / 2, (y + top) / 2, (z0 + z1) / 2), sx, top - y, sz, tint);
      box(x0, y, z0, x1, top, z1);
    };
    wall(FLIGHT_W, LANDING, FLIGHT_W + WALL_T, cd - LANDING); // divider
    wall(cw, LANDING, cw + WALL_T, cd + WALL_T);             // long side
    wall(0, cd, cw, cd + WALL_T);                            // far end
  }

  /**
   * Splits the free floor (outside the stair core) into rooms with 1-3 cross walls, each with a doorway, plus a
   * long wall when the floor is deep. Returns the room rectangles with their doorway positions.
   */
  partitions(b, chunk, rng, inner, core, alongZ, y, h, box, tint, doors, wallKey = 'iwall') {
    const mb = chunk.mb(wallKey);
    const top = y + h - SLAB;
    const c = tint.clone().multiplyScalar(rng.range(0.85, 1.05));
    // work in (a, c) coords: a = along the long axis (away from the core), c = across
    const A0 = alongZ ? inner.z0 : inner.x0, A1 = alongZ ? inner.z1 : inner.x1;
    const B0 = alongZ ? inner.x0 : inner.z0, B1 = alongZ ? inner.x1 : inner.z1;
    const coreA1 = alongZ ? core.z1 + WALL_T : core.x1 + WALL_T, coreB1 = alongZ ? core.x1 + WALL_T : core.z1 + WALL_T;
    const W = (a0, b0, a1, b1, door) => {
      // wall from (a0,b0) to (a1,b1), axis aligned, with an optional doorway [d0, d1] along its length
      const horiz = a0 === a1; // runs along b
      const L0 = horiz ? b0 : a0, L1 = horiz ? b1 : a1;
      const segs = door ? [[L0, door[0]], [door[1], L1]] : [[L0, L1]];
      const put = (s0, s1, yb, yt, solid = true) => {
        if (s1 - s0 < 0.05) return;
        const pa0 = horiz ? a0 - WALL_T / 2 : s0, pa1 = horiz ? a0 + WALL_T / 2 : s1;
        const pb0 = horiz ? s0 : b0 - WALL_T / 2, pb1 = horiz ? s1 : b0 + WALL_T / 2;
        const [x0, z0] = alongZ ? [pb0, pa0] : [pa0, pb0], [x1, z1] = alongZ ? [pb1, pa1] : [pa1, pb1];
        mb.box(new THREE.Matrix4().makeTranslation((x0 + x1) / 2, (yb + yt) / 2, (z0 + z1) / 2), x1 - x0, yt - yb, z1 - z0, c);
        if (solid) box(x0, yb, z0, x1, yt, z1);
      };
      for (const [s0, s1] of segs) put(s0, s1, y, top);
      if (door) {
        put(door[0], door[1], y + DOOR_H, top, false);
        const m = (door[0] + door[1]) / 2;
        const [da, db] = horiz ? [a0, m] : [m, b0];
        doors.push(alongZ ? [db, da] : [da, db]);
      }
    };
    const rooms = [];
    const span = A1 - coreA1;
    const nCross = span > 14 ? rng.int(2, 3) : span > 7 ? 1 : 0;
    const cuts = [coreA1];
    for (let i = 1; i <= nCross; i++) cuts.push(coreA1 + (span * i) / (nCross + 1) + rng.range(-1, 1));
    cuts.push(A1);
    // the strip beside the core (towards B1) is the hallway the stairs open onto
    for (let i = 1; i < cuts.length - 1; i++) {
      const a = cuts[i];
      const dc = rng.range(B0 + 0.6, B1 - DOOR_W - 0.6);
      W(a, B0, a, B1, [dc, dc + DOOR_W]);
    }
    const deep = B1 - B0 > 10;
    for (let i = 0; i < cuts.length - 1; i++) {
      const a0 = i === 0 ? A0 : cuts[i], a1 = cuts[i + 1];
      if (i === 0) {
        // first band: hallway beside the core
        rooms.push(roomRect(alongZ, a0, coreB1, a1, B1));
        continue;
      }
      if (deep && a1 - a0 > 3) {
        const mid = (B0 + B1) / 2 + rng.range(-1.5, 1.5);
        const da = rng.range(a0 + 0.5, a1 - DOOR_W - 0.5);
        W(a0, mid, a1, mid, [da, da + DOOR_W]);
        rooms.push(roomRect(alongZ, a0, B0, a1, mid), roomRect(alongZ, a0, mid, a1, B1));
      } else rooms.push(roomRect(alongZ, a0, B0, a1, B1));
    }
    return rooms;
  }

  furnish(b, rng, room, type, y, h, full = true) {
    const inst = this.ctx.instancer;
    const list = ROOMS[type].filter(([n]) => inst.has(n));
    if (!list.length) return;
    const placed = [];
    const area = (room.x1 - room.x0) * (room.z1 - room.z0);
    const n = full ? Math.min(8, Math.floor(area / 5) + rng.int(1, 3)) : rng.int(0, 2);
    const fits = (x0, z0, x1, z1) => x0 >= room.x0 + 0.05 && x1 <= room.x1 - 0.05 && z0 >= room.z0 + 0.05 && z1 <= room.z1 - 0.05
      && !placed.some((p) => x0 < p.x1 && x1 > p.x0 && z0 < p.z1 && z1 > p.z0);
    for (let i = 0; i < n * 3 && placed.length < n; i++) {
      const [name, , how] = rng.weighted(list.map((e) => [e, e[1]]));
      const t = inst.get(name);
      const sx = t.size.x, sz = t.size.z;
      if (how === 'hang') {
        const side = rng.int(0, 3);
        const { p, yaw } = wallPoint(room, side, rng, 0.03);
        inst.place(name, p.x, y + rng.range(1.35, 1.7), p.z, yaw, 1);
        continue;
      }
      let x, z, yaw, hx, hz;
      if (how === 'wall') {
        const side = rng.int(0, 3);
        yaw = [0, Math.PI, -Math.PI / 2, Math.PI / 2][side]; // faces +z, -z, -x, +x (into the room)
        const rot = side >= 2;
        hx = (rot ? sz : sx) / 2; hz = (rot ? sx : sz) / 2;
        if (side === 0) { z = room.z0 + hz + 0.07; x = rng.range(room.x0 + hx, room.x1 - hx); }
        if (side === 1) { z = room.z1 - hz - 0.07; x = rng.range(room.x0 + hx, room.x1 - hx); }
        if (side === 2) { x = room.x1 - hx - 0.07; z = rng.range(room.z0 + hz, room.z1 - hz); }
        if (side === 3) { x = room.x0 + hx + 0.07; z = rng.range(room.z0 + hz, room.z1 - hz); }
      } else {
        const k = rng.int(0, 3);
        yaw = (k * Math.PI) / 2 + rng.range(-0.25, 0.25);
        hx = (k % 2 ? sz : sx) / 2 + 0.05; hz = (k % 2 ? sx : sz) / 2 + 0.05;
        x = rng.range(room.x0 + hx + 0.4, room.x1 - hx - 0.4);
        z = rng.range(room.z0 + hz + 0.4, room.z1 - hz - 0.4);
      }
      if (!Number.isFinite(x) || !Number.isFinite(z) || !fits(x - hx, z - hz, x + hx, z + hz)) continue;
      // keep doorways clear
      if (room.doors?.some((d) => Math.hypot(d[0] - x, d[1] - z) < 1.3)) continue;
      placed.push({ x0: x - hx, x1: x + hx, z0: z - hz, z1: z + hz });
      // the odd chair knocked over
      if ((name === 'f_pchair' || name === 'f_dchair' || name === 'f_wchair' || name === 'f_schair') && rng.chance(0.25)) {
        const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y + t.size.z / 2, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(-Math.PI / 2, yaw, 0, 'YXZ')), new THREE.Vector3(1, 1, 1));
        inst.add(name, m);
      } else inst.place(name, x, y, z, yaw, 1);
      if (full && t.size.y > 0.5 && sx * sz > 0.3) this.ctx.obbs.push({ m: new THREE.Matrix4().compose(new THREE.Vector3(x, y + t.size.y / 2, z), new THREE.Quaternion().setFromAxisAngle(UP, yaw), new THREE.Vector3(1, 1, 1)), size: new THREE.Vector3(sx * 0.9, t.size.y, sz * 0.9) });
      if (LOOT.has(name) && full) this.ctx.spots.loot.push({ p: [x, y + Math.min(1, t.size.y), z], kind: name.slice(2) });
    }
    // debris on the floor
    for (let i = 0, nd = rng.int(1, 4); i < nd; i++) {
      const k = rng.weighted(DEBRIS);
      if (!inst.has(k)) continue;
      const x = rng.range(room.x0 + 0.5, room.x1 - 0.5), z = rng.range(room.z0 + 0.5, room.z1 - 0.5);
      if (placed.some((p) => x > p.x0 - 0.3 && x < p.x1 + 0.3 && z > p.z0 - 0.3 && z < p.z1 + 0.3)) continue;
      inst.place(k, x, y, z, rng.next() * 6.28, rng.range(0.75, 1.05));
    }
    // a ceiling fan in some living rooms and offices
    if ((type === 'living' || type === 'office') && inst.has('f_fan') && rng.chance(0.35)) {
      const t = inst.get('f_fan');
      inst.place('f_fan', (room.x0 + room.x1) / 2, y + h - SLAB - t.size.y, (room.z0 + room.z1) / 2, rng.next() * 6.28, 1);
    }
  }

  /** Stair house on the roof over the core, with a doorway onto the roof. */
  roofHouse(b, chunk, core, hole, alongZ, y, box, tint) {
    const mb = chunk.mb('iwall');
    const out = chunk.mb(b.wallKey === 'tile' ? 'concrete' : b.wallKey);
    const H = 2.6, t = 0.2;
    const x0 = core.x0 - 0.05, x1 = core.x1 + WALL_T + t, z0 = core.z0 - 0.05, z1 = core.z1 + WALL_T + t;
    const c = b.tint.clone().multiplyScalar(0.95);
    // three closed walls; the side beside the landing has the door
    const walls = alongZ
      ? [[x0, z1 - t, x1, z1], [x1 - t, z0 + LANDING + 0.1, x1, z1], [x0, z0, x1, z0 + t]]
      : [[x1 - t, z0, x1, z1], [x0 + LANDING + 0.1, z1 - t, x1, z1], [x0, z0, x0 + t, z1]];
    for (const [a0, b0, a1, b1] of walls) {
      out.box(new THREE.Matrix4().makeTranslation((a0 + a1) / 2, y + H / 2, (b0 + b1) / 2), a1 - a0, H, b1 - b0, c);
      mb.box(new THREE.Matrix4().makeTranslation((a0 + a1) / 2, y + H / 2, (b0 + b1) / 2), a1 - a0 - 0.02, H - 0.02, b1 - b0 - 0.02, tint);
      box(a0, y, b0, a1, y + H, b1);
    }
    chunk.mb('roof').box(new THREE.Matrix4().makeTranslation((x0 + x1) / 2, y + H + 0.08, (z0 + z1) / 2), x1 - x0 + 0.3, 0.16, z1 - z0 + 0.3, new THREE.Color(0.8, 0.8, 0.78), { faces: 'py ny px nx pz nz' });
    box(x0, y + H, z0, x1, y + H + 0.16, z1);
    // a light so the climb ends somewhere: rooftop marker for the director
    if (b.climb) this.ctx.spots.loot.push({ p: [(x0 + x1) / 2, y + 0.1, (z0 + z1) / 2], kind: 'summit' });
  }
}

function roomRect(alongZ, a0, b0, a1, b1) {
  return alongZ ? { x0: Math.min(b0, b1), x1: Math.max(b0, b1), z0: Math.min(a0, a1), z1: Math.max(a0, a1) }
    : { x0: Math.min(a0, a1), x1: Math.max(a0, a1), z0: Math.min(b0, b1), z1: Math.max(b0, b1) };
}

function wallPoint(room, side, rng, off) {
  if (side === 0) return { p: new THREE.Vector3(rng.range(room.x0 + 0.6, room.x1 - 0.6), 0, room.z0 + off), yaw: 0 };
  if (side === 1) return { p: new THREE.Vector3(rng.range(room.x0 + 0.6, room.x1 - 0.6), 0, room.z1 - off), yaw: Math.PI };
  if (side === 2) return { p: new THREE.Vector3(room.x1 - off, 0, rng.range(room.z0 + 0.6, room.z1 - 0.6)), yaw: -Math.PI / 2 };
  return { p: new THREE.Vector3(room.x0 + off, 0, rng.range(room.z0 + 0.6, room.z1 - 0.6)), yaw: Math.PI / 2 };
}

/** rect minus an inner rect -> up to 4 rects */
export function minusRect(r, h) {
  const out = [];
  const cx0 = Math.max(r.x0, h.x0), cx1 = Math.min(r.x1, h.x1), cz0 = Math.max(r.z0, h.z0), cz1 = Math.min(r.z1, h.z1);
  if (cx0 >= cx1 || cz0 >= cz1) return [r];
  if (cz0 > r.z0) out.push({ x0: r.x0, x1: r.x1, z0: r.z0, z1: cz0 });
  if (cz1 < r.z1) out.push({ x0: r.x0, x1: r.x1, z0: cz1, z1: r.z1 });
  if (cx0 > r.x0) out.push({ x0: r.x0, x1: cx0, z0: cz0, z1: cz1 });
  if (cx1 < r.x1) out.push({ x0: cx1, x1: r.x1, z0: cz0, z1: cz1 });
  return out;
}

/** wall band [u0,u1]x[v0,v1] minus rectangular holes (sorted by a) -> rects */
function rectsMinusHoles(u0, u1, v0, v1, holes) {
  const out = [];
  const hs = holes.map((o) => ({ a: Math.max(u0, o.a), e: Math.min(u1, o.a + o.w), b: Math.max(v0, o.b), t: Math.min(v1, o.b + o.h) })).filter((o) => o.e > o.a && o.t > o.b);
  if (!hs.length) return [{ u0, u1, v0, v1 }];
  const lo = Math.min(...hs.map((o) => o.b)), hi = Math.max(...hs.map((o) => o.t));
  if (lo > v0) out.push({ u0, u1, v0, v1: lo });
  if (hi < v1) out.push({ u0, u1, v0: hi, v1 });
  let u = u0;
  for (const o of hs) {
    if (o.a > u) out.push({ u0: u, u1: o.a, v0: lo, v1: hi });
    if (o.b > lo) out.push({ u0: o.a, u1: o.e, v0: lo, v1: o.b });
    if (o.t < hi) out.push({ u0: o.a, u1: o.e, v0: o.t, v1: hi });
    u = Math.max(u, o.e);
  }
  if (u < u1) out.push({ u0: u, u1, v0: lo, v1: hi });
  return out;
}

function quadUp(mb, r, y, rng, k) {
  const c = new THREE.Color(1, 1, 1).multiplyScalar(k + rng.next() * 0.1);
  mb.quad(new THREE.Vector3(r.x0, y, r.z1), new THREE.Vector3(r.x1, y, r.z1), new THREE.Vector3(r.x1, y, r.z0), new THREE.Vector3(r.x0, y, r.z0), UP,
    [r.x0, r.z1, r.x1, r.z1, r.x1, r.z0, r.x0, r.z0], c);
}

function quadDown(mb, r, y, c) {
  mb.quad(new THREE.Vector3(r.x0, y, r.z0), new THREE.Vector3(r.x1, y, r.z0), new THREE.Vector3(r.x1, y, r.z1), new THREE.Vector3(r.x0, y, r.z1), new THREE.Vector3(0, -1, 0),
    [r.x0, r.z0, r.x1, r.z0, r.x1, r.z1, r.x0, r.z1], c);
}

function edgeStrips(mb, h, y0, y1) {
  const c = new THREE.Color(0.8, 0.78, 0.74);
  const t = 0.02;
  mb.box(new THREE.Matrix4().makeTranslation((h.x0 + h.x1) / 2, (y0 + y1) / 2, h.z0 + t / 2), h.x1 - h.x0, y1 - y0, t, c, { faces: 'pz' });
  mb.box(new THREE.Matrix4().makeTranslation((h.x0 + h.x1) / 2, (y0 + y1) / 2, h.z1 - t / 2), h.x1 - h.x0, y1 - y0, t, c, { faces: 'nz' });
  mb.box(new THREE.Matrix4().makeTranslation(h.x0 + t / 2, (y0 + y1) / 2, (h.z0 + h.z1) / 2), t, y1 - y0, h.z1 - h.z0, c, { faces: 'px' });
  mb.box(new THREE.Matrix4().makeTranslation(h.x1 - t / 2, (y0 + y1) / 2, (h.z0 + h.z1) / 2), t, y1 - y0, h.z1 - h.z0, c, { faces: 'nx' });
}

// ---------------------------------------------------------------- broken window glass (masked shards atlas)
let shardTex = null;
function ctxTex() { return shardTex ??= shardTexture(); }

/** 4x4 atlas of window panes: mostly smashed out, jagged shards left in the frame, a few cracked panes. */
function shardTexture() {
  const S = 1024, C = S / 4;
  const cv = document.createElement('canvas');
  cv.width = S; cv.height = S;
  const g = cv.getContext('2d');
  const rng = new RNG(808);
  g.clearRect(0, 0, S, S);
  for (let j = 0; j < 4; j++) for (let i = 0; i < 4; i++) {
    const x0 = i * C, y0 = j * C;
    const keep = j === 3 && i === 3 ? 1 : rng.range(0.05, 0.55); // one pane survives intact (cracked)
    const glass = (a) => `rgba(${40 + rng.range(-8, 8)},${48 + rng.range(-8, 8)},${50 + rng.range(-8, 8)},${a})`;
    g.save();
    g.beginPath(); g.rect(x0, y0, C, C); g.clip();
    if (keep >= 1) {
      g.fillStyle = glass(1); g.fillRect(x0, y0, C, C);
    } else {
      // shards: triangles growing in from the edges of the frame
      const n = 6 + Math.floor(keep * 18);
      for (let k = 0; k < n; k++) {
        const edge = rng.int(0, 3);
        const t0 = rng.next(), t1 = t0 + rng.range(0.08, 0.3);
        const pt = (t, e) => (e === 0 ? [x0 + t * C, y0] : e === 1 ? [x0 + C, y0 + t * C] : e === 2 ? [x0 + (1 - t) * C, y0 + C] : [x0, y0 + (1 - t) * C]);
        const [ax, ay] = pt(t0, edge), [bx, by] = pt(Math.min(1, t1), edge);
        const reach = rng.range(0.08, 0.2 + keep * 0.5) * C;
        const mx = (ax + bx) / 2 + (x0 + C / 2 - (ax + bx) / 2) * (reach / (C / 2)) + rng.range(-12, 12);
        const my = (ay + by) / 2 + (y0 + C / 2 - (ay + by) / 2) * (reach / (C / 2)) + rng.range(-12, 12);
        g.fillStyle = glass(1);
        g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.lineTo(mx, my); g.closePath(); g.fill();
      }
    }
    // dirt film and cracks on what is left
    g.globalCompositeOperation = 'source-atop';
    g.fillStyle = 'rgba(120,110,90,0.25)'; g.fillRect(x0, y0 + C * 0.6, C, C * 0.4);
    g.strokeStyle = 'rgba(200,205,205,0.7)'; g.lineWidth = 1.5;
    const cx = x0 + rng.range(0.3, 0.7) * C, cy = y0 + rng.range(0.3, 0.7) * C;
    g.beginPath();
    for (let k = 0; k < 9; k++) { const a = rng.next() * 6.28; g.moveTo(cx, cy); g.lineTo(cx + Math.cos(a) * C, cy + Math.sin(a) * C); }
    g.stroke();
    g.globalCompositeOperation = 'source-over';
    g.restore();
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function shardMaterial(M, tex) {
  const mat = new THREE.MeshStandardMaterial({ map: tex, alphaTest: 0.5, roughness: 0.08, side: THREE.DoubleSide });
  mat.userData.def = { kind: 'shards' };
  M.register(mat, []);
  return mat;
}

export { shardTexture };

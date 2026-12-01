import * as THREE from 'three';
import { RNG, fbm, valueNoise } from '../util/rng.js';

// Map coordinates: x = east, z = south, metres. Ground level y = 0.
// Streets are axis-aligned rectangles; sidewalks are bands along them.
export const STREETS = [
  // name, x0, z0, x1, z1, kind, sidewalk width
  { name: 'avenue', x0: -13, z0: -33, x1: 13, z1: 150, kind: 'avenue', walk: 4.5, axis: 'z' },
  { name: 'west', x0: -78, z0: -33, x1: -64, z1: 72, kind: 'narrow', walk: 2.2, axis: 'z' },
  { name: 'east', x0: 76, z0: -33, x1: 90, z1: 72, kind: 'narrow', walk: 2.2, axis: 'z' },
  { name: 'cross', x0: -78, z0: 60, x1: 90, z1: 72, kind: 'narrow', walk: 2.2, axis: 'x' },
  { name: 'alley', x0: 13, z0: 16, x1: 76, z1: 23, kind: 'alley', walk: 0, axis: 'x' },
  // outer ring and the southern districts (explorable extension)
  { name: 'south_blvd', x0: -204, z0: 150, x1: 204, z1: 166, kind: 'narrow', walk: 3.0, axis: 'x' },
  { name: 'avenue_s', x0: -13, z0: 166, x1: 13, z1: 240, kind: 'avenue', walk: 4.5, axis: 'z' },
  { name: 'west_ring', x0: -204, z0: -33, x1: -190, z1: 252, kind: 'narrow', walk: 2.2, axis: 'z' },
  { name: 'east_ring', x0: 190, z0: -33, x1: 204, z1: 252, kind: 'narrow', walk: 2.2, axis: 'z' },
  { name: 'south_cross', x0: -304, z0: 240, x1: 304, z1: 252, kind: 'narrow', walk: 2.2, axis: 'x' },
  { name: 'far_west', x0: -290, z0: 150, x1: -204, z1: 166, kind: 'narrow', walk: 2.2, axis: 'x' },
  { name: 'far_east', x0: 204, z0: 150, x1: 290, z1: 166, kind: 'narrow', walk: 2.2, axis: 'x' },
  // expansion: the park road (west), the quay road (east) and the industrial zone (south)
  { name: 'park_road', x0: -304, z0: -33, x1: -290, z1: 266, kind: 'narrow', walk: 2.2, axis: 'z' },
  { name: 'quay_road', x0: 290, z0: -33, x1: 304, z1: 266, kind: 'narrow', walk: 2.2, axis: 'z' },
  { name: 'ind_avenue', x0: -13, z0: 252, x1: 13, z1: 420, kind: 'narrow', walk: 3.0, axis: 'z' },
  { name: 'ind_main', x0: -304, z0: 330, x1: 304, z1: 344, kind: 'narrow', walk: 2.2, axis: 'x' },
  { name: 'ind_west', x0: -150, z0: 252, x1: -136, z1: 384, kind: 'narrow', walk: 2.2, axis: 'z' },
  { name: 'ind_east', x0: 136, z0: 252, x1: 150, z1: 384, kind: 'narrow', walk: 2.2, axis: 'z' },
];

export const CANAL = {
  x0: -190, x1: 190,
  zTop0: -61, zTop1: -39, // canal edges at street level
  walkN: [-68, -61], walkS: [-39, -33],
  bottom: -5.5, water: -4.6, slope: 3.2,
};

// how far the canal (walls, bed, pipes, railings) runs east and west
export const CANAL_X = 1200;
// the canal ends where it drains into the harbour basin
export const CANAL_E = 316;
// drain outfalls in the canal walls: x and the wall they sit in (N = north wall, faces +z)
export const OUTFALLS = [{ x: -150, wall: 'N' }, { x: -95, wall: 'S' }, { x: -40, wall: 'N' }, { x: 35, wall: 'S' }, { x: 110, wall: 'N' }, { x: 160, wall: 'S' }];
// concrete steps down to the water: they start at x and descend towards +x along the wall
export const CANAL_STAIRS = [{ x: -128, wall: 'S' }, { x: -62, wall: 'N' }, { x: 48, wall: 'S' }, { x: 132, wall: 'N' }];

export const BRIDGE = { x0: -13, x1: 13 };
export const FOOTBRIDGE = { x0: 80, x1: 86 };

// Blocks between streets (filled with buildings). style hints the architecture.
export const BLOCKS = [
  { x0: -64, z0: -33, x1: -13, z1: 60, style: 'kowloon' },
  { x0: 13, z0: -33, x1: 76, z1: 16, style: 'mixed' },
  { x0: 13, z0: 23, x1: 76, z1: 60, style: 'brick' },
  { x0: -190, z0: -33, x1: -78, z1: 60, style: 'kowloon' },
  { x0: -190, z0: 60, x1: -78, z1: 150, style: 'kowloon' },
  { x0: 90, z0: -33, x1: 190, z1: 60, style: 'mixed' },
  { x0: 90, z0: 60, x1: 190, z1: 150, style: 'tower' },
  { x0: -78, z0: 72, x1: -13, z1: 150, style: 'tower' },
  { x0: 13, z0: 72, x1: 90, z1: 150, style: 'tower' },
  { x0: -190, z0: -140, x1: 190, z1: -68, style: 'canalside' },
  { x0: -190, z0: 166, x1: -13, z1: 240, style: 'tower' },
  { x0: 13, z0: 166, x1: 190, z1: 240, style: 'mixed' },
  { x0: -290, z0: -33, x1: -204, z1: 150, style: 'brick' },
  { x0: 204, z0: -33, x1: 290, z1: 150, style: 'kowloon' },
  { x0: -290, z0: 166, x1: -204, z1: 240, style: 'tower' },
  { x0: 204, z0: 166, x1: 290, z1: 240, style: 'tower' },
];

// Low-rise strip west of the avenue so the alley looks out onto the sunset, and an overgrown vacant lot.
export const LOW_ZONES = [{ x0: -200, x1: -13, z0: 6, z1: 33 }];
export const VACANT = [{ x0: -38, z0: 11, x1: -13, z1: 29 }];

// Player spawn and key locations.
export const SPAWN = { pos: new THREE.Vector3(70, 0, 19.5), yaw: Math.PI / 2 };
export const RELAY = new THREE.Vector3(-10.7, 0.15, -49);

export const PLAY_BOUNDS = { x0: -480, x1: 500, z0: -70, z1: 420, wallZ0: -190 };

// --- expansion districts ---------------------------------------------------------------------------------------
// overgrown city park west of the park road, with a pond, a playground and a collapsed glasshouse
export const PARK = { x0: -480, x1: -304, z0: -40, z1: 266, pond: { cx: -405, cz: 110, rx: 34, rz: 20 }, playground: { x: -345, z: 20 }, glasshouse: { x: -425, z: 215 } };
// flooded harbour east of the quay road: a basin the canal drains into, a container quay and a drowned street
export const HARBOUR = { x0: 304, x1: 500, z0: -190, z1: 266, basin: { x0: 316, x1: 500, z0: -190, z1: -6 }, flooded: { x0: 304, x1: 500, z0: -6, z1: 22, y: -0.45 } };
// industrial zone south of the city: factory halls, warehouses, a water tower and a rail yard
export const INDUSTRIAL = { x0: -304, x1: 304, z0: 252, z1: 420, rail: { z0: 386, z1: 420 } };
// subway under the avenue: two stations linked by a tunnel; stairs come up on the avenue sidewalks
export const SUBWAY = {
  x0: -9, x1: 9, z0: 36, z1: 376, floor: -9.0, ceil: -3.4,
  stations: [{ z0: 96, z1: 142 }, { z0: 318, z1: 364 }],
  entrances: [{ x0: -12.7, x1: -10.1, z0: 78, z1: 96, down: 1 }, { x0: 10.1, x1: 12.7, z0: 78, z1: 96, down: 1 }, { x0: -12.7, x1: -10.1, z0: 364, z1: 382, down: -1 }],
};

export function inRect(x, z, r, pad = 0) {
  return x >= r.x0 - pad && x <= r.x1 + pad && z >= r.z0 - pad && z <= r.z1 + pad;
}

export function streetAt(x, z) {
  for (const s of STREETS) if (inRect(x, z, s)) return s;
  return null;
}

/** true if the point is on a walkable outdoor surface at ground level */
export function isOpenGround(x, z) {
  if (streetAt(x, z)) return true;
  for (const v of VACANT) if (inRect(x, z, v)) return true;
  if (inRect(x, z, PARK)) return !inPond(x, z);
  if (z >= CANAL.walkS[0] && z <= CANAL.walkS[1] && x > CANAL.x0 && x < CANAL.x1) return true;
  if (z >= CANAL.walkN[0] && z <= CANAL.walkN[1] && x > CANAL.x0 && x < CANAL.x1) return true;
  return false;
}

// where the flat outer ground (and its collision slab) must not be: water, the drowned street, stair wells
export const GROUND_HOLES = [
  { x0: PARK.pond.cx - PARK.pond.rx - 8, x1: PARK.pond.cx + PARK.pond.rx + 8, z0: PARK.pond.cz - PARK.pond.rz - 8, z1: PARK.pond.cz + PARK.pond.rz + 8 },
  { x0: HARBOUR.basin.x0, x1: 1500, z0: -1500, z1: HARBOUR.basin.z1 },
  { x0: HARBOUR.flooded.x0, x1: 1500, z0: HARBOUR.flooded.z0, z1: HARBOUR.flooded.z1 },
  ...SUBWAY.entrances.map((e) => ({ x0: e.x0, x1: e.x1, z0: e.z0, z1: e.z1 })),
];

/** rect minus a list of holes -> rects covering the rest */
export function rectsMinus(r, holes) {
  let out = [r];
  for (const h of holes) {
    const next = [];
    for (const q of out) {
      const cx0 = Math.max(q.x0, h.x0), cx1 = Math.min(q.x1, h.x1), cz0 = Math.max(q.z0, h.z0), cz1 = Math.min(q.z1, h.z1);
      if (cx0 >= cx1 || cz0 >= cz1) { next.push(q); continue; }
      if (cz0 > q.z0) next.push({ x0: q.x0, x1: q.x1, z0: q.z0, z1: cz0 });
      if (cz1 < q.z1) next.push({ x0: q.x0, x1: q.x1, z0: cz1, z1: q.z1 });
      if (cx0 > q.x0) next.push({ x0: q.x0, x1: cx0, z0: cz0, z1: cz1 });
      if (cx1 < q.x1) next.push({ x0: cx1, x1: q.x1, z0: cz0, z1: cz1 });
    }
    out = next;
  }
  return out;
}

export function inPond(x, z, pad = 0) {
  const p = PARK.pond;
  return ((x - p.cx) / (p.rx + pad)) ** 2 + ((z - p.cz) / (p.rz + pad)) ** 2 < 1;
}

export function onSidewalk(x, z) {
  const s = streetAt(x, z);
  if (!s || !s.walk) return false;
  if (s.axis === 'z') return x < s.x0 + s.walk || x > s.x1 - s.walk;
  return z < s.z0 + s.walk || z > s.z1 - s.walk;
}

/**
 * Overgrowth field covering the play area. R: grass/weeds, G: moss & dirt, B: puddles.
 * Sampled on the CPU (vegetation placement) and GPU (ground shader).
 */
export class Overgrowth {
  constructor(size = 2048, x0 = -520, z0 = -240, extent = 1040) {
    this.size = size; this.x0 = x0; this.z0 = z0; this.extent = extent;
    this.data = new Uint8Array(size * size * 4);
    const rng = new RNG(77);
    const cracks = [];
    for (let i = 0; i < 260; i++) cracks.push({ x: rng.range(-520, 520), z: rng.range(-240, 800), a: rng.range(0, Math.PI), l: rng.range(3, 14) });
    for (let j = 0; j < size; j++) {
      for (let i = 0; i < size; i++) {
        const x = x0 + (i + 0.5) / size * extent, z = z0 + (j + 0.5) / size * extent;
        const g = this.compute(x, z);
        const k = (j * size + i) * 4;
        this.data[k] = g[0] * 255; this.data[k + 1] = g[1] * 255; this.data[k + 2] = g[2] * 255; this.data[k + 3] = 255;
      }
    }
    this.texture = new THREE.DataTexture(this.data, size, size, THREE.RGBAFormat);
    this.texture.magFilter = THREE.LinearFilter;
    this.texture.minFilter = THREE.LinearMipmapLinearFilter;
    this.texture.generateMipmaps = true;
    this.texture.wrapS = this.texture.wrapT = THREE.ClampToEdgeWrapping;
    this.texture.needsUpdate = true;
  }

  compute(x, z) {
    const s = streetAt(x, z);
    const n = fbm(x * 0.045, z * 0.045, 4);
    const fine = fbm(x * 0.3 + 11, z * 0.3 - 7, 3);
    // crack network: thin lines from |sin| of warped noise
    const cw = Math.abs(valueNoise(x * 0.11 + fbm(x * 0.05, z * 0.05) * 3, z * 0.11) - 0.5);
    const crack = Math.max(0, 1 - cw * 22);
    let grass = 0, moss = 0, wet = 0;
    if (s) {
      if (s.kind === 'avenue') {
        // heavily reclaimed: big meadows broken by asphalt islands, denser near the edges
        const edge = Math.min(x - s.x0, s.x1 - x);
        const nearCurb = Math.max(0, 1 - Math.abs(edge - s.walk) / 2.2);
        const centre = Math.max(0, 1 - Math.abs(x) / 2.5);
        grass = THREE.MathUtils.smoothstep(n + nearCurb * 0.35 + centre * 0.3 + crack * 0.4, 0.42, 0.62);
        if (z > 110) grass = Math.min(1, grass + 0.25);
      } else if (s.kind === 'narrow') {
        const edge = s.axis === 'z' ? Math.min(x - s.x0, s.x1 - x) : Math.min(z - s.z0, s.z1 - z);
        const nearWall = Math.max(0, 1 - edge / 1.5);
        grass = THREE.MathUtils.smoothstep(n * 0.8 + nearWall * 0.5 + crack * 0.5, 0.55, 0.75);
      } else if (s.kind === 'alley') {
        const edge = Math.min(z - s.z0, s.z1 - z);
        const nearWall = Math.max(0, 1 - edge / 1.0);
        grass = THREE.MathUtils.smoothstep(n * 0.6 + nearWall * 0.55 + crack * 0.45, 0.62, 0.8);
        wet = THREE.MathUtils.smoothstep(fbm(x * 0.12 + 5, z * 0.3, 3), 0.55, 0.62) * (1 - nearWall);
      }
      moss = THREE.MathUtils.smoothstep(fine * 0.7 + n * 0.5, 0.45, 0.75);
      if (s.kind !== 'alley') wet = Math.max(wet, THREE.MathUtils.smoothstep(fbm(x * 0.07 + 31, z * 0.07 - 3, 3), 0.62, 0.68) * (1 - grass));
    } else if (inRect(x, z, PARK)) {
      grass = inPond(x, z) ? 0 : THREE.MathUtils.smoothstep(n + 0.55 + crack * 0.1, 0.4, 0.62);
      moss = THREE.MathUtils.smoothstep(fine, 0.3, 0.6);
      wet = inPond(x, z, 4) ? 0.8 : 0;
    } else if (inRect(x, z, HARBOUR.flooded)) {
      wet = 1; moss = 0.3;
    } else if (VACANT.some((v) => inRect(x, z, v))) {
      grass = THREE.MathUtils.smoothstep(n + 0.45 + crack * 0.2, 0.45, 0.65);
      moss = THREE.MathUtils.smoothstep(fine, 0.3, 0.6);
    } else {
      // canal walkways & everything else
      grass = THREE.MathUtils.smoothstep(n + crack * 0.4, 0.4, 0.6);
      moss = THREE.MathUtils.smoothstep(fine, 0.4, 0.7);
    }
    return [grass, moss, wet];
  }

  sample(x, z) {
    const u = (x - this.x0) / this.extent, v = (z - this.z0) / this.extent;
    if (u < 0 || v < 0 || u >= 1 || v >= 1) return [0, 0, 0];
    const i = Math.floor(u * this.size), j = Math.floor(v * this.size);
    const k = (j * this.size + i) * 4;
    return [this.data[k] / 255, this.data[k + 1] / 255, this.data[k + 2] / 255];
  }
}

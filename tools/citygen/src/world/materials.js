import * as THREE from 'three';

// Level-baker material library. Materials here are lightweight placeholders that carry a
// definition (userData.def); the Godot game builds the real shaders from those definitions.

// Real-world size (metres) covered by one tile of each Poly Haven texture.
export const TILE = {
  asphalt_02: 3.0, brown_mud_leaves_01: 1.3, concrete_moss: 3.0, concrete_pavement: 1.8, concrete_tile_facade: 2.09,
  concrete_wall_008: 2.71, cracked_concrete_wall: 1.6, dirty_concrete: 3.0, forest_leaves_02: 3.0, green_metal_rust: 1.0,
  leafy_grass: 2.0, painted_plaster_wall: 2.0, peeling_painted_wall: 1.8, precast_concrete_wall: 1.59, red_brick_03: 1.25,
  rubble: 2.0, rust_coarse_01: 2.2, rusty_corrugated_iron: 2.0, rusty_metal_02: 1.0, rusty_metal_sheet: 2.0,
  weathered_planks: 2.0, worn_brick_wall: 2.0, worn_plaster_wall: 1.8,
  // interiors (tools/ue/fetch_interior_tex.py)
  decrepit_wallpaper: 2.5, damaged_plaster: 1.85, concrete_wall_004: 2.0, concrete_wall_003: 3.0, grey_plaster_02: 1.0,
  laminate_floor: 2.0, dark_wooden_planks: 2.0, dirty_tiles: 2.26, linoleum_brown: 2.0, dirty_carpet: 1.2, floor_tiles_06: 3.0,
  garage_floor: 1.89,
};

/** Kept for API compatibility with the generator modules (unused when baking). */
export const globalUniforms = {
  uTime: { value: 0 },
  uWindDir: { value: new THREE.Vector2(0.8, 0.6) },
  uSunDir: { value: new THREE.Vector3(0, 1, 0) },
  uSunColor: { value: new THREE.Color(1, 1, 1) },
  uInteriorLight: { value: new THREE.Color(0.4, 0.4, 0.4) },
};

const WEATHER_DEFAULT = { moss: 0.5, grime: 0.7, mossHeight: 1.2, groundY: 0, wetLevel: -1000 };
function normWeather(w) {
  if (w === false || w === null) return null;
  return { ...WEATHER_DEFAULT, ...(w ?? {}) };
}

export class Materials {
  constructor(assets) {
    this.assets = assets;
    this.lib = {};
    this.all = new Set();
    this.texCache = new Map();
  }

  register(mat, patches = []) {
    this.all.add(mat);
    const def = (mat.userData.def ??= {});
    for (const p of patches ?? []) {
      if (!p) continue;
      if (p.def) Object.assign(def, p.def);
      else if (!def.kind && p.key) def.kind = p.key;
    }
    if (!def.tex && mat.map?.userData?.tex) def.tex = mat.map.userData.tex;
    return mat;
  }

  /** Placeholder texture objects tagged with their Poly Haven id. */
  textureSet(id) {
    if (!this.texCache.has(id)) {
      const mk = (slot) => { const t = new THREE.Texture(); t.userData.tex = id; t.userData.slot = slot; return t; };
      this.texCache.set(id, { map: mk('diff'), normalMap: mk('nor'), arm: mk('arm') });
    }
    return this.texCache.get(id);
  }

  pbr(id, opts = {}) {
    const mat = new THREE.MeshStandardMaterial({ vertexColors: opts.vertexColors ?? false, side: opts.side ?? THREE.FrontSide });
    mat.userData.def = {
      kind: 'pbr', tex: id, color: new THREE.Color(opts.color ?? 0xffffff).getHex(), roughness: opts.roughness ?? 1, metalness: opts.metalness ?? 0,
      normalScale: opts.normalScale ?? 1, antiTile: !!opts.antiTile, ao: opts.ao ?? 0.8, weather: normWeather(opts.weather),
    };
    return this.register(mat);
  }

  plain(opts = {}) {
    const mat = new THREE.MeshStandardMaterial({
      color: opts.color ?? 0xffffff, roughness: opts.roughness ?? 0.8, metalness: opts.metalness ?? 0,
      vertexColors: opts.vertexColors ?? false, side: opts.side ?? THREE.FrontSide, transparent: opts.transparent ?? false, opacity: opts.opacity ?? 1,
    });
    mat.userData.def = { kind: 'plain', weather: normWeather(opts.weather) };
    return this.register(mat);
  }

  weatherPatch(w = {}) {
    return { key: 'weather', def: { weather: normWeather(w) } };
  }

  glass() {
    if (!this.lib.glass) {
      const mat = new THREE.MeshStandardMaterial({ color: 0x000000 });
      mat.userData.def = { kind: 'glass' };
      this.lib.glass = this.register(mat);
    }
    return this.lib.glass;
  }

  foliage(src, { bend = 0.08, flutter = 0.015, height = 1, translucency = 0.6, tint = 0xffffff, hang = false } = {}) {
    const mat = src.clone();
    mat.userData = { def: { kind: 'foliage', src: src.name, bend, flutter, height, translucency, tint, hang } };
    return this.register(mat);
  }

  imported(mat, { weather = { moss: 0.25, grime: 0.4 } } = {}) {
    if (this.all.has(mat)) return mat;
    mat.userData.def = { kind: 'ph', src: mat.name, weather: normWeather(weather) };
    return this.register(mat);
  }
}

export function injectWorldVaryings() {}
export function antiTilePatch() { return { key: 'antitile', def: { antiTile: true } }; }
export function foliagePatch(u) {
  return { key: 'foliage', def: { kind: 'foliage', bend: u.uBend.value, flutter: u.uFlutter.value, height: u.uHeight.value, translucency: u.uTranslucency.value } };
}

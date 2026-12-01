// Downloads the CC0 assets the game uses from Poly Haven (https://polyhaven.com).
// Usage: node tools/fetch-assets.mjs
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1')), '..');
const OUT = path.join(ROOT, 'raw-assets');

// texture id -> resolution
const TEXTURES = {
  asphalt_02: '2k',
  red_brick_03: '2k',
  worn_brick_wall: '1k',
  worn_plaster_wall: '2k',
  peeling_painted_wall: '1k',
  painted_plaster_wall: '1k',
  concrete_wall_008: '2k',
  dirty_concrete: '1k',
  cracked_concrete_wall: '1k',
  precast_concrete_wall: '1k',
  concrete_pavement: '2k',
  concrete_moss: '1k',
  leafy_grass: '2k',
  forest_leaves_02: '1k',
  brown_mud_leaves_01: '1k',
  rusty_metal_02: '1k',
  rusty_corrugated_iron: '1k',
  rusty_metal_sheet: '1k',
  rust_coarse_01: '1k',
  green_metal_rust: '1k',
  rubble: '1k',
  weathered_planks: '1k',
  concrete_tile_facade: '1k',
};
const TEX_MAPS = { diff: 'Diffuse', nor: 'nor_gl', arm: 'arm' };

const HDRIS = {
  drackenstein_quarry_puresky: '4k',
  kloofendal_48d_partly_cloudy_puresky: '4k',
  kloofendal_28d_misty_puresky: '2k',
};

const MODELS = [
  'island_tree_01', 'island_tree_02', 'island_tree_03',
  'shrub_01', 'shrub_02', 'shrub_03', 'shrub_04', 'fern_02', 'grass_medium_01', 'grass_medium_02',
  'nettle_plant', 'weed_plant_02', 'moss_01', 'celandine_01', 'dandelion_01', 'dead_tree_trunk', 'root_cluster_01',
  'rock_moss_set_01',
  'covered_car', 'old_tyre', 'rusted_wheel_rim_01', 'exterior_aircon_unit', 'modular_fire_escape',
  'modular_electricity_poles', 'modular_chainlink_fence', 'street_lamp_01', 'street_lamp_02', 'fire_hydrant',
  'metal_trash_can', 'utility_box_01', 'concrete_road_barrier', 'trashbag', 'cardboard_box_01', 'Barrel_01',
  'barrel_03', 'wooden_crate_01', 'plastic_crate_01', 'street_rat', 'vintage_radio_transceiver',
  'rollershutter_door', 'rollershutter_window_01', 'water_manhole_cover', 'security_light', 'portable_generator',
  'metal_jerrycan', 'korean_public_payphone_01', 'modular_airduct_circular_01', 'rusted_wheel_rim_01',
  // building interiors: abandoned flats, offices and shops
  'sofa_02', 'Sofa_01', 'ArmChair_01', 'old_bed_frame', 'wooden_bookshelf_worn', 'painted_wooden_cabinet_02',
  'drawer_cabinet', 'steel_frame_shelves_02', 'plastic_monobloc_chair_01', 'SchoolChair_01', 'Television_01',
  'vintage_microwave', 'vintage_suitcase', 'WoodenTable_01', 'dining_chair_02', 'WoodenChair_01', 'CoffeeTable_01',
  'metal_office_desk', 'ClassicNightstand_01', 'Shelf_01', 'electric_stove', 'ceiling_fan', 'hanging_picture_frame_01',
  'metal_stool_01', 'painted_wooden_shelves', 'small_wooden_table_01', 'side_table_01', 'wall_clock',
];

const EXTRA = [
  ['https://cdn.jsdelivr.net/gh/mrdoob/three.js@r160/examples/textures/waternormals.jpg', 'misc/waternormals.jpg'],
];

async function json(url) {
  for (let i = 0; i < 4; i++) {
    try {
      const r = await fetch(url);
      if (r.ok) return r.json();
    } catch {}
    await new Promise((r) => setTimeout(r, 800 * (i + 1)));
  }
  throw new Error('failed ' + url);
}

const jobs = [];
function queue(url, dest) {
  jobs.push({ url, dest: path.join(OUT, dest) });
}

async function download({ url, dest }) {
  if (fs.existsSync(dest) && fs.statSync(dest).size > 0) return;
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  for (let i = 0; i < 4; i++) {
    try {
      const r = await fetch(url);
      if (!r.ok) throw new Error(r.status);
      fs.writeFileSync(dest, Buffer.from(await r.arrayBuffer()));
      return;
    } catch (e) {
      if (i === 3) console.error('FAILED', url, e.message);
      await new Promise((r) => setTimeout(r, 1000 * (i + 1)));
    }
  }
}

async function main() {
  for (const [id, res] of Object.entries(TEXTURES)) {
    const f = await json(`https://api.polyhaven.com/files/${id}`);
    for (const [short, key] of Object.entries(TEX_MAPS)) {
      const entry = f[key]?.[res]?.jpg ?? f[key]?.[res]?.png;
      if (!entry) { console.warn('missing', id, key, res); continue; }
      queue(entry.url, `tex/${id}/${short}.${entry.url.split('.').pop()}`);
    }
  }
  for (const [id, res] of Object.entries(HDRIS)) {
    const f = await json(`https://api.polyhaven.com/files/${id}`);
    queue(f.hdri[res].hdr.url, `hdri/${id}.hdr`);
  }
  for (const id of new Set(MODELS)) {
    const f = await json(`https://api.polyhaven.com/files/${id}`);
    const g = f.gltf?.['1k']?.gltf;
    if (!g) { console.warn('no gltf', id); continue; }
    queue(g.url, `models/${id}/${id}.gltf`);
    for (const [rel, v] of Object.entries(g.include ?? {})) queue(v.url, `models/${id}/${rel}`);
  }
  for (const [url, dest] of EXTRA) queue(url, dest);

  console.log(jobs.length, 'files');
  let done = 0;
  const workers = Array.from({ length: 8 }, async () => {
    while (jobs.length) {
      const j = jobs.shift();
      await download(j);
      if (++done % 25 === 0) console.log(done, 'done');
    }
  });
  await Promise.all(workers);
  console.log('all done');
}

main();

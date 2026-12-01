// Prepares Godot-ready assets under game/assets/:
//  - models: alpha-merged Poly Haven glTF -> plain GLB (no meshopt/quantization, original JPG/PNG textures),
//    heavy scans decimated with the same ratios the level baker uses
//  - PBR texture sets, fonts
// Run tools/merge_alpha.py first.
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1')), '..');
const RAW = path.join(ROOT, 'raw-assets');
const OUT = path.join(ROOT, 'game', 'assets');
const CLI = path.join(ROOT, 'node_modules', '@gltf-transform', 'cli', 'bin', 'cli.js');

const TREES = ['island_tree_01', 'island_tree_02', 'island_tree_03'];
const HEAVY = {
  modular_electricity_poles: 0.3, root_cluster_01: 0.15, shrub_01: 0.25, dead_tree_trunk: 0.2,
  concrete_road_barrier: 0.1, fire_hydrant: 0.15, street_rat: 0.25, dandelion_01: 0.4,
  korean_public_payphone_01: 0.3, modular_chainlink_fence: 0.5, rock_moss_set_01: 0.3,
  cardboard_box_01: 0.25, vintage_radio_transceiver: 0.5, nettle_plant: 0.6, metal_jerrycan: 0.4,
  street_lamp_01: 0.4, street_lamp_02: 0.4, plastic_crate_01: 0.4, grass_medium_01: 0.7,
  rusted_wheel_rim_01: 0.4, exterior_aircon_unit: 0.5,
};

function optimize(input, output, extra = []) {
  if (fs.existsSync(output) && fs.statSync(output).mtimeMs > fs.statSync(input).mtimeMs) return;
  execFileSync(process.execPath, [CLI, 'optimize', input, output,
    '--compress', 'false', '--texture-compress', 'false', '--texture-size', '2048',
    '--palette', 'false', '--flatten', 'false', '--join', 'false', '--instance', 'false', ...extra], { stdio: 'pipe' });
  console.log('  ', path.basename(output), (fs.statSync(output).size / 1e6).toFixed(1) + 'MB');
}

fs.mkdirSync(path.join(OUT, 'models'), { recursive: true });
for (const id of fs.readdirSync(path.join(RAW, 'models'))) {
  const src = path.join(RAW, 'models', id, `${id}.proc.gltf`);
  if (!fs.existsSync(src)) continue;
  const out = path.join(OUT, 'models', `${id}.glb`);
  if (TREES.includes(id)) optimize(src, out, ['--simplify-ratio', '0.14', '--simplify-error', '0.05', '--simplify-lock-border', 'false']);
  else if (HEAVY[id]) optimize(src, out, ['--simplify-ratio', String(HEAVY[id]), '--simplify-error', '0.004']);
  else optimize(src, out);
}

function copyDir(from, to) {
  fs.mkdirSync(to, { recursive: true });
  for (const f of fs.readdirSync(from)) {
    const a = path.join(from, f), b = path.join(to, f);
    if (fs.statSync(a).isDirectory()) copyDir(a, b);
    else if (!fs.existsSync(b) || fs.statSync(b).size !== fs.statSync(a).size) fs.copyFileSync(a, b);
  }
}
copyDir(path.join(RAW, 'tex'), path.join(OUT, 'textures'));
copyDir(path.join(RAW, 'misc'), path.join(OUT, 'textures', 'misc'));

// fonts (SIL Open Font License, from the google/fonts repository)
const FONTS = {
  'Rajdhani-SemiBold.ttf': 'https://github.com/google/fonts/raw/main/ofl/rajdhani/Rajdhani-SemiBold.ttf',
  'Rajdhani-Medium.ttf': 'https://github.com/google/fonts/raw/main/ofl/rajdhani/Rajdhani-Medium.ttf',
  'Inter.ttf': 'https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf',
};
fs.mkdirSync(path.join(OUT, 'fonts'), { recursive: true });
for (const [name, url] of Object.entries(FONTS)) {
  const dest = path.join(OUT, 'fonts', name);
  if (fs.existsSync(dest)) continue;
  const r = await fetch(url);
  if (r.ok) fs.writeFileSync(dest, Buffer.from(await r.arrayBuffer()));
  else console.warn('font failed', name, r.status);
}
console.log('godot assets built');

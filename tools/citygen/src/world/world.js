import * as THREE from 'three';
import { Instancer } from '../util/instancer.js';
import { Materials } from './materials.js';
import { Overgrowth, RELAY, CANAL, CANAL_X, BRIDGE, FOOTBRIDGE, PLAY_BOUNDS, GROUND_HOLES, rectsMinus } from './layout.js';
import { CityBuilder } from './buildings.js';
import { GroundBuilder, RES, GX0, GZ0 } from './ground.js';
import { Districts } from './districts.js';
import { Props } from './props.js';
import { Vegetation } from './vegetation.js';
import { Skyline } from './skyline.js';

// Quality knobs the generator reads (the baked level always uses the richest settings).
const BAKE_QUALITY = { grass: 1.6, litter: 1.2, treeNear: 60 };

/** Builds the whole district in memory (no rendering) so it can be baked for Godot. */
export class World {
  constructor(assets) {
    this.assets = assets;
    this.group = new THREE.Group();
    this.group.name = 'world';
    this.materials = new Materials(assets);
  }

  async build(step) {
    const ctx = (this.ctx = {
      assets: this.assets, materials: this.materials, group: this.group, quality: BAKE_QUALITY,
      instancer: new Instancer(this.group), colliders: [], obbs: [], signs: [], billboards: [], fireEscapes: [],
      spots: { vines: [], ivy: [], pots: [], terraces: [], roofs: [], roofEdges: [], streetTrees: [], planters: [], wrecks: [], rubble: [], streetPoles: [], vacant: [] },
      relay: RELAY, generatedTextures: {},
    });
    await step('Reading the overgrowth', () => { ctx.overgrowth = new Overgrowth(); });
    this.props = new Props(ctx);
    this.veg = new Vegetation(ctx);
    await step('Loading scanned props', () => this.props.loadTemplates());
    await step('Loading trees and plants', () => this.veg.load());
    await step('Raising the city', () => { this.city = new CityBuilder(ctx); this.buildings = this.city.build(); });
    await step('Laying streets and the canal', () => { this.ground = new GroundBuilder(ctx); this.ground.build(); });
    await step('Park, harbour, industry and subway', () => { this.districts = new Districts(ctx); this.districts.build(); });
    await step('Abandoning cars and cables', () => this.props.placeAll());
    await step('Letting the forest back in', () => this.veg.build());
    await step('Distant skyline', () => { new Skyline(ctx).build(); });
    await step('Collision', () => this.buildCollision());
  }

  /** Final collider list: axis-aligned boxes [cx,cy,cz,sx,sy,sz] and oriented boxes {m, size}. */
  buildCollision() {
    const ctx = this.ctx;
    const boxes = [];
    const addBox = (b) => {
      const c = b.getCenter(new THREE.Vector3()), s = b.getSize(new THREE.Vector3());
      boxes.push([c.x, c.y, c.z, s.x, s.y, s.z]);
    };
    for (const b of ctx.colliders) addBox(b);
    // ground slabs under everything that is drawn (no floor over the canal except the bridges)
    const G = 1500;
    for (const r of rectsMinus({ x0: -G, x1: G, z0: -G, z1: G }, [{ x0: -CANAL_X, x1: CANAL_X, z0: CANAL.zTop0, z1: CANAL.zTop1 }, ...GROUND_HOLES])) {
      addBox(new THREE.Box3(new THREE.Vector3(r.x0, -2, r.z0), new THREE.Vector3(r.x1, 0, r.z1)));
    }
    addBox(new THREE.Box3(new THREE.Vector3(BRIDGE.x0, -2, CANAL.zTop0 - 0.5), new THREE.Vector3(BRIDGE.x1, 0, CANAL.zTop1 + 0.5)));
    addBox(new THREE.Box3(new THREE.Vector3(FOOTBRIDGE.x0, -1, CANAL.zTop0 - 0.5), new THREE.Vector3(FOOTBRIDGE.x1, 0.15, CANAL.zTop1 + 0.5)));
    // invisible walls around the explorable city (they also cross the canal)
    const b = PLAY_BOUNDS, m = 14, H = 400;
    const X0 = b.x0 - m, X1 = b.x1 + m, Z0 = b.wallZ0 ?? -150, Z1 = b.z1 + m;
    addBox(new THREE.Box3(new THREE.Vector3(X0 - 2, -10, Z0), new THREE.Vector3(X0, H, Z1)));
    addBox(new THREE.Box3(new THREE.Vector3(X1, -10, Z0), new THREE.Vector3(X1 + 2, H, Z1)));
    addBox(new THREE.Box3(new THREE.Vector3(X0, -10, Z0 - 2), new THREE.Vector3(X1, H, Z0)));
    addBox(new THREE.Box3(new THREE.Vector3(X0, -10, Z1), new THREE.Vector3(X1, H, Z1 + 2)));
    // raised sidewalks from the street grid (merged runs)
    const gr = this.ground;
    const runs = new Map();
    const flush = (r) => addBox(new THREE.Box3(new THREE.Vector3(GX0 + r.i * RES, -0.5, GZ0 + r.j0 * RES), new THREE.Vector3(GX0 + r.k * RES, 0.15, GZ0 + r.j1 * RES)));
    for (let j = 0; j < gr.H; j++) {
      let i = 0;
      while (i < gr.W) {
        if (gr.cell(i, j) !== 2) { i++; continue; }
        let k = i;
        while (k < gr.W && gr.cell(k, j) === 2) k++;
        const key = i + ':' + k;
        const prev = runs.get(key);
        if (prev && prev.j1 === j) prev.j1 = j + 1;
        else { if (prev) flush(prev); runs.set(key, { i, k, j0: j, j1: j + 1 }); }
        i = k;
      }
    }
    for (const r of runs.values()) flush(r);
    this.collision = { boxes, obbs: ctx.obbs.map((o) => ({ m: o.m.elements.slice(), size: [o.size.x, o.size.y, o.size.z] })) };
  }
}

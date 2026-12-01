import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { toFloatGeometry } from './geo.js';

/**
 * Build a reusable template from a loaded glTF: meshes (optionally filtered by name)
 * are baked into the template's local space and merged per material.
 */
export function templateFromGLTF(gltf, { filter = () => true, center = false, ground = true, back = false, originNode = null, materialMap = (m) => m } = {}) {
  const root = gltf.scene;
  root.updateMatrixWorld(true);
  const byMat = new Map();
  const nameOk = (o) => {
    for (let n = o; n && n !== root; n = n.parent) if (filter(n.name)) return true;
    return false;
  };
  root.traverse((o) => {
    if (!o.isMesh || !nameOk(o)) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    const g = toFloatGeometry(o.geometry);
    g.applyMatrix4(o.matrixWorld);
    if (mats.length > 1 && o.geometry.groups.length) {
      for (const grp of o.geometry.groups) {
        const sub = extractGroup(g, grp);
        push(byMat, mats[grp.materialIndex], sub);
      }
    } else push(byMat, mats[0], g);
  });
  const parts = [];
  const box = new THREE.Box3();
  for (const [mat, geoms] of byMat) {
    const merged = geoms.length > 1 ? mergeGeometries(geoms, false) : geoms[0];
    merged.computeBoundingBox();
    box.union(merged.boundingBox);
    parts.push({ geometry: merged, material: materialMap(mat) });
  }
  if (center || ground || back || originNode) {
    const c = box.getCenter(new THREE.Vector3());
    const off = new THREE.Vector3(center ? -c.x : 0, ground ? -box.min.y : 0, back ? -box.min.z : center ? -c.z : 0);
    if (originNode) {
      const n = root.getObjectByName(originNode);
      if (n) { const p = new THREE.Vector3().setFromMatrixPosition(n.matrixWorld); off.x = -p.x; off.z = -p.z; }
    }
    for (const p of parts) { p.geometry.translate(off.x, off.y, off.z); p.geometry.computeBoundingBox(); p.geometry.computeBoundingSphere(); }
    box.translate(off);
  }
  return { parts, box, size: box.getSize(new THREE.Vector3()) };
}

function push(map, mat, g) {
  if (!map.has(mat)) map.set(mat, []);
  map.get(mat).push(g);
}

function extractGroup(g, grp) {
  const idx = g.index.array.slice(grp.start, grp.start + grp.count);
  const out = g.clone();
  out.setIndex(new THREE.BufferAttribute(Uint32Array.from(idx), 1));
  out.clearGroups();
  return out;
}

const _m = new THREE.Matrix4();

/** Collects instance transforms per template and emits chunked InstancedMeshes. */
export class Instancer {
  constructor(group, chunk = 90) {
    this.group = group;
    this.chunk = chunk;
    this.templates = new Map();
  }
  define(name, template, { castShadow = true, receiveShadow = true, chunked = true } = {}) {
    this.templates.set(name, { template, castShadow, receiveShadow, chunked, items: [] });
  }
  has(name) { return this.templates.has(name); }
  get(name) { return this.templates.get(name)?.template; }
  add(name, matrix, color) {
    const t = this.templates.get(name);
    if (!t) return;
    t.items.push({ m: matrix.clone(), c: color ? color.clone() : null });
  }
  /** position + yaw + uniform/vec3 scale helper */
  place(name, x, y, z, yaw = 0, scale = 1, color) {
    const s = typeof scale === 'number' ? new THREE.Vector3(scale, scale, scale) : scale;
    _m.compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), yaw), s);
    this.add(name, _m, color);
  }
  build() {
    const meshes = [];
    for (const [name, t] of this.templates) {
      if (!t.items.length) continue;
      const buckets = new Map();
      for (const it of t.items) {
        const p = new THREE.Vector3().setFromMatrixPosition(it.m);
        const key = t.chunked ? Math.floor(p.x / this.chunk) + ',' + Math.floor(p.z / this.chunk) : '0';
        if (!buckets.has(key)) buckets.set(key, []);
        buckets.get(key).push(it);
      }
      for (const items of buckets.values()) {
        for (const part of t.template.parts) {
          const im = new THREE.InstancedMesh(part.geometry, part.material, items.length);
          im.name = name;
          const anyColor = items.some((it) => it.c);
          const white = new THREE.Color(1, 1, 1);
          items.forEach((it, i) => {
            im.setMatrixAt(i, it.m);
            if (anyColor) im.setColorAt(i, it.c ?? white);
          });
          im.instanceMatrix.needsUpdate = true;
          if (im.instanceColor) im.instanceColor.needsUpdate = true;
          im.castShadow = part.castShadow ?? t.castShadow;
          im.receiveShadow = t.receiveShadow;
          im.computeBoundingSphere();
          im.computeBoundingBox();
          this.group.add(im);
          meshes.push(im);
        }
      }
    }
    return meshes;
  }
}

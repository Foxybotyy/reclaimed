import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { MeshBuilder } from '../util/geo.js';
import { injectWorldVaryings } from './materials.js';

// Procedural models that Poly Haven doesn't provide: vehicles, rooftop gear, street furniture.

const PAINT_COLOR = /* glsl */ `
{
  float rn = rc_fbm4(vWPos.xz * 1.9 + vWPos.y * 2.7 + 13.0);
  float low = 1.0 - smoothstep(0.25, 1.0, vWPos.y - uGroundY);
  float th = 0.66 - uRust * 0.32 - low * 0.22;
  rcRust = smoothstep(th, th + 0.05, rn);
  vec3 paintC = diffuseColor.rgb * (0.78 + 0.32 * rc_vnoise(vWPos.xz * 0.9 + vWPos.y));
  // sun-bleached, chalky top surfaces
  paintC = mix(paintC, paintC * 0.75 + vec3(0.06, 0.055, 0.05), smoothstep(0.6, 1.0, vWNrm.y) * 0.6);
  diffuseColor.rgb = mix(paintC, rcRustTex.rgb, rcRust);
}
`;

export function paintPatch(rust = 0.5) {
  const u = { uRust: { value: rust } };
  return {
    key: 'paint',
    def: { kind: 'carpaint', rust },
    fn: (shader) => {
      Object.assign(shader.uniforms, u);
      injectWorldVaryings(shader);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', '#include <common>\nuniform float uRust;\nfloat rcRust = 0.0;\nvec4 rcRustTex = vec4(1.0);')
        .replace('#include <map_fragment>', '#ifdef USE_MAP\n rcRustTex = texture2D(map, vMapUv);\n#endif')
        .replace('#include <color_fragment>', '#include <color_fragment>\n' + PAINT_COLOR)
        .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(0.68 + 0.22 * rc_vnoise(vWPos.xz * 3.0), roughnessFactor, rcRust);')
        .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nmetalnessFactor = 0.0;')
        .replace('#include <normal_fragment_maps>', `#ifdef USE_NORMALMAP_TANGENTSPACE
          vec3 mapN = texture2D(normalMap, vNormalMapUv).xyz * 2.0 - 1.0;
          mapN.xy *= normalScale * (0.12 + 0.88 * rcRust);
          normal = normalize(tbn * mapN);
        #endif`);
    },
  };
}

function extrudeProfile(points, width, bevel = 0.06) {
  const shape = new THREE.Shape();
  shape.moveTo(points[0][0], points[0][1]);
  for (let i = 1; i < points.length; i++) {
    const p = points[i];
    if (p.arc) shape.absarc(p.arc[0], p.arc[1], p.arc[2], 0, Math.PI, false);
    else shape.lineTo(p[0], p[1]);
  }
  const g = new THREE.ExtrudeGeometry(shape, { depth: width - bevel * 2, bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel * 0.8, bevelSegments: 3, curveSegments: 10 });
  g.translate(0, 0, -(width - bevel * 2) / 2);
  // world-ish UVs for rust texture
  const p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, (p.getX(i) + p.getZ(i)) * 0.5, p.getY(i) * 0.5);
  g.computeVertexNormals();
  return g;
}

function windowQuad(mb, pts, z, nz) {
  // pts: polygon in xy (convex), placed at z facing nz
  const n = new THREE.Vector3(0, 0, nz);
  const c = pts.reduce((a, p) => [a[0] + p[0] / pts.length, a[1] + p[1] / pts.length], [0, 0]);
  for (let i = 0; i < pts.length; i++) {
    const a = pts[i], b = pts[(i + 1) % pts.length];
    const A = new THREE.Vector3(c[0], c[1], z), B = new THREE.Vector3(a[0], a[1], z), C = new THREE.Vector3(b[0], b[1], z);
    mb.quadAuto(A, B, C, A.clone(), n, [0, 0, 1, 0, 1, 1, 0, 1]);
  }
}

function slopedGlass(mb, x0, y0, x1, y1, halfW, outward = 0.012) {
  // a glass quad spanning the car width between two profile points
  const d = new THREE.Vector2(x1 - x0, y1 - y0).normalize();
  let n = new THREE.Vector3(d.y, -d.x, 0);
  if (n.y < 0) n.negate();
  const o = n.clone().multiplyScalar(outward);
  const a = new THREE.Vector3(x0, y0, -halfW).add(o), b = new THREE.Vector3(x0, y0, halfW).add(o);
  const c = new THREE.Vector3(x1, y1, halfW).add(o), e = new THREE.Vector3(x1, y1, -halfW).add(o);
  mb.quadAuto(a, b, c, e, n, [0, 0, 1, 0, 1, 1, 0, 1]);
}

/**
 * Vehicle templates. kind: sedan | van | truck | bus. Returns { parts, box, size } (front = +x).
 * mats: { paint, glass, trim, light, tyre (template), rim (template) }
 */
export function makeVehicle(kind, mats, tyreTpl) {
  const body = [], glass = new MeshBuilder(), trim = new MeshBuilder(), lights = new MeshBuilder();
  let wheels = [], wheelR = 0.33, W = 1.76;
  const M4 = (x, y, z) => new THREE.Matrix4().makeTranslation(x, y, z);
  if (kind === 'sedan') {
    W = 1.76;
    const pts = [[-2.3, 0.36], [-2.33, 0.74], [-2.18, 0.98], [-1.32, 1.02], [-0.86, 1.4], [0.52, 1.43], [1.22, 1.04], [2.18, 0.92], [2.34, 0.7], [2.3, 0.36],
      [1.83, 0.36], { arc: [1.43, 0.36, 0.4] }, [-1.0, 0.36], { arc: [-1.4, 0.36, 0.4] }, [-2.3, 0.36]];
    body.push(extrudeProfile(pts, W));
    const hz = W / 2 + 0.005;
    for (const s of [1, -1]) {
      windowQuad(glass, [[-1.2, 1.05], [-0.84, 1.36], [-0.22, 1.37], [-0.22, 1.05]], s * hz, s);
      windowQuad(glass, [[-0.12, 1.05], [-0.12, 1.37], [0.48, 1.38], [1.08, 1.06]], s * hz, s);
    }
    slopedGlass(glass, 1.2, 1.06, 0.55, 1.41, W / 2 - 0.12);
    slopedGlass(glass, -1.3, 1.04, -0.88, 1.38, W / 2 - 0.14);
    wheels = [[1.43, 0], [-1.4, 0]];
    trim.box(M4(2.33, 0.5, 0), 0.12, 0.22, W + 0.02, null);
    trim.box(M4(-2.31, 0.5, 0), 0.12, 0.22, W + 0.02, null);
    lights.box(M4(2.3, 0.78, 0.6), 0.06, 0.12, 0.32, new THREE.Color(0.9, 0.9, 0.85));
    lights.box(M4(2.3, 0.78, -0.6), 0.06, 0.12, 0.32, new THREE.Color(0.9, 0.9, 0.85));
    lights.box(M4(-2.3, 0.85, 0.62), 0.06, 0.14, 0.3, new THREE.Color(0.6, 0.05, 0.03));
    lights.box(M4(-2.3, 0.85, -0.62), 0.06, 0.14, 0.3, new THREE.Color(0.6, 0.05, 0.03));
  } else if (kind === 'van') {
    W = 1.98; wheelR = 0.36;
    const pts = [[-2.45, 0.4], [-2.5, 1.9], [-2.38, 2.06], [1.2, 2.06], [1.78, 1.32], [2.38, 1.16], [2.5, 0.92], [2.46, 0.4],
      [2.08, 0.4], { arc: [1.66, 0.4, 0.43] }, [-1.1, 0.4], { arc: [-1.53, 0.4, 0.43] }, [-2.45, 0.4]];
    body.push(extrudeProfile(pts, W, 0.08));
    const hz = W / 2 + 0.005;
    for (const s of [1, -1]) {
      windowQuad(glass, [[0.45, 1.32], [0.45, 1.88], [1.1, 1.9], [1.62, 1.34]], s * hz, s);
      windowQuad(glass, [[-1.9, 1.45], [-1.9, 1.85], [-0.6, 1.85], [-0.6, 1.45]], s * hz, s);
    }
    slopedGlass(glass, 1.76, 1.36, 1.22, 2.0, W / 2 - 0.12);
    wheels = [[1.66, 0], [-1.53, 0]];
    trim.box(M4(2.5, 0.55, 0), 0.14, 0.24, W + 0.04, null);
    trim.box(M4(-2.5, 0.52, 0), 0.12, 0.22, W + 0.02, null);
    lights.box(M4(2.46, 1.0, 0.68), 0.06, 0.16, 0.36, new THREE.Color(0.9, 0.9, 0.85));
    lights.box(M4(2.46, 1.0, -0.68), 0.06, 0.16, 0.36, new THREE.Color(0.9, 0.9, 0.85));
    lights.box(M4(-2.52, 1.2, 0.85), 0.05, 0.4, 0.14, new THREE.Color(0.6, 0.05, 0.03));
    lights.box(M4(-2.52, 1.2, -0.85), 0.05, 0.4, 0.14, new THREE.Color(0.6, 0.05, 0.03));
  } else if (kind === 'truck') {
    W = 2.3; wheelR = 0.48;
    const cab = [[1.2, 0.55], [1.2, 2.55], [2.5, 2.55], [3.05, 1.6], [3.25, 1.5], [3.3, 0.55], [2.95, 0.55], { arc: [2.45, 0.55, 0.52] }, [1.2, 0.55]];
    body.push(extrudeProfile(cab, W, 0.08));
    const box = new THREE.BoxGeometry(5.6, 2.8, W + 0.1).translate(-1.75, 0.55 + 1.55, 0);
    const uvb = box.attributes.uv, pb = box.attributes.position;
    for (let i = 0; i < uvb.count; i++) uvb.setXY(i, (pb.getX(i) + pb.getZ(i)) * 0.5, pb.getY(i) * 0.5);
    body.push(box.toNonIndexed());
    trim.box(M4(-1.75, 0.45, 0), 5.6, 0.25, W - 0.3, null);
    const hz = W / 2 + 0.005;
    for (const s of [1, -1]) windowQuad(glass, [[2.0, 1.65], [2.0, 2.4], [2.45, 2.4], [2.95, 1.65]], s * hz, s);
    slopedGlass(glass, 3.04, 1.65, 2.52, 2.45, W / 2 - 0.12);
    wheels = [[2.45, 0], [-2.6, 0], [-3.6, 0]];
    lights.box(M4(3.3, 1.0, 0.85), 0.06, 0.18, 0.36, new THREE.Color(0.9, 0.9, 0.85));
    lights.box(M4(3.3, 1.0, -0.85), 0.06, 0.18, 0.36, new THREE.Color(0.9, 0.9, 0.85));
  } else if (kind === 'bus') {
    W = 2.5; wheelR = 0.5;
    const pts = [[-5.6, 0.45], [-5.6, 3.05], [-5.45, 3.2], [5.4, 3.2], [5.6, 2.9], [5.65, 0.45],
      [4.65, 0.45], { arc: [4.1, 0.45, 0.56] }, [-2.9, 0.45], { arc: [-3.45, 0.45, 0.56] }, [-5.6, 0.45]];
    body.push(extrudeProfile(pts, W, 0.1));
    const hz = W / 2 + 0.006;
    for (const s of [1, -1]) for (let x = -5.0; x < 4.6; x += 1.3) windowQuad(glass, [[x, 1.55], [x, 2.75], [x + 1.15, 2.75], [x + 1.15, 1.55]], s * hz, s);
    const fg = new MeshBuilder();
    windowQuad(fg, [[-1.15, 0.9], [-1.15, 2.85], [1.15, 2.85], [1.15, 0.9]], 0, 1);
    glass.geometry(fg.build(), new THREE.Matrix4().makeRotationY(Math.PI / 2).premultiply(M4(5.66, 0, 0)));
    wheels = [[4.1, 0], [-3.45, 0]];
    trim.box(M4(5.66, 0.6, 0), 0.12, 0.3, W, null);
  }
  // wheels from the scanned tyre model
  const tyreParts = [];
  if (tyreTpl) {
    const ts = tyreTpl.size;
    const s = (wheelR * 2) / Math.max(ts.x, ts.y, ts.z);
    // tyre model's axle already runs along z (the car's width axis)
    for (const [x] of wheels) for (const zs of [1, -1]) {
      const m = new THREE.Matrix4().compose(new THREE.Vector3(x, wheelR, zs * (W / 2 - 0.12)), new THREE.Quaternion(), new THREE.Vector3(s, s, s));
      const cy = tyreTpl.box.getCenter(new THREE.Vector3());
      m.multiply(new THREE.Matrix4().makeTranslation(-cy.x, -cy.y, -cy.z));
      tyreParts.push(m);
    }
  }
  const parts = [];
  const bodyGeo = mergeGeometries(body.map((g) => (g.index ? g.toNonIndexed() : g)), false);
  parts.push({ geometry: bodyGeo, material: mats.paint });
  parts.push({ geometry: glass.build(), material: mats.glass, castShadow: false });
  if (!trim.empty) parts.push({ geometry: trim.build(), material: mats.trim });
  if (!lights.empty) parts.push({ geometry: lights.build(), material: mats.light });
  if (tyreTpl) {
    for (const p of tyreTpl.parts) {
      const gs = tyreParts.map((m) => p.geometry.clone().applyMatrix4(m));
      parts.push({ geometry: mergeGeometries(gs, false), material: p.material });
    }
  }
  // dark interior box seen through the glass
  const inner = new THREE.BoxGeometry(kind === 'bus' ? 10.8 : kind === 'truck' ? 1.6 : kind === 'van' ? 3.6 : 2.4, kind === 'bus' ? 2.3 : kind === 'sedan' ? 0.62 : 0.9, W - 0.35);
  inner.translate(kind === 'truck' ? 2.1 : kind === 'bus' ? 0 : -0.1, kind === 'bus' ? 1.7 : kind === 'van' ? 1.4 : 1.0, 0);
  inner.scale(1, 1, 1);
  parts.push({ geometry: inner.index ? inner : inner, material: mats.interior, castShadow: false });
  const box = new THREE.Box3();
  for (const p of parts) { p.geometry.computeBoundingBox(); box.union(p.geometry.boundingBox); p.geometry.computeBoundingSphere(); }
  return { parts, box, size: box.getSize(new THREE.Vector3()) };
}

export function makeDumpster(mats) {
  const mb = new MeshBuilder();
  const lid = new MeshBuilder();
  const M4 = (x, y, z) => new THREE.Matrix4().makeTranslation(x, y, z);
  // tapered body via two boxes
  mb.box(M4(0, 0.75, 0), 1.9, 1.1, 1.05, null);
  mb.box(new THREE.Matrix4().makeTranslation(0, 0.72, 0.62).multiply(new THREE.Matrix4().makeRotationX(-0.25)), 1.9, 1.05, 0.12, null);
  mb.box(M4(0, 1.32, 0.05), 2.0, 0.08, 1.25, null, { faces: 'pz nz px nx ny' });
  for (const x of [-0.85, 0.85]) for (const z of [-0.4, 0.45]) mb.box(M4(x, 0.12, z), 0.12, 0.24, 0.12, null);
  const l1 = new THREE.Matrix4().makeTranslation(-0.48, 1.42, 0.05).multiply(new THREE.Matrix4().makeRotationX(0.08));
  lid.box(l1, 0.95, 0.05, 1.28, null);
  const l2 = new THREE.Matrix4().makeTranslation(0.48, 1.55, -0.45).multiply(new THREE.Matrix4().makeRotationX(-0.9));
  lid.box(l2, 0.95, 0.05, 1.28, null);
  const parts = [{ geometry: mb.build(), material: mats.body }, { geometry: lid.build(), material: mats.lid }];
  return finish(parts);
}

export function makeTrafficLight(mats) {
  const pole = new MeshBuilder();
  const head = new MeshBuilder();
  const lens = new MeshBuilder();
  const cyl = new THREE.CylinderGeometry(0.09, 0.11, 1, 12);
  pole.geometry(cyl, new THREE.Matrix4().compose(new THREE.Vector3(0, 3.0, 0), new THREE.Quaternion(), new THREE.Vector3(1, 6.0, 1)));
  pole.geometry(cyl, new THREE.Matrix4().compose(new THREE.Vector3(2.6, 5.85, 0), new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), Math.PI / 2), new THREE.Vector3(0.7, 5.2, 0.7)));
  for (const x of [3.3, 5.0]) {
    head.box(new THREE.Matrix4().makeTranslation(x, 5.55, 0), 1.05, 0.38, 0.3, null);
    for (let i = 0; i < 3; i++) {
      lens.geometry(new THREE.CylinderGeometry(0.13, 0.13, 0.04, 16).rotateX(Math.PI / 2), new THREE.Matrix4().makeTranslation(x - 0.33 + i * 0.33, 5.55, 0.16), new THREE.Color([0.25, 0.04, 0.03][i] ?? 0.1, [0.04, 0.18, 0.06][i] ?? 0.1, 0.03).multiplyScalar(i === 0 ? 1 : 1));
      head.box(new THREE.Matrix4().makeTranslation(x - 0.33 + i * 0.33, 5.7, 0.2), 0.3, 0.03, 0.12, null);
    }
  }
  head.box(new THREE.Matrix4().makeTranslation(0, 2.6, 0.12), 0.32, 0.55, 0.22, null);
  return finish([{ geometry: pole.build(), material: mats.pole }, { geometry: head.build(), material: mats.head }, { geometry: lens.build(), material: mats.lens }]);
}

export function makeCone(mats) {
  const prof = [[0.0, 0.72], [0.035, 0.72], [0.15, 0.06], [0.2, 0.05], [0.2, 0.0], [0, 0]].map(([x, y]) => new THREE.Vector2(x, y));
  const body = new THREE.LatheGeometry(prof.reverse(), 18);
  const base = new THREE.BoxGeometry(0.42, 0.04, 0.42).translate(0, 0.02, 0);
  const band = new THREE.CylinderGeometry(0.075, 0.105, 0.12, 18, 1, true).translate(0, 0.42, 0);
  const band2 = new THREE.CylinderGeometry(0.11, 0.13, 0.08, 18, 1, true).translate(0, 0.22, 0);
  return finish([
    { geometry: mergeGeometries([body.toNonIndexed(), base.toNonIndexed()], false), material: mats.orange },
    { geometry: mergeGeometries([band.toNonIndexed(), band2.toNonIndexed()], false).scale(1.03, 1, 1.03), material: mats.white },
  ]);
}

export function makeTank(mat) {
  const mb = new MeshBuilder();
  const body = new THREE.CylinderGeometry(0.75, 0.75, 1.6, 20);
  mb.geometry(body, new THREE.Matrix4().makeTranslation(0, 1.25, 0));
  mb.geometry(new THREE.ConeGeometry(0.78, 0.35, 20), new THREE.Matrix4().makeTranslation(0, 2.22, 0));
  for (const [x, z] of [[0.5, 0.5], [-0.5, 0.5], [0.5, -0.5], [-0.5, -0.5]]) mb.box(new THREE.Matrix4().makeTranslation(x, 0.23, z), 0.08, 0.46, 0.08, null);
  mb.box(new THREE.Matrix4().makeTranslation(0, 0.46, 0), 1.2, 0.06, 1.2, null);
  const g = mb.build();
  const p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, Math.atan2(p.getZ(i), p.getX(i)) * 0.75, p.getY(i));
  return finish([{ geometry: g, material: mat }]);
}

export function makeDish(mats) {
  const pts = [];
  for (let i = 0; i <= 10; i++) { const r = (i / 10) * 0.45; pts.push(new THREE.Vector2(r, r * r * 0.9)); }
  const dish = new THREE.LatheGeometry(pts, 24);
  const back = dish.clone();
  dish.rotateX(-Math.PI / 2.6).translate(0, 1.1, 0.0);
  back.scale(-1, 1, 1).rotateX(-Math.PI / 2.6).translate(0, 1.1, -0.004);
  const mb = new MeshBuilder();
  mb.geometry(dish, new THREE.Matrix4());
  mb.geometry(back, new THREE.Matrix4());
  const arm = new MeshBuilder();
  arm.geometry(new THREE.CylinderGeometry(0.03, 0.035, 1.1, 8), new THREE.Matrix4().makeTranslation(0, 0.55, -0.08));
  const a = new THREE.Matrix4().makeTranslation(0, 1.25, 0.32).multiply(new THREE.Matrix4().makeRotationX(Math.PI / 2 - 0.65));
  arm.geometry(new THREE.CylinderGeometry(0.012, 0.012, 0.62, 6), a);
  arm.box(new THREE.Matrix4().makeTranslation(0, 1.5, 0.55), 0.07, 0.07, 0.12, null);
  arm.box(new THREE.Matrix4().makeTranslation(0, 0.02, -0.08), 0.35, 0.04, 0.35, null);
  return finish([{ geometry: mb.build(), material: mats.dish }, { geometry: arm.build(), material: mats.metal }]);
}

export function makeAntenna(mat) {
  const mb = new MeshBuilder();
  const rod = new THREE.CylinderGeometry(0.018, 0.018, 1, 6);
  mb.geometry(rod, new THREE.Matrix4().compose(new THREE.Vector3(0, 2.0, 0), new THREE.Quaternion(), new THREE.Vector3(1.4, 4.0, 1.4)));
  for (const [y, len, rot] of [[3.6, 1.6, 0], [2.9, 1.2, 0.6]]) {
    const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), rot);
    const boom = new THREE.Matrix4().compose(new THREE.Vector3(0, y, 0), q.clone().multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), Math.PI / 2)), new THREE.Vector3(0.8, len, 0.8));
    mb.geometry(rod, boom);
    for (let i = 0; i < 7; i++) {
      const x = -len / 2 + (i + 0.5) * (len / 7);
      const el = new THREE.Matrix4().compose(new THREE.Vector3(x, y, 0).applyQuaternion(q).setY(y), q.clone().multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), Math.PI / 2)), new THREE.Vector3(0.5, 0.5 + (7 - i) * 0.06, 0.5));
      mb.geometry(rod, el);
    }
  }
  // guy wires
  for (let k = 0; k < 3; k++) {
    const a = (k / 3) * Math.PI * 2;
    const base = new THREE.Vector3(Math.cos(a) * 1.4, 0, Math.sin(a) * 1.4), top = new THREE.Vector3(0, 3.2, 0);
    const mid = base.clone().add(top).multiplyScalar(0.5), len = base.distanceTo(top);
    const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), top.clone().sub(base).normalize());
    mb.geometry(rod, new THREE.Matrix4().compose(mid, q, new THREE.Vector3(0.3, len, 0.3)));
  }
  return finish([{ geometry: mb.build(), material: mat }]);
}

/** Open-backed cage box (unit size, base at y=0, back at z=-0.5). */
export function makeCage(mat) {
  const mb = new MeshBuilder();
  const M = new THREE.Matrix4().makeTranslation(0, 0.5, 0);
  mb.box(M, 1, 1, 1, null, { faces: 'pz px nx py ny', uvScale: 1 });
  return finish([{ geometry: mb.build(), material: mat, castShadow: true }]);
}

function finish(parts) {
  const box = new THREE.Box3();
  for (const p of parts) { p.geometry.computeBoundingBox(); p.geometry.computeBoundingSphere(); box.union(p.geometry.boundingBox); }
  return { parts, box, size: box.getSize(new THREE.Vector3()) };
}

import * as THREE from 'three';

const _v = new THREE.Vector3();
const _n = new THREE.Vector3();
const _nm = new THREE.Matrix3();

/**
 * Accumulates triangles (positions / normals / uvs / colours / custom attributes)
 * and produces one BufferGeometry. Used for all procedural architecture so a whole
 * city block becomes a handful of draw calls.
 */
export class MeshBuilder {
  constructor(extra = {}) {
    this.pos = []; this.nor = []; this.uv = []; this.col = []; this.idx = [];
    this.extra = {}; // name -> { size, data }
    for (const [k, size] of Object.entries(extra)) this.extra[k] = { size, data: [] };
    this.count = 0;
  }

  _vert(p, n, u, v, c, ex) {
    this.pos.push(p.x, p.y, p.z);
    this.nor.push(n.x, n.y, n.z);
    this.uv.push(u, v);
    this.col.push(c ? c.r : 1, c ? c.g : 1, c ? c.b : 1);
    for (const k in this.extra) {
      const e = this.extra[k];
      const val = ex?.[k];
      for (let i = 0; i < e.size; i++) e.data.push(val ? (Array.isArray(val) ? val[i] : val) : 0);
    }
    return this.count++;
  }

  /** a,b,c,d counter-clockwise seen from the front; uvs = [u0,v0,u1,v1,u2,v2,u3,v3] */
  quad(a, b, c, d, n, uvs, color, ex) {
    const i0 = this._vert(a, n, uvs[0], uvs[1], color, ex);
    const i1 = this._vert(b, n, uvs[2], uvs[3], color, ex);
    const i2 = this._vert(c, n, uvs[4], uvs[5], color, ex);
    const i3 = this._vert(d, n, uvs[6], uvs[7], color, ex);
    this.idx.push(i0, i1, i2, i0, i2, i3);
  }

  /** Like quad() but fixes the winding so the face points along n. */
  quadAuto(a, b, c, d, n, uvs, color, ex) {
    const e1 = new THREE.Vector3().subVectors(b, a), e2 = new THREE.Vector3().subVectors(c, a);
    if (e1.cross(e2).dot(n) < 0) this.quad(a, d, c, b, n, [uvs[0], uvs[1], uvs[6], uvs[7], uvs[4], uvs[5], uvs[2], uvs[3]], color, ex);
    else this.quad(a, b, c, d, n, uvs, color, ex);
  }

  /**
   * Quad on a planar frame: origin o, tangent t (u axis), up y (v axis), normal n.
   * Rectangle covers u0..u1, v0..v1 at depth w (along n). UVs are in metres + uvOff.
   */
  frameQuad(f, u0, v0, u1, v1, w, color, ex, uvOff = 0) {
    const a = f.at(u0, v0, w), b = f.at(u1, v0, w), c = f.at(u1, v1, w), d = f.at(u0, v1, w);
    this.quad(a, b, c, d, f.n, [u0 + uvOff, v0, u1 + uvOff, v0, u1 + uvOff, v1, u0 + uvOff, v1], color, ex);
  }

  /** Oriented box. m: Matrix4 placing a unit-centred box; size in metres. faces: string subset of 'pxnxpynypznz'. */
  box(m, sx, sy, sz, color, opts = {}) {
    const faces = opts.faces ?? 'px nx py ny pz nz';
    const s = opts.uvScale ?? 1;
    const uo = opts.uvOffset ?? 0;
    _nm.getNormalMatrix(m);
    const hx = sx / 2, hy = sy / 2, hz = sz / 2;
    const P = (x, y, z) => new THREE.Vector3(x, y, z).applyMatrix4(m);
    const N = (x, y, z) => new THREE.Vector3(x, y, z).applyMatrix3(_nm).normalize();
    const add = (key, a, b, c, d, n, w, h) => {
      if (!faces.includes(key)) return;
      this.quad(a, b, c, d, n, [uo, 0, uo + w * s, 0, uo + w * s, h * s, uo, h * s], color, opts.ex);
    };
    add('pz', P(-hx, -hy, hz), P(hx, -hy, hz), P(hx, hy, hz), P(-hx, hy, hz), N(0, 0, 1), sx, sy);
    add('nz', P(hx, -hy, -hz), P(-hx, -hy, -hz), P(-hx, hy, -hz), P(hx, hy, -hz), N(0, 0, -1), sx, sy);
    add('px', P(hx, -hy, hz), P(hx, -hy, -hz), P(hx, hy, -hz), P(hx, hy, hz), N(1, 0, 0), sz, sy);
    add('nx', P(-hx, -hy, -hz), P(-hx, -hy, hz), P(-hx, hy, hz), P(-hx, hy, -hz), N(-1, 0, 0), sz, sy);
    add('py', P(-hx, hy, hz), P(hx, hy, hz), P(hx, hy, -hz), P(-hx, hy, -hz), N(0, 1, 0), sx, sz);
    add('ny', P(-hx, -hy, -hz), P(hx, -hy, -hz), P(hx, -hy, hz), P(-hx, -hy, hz), N(0, -1, 0), sx, sz);
  }

  /** Merge an existing THREE geometry (indexed or not) with a transform. */
  geometry(g, m, color, ex) {
    const p = g.attributes.position, nn = g.attributes.normal, uu = g.attributes.uv;
    _nm.getNormalMatrix(m);
    const base = this.count;
    for (let i = 0; i < p.count; i++) {
      _v.fromBufferAttribute(p, i).applyMatrix4(m);
      if (nn) _n.fromBufferAttribute(nn, i).applyMatrix3(_nm).normalize(); else _n.set(0, 1, 0);
      this._vert(_v, _n, uu ? uu.getX(i) : 0, uu ? uu.getY(i) : 0, color, ex);
    }
    if (g.index) for (let i = 0; i < g.index.count; i++) this.idx.push(base + g.index.getX(i));
    else for (let i = 0; i < p.count; i++) this.idx.push(base + i);
  }

  get empty() { return this.count === 0; }

  build() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.nor, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(this.uv, 2));
    g.setAttribute('color', new THREE.Float32BufferAttribute(this.col, 3));
    for (const [k, e] of Object.entries(this.extra)) g.setAttribute(k, new THREE.Float32BufferAttribute(e.data, e.size));
    g.setIndex(this.count > 65535 ? new THREE.Uint32BufferAttribute(this.idx, 1) : new THREE.Uint16BufferAttribute(this.idx, 1));
    g.computeBoundingSphere();
    g.computeBoundingBox();
    return g;
  }
}

/** A planar frame for facade work: world = o + t*u + up*v + n*w */
export class Frame {
  constructor(o, t, n) {
    this.o = o.clone(); this.t = t.clone().normalize(); this.n = n.clone().normalize();
    this.y = new THREE.Vector3().crossVectors(this.n, this.t).normalize();
  }
  at(u, v, w = 0) {
    return new THREE.Vector3().copy(this.o).addScaledVector(this.t, u).addScaledVector(this.y, v).addScaledVector(this.n, w);
  }
  /** Matrix placing a unit box centred at (u,v,w) aligned with the frame. */
  matrix(u, v, w) {
    const m = new THREE.Matrix4().makeBasis(this.t, this.y, this.n);
    m.setPosition(this.at(u, v, w));
    return m;
  }
}

/** Convert a (possibly quantised / interleaved) geometry into plain float attributes. */
export function toFloatGeometry(g, keep = ['position', 'normal', 'uv']) {
  const out = new THREE.BufferGeometry();
  for (const name of keep) {
    const a = g.attributes[name];
    if (!a) continue;
    const arr = new Float32Array(a.count * a.itemSize);
    for (let i = 0; i < a.count; i++) for (let k = 0; k < a.itemSize; k++) arr[i * a.itemSize + k] = a.getComponent(i, k);
    out.setAttribute(name, new THREE.BufferAttribute(arr, a.itemSize));
  }
  if (g.index) out.setIndex(new THREE.BufferAttribute(Uint32Array.from(g.index.array), 1));
  else {
    const n = g.attributes.position.count;
    const seq = new Uint32Array(n);
    for (let i = 0; i < n; i++) seq[i] = i;
    out.setIndex(new THREE.BufferAttribute(seq, 1));
  }
  if (!out.attributes.uv) out.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(out.attributes.position.count * 2), 2));
  if (!out.attributes.normal) out.computeVertexNormals();
  return out;
}

/** Sagging cable between two points. */
export function catenaryPoints(a, b, sag, segments = 16) {
  const pts = [];
  for (let i = 0; i <= segments; i++) {
    const t = i / segments;
    const p = new THREE.Vector3().lerpVectors(a, b, t);
    p.y -= sag * 4 * t * (1 - t);
    pts.push(p);
  }
  return pts;
}

/** Thin tube along points, merged into a MeshBuilder (cheap 4-sided cables). */
export function addTube(mb, pts, radius, color, sides = 4) {
  const up = new THREE.Vector3(0, 1, 0);
  const rings = [];
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i];
    const d = new THREE.Vector3().subVectors(pts[Math.min(i + 1, pts.length - 1)], pts[Math.max(i - 1, 0)]).normalize();
    let side = new THREE.Vector3().crossVectors(d, up);
    if (side.lengthSq() < 1e-4) side.set(1, 0, 0);
    side.normalize();
    const nrm = new THREE.Vector3().crossVectors(side, d).normalize();
    const ring = [];
    for (let s = 0; s < sides; s++) {
      const ang = (s / sides) * Math.PI * 2;
      const dir = new THREE.Vector3().addScaledVector(side, Math.cos(ang)).addScaledVector(nrm, Math.sin(ang));
      ring.push({ p: p.clone().addScaledVector(dir, radius), n: dir });
    }
    rings.push(ring);
  }
  for (let i = 0; i < rings.length - 1; i++) {
    for (let s = 0; s < sides; s++) {
      const a = rings[i][s], b = rings[i][(s + 1) % sides], c = rings[i + 1][(s + 1) % sides], d = rings[i + 1][s];
      const n = new THREE.Vector3().addVectors(a.n, b.n).normalize();
      mb.quad(a.p, b.p, c.p, d.p, n, [0, i, 1, i, 1, i + 1, 0, i + 1], color);
    }
  }
}

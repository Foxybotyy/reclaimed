import * as THREE from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';

const BASE = import.meta.env.BASE_URL + 'assets/';

// Sun azimuth is a world XZ direction (x = east, z = south).
export const SKY_PRESETS = {
  golden: { hdri: 'drackenstein_quarry_puresky', azimuth: [-0.995, 0.1], minElevation: 18, sunRatio: 3.2 },
  day: { hdri: 'kloofendal_48d_partly_cloudy_puresky', azimuth: [-0.55, 0.83], minElevation: 0, sunRatio: 4.5 },
  mist: { hdri: 'kloofendal_28d_misty_puresky', azimuth: [0.85, 0.52], minElevation: 0, sunRatio: 1.4 },
};

function analyse(data, W, H) {
  const lum = (i) => 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2];
  let best = -1, bx = 0, by = 0, skySum = 0, skyW = 0, horW = 0;
  const hor = [0, 0, 0], sky = [0, 0, 0];
  for (let y = 0; y < H / 2; y++) {
    const lat = (0.5 - (y + 0.5) / H) * Math.PI;
    const w = Math.cos(lat) * Math.sin(Math.max(lat, 1e-4));
    for (let x = 0; x < W; x += 2) {
      const i = (y * W + x) * 4;
      const l = lum(i);
      if (l > best) { best = l; bx = x; by = y; }
      const lc = Math.min(l, 50), s = lc / Math.max(l, 1e-6);
      skySum += lc * w; skyW += w;
      for (let k = 0; k < 3; k++) sky[k] += data[i + k] * s * w;
      if (lat < 0.17) { const hw = Math.cos(lat); for (let k = 0; k < 3; k++) hor[k] += data[i + k] * s * hw; horW += hw; }
    }
  }
  const sc = [0, 0, 0];
  for (let dy = -6; dy <= 6; dy++) for (let dx = -6; dx <= 6; dx++) {
    const x = (bx + dx + W) % W, y = Math.min(H - 1, Math.max(0, by + dy));
    const i = (y * W + x) * 4;
    for (let k = 0; k < 3; k++) sc[k] += data[i + k];
  }
  const m = Math.max(...sc);
  return {
    bx, by, skyAvg: skySum / skyW,
    sunColor: sc.map((v) => v / m),
    sky: sky.map((v) => v / skyW),
    horizon: hor.map((v) => v / horW),
  };
}

function encodeRGBE(data, W, H) {
  const head = new TextEncoder().encode(`#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y ${H} +X ${W}\n`);
  const rowBytes = 4 + 4 * (W + Math.ceil(W / 128));
  const out = new Uint8Array(head.length + rowBytes * H);
  out.set(head, 0);
  let o = head.length;
  const ch = [new Uint8Array(W), new Uint8Array(W), new Uint8Array(W), new Uint8Array(W)];
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const i = (y * W + x) * 4;
      const r = data[i], g = data[i + 1], b = data[i + 2];
      const v = Math.max(r, g, b);
      if (v < 1e-32) { ch[0][x] = ch[1][x] = ch[2][x] = ch[3][x] = 0; continue; }
      let e = Math.ceil(Math.log2(v));
      if (v / Math.pow(2, e) >= 1) e++;
      const sc = 256 / Math.pow(2, e);
      ch[0][x] = Math.min(255, Math.floor(r * sc)); ch[1][x] = Math.min(255, Math.floor(g * sc)); ch[2][x] = Math.min(255, Math.floor(b * sc));
      ch[3][x] = e + 128;
    }
    out[o++] = 2; out[o++] = 2; out[o++] = W >> 8; out[o++] = W & 255;
    for (let c = 0; c < 4; c++) {
      for (let x = 0; x < W; x += 128) {
        const n = Math.min(128, W - x);
        out[o++] = n;
        out.set(ch[c].subarray(x, x + n), o);
        o += n;
      }
    }
  }
  return out.subarray(0, o);
}

export async function bakeSkies(put, log) {
  const loader = new HDRLoader();
  loader.setDataType(THREE.FloatType);
  const result = {};
  for (const [name, p] of Object.entries(SKY_PRESETS)) {
    const tex = await loader.loadAsync(BASE + `hdri/${p.hdri}.hdr`);
    const { data, width: W, height: H } = tex.image;
    const a = analyse(data, W, H);
    // clamp the sun disc out of the environment light (the DirectionalLight replaces it)
    const clampL = a.skyAvg * 7;
    for (let i = 0; i < data.length; i += 4) {
      const l = 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2];
      if (l > clampL) { const k = clampL / l; data[i] *= k; data[i + 1] *= k; data[i + 2] *= k; }
    }
    // rotate columns so the sun lands on the wanted azimuth. Godot's panorama maps
    // u = atan(x, -z) / 2pi, a quarter turn from three.js' equirect u = atan(z, x) / 2pi + 0.5.
    const uHave = (a.bx + 0.5) / W;
    const phiHave = (uHave - 0.5) * Math.PI * 2;
    const phiWant = Math.atan2(p.azimuth[1], p.azimuth[0]);
    const shift = Math.round(((phiHave - phiWant) / (Math.PI * 2) + 0.25) * W);
    const rot = new Float32Array(data.length);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const sx = (((x + shift) % W) + W) % W;
      rot.set(data.subarray((y * W + sx) * 4, (y * W + sx) * 4 + 4), (y * W + x) * 4);
    }
    const lat = (0.5 - (a.by + 0.5) / H) * Math.PI;
    const el = Math.max(lat, THREE.MathUtils.degToRad(p.minElevation));
    const sun = [Math.cos(phiWant) * Math.cos(el), Math.sin(el), Math.sin(phiWant) * Math.cos(el)];
    await put(`assets/sky/${name}.hdr`, encodeRGBE(rot, W, H));
    result[name] = {
      file: `res://assets/sky/${name}.hdr`, sun, skyElevationDeg: THREE.MathUtils.radToDeg(lat), sunColor: a.sunColor,
      skyAvg: a.skyAvg, sunIntensity: p.sunRatio * Math.PI * a.skyAvg, sky: a.sky, horizon: a.horizon,
    };
    log(`sky ${name}: sun el ${THREE.MathUtils.radToDeg(lat).toFixed(1)}° (used ${THREE.MathUtils.radToDeg(el).toFixed(1)}°), skyAvg ${a.skyAvg.toFixed(3)}`);
    tex.dispose();
  }
  await put('level/sky.json', JSON.stringify(result, null, 1));
}

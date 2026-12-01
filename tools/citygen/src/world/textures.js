import * as THREE from 'three';
import { RNG } from '../util/rng.js';

// Procedurally painted textures: weathered signboards, window cages, vines, litter.

const H_TEXT = ['MOVIE THEATER', 'SUPERMARKET', 'HOSTEL', 'PHARMACY', 'NOODLE HOUSE', 'HARDWARE', 'LAUNDRY', 'TAILOR',
  'KARAOKE', 'HOTEL', 'BAKERY', 'CLINIC', 'ELECTRONICS', 'BOOKS', 'TEA HOUSE', 'MOTEL', 'DENTAL', 'GOLD & JEWELLERY',
  'CAFE', 'BAR', '약국', '편의점', '치킨', '노래방', '식당', '세탁소', '부동산', '미용실', '酒家', '藥房', '茶餐廳', '旅館'];
const V_TEXT = ['大押', '金行', '士多', '冰室', '酒樓', '藥房', '旅館', '牙科', '當舖', '麻雀', '茶樓', '書局', '五金', '洗衣',
  '理髮', '眼鏡', '약국', '병원', '식당', '모텔', '커피', '노래', '치과', '여관', '酒家', '粥麵', '電器', '鐘錶', '影樓', '時裝', '海鮮', '涼茶'];
const BG = ['#8c1d18', '#1d2f5c', '#1e5a3a', '#e8e4d8', '#e0b52a', '#1a1a1a', '#1f6b6b', '#c45a1b', '#5b2a6e', '#d8d2c0'];

function fontFor(text, px) {
  if (/[가-힯]/.test(text)) return `bold ${px}px "Malgun Gothic", "Apple SD Gothic Neo", sans-serif`;
  if (/[一-鿿]/.test(text)) return `bold ${px}px "Microsoft JhengHei", "Microsoft YaHei", "PingFang TC", serif`;
  return `${px}px Impact, "Arial Black", "Haettenschweiler", sans-serif`;
}

function contrast(bg) {
  const c = new THREE.Color(bg);
  const l = c.r * 0.3 + c.g * 0.59 + c.b * 0.11;
  return l > 0.5 ? ['#7a1410', '#1a1a1a', '#173a7a'] : ['#f2ead5', '#f0c94a', '#f4f4f4'];
}

function weather(ctx, x, y, w, h, rng, strength = 1) {
  ctx.save();
  ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
  // sun fade
  ctx.globalCompositeOperation = 'screen';
  const g = ctx.createLinearGradient(x, y, x, y + h);
  g.addColorStop(0, `rgba(200,195,180,${0.25 * strength})`); g.addColorStop(1, 'rgba(120,120,110,0.05)');
  ctx.fillStyle = g; ctx.fillRect(x, y, w, h);
  ctx.globalCompositeOperation = 'multiply';
  // grime blotches
  for (let i = 0; i < 26 * strength; i++) {
    const cx = x + rng.next() * w, cy = y + h * (0.3 + rng.next() * 0.9), r = 10 + rng.next() * Math.min(w, h) * 0.6;
    const rg = ctx.createRadialGradient(cx, cy, 0, cx, cy, r);
    rg.addColorStop(0, `rgba(70,60,45,${0.35 * rng.next()})`); rg.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = rg; ctx.fillRect(x, y, w, h);
  }
  // rust streaks from fixings
  ctx.globalCompositeOperation = 'source-over';
  for (let i = 0; i < 6 * strength; i++) {
    const sx = x + rng.next() * w, sy = y + rng.next() * h * 0.4, len = h * (0.2 + rng.next() * 0.8);
    const lg = ctx.createLinearGradient(sx, sy, sx, sy + len);
    lg.addColorStop(0, 'rgba(110,55,25,0.55)'); lg.addColorStop(1, 'rgba(110,55,25,0)');
    ctx.fillStyle = lg; ctx.fillRect(sx, sy, 1.5 + rng.next() * 3, len);
  }
  // chipped paint
  for (let i = 0; i < 40 * strength; i++) {
    ctx.fillStyle = rng.chance(0.5) ? 'rgba(150,145,135,0.7)' : 'rgba(60,50,40,0.6)';
    const px = x + rng.next() * w, py = y + rng.next() * h, s = 1 + rng.next() * 5;
    ctx.beginPath(); ctx.ellipse(px, py, s, s * (0.4 + rng.next()), rng.next() * 3, 0, Math.PI * 2); ctx.fill();
  }
  ctx.restore();
}

function noiseOverlay(ctx, W, H, rng, amt = 18) {
  const img = ctx.getImageData(0, 0, W, H);
  const d = img.data;
  for (let i = 0; i < d.length; i += 4) {
    const n = (rng.next() - 0.5) * amt;
    d[i] += n; d[i + 1] += n; d[i + 2] += n;
  }
  ctx.putImageData(img, 0, 0);
}

export function createSignAtlas() {
  const W = 2048, H = 2048;
  const cv = document.createElement('canvas');
  cv.width = W; cv.height = H;
  const ctx = cv.getContext('2d');
  const rng = new RNG(4242);
  const rects = { h: [], v: [] };
  ctx.fillStyle = '#333'; ctx.fillRect(0, 0, W, H);

  const drawSign = (x, y, w, h, text, vertical) => {
    const bg = rng.pick(BG);
    const [fg] = [rng.pick(contrast(bg))];
    ctx.fillStyle = bg; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = fg; ctx.lineWidth = 3 + rng.next() * 5;
    const inset = 8 + rng.next() * 6;
    if (rng.chance(0.7)) ctx.strokeRect(x + inset, y + inset, w - inset * 2, h - inset * 2);
    ctx.fillStyle = fg; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    if (!vertical) {
      let px = h * 0.62;
      ctx.font = fontFor(text, px);
      const tw = ctx.measureText(text).width;
      if (tw > w * 0.86) { px *= (w * 0.86) / tw; ctx.font = fontFor(text, px); }
      ctx.fillText(text, x + w / 2, y + h / 2 + h * 0.03);
    } else {
      const chars = [...text];
      const step = (h - 40) / chars.length;
      const px = Math.min(w * 0.72, step * 0.85);
      ctx.font = fontFor(text, px);
      chars.forEach((ch, i) => ctx.fillText(ch, x + w / 2, y + 20 + step * (i + 0.5)));
    }
    // a few dead bulbs / bolts
    ctx.fillStyle = 'rgba(30,30,30,0.8)';
    for (const [bx, by] of [[x + 10, y + 10], [x + w - 10, y + 10], [x + 10, y + h - 10], [x + w - 10, y + h - 10]]) {
      ctx.beginPath(); ctx.arc(bx, by, 3.5, 0, Math.PI * 2); ctx.fill();
    }
    weather(ctx, x, y, w, h, rng, 0.8 + rng.next() * 0.8);
  };

  for (let i = 0; i < 32; i++) {
    const x = (i % 4) * 512, y = Math.floor(i / 4) * 128;
    drawSign(x + 2, y + 2, 508, 124, H_TEXT[i % H_TEXT.length], false);
    rects.h.push([x / W, 1 - (y + 128) / H, 512 / W, 128 / H]);
  }
  for (let i = 0; i < 32; i++) {
    const x = (i % 16) * 128, y = 1024 + Math.floor(i / 16) * 512;
    drawSign(x + 2, y + 2, 124, 508, V_TEXT[i % V_TEXT.length], true);
    rects.v.push([x / W, 1 - (y + 512) / H, 128 / W, 512 / H]);
  }
  noiseOverlay(ctx, W, H, rng, 16);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return { texture: tex, rects };
}

/** Rusty security cage / window grille with alpha. */
export function createCageTexture() {
  const S = 512;
  const cv = document.createElement('canvas');
  cv.width = cv.height = S;
  const ctx = cv.getContext('2d');
  const rng = new RNG(99);
  ctx.clearRect(0, 0, S, S);
  const bar = (x0, y0, x1, y1, w) => {
    ctx.strokeStyle = `rgb(${70 + rng.next() * 40},${45 + rng.next() * 25},${30 + rng.next() * 15})`;
    ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
  };
  for (let i = 0; i <= 8; i++) bar(i * S / 8, 0, i * S / 8, S, 7);
  for (let i = 0; i <= 4; i++) bar(0, i * S / 4, S, i * S / 4, 9);
  // decorative diagonals
  for (let i = 0; i < 4; i++) bar(i * S / 4, S / 2, (i + 0.5) * S / 4, S / 4, 4);
  ctx.strokeStyle = 'rgb(60,40,28)'; ctx.lineWidth = 16; ctx.strokeRect(0, 0, S, S);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

/**
 * Hanging-vine / ivy strip textures built from real photographed leaves
 * (cropped from the Poly Haven tree leaf atlas). Returns { vine, ivy } canvas textures.
 */
export async function createVineTextures(leafImageUrl) {
  const img = await new Promise((res, rej) => {
    const im = new Image();
    im.onload = () => res(im);
    im.onerror = rej;
    im.src = leafImageUrl;
  });
  // leaf rects in the 1k atlas (normalised): top row 5 leaves, bottom row 3
  const leaves = [
    [0.01, 0.01, 0.2, 0.39], [0.2, 0.01, 0.2, 0.39], [0.4, 0.01, 0.2, 0.39], [0.6, 0.01, 0.2, 0.39], [0.8, 0.01, 0.2, 0.39],
    [0.02, 0.6, 0.24, 0.39], [0.27, 0.6, 0.24, 0.39], [0.53, 0.6, 0.24, 0.39],
  ];
  const iw = img.width, ih = img.height;
  const rng = new RNG(31);

  const drawLeaf = (ctx, x, y, size, ang, tint) => {
    const r = rng.pick(leaves);
    ctx.save();
    ctx.translate(x, y); ctx.rotate(ang);
    ctx.filter = tint;
    const w = size * (r[2] / r[3]), h = size;
    ctx.drawImage(img, r[0] * iw, r[1] * ih, r[2] * iw, r[3] * ih, -w / 2, -h * 0.1, w, h);
    ctx.restore();
  };
  const tints = ['brightness(0.95)', 'brightness(0.8) saturate(1.1)', 'brightness(1.05) hue-rotate(-8deg)', 'brightness(0.7)', 'brightness(0.9) hue-rotate(10deg) saturate(0.9)'];

  // Vine strip: tileable vertically, 256 x 1024, a few stems with leaves
  const vine = document.createElement('canvas');
  vine.width = 256; vine.height = 1024;
  let ctx = vine.getContext('2d');
  for (let s = 0; s < 3; s++) {
    const baseX = 50 + s * 75 + rng.range(-15, 15);
    ctx.strokeStyle = 'rgba(70,58,35,0.95)'; ctx.lineWidth = 3;
    ctx.beginPath();
    for (let y = -20; y <= 1044; y += 16) {
      const x = baseX + Math.sin((y / 1024) * Math.PI * 2 * 2 + s) * 16;
      if (y === -20) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.stroke();
    for (let y = 0; y < 1024; y += 18) {
      const x = baseX + Math.sin((y / 1024) * Math.PI * 2 * 2 + s) * 16;
      const side = rng.chance(0.5) ? -1 : 1;
      const yy = y + rng.range(-6, 6);
      for (const dy of [0, 1024, -1024]) drawLeaf(ctx, x + side * 4, yy + dy, rng.range(34, 58), side * rng.range(0.6, 1.6) + Math.PI, rng.pick(tints));
    }
  }
  // Ivy patch: dense, irregular outline, 512 x 512
  const ivy = document.createElement('canvas');
  ivy.width = ivy.height = 512;
  ctx = ivy.getContext('2d');
  for (let i = 0; i < 950; i++) {
    const a = rng.next() * Math.PI * 2, rr = Math.sqrt(rng.next()) * 230 * (0.75 + 0.25 * Math.sin(a * 5 + 1));
    drawLeaf(ctx, 256 + Math.cos(a) * rr, 270 + Math.sin(a) * rr * 0.95, rng.range(26, 46), rng.next() * Math.PI * 2, rng.pick(tints));
  }
  const mk = (cv) => {
    const t = new THREE.CanvasTexture(cv);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
    t.wrapS = THREE.ClampToEdgeWrapping;
    t.wrapT = THREE.RepeatWrapping;
    return t;
  };
  return { vine: mk(vine), ivy: mk(ivy) };
}

/** Litter atlas: dead leaves, paper sheets, newspaper, cans — 4x4 cells with alpha. */
export async function createLitterTexture(leafImageUrl) {
  const img = await new Promise((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = rej; im.src = leafImageUrl; });
  const S = 1024, C = 256;
  const cv = document.createElement('canvas');
  cv.width = cv.height = S;
  const ctx = cv.getContext('2d');
  const rng = new RNG(7);
  const leaves = [[0.01, 0.01, 0.2, 0.39], [0.2, 0.01, 0.2, 0.39], [0.4, 0.01, 0.2, 0.39], [0.6, 0.01, 0.2, 0.39], [0.8, 0.01, 0.2, 0.39]];
  for (let i = 0; i < 16; i++) {
    const cx = (i % 4) * C, cy = Math.floor(i / 4) * C;
    ctx.save();
    ctx.translate(cx + C / 2, cy + C / 2);
    if (i < 8) {
      // dry leaves cluster
      for (let k = 0; k < 7; k++) {
        const r = rng.pick(leaves);
        ctx.save();
        ctx.rotate(rng.next() * Math.PI * 2);
        ctx.filter = rng.pick(['sepia(0.9) saturate(1.6) brightness(0.75)', 'sepia(0.7) hue-rotate(-20deg) brightness(0.6)', 'sepia(1) brightness(0.9)', 'brightness(0.55) sepia(0.5)']);
        const h = rng.range(70, 120), w = h * (r[2] / r[3]);
        ctx.drawImage(img, r[0] * img.width, r[1] * img.height, r[2] * img.width, r[3] * img.height, rng.range(-60, 30), rng.range(-60, 30), w, h);
        ctx.restore();
      }
    } else {
      // paper sheet / newspaper
      ctx.rotate(rng.range(-0.4, 0.4));
      const w = rng.range(120, 200), h = rng.range(150, 220);
      const paper = rng.pick(['#d9d3c2', '#cfc8b3', '#e6e0cf', '#bfb59a']);
      ctx.fillStyle = paper;
      ctx.beginPath();
      ctx.moveTo(-w / 2 + rng.range(0, 10), -h / 2);
      ctx.lineTo(w / 2, -h / 2 + rng.range(0, 14));
      ctx.lineTo(w / 2 - rng.range(0, 12), h / 2);
      ctx.lineTo(-w / 2, h / 2 - rng.range(0, 10));
      ctx.closePath(); ctx.fill();
      ctx.fillStyle = 'rgba(40,40,40,0.55)';
      const cols = i % 3 === 0 ? 3 : 1;
      for (let c = 0; c < cols; c++) for (let y = -h / 2 + 18; y < h / 2 - 12; y += 7) {
        if (rng.chance(0.85)) ctx.fillRect(-w / 2 + 12 + c * (w - 24) / cols, y, ((w - 24) / cols - 6) * rng.range(0.5, 1), 2.5);
      }
      const sg = ctx.createRadialGradient(0, 0, 10, 0, 0, w);
      sg.addColorStop(0, 'rgba(0,0,0,0)'); sg.addColorStop(1, 'rgba(70,55,30,0.45)');
      ctx.globalCompositeOperation = 'source-atop';
      ctx.fillStyle = sg; ctx.fillRect(-w, -h, w * 2, h * 2);
      ctx.globalCompositeOperation = 'source-over';
    }
    ctx.restore();
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

/** Faded road paint (lane lines / crossings) as a tileable alpha mask, 256 x 1024. */
export function createPaintTexture() {
  const cv = document.createElement('canvas');
  cv.width = 256; cv.height = 256;
  const ctx = cv.getContext('2d');
  const rng = new RNG(5);
  ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, 256, 256);
  const img = ctx.getImageData(0, 0, 256, 256);
  for (let i = 0; i < img.data.length; i += 4) {
    const x = (i / 4) % 256, y = Math.floor(i / 4 / 256);
    const n = (Math.sin(x * 0.21 + Math.sin(y * 0.13) * 2) + Math.sin(y * 0.37 + x * 0.05)) * 0.25 + rng.next() * 0.6;
    img.data[i + 3] = n > 0.42 ? 255 : n > 0.3 ? 120 : 0;
  }
  ctx.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// Renders the procedural soundscape offline (Web Audio OfflineAudioContext) into WAV files.
import { RNG } from '../util/rng.js';

const SR = 44100;
const rng = new RNG(2718);

function toWav(chans) {
  const n = chans[0].length, c = chans.length;
  const buf = new ArrayBuffer(44 + n * c * 2);
  const v = new DataView(buf);
  const str = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
  str(0, 'RIFF'); v.setUint32(4, 36 + n * c * 2, true); str(8, 'WAVE'); str(12, 'fmt ');
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, c, true); v.setUint32(24, SR, true);
  v.setUint32(28, SR * c * 2, true); v.setUint16(32, c * 2, true); v.setUint16(34, 16, true); str(36, 'data'); v.setUint32(40, n * c * 2, true);
  let o = 44;
  for (let i = 0; i < n; i++) for (let k = 0; k < c; k++) { v.setInt16(o, Math.max(-1, Math.min(1, chans[k][i])) * 32767, true); o += 2; }
  return buf;
}

function noise(ctx, seconds, color) {
  const len = Math.floor(SR * seconds);
  const b = ctx.createBuffer(2, len, SR);
  for (let ch = 0; ch < 2; ch++) {
    const d = b.getChannelData(ch);
    let b0 = 0, b1 = 0, b2 = 0, last = 0;
    for (let i = 0; i < len; i++) {
      const w = rng.next() * 2 - 1;
      if (color === 'pink') { b0 = 0.99765 * b0 + w * 0.099046; b1 = 0.963 * b1 + w * 0.2965164; b2 = 0.57 * b2 + w * 1.0526913; d[i] = (b0 + b1 + b2 + w * 0.1848) * 0.2; }
      else if (color === 'brown') { last = (last + 0.02 * w) / 1.02; d[i] = last * 3.5; }
      else d[i] = w;
    }
  }
  return b;
}

async function render(seconds, build, channels = 2) {
  const ctx = new OfflineAudioContext(channels, Math.floor(SR * seconds), SR);
  build(ctx);
  const out = await ctx.startRendering();
  return Array.from({ length: channels }, (_, i) => out.getChannelData(i).slice());
}

/** Crossfade the tail into the head so the clip loops seamlessly. */
function loopify(chans, fadeSec = 2) {
  const f = Math.floor(fadeSec * SR);
  return chans.map((d) => {
    const n = d.length - f;
    const out = d.slice(0, n);
    for (let i = 0; i < f; i++) {
      const t = i / f;
      out[i] = d[i] * Math.sqrt(t) + d[n + i] * Math.sqrt(1 - t);
    }
    return out;
  });
}

function normalize(chans, peak = 0.9) {
  let m = 0;
  for (const d of chans) for (let i = 0; i < d.length; i++) m = Math.max(m, Math.abs(d[i]));
  const k = m > 0 ? peak / m : 1;
  return chans.map((d) => d.map((v) => v * k));
}

function src(ctx, buffer, dest, loop = false) {
  const s = ctx.createBufferSource();
  s.buffer = buffer; s.loop = loop;
  s.connect(dest); s.start(0);
  return s;
}

function gustCurve(param, seconds, lo, hi, rate = 0.8) {
  let g = (lo + hi) / 2;
  for (let t = 0; t < seconds; t += 0.5) {
    g += (rng.next() - 0.5) * rate;
    g = Math.min(hi, Math.max(lo, g));
    param.setTargetAtTime(g, t, 0.6);
  }
}

export async function bakeAudio(put, log) {
  const files = {};
  const save = async (name, chans, peak = 0.9) => {
    await put(`assets/audio/${name}.wav`, toWav(normalize(chans, peak)));
    files[name] = true;
  };

  // ---- ambience loops
  await save('amb_wind', loopify(await render(42, (ctx) => {
    const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.Q.value = 0.7;
    const g = ctx.createGain(); lp.connect(g); g.connect(ctx.destination);
    src(ctx, noise(ctx, 42, 'brown'), lp);
    gustCurve(lp.frequency, 42, 220, 900, 260);
    gustCurve(g.gain, 42, 0.25, 1.0, 0.35);
    const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.Q.value = 7;
    const g2 = ctx.createGain(); bp.connect(g2); g2.connect(ctx.destination);
    src(ctx, noise(ctx, 42, 'pink'), bp);
    gustCurve(bp.frequency, 42, 600, 1400, 200);
    gustCurve(g2.gain, 42, 0.0, 0.08, 0.04);
  })), 0.8);

  await save('amb_leaves', loopify(await render(32, (ctx) => {
    const hp = ctx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 2400;
    const g = ctx.createGain(); hp.connect(g); g.connect(ctx.destination);
    src(ctx, noise(ctx, 32, 'pink'), hp);
    gustCurve(g.gain, 32, 0.05, 1.0, 0.5);
  })), 0.6);

  await save('amb_water', loopify(await render(26, (ctx) => {
    const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 650; bp.Q.value = 0.8;
    const g = ctx.createGain(); g.gain.value = 0.7; bp.connect(g); g.connect(ctx.destination);
    src(ctx, noise(ctx, 26, 'pink'), bp);
    gustCurve(bp.frequency, 26, 450, 900, 120);
    for (let t = 0.2; t < 25; t += rng.range(0.08, 0.6)) {
      const o = ctx.createOscillator(); o.type = 'sine';
      const f = rng.range(700, 1900);
      o.frequency.setValueAtTime(f, t); o.frequency.exponentialRampToValueAtTime(f * 0.45, t + 0.06);
      const og = ctx.createGain(); og.gain.setValueAtTime(0, t); og.gain.linearRampToValueAtTime(rng.range(0.03, 0.12), t + 0.005); og.gain.exponentialRampToValueAtTime(0.0001, t + 0.08);
      const pan = ctx.createStereoPanner(); pan.pan.value = rng.range(-0.8, 0.8);
      o.connect(og); og.connect(pan); pan.connect(ctx.destination); o.start(t); o.stop(t + 0.1);
    }
  })), 0.7);

  await save('amb_rumble', loopify(await render(32, (ctx) => {
    const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 110;
    lp.connect(ctx.destination);
    src(ctx, noise(ctx, 32, 'brown'), lp);
  })), 0.7);

  // ---- birds
  for (let v = 0; v < 10; v++) {
    await save(`bird_${v}`, await render(2.2, (ctx) => {
      const kind = v % 4;
      const notes = kind === 0 ? rng.int(4, 9) : kind === 1 ? rng.int(2, 3) : kind === 2 ? 1 : rng.int(3, 5);
      const base = rng.range(2000, 4300);
      for (let n = 0; n < notes; n++) {
        const st = 0.05 + n * (kind === 0 ? 0.085 : kind === 1 ? 0.24 : 0.16);
        const o = ctx.createOscillator(); o.type = 'sine';
        const f = base * (1 + (rng.next() - 0.5) * 0.15);
        let dur;
        if (kind === 0) { o.frequency.setValueAtTime(f, st); o.frequency.exponentialRampToValueAtTime(f * 1.35, st + 0.05); dur = 0.065; }
        else if (kind === 1) { o.frequency.setValueAtTime(f * 1.3, st); o.frequency.exponentialRampToValueAtTime(f * 0.7, st + 0.18); dur = 0.2; }
        else if (kind === 2) { o.frequency.setValueAtTime(f * 0.55, st); o.frequency.linearRampToValueAtTime(f * 0.85, st + 0.3); o.frequency.linearRampToValueAtTime(f * 0.6, st + 0.55); dur = 0.6; }
        else { o.frequency.setValueAtTime(f, st); o.frequency.setValueAtTime(f * 1.25, st + 0.04); o.frequency.exponentialRampToValueAtTime(f * 0.9, st + 0.1); dur = 0.12; }
        // slight FM warble for realism
        const lfo = ctx.createOscillator(); lfo.frequency.value = rng.range(30, 70);
        const lg = ctx.createGain(); lg.gain.value = f * 0.03; lfo.connect(lg); lg.connect(o.frequency);
        const g = ctx.createGain();
        g.gain.setValueAtTime(0, st); g.gain.linearRampToValueAtTime(0.5, st + 0.008); g.gain.exponentialRampToValueAtTime(0.0001, st + dur);
        o.connect(g); g.connect(ctx.destination);
        o.start(st); o.stop(st + dur + 0.02); lfo.start(st); lfo.stop(st + dur + 0.02);
      }
    }, 1), 0.7);
  }

  // ---- footsteps
  for (let v = 0; v < 6; v++) {
    await save(`step_hard_${v}`, await render(0.3, (ctx) => {
      const b = noise(ctx, 0.3, 'white');
      const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = rng.range(500, 1100); bp.Q.value = 1.1;
      const g = ctx.createGain(); g.gain.setValueAtTime(0.9, 0); g.gain.exponentialRampToValueAtTime(0.001, 0.09);
      const s = ctx.createBufferSource(); s.buffer = b; s.connect(bp); bp.connect(g); g.connect(ctx.destination); s.start(0);
      // heel thump
      const o = ctx.createOscillator(); o.frequency.setValueAtTime(rng.range(90, 130), 0); o.frequency.exponentialRampToValueAtTime(45, 0.07);
      const og = ctx.createGain(); og.gain.setValueAtTime(0.7, 0); og.gain.exponentialRampToValueAtTime(0.001, 0.08);
      o.connect(og); og.connect(ctx.destination); o.start(0); o.stop(0.1);
      // gritty scuff
      for (let k = 0; k < 6; k++) {
        const t = 0.02 + rng.next() * 0.1;
        const sg = ctx.createGain(); sg.gain.setValueAtTime(0, t); sg.gain.linearRampToValueAtTime(rng.range(0.1, 0.3), t + 0.002); sg.gain.exponentialRampToValueAtTime(0.001, t + 0.015);
        const hp = ctx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 3000;
        const ss = ctx.createBufferSource(); ss.buffer = b; ss.connect(hp); hp.connect(sg); sg.connect(ctx.destination); ss.start(t, rng.next() * 0.1);
      }
    }, 1), 0.8);
    await save(`step_grass_${v}`, await render(0.35, (ctx) => {
      const b = noise(ctx, 0.35, 'white');
      for (let k = 0; k < 14; k++) {
        const t = rng.next() * 0.16;
        const hp = ctx.createBiquadFilter(); hp.type = 'bandpass'; hp.frequency.value = rng.range(1800, 5200); hp.Q.value = 0.9;
        const g = ctx.createGain(); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(rng.range(0.15, 0.5), t + 0.004); g.gain.exponentialRampToValueAtTime(0.001, t + rng.range(0.02, 0.06));
        const s = ctx.createBufferSource(); s.buffer = b; s.connect(hp); hp.connect(g); g.connect(ctx.destination); s.start(t, rng.next() * 0.15);
      }
      const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 400;
      const g = ctx.createGain(); g.gain.setValueAtTime(0.4, 0); g.gain.exponentialRampToValueAtTime(0.001, 0.12);
      const s = ctx.createBufferSource(); s.buffer = b; s.connect(lp); lp.connect(g); g.connect(ctx.destination); s.start(0);
    }, 1), 0.6);
  }

  // ---- one-shots
  await save('pickup', await render(1.2, (ctx) => {
    const b = noise(ctx, 1.2, 'pink');
    const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 380; bp.Q.value = 3;
    const g = ctx.createGain(); g.gain.setValueAtTime(0.9, 0); g.gain.exponentialRampToValueAtTime(0.001, 0.45);
    const s = ctx.createBufferSource(); s.buffer = b; s.connect(bp); bp.connect(g); g.connect(ctx.destination); s.start(0);
    for (const [f, d] of [[660, 0.05], [990, 0.13]]) {
      const o = ctx.createOscillator(); o.type = 'triangle'; o.frequency.value = f;
      const og = ctx.createGain(); og.gain.setValueAtTime(0, d); og.gain.linearRampToValueAtTime(0.25, d + 0.01); og.gain.exponentialRampToValueAtTime(0.001, d + 0.6);
      o.connect(og); og.connect(ctx.destination); o.start(d); o.stop(d + 0.65);
    }
  }), 0.6);

  await save('generator_loop', await render(4, (ctx) => {
    const f = ctx.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 420;
    const g = ctx.createGain(); g.gain.value = 0.5;
    const lfo = ctx.createOscillator(); lfo.frequency.value = 11;
    const lg = ctx.createGain(); lg.gain.value = 0.25; lfo.connect(lg); lg.connect(g.gain);
    for (const [type, fr, amp] of [['sawtooth', 48, 0.6], ['square', 96.5, 0.25], ['sawtooth', 24, 0.3]]) {
      const o = ctx.createOscillator(); o.type = type; o.frequency.value = fr;
      const og = ctx.createGain(); og.gain.value = amp; o.connect(og); og.connect(f); o.start(0);
    }
    f.connect(g); g.connect(ctx.destination); lfo.start(0);
    const b = noise(ctx, 4, 'pink');
    const hp = ctx.createBiquadFilter(); hp.type = 'bandpass'; hp.frequency.value = 2400; hp.Q.value = 1;
    const ng = ctx.createGain(); ng.gain.value = 0.08;
    const s = ctx.createBufferSource(); s.buffer = b; s.loop = true; s.connect(hp); hp.connect(ng); ng.connect(ctx.destination); s.start(0);
  }), 0.6);

  await save('generator_start', await render(2.5, (ctx) => {
    const b = noise(ctx, 2.5, 'brown');
    for (let k = 0; k < 7; k++) {
      const t = k * 0.16 + (k > 3 ? 0.5 : 0);
      const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 300;
      const g = ctx.createGain(); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.9, t + 0.01); g.gain.exponentialRampToValueAtTime(0.001, t + 0.12);
      const s = ctx.createBufferSource(); s.buffer = b; s.connect(lp); lp.connect(g); g.connect(ctx.destination); s.start(t, rng.next());
    }
  }), 0.7);

  await save('radio', await render(15, (ctx) => {
    const b = noise(ctx, 15, 'white');
    const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 1800; bp.Q.value = 0.6;
    const g = ctx.createGain(); g.gain.setValueAtTime(0, 0); g.gain.linearRampToValueAtTime(0.6, 0.3); g.gain.linearRampToValueAtTime(0.25, 6); g.gain.linearRampToValueAtTime(0, 14.5);
    const s = ctx.createBufferSource(); s.buffer = b; s.connect(bp); bp.connect(g); g.connect(ctx.destination); s.start(0);
    let t = 4;
    for (const d of [0.1, 0.1, 0.1, 0.3, 0.3, 0.3, 0.1, 0.1, 0.1, 0, 0.1, 0.1, 0.1, 0.3, 0.3, 0.3, 0.1, 0.1, 0.1]) {
      if (!d) { t += 0.8; continue; }
      const o = ctx.createOscillator(); o.frequency.value = 740;
      const og = ctx.createGain(); og.gain.setValueAtTime(0, t); og.gain.linearRampToValueAtTime(0.35, t + 0.01); og.gain.setValueAtTime(0.35, t + d); og.gain.linearRampToValueAtTime(0, t + d + 0.02);
      o.connect(og); og.connect(ctx.destination); o.start(t); o.stop(t + d + 0.05);
      t += d + 0.12;
    }
  }), 0.7);

  for (let v = 0; v < 3; v++) {
    await save(`creak_${v}`, await render(2.2, (ctx) => {
      const o = ctx.createOscillator(); o.type = 'sawtooth';
      o.frequency.setValueAtTime(rng.range(80, 150), 0); o.frequency.linearRampToValueAtTime(rng.range(50, 90), 1.6);
      const f = ctx.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = rng.range(300, 600); f.Q.value = 9;
      const g = ctx.createGain(); g.gain.setValueAtTime(0, 0); g.gain.linearRampToValueAtTime(0.6, 0.35); g.gain.linearRampToValueAtTime(0, 1.8);
      o.connect(f); f.connect(g); g.connect(ctx.destination); o.start(0); o.stop(2);
    }, 1), 0.5);
  }
  log(`audio: ${Object.keys(files).length} files`);
}

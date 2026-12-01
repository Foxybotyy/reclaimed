"""Turns the CC0 Freesound recordings in raw-assets/freesound into game-ready WAVs in ue_export/audio.

- footsteps (concrete / grass / water) and sparrow calls are sliced out of longer takes by onset detection
- ambience beds are trimmed and made into seamless loops with an equal-power crossfade
- generator start/loop, radio (tuning + garbled voice), pickup, creaks and owls are trimmed and levelled
usage: python tools/ue/process_audio.py   (needs ffmpeg and numpy)
"""
import os
import subprocess
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(ROOT, "raw-assets", "freesound")
OUT = os.path.join(ROOT, "ue_export", "audio")
SR = 48000
os.makedirs(OUT, exist_ok=True)


def load(name, mono=True):
    cmd = ["ffmpeg", "-v", "error", "-i", os.path.join(SRC, name + ".mp3"), "-ac", "1" if mono else "2", "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    a = np.frombuffer(raw, dtype=np.float32).copy()
    return a if mono else a.reshape(-1, 2)


def save(name, a, peak=0.89):
    a = np.asarray(a, dtype=np.float32)
    if peak is not None:
        m = np.abs(a).max() or 1.0
        a = a * (peak / m)
    ch = 1 if a.ndim == 1 else a.shape[1]
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())


def rms_db(a):
    return 20 * np.log10(np.sqrt(np.mean(np.square(a))) + 1e-9)


def fade(a, fin=0.004, fout=0.06):
    a = a.copy()
    ni, no = int(fin * SR), int(fout * SR)
    env = np.ones(len(a), dtype=np.float32)
    env[:ni] = np.linspace(0, 1, ni)
    env[len(a) - no:] = np.linspace(1, 0, no)
    return a * (env if a.ndim == 1 else env[:, None])


def onsets(a, min_gap=0.28, thresh_db=-22.0):
    """Peak positions of transients, relative to the loudest one."""
    hop = int(0.005 * SR)
    env = np.sqrt(np.convolve(np.square(a), np.ones(hop * 2) / (hop * 2), mode="same"))[::hop]
    db = 20 * np.log10(env + 1e-9)
    db -= db.max()
    rise = np.diff(db, prepend=db[0])
    picks, last = [], -1e9
    for i in range(2, len(db) - 2):
        if db[i] > thresh_db and rise[i] > 3.0 and (i - last) * hop / SR > min_gap:
            # walk forward to the local peak
            j = i
            while j + 1 < len(db) and db[j + 1] >= db[j]:
                j += 1
            picks.append(j * hop)
            last = i
    return picks


def slices(name, prefix, n, length=0.42, pre=0.03, min_gap=0.28, thresh=-20.0, start=0):
    a = load(name)
    out = []
    for p in onsets(a, min_gap, thresh):
        s = max(0, p - int(pre * SR))
        seg = a[s:s + int(length * SR)]
        if len(seg) < int(length * SR * 0.8):
            continue
        out.append(seg)
    # keep the most consistent hits (median loudness), not the extremes
    out.sort(key=rms_db)
    mid = len(out) // 2
    out = out[max(0, mid - n // 2):max(0, mid - n // 2) + n]
    for i, seg in enumerate(out):
        # level by loudness (RMS of the body), not peak, so every step sounds equally loud
        seg = fade(seg)
        gain = 10 ** ((-21.0 - rms_db(seg)) / 20)
        seg = np.tanh(seg * gain * 1.2) / 1.2
        save("%s_%d" % (prefix, start + i), seg, peak=None)
    return len(out)


def loop(name, out_name, seconds=40.0, offset=5.0, xf=3.0, mono=False):
    a = load(name, mono=mono)
    s, n, x = int(offset * SR), int(seconds * SR), int(xf * SR)
    seg = a[s:s + n + x]
    if len(seg) < n + x:  # short source: use what is there
        n = len(seg) - x
        seg = seg[:n + x]
    body, tail = seg[:n].copy(), seg[n:n + x]
    t = np.linspace(0, np.pi / 2, x, dtype=np.float32)
    fi, fo = np.sin(t), np.cos(t)
    if body.ndim == 2:
        fi, fo = fi[:, None], fo[:, None]
    body[:x] = body[:x] * fi + tail * fo  # head fades in while the overlapping tail fades out -> seamless wrap
    save(out_name, body, peak=0.7)


def trim(name, out_name, start=0.0, length=None, peak=0.85):
    a = load(name)
    s = int(start * SR)
    e = len(a) if length is None else s + int(length * SR)
    save(out_name, fade(a[s:e], 0.01, 0.15), peak)


def main():
    counts = {}
    counts["step_hard"] = slices("step_conc_a", "step_hard", 4) + slices("step_conc_b", "step_hard", 4, start=4)
    counts["step_grass"] = slices("step_grass_a", "step_grass", 5, length=0.5) + slices("step_grass_b", "step_grass", 3, length=0.5, start=5)
    counts["step_water"] = (slices("step_wet_a", "step_water", 3, length=0.6, min_gap=0.35) + slices("step_wet_b", "step_water", 3, length=0.6, min_gap=0.35, start=3)
                            + slices("step_wet_c", "step_water", 2, length=0.6, min_gap=0.35, start=6))
    counts["bird"] = slices("sparrow", "bird", 10, length=1.8, pre=0.05, min_gap=2.0, thresh=-14.0)
    loop("amb_abandoned", "amb_wind", seconds=60, offset=20)
    loop("amb_wind", "amb_gust", seconds=20, offset=3)
    loop("amb_leaves", "amb_leaves", seconds=40, offset=10)
    # canal: slow lapping against the concrete pier, sloshing at the wall, a drain outfall and drips
    loop("water_lap", "amb_water", seconds=60, offset=8, mono=True)
    loop("water_wall", "amb_water_wall", seconds=11, offset=1, xf=2.0, mono=True)
    loop("water_outfall", "amb_outfall", seconds=30, offset=5, mono=True)
    loop("drips", "amb_drips", seconds=45, offset=10, mono=True)
    loop("amb_birds", "amb_birds", seconds=50, offset=10)
    loop("amb_night", "amb_night", seconds=40, offset=5)
    loop("gen_loop", "generator_loop", seconds=4.5, offset=0.5, xf=0.6, mono=True)
    trim("gen_on", "generator_start")
    # radio: a few seconds of tuning sweep, then the garbled voice comes through
    tune, voice = load("radio_tune"), load("radio_voice")
    tune = fade(tune[: int(8.0 * SR)], 0.05, 0.6)
    pad = np.zeros(int(0.2 * SR), dtype=np.float32)
    save("radio", np.concatenate([tune * 0.8, pad, fade(voice, 0.3, 1.0)]), peak=0.85)
    trim("pickup", "pickup", 0.0, 1.4)
    trim("creak_a", "creak_0")
    trim("creak_b", "creak_1")
    trim("creak_c", "creak_2", 0.0, 3.5)
    # animals and melee: rat squeaks, dog barks / growls / snarling attacks, a swing whoosh
    counts["rat"] = slices("rat_squeaks", "rat", 4, length=0.7, pre=0.02, min_gap=0.8, thresh=-18.0)
    counts["dog_attack"] = slices("dog_snarl_attack", "dog_attack", 4, length=1.4, pre=0.05, min_gap=1.6, thresh=-12.0)
    trim("dog_bark", "dog_bark", peak=0.9)
    trim("dog_growl", "dog_growl", peak=0.85)
    trim("swing", "swing", peak=0.8)
    trim("owl1", "owl_0")
    trim("owl2", "owl_1")
    print(counts)


if __name__ == "__main__":
    main()

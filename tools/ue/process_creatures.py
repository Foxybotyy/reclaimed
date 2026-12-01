"""Cuts the CC0 Freesound creature and player recordings in raw-assets/freesound into game-ready WAVs in ue_export/audio
(imported and wired by ue_creature_audio.py). Vocal takes are split at their pauses, so each groan, snarl or grunt becomes one file.

zombies   moan (idle) / alert / attack / death            (pain keeps the older zombie_hit_* set)
wolves    howl + growl (idle) / growl (alert) / snarl (attack) / yelp (pain) / death
player    hurt / jump                                     (landing reuses the GASP foley)
sources: kathol 58626, lolamadeus 181068, MrPokephile 133974, adharca 323819, JollyGreenZ 534602, rezidentevil 396046,
NaturesTemper 398430, qubodup 122183, 190595, Breviceps 462660, haulaway 735365, unfa 610998, MrFossy 547209, DeltaCode 680303 + 680314
usage: python tools/ue/process_creatures.py   (needs ffmpeg and numpy)"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from process_audio import SR, fade, load, rms_db, save  # noqa: E402


def regions(a, thresh=-30.0, gap=0.18, pad=0.04):
    """(start, end) samples of the sounding stretches, split where it drops below thresh dB (relative to the loudest) for longer than gap"""
    hop = int(0.01 * SR)
    env = np.sqrt(np.convolve(np.square(a), np.ones(hop * 3) / (hop * 3), mode="same"))[::hop]
    db = 20 * np.log10(env + 1e-9)
    db -= db.max()
    on = db > thresh
    out, s, quiet = [], None, 0
    for i, v in enumerate(on):
        if v:
            if s is None:
                s = i
            quiet = 0
        elif s is not None:
            quiet += 1
            if quiet * hop / SR > gap:
                out.append((s, i - quiet + 1))
                s, quiet = None, 0
    if s is not None:
        out.append((s, len(on)))
    p = int(pad * SR)
    return [(max(0, a0 * hop - p), min(len(a), b0 * hop + p)) for a0, b0 in out]


def level(seg, target=-16.0):
    seg = fade(seg, 0.006, min(0.12, len(seg) / SR * 0.25))
    gain = 10 ** ((target - rms_db(seg)) / 20)
    return np.tanh(seg * gain * 1.1) / 1.1


def phrases(name, prefix, n, lo, hi, thresh=-30.0, gap=0.18, start=0, target=-16.0):
    """the n loudest pieces of name between lo and hi seconds long (longer pieces are cut to hi)"""
    a = load(name)
    segs = []
    for s, e in regions(a, thresh, gap):
        if (e - s) / SR < lo:
            continue
        segs.append(a[s:min(e, s + int(hi * SR))])
    segs.sort(key=rms_db, reverse=True)
    segs = segs[:n]
    for i, seg in enumerate(segs):
        save("%s_%d" % (prefix, start + i), level(seg, target), peak=None)
    return [round(len(s) / SR, 2) for s in segs]


def whole(name, out, hi, target=-16.0, thresh=-40.0):
    """one file: the take from its first sound to its last, at most hi seconds"""
    a = load(name)
    r = regions(a, thresh, gap=1.0)
    s, e = r[0][0], min(r[-1][1], r[0][0] + int(hi * SR))
    save(out, level(a[s:e], target), peak=None)
    return round((e - s) / SR, 2)


def main():
    got = {}
    got["zombie_moan"] = phrases("z_moan", "zombie_moan", 6, 1.4, 4.2, thresh=-14.0, gap=0.1, target=-18.0)
    got["zombie_alert"] = [whole("z_growl_a", "zombie_alert_0", 3.5), whole("z_growl_b", "zombie_alert_1", 3.5)]
    got["zombie_attack"] = phrases("z_grunts", "zombie_attack", 6, 0.35, 1.6, thresh=-26.0)
    got["zombie_death"] = [whole("z_death_a", "zombie_death_0", 3.0), whole("z_death_b", "zombie_death_1", 3.2)]
    got["wolf_howl"] = [whole("w_howl", "wolf_howl_0", 7.0, target=-17.0)]
    got["wolf_growl"] = phrases("w_growl", "wolf_growl", 5, 0.8, 2.6, thresh=-26.0, gap=0.3)
    got["wolf_snarl"] = phrases("w_snarl", "wolf_snarl", 2, 0.4, 1.6, thresh=-24.0)
    got["wolf_yelp"] = [whole("w_cry", "wolf_yelp_0", 1.0)] + phrases("w_whine", "wolf_yelp", 3, 0.2, 0.9, thresh=-24.0, start=1)
    got["wolf_death"] = phrases("w_whine", "wolf_death", 1, 1.2, 2.5, thresh=-30.0, gap=0.4)
    got["hurt"] = phrases("p_pain", "hurt", 6, 0.4, 0.8, thresh=-16.0, gap=0.05, target=-17.0) + [whole("p_pain_b", "hurt_6", 0.8, target=-17.0)]
    got["jump"] = [whole("p_jump_a", "jump_0", 0.6, target=-20.0), whole("p_jump_b", "jump_1", 0.6, target=-20.0)]
    for k, v in got.items():
        print(k, len(v), v)


if __name__ == "__main__":
    main()

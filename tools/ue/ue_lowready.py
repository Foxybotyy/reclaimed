"""Low-ready gun holds (2026-11-09): MF_Pistol_LowReady / MF_Rifle_LowReady in /Game/Reclaimed/Anims/Weapons, the sample's
aiming holds (MF_*_Idle_ADS_UEFN) with both arms swung down at the shoulders, frame by frame so the breathing is kept.
Turning both upper arms by the same world rotation keeps the two-hand grip. The guns are carried like this while not
aiming (bp/aim.py); holding right mouse plays the ADS hold instead. LOWER: degrees the arms swing down.
usage: python tools/ue/uerun.py <absolute path to this file>"""
import math
import os

import unreal

_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ue_strike_anims.py"), encoding="utf-8").read()
exec(_src[:_src.index("# targets: forward, up, outward")])  # helpers: sample, fk, qmul, qinv, qaxis, bones, TEMPLATE, FPS

W = "/Game/Reclaimed/Anims/Weapons/"
X = (1.0, 0.0, 0.0)  # mesh faces +Y: a turn about +X by a negative angle swings a forward-pointing arm down
LOWER = {"Pistol": 50.0, "Rifle": 38.0}


def turn(pose, b, axis, ang):
    w = fk(pose)
    par = PARENT[b]
    pose[b] = (qmul(qinv(w[par][0]), qmul(qaxis(axis, ang), w[b][0])), pose[b][1])


for gun, deg in LOWER.items():
    src = eal.load_asset(W + "MF_%s_Idle_ADS_UEFN" % gun)
    ln = src.get_play_length()
    n = max(2, int(round(ln * FPS)) + 1)
    frames = []
    for i in range(n):
        p = dict(BASE_POSE)
        p.update(sample(src, ln * i / (n - 1)))
        # swing both hands, with the gun between them, down about the right shoulder (one rotation for both, so the
        # two-hand grip holds), then place each arm on its hand with two-bone IK
        w = fk(p)
        piv = w["upperarm_r"][1]
        rq = qaxis(X, -math.radians(deg))
        for side in ("r", "l"):
            hp, hq = w["hand_" + side][1], w["hand_" + side][0]
            nh = add(piv, qrot(rq, sub(hp, piv)))
            t = sub(nh, w["upperarm_" + side][1])
            out = mul(SIDE_R, 1.0 if side == "r" else -1.0)
            reach(p, side, (dot(t, F), dot(t, U), dot(t, out)), qmul(rq, hq))
            w = fk(p)
        frames.append(p)
    path = W + "MF_%s_LowReady" % gun
    if not eal.does_asset_exist(path):
        eal.duplicate_asset(TEMPLATE, path)
    seq = eal.load_asset(path)
    seq.set_editor_property("enable_root_motion", False)
    c = seq.controller
    c.open_bracket("author low ready", False)
    c.remove_all_bone_tracks(False)
    c.remove_all_curves_of_type(unreal.RawCurveTrackTypes.RCT_FLOAT, False)
    c.set_frame_rate(unreal.FrameRate(FPS, 1), False)
    c.set_number_of_frames(unreal.FrameNumber(n - 1), False)
    for b in bones:
        c.add_bone_curve(b, False)
        c.set_bone_track_keys(b, [unreal.Vector(*f[b][1]) for f in frames], [unreal.Quat(*f[b][0]) for f in frames],
                              [unreal.Vector(1, 1, 1)] * n, False)
    c.close_bracket(False)
    eal.save_loaded_asset(seq, False)
    print("lowready", gun, round(seq.get_play_length(), 2), n, flush=True)

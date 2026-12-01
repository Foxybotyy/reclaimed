"""Authors the player's finisher moves (/Game/Reclaimed/Anims/Finishers/MM_Fin_A, _B, _C, _E) on the UEFN skeleton, played on
the FullBody slot. Keyed poses built with ue_strike_anims.py's helpers (two-bone arm IK, spine twist) plus spine lean, leg
swings and a pelvis offset. A Wall Pin (knife), B Knee Breaker (knife or fist), C Shove and Shoot (pistol), E Forearm Catch (dog).
F Mid-Air Shot needs no body clip: it is the aim hold, the shot clip and the camera. The victims' clips are authored with the
zombie rigs (zombie_rig_blender.py FinA / FinB / FinC). Timings match tools/finisher_storyboard.py.
usage: python tools/ue/uerun.py <absolute path to this file>"""
import math
import os

import unreal

_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ue_strike_anims.py"), encoding="utf-8").read()
exec(_src[:_src.index("# targets: forward, up, outward")])  # the helpers, without re-authoring the stabs

DSTF = "/Game/Reclaimed/Anims/Finishers/"
X = (1.0, 0.0, 0.0)  # the mesh faces +Y; a turn about +X by a positive angle tips the top backwards and swings a hanging leg forward
OUTX = SIDE_R[0]  # +1 if mesh +X is the right-hand side
KNIFE_Q = ADS_WORLD["hand_r"][0]


def turn(pose, b, axis, ang):
    w = fk(pose)
    par = PARENT[b]
    pose[b] = (qmul(qinv(w[par][0]), qmul(qaxis(axis, ang), w[b][0])), pose[b][1])


def base(kind):
    if kind == "ads":
        return dict(ADS_POSE)
    p = dict(BASE_POSE)
    for b in bones:
        if any(b.startswith(f) for f in FINGERS):
            if b.endswith("_r"):
                p[b] = GRIP_POSE[b]
            elif kind == "fist":
                p[b] = GRIP_POSE[b[:-2] + "_r"]
    return p


def P(kind="knife", twist_=0.0, lean=0.0, r=None, l=None, legs=None, pel=(0.0, 0.0, 0.0), head=0.0):
    """lean: degrees forward over the spine; twist_: degrees, positive turns the chest towards the right-hand side;
    r / l: hand targets (forward, up, outward cm from the shoulder); legs: {bone: degrees forward}; pel: (right, forward, up) cm"""
    p = base(kind)
    for b in ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05"):
        if b in p:
            turn(p, b, X, -math.radians(lean) / 5)
    twist(p, math.radians(twist_) * (-OUTX))
    if head:
        turn(p, "head", X, -math.radians(head))
    for b, a in (legs or {}).items():
        turn(p, b, X, math.radians(a))
    if r:
        reach(p, "r", r, KNIFE_Q if kind == "knife" else None)
    if l:
        reach(p, "l", l)
    q, t = p["pelvis"]
    p["pelvis"] = (q, add(t, (pel[0] * OUTX, pel[1], pel[2])))
    return p


def write(name, keys):
    n = int(round(keys[-1][0] * FPS)) + 1
    path = DSTF + name
    if not eal.does_directory_exist(DSTF):
        eal.make_directory(DSTF)
    if not eal.does_asset_exist(path):
        eal.duplicate_asset(TEMPLATE, path)
    seq = eal.load_asset(path)
    seq.set_editor_property("enable_root_motion", False)
    c = seq.controller
    c.open_bracket("author finisher", False)
    c.remove_all_bone_tracks(False)
    c.remove_all_curves_of_type(unreal.RawCurveTrackTypes.RCT_FLOAT, False)
    c.set_frame_rate(unreal.FrameRate(FPS, 1), False)
    c.set_number_of_frames(unreal.FrameNumber(n - 1), False)
    for b in bones:
        pos, rot = [], []
        for i in range(n):
            t = i / FPS
            for j in range(len(keys) - 1):
                if t <= keys[j + 1][0] or j == len(keys) - 2:
                    u = max(0.0, min(1.0, (t - keys[j][0]) / (keys[j + 1][0] - keys[j][0])))
                    u = u * u * (3 - 2 * u)
                    a, z = keys[j][1][b], keys[j + 1][1][b]
                    rot.append(unreal.Quat(*qslerp(a[0], z[0], u)))
                    pos.append(unreal.Vector(*[a[1][k] + (z[1][k] - a[1][k]) * u for k in range(3)]))
                    break
        c.add_bone_curve(b, False)
        c.set_bone_track_keys(b, pos, rot, [unreal.Vector(1, 1, 1)] * n, False)
    c.close_bracket(False)
    eal.save_loaded_asset(seq, False)
    print(name, round(seq.get_play_length(), 2), n, flush=True)


READY = KNIFE_READY
GUARD = (10.0, -30.0, -2.0)

# A Wall Pin: slip the lunge to the left, hook the collar with the left hand, spin it into the wall, knife to the back of the skull
write("MM_Fin_A", [
    (0.00, P(r=READY, l=GUARD)),
    (0.18, P(twist_=-25, lean=-8, r=(30.0, -8.0, 14.0), l=(30.0, 8.0, 10.0), pel=(-14.0, -4.0, -3.0), legs={"thigh_l": 12, "calf_l": -14})),
    (0.45, P(twist_=35, lean=10, r=(22.0, -10.0, 16.0), l=(54.0, 22.0, -12.0), pel=(-6.0, 6.0, -4.0), legs={"thigh_r": 14, "calf_r": -10})),
    (0.75, P(twist_=10, lean=20, r=(58.0, 26.0, -10.0), l=(48.0, 18.0, -8.0), pel=(0.0, 12.0, -6.0), legs={"thigh_r": 18, "calf_r": -16})),
    (1.05, P(twist_=6, lean=24, r=(56.0, 18.0, -8.0), l=(44.0, 12.0, -6.0), pel=(0.0, 14.0, -8.0), legs={"thigh_r": 18, "calf_r": -16})),
    (1.60, P(r=READY, l=GUARD)),
])
# B Knee Breaker: side kick to the knee, step in, grab the hood, one downward strike (knife; MM_Fin_B_Fist for unarmed)
for nm, kind in (("MM_Fin_B", "knife"), ("MM_Fin_B_Fist", "fist")):
    write(nm, [
        (0.00, P(kind, r=READY if kind == "knife" else (24.0, -22.0, -8.0), l=GUARD)),
        (0.22, P(kind, lean=-14, r=(20.0, -10.0, 18.0), l=(20.0, -6.0, 22.0), legs={"thigh_r": 58, "calf_r": -18, "foot_r": -20})),
        (0.45, P(kind, lean=6, r=(24.0, -16.0, 10.0), l=(36.0, -4.0, -4.0), pel=(0.0, 12.0, -4.0), legs={"thigh_r": 22, "calf_r": -14})),
        (0.70, P(kind, lean=26, r=(14.0, 8.0, 14.0), l=(48.0, -18.0, -6.0), pel=(0.0, 16.0, -14.0), legs={"thigh_l": -6, "calf_l": -26, "thigh_r": 28, "calf_r": -40})),
        (1.00, P(kind, lean=30, r=(50.0, -22.0, -10.0), l=(46.0, -16.0, -6.0), pel=(0.0, 16.0, -16.0), legs={"thigh_l": -6, "calf_l": -28, "thigh_r": 30, "calf_r": -42})),
        (1.15, P(kind, lean=30, r=(48.0, -26.0, -10.0), l=(44.0, -18.0, -6.0), pel=(0.0, 16.0, -16.0), legs={"thigh_l": -6, "calf_l": -28, "thigh_r": 30, "calf_r": -42})),
        (1.70, P(kind, r=READY if kind == "knife" else (24.0, -22.0, -8.0), l=GUARD)),
    ])
# C Shove and Shoot: the left hand leaves the pistol to shove, comes back, the shot kicks
write("MM_Fin_C", [
    (0.00, P("ads")),
    (0.15, P("ads", lean=12, l=(60.0, 6.0, -12.0), pel=(0.0, 8.0, -2.0))),
    (0.38, P("ads", lean=-2)),
    (0.55, P("ads", lean=-6, head=-3)),
    (0.70, P("ads")),
    (1.50, P("ads")),
])
# E Forearm Catch: the left forearm comes up across the chest, the dog's weight turns you, the knife goes into its side
write("MM_Fin_E", [
    (0.00, P(r=READY, l=GUARD)),
    (0.12, P(lean=-6, r=(18.0, -14.0, 14.0), l=(34.0, 10.0, -16.0))),
    (0.35, P(twist_=-32, lean=-16, r=(16.0, -16.0, 16.0), l=(30.0, 16.0, -14.0), pel=(4.0, -12.0, -8.0), legs={"thigh_l": 18, "calf_l": -26, "thigh_r": -8, "calf_r": -18})),
    (0.70, P(twist_=12, lean=12, r=(46.0, -22.0, 4.0), l=(32.0, 6.0, -10.0), pel=(2.0, -4.0, -10.0), legs={"thigh_l": 14, "calf_l": -26, "thigh_r": -4, "calf_r": -18})),
    (1.00, P(twist_=10, lean=16, r=(44.0, -30.0, 2.0), l=(24.0, -10.0, -6.0), pel=(0.0, 0.0, -10.0), legs={"thigh_l": 10, "calf_l": -24})),
    (1.60, P(r=READY, l=GUARD)),
])
print("finishers ok")

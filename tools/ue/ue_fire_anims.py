"""Authors MM_Rifle_Shot / MM_Pistol_Shot (/Game/Reclaimed/Anims/Weapons). The sample's Fire clips are additive recoil:
played on the UpperBody slot they replace the looping hold, so the arms dropped out of the aim on every shot. These are
the full hold pose with a short recoil on top (the spine rocks back, the arms kick up, then settle), so firing never
leaves the aim. Played by the director's Shoot with a very short blend.
usage: python tools/ue/uerun.py tools/ue/ue_fire_anims.py"""
import math

import unreal

eal = unreal.EditorAssetLibrary
L = unreal.AnimationLibrary
W = "/Game/Reclaimed/Anims/Weapons/"
TEMPLATE = "/Game/Reclaimed/Anims/Melee/Attack_Melee_A_UEFN"
FPS = 30  # 60 trips the animation compression assert (AnimCompressionTypes.cpp) and crashes the editor
AX = (1.0, 0.0, 0.0)  # the mesh faces +Y: a positive turn about +X leans back and lifts the muzzle


def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def qmul(a, b):
    return (a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
            a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2])
def qinv(a): return (-a[0], -a[1], -a[2], a[3])
def qrot(q, v):
    t = mul(cross(q[:3], v), 2.0)
    return add(add(v, mul(t, q[3])), cross(q[:3], t))
def qaxis(axis, ang):
    s = math.sin(ang / 2)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(ang / 2))


def build(name, hold_name, length, spine_deg, arm_deg):
    hold = eal.load_asset(W + hold_name)
    bones = [str(b) for b in L.get_animation_track_names(hold)]
    parent = {}
    for b in bones:
        path = [str(x) for x in L.find_bone_path_to_root(hold, b)]
        parent[b] = path[1] if len(path) > 1 else None
    order = sorted(bones, key=lambda b: len(L.find_bone_path_to_root(hold, b)))
    base = {}
    for b in bones:
        x = L.get_bone_pose_for_time(hold, b, 0.5, False)
        base[b] = ((x.rotation.x, x.rotation.y, x.rotation.z, x.rotation.w), (x.translation.x, x.translation.y, x.translation.z))

    def fk(pose):
        w = {}
        for b in order:
            q, p = pose[b]
            if parent[b] is None:
                w[b] = (q, p)
            else:
                pq, pp = w[parent[b]]
                w[b] = (qmul(pq, q), add(pp, qrot(pq, p)))
        return w

    def turn(pose, b, ang):
        w = fk(pose)
        pose[b] = (qmul(qinv(w[parent[b]][0]), qmul(qaxis(AX, ang), w[b][0])), pose[b][1])

    n = int(length * FPS) + 1
    frames = []
    for i in range(n):
        t = i / FPS
        k = (t / 0.033) if t < 0.0334 else math.exp(-(t - 0.033) * 5.0 / (length - 0.033)) * (1 - (t - 0.033) / (length - 0.033))
        pose = dict(base)
        for b in ("spine_02", "spine_03", "spine_04"):
            turn(pose, b, math.radians(spine_deg) * k / 3)
        for b in ("upperarm_r", "upperarm_l"):
            turn(pose, b, math.radians(arm_deg) * k)
        frames.append(pose)
    path = W + name
    if not eal.does_asset_exist(path):
        eal.duplicate_asset(TEMPLATE, path)
    seq = eal.load_asset(path)
    seq.set_editor_property("enable_root_motion", False)
    c = seq.controller
    c.open_bracket("author shot", False)
    c.remove_all_bone_tracks(False)
    c.remove_all_curves_of_type(unreal.RawCurveTrackTypes.RCT_FLOAT, False)
    c.set_frame_rate(unreal.FrameRate(FPS, 1), False)
    c.set_number_of_frames(unreal.FrameNumber(n - 1), False)
    for b in bones:
        c.add_bone_curve(b, False)
        c.set_bone_track_keys(b, [unreal.Vector(*f[b][1]) for f in frames], [unreal.Quat(*f[b][0]) for f in frames], [unreal.Vector(1, 1, 1)] * n, False)
    c.close_bracket(False)
    eal.save_loaded_asset(seq, False)
    print(name, round(seq.get_play_length(), 3), n)


build("MM_Rifle_Shot", "MF_Rifle_Idle_ADS_UEFN", 0.20, 3.0, 2.0)
build("MM_Pistol_Shot", "MF_Pistol_Idle_ADS_UEFN", 0.32, 2.0, 7.0)
print("shots ok")

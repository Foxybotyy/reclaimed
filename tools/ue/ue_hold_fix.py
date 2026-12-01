"""Cleans up the gun hold clips in place (GunTick loops them; ue_fire_anims.py builds the firing clips from them, so run that
afterwards). The sample's aim-down-sights pose kinks the head over onto the shoulder: the neck now turns most of the way back
to the idle's upright head. Its left hand on the rifle was open with the thumb up: it now curls like the right hand.
Run once; a second run changes little. usage: python tools/ue/uerun.py tools/ue/ue_hold_fix.py"""
import unreal

eal = unreal.EditorAssetLibrary
L = unreal.AnimationLibrary
W = "/Game/Reclaimed/Anims/Weapons/"
IDLE = eal.load_asset("/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Neutral_Stand_Idle_Loop")
UPRIGHT = 0.85  # keeps a little of the lean into the sights
GRIP = 0.8
FINGERS = ("thumb", "index", "middle", "ring", "pinky")


def qmul(a, b):
    return (a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
            a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
            a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
            a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2])


def qinv(a):
    return (-a[0], -a[1], -a[2], a[3])


def qslerp(a, b, t):
    import math
    d = sum(x * y for x, y in zip(a, b))
    if d < 0:
        b, d = tuple(-x for x in b), -d
    if d > 0.9995:
        r = tuple(x + (y - x) * t for x, y in zip(a, b))
    else:
        th = math.acos(d)
        s0, s1 = math.sin((1 - t) * th) / math.sin(th), math.sin(t * th) / math.sin(th)
        r = tuple(s0 * x + s1 * y for x, y in zip(a, b))
    n = math.sqrt(sum(x * x for x in r))
    return tuple(x / n for x in r)


def q4(q):
    return (q.x, q.y, q.z, q.w)


I = (0.0, 0.0, 0.0, 1.0)
CHAIN = [str(x) for x in reversed(L.find_bone_path_to_root(IDLE, "head"))] + ["head"]
target = I
for b in CHAIN:
    target = qmul(target, q4(L.get_bone_pose_for_time(IDLE, b, 0.5, False).rotation))


def fix(name, grip):
    seq = eal.load_asset(W + name)
    bones = [str(b) for b in L.get_animation_track_names(seq)]
    keys = L.get_num_frames(seq) + 1
    above = [b for b in CHAIN if b not in ("neck_01", "neck_02", "head")]
    left = [b for b in bones if b.startswith(FINGERS) and b.endswith("_l")] if grip else []
    tracks = {b: ([], [], []) for b in ["neck_01", "neck_02", "head"] + left}
    for k in range(keys):
        pw = I
        for b in above:
            pw = qmul(pw, q4(L.get_bone_pose_for_frame(seq, b, k, False).rotation))
        pose = {b: L.get_bone_pose_for_frame(seq, b, k, False) for b in ("neck_01", "neck_02", "head")}
        n1 = qmul(pw, q4(pose["neck_01"].rotation))
        n2 = qmul(n1, q4(pose["neck_02"].rotation))
        h = qmul(n2, q4(pose["head"].rotation))
        third = qslerp(I, qslerp(I, qmul(target, qinv(h)), UPRIGHT), 1.0 / 3.0)
        new1 = qmul(third, n1)
        new2 = qmul(qmul(third, third), n2)
        newh = qmul(qmul(third, qmul(third, third)), h)
        for b, q in (("neck_01", qmul(qinv(pw), new1)), ("neck_02", qmul(qinv(new1), new2)), ("head", qmul(qinv(new2), newh))):
            t = tracks[b]
            t[0].append(pose[b].translation)
            t[1].append(unreal.Quat(*q))
            t[2].append(unreal.Vector(1, 1, 1))
        for b in left:
            own = L.get_bone_pose_for_frame(seq, b, k, False)
            other = L.get_bone_pose_for_frame(seq, b[:-2] + "_r", k, False)
            t = tracks[b]
            t[0].append(own.translation)
            t[1].append(unreal.Quat(*qslerp(q4(own.rotation), q4(other.rotation), GRIP)))
            t[2].append(unreal.Vector(1, 1, 1))
    c = seq.controller
    c.open_bracket("hold fix", False)
    for b, (p, r, s) in tracks.items():
        c.set_bone_track_keys(b, p, r, s, False)
    c.close_bracket(False)
    print(name, keys, "bones", len(tracks), "saved", eal.save_loaded_asset(seq, False))


fix("MF_Pistol_Idle_ADS_UEFN", False)
fix("MF_Rifle_Idle_ADS_UEFN", True)
print("holds ok")

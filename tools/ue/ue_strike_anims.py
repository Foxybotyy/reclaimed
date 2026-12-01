"""Authors the heroine's knife stabs and punches (/Game/Reclaimed/Anims/Melee/MM_Stab_* and MM_Punch_*) on the UEFN
skeleton. The Paragon combos they replace swing the whole torso on the spine: played on the UpperBody slot over moving
hips, that wrung her waist to nothing, and their free arm flailed. These move the arm by two-bone IK with a small torso
turn spread over the spine: wind up, strike, hold, recover. The base pose is the sample's idle; the grip comes from
the pistol hold clip, which also says how the hand turns when the blade points forward.
usage: python tools/ue/uerun.py tools/ue/ue_strike_anims.py"""
import math

import unreal

eal = unreal.EditorAssetLibrary
L = unreal.AnimationLibrary
DST = "/Game/Reclaimed/Anims/Melee/"
BASE = eal.load_asset("/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Neutral_Stand_Idle_Loop")
ADS = eal.load_asset("/Game/Reclaimed/Anims/Weapons/MF_Pistol_Idle_ADS_UEFN")
TEMPLATE = "/Game/Reclaimed/Anims/Melee/Attack_Melee_A_UEFN"
FPS = 30
F, U = (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)  # the mesh faces +Y


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    n = math.sqrt(dot(a, a)) or 1.0
    return mul(a, 1.0 / n)


# quaternions are (x, y, z, w)
def qmul(a, b):
    return (a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
            a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
            a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
            a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2])


def qinv(a):
    return (-a[0], -a[1], -a[2], a[3])


def qrot(q, v):
    t = mul(cross(q[:3], v), 2.0)
    return add(add(v, mul(t, q[3])), cross(q[:3], t))


def qaxis(axis, ang):
    s = math.sin(ang / 2)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(ang / 2))


def qbetween(a, b):
    a, b = norm(a), norm(b)
    d = dot(a, b)
    if d > 0.99999:
        return (0.0, 0.0, 0.0, 1.0)
    return qaxis(norm(cross(a, b)), math.acos(max(-1.0, min(1.0, d))))


def qslerp(a, b, t):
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


def sample(anim, t):
    out = {}
    for b in L.get_animation_track_names(anim):
        x = L.get_bone_pose_for_time(anim, b, t, False)
        q, p = x.rotation, x.translation
        out[str(b)] = ((q.x, q.y, q.z, q.w), (p.x, p.y, p.z))
    return out


bones = [str(b) for b in L.get_animation_track_names(BASE)]
PARENT = {}
for b in bones:
    path = [str(x) for x in L.find_bone_path_to_root(BASE, b)]
    PARENT[b] = path[1] if len(path) > 1 else None
ORDER = sorted(bones, key=lambda b: len(L.find_bone_path_to_root(BASE, b)))
BASE_POSE = sample(BASE, 0.5)
ADS_POSE = sample(ADS, 0.5)
GRIP_POSE = dict(ADS_POSE)  # the pistol hold's closed fingers; its trigger finger curls like the middle one
for b_ in list(GRIP_POSE):
    if b_.startswith("index_") and b_.endswith("_r"):
        GRIP_POSE[b_] = (GRIP_POSE[b_.replace("index_", "middle_")][0], GRIP_POSE[b_][1])
FINGERS = ("thumb", "index", "middle", "ring", "pinky")


def fk(pose):
    w = {}
    for b in ORDER:
        q, p = pose[b]
        par = PARENT[b]
        if par is None:
            w[b] = (q, p)
        else:
            pq, pp = w[par]
            w[b] = (qmul(pq, q), add(pp, qrot(pq, p)))
    return w


ADS_WORLD = fk(ADS_POSE)
SIDE_R = norm((fk(BASE_POSE)["hand_r"][1][0], 0.0, 0.0))  # which way mesh X points for her right


def twist(pose, angle):
    """turns the upper body by angle about the vertical, spread over the spine"""
    chain = [b for b in ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05") if b in pose]
    w = fk(pose)
    new_parent = w[PARENT[chain[0]]][0]
    for i, b in enumerate(chain):
        nw = qmul(qaxis(U, angle * (i + 1) / len(chain)), w[b][0])
        pose[b] = (qmul(qinv(new_parent), nw), pose[b][1])
        new_parent = nw


def reach(pose, side, target, hand_q=None):
    """two-bone IK: puts the side's hand at shoulder + target (forward, up, outward cm), elbow down and out"""
    out = mul(SIDE_R, 1.0 if side == "r" else -1.0)
    ua, la, ha, cl = "upperarm_" + side, "lowerarm_" + side, "hand_" + side, "clavicle_" + side
    w = fk(pose)
    s = w[ua][1]
    a, b = math.sqrt(dot(pose[la][1], pose[la][1])), math.sqrt(dot(pose[ha][1], pose[ha][1]))
    t = add(add(add(s, mul(F, target[0])), mul(U, target[1])), mul(out, target[2]))
    d = sub(t, s)
    dl = min(math.sqrt(dot(d, d)), (a + b) * 0.985)
    d = norm(d)
    t = add(s, mul(d, dl))
    x = (a * a - b * b + dl * dl) / (2 * dl)
    h = math.sqrt(max(a * a - x * x, 0.0))
    pole = norm(add(add(mul(U, -1.0), mul(out, 0.45)), mul(F, -0.15)))
    side_axis = norm(sub(pole, mul(d, dot(pole, d))))
    e = add(add(s, mul(d, x)), mul(side_axis, h))
    wu = qmul(qbetween(sub(w[la][1], s), sub(e, s)), w[ua][0])
    pose[ua] = (qmul(qinv(w[cl][0]), wu), pose[ua][1])
    w = fk(pose)
    wl = qmul(qbetween(sub(w[ha][1], w[la][1]), sub(t, e)), w[la][0])
    pose[la] = (qmul(qinv(w[ua][0]), wl), pose[la][1])
    if hand_q:
        pose[ha] = (qmul(qinv(wl), hand_q), pose[ha][1])


def make_pose(base, angle, right, left, right_q=None):
    p = dict(base)
    twist(p, angle)
    if right:
        reach(p, "r", right, right_q)
    if left:  # None leaves the arm hanging in the idle pose
        reach(p, "l", left)
    return p


KNIFE_READY = (44.0, -4.0, 0.0)  # where the knife is held between stabs, from the right shoulder


def build_hold():
    """MM_Knife_Hold: the ready pose GunTick's KnifeHold loops, so the knife is in view in first person and held up in third."""
    start = dict(BASE_POSE)
    for b in bones:
        if any(b.startswith(f) for f in FINGERS) and b.endswith("_r"):
            start[b] = GRIP_POSE[b]
    frames = [make_pose(start, 0.0, (KNIFE_READY[0], KNIFE_READY[1] + d, KNIFE_READY[2]), (10.0, -30.0, -2.0), ADS_WORLD["hand_r"][0]) for d in (0.0, 0.7, 0.0)]
    path = DST + "MM_Knife_Hold"
    if not eal.does_asset_exist(path):
        eal.duplicate_asset(TEMPLATE, path)
    seq = eal.load_asset(path)
    seq.set_editor_property("enable_root_motion", False)
    n = 61
    c = seq.controller
    c.open_bracket("author hold", False)
    c.remove_all_bone_tracks(False)
    c.remove_all_curves_of_type(unreal.RawCurveTrackTypes.RCT_FLOAT, False)
    c.set_frame_rate(unreal.FrameRate(FPS, 1), False)
    c.set_number_of_frames(unreal.FrameNumber(n - 1), False)
    for b in bones:
        rot = []
        for i in range(n):
            u = i / (n - 1) * 2.0
            a, t = (frames[0], u) if u < 1.0 else (frames[1], u - 1.0)
            nxt = frames[1] if u < 1.0 else frames[2]
            rot.append(unreal.Quat(*qslerp(a[b][0], nxt[b][0], t * t * (3 - 2 * t))))
        c.add_bone_curve(b, False)
        c.set_bone_track_keys(b, [unreal.Vector(*BASE_POSE[b][1])] * n, rot, [unreal.Vector(1, 1, 1)] * n, False)
    c.close_bracket(False)
    eal.save_loaded_asset(seq, False)
    print("MM_Knife_Hold", seq.get_play_length())


def build(name, side, wind, strike, knife):
    """side = the striking hand. wind / strike = hand targets from its shoulder; the other hand keeps a guard."""
    start = dict(BASE_POSE)
    for b in bones:  # the right hand grips the knife or makes a fist; the left stays relaxed, or makes the same fist
        if any(b.startswith(f) for f in FINGERS):
            if b.endswith("_r"):
                start[b] = GRIP_POSE[b]
            elif not knife:
                start[b] = GRIP_POSE[b[:-2] + "_r"]
    back = -SIDE_R[0] if side == "r" else SIDE_R[0]  # the turn that takes the striking shoulder back
    guard = (10.0, -30.0, -2.0) if knife else (24.0, -22.0, -8.0)  # the free arm comes up with the strike
    knife_q = ADS_WORLD["hand_r"][0] if knife else None
    sign = 1 if side == "r" else 0
    def pose(angle, tgt):
        r, l = (tgt, guard) if sign else (guard, tgt)
        return make_pose(start, angle, r, l, knife_q)
    k1 = pose(math.radians(16) * back, wind)
    k2 = pose(-math.radians(20) * back, strike)
    k3 = pose(-math.radians(16) * back, strike)
    rest = pose(0.0, KNIFE_READY) if knife else pose(0.0, guard)
    times = [(0.0, rest), (0.11, k1), (0.22, k2), (0.31, k3), (0.60, rest)]
    n = int(times[-1][0] * FPS) + 1
    path = DST + name
    if not eal.does_asset_exist(path):  # rewritten in place: deleting it would break the director's references
        eal.duplicate_asset(TEMPLATE, path)
    seq = eal.load_asset(path)
    seq.set_editor_property("enable_root_motion", False)
    c = seq.controller
    c.open_bracket("author strike", False)
    c.remove_all_bone_tracks(False)
    c.remove_all_curves_of_type(unreal.RawCurveTrackTypes.RCT_FLOAT, False)
    c.set_frame_rate(unreal.FrameRate(FPS, 1), False)
    c.set_number_of_frames(unreal.FrameNumber(n - 1), False)
    for b in bones:
        pos, rot, sca = [], [], []
        for i in range(n):
            t = i / FPS
            for j in range(len(times) - 1):
                if t <= times[j + 1][0] or j == len(times) - 2:
                    u = max(0.0, min(1.0, (t - times[j][0]) / (times[j + 1][0] - times[j][0])))
                    u = u * u * (3 - 2 * u)
                    q = qslerp(times[j][1][b][0], times[j + 1][1][b][0], u)
                    break
            p = BASE_POSE[b][1]
            pos.append(unreal.Vector(*p))
            rot.append(unreal.Quat(*q))
            sca.append(unreal.Vector(1, 1, 1))
        c.add_bone_curve(b, False)
        c.set_bone_track_keys(b, pos, rot, sca, False)
    c.close_bracket(False)
    eal.save_loaded_asset(seq, False)
    print(name, seq.get_play_length())


# targets: forward, up, outward from the shoulder, cm
build("MM_Stab_A", "r", (-14.0, -8.0, 12.0), (56.0, 12.0, -8.0), True)      # chest thrust
build("MM_Stab_B", "r", (-14.0, -12.0, 14.0), (56.0, 2.0, -6.0), True)      # lower, to the gut
build("MM_Stab_C", "r", (-8.0, -28.0, 12.0), (50.0, 24.0, -12.0), True)     # rising
build("MM_Punch_A", "r", (4.0, -14.0, 2.0), (50.0, -4.0, -10.0), False)     # right straight
build("MM_Punch_B", "l", (4.0, -14.0, 2.0), (50.0, -4.0, -10.0), False)     # left cross
build("MM_Punch_C", "r", (-4.0, -24.0, 8.0), (38.0, -18.0, -14.0), False)   # body shot
build_hold()
print("strikes ok")

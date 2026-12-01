"""Stage 2 of the zombies: fits a skeleton to each cleaned body, skins it and authors its animations, then exports one FBX with
mesh, skeleton and all clips. Each body has its own skeleton, so children keep their proportions.
Skinning is by distance to the fitted bones with left / right and height gates, because Tripo meshes are layered, open shells
that heat-map weights fail on. Clips are poses in the character's axes (the mesh faces -Y; +X is its left): X leans forward,
thigh forward is -X, knee bend is +X. Every frame the pelvis height is solved so the lowest foot stays on the floor.
usage: blender -b --factory-startup -P tools/ue/zombie_rig_blender.py -- <id> [<id> ...] [--preview]"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
FPS = 30
# fingertip height (measured from the renders: hems and holsters can reach further out than the hands) / chin height / shoulder height / hip height / knee height as a fraction of the body; limp side; arm style; pace and hunch
MODELS = {
    "zombie_evacuee": dict(tip=.41, hand=(.21, .005, .465), bare=False, skin=None, chin=.855, sho=.81, hip=.52, knee=.27, limp="r", arms="hang", pace=1.0, hunch=26, loll=14),
    "zombie_vest": dict(tip=.418, hand=(.205, .05, .46), bare=True, skin=None, chin=.856, sho=.81, hip=.52, knee=.27, limp="l", arms="reach_r", pace=0.92, hunch=20, loll=-16),
}
PARENT = {"root": None, "pelvis": "root", "spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02", "neck_01": "spine_03", "head": "neck_01"}
for s in "lr":
    PARENT.update({"clavicle_" + s: "spine_03", "upperarm_" + s: "clavicle_" + s, "lowerarm_" + s: "upperarm_" + s, "hand_" + s: "lowerarm_" + s,
                   "thigh_" + s: "pelvis", "calf_" + s: "thigh_" + s, "foot_" + s: "calf_" + s, "ball_" + s: "foot_" + s})
ORDER = list(PARENT)


def fit(V, cfg):
    H = V[:, 2].max()
    x, y, z = V[:, 0], V[:, 1], V[:, 2]

    def ym(zc, half=.12):
        m = (np.abs(z - zc) < .012 * H) & (np.abs(x) < half * H)
        return float(y[m].mean()) if m.any() else 0.0

    J = {}
    hip, chin, sho = cfg["hip"] * H, cfg["chin"] * H, cfg["sho"] * H
    J["root"] = ((0, 0, 0), (0, 0, .1 * H))
    pel = (0, ym(hip), hip)
    chest = (0, ym(sho - .05 * H), sho - .05 * H)
    sp1 = (0, ym(hip + .07 * H), hip + .07 * H)
    sp2 = (0, ym((hip + .07 * H + chest[2]) / 2), (hip + .07 * H + chest[2]) / 2)
    neck = (0, ym(chin - .03 * H, .06), chin - .03 * H)
    head = (0, ym(chin + .01 * H, .06), chin + .01 * H)
    J["pelvis"] = (pel, sp1)
    J["spine_01"] = (sp1, sp2)
    J["spine_02"] = (sp2, chest)
    J["spine_03"] = (chest, neck)
    J["neck_01"] = (neck, head)
    J["head"] = (head, (0, head[1], H))
    arm = {}
    for s, sn in ((1, "l"), (-1, "r")):
        side = s * x > 0
        # arms hang steeply, so scan by height: in each slice the arm is the outermost cluster of points, split from the
        # torso by a gap. Slices where it has merged with the body are too wide and are skipped.
        bins = []
        T_z = cfg["tip"] * H
        zc = T_z + .03 * H
        while zc < sho:
            m = side & (np.abs(z - zc) < .012 * H)
            if m.sum() > 3:
                xs = np.sort((s * x)[m])
                gaps = np.nonzero(np.diff(xs) > .012 * H)[0]
                lo = xs[gaps[-1] + 1] if len(gaps) else xs[0]
                if xs[-1] - lo < .13 * H and lo > .05 * H:
                    c_m = m & (s * x >= lo)
                    bins.append((float((lo + xs[-1]) / 2), zc, float(y[c_m].mean())))
            zc += .02 * H
        b = np.array(bins)
        # the line through the upper arm and forearm gives the shoulder; the fingertip is where the line's cluster ends
        a, q = np.polyfit(b[:, 1], b[:, 0], 1)
        Sz = float(sho)
        Sx = float(np.clip(a * Sz + q, .07 * H, .17 * H))
        S = np.array((s * Sx, float(b[-1, 2]), Sz))
        hx, hy, hz = cfg["hand"]  # measured from a gridded render, as fractions of the height
        T = np.array((s * hx * H, hy * H, (hz - .05) * H))
        Wr0 = np.array((s * hx * H, hy * H, (hz + .055) * H))
        E = S + (Wr0 - S) * .58
        Wr = Wr0
        arm[s] = math.atan2(abs(T[0] - S[0]), abs(T[2] - S[2]))
        J["clavicle_" + sn] = ((s * .02 * H, chest[1], Sz - .01 * H), tuple(S))
        J["upperarm_" + sn] = (tuple(S), tuple(E))
        J["lowerarm_" + sn] = (tuple(E), tuple(Wr))
        J["hand_" + sn] = (tuple(Wr), tuple(T))
        kz = cfg["knee"] * H
        m = side & (np.abs(z - kz) < .015 * H) & (np.abs(x) < .22 * H)
        K = np.array((float(x[m].mean()), float(y[m].mean()), kz))
        m = side & (np.abs(z - .06 * H) < .012 * H) & (np.abs(x) < .22 * H)
        A = np.array((float(x[m].mean()), float(y[m].mean()), .06 * H))
        m = side & (z < .035 * H) & (np.abs(x) < .24 * H)
        toe_y = float(y[m].min())
        heel_y = float(y[m].max())
        ball_y = toe_y + (heel_y - toe_y) * .28
        fx = float(x[m].mean())
        A[1] = heel_y + (toe_y - heel_y) * .28
        Hp = (float(np.clip(K[0] * .85, -.11 * H, .11 * H)), pel[1], hip - .02 * H)
        J["thigh_" + sn] = (Hp, tuple(K))
        J["calf_" + sn] = (tuple(K), tuple(A))
        J["foot_" + sn] = (tuple(A), (fx, ball_y, .018 * H))
        J["ball_" + sn] = ((fx, ball_y, .018 * H), (fx, toe_y, .012 * H))
    return J, arm, H


def seg_dist(P, a, b):
    a, b = np.array(a), np.array(b)
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def skin(ob, J, cfg, H):
    V = np.array([v.co[:] for v in ob.data.vertices])
    x, z = V[:, 0], V[:, 2]
    names = [b for b in ORDER if b != "root"]
    W = np.zeros((len(V), len(names)))
    # hands (and bare forearms) are found by flooding along the real surface from the measured hand centre. They touch the dress
    # or trousers beside them but are not connected to them, so those can't get pulled along.
    edges = np.array([ed.vertices[:] for ed in ob.data.edges])
    nbr = [[] for _ in range(len(V))]
    for p_, q_ in edges:
        nbr[p_].append(q_)
        nbr[q_].append(p_)

    def flood(seed, ok):
        seen = np.zeros(len(V), bool)
        seen[seed] = True
        st = [seed]
        while st:
            i_ = st.pop()
            for j_ in nbr[i_]:
                if ok[j_] and not seen[j_]:
                    seen[j_] = True
                    st.append(j_)
        return seen

    ARM, HAND = {}, {}
    hx, hy, hz = cfg["hand"]
    # Tripo sometimes fuses a hand to the clothes it touches. Where it has, colour tells skin from cloth: the boy's skin against
    # blue denim, the girl's darker arm against her pale dress.
    skin_ok = np.ones(len(V), bool)
    if cfg["skin"]:
        path = bpy.path.abspath(os.path.join(ROOT, "ue_export", "zombies", ob.name[3:], "basecolor.png"))
        im = bpy.data.images.load(path)
        tw, th = im.size
        px = np.empty(tw * th * 4, np.float32)
        im.pixels.foreach_get(px)
        px = px.reshape(th, tw, 4)
        col = np.zeros((len(V), 3))
        cnt_ = np.zeros(len(V))
        uvl = ob.data.uv_layers.active.data
        for lp in ob.data.loops:
            u, v = uvl[lp.index].uv
            col[lp.vertex_index] += px[min(th - 1, max(0, int(v * th))), min(tw - 1, max(0, int(u * tw))), :3]
            cnt_[lp.vertex_index] += 1
        col /= np.maximum(cnt_, 1)[:, None]
        skin_ok = col.mean(axis=1) < .46 if cfg["skin"] == "dark" else col[:, 0] > col[:, 2] * 1.12
        print("skin share", round(float(skin_ok.mean()), 2), flush=True)
    for sn_, s_ in (("l", 1), ("r", -1)):
        c_ = np.array((s_ * hx * H, hy * H, hz * H))
        d_ = np.linalg.norm(V - c_, axis=1)
        d_[s_ * x <= 0] = 1e9
        d_[~skin_ok] = 1e9
        seed = int(np.argmin(d_))
        HAND[sn_] = flood(seed, d_ < .065 * H)
        S_, T_ = np.array(J["upperarm_" + sn_][0]), np.array(J["hand_" + sn_][1])
        if cfg["skin"] == "warm":
            # a sleeve, not skin: flood from the cuff along a tight band round the arm, so the hoodie's side stays on the body
            band = (seg_dist(V, S_, T_) < .042 * H) & (z < S_[2] - .05 * H) & (s_ * x > 0) & ~skin_ok
            w_ = np.array(J["hand_" + sn_][0]) + np.array((0, 0, .015 * H))
            dc = np.linalg.norm(V - w_, axis=1)
            dc[~band] = 1e9
            ARM[sn_] = flood(int(np.argmin(dc)), band) | HAND[sn_]
        else:
            ARM[sn_] = flood(seed, (seg_dist(V, S_, T_) < .055 * H) & (z < S_[2] - .05 * H) & (s_ * x > 0) & skin_ok) | HAND[sn_]
        print("hand", sn_, int(HAND[sn_].sum()), "arm", int(ARM[sn_].sum()), "of", len(V), flush=True)
    any_arm = ARM["l"] | ARM["r"]
    for i, b in enumerate(names):
        d = seg_dist(V, *J[b])
        g = np.ones(len(V), bool)
        s = 1 if b.endswith("_l") else -1
        if b[:4] in ("clav", "uppe", "lowe", "hand"):
            sx = abs(J["upperarm_" + b[-1]][0][0])
            g = s * x > (sx * .55 if b.startswith("clav") else sx * .85 if b.startswith("upper") else 0)
            if b.startswith("upper") or b.startswith("lower"):
                # only the sleeve: anything inside the arm's line at that height is the jacket's side and stays on the torso
                sn_ = b[-1]
                S_, T_ = J["upperarm_" + sn_][0], J["hand_" + sn_][1]
                u_ = np.clip((S_[2] - z) / max(S_[2] - T_[2], 1e-6), -.15, 1.0)
                line = (s * x > abs(S_[0]) + (abs(T_[0]) - abs(S_[0])) * u_ - .03 * H) & (z > J["hand_" + sn_][0][2] - .03 * H)  # not past the cuff
                g = ((z > S_[2] - .05 * H) & line | ARM[sn_]) if cfg["bare"] else (line | ARM[sn_])
            if b.startswith("hand"):
                g = HAND[b[-1]]
            if b.startswith("clav"):
                g = g & ~any_arm
        elif b[:4] in ("thig", "calf", "foot", "ball"):
            g = (s * x > -.01 * H) & (z < cfg["hip"] * H + .01 * H)
            if b.startswith("foot") or b.startswith("ball"):
                g &= z < .1 * H
            if b.startswith("calf"):
                g &= z < cfg["knee"] * H + .05 * H
        elif b == "head":
            g = z > cfg["chin"] * H - .04 * H
        elif b == "neck_01":
            g = (z > cfg["chin"] * H - .08 * H) & (z < cfg["chin"] * H + .06 * H)
        if b[:4] not in ("clav", "uppe", "lowe", "hand"):
            g = g & ~any_arm
        W[:, i] = g / (d + .004 * H) ** 4
    # keep the three strongest, normalise
    idx = np.argsort(W, axis=1)[:, :-3]
    np.put_along_axis(W, idx, 0, axis=1)
    W /= W.sum(axis=1, keepdims=True)
    e = np.array([ed.vertices[:] for ed in ob.data.edges])
    for _ in range(3):
        acc = np.zeros_like(W)
        cnt = np.zeros(len(V))
        np.add.at(acc, e[:, 0], W[e[:, 1]])
        np.add.at(acc, e[:, 1], W[e[:, 0]])
        np.add.at(cnt, e[:, 0], 1)
        np.add.at(cnt, e[:, 1], 1)
        m = cnt > 0
        W[m] = W[m] * .5 + acc[m] / cnt[m, None] * .5
    idx = np.argsort(W, axis=1)[:, :-4]
    np.put_along_axis(W, idx, 0, axis=1)
    W /= W.sum(axis=1, keepdims=True)
    for i, b in enumerate(names):
        vg = ob.vertex_groups.new(name=b)
        for vi in np.nonzero(W[:, i])[0]:
            vg.add([int(vi)], float(W[vi, i]), "REPLACE")


def rot(d):
    return Euler((math.radians(d[0]), 0, 0)).to_matrix() if False else None


def delta(x=0.0, y=0.0, z=0.0):
    rz = Matrix.Rotation(math.radians(z), 3, "Z")
    rx = Matrix.Rotation(math.radians(x), 3, "X")
    ry = Matrix.Rotation(math.radians(y), 3, "Y")
    return rz @ rx @ ry


class Pose(dict):
    def add(self, b, x=0.0, y=0.0, z=0.0):
        o = self.get(b, (0.0, 0.0, 0.0))
        self[b] = (o[0] + x, o[1] + y, o[2] + z)

    def mix(self, other, t):
        out = Pose()
        for b in set(self) | set(other):
            p, q = self.get(b, (0, 0, 0)), other.get(b, (0, 0, 0))
            out[b] = tuple(p[i] + (q[i] - p[i]) * t for i in range(3))
        out.off = tuple(self.off[i] + (other.off[i] - self.off[i]) * t for i in range(3))
        return out

    off = (0.0, 0.0, 0.0)


def hanging(p, A, sway=0.0, bend=14, drop=4):
    """arms hang limp from the A-pose"""
    for sg, sn in ((1, "l"), (-1, "r")):
        p.add("upperarm_" + sn, x=sway * sg, y=sg * (math.degrees(A[sg]) - drop))
        p.add("lowerarm_" + sn, x=-bend)


def spine(p, hunch, loll, t=0.0):
    p.add("spine_01", x=hunch * .3)
    p.add("spine_02", x=hunch * .35)
    p.add("spine_03", x=hunch * .35)
    p.add("neck_01", x=-hunch * .25, y=loll * .4)
    p.add("head", x=-hunch * .25, y=loll * .6)


def leg(p, sn, thigh, knee, foot=None, out=0.0):
    p.add("thigh_" + sn, x=thigh, z=(1 if sn == "l" else -1) * out)
    p.add("calf_" + sn, x=knee)
    p.add("foot_" + sn, x=-(thigh + knee) if foot is None else foot)


def walk(cfg, A, t, T, amp, kn, hunch_extra=0.0, reach=False):
    ph = 2 * math.pi * t / T
    pw = ph + .28 * math.sin(ph)
    bad = cfg["limp"]
    good = "l" if bad == "r" else "r"
    p = Pose()
    hunch = cfg["hunch"] + hunch_extra
    s_g, c_g = math.sin(pw), math.cos(pw)
    s_b, c_b = math.sin(pw + math.pi), math.cos(pw + math.pi)
    # the good leg steps, the bad leg drags stiff with its toes turned down when it swings
    th = -(amp * s_g + 9)
    kk = 8 + kn * max(0.0, c_g) ** 1.4
    leg(p, good, th, kk, foot=-(th + kk) * .92 - 10 * max(0.0, c_g))
    th2 = -(amp * .6 * s_b + 5)
    kk2 = 4 + kn * .22 * max(0.0, c_b)
    leg(p, bad, th2, kk2, foot=-(th2 + kk2) * .75 + 26 * max(0.0, c_b), out=12)
    sgn = 1 if bad == "l" else -1
    roll = 4 * math.sin(pw) + 3
    p.add("pelvis", y=-sgn * roll, z=7 * math.sin(ph))
    p.off = (-sgn * .012 * math.sin(pw) + sgn * .012, 0.0, 0.0)
    spine(p, hunch, cfg["loll"])
    p.add("spine_01", y=sgn * roll * .4, z=-5 * math.sin(ph))
    p.add("spine_02", y=sgn * roll * .3, z=-5 * math.sin(ph), x=1.5 * math.sin(2 * ph))
    p.add("spine_03", y=sgn * roll * .3, z=-4 * math.sin(ph), x=1.5 * math.sin(2 * ph))
    p.add("head", x=5 * math.sin(2 * ph + .7), y=6 * math.sin(ph + .4), z=11 * math.sin(ph + 1.1))
    swing = (amp * .45) * math.sin(pw)
    style = "both" if reach else cfg["arms"]
    for sg, sn in ((1, "l"), (-1, "r")):
        raised = style == "both" or style == "reach_" + sn
        if raised:
            lift = -(62 if style != "both" else 72) - 6 * math.sin(ph + (0 if sn == "l" else 2.1))
            p.add("upperarm_" + sn, x=lift, y=sg * (math.degrees(A[sg]) - 16), z=-sg * 8)
            p.add("lowerarm_" + sn, x=-16 - 8 * math.sin(2 * ph + sg))
            p.add("hand_" + sn, x=20)
        else:
            p.add("upperarm_" + sn, x=(1 if sn == bad else -1) * swing * .7, y=sg * (math.degrees(A[sg]) - 3))
            p.add("lowerarm_" + sn, x=-10 - 5 * math.sin(ph))
    return p


def idle(cfg, A, t, T=4.0, menace=False):
    ph = 2 * math.pi * t / T
    p = Pose()
    sgn = 1 if cfg["limp"] == "l" else -1
    leg(p, "l", -8 - 1.5 * math.sin(ph), 12 + 2 * math.sin(ph))
    leg(p, "r", -8 + 1.5 * math.sin(ph), 12 - 2 * math.sin(ph))
    p.add("pelvis", y=-sgn * (3 + 2 * math.sin(ph)), z=3 * math.sin(ph))
    spine(p, cfg["hunch"] + (8 if menace else 0), cfg["loll"])
    p.add("spine_03", x=2.5 * math.sin(2 * ph), z=-3 * math.sin(ph))
    p.add("head", x=3 * math.sin(2 * ph + 1), y=5 * math.sin(ph), z=9 * math.sin(ph + .6))
    if menace:
        for sg, sn in ((1, "l"), (-1, "r")):
            p.add("upperarm_" + sn, x=-48 - 5 * math.sin(2 * ph + sg), y=sg * (math.degrees(A[sg]) - 14), z=-sg * 6)
            p.add("lowerarm_" + sn, x=-30 - 6 * math.sin(3 * ph + sg))
    else:
        hanging(p, A, sway=1.5 * math.sin(ph), bend=12)
    return p


def key(fn, x0=None):
    return fn


def groan(cfg, A, t, T=2.4):
    p = idle(cfg, A, t, T=T)
    k = math.sin(math.pi * t / T) ** 2
    p.add("spine_03", x=-12 * k)
    p.add("neck_01", x=-14 * k)
    p.add("head", x=-22 * k)
    return p


def strike_keys(cfg, A):
    m = idle(cfg, A, 0.0, menace=True)
    wind = idle(cfg, A, 0.0, menace=True)
    wind.add("spine_02", x=-10)
    wind.add("spine_03", x=-10)
    wind.add("pelvis", z=-6)
    for sg, sn in ((1, "l"), (-1, "r")):
        wind.add("upperarm_" + sn, x=-48)
        wind.add("lowerarm_" + sn, x=-10)
    wind.add("head", x=-10)
    wind.off = (0, .02, 0)
    lunge = idle(cfg, A, 0.0, menace=True)
    lunge.add("thigh_l", x=-8)
    lunge.add("calf_l", x=6)
    lunge.add("foot_l", x=2)
    lunge.add("spine_02", x=14)
    lunge.add("spine_03", x=14)
    for sg, sn in ((1, "l"), (-1, "r")):
        lunge.add("upperarm_" + sn, x=-28, y=sg * 8)
        lunge.add("lowerarm_" + sn, x=4)
        lunge.add("hand_" + sn, x=-15)
    lunge.off = (0, -.09, 0)
    bite = lunge.mix(lunge, 0)
    bite.add("spine_03", x=8)
    bite.add("head", x=22, z=9)
    for sg, sn in ((1, "l"), (-1, "r")):
        bite.add("lowerarm_" + sn, x=-38)
    bite.off = (0, -.11, 0)
    return [(0.0, m), (.22, wind), (.42, lunge), (.62, bite), (.8, bite), (1.1, m)]


def stagger_keys(cfg, A):
    m = idle(cfg, A, 0.0)
    back = idle(cfg, A, 0.0)
    back.add("spine_01", x=-10)
    back.add("spine_02", x=-14)
    back.add("spine_03", x=-14)
    back.add("head", x=-24, z=16)
    leg(back, "l", 10, 6)
    for sg, sn in ((1, "l"), (-1, "r")):
        back.add("upperarm_" + sn, x=-22, y=-sg * 26)
        back.add("lowerarm_" + sn, x=-26)
    back.off = (0, .03, 0)
    return [(0.0, m), (.12, back), (.3, back.mix(m, .35)), (.55, m)]


def collapse_keys(cfg, A):
    m = idle(cfg, A, 0.0)
    buckle = idle(cfg, A, 0.0)
    leg(buckle, "l", -46, 86)
    leg(buckle, "r", -38, 74)
    buckle.add("spine_02", x=14)
    buckle.add("spine_03", x=14)
    buckle.add("head", x=24)
    fall = Pose()
    leg(fall, "l", -12, 38, foot=8)
    leg(fall, "r", -28, 60, foot=8)
    fall.add("pelvis", x=46)
    fall.add("spine_02", x=16)
    fall.add("spine_03", x=12)
    fall.add("head", x=18, z=20)
    hanging(fall, A, bend=20)
    for sg, sn in ((1, "l"), (-1, "r")):
        fall.add("upperarm_" + sn, x=-34)
    fall.off = (0, -.16, 0)
    down = Pose()
    leg(down, "l", 3, 14, foot=30)
    leg(down, "r", -10, 32, foot=30, out=8)
    down.add("pelvis", x=86)
    down.add("spine_02", x=2)
    down.add("spine_03", x=2)
    down.add("neck_01", x=-6)
    down.add("head", x=-12, z=46)
    for sg, sn in ((1, "l"), (-1, "r")):
        down.add("upperarm_" + sn, x=-(38 if sn == "l" else 8), y=sg * (math.degrees(A[sg]) - 34))
        down.add("lowerarm_" + sn, x=-30)
    down.off = (0, -.3, 0)
    return [(0.0, m), (.28, buckle), (.72, fall), (1.05, down), (1.5, down)]


# the finisher victims: the player's side is tools/ue/ue_finisher_anims.py. Facing is -Y; pelvis x tips the body forward,
# pelvis z turns it; off is in heights (-y forward). The director places the zombie so its feet are where these clips expect.
def fin_a_keys(cfg, A):
    """Wall Pin: the zombie is spun round by the collar (it starts facing the player, ends facing the wall), its face hits
    the wall, the knife jolts its head forward, it slides down the wall onto its knees"""
    face = idle(cfg, A, 0.0, menace=True)
    face.add("pelvis", z=175)
    spin = idle(cfg, A, 0.0)
    spin.add("pelvis", z=20)
    for sg, sn in ((1, "l"), (-1, "r")):
        spin.add("upperarm_" + sn, x=-30, y=-sg * 30)
        spin.add("lowerarm_" + sn, x=-20)
    spin.add("head", x=-14, z=-20)
    spin.off = (0, -.03, 0)
    hit = idle(cfg, A, 0.0)
    spine(hit, 6, 0)
    hit.add("head", x=-16)
    for sg, sn in ((1, "l"), (-1, "r")):
        hit.add("upperarm_" + sn, x=-78, y=-sg * 12)
        hit.add("lowerarm_" + sn, x=-48)
    hit.off = (0, -.07, 0)
    stab = hit.mix(hit, 0)
    stab.add("head", x=26)
    stab.add("neck_01", x=8)
    stab.add("spine_03", x=6)
    for sg, sn in ((1, "l"), (-1, "r")):
        stab.add("lowerarm_" + sn, x=-22)
        stab.add("hand_" + sn, x=30)
    stab.off = (0, -.075, 0)
    sag = stab.mix(stab, 0)
    leg(sag, "l", -18, 42)
    leg(sag, "r", -14, 36)
    for sg, sn in ((1, "l"), (-1, "r")):
        sag.add("upperarm_" + sn, x=30)
    kneel = Pose()
    leg(kneel, "l", -10, 90, foot=24)
    leg(kneel, "r", -14, 92, foot=24)
    spine(kneel, 26, 10)
    kneel.add("head", x=22, z=14)
    hanging(kneel, A, bend=18)
    for sg, sn in ((1, "l"), (-1, "r")):
        kneel.add("upperarm_" + sn, x=-26)
    kneel.off = (0, -.05, 0)
    return [(0.0, face), (.3, spin), (.45, hit), (.75, stab), (1.05, sag), (1.8, kneel)]


def fin_b_keys(cfg, A):
    """Knee Breaker: the right knee folds under the kick, it drops to the knee, the head is pulled back by the hood, the strike
    jolts it, it falls on its face"""
    m = idle(cfg, A, 0.0, menace=True)
    hit = idle(cfg, A, 0.0, menace=True)
    leg(hit, "r", 14, 58, out=10)
    hit.add("pelvis", y=-10)
    hit.add("spine_02", x=10)
    hit.add("head", x=14, z=-10)
    for sg, sn in ((1, "l"), (-1, "r")):
        hit.add("upperarm_" + sn, x=20, y=-sg * 26)
    kneel = Pose()
    leg(kneel, "r", -8, 92, foot=24)
    leg(kneel, "l", -62, 74)
    spine(kneel, 18, 0)
    kneel.add("head", x=18)
    hanging(kneel, A, bend=26, sway=-10)
    kneel.off = (0, .01, 0)
    yank = kneel.mix(kneel, 0)
    yank.add("spine_02", x=-16)
    yank.add("spine_03", x=-18)
    yank.add("neck_01", x=-22)
    yank.add("head", x=-50)
    for sg, sn in ((1, "l"), (-1, "r")):
        yank.add("upperarm_" + sn, x=-44, y=-sg * 10)
        yank.add("lowerarm_" + sn, x=-50)
    yank.off = (0, .03, 0)
    jolt = yank.mix(yank, 0)
    jolt.add("head", x=18, z=10)
    jolt.add("spine_03", x=8)
    for sg, sn in ((1, "l"), (-1, "r")):
        jolt.add("upperarm_" + sn, x=26)
        jolt.add("hand_" + sn, x=-30)
    down = collapse_keys(cfg, A)[-1][1]
    return [(0.0, m), (.22, hit), (.45, kneel), (.7, yank), (1.0, jolt), (1.15, jolt), (1.9, down)]


def fin_c_keys(cfg, A):
    """Shove and Shoot: shoved back two stumbling steps, the shot snaps the head back, it falls flat on its back"""
    m = idle(cfg, A, 0.0, menace=True)
    shove = stagger_keys(cfg, A)[1][1].mix(stagger_keys(cfg, A)[1][1], 0)
    shove.add("spine_02", x=-6)
    shove.off = (0, .07, 0)
    stumble = idle(cfg, A, 0.0)
    leg(stumble, "r", 16, 18)
    leg(stumble, "l", -14, 22)
    spine(stumble, 6, 0)
    for sg, sn in ((1, "l"), (-1, "r")):
        stumble.add("upperarm_" + sn, x=-30, y=-sg * 20)
        stumble.add("lowerarm_" + sn, x=-30)
    stumble.off = (0, .15, 0)
    shot = stumble.mix(stumble, 0)
    shot.add("spine_02", x=-14)
    shot.add("spine_03", x=-14)
    shot.add("neck_01", x=-20)
    shot.add("head", x=-44, z=14)
    for sg, sn in ((1, "l"), (-1, "r")):
        shot.add("upperarm_" + sn, x=-20, y=-sg * 40)
    shot.off = (0, .17, 0)
    fall = Pose()
    leg(fall, "l", -40, 50)
    leg(fall, "r", -26, 30)
    fall.add("pelvis", x=-48)
    spine(fall, -10, 0)
    fall.add("head", x=-20, z=20)
    for sg, sn in ((1, "l"), (-1, "r")):
        fall.add("upperarm_" + sn, x=-60, y=sg * (math.degrees(A[sg]) - 50))
        fall.add("lowerarm_" + sn, x=-20)
    fall.off = (0, .3, 0)
    flat = Pose()
    leg(flat, "l", -14, 22, foot=-20)
    leg(flat, "r", -4, 8, foot=-30, out=10)
    flat.add("pelvis", x=-88)
    flat.add("spine_02", x=-2)
    flat.add("neck_01", x=8)
    flat.add("head", x=10, z=40)
    for sg, sn in ((1, "l"), (-1, "r")):
        flat.add("upperarm_" + sn, x=-(10 if sn == "l" else 30), y=sg * (math.degrees(A[sg]) - 60))
        flat.add("lowerarm_" + sn, x=-24)
    flat.off = (0, .42, 0)
    return [(0.0, m), (.15, shove), (.38, stumble), (.55, shot), (.95, fall), (1.25, flat), (1.7, flat)]


def from_keys(keys, t):
    for i in range(len(keys) - 1):
        a, pa = keys[i]
        b, pb = keys[i + 1]
        if t <= b or i == len(keys) - 2:
            u = max(0.0, min(1.0, (t - a) / (b - a)))
            return pa.mix(pb, u * u * (3 - 2 * u))


def still_arms(cfg, A, fn):
    """the children's arms are fused to their clothes, so they stay down: a hanging sway only. They attack with the head and body."""
    def wrapped(t):
        p = fn(t)
        for sg, sn in ((1, "l"), (-1, "r")):
            sway = max(-9.0, min(9.0, p.get("upperarm_" + sn, (0, 0, 0))[0]))
            p["upperarm_" + sn] = (sway, sg * max(math.degrees(A[sg]) - 3, 0), 0.0)
            p["lowerarm_" + sn] = (-7.0, 0.0, 0.0)
            p["hand_" + sn] = (0.0, 0.0, 0.0)
        return p
    return wrapped


def clips(cfg, A):
    if cfg.get("still"):
        out = clips(dict(cfg, still=False), A)
        return {k: (v[0], v[1], still_arms(cfg, A, v[2]), v[3]) for k, v in out.items()}
    pc = cfg["pace"]
    T_w, T_r = 1.6 / pc, .92 / pc
    k_s, k_c, k_d = strike_keys(cfg, A), stagger_keys(cfg, A), collapse_keys(cfg, A)
    k_fa, k_fb, k_fc = fin_a_keys(cfg, A), fin_b_keys(cfg, A), fin_c_keys(cfg, A)
    return {
        "Idle": (4.0, True, lambda t: idle(cfg, A, t), False),
        "Menace": (2.2, True, lambda t: idle(cfg, A, t, T=2.2, menace=True), False),
        "Groan": (2.4, True, lambda t: groan(cfg, A, t), False),
        "Shamble": (T_w, True, lambda t: walk(cfg, A, t, T_w, 19, 36), False),
        "Lurch": (T_r, True, lambda t: walk(cfg, A, t, T_r, 30, 56, hunch_extra=10, reach=True), False),
        "Grab": (1.1, False, lambda t: from_keys(k_s, t), False),
        "Stagger": (.55, False, lambda t: from_keys(k_c, t), False),
        "Collapse": (1.5, False, lambda t: from_keys(k_d, t), True),
        "FinA": (1.8, False, lambda t: from_keys(k_fa, t), True),
        "FinB": (1.9, False, lambda t: from_keys(k_fb, t), True),
        "FinC": (1.7, False, lambda t: from_keys(k_fc, t), True),
    }


def build(mid, preview):
    cfg = MODELS[mid]
    out = os.path.join(ROOT, "ue_export", "zombies", mid)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(out, "low.blend"))
    ob = bpy.data.objects["low"]
    ob.name = "SK_" + mid
    ob.data.name = "SK_" + mid
    V = np.array([v.co[:] for v in ob.data.vertices])
    J, A, H = fit(V, cfg)
    arm_d = bpy.data.armatures.new("Armature")
    arm = bpy.data.objects.new("Armature", arm_d)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for b in ORDER:
        e = arm_d.edit_bones.new(b)
        e.head, e.tail = Vector(J[b][0]), Vector(J[b][1])
        if (e.tail - e.head).length < 1e-3:
            e.tail = e.head + Vector((0, 0, .01))
    for b in ORDER:
        if PARENT[b]:
            arm_d.edit_bones[b].parent = arm_d.edit_bones[PARENT[b]]
    bpy.ops.object.mode_set(mode="OBJECT")
    skin(ob, J, cfg, H)
    ob.parent = arm
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm

    # material for previews and the FBX slot name
    mat = bpy.data.materials.new("M_" + mid)
    mat.use_nodes = True
    n = mat.node_tree.nodes
    bs = n["Principled BSDF"]
    bs.inputs["Roughness"].default_value = .85
    bs.inputs["Specular IOR Level"].default_value = .25
    t = n.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(out, "basecolor.png"))
    mat.node_tree.links.new(t.outputs[0], bs.inputs["Base Color"])
    tn = n.new("ShaderNodeTexImage")
    tn.image = bpy.data.images.load(os.path.join(out, "normal.png"))
    tn.image.colorspace_settings.name = "Non-Color"
    nm = n.new("ShaderNodeNormalMap")
    mat.node_tree.links.new(tn.outputs[0], nm.inputs["Color"])
    mat.node_tree.links.new(nm.outputs[0], bs.inputs["Normal"])
    ob.data.materials.clear()
    ob.data.materials.append(mat)

    # rest data for the floor solve
    head0 = {b: Vector(J[b][0]) for b in ORDER}
    tail0 = {b: Vector(J[b][1]) for b in ORDER}

    def fk(p, off):
        R, Pos = {}, {}
        for b in ORDER:
            par = PARENT[b]
            D = delta(*p.get(b, (0, 0, 0)))
            if par is None:
                R[b], Pos[b] = D, head0[b].copy()
            else:
                Pos[b] = Pos[par] + R[par] @ (head0[b] - head0[par])
                if b == "pelvis":
                    Pos[b] = Pos[b] + off
                R[b] = R[par] @ D
        return R, Pos

    if arm.animation_data is None:
        arm.animation_data_create()
    meta = {"height": H}
    bones = arm.pose.bones
    for pb in bones:
        pb.rotation_mode = "QUATERNION"
    R0 = {b: arm_d.bones[b].matrix_local.to_3x3() for b in ORDER}
    for name, (length, loop, fn, lying) in clips(cfg, A).items():
        act = bpy.data.actions.new(name)
        arm.animation_data.action = act
        nf = int(round(length * FPS))
        foots = {}
        for f in range(nf + 1):
            t = f / FPS
            if loop:
                t = (f % nf) / FPS  # the last key equals the first, so the clip loops without a pop
            p = fn(t)
            off0 = Vector((p.off[0] * H, p.off[1] * H, 0))
            R, Pos = fk(p, off0)
            tips = {}
            for b in ORDER:
                tips[b] = Pos[b] + R[b] @ (tail0[b] - head0[b])
            low = min(tips[k].z for k in ("ball_l", "ball_r"))
            low = min(low, Pos["foot_l"].z - .02 * H, Pos["foot_r"].z - .02 * H)
            if lying:
                low = min(low, *[Pos[b].z - .045 * H for b in ORDER if b != "root"])
            off = off0 + Vector((0, 0, -low))
            foots[f] = {k: (tips["ball_" + k].y, tips["ball_" + k].z - low) for k in "lr"}
            for b in ORDER:
                pb = bones[b]
                pb.rotation_quaternion = (R0[b].inverted() @ delta(*p.get(b, (0, 0, 0))) @ R0[b]).to_quaternion()
                pb.keyframe_insert("rotation_quaternion", frame=f + 1)
                if b == "pelvis":
                    pb.location = R0[b].inverted() @ off
                    pb.keyframe_insert("location", frame=f + 1)
        act.use_fake_user = True
        if name in ("Shamble", "Lurch"):
            # the speed at which the planted foot stays planted: how far it travels back while on the floor
            # the good leg sets the pace; the bad one is meant to drag
            sp = []
            k = "l" if cfg["limp"] == "r" else "r"
            zs_ = sorted(foots[f][k][1] for f in range(nf))
            z_mid = zs_[len(zs_) // 2]
            for f in range(nf):
                y0, z0 = foots[f][k]
                y1, z1 = foots[f + 1][k]
                if z0 <= z_mid and y1 > y0:
                    sp.append((y1 - y0) * FPS)
            meta[name] = (float(np.median(sp)) if sp else 0.0) * 100
    meta["fit"] = {b: [round(c, 3) for c in J[b][0]] for b in ("pelvis", "head", "upperarm_l", "hand_l", "thigh_l", "calf_l", "foot_l")}
    meta["armA"] = [round(math.degrees(A[1]), 1), round(math.degrees(A[-1]), 1)]
    with open(os.path.join(out, "meta.json"), "w") as f:
        json.dump(meta, f, indent=1)
    print("JSON" + json.dumps({mid: meta}), flush=True)

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, "SK_" + mid + ".fbx"), use_selection=True, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_ALL", object_types={"ARMATURE", "MESH"}, mesh_smooth_type="FACE", use_tspace=True,
                             add_leaf_bones=False, bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                             bake_anim_use_all_actions=True, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0,
                             path_mode="AUTO", axis_forward="-Z", axis_up="Y")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "rigged.blend"))

    if preview:
        scn = bpy.context.scene
        scn.render.engine = "CYCLES"
        scn.cycles.samples = 16
        scn.cycles.use_denoising = True
        try:
            pr = bpy.context.preferences.addons["cycles"].preferences
            pr.compute_device_type = "OPTIX"
            pr.get_devices()
            for d in pr.devices:
                d.use = True
            scn.cycles.device = "GPU"
        except Exception:
            pass
        scn.render.resolution_x, scn.render.resolution_y = 360, 480
        w = bpy.data.worlds.new("w")
        w.use_nodes = True
        w.node_tree.nodes["Background"].inputs[0].default_value = (.5, .5, .52, 1)
        scn.world = w
        s = bpy.data.lights.new("s", "SUN")
        s.energy = 2.5
        so = bpy.data.objects.new("s", s)
        scn.collection.objects.link(so)
        so.rotation_euler = (math.radians(55), 0, math.radians(30))
        c = bpy.data.cameras.new("c")
        c.lens = 70
        co = bpy.data.objects.new("c", c)
        scn.collection.objects.link(co)
        scn.camera = co
        pv = os.path.join(out, "preview")
        os.makedirs(pv, exist_ok=True)
        for name in ("Shamble", "Lurch", "Menace", "Grab", "Stagger", "Collapse", "FinA", "FinB", "FinC"):
            act = bpy.data.actions[name]
            arm.animation_data.action = act
            nf = int(act.frame_range[1])
            az = math.radians(75)
            tgt = Vector((0, {"Collapse": -.05, "FinC": .2}.get(name, 0) * H, H * .5))
            co.location = tgt + Vector((math.sin(az) * -1, -math.cos(az), .05)).normalized() * (H * 3.4)
            co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
            for i in range(6):
                scn.frame_set(1 + int((nf - 1) * i / 5))
                scn.render.filepath = os.path.join(pv, "%s_%d.png" % (name, i))
                bpy.ops.render.render(write_still=True)
        print("previews", mid, flush=True)


args = sys.argv[sys.argv.index("--") + 1:]
pv_ = "--preview" in args
for mid_ in [a for a in args if not a.startswith("--")]:
    build(mid_, pv_)

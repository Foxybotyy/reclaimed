"""Rigs a cleaned hero (ue_export/heroes/<id>/clean.blend) for Unreal: a skeleton named like the UE4 mannequin (root, pelvis, spine_01-03,
neck_01, head, clavicle / upperarm / lowerarm / hand, thigh / calf / foot / ball), so Unreal's IK rig auto-characterises it and the
retargeter maps the player pawn's motion onto it. Fingers are fused on the Tripo bodies, so the hand is one bone.
Joints: heights (and a rough x) read off the measuring sheets (hero_grid_*), then snapped to the centre of the limb by slicing the mesh
there. Weights: by sight, like bone heat but deterministic (bone heat silently left some bones with nothing on these bodies): a watertight
12 mm voxel hull of the body is built, and a bone weights a vertex only if the line from the bone out to it stays inside the hull,
nearer bones more (1/d^4); then side and height gates (arms off the coat, legs off each other, above the chin only head and neck)
and a few smoothing passes.
Writes ue_export/heroes/<id>/SK_<id>.fbx, rigged.blend and screenshots/heroes/rig_<id>.png (rest + stress poses).
usage: blender -b --factory-startup -P tools/ue/hero_rig_blender.py -- <id> [<id> ...]"""
import json
import math
import bmesh
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Vector

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
# metres; x is the character's left (+X). sho/elb/wri/tip/knee/ank: (x, z) on the left side, mirrored for the right
JOINTS = {
    "blond_fighter": dict(chin=1.43, pel=0.96, sho=(0.13, 1.32), elb=(0.22, 1.11), wri=(0.30, 0.93), tip=(0.335, 0.79), hip=(0.09, 0.88),
                          knee=(0.125, 0.53), ank=(0.135, 0.10),
                          # depth (+Y = toward the back) from the side sheet: slices there catch tied jackets, packs and coat tails
                          y=dict(pel=-0.01, sp1=-0.04, sp2=-0.05, chest=-0.05, neck=-0.04, head=-0.04, hip=0.0, knee=0.05, ank=0.05)),
    "black_fighter": dict(chin=1.43, pel=0.97, sho=(0.15, 1.32), elb=(0.27, 1.12), wri=(0.343, 0.95), tip=(0.376, 0.79), hip=(0.09, 0.90),
                          knee=(0.14, 0.55), ank=(0.19, 0.10),  # elbow hidden in the bunched sleeve: 55% along the arm
                          y=dict(pel=-0.045, sp1=-0.07, sp2=-0.07, chest=-0.07, neck=-0.07, head=-0.07, hip=-0.04, knee=-0.03, ank=0.04)),
    "anime_girl": dict(chin=1.425, pel=0.94, sho=(0.13, 1.30), elb=(0.245, 1.10), wri=(0.345, 0.90), tip=(0.37, 0.79), hip=(0.08, 0.87),
                       knee=(0.11, 0.54), ank=(0.16, 0.10),  # arms inside the oversized hoodie: shoulder-to-cuff line
                       y=dict(pel=0.0, sp1=-0.005, sp2=-0.01, chest=-0.01, neck=-0.01, head=-0.02, hip=0.0, knee=0.05, ank=0.07)),
    "man_fighter": dict(chin=1.62, pel=1.01, sho=(0.17, 1.44), elb=(0.28, 1.20), wri=(0.348, 1.00), tip=(0.345, 0.84), hip=(0.10, 0.93),
                        knee=(0.135, 0.56), ank=(0.18, 0.11),
                        y=dict(pel=-0.03, sp1=-0.03, sp2=-0.03, chest=-0.03, neck=-0.04, head=-0.05, hip=-0.02, knee=0.02, ank=0.05)),
    "hero6": dict(chin=1.46, pel=0.97, sho=(0.15, 1.34), elb=(0.235, 1.12), wri=(0.323, 0.95), tip=(0.342, 0.80), hip=(0.09, 0.88),
                  knee=(0.14, 0.52), ank=(0.18, 0.10),
                  y=dict(pel=-0.04, sp1=-0.05, sp2=-0.05, chest=-0.04, neck=-0.02, head=-0.03, hip=-0.03, knee=0.0, ank=0.03)),
    # 2026-11-09: 1.8 m, a jacket over a T-shirt and straight trousers; his centre line sits a few cm behind the sheet's zero
    "stylized_human": dict(chin=1.585, pel=1.00, sho=(0.17, 1.43), elb=(0.315, 1.19), wri=(0.40, 0.965), tip=(0.44, 0.80), hip=(0.09, 0.93),
                           knee=(0.13, 0.565), ank=(0.15, 0.10),
                           y=dict(pel=0.04, sp1=0.035, sp2=0.035, chest=0.035, neck=0.03, head=0.015, hip=0.04, knee=0.055, ank=0.075)),
    "desert_survivalist": dict(chin=1.49, pel=0.98, sho=(0.15, 1.37), elb=(0.265, 1.14), wri=(0.32, 0.96), tip=(0.327, 0.81), hip=(0.09, 0.91),
                               knee=(0.13, 0.52), ank=(0.15, 0.10),  # shoulders under the poncho, legs under the robe
                               y=dict(pel=-0.02, sp1=-0.03, sp2=-0.03, chest=-0.03, neck=-0.03, head=-0.02, hip=-0.01, knee=0.02, ank=0.05)),
}
PARENT = {"root": None, "pelvis": "root", "spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02", "neck_01": "spine_03", "head": "neck_01"}
for s in "lr":
    PARENT.update({"clavicle_" + s: "spine_03", "upperarm_" + s: "clavicle_" + s, "lowerarm_" + s: "upperarm_" + s, "hand_" + s: "lowerarm_" + s,
                   "thigh_" + s: "pelvis", "calf_" + s: "thigh_" + s, "foot_" + s: "calf_" + s, "ball_" + s: "foot_" + s})
ORDER = list(PARENT)


def islands(bm):
    bm.verts.ensure_lookup_table()
    seen, out = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        st, g = [v], []
        seen.add(v.index)
        while st:
            x = st.pop()
            g.append(x)
            for e in x.link_edges:
                w = e.other_vert(x)
                if w.index not in seen:
                    seen.add(w.index)
                    st.append(w)
        out.append(g)
    return out


def centre(V, z, x0, y0=0.0, r=0.06, dz=0.012, it=5):
    """centre of the mesh's cross-section at height z near (x0, y0): mean of the slice points within r, re-centred a few times"""
    sl = V[np.abs(V[:, 2] - z) < dz]
    x, y = x0, y0
    for _ in range(it):
        m = np.hypot(sl[:, 0] - x, sl[:, 1] - y) < r
        if m.sum() < 4:
            break
        x, y = float(sl[m, 0].mean()), float(sl[m, 1].mean())
    return x, y


def fit(V, J):
    B = {}
    zp, zc = J["pel"], J["chin"]
    zs = J["sho"][1]
    Y = J.get("y", {})
    def torso(z, r=0.16):
        return centre(V, z, 0.0, 0.0, r=r)[1]
    yp = Y.get("pel", torso(zp))
    zc1 = zp + 0.10
    zchest = zs - 0.07
    zc2 = (zc1 + zchest) / 2
    zneck = zs + 0.035
    zhead = zc + 0.015
    B["root"] = ((0, 0, 0), (0, 0.12, 0))
    B["pelvis"] = ((0, yp, zp), (0, Y.get("sp1", torso(zc1)), zc1))
    B["spine_01"] = (B["pelvis"][1], (0, Y.get("sp2", torso(zc2)), zc2))
    B["spine_02"] = (B["spine_01"][1], (0, Y.get("chest", torso(zchest)), zchest))
    B["spine_03"] = (B["spine_02"][1], (0, Y.get("neck", torso(zneck, 0.07)), zneck))
    yh = Y.get("head", centre(V, zhead + 0.05, 0.0, torso(zneck, 0.07), r=0.09)[1])
    B["neck_01"] = (B["spine_03"][1], (0, yh, zhead))
    B["head"] = ((0, yh, zhead), (0, yh, zhead + 0.16))
    for s, sn in ((1, "l"), (-1, "r")):
        def limb(key, r):
            x0, z = J[key]
            x, y = centre(V, z, s * x0, 0.0, r=r)
            return (x, y, z)
        S, E, W, T = limb("sho", 0.05), limb("elb", 0.045), limb("wri", 0.04), limb("tip", 0.045)
        Hp, K, A = limb("hip", 0.08), limb("knee", 0.07), limb("ank", 0.06)
        Hp = (s * J["hip"][0], Y.get("hip", yp), J["hip"][1])  # the hip slice catches skirts and tied jackets: keep the measured x
        if "knee" in Y:
            K = (K[0], Y["knee"], K[2])
        if "ank" in Y:
            A = (A[0], Y["ank"], A[2])
        B["clavicle_" + sn] = ((s * 0.03, B["spine_02"][1][1], zs - 0.02), S)
        B["upperarm_" + sn] = (S, E)
        B["lowerarm_" + sn] = (E, W)
        B["hand_" + sn] = (W, T)
        foot = V[(V[:, 2] < 0.04) & (s * V[:, 0] > 0.0) & (np.abs(V[:, 0] - A[0]) < 0.09)]
        toe_y, heel_y = float(foot[:, 1].min()), float(foot[:, 1].max())
        ball = (A[0], toe_y + (heel_y - toe_y) * 0.28, 0.03)
        B["thigh_" + sn] = (Hp, K)
        B["calf_" + sn] = (K, A)
        B["foot_" + sn] = (A, ball)
        B["ball_" + sn] = (ball, (A[0], toe_y + 0.01, 0.02))
    return B


def build_armature(B):
    ad = bpy.data.armatures.new("Armature")
    arm = bpy.data.objects.new("Armature", ad)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for n in ORDER:
        e = ad.edit_bones.new(n)
        e.head, e.tail = Vector(B[n][0]), Vector(B[n][1])
        if (e.tail - e.head).length < 0.01:
            e.tail = e.head + Vector((0, 0, 0.02))
        # a fixed up direction per chain, so twists read the same on every hero: arms and legs roll toward the front (-Y)
        e.align_roll(Vector((0, -1, 0)) if not n.startswith(("spine", "pelvis", "neck", "head", "root")) else Vector((0, -1, 0)))
    for n in ORDER:
        if PARENT[n]:
            ad.edit_bones[n].parent = ad.edit_bones[PARENT[n]]
            # connected chains: the arm and leg bones start where their parent ends
            if n.split("_")[0] in ("lowerarm", "hand", "calf", "foot", "ball", "spine", "neck", "head") and n not in ("spine_01",):
                if (ad.edit_bones[n].head - ad.edit_bones[PARENT[n]].tail).length < 1e-4:
                    ad.edit_bones[n].use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def weights(ob, arm, B):
    # watertight proxy
    proxy = ob.copy()
    proxy.data = ob.data.copy()
    proxy.name = "proxy"
    bpy.context.scene.collection.objects.link(proxy)
    proxy.vertex_groups.clear()
    rm = proxy.modifiers.new("remesh", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = 0.012
    rm.adaptivity = 0.0
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = proxy
    proxy.select_set(True)
    bpy.ops.object.modifier_apply(modifier="remesh")
    # bone heat gives up on the whole mesh if any loose blob (a hair strand, a buckle) can't be solved: keep only the body.
    # The dropped pieces take the weights of the nearest body surface below.
    import bmesh as _bm
    bm = _bm.new()
    bm.from_mesh(proxy.data)
    groups = [g for g in islands(bm)]
    small = [v for g in groups if len(g) < 0.03 * len(bm.verts) for v in g]
    _bm.ops.delete(bm, geom=small, context="VERTS")
    bm.to_mesh(proxy.data)
    bm.free()
    print("proxy faces", len(proxy.data.polygons), flush=True)
    # weights by sight: a bone weights a vertex only if the straight line from the bone out to the vertex stays inside the hull
    # (Blender's bone heat does the same, but silently gave some bones nothing on these bodies: a head, a hand). Nearer bones
    # weigh more (1/d^4). Vertices no bone can see (thin strands outside the hull) fall back to plain distance.
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    bm.from_mesh(proxy.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    bpy.data.objects.remove(proxy)
    names = [n for n in ORDER if n != "root"]
    V = np.array([v.co[:] for v in ob.data.vertices])
    D = np.zeros((len(V), len(names)))
    Q = np.zeros((len(V), len(names), 3))
    for k, n in enumerate(names):
        a, b = np.array(B[n][0]), np.array(B[n][1])
        ab = b - a
        t = np.clip(((V - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
        Q[:, k] = a + t[:, None] * ab
        D[:, k] = np.linalg.norm(V - Q[:, k], axis=1)
    VIS = np.zeros_like(D)
    near = np.argsort(D, axis=1)[:, :6]  # only the six nearest bones can matter
    for i_ in range(len(V)):
        p_ = Vector(V[i_])
        for k in near[i_]:
            q_ = Vector(Q[i_, k])
            d_ = D[i_, k]
            if d_ < 1e-4:
                VIS[i_, k] = 1
                continue
            hit, _, _, hd = tree.ray_cast(q_, (p_ - q_) / d_, d_)
            VIS[i_, k] = 1.0 if (hit is None or hd > d_ - 0.025) else 0.0
    W = VIS / (D + 0.01) ** 4
    blind = W.sum(1) < 1e-9
    W[blind] = 1.0 / (D[blind] + 0.01) ** 4
    print("verts no bone could see", int(blind.sum()), "of", len(V), flush=True)
    W = np.clip(W, 0, None)

    # gates: which bones may weight each vertex at all (G), applied to the sight weights and to the fallback alike
    x, z = V[:, 0], V[:, 2]
    G = np.ones_like(W)
    # the hand and forearm themselves: everything joined to them by mesh edges within 7 cm of the arm (the thumb sits inside
    # the inner-edge line below; coat panels beside the hand are separate pieces, so they are not reached)
    edges_ = np.array([ed.vertices[:] for ed in ob.data.edges])
    nbr = [[] for _ in range(len(V))]
    for a_, b_ in edges_:
        nbr[a_].append(b_)
        nbr[b_].append(a_)
    # connected pieces of the real mesh
    lab = -np.ones(len(V), int)
    PIECES = []
    for v0 in range(len(V)):
        if lab[v0] >= 0:
            continue
        st, g_ = [v0], [v0]
        lab[v0] = len(PIECES)
        while st:
            i_ = st.pop()
            for j_ in nbr[i_]:
                if lab[j_] < 0:
                    lab[j_] = len(PIECES)
                    st.append(j_)
                    g_.append(j_)
        PIECES.append(np.array(g_))
    ARMV = {}
    for sn in "lr":
        dch = np.minimum.reduce([D[:, names.index(b + sn)] for b in ("lowerarm_", "hand_")])
        wz = B["hand_" + sn][0][2]
        ok = dch < np.where(V[:, 2] > wz + 0.02, 0.11, 0.07)  # baggy sleeves above the wrist, tight at the hand where coats hang
        seen = (dch < 0.015)
        st = list(np.nonzero(seen)[0])
        while st:
            i_ = st.pop()
            for j_ in nbr[i_]:
                if ok[j_] and not seen[j_]:
                    seen[j_] = True
                    st.append(j_)
        # separate pieces that sit mostly by the forearm and hand are part of it too (bare fingers out of a fingerless glove)
        for g_ in PIECES:
            if (dch[g_] < 0.08).mean() > 0.6 or (len(g_) < 400 and np.linalg.norm(V[g_].mean(0) - V[g_][np.argmin(dch[g_])]) < 0.05 and dch[g_].min() < 0.06):
                seen[g_] = True
        ARMV[sn] = seen
        print("arm", sn, "joined verts", int(seen.sum()), flush=True)
    for k, n in enumerate(names):
        if n.endswith(("_l", "_r")):
            s = 1 if n.endswith("_l") else -1
            if n.startswith(("upperarm", "lowerarm", "hand")):
                # an arm never weights the body side of its own inner edge: the line through shoulder, elbow, wrist and fingertip
                # less the sleeve's thickness (7 cm at the shoulder down to 3.5 cm at the hand). Coat panels, hip pouches and a
                # holstered machete hang right beside the hands and otherwise stretch out with the arms. Nothing below the fingertips.
                sn = n[-1]
                pts = [B["upperarm_" + sn][0], B["lowerarm_" + sn][0], B["hand_" + sn][0], B["hand_" + sn][1]]
                zs_ = np.array([q[2] for q in pts])[::-1]
                xs_ = np.array([abs(q[0]) for q in pts])[::-1]
                ms_ = np.array([0.07, 0.055, 0.04, 0.035])[::-1]
                xl = np.interp(z, zs_, xs_)
                ml = np.interp(z, zs_, ms_)
                inside = (s * x < xl - ml) & (z < pts[0][2] + 0.03)
                G[((inside | (z < pts[3][2] - 0.04)) & ~ARMV[sn]) | (s * x < abs(pts[0][0]) * 0.7), k] = 0
                # by the hands hang coat tails, straps and sashes: the hand bone takes only the hand's own pieces, the forearm only
                # those or the sleeve above the wrist
                # below the elbow only what is joined to the forearm or hand follows the arm (coat straps hang there)
                G[~ARMV[sn] & (z < pts[1][2] - 0.03), k] = 0
                if n.startswith("hand"):
                    G[~ARMV[sn], k] = 0
                elif n.startswith("lowerarm"):
                    G[~ARMV[sn] & (z < pts[2][2] + 0.02), k] = 0
            elif n.startswith(("thigh", "calf", "foot", "ball")):
                G[(s * x < -0.02) | (z > B["thigh_" + n[-1]][0][2] + 0.12), k] = 0  # never the other side, nothing above the hips
            elif n.startswith("clavicle"):
                G[s * x < -0.02, k] = 0
    # the hand and forearm (and bare fingers) follow only their own arm: a thigh could see a finger tucked beside the hip
    for sn in "lr":
        own = [names.index(b + sn) for b in ("upperarm_", "lowerarm_", "hand_")]
        others = [k for k in range(len(names)) if k not in own]
        G[np.ix_(np.nonzero(ARMV[sn])[0], others)] = 0
    chin = B["head"][0][2] - 0.015
    for k, n in enumerate(names):
        if n not in ("head", "neck_01"):
            G[z > chin + 0.02, k] = 0  # hair, hoods and ponytails go with the head
    W *= G
    empty = W.sum(1) < 1e-9
    W[empty] = G[empty] / (D[empty] + 0.01) ** 4  # nobody allowed can see it: the nearest allowed bones by distance
    still = W.sum(1) < 1e-9
    W[still] = 1.0 / (D[still] + 0.01) ** 4
    print("verts on distance fallback", int(empty.sum()), "unconstrained", int(still.sum()), flush=True)
    e = np.array([ed.vertices[:] for ed in ob.data.edges])
    W /= W.sum(1, keepdims=True)
    for _ in range(2):
        acc = np.zeros_like(W)
        cnt = np.zeros(len(V))
        np.add.at(acc, e[:, 0], W[e[:, 1]])
        np.add.at(acc, e[:, 1], W[e[:, 0]])
        np.add.at(cnt, e[:, 0], 1)
        np.add.at(cnt, e[:, 1], 1)
        m = cnt > 0
        W[m] = W[m] * 0.6 + acc[m] / cnt[m, None] * 0.4
    W *= np.where(G.sum(1, keepdims=True) > 0, G, 1)
    W /= np.maximum(W.sum(1, keepdims=True), 1e-12)
    # small loose pieces (tatters, flaps, buckles) move as one: averaged weights, so a flap half on the arm and half on the body
    # swings as a whole instead of stretching into a spike when the arms come up
    rigid = 0
    for g_ in PIECES:
        if len(g_) < 0.03 * len(V) and not ARMV["l"][g_].any() and not ARMV["r"][g_].any():
            W[g_] = W[g_].mean(0)
            rigid += 1
    print("rigid small pieces", rigid, "of", len(PIECES), flush=True)
    idx = np.argsort(W, axis=1)[:, :-4]
    np.put_along_axis(W, idx, 0, axis=1)
    W[W < 0.02] = 0
    W /= W.sum(1, keepdims=True)
    for g in list(ob.vertex_groups):
        ob.vertex_groups.remove(g)
    for k, n in enumerate(names):
        vg = ob.vertex_groups.new(name=n)
        for vi in np.nonzero(W[:, k])[0]:
            vg.add([int(vi)], float(W[vi, k]), "REPLACE")
    # Tripo fuses a hand to the coat where they touch: the faces bridging hand vertices to clearly-body vertices stretch into long
    # strips as soon as the arm moves. Cut just those faces (in rest the two sides touch, so nothing opens up there).
    cut = 0
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    bad = []
    for sn in "lr":
        own = [names.index(b + sn) for b in ("upperarm_", "lowerarm_", "hand_")]
        share = W[:, own].sum(1)
        for f in bm.faces:
            ids = [v.index for v in f.verts]
            if any(ARMV[sn][i] for i in ids) and any((share[i] < 0.6) and not ARMV[sn][i] for i in ids):
                bad.append(f)
    bad = list(set(bad))
    cut = len(bad)
    bmesh.ops.delete(bm, geom=bad, context="FACES_ONLY")
    bm.to_mesh(ob.data)
    bm.free()
    print("bridge faces cut", cut, flush=True)
    return {n: int((W[:, k] > 0.5).sum()) for k, n in enumerate(names)}


def fix_straps(ob, arm):
    """Arms up, measure every edge: a separate piece (strap, sash, coat tail) that stretches past 2.5x is half on the arm and half
    on the body. Take its arm weights away so it hangs with the body."""
    me = ob.data
    E = np.array([e.vertices[:] for e in me.edges])
    V0 = np.array([v.co[:] for v in me.vertices])
    pose(arm, {"upperarm_l": (0, -70, 0), "upperarm_r": (0, 70, 0), "lowerarm_l": (0, 0, -30), "lowerarm_r": (0, 0, 30)})
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg).to_mesh()
    V1 = np.array([v.co[:] for v in ev.vertices])
    ob.evaluated_get(dg).to_mesh_clear()
    pose(arm, {})
    l0 = np.linalg.norm(V0[E[:, 0]] - V0[E[:, 1]], axis=1)
    l1 = np.linalg.norm(V1[E[:, 0]] - V1[E[:, 1]], axis=1)
    # only stretch below the elbows counts: above, armpits and sleeves stretch by design (and a jacket with its sleeves is one piece)
    elbow_z = min(arm.data.bones["lowerarm_l"].head_local.z, arm.data.bones["lowerarm_r"].head_local.z)
    zmid = (V0[E[:, 0], 2] + V0[E[:, 1], 2]) / 2
    bad = (l1 > 2.5 * np.maximum(l0, 0.002)) & (zmid < elbow_z - 0.05)
    # pieces
    lab = -np.ones(len(V0), int)
    nbr = [[] for _ in range(len(V0))]
    for a_, b_ in E:
        nbr[a_].append(b_)
        nbr[b_].append(a_)
    n_p = 0
    for v0 in range(len(V0)):
        if lab[v0] >= 0:
            continue
        st = [v0]
        lab[v0] = n_p
        while st:
            i_ = st.pop()
            for j_ in nbr[i_]:
                if lab[j_] < 0:
                    lab[j_] = n_p
                    st.append(j_)
        n_p += 1
    bad_p = set(lab[E[bad, 0]])
    arm_groups = [g for g in ob.vertex_groups if g.name.split("_")[0] in ("upperarm", "lowerarm", "hand")]
    fixed = 0
    for pid in bad_p:
        vids = np.nonzero(lab == pid)[0]
        if len(vids) > 0.25 * len(V0):
            continue  # the body itself: its armpits stretch by design
        for g in arm_groups:
            g.remove([int(i) for i in vids])
        # renormalise what is left (or the nearest spine bone if nothing is)
        for i in vids:
            v = me.vertices[int(i)]
            tot = sum(x.weight for x in v.groups)
            if tot < 1e-6:
                ob.vertex_groups["spine_02"].add([int(i)], 1.0, "REPLACE")
            else:
                for x in v.groups:
                    x.weight /= tot
        fixed += 1
    print("stretched pieces moved to the body", fixed, "of", len(bad_p), flush=True)


POSES = [
    ("rest", {}),
    ("arms up", {"upperarm_l": (0, -70, 0), "upperarm_r": (0, 70, 0), "lowerarm_l": (0, 0, -40), "lowerarm_r": (0, 0, 40)}),
    ("run", {"thigh_l": (-60, 0, 0), "calf_l": (80, 0, 0), "thigh_r": (25, 0, 0), "calf_r": (20, 0, 0), "upperarm_l": (40, 0, 0), "upperarm_r": (-40, 0, 0),
             "lowerarm_l": (-60, 0, 0), "lowerarm_r": (-60, 0, 0), "spine_02": (-8, 0, 0)}),
    ("crouch", {"thigh_l": (-95, 0, 0), "thigh_r": (-95, 0, 0), "calf_l": (120, 0, 0), "calf_r": (120, 0, 0), "foot_l": (-30, 0, 0), "foot_r": (-30, 0, 0),
                "spine_01": (-15, 0, 0), "spine_02": (-10, 0, 0)}),
    ("twist", {"spine_01": (0, 15, 0), "spine_02": (0, 15, 0), "spine_03": (0, 10, 0), "neck_01": (0, 20, 15), "head": (10, 10, 0)}),
]


def pose(arm, spec):
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
    for n, (a, b, c) in spec.items():
        # rotations in world axes (X = forward/back bend, Y = sideways, Z = twist), converted to the bone's own frame
        pb = arm.pose.bones[n]
        rest = pb.bone.matrix_local.to_3x3()
        wrot = Euler((math.radians(a), math.radians(b), math.radians(c))).to_matrix()
        pb.rotation_euler = (rest.inverted() @ wrot @ rest).to_euler("XYZ")
    bpy.context.view_layer.update()


def preview(mid, arm, h):
    scn = bpy.context.scene
    scn.render.engine = "BLENDER_EEVEE"
    scn.view_settings.view_transform = "AgX"
    scn.render.resolution_x, scn.render.resolution_y = 600, 900
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.3, 0.31, 0.33, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    scn.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    scn.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scn.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.sensor_fit = "VERTICAL"
    cam.data.ortho_scale = h * 1.25
    cam.data.clip_end = h * 20
    scn.camera = cam
    tiles = []
    for k, (tag, spec) in enumerate(POSES):
        pose(arm, spec)
        for view, yaw in (("f", -30), ("s", 90)):
            a = math.radians(yaw)
            cam.location = Vector((math.sin(a), -math.cos(a), 0)) * h * 3 + Vector((0, 0, h * 0.5))
            cam.rotation_euler = (math.radians(90), 0, a)
            f = os.path.join(ROOT, "screenshots", "heroes", "_rig_%s_%d%s.png" % (mid, k, view))
            scn.render.filepath = f
            bpy.ops.render.render(write_still=True)
            tiles.append(f)
    pose(arm, {})
    return tiles


def rig(mid):
    J = JOINTS[mid]
    out = os.path.join(ROOT, "ue_export", "heroes", mid)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(out, "clean.blend"))
    ob = bpy.data.objects[mid]
    V = np.array([v.co[:] for v in ob.data.vertices])
    h = float(V[:, 2].max())
    B = fit(V, J)
    arm = build_armature(B)
    counts = weights(ob, arm, B)
    ob.parent = arm
    mod = next((m for m in ob.modifiers if m.type == "ARMATURE"), None) or ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    # fix_straps(ob, arm): superseded by the below-the-elbow rule in weights(); it stripped whole jackets with their sleeves
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "rigged.blend"))
    # export in centimetres with nothing scaled: FBX_SCALE_ALL from metres put a 100x scale on the root bone and left the bone
    # translations in metres, which the retargeter read as-is (the pelvis flew 3 m up). Scene unit 0.01, everything x100, applied.
    bpy.context.scene.unit_settings.scale_length = 0.01
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = arm
    arm.scale = (100, 100, 100)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()
    top = max((ob.matrix_world @ v.co).z for v in ob.data.vertices)
    print("export check: mesh top %.1f cm, pelvis head z %.1f, mesh scale %s, arm scale %s" % (top, arm.data.bones["pelvis"].head_local.z, tuple(ob.scale), tuple(arm.scale)), flush=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, "SK_%s.fbx" % mid), use_selection=True, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                             object_types={"ARMATURE", "MESH"}, mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False, bake_anim=False,
                             path_mode="COPY", embed_textures=False, axis_forward="-Z", axis_up="Y")
    preview(mid, arm, h * 100)
    print("JSON" + json.dumps({mid: dict(joints={n: [round(c, 3) for c in B[n][0]] for n in ("pelvis", "head", "upperarm_l", "lowerarm_l", "hand_l", "thigh_l", "calf_l", "foot_l")},
                                         main_verts=counts)}), flush=True)


for mid in sys.argv[sys.argv.index("--") + 1:]:
    rig(mid)

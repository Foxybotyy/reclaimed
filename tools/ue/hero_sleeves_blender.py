"""Clean sleeve weights for a rigged hero (after hero_rig_blender.py): the line-of-sight weighting mixed the upper arm and the
forearm along jacket sleeves (stylized_human: forearm-weighted folds 10 cm above the elbow), which tore black flaps out of
the sleeve at the elbow in game. Every sleeve vertex (vertices that mostly follow a hand are left alone) is re-weighted by where
it projects onto the arm: clavicle -> upper arm over the first 22% of the upper arm, upper arm -> forearm over +-5 cm round
the elbow, forearm -> hand over the last 3 cm to the wrist. Only vertices that sit closer to an arm than to the spine are
touched. Saves rigged.blend and re-exports SK_<id>.fbx with the rig script's settings.
usage: blender -b --factory-startup -P tools/ue/hero_sleeves_blender.py -- <id>"""
import os
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import intersect_point_line

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
mid = sys.argv[sys.argv.index("--") + 1]
out = os.path.join(ROOT, "ue_export", "heroes", mid)
bpy.ops.wm.open_mainfile(filepath=os.path.join(out, "rigged.blend"))
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
ob = [o for o in bpy.data.objects if o.type == "MESH"][0]
me = ob.data
B = {b.name: (arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local) for b in arm.data.bones}

# the biggest connected piece is the body and clothes; the hands are separate pieces and keep their weights
bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
seen, biggest = set(), []
for v in bm.verts:
    if v.index in seen:
        continue
    st, g = [v], []
    seen.add(v.index)
    while st:
        x = st.pop()
        g.append(x.index)
        for e in x.link_edges:
            w = e.other_vert(x)
            if w.index not in seen:
                seen.add(w.index)
                st.append(w)
    if len(g) > len(biggest):
        biggest = g
bm.free()
# every piece: the jacket is not the biggest one on every hero; hand pieces are left alone by their dominant bone below
main = set(range(len(me.vertices)))
names_all = {g.index: g.name for g in ob.vertex_groups}


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


changed = 0
for s in "lr":
    sh, el, wr = B["upperarm_" + s][0], B["lowerarm_" + s][0], B["hand_" + s][0]
    spine = (B["spine_01"][0], B["neck_01"][0])
    names = ["clavicle_" + s, "upperarm_" + s, "lowerarm_" + s, "hand_" + s]
    groups = {n: ob.vertex_groups[n] for n in names}
    lu, ll = (el - sh).length, (wr - el).length
    for i in main:
        v = me.vertices[i]
        p = ob.matrix_world @ v.co
        if (p.x > 0) != (s == "l") or p.z < wr.z - 0.04:
            continue
        if v.groups and names_all[max(v.groups, key=lambda g: g.weight).group].startswith("hand_"):
            continue
        # distance to this arm (shoulder -> elbow -> wrist) against distance to the spine
        q1, t1 = intersect_point_line(p, sh, el)
        q2, t2 = intersect_point_line(p, el, wr)
        d1 = (p - q1).length if 0 <= t1 <= 1 else min((p - sh).length, (p - el).length)
        d2 = (p - q2).length if 0 <= t2 <= 1 else min((p - el).length, (p - wr).length)
        qs, ts = intersect_point_line(p, spine[0], spine[1])
        ds = (p - qs).length
        if min(d1, d2) > ds * 0.8 or t1 < 0.12:
            continue
        # arm coordinate: metres along the arm from the shoulder
        a = t1 * lu if d1 <= d2 else lu + max(0.0, t2) * ll
        w_cl = 1.0 - smooth(a / (0.22 * lu))
        w_lo = smooth((a - (lu - 0.05)) / 0.10)
        w_ha = smooth((a - (lu + ll - 0.03)) / 0.03)
        w = {names[0]: w_cl * (1 - w_lo), names[1]: (1 - w_cl) * (1 - w_lo), names[2]: w_lo * (1 - w_ha), names[3]: w_ha}
        for g in list(v.groups):
            ob.vertex_groups[g.group].remove([i])
        for n, x in w.items():
            if x > 0.001:
                groups[n].add([i], x, "REPLACE")
        changed += 1
print("SLEEVES", mid, "vertices re-weighted", changed, flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "rigged.blend"))
# export in centimetres exactly as hero_rig_blender.py does (scene unit 0.01, armature x100 applied); without it the
# skeleton came in at a hundredth of the size and the hero vanished in game
bpy.context.scene.unit_settings.scale_length = 0.01
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
ob.select_set(True)
bpy.context.view_layer.objects.active = arm
arm.scale = (100, 100, 100)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bpy.context.view_layer.update()
bpy.ops.export_scene.fbx(filepath=os.path.join(out, "SK_%s.fbx" % mid), use_selection=True, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                         object_types={"ARMATURE", "MESH"}, mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False, bake_anim=False,
                         path_mode="COPY", embed_textures=False, axis_forward="-Z", axis_up="Y")
print("SLEEVES exported", flush=True)

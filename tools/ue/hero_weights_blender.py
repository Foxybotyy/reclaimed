"""Debug view of a rigged hero's skinning: colours every vertex by its strongest bone (arms red / orange, hands yellow, spine blue,
clavicles cyan, head white, legs green) and renders rest + arms-raised, front and three-quarter.
Writes screenshots/heroes/_w_<id>.png. usage: blender -b --factory-startup -P tools/ue/hero_weights_blender.py -- <id> [<id> ...]"""
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
COL = {"upperarm": (0.9, 0.1, 0.1), "lowerarm": (1.0, 0.55, 0.0), "hand": (1.0, 0.95, 0.1), "clavicle": (0.1, 0.9, 0.9), "spine": (0.15, 0.3, 1.0),
       "pelvis": (0.5, 0.2, 0.9), "neck": (0.8, 0.8, 0.8), "head": (1, 1, 1), "thigh": (0.1, 0.7, 0.2), "calf": (0.4, 0.9, 0.3), "foot": (0.6, 0.4, 0.2), "ball": (0.6, 0.4, 0.2)}


def run(mid):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "ue_export", "heroes", mid, "rigged.blend"))
    ob = bpy.data.objects[mid]
    arm = bpy.data.objects["Armature"]
    names = {g.index: g.name for g in ob.vertex_groups}
    me = ob.data
    ca = me.color_attributes.new("bone", "BYTE_COLOR", "POINT")
    for v in me.vertices:
        g = max(v.groups, key=lambda x: x.weight, default=None)
        n = names[g.group] if g else "none"
        c = COL.get(n.split("_")[0], (0, 0, 0))
        ca.data[v.index].color = (*c, 1)
    m = bpy.data.materials.new("w")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "bone"
    e = nt.nodes.new("ShaderNodeEmission")
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(a.outputs[0], e.inputs[0])
    nt.links.new(e.outputs[0], o.inputs[0])
    me.materials.clear()
    me.materials.append(m)
    scn = bpy.context.scene
    scn.render.engine = "BLENDER_EEVEE"
    scn.view_settings.view_transform = "Standard"
    scn.render.resolution_x, scn.render.resolution_y = 600, 800
    w = bpy.data.worlds.new("w")
    scn.world = w
    h = max(v.co.z for v in me.vertices)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scn.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.sensor_fit = "VERTICAL"
    cam.data.ortho_scale = h * 1.15
    cam.data.clip_end = h * 20
    scn.camera = cam
    shots = []
    for k, (spec, yaw) in enumerate((({}, 0), ({}, -40), ({"upperarm_l": (0, -70, 0), "upperarm_r": (0, 70, 0)}, 0), ({"upperarm_l": (0, -70, 0), "upperarm_r": (0, 70, 0)}, -40))):
        for pb in arm.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0, 0, 0)
        for n, (x, y, z) in spec.items():
            pb = arm.pose.bones[n]
            rest = pb.bone.matrix_local.to_3x3()
            pb.rotation_euler = (rest.inverted() @ Euler((math.radians(x), math.radians(y), math.radians(z))).to_matrix() @ rest).to_euler("XYZ")
        bpy.context.view_layer.update()
        an = math.radians(yaw)
        cam.location = Vector((math.sin(an), -math.cos(an), 0)) * h * 3 + Vector((0, 0, h * 0.5))
        cam.rotation_euler = (math.radians(90), 0, an)
        f = os.path.join(ROOT, "screenshots", "heroes", "_w_%s_%d.png" % (mid, k))
        scn.render.filepath = f
        bpy.ops.render.render(write_still=True)
        shots.append(f)
    # bone positions, for comparing with the mesh
    print("BONES", mid, {b.name: [round(c, 1) for c in b.head_local] for b in arm.data.bones if b.name.endswith("_l") and b.name.split("_")[0] in ("clavicle", "upperarm", "lowerarm", "hand")}, flush=True)


for mid in sys.argv[sys.argv.index("--") + 1:]:
    run(mid)

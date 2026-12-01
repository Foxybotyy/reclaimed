"""Measuring sheets for rigging the heroes: orthographic front and side renders of ue_export/heroes/<id>/<id>.glb with a 5 cm grid
(labelled every 10 cm) so joint positions can be read off. Front view: x right = the character's left (+X), up = Z. Side view: looking
from the character's left, right = toward its back (+Y). Writes screenshots/heroes/grid_<id>_front.png / _side.png (2000 px tall).
usage: blender -b --factory-startup -P tools/ue/hero_grid_blender.py -- <id> [<id> ...]"""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
OUT = os.path.join(ROOT, "screenshots", "heroes")


def grid(scn, h, view):
    """thin emissive lines in a plane just in front of the body (not shaded, always visible)"""
    m = bpy.data.materials.new("grid" + view)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (0.1, 0.9, 1.0, 1)
    e.inputs["Strength"].default_value = 1.0
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    m2 = bpy.data.materials.new("grid10" + view)
    m2.use_nodes = True
    nt2 = m2.node_tree
    nt2.nodes.clear()
    e2 = nt2.nodes.new("ShaderNodeEmission")
    e2.inputs["Color"].default_value = (1.0, 0.85, 0.1, 1)
    o2 = nt2.nodes.new("ShaderNodeOutputMaterial")
    nt2.links.new(e2.outputs[0], o2.inputs[0])
    objs = []
    span = 1.2
    k = 0
    for i in range(-int(span / 0.05), int(span / 0.05) + 1):
        for horiz in (True, False):
            v = i * 0.05
            if horiz and not (0 <= v <= h + 0.1):
                continue
            ten = abs(i) % 2 == 0
            t = 0.0012 if not ten else 0.0022
            if horiz:
                size, loc = (span * 2, t, t), (0, 0, v)
            else:
                size, loc = (t, t, h + 0.1), (v, 0, (h + 0.1) / 2)
            bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
            c = bpy.context.active_object
            c.scale = size
            c.data.materials.append(m2 if ten else m)
            objs.append(c)
            k += 1
    # the grid sits in its own plane, rotated for the view, pushed 1.5 m toward the camera
    parent = bpy.data.objects.new("grid" + view, None)
    scn.collection.objects.link(parent)
    for c in objs:
        c.parent = parent
    if view == "front":
        parent.location = (0, -1.5, 0)
    else:
        parent.rotation_euler = (0, 0, math.radians(90))
        parent.location = (1.5, 0, 0)
    return parent


def run(mid):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "ue_export", "heroes", mid, mid + ".glb"))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    h = max((o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices)
    scn = bpy.context.scene
    scn.render.engine = "BLENDER_EEVEE"
    scn.view_settings.view_transform = "Standard"
    scn.render.resolution_x, scn.render.resolution_y = 1400, 2000
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.25, 0.27, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.6
    scn.world = w
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scn.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.sensor_fit = "VERTICAL"
    cam.data.ortho_scale = h + 0.1
    cam.data.clip_end = 20
    scn.camera = cam
    for view in ("front", "side"):
        if view == "front":
            cam.location = (0, -5, (h + 0.1) / 2 - 0.05)
            cam.rotation_euler = (math.radians(90), 0, 0)
        else:
            cam.location = (5, 0, (h + 0.1) / 2 - 0.05)
            cam.rotation_euler = (math.radians(90), 0, math.radians(90))
        scn.render.filepath = os.path.join(OUT, "grid_%s_%s.png" % (mid, view))
        bpy.ops.render.render(write_still=True)
    print("HEIGHT %.4f" % h, flush=True)


for mid in sys.argv[sys.argv.index("--") + 1:]:
    run(mid)

"""Finds inside-out surfaces on the heroes: renders front / back / both sides with every back-facing pixel painted red, for the original
Tripo export and the cleaned mesh, and prints the red share of the body per view. Red you can see = a face that Unreal (one-sided)
would not draw. Writes screenshots/heroes/_bf_<id>_<src|clean>_<view>.png.
usage: blender -b --factory-startup -P tools/ue/hero_backface_blender.py -- <src|clean> <id> [<id> ...]"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
OUT = os.path.join(ROOT, "screenshots", "heroes")
args = sys.argv[sys.argv.index("--") + 1:]
WHICH, IDS = args[0], args[1:]


def run(mid):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path = os.path.join(ROOT, "raw-assets", "heroes", mid + "_source.glb") if WHICH == "src" else os.path.join(ROOT, "ue_export", "heroes", mid, mid + ".glb")
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    m = bpy.data.materials.new("bf")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.75, 0.75, 0.75, 1)
    mix.inputs["B"].default_value = (1, 0, 0, 1)
    em = nt.nodes.new("ShaderNodeEmission")
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(geo.outputs["Backfacing"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], outn.inputs["Surface"])
    for o in meshes:
        o.data.materials.clear()
        o.data.materials.append(m)
    pts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    h, c = hi.z - lo.z, (lo + hi) / 2
    scn = bpy.context.scene
    scn.render.engine = "BLENDER_EEVEE"
    scn.view_settings.view_transform = "Standard"
    scn.render.resolution_x, scn.render.resolution_y = 600, 900
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    scn.world = w
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scn.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.sensor_fit = "VERTICAL"
    cam.data.ortho_scale = h * 1.05
    scn.camera = cam
    res = {}
    for tag, yaw in (("front", 0), ("left", 90), ("back", 180), ("right", 270)):
        a = math.radians(yaw)
        cam.location = Vector((c.x, c.y, c.z)) + Vector((math.sin(a), -math.cos(a), 0)) * h * 3
        cam.rotation_euler = (math.radians(90), 0, a)
        f = os.path.join(OUT, "_bf_%s_%s_%s.png" % (mid, WHICH, tag))
        scn.render.filepath = f
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(f)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)
        body = px[:, :3].sum(1) > 0.1
        red = (px[:, 0] > 0.6) & (px[:, 1] < 0.25) & body
        res[tag] = round(100.0 * red.sum() / max(1, body.sum()), 3)
        bpy.data.images.remove(img)
    print("JSON" + json.dumps({mid: res}), flush=True)


for mid in IDS:
    run(mid)

"""Studio renders of the heroes for checking the clean-up: the original Tripo export and the cleaned ue_export/heroes/<id>/<id>.glb under the
same three lights, full body front / three-quarter / back and close-ups of the face and torso. Writes screenshots/heroes/<id>_<which>.png
(<which> = src or clean). usage: blender -b --factory-startup -P tools/ue/hero_preview_blender.py -- <src|clean> <id> [<id> ...]"""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
OUT = os.path.join(ROOT, "screenshots", "heroes")
os.makedirs(OUT, exist_ok=True)
args = sys.argv[sys.argv.index("--") + 1:]
WHICH, IDS = args[0], args[1:]


def light(name, kind, energy, rot, size, color=(1, 1, 1)):
    l = bpy.data.lights.new(name, kind)
    l.energy = energy
    l.color = color
    if kind == "AREA":
        l.size = size
    o = bpy.data.objects.new(name, l)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = rot
    return o


def render(mid):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path = os.path.join(ROOT, "raw-assets", "heroes", mid + "_source.glb") if WHICH == "src" else os.path.join(ROOT, "ue_export", "heroes", mid, mid + ".glb")
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    pts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    h = hi.z - lo.z
    c = (lo + hi) / 2
    scn = bpy.context.scene
    scn.render.engine = "CYCLES"
    try:
        p = bpy.context.preferences.addons["cycles"].preferences
        p.compute_device_type = "OPTIX"
        p.get_devices()
        for d in p.devices:
            d.use = d.type != "CPU"
        scn.cycles.device = "GPU"
    except Exception:  # noqa: BLE001
        pass
    scn.cycles.samples = 48
    scn.cycles.use_denoising = True
    scn.view_settings.view_transform = "AgX"
    scn.render.resolution_x, scn.render.resolution_y = 900, 1200
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.055, 0.06, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    scn.world = w
    # key, fill, rim on a rig that turns with the camera, so the back view is lit like the front
    rig = bpy.data.objects.new("rig", None)
    scn.collection.objects.link(rig)
    rig.location = (c.x, c.y, 0)
    for nm, e, off, size, colr in (("key", 120, (-1.1, -1.6, 0.6), 0.9, (1.0, 0.97, 0.93)), ("fill", 45, (1.4, -1.2, 0.1), 1.2, (0.85, 0.9, 1.0)),
                                  ("rim", 150, (0.5, 1.6, 0.8), 0.5, (1.0, 0.9, 0.78))):
        l = light(nm, "AREA", e * h * h, (0, 0, 0), h * size, colr)
        l.parent = rig
        l.location = Vector(off) * h + Vector((0, 0, c.z))
        tr = l.constraints.new("TRACK_TO")
        tr.target = rig
        tr.track_axis, tr.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    tgt = bpy.data.objects.new("tgt", None)
    scn.collection.objects.link(tgt)
    tgt.parent = rig
    tgt.location = (0, 0, c.z)
    for l in [o for o in scn.objects if o.type == "LIGHT"]:
        l.constraints[0].target = tgt
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scn.collection.objects.link(cam)
    cam.data.lens = 85
    cam.data.sensor_fit = "VERTICAL"
    scn.camera = cam
    shots = [("front", 0, c.z, h * 1.1), ("3q", -35, c.z, h * 1.1), ("back", 180, c.z, h * 1.1),
             ("face", -20, hi.z - h * 0.09, h * 0.22), ("torso", -15, lo.z + h * 0.62, h * 0.42)]
    for tag, yaw, z, frame in shots:
        a = math.radians(yaw)
        d = Vector((math.sin(a), -math.cos(a), 0))
        dist = frame / (2 * math.tan(cam.data.angle_y / 2))
        cam.location = Vector((c.x, c.y, z)) + d * dist
        cam.rotation_euler = (math.radians(90), 0, a)
        rig.rotation_euler = (0, 0, a)
        scn.render.filepath = os.path.join(OUT, "_%s_%s_%s.png" % (mid, WHICH, tag))
        bpy.ops.render.render(write_still=True)


for mid in IDS:
    render(mid)

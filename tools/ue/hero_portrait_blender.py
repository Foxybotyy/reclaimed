"""Portrait cards for the Survivors screen: head-and-shoulders renders of each cleaned hero (ue_export/heroes/<id>/<id>.glb), three-quarter
view, warm key and cool rim light, transparent background. Writes ue_export/heroes/<id>/portrait.png (512 x 640).
usage: blender -b --factory-startup -P tools/ue/hero_portrait_blender.py -- <id> [<id> ...]"""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
# per hero: (height of the eyes as a fraction of the height, frame height in metres)
FRAME = {"black_fighter": (0.835, 0.62), "anime_girl": (0.88, 0.56), "man_fighter": (0.905, 0.62), "blond_fighter": (0.885, 0.58),
         "hero6": (0.845, 0.60), "desert_survivalist": (0.885, 0.60)}


def area(name, energy, loc, target, size, color):
    l = bpy.data.lights.new(name, "AREA")
    l.energy = energy
    l.size = size
    l.color = color
    o = bpy.data.objects.new(name, l)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o


def run(mid):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "ue_export", "heroes", mid, mid + ".glb"))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    h = max((o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices)
    eye_f, frame = FRAME[mid]
    eye = Vector((0, 0, h * eye_f))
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
    scn.cycles.samples = 96
    scn.cycles.use_denoising = True
    scn.view_settings.view_transform = "AgX"
    scn.view_settings.look = "AgX - Medium High Contrast"
    scn.render.film_transparent = True
    scn.render.resolution_x, scn.render.resolution_y = 512, 640
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.33, 0.32, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    scn.world = w
    tgt = eye - Vector((0, 0, frame * 0.22))
    area("key", 90, eye + Vector((-0.9, -1.3, 0.5)), tgt, 0.9, (1.0, 0.82, 0.62))
    area("fill", 18, eye + Vector((1.2, -1.0, -0.1)), tgt, 1.2, (0.7, 0.8, 1.0))
    area("rim", 110, eye + Vector((0.7, 1.1, 0.4)), tgt, 0.5, (0.55, 0.75, 1.0))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scn.collection.objects.link(cam)
    cam.data.lens = 85
    cam.data.sensor_fit = "VERTICAL"
    scn.camera = cam
    a = math.radians(-24)
    dist = frame / (2 * math.tan(cam.data.angle_y / 2))
    cam.location = tgt + Vector((math.sin(a), -math.cos(a), 0)) * dist + Vector((0, 0, 0.02))
    cam.rotation_euler = (math.radians(90), 0, a)
    scn.render.filepath = os.path.join(ROOT, "ue_export", "heroes", mid, "portrait.png")
    bpy.ops.render.render(write_still=True)
    print("portrait", mid, flush=True)


for mid in sys.argv[sys.argv.index("--") + 1:]:
    run(mid)

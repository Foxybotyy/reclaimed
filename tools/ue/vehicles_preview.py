"""Renders a quick workbench preview of each vehicle GLB (blender --background --python vehicles_preview.py -- dir)."""
import math, os, sys
import bpy
D = sys.argv[sys.argv.index("--") + 1]
for f in sorted(os.listdir(D)):
    if not f.endswith(".glb"):
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(D, f))
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    size = max(max(o.dimensions) for o in objs)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.collection.objects.link(cam)
    cam.location = (size * 0.9, -size * 0.95, size * 0.45)
    d = -cam.location.normalized() if hasattr(cam.location, "normalized") else None
    direction = (-cam.location).normalized() if False else None
    import mathutils
    v = mathutils.Vector((0, 0, 1.2)) - cam.location
    cam.rotation_euler = v.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.show_cavity = True
    sc.render.resolution_x, sc.render.resolution_y = 640, 400
    for m in bpy.data.materials:
        n = m.name
        m.diffuse_color = (0.55, 0.62, 0.7, 1) if "carpaint" in n else (0.1, 0.12, 0.14, 1) if "M076" in n else (0.06, 0.06, 0.06, 1) if "M077" in n else (0.7, 0.7, 0.7, 1) if "M078" in n else (0.02, 0.02, 0.02, 1) if "M079" in n else (0.25, 0.15, 0.1, 1)
    sc.render.filepath = os.path.join(D, "preview_" + f[:-4] + ".png")
    bpy.ops.render.render(write_still=True)

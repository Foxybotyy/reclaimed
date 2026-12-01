"""Bakes body_mask.png for zombie_filter.py: white below the chin, black on the head, so black-patch filling never touches a mouth.
usage: blender -b --factory-startup -P tools/ue/zombie_mask_blender.py -- <id>:<chin fraction> ..."""
import os
import sys

import bpy

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
for arg in sys.argv[sys.argv.index("--") + 1:]:
    mid, chin = arg.split(":")
    out = os.path.join(ROOT, "ue_export", "zombies", mid)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(out, "low.blend"))
    ob = bpy.data.objects["low"]
    H = max(v.co.z for v in ob.data.vertices)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    mat = ob.data.materials[0]
    N, L = mat.node_tree.nodes, mat.node_tree.links
    N.clear()
    o = N.new("ShaderNodeOutputMaterial")
    em = N.new("ShaderNodeEmission")
    geo = N.new("ShaderNodeNewGeometry")
    sep = N.new("ShaderNodeSeparateXYZ")
    cmp_ = N.new("ShaderNodeMath")
    cmp_.operation = "LESS_THAN"
    cmp_.inputs[1].default_value = float(chin) * H
    L.new(geo.outputs["Position"], sep.inputs[0])
    L.new(sep.outputs[2], cmp_.inputs[0])
    L.new(cmp_.outputs[0], em.inputs[0])
    L.new(em.outputs[0], o.inputs[0])
    img = bpy.data.images.new("mask", 1024, 1024, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    t = N.new("ShaderNodeTexImage")
    t.image = img
    N.active = t
    scn = bpy.context.scene
    scn.render.engine = "CYCLES"
    scn.cycles.samples = 1
    scn.render.bake.use_selected_to_active = False
    scn.render.bake.margin = 8
    bpy.ops.object.bake(type="EMIT")
    img.filepath_raw = os.path.join(out, "body_mask.png")
    img.file_format = "PNG"
    img.save()
    print("mask", mid, flush=True)

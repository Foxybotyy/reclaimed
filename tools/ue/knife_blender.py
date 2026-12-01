"""Builds a worn combat knife (clip-point blade, crossguard, wrapped grip, pommel) for the heroine and exports it to
ue_export/weapons/knife.glb. Origin at the grip centre, blade along +X, edge down (-Z), so it sits in hand_r like the
pistol grip. Three materials: blade steel, dark guard / pommel metal, grip wrap.
usage: blender -b -P tools/ue/knife_blender.py"""
import math
import os

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "ue_export", "weapons", "knife.glb"))

bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, color, metal, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    return m


steel = material("M_KnifeBlade", (0.62, 0.62, 0.6), 1.0, 0.32)
dark = material("M_KnifeMetal", (0.08, 0.08, 0.085), 0.9, 0.45)
wrap = material("M_KnifeGrip", (0.05, 0.045, 0.04), 0.0, 0.85)


def obj(name, mesh, mat):
    o = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat)
    return o


# blade: a flat profile (spine straight, clip point, belly curving up to the tip), extruded and bevelled to an edge
L, H, T = 0.17, 0.032, 0.005
prof = [(0.0, H * 0.5), (L * 0.62, H * 0.5), (L * 0.82, H * 0.32), (L, H * 0.05)]
for i in range(8, -1, -1):  # belly: from the tip back down to the edge
    t = i / 8
    prof.append((L * (0.35 + 0.65 * t), -H * 0.5 * math.sin((1 - t) * math.pi * 0.5) ** 0.6 + H * 0.05 * t))
prof.append((0.0, -H * 0.5))
bm = bmesh.new()
top = [bm.verts.new((x, T * 0.5, y)) for x, y in prof]
bot = [bm.verts.new((x, -T * 0.5, y)) for x, y in prof]
bm.faces.new(top)
bm.faces.new(list(reversed(bot)))
n = len(prof)
for i in range(n):
    j = (i + 1) % n
    bm.faces.new((top[i], top[j], bot[j], bot[i]))
# grind the edge: pull the cutting side (below the spine line) in to a thin bevel
for v in bm.verts:
    if v.co.z < H * 0.15 and v.co.x > 0.01:
        v.co.y *= 0.18
me = bpy.data.meshes.new("blade")
bm.to_mesh(me)
bm.free()
blade = obj("Blade", me, steel)
blade.location.x = 0.055

bpy.ops.mesh.primitive_cube_add(size=1)
guard = bpy.context.active_object
guard.scale = (0.012, 0.022, 0.055)
guard.location.x = 0.05
guard.data.materials.append(dark)

bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.0135, depth=0.1)
grip = bpy.context.active_object
grip.rotation_euler.y = math.pi / 2
grip.scale = (1.0, 0.8, 1.0)
grip.data.materials.append(wrap)
for k in range(5):  # wrap ridges
    bpy.ops.mesh.primitive_torus_add(major_radius=0.0136, minor_radius=0.0018, major_segments=16, minor_segments=6)
    r = bpy.context.active_object
    r.rotation_euler.y = math.pi / 2
    r.location.x = -0.04 + k * 0.02
    r.scale = (1.0, 0.8, 1.0)
    r.data.materials.append(wrap)

bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.016)
pommel = bpy.context.active_object
pommel.location.x = -0.055
pommel.scale = (0.7, 0.9, 0.9)
pommel.data.materials.append(dark)

for o in bpy.context.scene.objects:
    o.select_set(True)
bpy.context.view_layer.objects.active = blade
bpy.ops.object.join()
knife = bpy.context.active_object
knife.name = "SM_Knife"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.object.shade_smooth()
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_apply=True)
print("knife written", OUT)

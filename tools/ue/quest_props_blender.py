"""Story props and the muzzle flash, exported to ue_export/quest/*.glb: army signal amplifier, battery pack, cable drum, antenna mast,
flash (three crossed quads along +X). Origin at the base, centred. usage: blender -b -P tools/ue/quest_props_blender.py"""
import math
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "..", "ue_export", "quest"))
os.makedirs(OUT, exist_ok=True)


def material(name, color, metal=0.0, rough=0.7):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
OLIVE = material("M_QuestOlive", (0.09, 0.11, 0.05), 0.2, 0.65)
DARK = material("M_QuestDark", (0.02, 0.02, 0.022), 0.6, 0.5)
STEEL = material("M_QuestSteel", (0.32, 0.32, 0.3), 0.9, 0.45)
RUST = material("M_QuestRust", (0.17, 0.07, 0.03), 0.5, 0.85)
AMBER = material("M_QuestAmber", (0.8, 0.38, 0.05), 0.0, 0.4)
WOOD = material("M_QuestWood", (0.2, 0.12, 0.06), 0.0, 0.9)
COPPER = material("M_QuestCopper", (0.45, 0.2, 0.08), 0.9, 0.4)


def start():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)


def assign(o, mat):
    o.data.materials.append(mat)


def box(loc, size, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    assign(o, mat)
    return o


def cyl(loc, radius, depth, mat, rot=(0, 0, 0), verts=20):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    assign(o, mat)
    return o


def export(name):
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = bpy.context.selected_objects[0]
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.context.object.name = name
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True, export_apply=True, export_yup=True)


# the amplifier: an army field case with a dial, switches and two sockets
start()
box((0, 0, 0.16), (0.46, 0.3, 0.32), OLIVE)
box((0, 0, 0.33), (0.48, 0.32, 0.03), DARK)
box((0, -0.156, 0.2), (0.36, 0.012, 0.18), DARK)
cyl((-0.09, -0.165, 0.21), 0.05, 0.015, STEEL, (math.pi / 2, 0, 0))
for x in (0.04, 0.09, 0.14):
    cyl((x, -0.165, 0.24), 0.012, 0.02, AMBER, (math.pi / 2, 0, 0), 10)
    cyl((x, -0.165, 0.17), 0.009, 0.03, STEEL, (math.pi / 2, 0, 0), 8)
box((0, 0, 0.375), (0.2, 0.025, 0.02), STEEL)
for x in (-0.1, 0.1):
    box((x, 0, 0.355), (0.02, 0.025, 0.04), STEEL)
cyl((0.17, 0.05, 0.42), 0.006, 0.18, STEEL, (0, 0, 0), 8)
export("q_amp")

# the battery pack: two heavy cells strapped to a pallet base, with cables
start()
box((0, 0, 0.04), (0.62, 0.42, 0.08), WOOD)
for x in (-0.15, 0.15):
    box((x, 0, 0.21), (0.26, 0.36, 0.26), DARK)
    box((x, 0, 0.35), (0.27, 0.37, 0.025), RUST)
    for dy in (-0.11, 0.11):
        cyl((x, dy, 0.385), 0.018, 0.04, COPPER, (0, 0, 0), 10)
box((0, 0, 0.21), (0.6, 0.03, 0.27), STEEL)
box((0, 0, 0.42), (0.3, 0.02, 0.02), COPPER)
export("q_battery")

# the cable: a wooden drum with black cable wound on it
start()
for z in (0.03, 0.45):
    cyl((0, 0, z), 0.32, 0.04, WOOD)
cyl((0, 0, 0.24), 0.23, 0.38, DARK, verts=28)
for k in range(6):
    z = 0.08 + k * 0.066
    bpy.ops.mesh.primitive_torus_add(major_radius=0.235, minor_radius=0.024, location=(0, 0, z), major_segments=28, minor_segments=8)
    assign(bpy.context.object, DARK)
export("q_cable")

# the mast: a tripod, a tall pole and cross dipoles, bolted to the roof
start()
for a in (0.5, 2.6, 4.7):
    box((0.45 * math.cos(a), 0.45 * math.sin(a), 0.5), (0.05, 0.05, 1.15), RUST, (-math.sin(a) * 0.62, math.cos(a) * 0.62, 0))
cyl((0, 0, 2.4), 0.04, 4.8, STEEL)
for z, w in ((3.3, 1.4), (3.8, 1.1), (4.3, 0.8), (4.7, 0.5)):
    cyl((0, 0, z), 0.012, w, STEEL, (0, math.pi / 2, 0), 8)
box((0, 0, 1.0), (0.26, 0.16, 0.34), OLIVE)
export("q_mast")

# the flash: crossed petals along +X, 1 unit long; UVs run 0-1 along it
start()
verts, faces, uvs = [], [], []
for k in range(3):
    a = k * math.pi / 3
    c, s = math.cos(a) * 0.5, math.sin(a) * 0.5
    i = len(verts)
    verts += [(0, -c, -s), (1, -c, -s), (1, c, s), (0, c, s)]
    faces.append((i, i + 1, i + 2, i + 3))
mesh = bpy.data.meshes.new("q_flash")
mesh.from_pydata(verts, [], faces)
layer = mesh.uv_layers.new()
for poly in mesh.polygons:
    for j, li in enumerate(poly.loop_indices):
        layer.data[li].uv = [(0, 0), (1, 0), (1, 1), (0, 1)][j]
ob = bpy.data.objects.new("q_flash", mesh)
bpy.context.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
mesh.materials.append(material("M_QuestFlash", (1, 0.7, 0.3)))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "q_flash.glb"), export_format="GLB", use_selection=True, export_apply=True, export_yup=True)
print("quest props ok", OUT)

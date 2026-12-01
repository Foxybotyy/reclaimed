"""Builds the abandoned van, box truck and city bus (plus burnt-out wrecks) for the Unreal build.

usage: blender --background --factory-startup --python tools/ue/vehicles_blender.py -- <out_dir>
Blender space: X = length (front at +X), Y = width, Z = up, origin at the ground under the centre,
matching the Godot templates they replace. Material slot names are the level's material ids so the
Unreal importer assigns the existing material instances:
  M075_carpaint body paint (tinted per instance) | M076_plain glass | M077_plain rubber / trim
  M078_plain chrome / lamps | M079_unlit dark interior | VEH_burnt scorched metal (wrecks)
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.getcwd()
os.makedirs(OUT, exist_ok=True)

PAINT, GLASS, TRIM, CHROME, DARK, BURNT = "M075_carpaint", "M076_plain", "M077_plain", "M078_plain", "M079_unlit", "VEH_burnt"


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def assign(obj, name):
    obj.data.materials.clear()
    obj.data.materials.append(mat(name))


def apply_mods(obj):
    bpy.context.view_layer.objects.active = obj
    for m in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def bevel(obj, width, segments=3, limit=math.radians(35)):
    m = obj.modifiers.new("bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = limit
    m.harden_normals = True
    obj.data.shade_smooth() if hasattr(obj.data, "shade_smooth") else None
    apply_mods(obj)


def profile_body(name, pts, width, material=PAINT):
    """Extrudes a side profile (x, z points, counter-clockwise) across the width."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, -width / 2, z)) for x, z in pts]
    face = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
        v.co.y += width
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    assign(obj, material)
    return obj


def box(name, size, loc, material, bev=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    assign(o, material)
    if bev:
        bevel(o, bev, 2)
    return o


def cyl(name, r, depth, loc, material, verts=32, rot=(math.pi / 2, 0, 0), bev=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.transform_apply(rotation=True)
    assign(o, material)
    if bev:
        bevel(o, bev, 3)
    return o


def cut(target, cutter):
    m = target.modifiers.new("cut", "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.object = cutter
    m.solver = "EXACT"
    apply_mods(target)
    bpy.data.objects.remove(cutter, do_unlink=True)


def wheel(x, y, r, w, flat=False, burnt=False):
    side = 1 if y > 0 else -1
    parts = []
    if not burnt:
        t = cyl("tyre", r, w, (x, y, r), TRIM, 40, bev=0.045)
        # sidewall bulge for a flat tyre
        if flat:
            for v in t.data.vertices:
                if v.co.z < r * 0.45:
                    v.co.z = max(v.co.z, r * 0.12)
                    v.co.y += side * 0.03 * (1 - v.co.z / r)
        parts.append(t)
    rim_r = r * 0.62
    hub = cyl("rim", rim_r, w * 0.55, (x, y + side * w * 0.12, r), BURNT if burnt else CHROME, 28, bev=0.02)
    parts.append(hub)
    parts.append(cyl("hubcap", rim_r * 0.35, w * 0.62, (x, y + side * w * 0.12, r), DARK if not burnt else BURNT, 16))
    return parts


def windows(body, specs, burnt):
    """specs: (x0, x1, z0, z1, side) side 'L','R','F','B'. Glass panes slightly proud of the body; wrecks get dark holes."""
    objs = []
    for x0, x1, z0, z1, side, half_w in specs:
        if side in "LR":
            y = half_w if side == "L" else -half_w
            o = box("glass", (x1 - x0, 0.03, z1 - z0), ((x0 + x1) / 2, y, (z0 + z1) / 2), DARK if burnt else GLASS, 0.012)
        else:
            x = x0
            o = box("glass", (0.03, half_w * 2 - 0.16, z1 - z0), (x, 0, (z0 + z1) / 2), DARK if burnt else GLASS, 0.012)
        objs.append(o)
    return objs


def slope_glass(a, b, width, burnt, inset=0.12):
    """A windscreen lying on the sloped cab front between profile points a=(x,z) (bottom) and b (top)."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dz)
    ang = math.atan2(dx, dz)  # rotation about Y that maps +Z onto the slope direction
    nx, nz = math.cos(ang), -math.sin(ang)  # outward normal of the sloped face
    cx, cz = (a[0] + b[0]) / 2 + nx * 0.015, (a[1] + b[1]) / 2 + nz * 0.015
    o = box("windscreen", (0.03, width, length - inset * 2), (0, 0, 0), DARK if burnt else GLASS, 0.012)
    # rotate about the pane's own centre, then move it onto the slope (works whether or not the
    # primitive's location was baked into its vertices)
    centre = sum((o.matrix_world @ v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
    ca, sa = math.cos(ang), math.sin(ang)
    for v in o.data.vertices:
        w = o.matrix_world @ v.co - centre
        r = Vector((w.x * ca + w.z * sa, w.y, -w.x * sa + w.z * ca))
        v.co = o.matrix_world.inverted() @ (r + Vector((cx, 0, cz)))
    return o


def lights(front_x, rear_x, z, half_w, burnt):
    objs = []
    for s in (-1, 1):
        objs.append(box("headlamp", (0.06, 0.26, 0.16), (front_x, s * (half_w - 0.22), z), BURNT if burnt else CHROME, 0.02))
        objs.append(box("taillamp", (0.05, 0.16, 0.26), (rear_x, s * (half_w - 0.14), z + 0.05), DARK if burnt else TRIM, 0.015))
    return objs


def mirrors(x, z, half_w, burnt):
    objs = []
    for s in (-1, 1):
        objs.append(box("mirror_arm", (0.04, 0.16, 0.03), (x, s * (half_w + 0.06), z), TRIM))
        objs.append(box("mirror", (0.05, 0.12, 0.2), (x, s * (half_w + 0.15), z + 0.05), BURNT if burnt else TRIM, 0.02))
    return objs


def bumper(x, half_w, z, burnt):
    return box("bumper", (0.18, half_w * 2 + 0.04, 0.22), (x, 0, z), BURNT if burnt else TRIM, 0.04)


# ---------------------------------------------------------------------------------------------- vehicles
def van(burnt):
    L, W, H = 5.1, 2.0, 2.1
    hw = W / 2
    ride = 0.32
    pts = [(-L / 2, ride), (L / 2, ride), (L / 2, 0.95), (L / 2 - 0.35, 1.15), (L / 2 - 1.15, 1.95),
           (L / 2 - 1.45, H), (-L / 2 + 0.05, H), (-L / 2, H - 0.08)]
    body = profile_body("body", pts, W, BURNT if burnt else PAINT)
    bevel(body, 0.07, 3)
    wr = 0.36
    axles = (L / 2 - 0.9, -L / 2 + 0.95)
    for ax in axles:
        c = cyl("arch", wr + 0.08, W + 0.4, (ax, 0, wr), PAINT, 40)
        cut(body, c)
    objs = [body]
    objs += windows(body, [(L / 2 - 1.42, L / 2 - 0.55, 1.2, 1.85, "L", hw + 0.01), (L / 2 - 1.42, L / 2 - 0.55, 1.2, 1.85, "R", hw + 0.01),
                           (-L / 2 + 0.25, L / 2 - 1.75, 1.35, 1.85, "L", hw + 0.01)], burnt)
    # windscreen on the sloped front
    objs.append(slope_glass((L / 2 - 0.35, 1.15), (L / 2 - 1.15, 1.95), W - 0.2, burnt))
    objs.append(box("rear_glass", (0.03, W - 0.5, 0.45), (-L / 2 - 0.005, 0, 1.6), DARK if burnt else GLASS, 0.012))
    objs += lights(L / 2 + 0.01, -L / 2 - 0.01, 0.85, hw, burnt)
    objs += mirrors(L / 2 - 1.35, 1.45, hw, burnt)
    objs += [bumper(L / 2 + 0.05, hw, 0.45, burnt), bumper(-L / 2 - 0.05, hw, 0.45, burnt)]
    objs.append(box("grille", (0.03, W - 0.6, 0.22), (L / 2 + 0.01, 0, 0.72), DARK if burnt else TRIM, 0.01))
    objs.append(box("sill", (L - 1.9, 0.04, 0.12), (0, hw + 0.01, ride + 0.1), TRIM))
    objs.append(box("sill", (L - 1.9, 0.04, 0.12), (0, -hw - 0.01, ride + 0.1), TRIM))
    objs.append(box("slide_rail", (1.8, 0.04, 0.04), (-0.3, hw + 0.015, 1.25), DARK))
    objs.append(box("roof_rack", (2.4, W - 0.3, 0.05), (-0.6, 0, H + 0.08), BURNT if burnt else TRIM, 0.02))
    for rx in (-1.6, -0.6, 0.4):
        objs.append(box("rack_leg", (0.05, W - 0.3, 0.08), (rx, 0, H + 0.03), TRIM))
    objs.append(box("interior", (L - 0.6, W - 0.2, H - 0.7), (0, 0, (H + ride) / 2 + 0.1), DARK))
    for i, ax in enumerate(axles):
        for s in (-1, 1):
            objs += wheel(ax, s * (hw - 0.12), wr, 0.24, flat=(i == 1 and s == 1), burnt=burnt)
    return objs


def truck(burnt):
    L, W = 7.9, 2.4
    hw = W / 2
    ride = 0.45
    cab_len = 2.0
    fx = 3.37
    cab_pts = [(fx - cab_len, ride), (fx, ride), (fx, 1.25), (fx - 0.12, 1.5), (fx - 0.35, 2.55), (fx - cab_len, 2.6)]
    cab = profile_body("cab", cab_pts, W - 0.1, BURNT if burnt else PAINT)
    bevel(cab, 0.08, 3)
    bx0, bx1 = -4.55, fx - cab_len - 0.12
    cargo = box("cargo", (bx1 - bx0, W, 2.7), ((bx0 + bx1) / 2, 0, 0.8 + 1.35), BURNT if burnt else TRIM, 0.05)
    objs = [cab, cargo]
    # vertical ribs and rails on the box
    for i in range(9):
        x = bx0 + 0.15 + i * (bx1 - bx0 - 0.3) / 8
        for s in (-1, 1):
            objs.append(box("rib", (0.06, 0.05, 2.7), (x, s * (hw + 0.02), 2.15), BURNT if burnt else CHROME))
    for z in (0.85, 3.45):
        for s in (-1, 1):
            objs.append(box("rail", (bx1 - bx0, 0.06, 0.08), ((bx0 + bx1) / 2, s * (hw + 0.03), z), BURNT if burnt else CHROME))
    objs.append(box("rear_door_seam", (0.03, 0.03, 2.5), (bx0 - 0.01, 0, 2.15), DARK))
    objs.append(box("chassis", (L - 0.4, 0.9, 0.25), (-0.4, 0, 0.62), DARK))
    objs += windows(cab, [(fx - 1.75, fx - 0.55, 1.6, 2.35, "L", hw - 0.04), (fx - 1.75, fx - 0.55, 1.6, 2.35, "R", hw - 0.04)], burnt)
    objs.append(slope_glass((fx - 0.12, 1.5), (fx - 0.35, 2.55), W - 0.35, burnt))
    objs += lights(fx + 0.01, bx0 - 0.02, 0.95, hw - 0.05, burnt)
    objs += mirrors(fx - 0.45, 2.0, hw - 0.05, burnt)
    objs.append(bumper(fx + 0.06, hw - 0.05, 0.6, burnt))
    objs.append(box("grille", (0.03, W - 0.7, 0.45), (fx + 0.01, 0, 1.0), DARK if burnt else TRIM, 0.01))
    objs.append(box("interior", (cab_len - 0.4, W - 0.4, 1.4), (fx - cab_len / 2, 0, 1.75), DARK))
    wr = 0.5
    for i, ax in enumerate((fx - 0.75, -2.3, -3.4)):
        for s in (-1, 1):
            objs += wheel(ax, s * (hw - 0.18), wr, 0.32, flat=(i == 2 and s == -1), burnt=burnt)
    for ax in (fx - 0.75,):
        c = cyl("arch", wr + 0.1, W + 0.4, (ax, 0, wr), PAINT, 40)
        cut(cab, c)
    return objs


def bus(burnt):
    L, W, H = 11.4, 2.55, 3.25
    hw = W / 2
    ride = 0.35
    pts = [(-L / 2, ride), (L / 2, ride), (L / 2, H - 0.25), (L / 2 - 0.25, H), (-L / 2 + 0.2, H), (-L / 2, H - 0.2)]
    body = profile_body("body", pts, W, BURNT if burnt else PAINT)
    bevel(body, 0.12, 4)
    wr = 0.5
    axles = (L / 2 - 2.6, -L / 2 + 2.9)
    for ax in axles:
        cut(body, cyl("arch", wr + 0.1, W + 0.4, (ax, 0, wr), PAINT, 40))
    objs = [body]
    # continuous window band: individual panes with pillars between them
    n = 8
    x0, x1 = -L / 2 + 0.5, L / 2 - 1.6
    specs = []
    for i in range(n):
        a = x0 + i * (x1 - x0) / n + 0.06
        b = x0 + (i + 1) * (x1 - x0) / n - 0.06
        specs.append((a, b, 1.75, 2.85, "L", hw + 0.01))
        specs.append((a, b, 1.75, 2.85, "R", hw + 0.01))
    objs += windows(body, specs, burnt)
    objs.append(box("door_glass", (1.1, 0.03, 2.2), (L / 2 - 1.0, -hw - 0.01, 1.55), DARK if burnt else GLASS, 0.012))
    objs.append(box("windscreen", (0.03, W - 0.25, 1.35), (L / 2 + 0.01, 0, 2.2), DARK if burnt else GLASS, 0.012))
    objs.append(box("rear_glass", (0.03, W - 0.6, 0.8), (-L / 2 - 0.01, 0, 2.4), DARK if burnt else GLASS, 0.012))
    objs.append(box("dest_sign", (0.04, W - 0.8, 0.25), (L / 2 + 0.02, 0, H - 0.18), DARK))
    objs.append(box("stripe", (L - 0.3, W + 0.03, 0.18), (0, 0, 1.45), BURNT if burnt else TRIM))
    objs.append(box("skirt", (L - 0.6, W + 0.02, 0.2), (0, 0, ride + 0.12), DARK))
    objs.append(box("roof_unit", (2.4, 1.5, 0.28), (-1.5, 0, H + 0.12), BURNT if burnt else CHROME, 0.05))
    objs += lights(L / 2 + 0.01, -L / 2 - 0.01, 0.75, hw, burnt)
    objs += mirrors(L / 2 + 0.15, 2.4, hw, burnt)
    objs += [bumper(L / 2 + 0.06, hw, 0.5, burnt), bumper(-L / 2 - 0.06, hw, 0.5, burnt)]
    objs.append(box("interior", (L - 0.6, W - 0.2, H - 1.1), (0, 0, (H + 1.0) / 2), DARK))
    for i, ax in enumerate(axles):
        for s in (-1, 1):
            objs += wheel(ax, s * (hw - 0.2), wr, 0.3, flat=(i == 0 and s == 1), burnt=burnt)
    return objs


# ---------------------------------------------------------------------------------------------- finishing
def finish(objs, name, burnt):
    rng = random.Random(hash(name) & 0xFFFF)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0005)
    # UVs in metres so the tiled rust / paint textures keep a real-world scale
    bpy.ops.uv.cube_project(cube_size=1.0, scale_to_bounds=False, correct_aspect=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    me = o.data
    if burnt:
        # dents and a sagging roof, then the whole wreck settles onto its rims
        for v in me.vertices:
            c = v.co
            n = math.sin(c.x * 3.1 + rng.random()) * math.sin(c.y * 4.7) * math.sin(c.z * 2.3)
            c.y += n * 0.035
            c.z -= max(0.0, c.z - 1.4) * 0.04 * (1.0 + math.sin(c.x * 1.3))
        tilt = rng.uniform(-0.03, 0.03)
        for v in me.vertices:
            v.co.z += v.co.x * tilt - 0.12
    # vertex colour: white for the paint (tinted per instance in Unreal); soot / grime gradient near the ground
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    for poly in me.polygons:
        for li in poly.loop_indices:
            z = me.vertices[me.loops[li].vertex_index].co.z
            if burnt:
                k = 0.35 + 0.5 * min(1.0, max(0.0, (z - 0.2) / 2.5)) * (0.7 + 0.3 * rng.random())
                col.data[li].color = (k, k * 0.95, k * 0.9, 1.0)
            else:
                k = 0.72 + 0.28 * min(1.0, max(0.0, (z - 0.25) / 0.9))
                col.data[li].color = (k, k, k * 0.97, 1.0)
    me.color_attributes.active_color = col
    for p in me.polygons:
        p.use_smooth = True
    return o


def export(o, path):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_vertex_color="ACTIVE",
                              export_all_vertex_colors=False, export_materials="EXPORT", export_yup=True, export_apply=True)


for kind, fn in (("van", van), ("truck", truck), ("bus", bus)):
    for burnt in (False, True):
        reset()
        name = kind + ("_burnt" if burnt else "")
        o = finish(fn(burnt), name, burnt)
        export(o, os.path.join(OUT, name + ".glb"))
        print("built", name, len(o.data.polygons), "faces", [round(d, 2) for d in o.dimensions])

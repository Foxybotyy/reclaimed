"""Abandoned vehicles for the city: sedan, hatchback, van, box truck and bus, each in a few paint colours plus a
burnt-out wreck, replacing the procedural boxes.

usage: blender -b -P tools/ue/cars_blender.py -- <project root> [kind ...]
writes game/assets/models/veh_<kind>.glb (+ the baker's copy in tools/citygen/public/assets/models) with one node
per variant (<kind>_<colour>, <kind>_burnt) and previews in ue_export/cars/.

How they are built (Blender space: X = length, front at +X; Y = width; Z = up; origin on the ground at the centre):
- the body is lofted from cross-sections (rounded, narrowing towards the roof) along the length: a lower body up
  to the belt line and a greenhouse on top; faces of the greenhouse inside the window outlines become glass and
  are inset into a rubber frame. Wheel arches are cut with booleans; the scanned Poly Haven tyre and rusted rim
  sit in them. Lamps, grille, bumpers, mirrors, handles, plates, wipers and a dark interior are added as parts.
- every part carries a part id; one shader paints the whole atlas: weathered paint (sun-faded tops, door seams,
  scratches), rust that starts at the sills, arches, edges and bubbles on the roof (the scanned rust_coarse_01 set),
  dirt splash low down, streaks under the windows, moss and leaf litter on flat tops, dirty glass. Rust, normal
  (dents, rust bubbles, seams), roughness / metal are baked once per kind; only the paint colour is re-baked per
  variant. Wrecks get their own geometry (no glass, rims only, sitting low) and a charred bake.
"""
import math
import os
import shutil
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:]
ROOT = ARGS[0]
ONLY = set(ARGS[1:])
OUT = os.path.join(ROOT, "game", "assets", "models")
PUB = os.path.join(ROOT, "tools", "citygen", "public", "assets", "models")
PREV = os.path.join(ROOT, "ue_export", "cars")
TEX = os.path.join(ROOT, "ue_export", "hires", "tex")
os.makedirs(PREV, exist_ok=True)
SIZE = 2048

# part ids (stored in the "part" colour attribute, red = id / 16)
PAINT, GLASS, PLASTIC, CHROME, HEAD, TAIL, INTERIOR, PLATE, GRILLE, UNDER, BOX = range(11)

COLOURS = {
    "sedan": {"red": (0.33, 0.035, 0.03), "white": (0.62, 0.61, 0.57), "blue": (0.05, 0.1, 0.24), "green": (0.07, 0.16, 0.1), "black": (0.025, 0.025, 0.027)},
    "hatch": {"silver": (0.4, 0.41, 0.41), "yellow": (0.55, 0.36, 0.04), "red": (0.38, 0.06, 0.04), "teal": (0.1, 0.25, 0.27), "beige": (0.42, 0.35, 0.24)},
    "van": {"white": (0.6, 0.6, 0.56), "red": (0.36, 0.05, 0.035), "blue": (0.08, 0.17, 0.32)},
    "truck": {"white": (0.62, 0.62, 0.58), "orange": (0.55, 0.22, 0.04)},
    "bus": {"teal": (0.08, 0.25, 0.3), "red": (0.38, 0.07, 0.05)},
}


# ------------------------------------------------------------------------------------------------- helpers
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    SCANS.clear()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    sc.cycles.samples = 16


def link(me, name):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def tag(ob, pid):
    """Apply modifiers and stamp the part id into the 'part' colour attribute."""
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    a = ob.data.color_attributes.get("part") or ob.data.color_attributes.new("part", "FLOAT_COLOR", "CORNER")
    for d in a.data:
        d.color = (pid / 16.0, 0, 0, 1)
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name="UVMap")
    ob.data.materials.clear()
    ob.data.materials.append(BODY_MAT())
    return ob


def box(name, size, loc, rot=(0, 0, 0), bev=0.0, segs=2, pid=PAINT):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(me, name)
    ob.location, ob.rotation_euler = loc, rot
    if bev:
        m = ob.modifiers.new("b", "BEVEL")
        m.width, m.segments, m.limit_method = bev, segs, "ANGLE"
    return tag(ob, pid)


def cyl(name, r, depth, loc, rot=(0, 0, 0), n=24, bev=0.0, pid=PAINT, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=depth)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(me, name)
    ob.location, ob.rotation_euler = loc, rot
    if bev:
        m = ob.modifiers.new("b", "BEVEL")
        m.width, m.segments, m.limit_method = bev, 2, "ANGLE"
    return tag(ob, pid)


def lerp(a, b, t):
    return a + (b - a) * t


def interp(table, x):
    """Piecewise-linear lookup in [(x, value), ...] sorted by x."""
    if x <= table[0][0]:
        return table[0][1]
    for (x0, v0), (x1, v1) in zip(table, table[1:]):
        if x <= x1:
            t = (x - x0) / (x1 - x0)
            t = t * t * (3 - 2 * t)
            return lerp(v0, v1, t)
    return table[-1][1]


def loft(name, xs, sec, m=40, exp=5.0):
    """Lofts superellipse cross-sections. sec(x) -> (z_bottom, z_top, half width at bottom, half width at top)."""
    bm = bmesh.new()
    rings = []
    for x in xs:
        zb, zt, hb, ht = sec(x)
        zc, b = (zb + zt) / 2, max(1e-3, (zt - zb) / 2)
        ring = []
        for k in range(m):
            th = 2 * math.pi * k / m
            c, s = math.cos(th), math.sin(th)
            yy = math.copysign(abs(c) ** (2 / exp), c)
            zz = math.copysign(abs(s) ** (2 / exp), s)
            z = zc + b * zz
            t = (z - zb) / max(1e-4, zt - zb)
            hw = lerp(hb, ht, max(0.0, min(1.0, t)))
            ring.append(bm.verts.new((x, hw * yy, z)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(m):
            bm.faces.new((r0[k], r0[(k + 1) % m], r1[(k + 1) % m], r1[k]))
    for r, flip in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(r if not flip else list(reversed(r)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(me, name)
    return tag(ob, PAINT)


def boolean_cut(ob, cutter):
    m = ob.modifiers.new("cut", "BOOLEAN")
    m.object, m.operation, m.solver = cutter, "DIFFERENCE", "EXACT"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter)


def windows(ob, fn, inset=0.022, depth=0.014, broken=None):
    """Turns greenhouse faces selected by fn(center, normal) into recessed glass in a rubber frame; faces for which
    broken(center) is true are removed (smashed panes)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    lay = bm.loops.layers.float_color.get("part")
    sel = [f for f in bm.faces if fn(f.calc_center_median(), f.normal)]
    if sel:
        res = bmesh.ops.inset_region(bm, faces=sel, thickness=inset, depth=-depth, use_even_offset=True)
        for f in res["faces"]:  # the new frame faces
            for lo in f.loops:
                lo[lay] = (PLASTIC / 16.0, 0, 0, 1)
        for f in sel:
            for lo in f.loops:
                lo[lay] = (GLASS / 16.0, 0, 0, 1)
        if broken:
            gone = [f for f in sel if broken(f.calc_center_median())]
            bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def join(obs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = name
    return ob


def BODY_MAT():
    return bpy.data.materials.get("body") or bpy.data.materials.new("body")


def settle(obs, dz=0.0, pitch=0.0):
    """Moves the body and its wheels together (wrecks sit low on their rims)."""
    for o in obs:
        o.matrix_world = Matrix.Rotation(pitch, 4, "Y") @ Matrix.Translation((0, 0, dz)) @ o.matrix_world


SCANS = {}


def scan(name, dia, loc, flip=False):
    """A copy of the scanned tyre / rim, scaled to the given diameter, axle along Y."""
    if name not in SCANS:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, name + ".glb"))
        src = [o for o in bpy.data.objects if o not in before and o.type == "MESH"][0]
        src.parent = None
        bpy.context.view_layer.objects.active = src
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        src.hide_render = True
        src.hide_set(True)
        SCANS[name] = src
    src = SCANS[name]
    ob = src.copy()
    ob.data = src.data.copy()
    bpy.context.scene.collection.objects.link(ob)
    ob.hide_render = False
    ob.hide_set(False)
    s = dia / max(src.dimensions.x, src.dimensions.z)
    ob.scale = (s, s, s)
    ob.rotation_euler = (0, 0, math.pi if flip else 0)  # outer face outwards on both sides (no negative scale)
    ob.location = loc
    return ob


def wheels(xs, track, r, burnt=False, sink=0.0):
    """Tyre + rim at each axle position; burnt wrecks keep only the rims, sunk to the ground."""
    out = []
    for x in xs:
        for side in (-1, 1):
            y = side * track
            if not burnt:
                out.append(scan("old_tyre", 2 * r, (x, y, r - sink)))
                out.append(scan("rusted_wheel_rim_01", 2 * r * 0.63, (x, y + side * 0.012, r - sink), flip=side < 0))
            else:
                out.append(scan("rusted_wheel_rim_01", 2 * r * 0.63, (x, y, r * 0.63)))
    return out


def arch_cutters(xs, track, r, half):
    cs = []
    for x in xs:
        c = bpy.data.objects.new("cut", bpy.data.meshes.new("cut"))
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=r + 0.05, radius2=r + 0.05, depth=half * 2 + 0.4)
        bm.to_mesh(c.data)
        bm.free()
        bpy.context.scene.collection.objects.link(c)
        c.location = (x, 0, r)
        c.rotation_euler = (math.pi / 2, 0, 0)
        cs.append(c)
    return cs


def cut_arches(body, xs, track, r, half):
    for c in arch_cutters(xs, track, r, half):
        boolean_cut(body, c)


def interior(x0, x1, half, zf, zr):
    """Dark cabin: floor tub, seats, dashboard, steering wheel (seen through smashed windows)."""
    parts = [box("floor", (x1 - x0, half * 1.8, 0.05), ((x0 + x1) / 2, 0, zf), pid=INTERIOR)]
    for xs in (x1 - 0.95, x1 - 1.85):
        if xs - 0.25 < x0:
            continue
        for y in (-half * 0.45, half * 0.45):
            parts.append(box("seat", (0.5, 0.5, 0.12), (xs, y, zf + 0.25), bev=0.04, pid=INTERIOR))
            parts.append(box("back", (0.12, 0.5, 0.62), (xs - 0.26, y, zf + 0.6), (0, -0.25, 0), bev=0.04, pid=INTERIOR))
    parts.append(box("dash", (0.35, half * 1.8, 0.22), (x1 - 0.25, 0, zr), bev=0.05, pid=INTERIOR))
    parts.append(cyl("wheel", 0.19, 0.03, (x1 - 0.52, half * 0.45, zr + 0.06), (0, math.radians(65), 0), n=20, pid=PLASTIC))
    return parts


# --------------------------------------------------------------------------------------------- vehicle kinds
def sedan(burnt, hatch=False):
    L0, L1 = -2.33, 2.33
    if hatch:
        L0, L1 = -1.95, 1.95
    half = 0.88 if not hatch else 0.84
    belt = interp([(L0, 0.92), (L0 + 0.5, 0.96), (0.9, 0.96), (L1 - 0.4, 0.86), (L1, 0.8)], 0)  # noqa: F841
    lower_top = [(L0, 0.84), (L0 + 0.25, 0.94), (L0 + 1.1, 0.98), (0.95, 0.97), (L1 - 0.5, 0.88), (L1, 0.74)]
    lower_bot = [(L0, 0.36), (L0 + 0.15, 0.3), (L1 - 0.15, 0.3), (L1, 0.36)]
    plan = [(L0, half - 0.07), (L0 + 0.35, half), (L1 - 0.45, half), (L1, half - 0.1)]
    xs = np.linspace(L0, L1, 64)
    low = loft("lower", xs, lambda x: (interp(lower_bot, x), interp(lower_top, x), interp(plan, x) - 0.02, interp(plan, x) - 0.06), exp=6.0)
    # greenhouse: windscreen from the cowl up to the roof, rear glass (sedan) or a steep hatch
    wf, rf = 0.95 if not hatch else 0.75, 0.35 if not hatch else 0.2
    if hatch:
        rear0, rear1 = L0 + 0.12, L0 + 0.35
        roof_rear = L0 + 0.32
    else:
        rear0, rear1 = L0 + 1.0, -0.75
        roof_rear = -0.75
    roof = 1.44 if not hatch else 1.47
    gx = np.linspace(rear0, wf, 56)

    def gsec(x):
        if x > rf:
            zt = lerp(roof, 0.99, (x - rf) / (wf - rf))
        elif x < roof_rear:
            zt = lerp(0.99 if not hatch else 0.98, roof, (x - rear0) / (roof_rear - rear0))
        else:
            zt = roof
        zt = max(zt, 1.0)
        return 0.93, zt, half - 0.1, half - 0.28
    cab = loft("cabin", gx, gsec, m=44, exp=7.0)
    side_lo, side_hi = 1.03, roof - 0.07
    bpil = -0.25 if not hatch else -0.35
    win_x0 = rear0 + (0.18 if hatch else 0.22)

    def glass(c, n):
        if abs(n.y) > 0.55 and side_lo < c.z < side_hi and win_x0 < c.x < rf - 0.05 and not (bpil - 0.07 < c.x < bpil + 0.07):
            return True
        if n.x > 0.35 and n.z > 0.2 and c.x > rf + 0.06 and abs(c.y) < half - 0.3 and c.z < roof - 0.04:
            return True
        if n.x < -0.35 and c.x < roof_rear - 0.05 and abs(c.y) < half - 0.32 and c.z > 1.02:
            return True
        return False
    windows(cab, glass, broken=(lambda c: (burnt or (c.y > 0 and c.x < bpil and c.x > win_x0 and not hatch))))
    if burnt:
        bm = bmesh.new()
        bm.from_mesh(cab.data)
        lay = bm.loops.layers.float_color.get("part")
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.loops[0][lay][0] * 16 - GLASS) < 0.5], context="FACES")
        bm.to_mesh(cab.data)
        bm.free()
    axles = (L0 + 0.85, L1 - 0.9) if not hatch else (L0 + 0.62, L1 - 0.68)
    r = 0.31
    cut_arches(low, axles, half, r, half)
    parts = [low, cab]
    parts += interior(rear0 + 0.1, wf - 0.05, half - 0.15, 0.36, 0.98)
    # lamps, grille, bumpers, mirrors, handles, plates, wipers, exhaust
    for s in (-1, 1):
        parts.append(box("head", (0.06, 0.32, 0.12), (L1 - 0.05, s * (half - 0.25), 0.72), (0, 0.15, 0), bev=0.02, pid=HEAD))
        parts.append(box("tail", (0.06, 0.3, 0.13), (L0 + 0.06, s * (half - 0.22), 0.8), bev=0.02, pid=TAIL))
        parts.append(box("mirror", (0.1, 0.15, 0.09), (wf - 0.12, s * (half - 0.04), 1.06), bev=0.025, pid=PLASTIC))
        parts.append(box("stalk", (0.05, 0.12, 0.03), (wf - 0.12, s * (half - 0.14), 1.0), pid=PLASTIC))
        for hx in ((0.0, -0.75) if not hatch else (-0.05,)):
            parts.append(box("handle", (0.14, 0.025, 0.03), (hx, s * (half - 0.02), 0.9), bev=0.008, pid=CHROME))
    parts.append(box("grille", (0.06, half * 0.9, 0.16), (L1 - 0.02, 0, 0.6), bev=0.015, pid=GRILLE))
    for x, z in ((L1 + 0.03, 0.42), (L0 - 0.03, 0.44)):
        parts.append(box("bumper", (0.16, half * 2 - 0.08, 0.2), (x, 0, z), bev=0.05, segs=3, pid=PLASTIC))
    parts.append(box("plateF", (0.02, 0.5, 0.12), (L1 + 0.115, 0, 0.42), pid=PLATE))
    parts.append(box("plateR", (0.02, 0.5, 0.12), (L0 - 0.115, 0, 0.62), pid=PLATE))
    for y in (-0.25, 0.25):
        parts.append(cyl("wiper", 0.008, 0.5, (wf - 0.08, y, 1.01), (0, math.radians(80), math.radians(-10 if y < 0 else 10)), n=6, pid=PLASTIC))
    parts.append(cyl("exhaust", 0.03, 0.2, (L0 - 0.05, -half * 0.55, 0.3), (0, math.pi / 2, 0), n=12, pid=UNDER))
    parts.append(box("under", (L1 - L0 - 0.3, half * 1.7, 0.08), (0, 0, 0.3), pid=UNDER))
    wh = wheels(axles, half - 0.11, r, burnt)
    ob = join(parts, "veh")
    if burnt:  # sitting on the rims, nose down a touch
        settle([ob], -0.18, math.radians(1.2))
        settle(wh, 0.0, math.radians(1.2))
    return ob, wh, axles


def van(burnt):
    L0, L1, half = -2.55, 2.55, 0.98
    roof = 2.08
    top = [(L0, 1.9), (L0 + 0.15, roof), (1.05, roof), (1.75, 1.32), (L1 - 0.3, 1.05), (L1, 0.85)]
    bot = [(L0, 0.36), (L0 + 0.15, 0.32), (L1 - 0.15, 0.32), (L1, 0.38)]
    plan = [(L0, half - 0.04), (L0 + 0.2, half), (L1 - 0.4, half), (L1, half - 0.12)]
    xs = np.linspace(L0, L1, 80)
    body = loft("body", xs, lambda x: (interp(bot, x), interp(top, x), interp(plan, x), interp(plan, x) - 0.07), m=48, exp=8.0)

    def glass(c, n):
        if abs(n.y) > 0.6 and 1.12 < c.z < 1.8 and 0.95 < c.x < 1.85:
            return True  # cab doors
        if n.x > 0.3 and 1.2 < c.z < 1.95 and c.x > 1.1 and abs(c.y) < half - 0.18:
            return True  # windscreen
        if n.x < -0.6 and 1.15 < c.z < 1.8 and abs(c.y) < half - 0.15 and abs(c.y) > 0.05:
            return True  # rear door windows
        return False
    windows(body, glass, broken=(lambda c: burnt or (c.x < 0 and c.y < 0)))
    axles = (L0 + 0.85, L1 - 0.85)
    r = 0.34
    cut_arches(body, axles, half, r, half)
    parts = [body] + interior(0.6, 1.9, half - 0.1, 0.45, 1.15)
    for s in (-1, 1):
        parts.append(box("head", (0.06, 0.3, 0.16), (L1 - 0.02, s * (half - 0.24), 0.8), bev=0.02, pid=HEAD))
        parts.append(box("tail", (0.06, 0.12, 0.35), (L0 - 0.01, s * (half - 0.1), 1.0), bev=0.02, pid=TAIL))
        parts.append(box("mirror", (0.08, 0.1, 0.24), (1.72, s * (half + 0.06), 1.5), bev=0.02, pid=PLASTIC))
        parts.append(box("arm", (0.04, 0.12, 0.03), (1.72, s * (half - 0.02), 1.42), pid=PLASTIC))
        parts.append(box("handle", (0.16, 0.025, 0.03), (1.15, s * (half - 0.0), 1.05), bev=0.008, pid=CHROME))
    parts.append(box("grille", (0.06, half * 1.0, 0.2), (L1 + 0.0, 0, 0.62), bev=0.015, pid=GRILLE))
    for x, z in ((L1 + 0.05, 0.42), (L0 - 0.04, 0.42)):
        parts.append(box("bumper", (0.16, half * 2, 0.22), (x, 0, z), bev=0.05, segs=3, pid=PLASTIC))
    parts.append(box("plateF", (0.02, 0.5, 0.12), (L1 + 0.14, 0, 0.42), pid=PLATE))
    parts.append(box("plateR", (0.02, 0.5, 0.12), (L0 - 0.13, 0, 0.6), pid=PLATE))
    # sliding door seam rail, roof rack
    for s in (-1, 1):
        parts.append(box("rail", (1.6, 0.03, 0.03), (-0.2, s * (half + 0.0), 1.62), pid=PLASTIC))
    for x in (-1.8, -0.9, 0.0, 0.8):
        parts.append(box("rack", (0.05, half * 1.9, 0.04), (x, 0, roof + 0.07), pid=CHROME))
    for s in (-1, 1):
        parts.append(box("rackside", (3.0, 0.04, 0.04), (-0.5, s * half * 0.93, roof + 0.1), pid=CHROME))
    parts.append(box("under", (L1 - L0 - 0.3, half * 1.8, 0.1), (0, 0, 0.32), pid=UNDER))
    wh = wheels(axles, half - 0.12, r, burnt)
    ob = join(parts, "veh")
    if burnt:
        settle([ob], -0.2)
    return ob, wh, axles


def truck(burnt):
    # cab-over box truck: cab at the front, ribbed cargo box behind
    half = 1.2
    cab_top = [(1.95, 1.0), (2.05, 2.55), (3.35, 2.55), (3.55, 2.3), (3.95, 1.0)]
    cab_bot = [(1.95, 0.55), (3.95, 0.55)]
    xs = np.linspace(1.95, 3.95, 40)
    cab = loft("cab", xs, lambda x: (interp(cab_bot, x), interp(cab_top, x), half - 0.05, half - 0.12), m=48, exp=8.0)

    def glass(c, n):
        if n.x > 0.5 and 1.65 < c.z < 2.35 and abs(c.y) < half - 0.2:
            return True
        if abs(n.y) > 0.6 and 1.6 < c.z < 2.3 and 2.6 < c.x < 3.45:
            return True
        return False
    windows(cab, glass, broken=(lambda c: burnt or c.y < -0.4))
    cargo = box("cargo", (5.4, half * 2.08, 2.6), (-0.95, 0, 1.95), bev=0.04, pid=BOX)
    ribs = []
    for x in np.arange(-3.55, 1.7, 0.45):
        for s in (-1, 1):
            ribs.append(box("rib", (0.05, 0.04, 2.5), (x, s * (half * 1.04 + 0.01), 1.95), pid=BOX))
    parts = [cab, cargo] + ribs + interior(2.2, 3.7, half - 0.1, 0.9, 1.7)
    parts.append(box("chassis", (7.6, 1.0, 0.25), (-0.2, 0, 0.62), pid=UNDER))
    parts.append(box("grille", (0.05, 1.2, 0.5), (3.97, 0, 1.15), bev=0.02, pid=GRILLE))
    parts.append(box("bumper", (0.2, half * 2, 0.3), (4.0, 0, 0.62), bev=0.04, pid=PLASTIC))
    for s in (-1, 1):
        parts.append(box("head", (0.05, 0.28, 0.18), (3.96, s * (half - 0.25), 0.95), bev=0.02, pid=HEAD))
        parts.append(box("tail", (0.05, 0.16, 0.2), (-3.68, s * (half - 0.15), 0.8), pid=TAIL))
        parts.append(box("mirror", (0.06, 0.08, 0.38), (3.6, s * (half + 0.25), 2.0), bev=0.02, pid=PLASTIC))
        for zz in (1.85, 2.15):
            parts.append(box("arm", (0.03, 0.3, 0.03), (3.6, s * (half + 0.1), zz), pid=CHROME))
        parts.append(box("tank", (0.8, 0.45, 0.45), (1.3, s * 0.85, 0.75), bev=0.06, pid=CHROME))
    parts.append(box("plateR", (0.02, 0.5, 0.12), (-3.7, 0, 0.62), pid=PLATE))
    axles = (-2.6, -1.5, 3.0)
    r = 0.48
    wh = wheels(axles, half - 0.2, r, burnt)
    ob = join(parts, "veh")
    if burnt:
        settle([ob], -0.25)
    return ob, wh, axles


def bus(burnt):
    L0, L1, half = -5.7, 5.7, 1.27
    top = [(L0, 3.0), (L0 + 0.12, 3.18), (L1 - 0.15, 3.18), (L1, 2.9)]
    bot = [(L0, 0.42), (L1, 0.42)]
    xs = np.linspace(L0, L1, 120)
    body = loft("body", xs, lambda x: (interp(bot, x), interp(top, x), half, half - 0.05), m=48, exp=10.0)
    doors = [(3.3, 4.4), (-0.9, 0.2)]

    def glass(c, n):
        if abs(n.y) > 0.7 and 1.55 < c.z < 2.75 and L0 + 0.4 < c.x < L1 - 0.5:
            if any(a - 0.05 < c.x < b + 0.05 for a, b in doors) and c.y > 0:
                return True
            k = (c.x - (L0 + 0.4)) % 1.25
            return 0.08 < k < 1.17
        if abs(n.y) > 0.7 and c.y > 0 and any(a < c.x < b for a, b in doors) and 0.65 < c.z < 1.5:
            return True
        if n.x > 0.6 and 1.2 < c.z < 2.8 and abs(c.y) < half - 0.1:
            return True
        if n.x < -0.6 and 1.9 < c.z < 2.8 and abs(c.y) < half - 0.25:
            return True
        return False
    windows(body, glass, broken=(lambda c: burnt or (c.y < 0 and math.sin(c.x * 3.1) > 0.55)))
    axles = (L0 + 2.2, L1 - 2.5)
    r = 0.5
    cut_arches(body, axles, half, r, half)
    parts = [body]
    parts.append(box("floor", (L1 - L0 - 0.3, half * 1.9, 0.05), (0, 0, 0.75), pid=INTERIOR))
    for x in np.arange(L0 + 0.8, L1 - 1.5, 0.85):
        for y in (-0.75, 0.75):
            parts.append(box("seat", (0.45, 0.9, 0.12), (x, y, 1.15), bev=0.03, pid=INTERIOR))
            parts.append(box("back", (0.1, 0.9, 0.55), (x - 0.22, y, 1.45), bev=0.03, pid=INTERIOR))
    for s in (-1, 1):
        parts.append(box("head", (0.05, 0.3, 0.16), (L1 + 0.01, s * (half - 0.3), 0.85), bev=0.02, pid=HEAD))
        parts.append(box("tail", (0.05, 0.16, 0.3), (L0 - 0.01, s * (half - 0.15), 1.0), bev=0.02, pid=TAIL))
        parts.append(box("mirror", (0.06, 0.08, 0.35), (L1 - 0.1, s * (half + 0.3), 2.3), bev=0.02, pid=PLASTIC))
        parts.append(box("arm", (0.03, 0.34, 0.03), (L1 - 0.1, s * (half + 0.13), 2.45), pid=CHROME))
    for x in (L1 + 0.04, L0 - 0.04):
        parts.append(box("bumper", (0.15, half * 2, 0.3), (x, 0, 0.5), bev=0.05, pid=PLASTIC))
    parts.append(box("sign", (0.03, 1.4, 0.28), (L1 + 0.0, 0, 2.95), pid=GRILLE))
    parts.append(box("under", (L1 - L0 - 0.4, half * 1.9, 0.1), (0, 0, 0.42), pid=UNDER))
    wh = wheels(axles, half - 0.2, r, burnt)
    ob = join(parts, "veh")
    if burnt:
        settle([ob], -0.28)
    return ob, wh, axles


BUILDERS = {"sedan": lambda b: sedan(b), "hatch": lambda b: sedan(b, hatch=True), "van": van, "truck": truck, "bus": bus}


# ------------------------------------------------------------------------------------------------ the shader
def weather_shader(mat, axles, wheel_r, burnt):
    """Emission graph: outputs are selected by switching what feeds the Emission node (colour / rough / metal);
    the Principled BSDF only exists for the normal bake. Returns (tree, sockets dict)."""
    mat.use_nodes = True
    nt = mat.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    tc = N.new("ShaderNodeTexCoord")
    geo = N.new("ShaderNodeNewGeometry")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    nrm = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Normal"], nrm.inputs[0])
    attr = N.new("ShaderNodeAttribute")
    attr.attribute_name = "part"
    pid = N.new("ShaderNodeSeparateColor")
    L.new(attr.outputs["Color"], pid.inputs[0])

    def M(op, a, b=None, clamp=False):
        n = N.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def C(f, a, b):
        n = N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        for sock, v in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, tuple):
                sock.default_value = (*v, 1.0)
            elif isinstance(v, (int, float)):
                sock.default_value = v
            else:
                L.new(v, sock)
        return n.outputs[2]

    def noise(scale, detail=6.0, rough=0.55, vec=None, dist=0.0):
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = dist
        L.new(vec if vec is not None else tc.outputs["Object"], n.inputs["Vector"])
        return n.outputs["Fac"]

    def ramp(x, lo, hi):
        return M("MULTIPLY", M("SUBTRACT", x, lo), 1.0 / (hi - lo), clamp=True)

    def is_part(k):
        v = M("MULTIPLY", pid.outputs[0], 16.0)
        return M("LESS_THAN", M("ABSOLUTE", M("SUBTRACT", v, float(k))), 0.5)

    def img(path, scale, noncolor=False):
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        if noncolor:
            t.image.colorspace_settings.name = "Non-Color"
        t.projection = "BOX"
        t.projection_blend = 0.3
        mp = N.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale, scale, scale)
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        L.new(mp.outputs[0], t.inputs["Vector"])
        return t.outputs["Color"]

    paint_in = N.new("ShaderNodeRGB")
    paint_in.name = "PAINT"
    up = ramp(nrm.outputs["Z"], 0.45, 0.95)
    z = sep.outputs["Z"]
    # ---- masks
    low = M("SUBTRACT", 1.0, ramp(z, 0.25, 0.75))
    arch = None
    for ax in axles:
        dx = M("SUBTRACT", sep.outputs["X"], ax)
        dz = M("SUBTRACT", z, wheel_r)
        d = M("SQRT", M("ADD", M("MULTIPLY", dx, dx), M("MULTIPLY", dz, dz)))
        a = M("SUBTRACT", 1.0, ramp(d, wheel_r + 0.04, wheel_r + 0.3))
        arch = a if arch is None else M("MAXIMUM", arch, a)
    edge = ramp(geo.outputs["Pointiness"], 0.52, 0.62)
    n1 = noise(3.5, 8, 0.6)
    n2 = noise(14.0, 4)
    base_r = 0.25 if not burnt else 0.9
    # rust starts at the sills, the arches and sharp edges; flat panels stay mostly painted
    rust_amt = M("ADD", M("ADD", M("MULTIPLY", low, 0.6), M("MULTIPLY", arch, 0.65)), M("ADD", M("MULTIPLY", edge, 0.4), M("MULTIPLY", up, 0.12)))
    rust_amt = M("ADD", rust_amt, base_r - 0.2)
    rust = ramp(M("SUBTRACT", M("MULTIPLY", rust_amt, 0.6), n1), -0.2, -0.12)
    rust = M("MAXIMUM", rust, M("MULTIPLY", ramp(n2, 0.71, 0.74), M("MULTIPLY", up, 0.7 if not burnt else 1.0)))  # roof blisters
    rust = M("MINIMUM", rust, 1.0)
    dirt = M("MULTIPLY", M("ADD", M("MULTIPLY", low, 1.2), M("MULTIPLY", arch, 0.8)), ramp(noise(9.0, 6, 0.6, None, 0.5), 0.35, 0.65))
    dirt = M("MINIMUM", dirt, 1.0)
    # streaks running down from the window line
    sv = N.new("ShaderNodeCombineXYZ")
    L.new(M("MULTIPLY", sep.outputs["X"], 28.0), sv.inputs[0])
    L.new(M("MULTIPLY", sep.outputs["Y"], 28.0), sv.inputs[1])
    L.new(M("MULTIPLY", z, 1.2), sv.inputs[2])
    streak = M("MULTIPLY", ramp(noise(1.0, 3, 0.5, sv.outputs[0]), 0.55, 0.75), M("SUBTRACT", 1.0, up))
    moss = M("MULTIPLY", up, ramp(noise(2.2, 8, 0.65, None, 0.8), 0.58, 0.7))
    # door seams: thin dark lines at fixed x on the sides
    seam = None
    for sx in (-0.75, 0.0, 0.95) if True else ():
        s = M("SUBTRACT", 1.0, ramp(M("ABSOLUTE", M("SUBTRACT", sep.outputs["X"], sx)), 0.004, 0.009))
        seam = s if seam is None else M("MAXIMUM", seam, s)
    seam = M("MULTIPLY", seam, ramp(M("ABSOLUTE", nrm.outputs["Y"]), 0.6, 0.8))
    scratch = M("MULTIPLY", ramp(noise(1.0, 2, 0.5, None), 0.7, 0.72), 1.0)
    # ---- colours
    rustc = img(os.path.join(TEX, "rust_coarse_01", "diff.jpg"), 0.9)
    paint = C(M("MULTIPLY", up, 0.35), paint_in.outputs[0], (0.6, 0.58, 0.55))  # sun-faded tops
    paint = C(M("MULTIPLY", noise(6.0, 6), 0.12), paint, (0.3, 0.3, 0.29))
    paint = C(M("MULTIPLY", scratch, 0.5), paint, (0.45, 0.44, 0.42))
    paint = C(M("MULTIPLY", seam, 0.8), paint, (0.02, 0.02, 0.02))
    col = C(rust, paint, rustc)
    # other parts
    col = C(is_part(GLASS), col, C(M("MULTIPLY", streak, 0.7), (0.025, 0.03, 0.03), (0.22, 0.2, 0.17)))
    col = C(is_part(PLASTIC), col, (0.03, 0.03, 0.03))
    col = C(is_part(CHROME), col, C(M("MULTIPLY", rust, 0.8), (0.55, 0.55, 0.53), rustc))
    col = C(is_part(HEAD), col, (0.62, 0.6, 0.55))
    col = C(is_part(TAIL), col, (0.35, 0.03, 0.02))
    col = C(is_part(INTERIOR), col, (0.03, 0.025, 0.02))
    col = C(is_part(PLATE), col, C(ramp(noise(40.0, 2), 0.55, 0.6), (0.7, 0.68, 0.6), (0.05, 0.05, 0.08)))
    col = C(is_part(GRILLE), col, (0.02, 0.02, 0.02))
    col = C(is_part(UNDER), col, C(0.6, (0.05, 0.04, 0.035), rustc))
    col = C(is_part(BOX), col, C(rust, C(0.25, paint_in.outputs[0], (0.7, 0.7, 0.68)), rustc))
    # everything gets dirt low down, streaks, moss on tops, contact shadow
    notglass = M("SUBTRACT", 1.0, is_part(GLASS))
    col = C(M("MULTIPLY", dirt, 0.85), col, (0.17, 0.13, 0.09))
    col = C(M("MULTIPLY", M("MULTIPLY", streak, 0.45), notglass), col, (0.08, 0.07, 0.06))
    col = C(M("MULTIPLY", M("MULTIPLY", moss, 0.85), notglass), col, (0.14, 0.2, 0.06))
    ao = N.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.5
    col = C(M("MULTIPLY", M("SUBTRACT", 1.0, ao.outputs["AO"]), 0.8), col, (0.0, 0.0, 0.0))
    # roughness / metal
    rough = M("ADD", 0.38, M("MULTIPLY", up, 0.25))
    rough = M("ADD", rough, M("MULTIPLY", M("MAXIMUM", rust, M("MAXIMUM", dirt, moss)), 0.5))
    glass_r = M("ADD", 0.08, M("MULTIPLY", streak, 0.6))
    rough = M("ADD", M("MULTIPLY", is_part(GLASS), M("SUBTRACT", glass_r, rough)), rough)
    rough = M("ADD", M("MULTIPLY", M("ADD", is_part(INTERIOR), is_part(PLASTIC)), 0.35), rough)
    rough = M("MINIMUM", M("MAXIMUM", rough, 0.05), 1.0)
    metal = M("MULTIPLY", M("ADD", is_part(CHROME), M("MULTIPLY", is_part(GLASS), 0.0)), M("SUBTRACT", 1.0, rust))
    # bump for the normal bake: dents, rust blisters, seams
    h = M("ADD", M("MULTIPLY", noise(1.6, 3), 0.6), M("MULTIPLY", M("MULTIPLY", rust, noise(60.0, 4)), 0.6))
    h = M("SUBTRACT", h, M("MULTIPLY", seam, 0.3))
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.004
    L.new(h, bump.inputs["Height"])
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    L.new(bump.outputs[0], bsdf.inputs["Normal"])
    em = N.new("ShaderNodeEmission")
    out = N.new("ShaderNodeOutputMaterial")
    L.new(em.outputs[0], out.inputs["Surface"])
    return nt, {"col": col, "rough": rough, "metal": metal, "em": em, "bsdf": bsdf, "out": out, "paint": paint_in}


def bake_map(ob, nt, s, what, name, colour_space="Non-Color"):
    img = bpy.data.images.new(name, SIZE, SIZE, alpha=False)
    img.colorspace_settings.name = colour_space
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img
    for n in nt.nodes:
        n.select = False
    tn.select = True
    nt.nodes.active = tn
    L = nt.links
    for l in list(s["out"].inputs["Surface"].links):
        L.remove(l)
    if what == "normal":
        L.new(s["bsdf"].outputs[0], s["out"].inputs["Surface"])
        bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=8)
    else:
        for l in list(s["em"].inputs[0].links):
            L.remove(l)
        L.new(s[what], s["em"].inputs[0])
        L.new(s["em"].outputs[0], s["out"].inputs["Surface"])
        bpy.ops.object.bake(type="EMIT", margin=8)
    nt.nodes.remove(tn)
    return img


def save(img, path):
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


def export_material(name, diff, mr, nor):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    for n in list(N):
        N.remove(n)
    bs = N.new("ShaderNodeBsdfPrincipled")
    out = N.new("ShaderNodeOutputMaterial")
    L.new(bs.outputs[0], out.inputs["Surface"])
    t = N.new("ShaderNodeTexImage")
    t.image = diff
    L.new(t.outputs["Color"], bs.inputs["Base Color"])
    a = N.new("ShaderNodeTexImage")
    a.image = mr
    sp = N.new("ShaderNodeSeparateColor")
    L.new(a.outputs["Color"], sp.inputs[0])
    L.new(sp.outputs[1], bs.inputs["Roughness"])
    L.new(sp.outputs[2], bs.inputs["Metallic"])
    n = N.new("ShaderNodeTexImage")
    n.image = nor
    nm = N.new("ShaderNodeNormalMap")
    L.new(n.outputs["Color"], nm.inputs["Color"])
    L.new(nm.outputs[0], bs.inputs["Normal"])
    return m


def build_kind(kind):
    reset()
    variants = []
    for burnt in (False, True):
        ob, wh, axles = BUILDERS[kind](burnt)
        r = {"sedan": 0.31, "hatch": 0.31, "van": 0.34, "truck": 0.48, "bus": 0.5}[kind]
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
        bake_mat = ob.data.materials[0]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=0.003, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        nt, s = weather_shader(bake_mat, axles, r, burnt)
        bpy.context.scene.cycles.samples = 24
        tag_name = f"{kind}_{'burnt' if burnt else 'x'}"
        nor = bake_map(ob, nt, s, "normal", f"{tag_name}_nor")
        rough = bake_map(ob, nt, s, "rough", f"{tag_name}_rough")
        metal = bake_map(ob, nt, s, "metal", f"{tag_name}_metal")
        # pack metallic-roughness (G = rough, B = metal) like the Poly Haven ARM sets
        rp = np.array(rough.pixels[:]).reshape(SIZE, SIZE, 4)
        mp = np.array(metal.pixels[:]).reshape(SIZE, SIZE, 4)
        mr = bpy.data.images.new(f"{tag_name}_mr", SIZE, SIZE, alpha=False)
        mr.colorspace_settings.name = "Non-Color"
        pk = np.ones((SIZE, SIZE, 4), np.float32)
        pk[..., 1] = rp[..., 0]
        pk[..., 2] = mp[..., 0]
        mr.pixels = pk.ravel()
        save(nor, os.path.join(PREV, f"{tag_name}_nor.png"))
        save(mr, os.path.join(PREV, f"{tag_name}_mr.png"))
        cols = COLOURS[kind] if not burnt else {"burnt": (0.035, 0.03, 0.028)}
        base = ob
        for i, (cname, rgb) in enumerate(cols.items()):
            s["paint"].outputs[0].default_value = (*rgb, 1.0)
            diff = bake_map(base, nt, s, "col", f"{kind}_{cname}_diff", "sRGB")
            save(diff, os.path.join(PREV, f"{kind}_{cname}_diff.png"))
            em = export_material(f"{kind}_{cname}", diff, mr, nor)
            v = base.copy()
            v.data = base.data.copy()
            bpy.context.scene.collection.objects.link(v)
            v.name = v.data.name = f"{kind}_{cname}"
            v.data.materials[0] = em
            ws = []
            for w in wh:
                c = w.copy()
                c.data = w.data.copy()
                bpy.context.scene.collection.objects.link(c)
                ws.append(c)
            bpy.ops.object.select_all(action="DESELECT")
            for o in [v] + ws:
                o.select_set(True)
            bpy.context.view_layer.objects.active = v
            bpy.ops.object.join()
            v.name = v.data.name = f"{kind}_{cname}"
            variants.append(v)
            bpy.ops.object.select_all(action="DESELECT")
            base.select_set(True)
            bpy.context.view_layer.objects.active = base
        bpy.data.objects.remove(base)
        for w in wh:
            bpy.data.objects.remove(w)
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o not in variants:
            bpy.data.objects.remove(o)
    # previews: a lineup of the colours and the wreck
    for i, v in enumerate(variants):
        v.location.y = i * 3.2 if kind not in ("truck", "bus") else i * 3.6
    preview(kind, variants)
    for v in variants:
        v.location.y = 0
    bpy.ops.object.select_all(action="DESELECT")
    for v in variants:
        v.select_set(True)
    path = os.path.join(OUT, f"veh_{kind}.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_image_format="JPEG",
                              export_jpeg_quality=90, export_attributes=False, export_vertex_color="NONE", export_yup=True)
    shutil.copy(path, os.path.join(PUB, f"veh_{kind}.glb"))
    print("built", kind, [v.name for v in variants])


def preview(kind, obs):
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 4.0
    sun.rotation_euler = (math.radians(48), 0, math.radians(30))
    sc.collection.objects.link(sun)
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.6, 0.68, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.7
    sc.world = w
    sc.camera = cam
    span = max(o.location.y for o in obs)
    target = Vector((0, span / 2, 0.8 if kind not in ("truck", "bus") else 1.4))
    dist = span * 0.75 + (6 if kind not in ("truck", "bus") else 12)
    cam.location = target + Vector((dist * 0.8, -dist * 0.35, dist * 0.32))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 40
    sc.render.resolution_x, sc.render.resolution_y = 1600, 700
    sc.cycles.samples = 48
    sc.render.filepath = os.path.join(PREV, f"{kind}_preview.png")
    bpy.ops.render.render(write_still=True)


for kind in ("sedan", "hatch", "van", "truck", "bus"):
    if ONLY and kind not in ONLY:
        continue
    build_kind(kind)
print("cars done")

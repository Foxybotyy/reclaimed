"""Builds the street bins the scans don't cover: a 240 L wheelie bin and a front-load dumpster.

usage: blender -b -P tools/ue/bins_blender.py -- <project root>
writes game/assets/models/wheelie_bin.glb and dumpster_hq.glb (textures embedded; copied to the baker's
tools/citygen/public/assets/models) and
preview renders in ue_export/bins/. Nodes:
  wheelie_bin.glb : wheelie_green, wheelie_grey (lid shut), wheelie_green_ajar, wheelie_grey_ajar
  dumpster_hq.glb : dumpster_closed, dumpster_open
The wheelie bin's sun-faded, scuffed, dirt-caked plastic is baked from a procedural shader into a 2K texture;
the dumpster body uses the scanned Poly Haven green_metal_rust set, its lids a baked grimy black plastic.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = sys.argv[sys.argv.index("--") + 1]
OUT = os.path.join(ROOT, "game", "assets", "models")
PREV = os.path.join(ROOT, "ue_export", "bins")
TEX = os.path.join(ROOT, "ue_export", "hires", "tex", "green_metal_rust")
os.makedirs(PREV, exist_ok=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    sc.cycles.samples = 16


def obj_from_bm(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def box(name, size, loc, rot=None, bevel=0.0, segs=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    ob = obj_from_bm(bm, name)
    ob.location = loc
    if rot:
        ob.rotation_euler = rot
    if bevel:
        m = ob.modifiers.new("bev", "BEVEL")
        m.width = bevel
        m.segments = segs
        m.limit_method = "ANGLE"
    return ob


def cyl(name, r, depth, loc, rot=(0, 0, 0), verts=24, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=depth)
    ob = obj_from_bm(bm, name)
    ob.location = loc
    ob.rotation_euler = rot
    if bevel:
        m = ob.modifiers.new("bev", "BEVEL")
        m.width = bevel
        m.segments = 2
        m.limit_method = "ANGLE"
    return ob


def tapered_shell(name, bot, top, h, wall, z0=0.0, front_slant=0.0):
    """Open-topped tapered tub: bottom (w, d), top (w, d), height h, wall thickness; front_slant pulls the
    bottom front edge back (dumpster)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        up = v.co.z > 0
        w, d = (top if up else bot)
        v.co.x = math.copysign(w / 2, v.co.x)
        v.co.y = math.copysign(d / 2, v.co.y)
        if not up and v.co.y > 0:
            v.co.y -= front_slant
        v.co.z = z0 + (h if up else 0.0)
    topf = [f for f in bm.faces if f.normal.z > 0.9 or all(v.co.z > z0 + h - 1e-4 for v in f.verts)]
    bmesh.ops.delete(bm, geom=topf, context="FACES")
    ob = obj_from_bm(bm, name)
    s = ob.modifiers.new("solid", "SOLIDIFY")
    s.thickness = wall
    s.offset = -1
    b = ob.modifiers.new("bev", "BEVEL")
    b.width = 0.025
    b.segments = 3
    b.limit_method = "ANGLE"
    return ob


def tag(ob, rgb):
    """Part colour into a colour attribute the bake shader reads (body / lid / rubber / metal...)."""
    me = ob.data
    for m in list(ob.modifiers):
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=m.name)
    attr = me.color_attributes.new("part", "FLOAT_COLOR", "POINT")
    for d in attr.data:
        d.color = (*rgb, 1.0)
    return ob


def join(obs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    return ob


def smart_uv(ob, margin=0.004):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


def cube_uv(ob, size):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=size, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def nodes_of(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return nt, nt.nodes, nt.links


def grime_shader(mat, body_rgb, plastic=True, wear=1.0):
    """Emission graph producing the weathered colour (out 0) and roughness (out 1) for baking."""
    nt, N, L = nodes_of(mat)
    attr = N.new("ShaderNodeAttribute")
    attr.attribute_name = "part"
    geo = N.new("ShaderNodeNewGeometry")
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    nrm = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Normal"], nrm.inputs[0])

    def noise(scale, detail=6, src=None, dist=0.0):
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Distortion"].default_value = dist
        L.new(src if src is not None else tc.outputs["Object"], n.inputs["Vector"])
        return n.outputs["Fac"]

    def math_node(op, a, b=None, clamp=True):
        m = N.new("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                L.new(v, m.inputs[i])
        return m.outputs[0]

    def mix(fac, a, b):
        m = N.new("ShaderNodeMix")
        m.data_type = "RGBA"
        for k, v in (("Factor", fac), ("A", a), ("B", b)):
            sock = m.inputs[k] if k == "Factor" else m.inputs[6 if k == "A" else 7]
            if isinstance(v, (tuple, list)):
                sock.default_value = (*v, 1.0) if len(v) == 3 else v
            elif isinstance(v, (int, float)):
                sock.default_value = v
            else:
                L.new(v, sock)
        return m.outputs[2]

    # part colours: red channel marks body (1) vs other parts, green/blue carry their own colour
    is_body = math_node("GREATER_THAN", None, 0.9)
    sp = N.new("ShaderNodeSeparateColor")
    L.new(attr.outputs["Color"], sp.inputs[0])
    L.new(sp.outputs[0], is_body.node.inputs[0])
    base = mix(is_body, attr.outputs["Color"], body_rgb)
    # mottling and sun bleaching on upward faces
    mott = noise(7.0, 8)
    base = mix(math_node("MULTIPLY", mott, 0.18 * wear), base, (0.3, 0.3, 0.28))
    up = math_node("MULTIPLY", math_node("SUBTRACT", nrm.outputs["Z"], 0.3), 1.4)
    bleach = (0.62, 0.64, 0.6) if plastic else (0.4, 0.4, 0.38)
    base = mix(math_node("MULTIPLY", math_node("MULTIPLY", up, is_body), 0.25 * wear), base, bleach)
    # vertical grime streaks running down from the rim
    sv = N.new("ShaderNodeCombineXYZ")
    L.new(math_node("MULTIPLY", sep.outputs["X"], 26.0, False), sv.inputs[0])
    L.new(math_node("MULTIPLY", sep.outputs["Y"], 26.0, False), sv.inputs[1])
    L.new(math_node("MULTIPLY", sep.outputs["Z"], 1.6, False), sv.inputs[2])
    streak = math_node("MULTIPLY", math_node("SUBTRACT", noise(1.0, 3, sv.outputs[0]), 0.48), 3.0)
    base = mix(math_node("MULTIPLY", streak, 0.55), base, (0.07, 0.06, 0.05))
    # caked dirt and splash at the bottom
    low = math_node("SUBTRACT", 1.0, math_node("MULTIPLY", sep.outputs["Z"], 3.2))
    dirtn = noise(14.0, 10, None, 0.4)
    dirt = math_node("MULTIPLY", math_node("ADD", low, math_node("MULTIPLY", math_node("SUBTRACT", dirtn, 0.5), 1.4)), 1.0)
    base = mix(math_node("MULTIPLY", dirt, 0.85), base, (0.16, 0.12, 0.08))
    # scuffs: thin bright scratches from a stretched voronoi edge
    sc = N.new("ShaderNodeCombineXYZ")
    L.new(math_node("MULTIPLY", sep.outputs["X"], 3.0, False), sc.inputs[0])
    L.new(math_node("MULTIPLY", sep.outputs["Y"], 3.0, False), sc.inputs[1])
    L.new(math_node("MULTIPLY", sep.outputs["Z"], 90.0, False), sc.inputs[2])
    scr = math_node("GREATER_THAN", noise(1.0, 2, sc.outputs[0]), 0.72)
    scr = math_node("MULTIPLY", scr, math_node("GREATER_THAN", noise(2.5, 2), 0.6))
    base = mix(math_node("MULTIPLY", math_node("MULTIPLY", scr, is_body), 0.35 * wear), base, (0.32, 0.33, 0.3))
    # baked contact shadow: insides of the tub and the gaps under the rim go dark
    ao = N.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.35
    base = mix(math_node("MULTIPLY", math_node("SUBTRACT", 1.0, ao.outputs["AO"]), 0.85), base, (0.01, 0.01, 0.01))
    rough = math_node("ADD", 0.5 if plastic else 0.62, math_node("MULTIPLY", math_node("ADD", dirt, math_node("MULTIPLY", streak, 0.5)), 0.4))
    em = N.new("ShaderNodeEmission")
    out = N.new("ShaderNodeOutputMaterial")
    L.new(em.outputs[0], out.inputs["Surface"])
    return nt, base, rough, em


def bake(ob, mat, size, out_name):
    """Bake the grime graph's colour and roughness into images, then rewire the material as plain PBR."""
    nt, base, rough, em = grime_shader(mat, *bake.args)
    bpy.context.scene.cycles.samples = 64
    imgs = {}
    for key, sock in (("diff", base), ("rough", rough)):
        img = bpy.data.images.new(f"{out_name}_{key}", size, size, alpha=False)
        img.colorspace_settings.name = "sRGB" if key == "diff" else "Non-Color"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img
        for n in nt.nodes:
            n.select = False
        tn.select = True
        nt.nodes.active = tn
        for l in list(em.inputs[0].links):
            nt.links.remove(l)
        nt.links.new(sock, em.inputs[0])
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.context.scene.render.bake.margin = 8
        bpy.ops.object.bake(type="EMIT")
        img.filepath_raw = os.path.join(PREV, f"{out_name}_{key}.png")
        img.file_format = "PNG"
        img.save()
        imgs[key] = img
        nt.nodes.remove(tn)
    pbr(mat, imgs["diff"], rough_img=imgs["rough"])
    return imgs


def pbr(mat, diff, nor=None, arm=None, rough_img=None, metal=0.0, nor_strength=1.0):
    nt, N, L = nodes_of(mat)
    bs = N.new("ShaderNodeBsdfPrincipled")
    out = N.new("ShaderNodeOutputMaterial")
    L.new(bs.outputs[0], out.inputs["Surface"])
    t = N.new("ShaderNodeTexImage")
    t.image = diff
    L.new(t.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Metallic"].default_value = metal
    if arm is not None:
        a = N.new("ShaderNodeTexImage")
        a.image = arm
        arm.colorspace_settings.name = "Non-Color"
        s = N.new("ShaderNodeSeparateColor")
        L.new(a.outputs["Color"], s.inputs[0])
        L.new(s.outputs[1], bs.inputs["Roughness"])
        L.new(s.outputs[2], bs.inputs["Metallic"])
    elif rough_img is not None:
        r = N.new("ShaderNodeTexImage")
        r.image = rough_img
        L.new(r.outputs["Color"], bs.inputs["Roughness"])
    if nor is not None:
        n = N.new("ShaderNodeTexImage")
        n.image = nor
        nor.colorspace_settings.name = "Non-Color"
        nm = N.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nor_strength
        L.new(n.outputs["Color"], nm.inputs["Color"])
        L.new(nm.outputs[0], bs.inputs["Normal"])


BODY, LID, RUBBER, METAL, HUB = (1.0, 1.0, 1.0), (0.5, 0.5, 0.5), (0.025, 0.025, 0.025), (0.22, 0.22, 0.21), (0.35, 0.35, 0.33)


def wheelie(name, lid_rgb, ajar):
    parts = []
    H = 0.93
    parts.append(tag(tapered_shell("body", (0.47, 0.55), (0.57, 0.70), H, 0.012, 0.03), BODY))
    # rim lip and front lifting bar
    parts.append(tag(box("rimF", (0.62, 0.035, 0.05), (0, 0.36, H + 0.0), bevel=0.01), BODY))
    parts.append(tag(box("rimL", (0.03, 0.74, 0.05), (-0.3, 0, H), bevel=0.01), BODY))
    parts.append(tag(box("rimR", (0.03, 0.74, 0.05), (0.3, 0, H), bevel=0.01), BODY))
    parts.append(tag(box("rimB", (0.62, 0.05, 0.07), (0, -0.37, H - 0.01), bevel=0.01), BODY))
    parts.append(tag(box("lift", (0.46, 0.04, 0.07), (0, 0.358, H - 0.1), bevel=0.012), BODY))
    # moulded ribs down the sides and a foot at the front
    for x in (-0.25, 0.25):
        for y in (-0.15, 0.12):
            r = box("rib", (0.03, 0.05, 0.62), (x * 1.02, y, 0.52), (0, math.copysign(0.05, x), 0), bevel=0.008)
            parts.append(tag(r, BODY))
    parts.append(tag(box("foot", (0.36, 0.08, 0.05), (0, 0.23, 0.035), bevel=0.01), BODY))
    # handle across the back with brackets
    parts.append(tag(cyl("handle", 0.017, 0.56, (0, -0.415, H - 0.04), (0, math.pi / 2, 0), 16), BODY))
    for x in (-0.25, 0.25):
        parts.append(tag(box("brk", (0.04, 0.06, 0.08), (x, -0.39, H - 0.05), bevel=0.01), BODY))
    # wheels on an axle at the back
    parts.append(tag(cyl("axle", 0.012, 0.62, (0, -0.30, 0.1), (0, math.pi / 2, 0), 12), METAL))
    for x in (-0.285, 0.285):
        parts.append(tag(cyl("tyre", 0.1, 0.05, (x, -0.30, 0.1), (0, math.pi / 2, 0), 28, 0.012), RUBBER))
        parts.append(tag(cyl("hub", 0.055, 0.056, (x * 1.01, -0.30, 0.1), (0, math.pi / 2, 0), 16), HUB))
    parts.append(tag(box("axbox", (0.5, 0.07, 0.09), (0, -0.30, 0.13), bevel=0.012), BODY))
    # lid hinged at the back, with a lip at the front
    lid = [tag(box("lid", (0.63, 0.77, 0.035), (0, 0.005, 0.0175), bevel=0.012), LID),
           tag(box("lidlip", (0.6, 0.03, 0.06), (0, 0.39, -0.012), bevel=0.01), LID),
           tag(box("lidrib", (0.5, 0.6, 0.015), (0, 0.0, 0.04), bevel=0.006), LID)]
    lidob = join(lid, "lid")
    pivot = Vector((0, -0.385, H + 0.03))
    ang = math.radians(28 if ajar else 0)
    lidob.matrix_world = Matrix.Translation(pivot) @ Matrix.Rotation(-ang, 4, "X") @ Matrix.Translation(Vector((0, 0.385, 0)))
    # lid colour differs from the body on council bins
    for d in lidob.data.color_attributes["part"].data:
        d.color = (*lid_rgb, 1.0)
    parts.append(lidob)
    ob = join(parts, name)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40))
    return ob


def dumpster(name, open_lid):
    parts = []
    W, D, H, z0 = 1.85, 1.08, 1.12, 0.14
    parts.append(tag(tapered_shell("body", (W, D - 0.25), (W, D), H, 0.02, z0, front_slant=0.0), BODY))
    # top channel rim
    for (sx, sy, x, y) in ((W + 0.06, 0.07, 0, D / 2), (W + 0.06, 0.07, 0, -D / 2), (0.07, D + 0.06, W / 2, 0), (0.07, D + 0.06, -W / 2, 0)):
        parts.append(tag(box("rim", (sx, sy, 0.07), (x, y, z0 + H), bevel=0.008), BODY))
    # pressed vertical ribs on the front and back, side ribs
    for x in (-0.6, -0.2, 0.2, 0.6):
        for sy in (-1, 1):
            parts.append(tag(box("band", (0.07, 0.035, 0.05), (x, sy * (D / 2 + 0.005), z0 + H - 0.12), bevel=0.008), BODY))
    for y in (-0.25, 0.15):
        for sx in (-1, 1):
            parts.append(tag(box("ribS", (0.04, 0.06, H - 0.12), (sx * (W / 2 + 0.01), y, z0 + H / 2), bevel=0.008), BODY))
    # fork pockets on both sides
    for sx in (-1, 1):
        parts.append(tag(box("pocket", (0.1, D - 0.1, 0.14), (sx * (W / 2 + 0.05), 0.02, z0 + 0.72), bevel=0.01), BODY))
    # casters
    for x in (-0.78, 0.78):
        for y in (-0.36, 0.26):
            parts.append(tag(box("plate", (0.12, 0.12, 0.02), (x, y, z0 - 0.01)), METAL))
            parts.append(tag(box("fork", (0.07, 0.03, 0.1), (x, y, z0 - 0.06)), METAL))
            parts.append(tag(cyl("caster", 0.055, 0.04, (x, y, 0.055), (0, math.pi / 2, 0), 20, 0.008), RUBBER))
    parts.append(tag(cyl("drain", 0.04, 0.05, (0.7, D / 2 - 0.18, z0 + 0.1), (math.pi / 2 - 0.22, 0, 0), 16), METAL))
    body = join(parts, name)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40))
    # two black plastic lids hinged at the back, ribbed
    lids = []
    for i, x in enumerate((-W / 4, W / 4)):
        lp = [box("lid", (W / 2 - 0.03, D + 0.1, 0.04), (0, (D + 0.1) / 2, 0.02), bevel=0.012)]
        for rx in (-0.28, 0.0, 0.28):
            lp.append(box("lrib", (0.05, D - 0.05, 0.025), (rx, (D + 0.1) / 2, 0.05), bevel=0.008))
        lp.append(box("lgrip", (0.4, 0.05, 0.05), (0, D + 0.08, 0.0), bevel=0.012))
        for o in lp:
            for m in list(o.modifiers):
                bpy.context.view_layer.objects.active = o
                bpy.ops.object.modifier_apply(modifier=m.name)
        for o in lp:
            a = o.data.color_attributes.new("part", "FLOAT_COLOR", "POINT")
            for dd in a.data:
                dd.color = (1, 1, 1, 1)
        lob = join(lp, f"lid{i}")
        ang = math.radians(115 if (open_lid and i == 1) else (6 if open_lid else 2))
        lob.matrix_world = Matrix.Translation(Vector((x, -D / 2 - 0.05, z0 + H + 0.04))) @ Matrix.Rotation(ang, 4, "X")
        bpy.ops.object.select_all(action="DESELECT")
        lob.select_set(True)
        bpy.context.view_layer.objects.active = lob
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        lids.append(lob)
    lid = join(lids, name + "_lids")
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40))
    return body, lid


def render_preview(path, target, dist):
    sc = bpy.context.scene
    if "PrevCam" not in bpy.data.objects:
        cam = bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam"))
        sc.collection.objects.link(cam)
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        sun.data.energy = 3.5
        sun.rotation_euler = (math.radians(50), 0, math.radians(35))
        sc.collection.objects.link(sun)
        w = bpy.data.worlds.new("w")
        w.use_nodes = True
        w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.6, 0.68, 1)
        w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
        sc.world = w
        sc.camera = cam
    cam = sc.camera
    cam.location = target + Vector((dist * 0.8, dist, dist * 0.45))
    d = target - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = 1200, 700
    sc.cycles.samples = 48
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_image_format="JPEG",
                              export_jpeg_quality=90, export_attributes=False, export_vertex_color="NONE", export_yup=True)


# --- wheelie bins -------------------------------------------------------------------------------------------
reset()
bins = []
for col, lidc, tagname in (((0.025, 0.075, 0.035), (0.02, 0.06, 0.028), "green"), ((0.05, 0.052, 0.052), (0.018, 0.018, 0.018), "grey")):
    for ajar in (False, True):
        nm = f"wheelie_{tagname}" + ("_ajar" if ajar else "")
        ob = wheelie(nm, lidc, ajar)
        ob.location.x = len(bins) * 0.9
        bins.append((ob, col, tagname))
# one baked texture per colour, shared by the shut / ajar variants (identical UVs: build the pair the same way)
for tagname in ("green", "grey"):
    pair = [b for b in bins if b[2] == tagname]
    mat = bpy.data.materials.new(f"wheelie_{tagname}")
    for ob, col, _ in pair:
        smart_uv(ob)
        ob.data.materials.clear()
        ob.data.materials.append(mat)
    bake.args = (pair[0][1], True, 1.0)
    bpy.ops.object.select_all(action="DESELECT")
    bake(pair[0][0], mat, 2048, f"wheelie_{tagname}")
    # the ajar twin has the same topology but its lid moved: copy the UVs over
    src = pair[0][0].data.uv_layers.active.data
    dst = pair[1][0].data.uv_layers.active.data
    for i in range(len(src)):
        dst[i].uv = src[i].uv
for ob, _, _ in bins:
    ob.location.x = 0
render_target = bins[0][0]
for i, (ob, _, _) in enumerate(bins):
    ob.location.x = i * 0.9
render_preview(os.path.join(PREV, "wheelie_preview.png"), Vector((1.35, 0, 0.5)), 2.6)
for ob, _, _ in bins:
    ob.location.x = 0
export([b[0] for b in bins], os.path.join(OUT, "wheelie_bin.glb"))

# --- dumpsters ----------------------------------------------------------------------------------------------
reset()
objs = []
diff = bpy.data.images.load(os.path.join(TEX, "diff.jpg"))
nor = bpy.data.images.load(os.path.join(TEX, "nor.jpg"))
arm = bpy.data.images.load(os.path.join(TEX, "arm.jpg"))
body_mat = bpy.data.materials.new("dumpster_body")
pbr(body_mat, diff, nor=nor, arm=arm)
lid_mat = bpy.data.materials.new("dumpster_lid")
for i, op in enumerate((False, True)):
    nm = "dumpster_open" if op else "dumpster_closed"
    body, lid = dumpster(nm, op)
    cube_uv(body, 2.2)
    body.data.materials.append(body_mat)
    smart_uv(lid)
    lid.data.materials.append(lid_mat)
    objs += [body, lid]
bake.args = ((0.012, 0.012, 0.012), True, 0.35)
bake(objs[1], lid_mat, 1024, "dumpster_lid")
src = objs[1].data.uv_layers.active.data
dst = objs[3].data.uv_layers.active.data
for i in range(min(len(src), len(dst))):
    dst[i].uv = src[i].uv
# lids are children of their body so each dumpster is one node tree
for b, l in ((objs[0], objs[1]), (objs[2], objs[3])):
    l.parent = b
objs[2].location.x = 2.4
render_preview(os.path.join(PREV, "dumpster_preview.png"), Vector((1.2, 0, 0.7)), 4.2)
objs[2].location.x = 0
export(objs, os.path.join(OUT, "dumpster_hq.glb"))
# the baker serves models from tools/citygen/public; export_ue reads the game/ copy
import shutil  # noqa: E402
for f in ("wheelie_bin.glb", "dumpster_hq.glb"):
    shutil.copy(os.path.join(OUT, f), os.path.join(ROOT, "tools", "citygen", "public", "assets", "models", f))
print("bins done")

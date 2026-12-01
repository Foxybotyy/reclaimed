"""Looks at the Tripo hero exports in raw-assets/heroes before cleaning: triangle and vertex counts, loose pieces, texture sizes,
bounds, and a front / side / back render of each so the problems can be seen. Writes screenshots/heroes/inspect_<id>.png and prints
one JSON line per model. usage: blender -b --factory-startup -P tools/ue/hero_inspect_blender.py -- <id> [<id> ...]"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
SRC = os.path.join(ROOT, "raw-assets", "heroes")
OUT = os.path.join(ROOT, "screenshots", "heroes")
os.makedirs(OUT, exist_ok=True)


def pieces(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.verts.ensure_lookup_table()
    seen, sizes = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        st, n = [v], 0
        seen.add(v.index)
        while st:
            x = st.pop()
            n += 1
            for e in x.link_edges:
                w = e.other_vert(x)
                if w.index not in seen:
                    seen.add(w.index)
                    st.append(w)
        sizes.append(n)
    welded = len(bm.verts)
    bm.free()
    return welded, sorted(sizes, reverse=True)


def inspect(mid):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, mid + "_source.glb"))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    info = dict(objects=len(meshes), materials=[], images=[])
    for o in meshes:
        me = o.data
        welded, sizes = pieces(me)
        ws = [o.matrix_world @ v.co for v in me.vertices]
        lo = Vector((min(p.x for p in ws), min(p.y for p in ws), min(p.z for p in ws)))
        hi = Vector((max(p.x for p in ws), max(p.y for p in ws), max(p.z for p in ws)))
        info.setdefault("meshes", []).append(dict(name=o.name, tris=sum(len(p.vertices) - 2 for p in me.polygons), verts=len(me.vertices), welded=welded,
                                                   pieces=len(sizes), biggest=sizes[:4], small=sum(1 for s in sizes if s < 30), uv_layers=len(me.uv_layers),
                                                   size=[round(hi.x - lo.x, 3), round(hi.y - lo.y, 3), round(hi.z - lo.z, 3)], min=[round(lo.x, 3), round(lo.y, 3), round(lo.z, 3)]))
    for m in bpy.data.materials:
        if m.use_nodes:
            links = []
            for l in m.node_tree.links:
                if l.to_node.type == "BSDF_PRINCIPLED":
                    links.append("%s<-%s" % (l.to_socket.name, l.from_node.type))
            info["materials"].append(dict(name=m.name, links=links))
    for im in bpy.data.images:
        info["images"].append(dict(name=im.name, size=list(im.size), cs=im.colorspace_settings.name))
    # front / side / back render, flat studio light
    scn = bpy.context.scene
    scn.render.engine = "BLENDER_EEVEE"
    scn.render.resolution_x, scn.render.resolution_y = 1500, 1000
    scn.render.film_transparent = False
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.32, 0.32, 0.34, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    scn.world = w
    allv = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    c = sum(allv, Vector()) / len(allv)
    h = max(p.z for p in allv) - min(p.z for p in allv)
    zc = (max(p.z for p in allv) + min(p.z for p in allv)) / 2
    for i, yaw in enumerate((0, 90, 180)):
        for o in meshes:
            pass
        bpy.ops.object.empty_add(location=(c.x, c.y, zc))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scn.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = h * 1.08
    scn.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    scn.collection.objects.link(sun)
    tiles = []
    # full body front / side / back, then close-ups of the face (top 14%) and a hand
    allz = [p.z for p in allv]
    top = max(allz)
    hand = max(allv, key=lambda p: p.x)
    shots = [(0, zc, h * 1.08 * 1.5, "f"), (90, zc, h * 1.08 * 1.5, "s"), (180, zc, h * 1.08 * 1.5, "b"),
             (0, top - h * 0.075, h * 0.16 * 1.5, "face"), (30, top - h * 0.075, h * 0.16 * 1.5, "face3"), (0, hand.z, h * 0.14 * 1.5, "hand")]
    for k, (yaw, z, scale, tag) in enumerate(shots):
        a = math.radians(yaw)
        d = Vector((math.sin(a), -math.cos(a), 0))
        x0 = hand.x if tag == "hand" else c.x
        cam.data.ortho_scale = scale
        cam.location = Vector((x0, c.y, z)) + d * (h * 3)
        cam.rotation_euler = (math.radians(90), 0, a)
        sun.rotation_euler = (math.radians(50), 0, a + math.radians(25))
        path = os.path.join(OUT, "_%s_%s.png" % (mid, tag))
        scn.render.filepath = path
        bpy.ops.render.render(write_still=True)
        tiles.append(path)
    print("JSON" + json.dumps({mid: info}), flush=True)
    return tiles


for mid in sys.argv[sys.argv.index("--") + 1:]:
    inspect(mid)

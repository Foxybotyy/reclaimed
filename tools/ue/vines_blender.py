"""3D wall plants replacing the flat vine / ivy cards: hanging vines (stems trailing down from roofs, sills and
balconies) and climbing ivy patches, built from real leaf cards on thin stems.

usage: blender -b -P tools/ue/vines_blender.py -- <project root>      (run tools/ue/make_leaf_atlas.py first)
writes game/assets/models/vines_3d.glb (+ the baker's copy) with nodes
  hang_<L>_<k>  hanging vine L metres long (2, 4, 7, 12), variant k; hangs from z = 0 down
  ivy_<s>_<k>   ivy patch s (s / m / l), variant k; climbs from z = 0 up
Blender space: X along the wall, -Y out of the wall (three.js +Z), Z up. Leaves are folded along the midrib so
they catch light from both sides; stems take their colour from a stalk texel of the same atlas, so the whole
plant is one masked foliage material.
"""
import json
import math
import os
import random
import shutil
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = sys.argv[sys.argv.index("--") + 1]
OUT = os.path.join(ROOT, "game", "assets", "models")
PUB = os.path.join(ROOT, "tools", "citygen", "public", "assets", "models")
VD = os.path.join(ROOT, "ue_export", "vines")
CELLS = json.load(open(os.path.join(VD, "leaf_cells.json")))
STEM_UV = ((CELLS[1]["u0"] + CELLS[1]["u1"]) / 2, CELLS[1]["v0"] + 0.004)  # the stalk at the bottom of leaf 2

bpy.ops.wm.read_factory_settings(use_empty=True)
img = bpy.data.images.load(os.path.join(VD, "leaf_atlas.png"))
mat = bpy.data.materials.new("vine_leaves")
mat.use_nodes = True
N, L = mat.node_tree.nodes, mat.node_tree.links
bs = N["Principled BSDF"]
tn = N.new("ShaderNodeTexImage")
tn.image = img
L.new(tn.outputs["Color"], bs.inputs["Base Color"])
L.new(tn.outputs["Alpha"], bs.inputs["Alpha"])
bs.inputs["Roughness"].default_value = 0.6
mat.blend_method = "CLIP" if hasattr(mat, "blend_method") else None
mat.use_backface_culling = False
try:
    mat.surface_render_method = "DITHERED"
except AttributeError:
    pass


class Builder:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def face(self, vs, uvs):
        f = self.bm.faces.new([self.bm.verts.new(v) for v in vs])
        for lo, uv in zip(f.loops, uvs):
            lo[self.uv].uv = uv
        return f

    def leaf(self, base, direction, normal, size, cell=None):
        """A leaf card folded along its midrib: base at the stalk, growing along direction, facing normal."""
        c = CELLS[cell if cell is not None else self.r.choice([0, 0, 1, 1, 2, 3, 4, 4, 5, 5, 6, 7])]
        d = direction.normalized()
        side = d.cross(normal).normalized()
        n = side.cross(d).normalized()
        ln = size
        hw = ln * c["aspect"] / 2
        fold = ln * 0.06
        tip = base + d * ln
        mid = base + d * (ln * 0.5) + n * fold
        b0, t0 = base, tip
        l0, r0 = mid - side * hw - n * fold * 1.6, mid + side * hw - n * fold * 1.6
        um = (c["u0"] + c["u1"]) / 2
        vm = (c["v0"] + c["v1"]) / 2
        # two triangles each side of the midrib: base, left / right edge at mid-length, tip
        self.face([b0, l0, mid], [(um, c["v0"]), (c["u0"], vm), (um, vm)])
        self.face([l0, t0, mid], [(c["u0"], vm), (um, c["v1"]), (um, vm)])
        self.face([b0, mid, r0], [(um, c["v0"]), (um, vm), (c["u1"], vm)])
        self.face([mid, t0, r0], [(um, vm), (um, c["v1"]), (c["u1"], vm)])

    def stem(self, pts, r0, r1):
        """A thin 4-sided tube along pts, tapering from r0 to r1."""
        rings = []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = t.cross(Vector((0, 1, 0)))
            if a.length < 1e-3:
                a = t.cross(Vector((1, 0, 0)))
            a.normalize()
            b = t.cross(a).normalized()
            rr = r0 + (r1 - r0) * i / max(1, len(pts) - 1)
            rings.append([p + (a * math.cos(k * math.pi / 2) + b * math.sin(k * math.pi / 2)) * rr for k in range(4)])
        for ra, rb in zip(rings, rings[1:]):
            for k in range(4):
                self.face([ra[k], ra[(k + 1) % 4], rb[(k + 1) % 4], rb[k]], [STEM_UV] * 4)

    def object(self, name):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


OUT_N = Vector((0, -1, 0))  # out of the wall


def hanging(name, length, seed):
    b = Builder(seed)
    r = b.r
    stems = r.randint(5, 9)
    for s in range(stems):
        x = r.uniform(-0.6, 0.6)
        ln = length * r.uniform(0.55, 1.0) if s else length
        steps = max(4, int(ln / 0.12))
        ph, amp = r.uniform(0, 6.28), r.uniform(0.04, 0.16)
        pts = []
        for i in range(steps + 1):
            t = i / steps
            z = -ln * t
            pts.append(Vector((x + math.sin(t * ln * 1.3 + ph) * amp * t, -0.03 - 0.12 * math.sin(t * math.pi) * r.uniform(0.6, 1.0), z)))
        b.stem(pts, 0.009, 0.004)
        # leaves along the stem, thinning towards the end
        dist = 0.0
        for i in range(len(pts) - 1):
            seg = (pts[i + 1] - pts[i]).length
            dist += seg
            t = i / steps
            per = int(r.uniform(5.0, 8.0) * (1.0 - 0.45 * t))
            for _ in range(per):
                p = pts[i].lerp(pts[i + 1], r.random())
                ang = r.uniform(-1.2, 1.2)
                d = Vector((math.sin(ang) * 0.9, -0.25 - r.uniform(0, 0.5), -0.35 - r.uniform(0, 0.6)))  # drooping, out of the wall
                nrm = (OUT_N + Vector((r.uniform(-0.4, 0.4), 0, r.uniform(0.1, 0.6)))).normalized()
                b.leaf(p + Vector((r.uniform(-0.04, 0.04), -0.01, 0)), d, nrm, r.uniform(0.12, 0.19) * (1.0 - 0.3 * t))
        # a few side runners
        if r.random() < 0.6:
            j = r.randint(steps // 4, max(steps // 4 + 1, steps // 2))
            p0 = pts[j]
            run = [p0 + Vector((r.choice((-1, 1)) * k * 0.05, -0.02 * k, -0.06 * k)) for k in range(8)]
            b.stem(run, 0.005, 0.003)
            for q in run[1:]:
                b.leaf(q, Vector((r.uniform(-0.6, 0.6), -0.4, -0.6)), OUT_N, r.uniform(0.06, 0.1))
    # a dense knot of leaves at the top where it grows over the edge
    for _ in range(int(30 + 10 * stems)):
        p = Vector((r.uniform(-0.55, 0.55), r.uniform(-0.12, 0.02), r.uniform(-0.35, 0.08)))
        b.leaf(p, Vector((r.uniform(-1, 1), -0.3, r.uniform(-1, 0.4))), (OUT_N + Vector((0, 0, 0.6))).normalized(), r.uniform(0.11, 0.17))
    return b.object(name)


def ivy(name, w, h, seed):
    b = Builder(seed)
    r = b.r
    roots = max(4, int(w / 0.25))
    for k in range(roots):
        x = -w / 2 + (k + r.uniform(0.2, 0.8)) * w / roots
        top = h * r.uniform(0.6, 1.0)
        steps = max(4, int(top / 0.1))
        pts = []
        for i in range(steps + 1):
            t = i / steps
            pts.append(Vector((x + math.sin(t * 5 + k) * 0.18 * t, -0.012, top * t)))
        b.stem(pts, 0.012, 0.004)
        for i, p in enumerate(pts[:-1]):
            t = i / steps
            # side branches spreading over the wall
            if r.random() < 0.12:
                sgn = r.choice((-1, 1))
                br = [p + Vector((sgn * j * 0.06, -0.01, j * 0.035)) for j in range(r.randint(3, 6))]
                b.stem(br, 0.006, 0.003)
                for q in br[1:]:
                    for _ in range(2):
                        b.leaf(q + Vector((0, -0.005, 0)), Vector((r.uniform(-1, 1), -0.15, r.uniform(-0.2, 1))), (OUT_N + Vector((r.uniform(-0.3, 0.3), 0, r.uniform(0, 0.4)))).normalized(), r.uniform(0.1, 0.15))
            for _ in range(int((1.0 - 0.4 * t) * 16)):
                q = p + Vector((r.uniform(-0.2, 0.2), -r.uniform(0.01, 0.09), r.uniform(-0.05, 0.05)))
                b.leaf(q, Vector((r.uniform(-0.8, 0.8), -0.35, r.uniform(-0.6, 0.6))), (OUT_N + Vector((r.uniform(-0.3, 0.3), 0, r.uniform(0.1, 0.5)))).normalized(), r.uniform(0.13, 0.2) * (1.0 - 0.2 * t))
    return b.object(name)


objs = []
for L_ in (2, 4, 7, 12):
    for k in range(2):
        objs.append(hanging(f"hang_{L_}_{k}", L_, 100 * L_ + k))
for s, (w, h) in {"s": (1.6, 2.2), "m": (2.6, 4.0), "l": (3.4, 7.0)}.items():
    for k in range(2):
        objs.append(ivy(f"ivy_{s}_{k}", w, h, 7 * ord(s) + k))

# preview: everything in a row in front of a grey wall
for i, o in enumerate(objs):
    o.location = (i * 1.6, 0, 7.5 if o.name.startswith("hang") else 0.0)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 64
wall = bpy.data.objects.new("wall", bpy.data.meshes.new("wall"))
bmw = bmesh.new()
bmesh.ops.create_grid(bmw, x_segments=1, y_segments=1, size=12)
bmw.to_mesh(wall.data)
bmw.free()
sc.collection.objects.link(wall)
wall.rotation_euler = (math.pi / 2, 0, 0)
wall.location = (len(objs) * 0.8, 0.05, 2)
wall.scale = (1.8, 0.8, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
cam.location = (len(objs) * 0.8, -15, 3.5)
cam.rotation_euler = (math.radians(88), 0, 0)
cam.data.lens = 32
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 4
sun.rotation_euler = (math.radians(60), math.radians(-20), math.radians(20))
sc.collection.objects.link(sun)
w = bpy.data.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[1].default_value = 0.8
sc.world = w
sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = 1800, 760
sc.render.filepath = os.path.join(VD, "vines_preview.png")
bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(wall)
for o in objs:
    o.location = (0, 0, 0)
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
path = os.path.join(OUT, "vines_3d.glb")
bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_image_format="AUTO", export_yup=True)
shutil.copy(path, os.path.join(PUB, "vines_3d.glb"))
for o in objs:
    print("TRIS", o.name, sum(len(p.vertices) - 2 for p in o.data.polygons))
print("vines done")

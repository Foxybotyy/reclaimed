"""Stage 1 of the zombies. Cleans a Tripo export: welds the seam-split pieces, drops degenerate faces and tiny floaters, scales
to real height with the feet on the ground, makes a game-weight copy with a clean UV layout and bakes colour + normal from
the full mesh onto it (Tripo's atlas is thousands of tiny patches, whose edges show as a fish-scale pattern on the skin).
Writes ue_export/zombies/<id>/low.blend and raw textures; zombie_filter.py then removes the pattern, zombie_rig_blender.py rigs.
usage: blender -b --factory-startup -P tools/ue/zombie_clean_blender.py -- <id> [<id> ...]"""
import json
import math
import os
import sys

import bmesh
import bpy

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
# id: source file, height in metres, triangles
MODELS = {
    "zombie_evacuee": ("ue_export/zombie/zombie_clean.glb", 1.74, 24000),
    "zombie_vest": ("raw-assets/zombie/zombie2_source.glb", 1.68, 24000),
}


# separate shells to throw away, found by listing the pieces on each head (centre and size as fractions of the height,
# brightness from the texture): the evacuee's leftover hair scraps terrace the back of his skull; the vest zombie's hair has
# pale, see-through strips sticking out at the sides
def _drop_evacuee(c, faces, lum):
    return c[2] > .88 and faces < 1000


def _drop_vest(c, faces, lum):
    return .85 < c[2] < .97 and faces <= 60 and lum > .3 and abs(c[0]) > .035


DROP = {"zombie_evacuee": _drop_evacuee, "zombie_vest": _drop_vest}


def islands(bm):
    bm.verts.index_update()  # stale after deletions: the flood below groups by index
    bm.verts.ensure_lookup_table()
    seen, out = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        st, g = [v], []
        seen.add(v.index)
        while st:
            x = st.pop()
            g.append(x)
            for e in x.link_edges:
                w = e.other_vert(x)
                if w.index not in seen:
                    seen.add(w.index)
                    st.append(w)
        out.append(g)
    return out


def clean(mid):
    src, height, tris = MODELS[mid]
    out = os.path.join(ROOT, "ue_export", "zombies", mid)
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, src))
    hi = [o for o in bpy.data.objects if o.type == "MESH"][0]
    if hi.parent:
        mw = hi.matrix_world.copy()
        par = hi.parent
        hi.parent = None
        hi.matrix_world = mw
        bpy.data.objects.remove(par)
    hi.name = "hi"
    hi.data.transform(hi.matrix_world)
    hi.matrix_world.identity()
    bm = bmesh.new()
    bm.from_mesh(hi.data)
    v0 = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-10], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    gone = 0
    for g in islands(bm):
        if len(g) < 12:
            gone += len(g)
            bmesh.ops.delete(bm, geom=g, context="VERTS")
    dropped = 0
    if mid in DROP:
        img = [i for i in bpy.data.images][0]
        tw, th = img.size
        px = [0.0] * (tw * th * 4)
        img.pixels.foreach_get(px)
        uv = bm.loops.layers.uv.active
        zs_ = [v.co.z for v in bm.verts]
        lo_, hh = min(zs_), max(zs_) - min(zs_)
        # pieces by shared edges: the scraps touch the skull at single welded points, which joins them by vertex
        bm.faces.ensure_lookup_table()
        seen, shells = set(), []
        for f0 in bm.faces:
            if f0.index in seen:
                continue
            st, sh = [f0], []
            seen.add(f0.index)
            while st:
                f = st.pop()
                sh.append(f)
                for e in f.edges:
                    for g_ in e.link_faces:
                        if g_.index not in seen:
                            seen.add(g_.index)
                            st.append(g_)
            shells.append(sh)
        kill = []
        for fs in shells:
            vs = {v for f in fs for v in f.verts}
            c = [sum(v.co[i] for v in vs) / len(vs) for i in range(3)]
            c = (c[0] / hh, c[1] / hh, (c[2] - lo_) / hh)
            samples = []
            for f in list(fs)[:400]:
                for l in f.loops:
                    u_, v_ = l[uv].uv
                    k = (min(th - 1, max(0, int(v_ * th))) * tw + min(tw - 1, max(0, int(u_ * tw)))) * 4
                    samples.append((px[k] + px[k + 1] + px[k + 2]) / 3)
            lum = sum(samples) / max(1, len(samples))
            if DROP[mid](c, len(fs), lum):
                dropped += len(fs)
                kill += fs
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    zs = [v.co.z for v in bm.verts]
    z0, z1 = min(zs), max(zs)
    s = height / (z1 - z0)
    xs = sorted(v.co.x for v in bm.verts)
    ys = sorted(v.co.y for v in bm.verts)
    cx, cy = (xs[0] + xs[-1]) / 2, ys[len(ys) // 2]
    for v in bm.verts:
        v.co.x = (v.co.x - cx) * s
        v.co.y = (v.co.y - cy) * s
        v.co.z = (v.co.z - z0) * s
    for f in bm.faces:
        f.smooth = True
    n_isl = len(islands(bm))
    bm.to_mesh(hi.data)
    bm.free()
    hi.data.update()

    bpy.context.view_layer.objects.active = hi
    hi.select_set(True)
    bpy.ops.object.duplicate()
    lo = bpy.context.active_object
    lo.name = "low"
    ratio = min(1.0, tris / len(lo.data.polygons))
    m = lo.modifiers.new("dec", "DECIMATE")
    m.ratio = ratio
    m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="dec")
    for p in lo.data.polygons:
        p.use_smooth = True
    while len(lo.data.uv_layers):
        lo.data.uv_layers.remove(lo.data.uv_layers[0])
    lo.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.003, area_weight=0.6, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    mat = bpy.data.materials.new("low")
    mat.use_nodes = True
    lo.data.materials.clear()
    lo.data.materials.append(mat)
    nodes = mat.node_tree.nodes
    scn = bpy.context.scene
    scn.render.engine = "CYCLES"
    try:
        p = bpy.context.preferences.addons["cycles"].preferences
        p.compute_device_type = "OPTIX"
        p.get_devices()
        for d in p.devices:
            d.use = True
        scn.cycles.device = "GPU"
    except Exception as e:
        print("gpu", e)
    scn.cycles.samples = 8
    b = scn.render.bake
    b.use_selected_to_active = True
    b.cage_extrusion = 0.012 * height
    b.max_ray_distance = 0.03 * height
    b.margin = 24
    b.use_pass_direct = False
    b.use_pass_indirect = False
    b.use_pass_color = True
    bpy.ops.object.select_all(action="DESELECT")
    hi.select_set(True)
    lo.select_set(True)
    bpy.context.view_layer.objects.active = lo

    def bake(name, kind, noncolor):
        img = bpy.data.images.new(name, 4096, 4096, alpha=False)
        if noncolor:
            img.colorspace_settings.name = "Non-Color"
        n = nodes.new("ShaderNodeTexImage")
        n.image = img
        for x in nodes:
            x.select = False
        n.select = True
        nodes.active = n
        bpy.ops.object.bake(type=kind)
        img.filepath_raw = os.path.join(out, name + ".png")
        img.file_format = "PNG"
        img.save()
        nodes.remove(n)
        print("baked", name, flush=True)

    bake("basecolor_raw", "DIFFUSE", False)
    bake("normal", "NORMAL", True)
    bpy.data.objects.remove(hi)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "low.blend"))
    print("JSON" + json.dumps({mid: dict(verts_in=v0, verts=len(lo.data.vertices), tris=sum(len(q.vertices) - 2 for q in lo.data.polygons), islands=n_isl, removed=gone, dropped_faces=dropped)}), flush=True)


for mid in sys.argv[sys.argv.index("--") + 1:]:
    clean(mid)

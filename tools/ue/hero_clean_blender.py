"""Cleans the Tripo hero exports in raw-assets/heroes for the game and the character-pick menu. Keeps Tripo's full detail
(~50k triangles; these are seen close up), its 4K colour atlas and its UVs, and:
- welds the seam-split pieces back together (halves the vertices; one connected surface per part for skinning) and copies the
  original smooth normals back onto the welded mesh, so the shading is exactly Tripo's,
- drops zero-area faces, loose vertices and specks under 2 mm (thin hair strands are kept: the test is size, not vertex count),
- scales to a real height with the feet on the ground, centred between the feet, facing -Y (glTF / UE forward after import),
- derives a roughness map from the colour, per pixel on the same atlas (skin and dyed cloth matte, dark worn leather and metal a
  little glossier), packed as ORM (R occlusion 1, G roughness, B metallic 0) for Unreal,
and writes ue_export/heroes/<id>/: <id>.glb (mesh + textures), basecolor.png, orm.png, clean.blend, stats.json.
Tried and dropped (2026-11-08, compare renders in screenshots/heroes): re-baking the colour onto a new UV layout blurred the eyes and
lashes; clearing the normals after welding faceted the hair; an AO bake on Tripo's thousands of atlas patches came out blotchy.
Face winding is left as Tripo made it: recalculating it flipped thin parts.
usage: blender -b --factory-startup -P tools/ue/hero_clean_blender.py -- <id> [<id> ...]"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
SRC = os.path.join(ROOT, "raw-assets", "heroes")
# id: (display name, height to the top of the hair / hood in metres)
HEROES = {
    "black_fighter": ("Black fighter", 1.78),
    "anime_girl": ("Anime girl", 1.62),
    "man_fighter": ("Man fighter", 1.86),
    "blond_fighter": ("Blond fighter", 1.70),
    "hero6": ("Red hood", 1.80),
    "desert_survivalist": ("Desert survivalist", 1.74),
    "stylized_human": ("Stylized human", 1.80),
}
TEX = 4096


def islands(bm):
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


def flipped_edges(bm):
    """edges whose two faces disagree on winding (both walk the edge the same way)"""
    n = 0
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        ways = []
        for f in e.link_faces:
            vs = list(f.verts)
            i = vs.index(e.verts[0])
            ways.append(vs[(i + 1) % len(vs)] == e.verts[1])
        if ways[0] == ways[1]:
            n += 1
    return n


def uv_islands(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.active
    bm.faces.ensure_lookup_table()
    seen, isl = set(), 0
    for f in bm.faces:
        if f.index in seen:
            continue
        isl += 1
        stack = [f]
        seen.add(f.index)
        while stack:
            x = stack.pop()
            for l in x.loops:
                for g in l.edge.link_faces:
                    if g.index in seen:
                        continue
                    m = [k for k in g.loops if k.edge == l.edge][0]
                    if (m[uvl].uv - l.link_loop_next[uvl].uv).length < 1e-6 and (m.link_loop_next[uvl].uv - l[uvl].uv).length < 1e-6:
                        seen.add(g.index)
                        stack.append(g)
    bm.free()
    return isl


def gpu(scn):
    scn.render.engine = "CYCLES"
    try:
        p = bpy.context.preferences.addons["cycles"].preferences
        p.compute_device_type = "OPTIX"
        p.get_devices()
        for d in p.devices:
            d.use = d.type != "CPU"
        scn.cycles.device = "GPU"
    except Exception as e:  # noqa: BLE001
        print("gpu", e)


def clean(mid):
    name, height = HEROES[mid]
    out = os.path.join(ROOT, "ue_export", "heroes", mid)
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, mid + "_source.glb"))
    hi = [o for o in bpy.data.objects if o.type == "MESH"][0]
    mw = hi.matrix_world.copy()
    for o in [o for o in bpy.data.objects if o != hi]:
        bpy.data.objects.remove(o)
    hi.data.transform(mw)
    hi.matrix_world.identity()
    me = hi.data
    ref = hi.copy()  # untouched copy: the source of the smooth normals
    ref.data = hi.data.copy()
    bpy.context.scene.collection.objects.link(ref)
    st = dict(name=name, tris_in=sum(len(p.vertices) - 2 for p in me.polygons), verts_in=len(me.vertices))

    # geometry
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    st["verts_welded"] = len(bm.verts)
    bm.faces.ensure_lookup_table()
    zero = [f for f in bm.faces if f.calc_area() < 1e-12]
    bmesh.ops.delete(bm, geom=zero, context="FACES")
    st["zero_faces"] = len(zero)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    specks = 0
    for g in islands(bm):
        pts = [v.co for v in g]
        ext = max(max(c[i] for c in pts) - min(c[i] for c in pts) for i in range(3))
        if ext < 0.002:  # the source is 1 m tall: 2 mm here is about 3.5 mm on the body
            specks += 1
            bmesh.ops.delete(bm, geom=g, context="VERTS")
    st["specks_removed"] = specks
    st["flipped_edges"] = flipped_edges(bm)
    st["open_edges"] = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    st["pieces"] = len(islands(bm))
    zs = [v.co.z for v in bm.verts]
    z0, z1 = min(zs), max(zs)
    s = height / (z1 - z0)
    feet = [v.co for v in bm.verts if v.co.z < z0 + 0.04 * (z1 - z0)]
    cx = (min(c.x for c in feet) + max(c.x for c in feet)) / 2
    cy = (min(c.y for c in feet) + max(c.y for c in feet)) / 2
    for v in bm.verts:
        v.co.x = (v.co.x - cx) * s
        v.co.y = (v.co.y - cy) * s
        v.co.z = (v.co.z - z0) * s
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.update()
    # the reference gets the same scale and offset, then its normals are copied face-by-face onto the welded mesh
    for v in ref.data.vertices:
        v.co.x = (v.co.x - cx) * s
        v.co.y = (v.co.y - cy) * s
        v.co.z = (v.co.z - z0) * s
    ref.data.update()
    dt = hi.modifiers.new("normals", "DATA_TRANSFER")
    dt.object = ref
    dt.use_loop_data = True
    dt.data_types_loops = {"CUSTOM_NORMAL"}
    dt.loop_mapping = "NEAREST_POLYNOR"
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = hi
    hi.select_set(True)
    bpy.ops.object.modifier_apply(modifier="normals")
    bpy.data.objects.remove(ref)
    st["tris"] = sum(len(p.vertices) - 2 for p in me.polygons)
    st["verts"] = len(me.vertices)
    st["height"] = height
    st["width"] = round(max(v.co.x for v in me.vertices) - min(v.co.x for v in me.vertices), 3)
    nt = me.materials[0].node_tree
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    col = tex.image
    W, H = col.size
    st["atlas"] = [W, H]
    col.name = mid + "_basecolor"
    col.filepath_raw = os.path.join(out, "basecolor.png")
    col.file_format = "PNG"
    col.save()
    c = np.array(col.pixels[:], dtype=np.float32).reshape(H, W, 4)[..., :3]
    lum = c @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    sat = c.max(-1) - c.min(-1)
    rough = np.clip(0.88 - 0.22 * (1 - sat * 2.5).clip(0, 1) * (1 - lum).clip(0, 1), 0.55, 0.92)
    orm = np.ones((H, W, 4), dtype=np.float32)
    orm[..., 1], orm[..., 2] = rough, 0.0
    oi = bpy.data.images.new(mid + "_orm", W, H, alpha=False)
    oi.colorspace_settings.name = "Non-Color"
    oi.pixels.foreach_set(orm.ravel())
    oi.filepath_raw = os.path.join(out, "orm.png")
    oi.file_format = "PNG"
    oi.save()
    st["rough_mean"] = round(float(rough.mean()), 3)
    on = nt.nodes.new("ShaderNodeTexImage")
    on.image = oi
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(on.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.4
    me.materials[0].name = mid
    # double-sided: hair strands, coat flaps and capes are single sheets that are seen from behind (red in hero_backface_blender.py);
    # Tripo set this on only some exports. glTF doubleSided -> Unreal two-sided material
    me.materials[0].use_backface_culling = False
    hi.name = me.name = mid

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "clean.blend"))
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, mid + ".glb"), export_format="GLB", export_apply=True, export_yup=True)
    with open(os.path.join(out, "stats.json"), "w") as f:
        json.dump(st, f, indent=1)
    print("JSON" + json.dumps({mid: st}), flush=True)


for mid in sys.argv[sys.argv.index("--") + 1:]:
    clean(mid)

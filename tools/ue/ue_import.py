"""Imports the ue_export/ package into the Reclaimed Unreal project (runs inside the editor).

usage (through tools/ue/uerun.py):  ue_import.py <step> [...]
steps: defaults, textures, materials, instances, meshes, assign, all
"""
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
EXPORT = os.path.join(ROOT, "ue_export")
with open(os.path.join(EXPORT, "manifest.json")) as _f:
    MAN = json.load(_f)

BASE = "/Game/Reclaimed"
TEX = BASE + "/Textures"
MAT = BASE + "/Materials"
MI = BASE + "/Materials/Instances"
MESH = BASE + "/Meshes"

at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def log(*a):
    unreal.log("[reclaimed] " + " ".join(str(x) for x in a))
    print(*a)


def load(path):
    return eal.load_asset(path) if eal.does_asset_exist(path) else None


def save_dir(path):
    eal.save_directory(path, only_if_is_dirty=True, recursive=True)


# ---------------------------------------------------------------------------------------------- textures
KIND = {
    # kind: (compression, srgb, sampler)
    "color": (unreal.TextureCompressionSettings.TC_DEFAULT, True, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
    "normal": (unreal.TextureCompressionSettings.TC_NORMALMAP, False, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
    "masks": (unreal.TextureCompressionSettings.TC_MASKS, False, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS),
    "data": (unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP, False, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR),
}


def tex_name(key):
    return "T_" + key


def import_files(items, dest):
    """items: list of (file, asset_name)."""
    tasks = []
    for f, name in items:
        t = unreal.AssetImportTask()
        t.filename = f
        t.destination_path = dest
        t.destination_name = name
        t.automated = True
        t.replace_existing = True
        t.save = False
        tasks.append(t)
    at.import_asset_tasks(tasks)
    return tasks


def write_png(path, w, h, rgba):
    import struct
    import zlib
    raw = b"".join(b"\x00" + bytes(rgba) * w for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


DEFAULTS = {"color": "T_DefaultWhite", "masks": "T_DefaultMask", "normal": "T_DefaultNormal", "data": "T_DefaultData"}


def step_defaults():
    d = os.path.join(EXPORT, "textures", "defaults")
    os.makedirs(d, exist_ok=True)
    spec = {"T_DefaultWhite": ((255, 255, 255, 255), "color"), "T_DefaultMask": ((255, 255, 255, 255), "masks"),
            "T_DefaultNormal": ((128, 128, 255, 255), "normal"), "T_DefaultData": ((0, 0, 0, 255), "data")}
    items = []
    for name, (rgba, _) in spec.items():
        f = os.path.join(d, name + ".png")
        write_png(f, 4, 4, rgba)
        items.append((f, name))
    import_files(items, TEX + "/Defaults")
    for name, (_, kind) in spec.items():
        configure_texture(load(TEX + "/Defaults/" + name), kind)
    save_dir(TEX + "/Defaults")
    log("defaults ok")


# interior finishes (fetch_interior_tex.py) are seen up close in small rooms: keep them fully loaded, no blurry pop-in
INTERIOR_TEX = ("decrepit_wallpaper", "damaged_plaster", "concrete_wall_004", "concrete_wall_003", "grey_plaster_02", "laminate_floor",
                "dark_wooden_planks", "dirty_tiles", "linoleum_brown", "dirty_carpet", "floor_tiles_06", "garage_floor")


def configure_texture(tex, kind):
    if tex is None:
        return
    if tex.get_name()[2:].startswith(INTERIOR_TEX):
        tex.set_editor_property("never_stream", True)
    comp, srgb, _ = KIND[kind]
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("srgb", srgb)
    if kind == "normal":
        tex.set_editor_property("flip_green_channel", False)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP if kind == "normal" else unreal.TextureGroup.TEXTUREGROUP_WORLD)


def step_textures():
    items, kinds = [], {}
    for key, t in MAN["textures"].items():
        items.append((t["path"], tex_name(key)))
        kinds[tex_name(key)] = t["kind"]
    # import in batches so the editor stays responsive
    for i in range(0, len(items), 24):
        import_files(items[i:i + 24], TEX)
        log("textures", min(i + 24, len(items)), "/", len(items))
    for name, kind in kinds.items():
        configure_texture(load(TEX + "/" + name), kind)
    save_dir(TEX)
    log("textures ok", len(items))


# ---------------------------------------------------------------------------------------------- master materials
def hlsl(name):
    common = open(os.path.join(HERE, "hlsl", "common.hlsl")).read()
    return common + "\n" + open(os.path.join(HERE, "hlsl", name + ".hlsl")).read()


F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
F2 = unreal.CustomMaterialOutputType.CMOT_FLOAT2
F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3


class Graph:
    def __init__(self, path, blend=unreal.BlendMode.BLEND_OPAQUE, shading=unreal.MaterialShadingModel.MSM_DEFAULT_LIT, two_sided=False, tangent_normal=True, clip=0.5,
                 displacement=0.0):
        folder, name = path.rsplit("/", 1)
        # rebuild in place: deleting the asset would orphan every material instance parented to it
        self.m = eal.load_asset(path) if eal.does_asset_exist(path) else None
        if self.m is not None and not isinstance(self.m, unreal.Material):
            eal.delete_asset(path)  # e.g. a material instance an FBX import left under the same name
            self.m = None
        if self.m is not None:
            mel.delete_all_material_expressions(self.m)
        else:
            self.m = at.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
        self.m.set_editor_property("blend_mode", blend)
        self.m.set_editor_property("shading_model", shading)
        self.m.set_editor_property("two_sided", two_sided)
        self.m.set_editor_property("tangent_space_normal", tangent_normal)
        self.m.set_editor_property("opacity_mask_clip_value", clip)
        self.y = 0
        self.params = {}
        self.ma = None
        if displacement > 0:
            # the Displacement pin is only reachable from Python through Make Material Attributes
            self.m.set_editor_property("use_material_attributes", True)
            self.m.set_editor_property("enable_tessellation", True)
            ds = self.m.get_editor_property("displacement_scaling")
            ds.set_editor_property("magnitude", displacement)
            ds.set_editor_property("center", 0.5)
            self.m.set_editor_property("displacement_scaling", ds)
            # only tessellate where the relief is visible: fade out once it covers fewer than ~2 pixels
            fr = self.m.get_editor_property("displacement_fade_range")
            fr.set_editor_property("start_size_pixels", 6.0)
            fr.set_editor_property("end_size_pixels", 2.0)
            self.m.set_editor_property("displacement_fade_range", fr)
            self.ma = mel.create_material_expression(self.m, unreal.MaterialExpressionMakeMaterialAttributes, 200, 0)
            mel.connect_material_property(self.ma, "", unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)

    def node(self, cls, x=-1400, **props):
        n = mel.create_material_expression(self.m, cls, x, self.y)
        self.y += 90
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(self, name, default=0.0):
        if name not in self.params:
            self.params[name] = self.node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(default))
        return self.params[name]

    def vector(self, name, default=(1, 1, 1, 1)):
        if name not in self.params:
            self.params[name] = self.node(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=unreal.LinearColor(*default))
        return self.params[name]

    def texture(self, name, kind):
        if name not in self.params:
            self.params[name] = self.node(unreal.MaterialExpressionTextureObjectParameter, parameter_name=name,
                                          texture=load(TEX + "/Defaults/" + DEFAULTS[kind]), sampler_type=KIND[kind][2])
        return self.params[name]

    def uv(self, index):
        return self.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=index)

    def custom(self, code, inputs, out_type=F3, outputs=()):
        """inputs: list of (name, expression, output_name). outputs: list of (name, type)."""
        c = self.node(unreal.MaterialExpressionCustom, x=-500)
        c.set_editor_property("code", code)
        c.set_editor_property("output_type", out_type)
        c.set_editor_property("description", "Reclaimed")
        def cin(n):
            x = unreal.CustomInput()
            x.set_editor_property("input_name", n)
            return x

        def cout(n, t):
            x = unreal.CustomOutput()
            x.set_editor_property("output_name", n)
            x.set_editor_property("output_type", t)
            return x
        c.set_editor_property("inputs", [cin(n) for n, _, _ in inputs])
        c.set_editor_property("additional_outputs", [cout(n, t) for n, t in outputs])
        for n, e, out in inputs:
            if not mel.connect_material_expressions(e, out, c, n):
                log("WARN connect failed", n)
        return c

    PIN = {unreal.MaterialProperty.MP_BASE_COLOR: "BaseColor", unreal.MaterialProperty.MP_METALLIC: "Metallic",
           unreal.MaterialProperty.MP_SPECULAR: "Specular", unreal.MaterialProperty.MP_ROUGHNESS: "Roughness",
           unreal.MaterialProperty.MP_NORMAL: "Normal", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION: "AmbientOcclusion",
           unreal.MaterialProperty.MP_OPACITY_MASK: "OpacityMask", unreal.MaterialProperty.MP_EMISSIVE_COLOR: "EmissiveColor",
           unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET: "WorldPositionOffset", unreal.MaterialProperty.MP_SUBSURFACE_COLOR: "SubsurfaceColor"}

    def out(self, expr, name, prop):
        if self.ma is not None:
            pin = prop if isinstance(prop, str) else self.PIN[prop]
            if not mel.connect_material_expressions(expr, name, self.ma, pin):
                log("WARN attribute connect failed", name, pin)
            return
        if not mel.connect_material_property(expr, name, prop):
            log("WARN property connect failed", name, prop)

    def const(self, v):
        return self.node(unreal.MaterialExpressionConstant, r=float(v))

    def finish(self):
        mel.layout_material_expressions(self.m)
        mel.recompile_material(self.m)
        eal.save_loaded_asset(self.m)


def common_inputs(g):
    wp = g.node(unreal.MaterialExpressionWorldPosition)
    return [("WP", wp, ""), ("UV0", g.uv(0), ""), ("CRG", g.uv(2), ""), ("CBA", g.uv(3), ""),
            ("Inst", g.node(unreal.MaterialExpressionPerInstanceCustomData3Vector, data_index=0, const_default_value=unreal.LinearColor(1, 1, 1, 1)), "")]


WEATHER_SCALARS = {"Tile": 2, "RoughMul": 1, "MetalMul": 0, "PlainRough": 0.8, "NormalDepth": 1, "AOStrength": 0.8, "Moss": 0.5, "Grime": 0.7,
                   "MossHeight": 1.2, "GroundY": 0, "WetLevel": -1000, "Rust": 0.5, "UseTex": 1, "UseVColor": 0, "UseInstColor": 0, "AntiTile": 0,
                   "Weather": 0, "CarPaint": 0, "AtlasFlip": 0, "PropMode": 0, "NormalFlipY": 0, "UseMR": 1, "UseNormal": 1, "UVScaleX": 1,
                   "UVScaleY": 1, "UVOffsetX": 0, "UVOffsetY": 0, "AlphaCut": 0.5, "DispScale": 0, "WorldUV": 0, "Patchy": 0, "Damp": 0, "Dust": 0}


def build_weathered(path, masked):
    g = Graph(path, blend=unreal.BlendMode.BLEND_MASKED if masked else unreal.BlendMode.BLEND_OPAQUE)
    ins = common_inputs(g) + [("WN", g.node(unreal.MaterialExpressionVertexNormalWS), "")]
    for t, kind in [("Albedo", "color"), ("Normal", "normal"), ("ARM", "masks"), ("Occ", "masks"), ("MossAlb", "color"), ("MossNrm", "normal"), ("Disp", "masks")]:
        ins.append((t, g.texture(t, kind), ""))
    ins.append(("BaseColor", g.vector("BaseColor"), ""))
    for k, v in WEATHER_SCALARS.items():
        ins.append((k, g.scalar(k, v), ""))
    c = g.custom(hlsl("weathered"), ins, F3, [("Rough", F1), ("Metal", F1), ("AO", F1), ("NormalTS", F3), ("Mask", F1), ("Height", F1)])
    if g.ma is not None:
        g.out(c, "Height", "Displacement")
    g.out(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(c, "Rough", unreal.MaterialProperty.MP_ROUGHNESS)
    g.out(c, "Metal", unreal.MaterialProperty.MP_METALLIC)
    g.out(c, "AO", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    g.out(c, "NormalTS", unreal.MaterialProperty.MP_NORMAL)
    if masked:
        g.out(c, "Mask", unreal.MaterialProperty.MP_OPACITY_MASK)
    g.finish()


def wind_inputs(g):
    return [("OP", g.node(unreal.MaterialExpressionObjectPositionWS), ""), ("WP", g.node(unreal.MaterialExpressionWorldPosition), ""),
            ("LP", g.node(unreal.MaterialExpressionLocalPosition), ""), ("T", g.node(unreal.MaterialExpressionTime), "")]


def axis_length(g, axis):
    v = g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*axis, 0))
    t = g.node(unreal.MaterialExpressionTransform, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
               transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    mel.connect_material_expressions(v, "", t, "")
    ln = g.node(unreal.MaterialExpressionLength)
    mel.connect_material_expressions(t, "", ln, "")
    return ln


def build_foliage(path, bark):
    g = Graph(path, blend=unreal.BlendMode.BLEND_OPAQUE if bark else unreal.BlendMode.BLEND_MASKED,
              shading=unreal.MaterialShadingModel.MSM_DEFAULT_LIT if bark else unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, two_sided=not bark)
    g.m.set_editor_property("max_world_position_offset_displacement", 60.0)
    ins = common_inputs(g) + [("OP", g.node(unreal.MaterialExpressionObjectPositionWS), ""), ("SX", axis_length(g, (1, 0, 0)), ""), ("SY", axis_length(g, (0, 0, 1)), "")]
    for t, kind in [("Albedo", "color"), ("Normal", "normal"), ("RoughTex", "masks")]:
        ins.append((t, g.texture(t, kind), ""))
    ins += [("AlbedoColor", g.vector("AlbedoColor"), ""), ("Tint", g.vector("Tint"), "")]
    for k, v in {"UVScaleX": 1, "UVScaleY": 1, "UVOffsetX": 0, "UVOffsetY": 0, "VineUV": 0, "UseNormal": 0, "UseRough": 0, "AlphaCut": 0.5, "Translucency": 0.5}.items():
        ins.append((k, g.scalar(k, v), ""))
    c = g.custom(hlsl("foliage_ps"), ins, F3, [("NormalTS", F3), ("Rough", F1), ("Mask", F1), ("SSS", F3)])
    g.out(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(c, "NormalTS", unreal.MaterialProperty.MP_NORMAL)
    g.out(c, "Rough", unreal.MaterialProperty.MP_ROUGHNESS)
    g.out(g.const(0.35), "", unreal.MaterialProperty.MP_SPECULAR)
    if not bark:
        g.out(c, "Mask", unreal.MaterialProperty.MP_OPACITY_MASK)
        g.out(c, "SSS", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    w = wind_inputs(g) + [(k, g.scalar(k, v), "") for k, v in {"Hang": 0, "Height": 1, "Bend": 0.06, "Flutter": 0.01}.items()]
    vs = g.custom(hlsl("foliage_vs"), w, F3)
    g.out(vs, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    g.finish()


def build_grass(path):
    g = Graph(path, shading=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    g.m.set_editor_property("max_world_position_offset_displacement", 30.0)
    c = g.custom(hlsl("grass_ps"), common_inputs(g), F3, [("AO", F1), ("SSS", F3)])
    g.out(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(c, "AO", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    g.out(c, "SSS", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    g.out(g.const(0.82), "", unreal.MaterialProperty.MP_ROUGHNESS)
    g.out(g.const(0.3), "", unreal.MaterialProperty.MP_SPECULAR)
    vs = g.custom(hlsl("grass_vs"), wind_inputs(g) + [("UV0", g.uv(0), "")], F3)
    g.out(vs, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    g.finish()


def build_ground(path):
    g = Graph(path, tangent_normal=False)
    ins = [("WP", g.node(unreal.MaterialExpressionWorldPosition), "")]
    for t, kind in [("BaseAlb", "color"), ("BaseNrm", "normal"), ("BaseARM", "masks"), ("GrassAlb", "color"), ("GrassNrm", "normal"),
                    ("DirtAlb", "color"), ("MossAlb", "color"), ("Overgrowth", "data"), ("BaseDisp", "masks")]:
        ins.append((t, g.texture(t, kind), ""))
    ins += [("Tile", g.scalar("Tile", 3), ""), ("GrassAmt", g.scalar("GrassAmt", 1), ""), ("GroundDisp", g.scalar("GroundDisp", 1.2), ""),
            ("T", g.node(unreal.MaterialExpressionTime), "")]
    c = g.custom(hlsl("ground"), ins, F3, [("NormalWS", F3), ("Rough", F1), ("AO", F1), ("Height", F1)])
    if g.ma is not None:
        g.out(c, "Height", "Displacement")
    g.out(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(c, "NormalWS", unreal.MaterialProperty.MP_NORMAL)
    g.out(c, "Rough", unreal.MaterialProperty.MP_ROUGHNESS)
    g.out(c, "AO", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    g.finish()


def build_water(path):
    g = Graph(path, tangent_normal=False)
    ins = [("WP", g.node(unreal.MaterialExpressionWorldPosition), ""), ("T", g.node(unreal.MaterialExpressionTime), ""), ("WaveNrm", g.texture("WaveNrm", "normal"), "")]
    c = g.custom(hlsl("water"), ins, F3, [("NormalWS", F3), ("Rough", F1), ("Spec", F1)])
    g.out(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(c, "NormalWS", unreal.MaterialProperty.MP_NORMAL)
    g.out(c, "Rough", unreal.MaterialProperty.MP_ROUGHNESS)
    g.out(c, "Spec", unreal.MaterialProperty.MP_SPECULAR)
    g.finish()


def build_glass(path):
    g = Graph(path)
    ins = [("WP", g.node(unreal.MaterialExpressionWorldPosition), ""), ("UV0", g.uv(0), ""), ("UV1", g.uv(1), ""), ("CRG", g.uv(2), ""), ("CBA", g.uv(3), ""),
           ("CV", g.node(unreal.MaterialExpressionCameraVectorWS), ""), ("WN", g.node(unreal.MaterialExpressionVertexNormalWS), ""),
           ("InteriorLight", g.scalar("InteriorLight", 0.16), ""),
           ("TimeMul", g.node(unreal.MaterialExpressionCollectionParameter, collection=load("/Game/Reclaimed/UI/MPC_Time"), parameter_name="InteriorMul"), "")]
    c = g.custom(hlsl("glass"), ins, F3, [("Albedo", F3), ("Rough", F1), ("Spec", F1)])
    g.out(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    g.out(c, "Albedo", unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(c, "Rough", unreal.MaterialProperty.MP_ROUGHNESS)
    g.out(c, "Spec", unreal.MaterialProperty.MP_SPECULAR)
    g.finish()


def build_simple_masked(path, hlsl_name, extra, clip, rough, metal=0.0, two_sided=False):
    g = Graph(path, blend=unreal.BlendMode.BLEND_MASKED, two_sided=two_sided, clip=clip)
    ins = common_inputs(g) + [("Tex", g.texture("Tex", "color"), "")] + extra(g)
    c = g.custom(hlsl(hlsl_name), ins, F3, [("Mask", F1)])
    g.out(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(c, "Mask", unreal.MaterialProperty.MP_OPACITY_MASK)
    g.out(g.const(rough), "", unreal.MaterialProperty.MP_ROUGHNESS)
    g.out(g.const(metal), "", unreal.MaterialProperty.MP_METALLIC)
    g.finish()


def build_unlit(path):
    g = Graph(path, shading=unreal.MaterialShadingModel.MSM_UNLIT)
    g.out(g.vector("BaseColor", (0.004, 0.004, 0.004, 1)), "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    g.finish()


def build_prop_glass(path):
    g = Graph(path, blend=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True)
    g.m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    g.out(g.vector("BaseColor", (0.05, 0.05, 0.05, 1)), "", unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(g.scalar("Opacity", 0.35), "", unreal.MaterialProperty.MP_OPACITY)
    g.out(g.scalar("Roughness", 0.08), "", unreal.MaterialProperty.MP_ROUGHNESS)
    g.finish()


def step_materials():
    # recompiling every material while the city is on screen has hung the GPU (TDR); swap to an empty map first
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Engine/Maps/Entry")
    build_weathered(MAT + "/M_Weathered", False)
    build_weathered(MAT + "/M_WeatheredMasked", True)
    build_foliage(MAT + "/M_Foliage", False)
    build_foliage(MAT + "/M_Bark", True)
    build_grass(MAT + "/M_Grass")
    build_ground(MAT + "/M_Ground")
    build_water(MAT + "/M_Water")
    build_glass(MAT + "/M_Glass")
    build_simple_masked(MAT + "/M_Marking", "marking", lambda g: [], 0.35, 0.75)
    build_simple_masked(MAT + "/M_Litter", "litter", lambda g: [("Cell", g.node(unreal.MaterialExpressionPerInstanceCustomData, data_index=3), "")], 0.5, 0.9, two_sided=True)
    cage = "float4 c = Texture2DSample(Tex, TexSampler, UV0);\nMask = c.a;\nreturn c.rgb;"
    with open(os.path.join(HERE, "hlsl", "cage.hlsl"), "w") as f:
        f.write(cage)
    build_simple_masked(MAT + "/M_Cage", "cage", lambda g: [], 0.5, 0.65, 0.4, two_sided=True)
    build_unlit(MAT + "/M_Unlit")
    build_prop_glass(MAT + "/M_PropGlass")
    log("materials ok")


# ---------------------------------------------------------------------------------------------- material instances
def step_instances():
    tex_kind = {tex_name(k): v["kind"] for k, v in MAN["textures"].items()}
    n = 0
    for mid, spec in MAN["materials"].items():
        parent = load(MAT + "/" + spec["parent"])
        if parent is None:
            log("WARN missing parent", spec["parent"])
            continue
        path = MI + "/MI_" + mid
        mi = load(path)
        if mi is None:
            mi = at.create_asset("MI_" + mid, MI, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, parent)
        mel.clear_all_material_instance_parameters(mi)
        for k, v in spec["scalars"].items():
            mel.set_material_instance_scalar_parameter_value(mi, k, float(v))
        for k, v in spec["vectors"].items():
            mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*[float(x) for x in v]))
        for k, key in spec["textures"].items():
            if not key:
                continue
            t = load(TEX + "/" + tex_name(key))
            if t is None:
                log("WARN missing texture", key)
                continue
            mel.set_material_instance_texture_parameter_value(mi, k, t)
        over = mi.get_editor_property("base_property_overrides")
        over.set_editor_property("override_two_sided", True)
        over.set_editor_property("two_sided", bool(spec.get("two_sided")))
        mi.set_editor_property("base_property_overrides", over)
        mel.update_material_instance(mi)
        n += 1
    save_dir(MI)
    log("material instances ok", n)


# ---------------------------------------------------------------------------------------------- meshes
def make_pipeline(name, nanite):
    path = BASE + "/Pipelines/" + name
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    p = eal.duplicate_asset("/Interchange/Pipelines/DefaultGLTFAssetsPipeline", path)
    cm = p.get_editor_property("common_meshes_properties")
    cm.set_editor_property("use_full_precision_u_vs", True)
    cm.set_editor_property("recompute_normals", False)
    cm.set_editor_property("recompute_tangents", True)
    cm.set_editor_property("use_mikk_t_space", True)
    cm.set_editor_property("remove_degenerates", True)
    mp = p.get_editor_property("mesh_pipeline")
    mp.set_editor_property("build_nanite", nanite)
    mp.set_editor_property("generate_lightmap_u_vs", False)
    mp.set_editor_property("collision", False)
    mt = p.get_editor_property("material_pipeline")
    mt.set_editor_property("import_materials", False)
    mt.get_editor_property("texture_pipeline").set_editor_property("import_textures", False)
    p.set_editor_property("asset_type_sub_folders", False)
    p.set_editor_property("scene_name_sub_folder", False)
    eal.save_loaded_asset(p)
    return unreal.SoftObjectPath(path + "." + name)


def import_glb(path, dest, pipeline):
    mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
    src = unreal.InterchangeManager.create_source_data(path)
    params = unreal.ImportAssetParameters()
    params.is_automated = True
    params.replace_existing = True
    params.override_pipelines = [pipeline]
    return mgr.import_asset(dest, src, params)


def step_meshes(which="all"):
    p_nanite = make_pipeline("P_MeshNanite", True)
    p_plain = make_pipeline("P_MeshPlain", False)
    if which in ("all", "statics"):
        d = os.path.join(EXPORT, "meshes", "statics")
        for f in sorted(os.listdir(d)):
            import_glb(os.path.join(d, f), MESH + "/Statics", p_nanite)
            log("imported", f)
        save_dir(MESH + "/Statics")
    if which in ("all", "templates"):
        d = os.path.join(EXPORT, "meshes", "templates")
        for name, t in MAN["templates"].items():
            f = os.path.join(d, name + ".glb")
            if not os.path.exists(f):
                continue
            if load(MESH + "/Props/" + t["mesh"]) is not None and which != "templates":
                continue
            import_glb(f, MESH + "/Props", p_nanite if t.get("nanite") else p_plain)
            log("imported", name)
        save_dir(MESH + "/Props")
    log("meshes ok")


# ---------------------------------------------------------------------------------------------- assign
def assign(mesh, slots_hint=None):
    changed = False
    mats = mesh.get_editor_property("static_materials")
    for i, sm in enumerate(mats):
        slot = str(sm.material_slot_name)
        # material ids are renumbered when the bake adds materials, so the manifest's slot list wins over the
        # (possibly stale) slot name baked into an already imported mesh
        mi = load(MI + "/MI_" + slots_hint[i]) if slots_hint and i < len(slots_hint) else None
        if mi is None:
            mi = load(MI + "/MI_" + slot)
        if mi is None:
            log("WARN no material for slot", mesh.get_name(), slot)
            continue
        if sm.material_interface != mi:
            mesh.set_material(i, mi)
            changed = True
    return changed


def step_assign():
    n = 0
    for s in MAN["statics"]:
        m = load(MESH + "/Statics/" + s["mesh"])
        if m is None:
            log("WARN missing static", s["mesh"])
            continue
        assign(m, [s["material"]])
        n += 1
    for name, t in MAN["templates"].items():
        m = load(MESH + "/Props/" + t["mesh"])
        if m is None:
            log("WARN missing template mesh", t["mesh"])
            continue
        assign(m, t["slots"])
        if t.get("plant") or name.startswith("tree_"):
            ns = m.get_editor_property("nanite_settings")
            if ns.enabled and ns.shape_preservation != unreal.NaniteShapePreservation.PRESERVE_AREA:
                ns.shape_preservation = unreal.NaniteShapePreservation.PRESERVE_AREA
                m.set_editor_property("nanite_settings", ns)
        n += 1
    save_dir(MESH)
    log("assigned", n)


def step_glass():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Engine/Maps/Entry")
    build_glass(MAT + "/M_Glass")
    log("glass ok")


STEPS = {"glass": step_glass, "defaults": step_defaults, "textures": step_textures, "materials": step_materials, "instances": step_instances,
         "meshes": step_meshes, "assign": step_assign}

if __name__ == "__main__":
    args = sys.argv[1:] or ["all"]
    if args[0] == "all":
        for s in ["defaults", "textures", "materials", "instances", "meshes", "assign"]:
            STEPS[s]()
    elif args[0] == "meshes":
        step_meshes(args[1] if len(args) > 1 else "all")
    else:
        for s in args:
            STEPS[s]()

"""Imports the CC0 clutter scans (tools/ue/clutter.py) and scatters them in the city (runs inside the editor).

usage (through tools/ue/uerun.py):  ue_clutter.py [import|place|all]
"""
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", "..", "ue_export", "clutter"))
DEST = "/Game/Reclaimed/Clutter"
MAP = "/Game/Reclaimed/Maps/City"
TAG = "reclaimed"

eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary

with open(os.path.join(SRC, "placements.json")) as _f:
    PLACE = json.load(_f)


def log(*a):
    unreal.log("[reclaimed] " + " ".join(str(x) for x in a))
    print(*a)


def pipeline():
    path = "/Game/Reclaimed/Pipelines/P_Clutter"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    p = eal.duplicate_asset("/Interchange/Pipelines/DefaultGLTFAssetsPipeline", path)
    cm = p.get_editor_property("common_meshes_properties")
    cm.set_editor_property("force_all_mesh_as_type", unreal.InterchangeForceMeshType.IFMT_STATIC_MESH)
    mp = p.get_editor_property("mesh_pipeline")
    mp.set_editor_property("build_nanite", True)
    mp.set_editor_property("generate_lightmap_u_vs", False)
    mp.set_editor_property("collision", True)
    mp.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    p.set_editor_property("asset_type_sub_folders", False)
    eal.save_loaded_asset(p)
    return unreal.SoftObjectPath(path + ".P_Clutter")


def step_import():
    les.load_level("/Engine/Maps/Entry")
    pipe = pipeline()
    mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
    for mid in PLACE:
        f = os.path.join(SRC, mid, mid + ".gltf")
        if not os.path.exists(f):
            log("WARN missing", f)
            continue
        params = unreal.ImportAssetParameters()
        params.is_automated = True
        params.replace_existing = True
        params.override_pipelines = [pipe]
        mgr.import_asset(DEST + "/" + mid, unreal.InterchangeManager.create_source_data(f), params)
        log("imported", mid)
    eal.save_directory(DEST, only_if_is_dirty=True, recursive=True)


def find_mesh(mid):
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    for a in reg.get_assets_by_path(DEST + "/" + mid, recursive=True):
        if str(a.asset_class_path.asset_name) == "StaticMesh":
            return a.get_asset()
    return None


def add_hism(actor):
    handles = sds.k2_gather_subobject_data_for_instance(actor)
    params = unreal.AddNewSubobjectParams()
    params.set_editor_property("parent_handle", handles[0])
    params.set_editor_property("new_class", unreal.HierarchicalInstancedStaticMeshComponent)
    handle, reason = sds.add_new_subobject(params)
    return SDL.get_object(SDL.get_data(handle))


def step_place():
    if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name().startswith(MAP):
        les.load_level(MAP)
    for a in eas.get_all_level_actors():
        if "g:clutter" in [str(t) for t in a.tags]:
            eas.destroy_actor(a)
    total = 0
    for mid, items in PLACE.items():
        mesh = find_mesh(mid)
        if mesh is None or not items:
            log("WARN no mesh", mid)
            continue
        bb = mesh.get_bounding_box()
        a = eas.spawn_actor_from_class(unreal.Actor, unreal.Vector(0, 0, 0))
        a.tags = [TAG, "g:clutter"]
        a.set_folder_path("City/Clutter")
        a.set_actor_label("Clutter_" + mid)
        c = add_hism(a)
        c.set_mobility(unreal.ComponentMobility.STATIC)
        c.set_static_mesh(mesh)
        c.set_collision_profile_name("BlockAll")
        c.set_cull_distances(12000, 15000)
        xs = []
        for x, y, z, roll, yaw in items:
            t = unreal.Transform()
            lift = 0.0
            if roll:
                lift = max(abs(bb.min.y), abs(bb.max.y))
            lift -= bb.min.z if not roll else 0.0
            t.translation = unreal.Vector(x, y, z + lift)
            t.rotation = unreal.Rotator(roll, 0.0, yaw).quaternion()
            t.scale3d = unreal.Vector(1, 1, 1)
            xs.append(t)
        c.add_instances(xs, False, True)
        total += len(xs)
    les.save_current_level()
    log("clutter placed", total)


def step_materials():
    """glTF material instances come in without textures: rebuild them on M_Weathered (prop mode)."""
    mel = unreal.MaterialEditingLibrary
    at = unreal.AssetToolsHelpers.get_asset_tools()
    parent = eal.load_asset("/Game/Reclaimed/Materials/M_Weathered")
    moss_a = eal.load_asset("/Game/Reclaimed/Textures/T_concrete_moss_D")
    moss_n = eal.load_asset("/Game/Reclaimed/Textures/T_concrete_moss_N")
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    for mid in PLACE:
        assets = reg.get_assets_by_path(DEST + "/" + mid, recursive=True)
        tex = {}
        has_ao = False
        for a in assets:
            if str(a.asset_class_path.asset_name) != "Texture2D":
                continue
            n = str(a.asset_name).lower()
            t = a.get_asset()
            if "_nor" in n:
                tex["Normal"] = t
                t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                t.set_editor_property("srgb", False)
            elif "diff" in n or "color" in n or "albedo" in n:
                tex["Albedo"] = t
            elif "_arm" in n or "rough" in n or "metal" in n:
                tex["ARM"] = t
                has_ao = "_arm" in n
                t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
                t.set_editor_property("srgb", False)
        mesh = find_mesh(mid)
        if mesh is None:
            continue
        flip = tex.get("Normal") is not None and not tex["Normal"].get_editor_property("flip_green_channel")
        path = DEST + "/" + mid + "/MI_" + mid
        mi = eal.load_asset(path) if eal.does_asset_exist(path) else at.create_asset("MI_" + mid, DEST + "/" + mid, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, parent)
        mel.clear_all_material_instance_parameters(mi)
        for k, v in {"PropMode": 1, "UseTex": 1 if "Albedo" in tex else 0, "UseMR": 1 if "ARM" in tex else 0, "UseNormal": 1 if "Normal" in tex else 0,
                     "NormalFlipY": 1 if flip else 0, "AOStrength": 1 if has_ao else 0, "RoughMul": 1, "MetalMul": 1,
                     "Weather": 1, "Moss": 0.25, "Grime": 0.5, "MossHeight": 0.4, "GroundY": 0, "WetLevel": -1000}.items():
            mel.set_material_instance_scalar_parameter_value(mi, k, float(v))
        for k, t in tex.items():
            mel.set_material_instance_texture_parameter_value(mi, k, t)
        if has_ao:
            mel.set_material_instance_texture_parameter_value(mi, "Occ", tex["ARM"])
        mel.set_material_instance_texture_parameter_value(mi, "MossAlb", moss_a)
        mel.set_material_instance_texture_parameter_value(mi, "MossNrm", moss_n)
        over = mi.get_editor_property("base_property_overrides")
        over.set_editor_property("override_two_sided", True)
        over.set_editor_property("two_sided", True)
        mi.set_editor_property("base_property_overrides", over)
        mel.update_material_instance(mi)
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, mi)
        log("material", mid, sorted(tex), "flip" if flip else "")
    eal.save_directory(DEST, only_if_is_dirty=True, recursive=True)


args = sys.argv[1:] or ["all"]
if args[0] in ("all", "import"):
    step_import()
if args[0] in ("all", "materials"):
    step_materials()
if args[0] in ("all", "place"):
    step_place()

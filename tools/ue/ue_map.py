"""Imports the city field map (tools/ue/make_map.py) and builds the HUD map material: M_Map (UI domain, hlsl/map.hlsl)
with MI_Minimap (round, heading-up) and MI_BigMap (whole sheet). Run on any map; it switches to Entry for the
material work. Player / base / objective markers come from MPC_Map (written by the director, bp/map_fns.py).
usage: uerun.py tools/ue/ue_map.py"""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal  # noqa: E402
import ue_import as U  # noqa: E402

U = importlib.reload(U)
eal = unreal.EditorAssetLibrary
UI = "/Game/Reclaimed/UI"
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()
if not world.startswith("/Engine/Maps/Entry"):
    les.save_current_level()
    les.load_level("/Engine/Maps/Entry")

t = unreal.AssetImportTask()
t.filename = os.path.join(U.ROOT if hasattr(U, "ROOT") else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."), "ue_export", "map", "city_map.png")
t.destination_path = UI
t.destination_name = "T_CityMap"
t.automated = True
t.replace_existing = True
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
tex = eal.load_asset(UI + "/T_CityMap")
tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
tex.set_editor_property("never_stream", True)
tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
eal.save_loaded_asset(tex)

# player / base / objective markers live in a parameter collection the director writes every frame
mpc_path = UI + "/MPC_Map"
mpc = eal.load_asset(mpc_path) if eal.does_asset_exist(mpc_path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
    "MPC_Map", UI, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
vps = []
for n, dv in (("Ply", (0.5, 0.5, 0, 0)), ("Base", (0, 0, 0, 0)), ("O0", (0, 0, 0, 0)), ("O1", (0, 0, 0, 0)), ("O2", (0, 0, 0, 0)), ("O3", (0, 0, 0, 0))):
    vp = unreal.CollectionVectorParameter()
    vp.set_editor_property("parameter_name", n)
    vp.set_editor_property("default_value", unreal.LinearColor(*dv))
    vps.append(vp)
mpc.set_editor_property("vector_parameters", vps)
eal.save_loaded_asset(mpc)


def coll(g, name):
    return g.node(unreal.MaterialExpressionCollectionParameter, collection=mpc, parameter_name=name)


g = U.Graph(UI + "/M_Map", blend=unreal.BlendMode.BLEND_TRANSLUCENT, shading=unreal.MaterialShadingModel.MSM_UNLIT)
g.m.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
mp = g.node(unreal.MaterialExpressionTextureObjectParameter, parameter_name="Map", texture=tex)
ins = [("UV", g.uv(0), ""), ("Map", mp, ""), ("Mode", g.scalar("Mode", 0.0), ""), ("Ply", coll(g, "Ply"), ""),
       ("Base", coll(g, "Base"), ""), ("T", g.node(unreal.MaterialExpressionTime), "")]
for i in range(4):
    ins.append(("O%d" % i, coll(g, "O%d" % i), ""))  # w = marker kind
c = g.custom(U.hlsl("map"), ins, U.F3, [("Alpha", unreal.CustomMaterialOutputType.CMOT_FLOAT1)])
g.out(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
g.out(c, "Alpha", unreal.MaterialProperty.MP_OPACITY)
g.finish()

mel = unreal.MaterialEditingLibrary
for name, mode in (("MI_Minimap", 0.0), ("MI_BigMap", 1.0)):
    path = UI + "/" + name
    mi = eal.load_asset(path) if eal.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, UI, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, g.m)
    mel.set_material_instance_scalar_parameter_value(mi, "Mode", mode)
    eal.save_loaded_asset(mi)
les.load_level("/Game/Reclaimed/Maps/City")
U.log("map material ok")

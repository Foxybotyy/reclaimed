"""Look fixes (2026-11-09): rebuilds M_Water (hlsl/water.hlsl: duckweed broken into fine fronds, olive instead of neon)
and M_Glass (hlsl/glass.hlsl: darker rooms by day so windows stop reading as white cards, a darker glass with a softer
reflection, pale edges where a broken pane meets its hole); imports the painted lily pad texture (lily_texture.py) over
T_gen_lily and turns the lily materials' translucency down (sun through the pads washed them pale); dulls the window shards.
Materials are recompiled on the empty Entry map (recompiling with the city on screen once hung the GPU), then City is
reopened. usage: python tools/ue/uerun.py <absolute path to this file>"""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unreal  # noqa: E402
import ue_import as U  # noqa: E402

U = importlib.reload(U)
eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
les.save_current_level()
les.load_level("/Engine/Maps/Entry")
U.build_water(U.MAT + "/M_Water")
U.build_glass(U.MAT + "/M_Glass")
for m in ("M_Water", "M_Glass"):
    eal.save_asset(U.MAT + "/" + m, False)

t = unreal.AssetImportTask()
t.filename = os.path.join(ROOT, "ue_export", "textures", "T_gen_lily.png")
t.destination_path = "/Game/Reclaimed/Textures"
t.destination_name = "T_gen_lily"
t.automated = True
t.replace_existing = True
t.save = True
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
for n in ("MI_M032_lily", "MI_M039_lily", "MI_M047_lily"):
    mi = unreal.load_object(None, "/Game/Reclaimed/Materials/Instances/%s.%s" % (n, n))
    unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "Translucency", 0.06)
    unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "Flutter", 0.0)
    unreal.MaterialEditingLibrary.update_material_instance(mi)
    eal.save_loaded_asset(mi, False)
# the jagged shards left in the windows of walk-in buildings: a near-mirror opaque surface reflected the sky and the
# opposite wall as solid white; a softer, darker sheen reads as dirty glass
sh = unreal.load_object(None, "/Game/Reclaimed/Materials/Instances/MI_M013_shards.MI_M013_shards")
unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(sh, "RoughMul", 0.3)
unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(sh, "BaseColor", unreal.LinearColor(0.55, 0.6, 0.6, 1.0))
unreal.MaterialEditingLibrary.update_material_instance(sh)
eal.save_loaded_asset(sh, False)
les.load_level("/Game/Reclaimed/Maps/City")
print("looks ok", flush=True)

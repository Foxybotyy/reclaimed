"""Finisher setup in the editor: creates BP_FinTicker (an empty actor whose tick drives BP_GameDirector.FinisherTick; its graph
is written by bp/finisher.py), places one in the open level with the finisher camera (a CameraActor tagged fincam, 55 deg),
and sets the director's FinChance. Order: ue_finisher_anims.py, this, bp/finisher.py, bp/dog.py.
usage: python tools/ue/uerun.py <absolute path to this file> [chance]"""
import sys

import unreal

eal = unreal.EditorAssetLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
DST = "/Game/Reclaimed/Blueprints"
NAME = "BP_FinTicker"
chance = float(sys.argv[1]) if len(sys.argv) > 1 else 0.75

path = DST + "/" + NAME
if not eal.does_asset_exist(path):
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", unreal.Actor)
    unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, DST, unreal.Blueprint, f)
    eal.save_asset(path, False)
cls = unreal.EditorAssetLibrary.load_blueprint_class(path)

acts = EAS.get_all_level_actors()
if not [a for a in acts if a.get_class() == cls]:
    t = EAS.spawn_actor_from_class(cls, unreal.Vector(0, 0, 500))
    t.set_actor_label("FinTicker")
if not [a for a in acts if "fincam" in [str(x) for x in a.tags]]:
    cam = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 600))
    cam.set_actor_label("FinCam")
    cam.tags = ["fincam"]
    cc = cam.get_component_by_class(unreal.CameraComponent)
    cc.set_editor_property("field_of_view", 55.0)
    cc.set_editor_property("constrain_aspect_ratio", False)

dcls = unreal.EditorAssetLibrary.load_blueprint_class(DST + "/BP_GameDirector")
cdo = unreal.get_default_object(dcls)
try:
    cdo.set_editor_property("FinChance", chance)
    eal.save_asset(DST + "/BP_GameDirector", False)
except Exception as e:
    print("FinChance not there yet (run bp/finisher.py, then this again):", e)
for a in EAS.get_all_level_actors():
    if a.get_class() == dcls:
        try:
            a.set_editor_property("FinChance", chance)
        except Exception:
            pass
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
print("finisher setup ok", chance, flush=True)

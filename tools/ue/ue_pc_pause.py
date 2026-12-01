"""The home screen pauses the game; a paused player controller stops updating its camera, so the home page showed the
view from the world origin (the hero 76 m away down an alley) instead of BP_MenuStage's camera. PC_Sandbox now ticks
fully while paused. usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
P = "/Game/Blueprints/PC_Sandbox"
cdo = unreal.get_default_object(eal.load_blueprint_class(P))
cdo.set_editor_property("should_perform_full_tick_when_paused", True)
eal.save_asset(P, False)
print("pc full tick when paused", cdo.get_editor_property("should_perform_full_tick_when_paused"), flush=True)

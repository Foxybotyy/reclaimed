"""BP_GameDirector ticks after physics and animation (TG_PostUpdateWork): GunAlign, FPPlace and the weapon light place things
at the hero's hands, and ticking before the character moved left the gun a frame behind the hand while walking.
usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
P = "/Game/Reclaimed/Blueprints/BP_GameDirector"
cdo = unreal.get_default_object(eal.load_blueprint_class(P))
t = cdo.get_editor_property("primary_actor_tick")
t.set_editor_property("tick_group", unreal.TickingGroup.TG_POST_UPDATE_WORK)
cdo.set_editor_property("primary_actor_tick", t)
eal.save_asset(P, False)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
print("director tick", cdo.get_editor_property("primary_actor_tick").get_editor_property("tick_group"), flush=True)

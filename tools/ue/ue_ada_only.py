"""No custom heroes (2026-11-09, at the user's request): the six AI-generated heroes and the MetaHuman Ada are taken out of
the game (their files stay in /Game/Reclaimed/Heroes, /Game/Reclaimed/Characters and ue_export/heroes). The player and
the home screen stage use the Game Animation Sample's own Quinn (BP_Quinn, the UE5 female mannequin, Epic's own clean
retarget). Later the same night the cleaned stylized_human (Theo, hero_clean / hero_rig / ue_heroes) became the one
survivor in place of Quinn; the user found him not clean, so the MetaHuman Ada (BP_Heroine) is the survivor again. The Survivors button is hidden (bp/home.py Refresh) and the hero index
clamps to the list (LoadProfile), so an old profile that picked Juno still loads Quinn.
usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
D = "/Game/Reclaimed/Blueprints/BP_GameDirector"
cdo = unreal.get_default_object(eal.load_blueprint_class(D))
cdo.set_editor_property("HeroClasses", [eal.load_blueprint_class("/Game/Reclaimed/Characters/BP_Heroine")])
cdo.set_editor_property("HeroNames", ["ADA REYES"])
cdo.set_editor_property("HeroBios", ["Paramedic. Stayed behind when the city emptied, and kept a map of everyone she could not reach."])
ports = cdo.get_editor_property("HeroPortraits")
cdo.set_editor_property("HeroPortraits", list(ports)[:1])
cdo.set_editor_property("HeroIdx", 0)
print("saved", eal.save_asset(D, False), [c.get_name() for c in cdo.get_editor_property("HeroClasses")], flush=True)

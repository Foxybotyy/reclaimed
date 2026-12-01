"""Home screen and Survivors screen, part 1 (assets and data; widgets: ue_home_ui.py, logic: bp/home.py):
- portraits (hero_portrait_blender.py) as UI textures T_<id>_Portrait,
- the director's hero data: HeroClasses (BP_Hero_*), HeroPortraits, HeroNames, HeroBios, MenuClips (0 idle loop, 1-3 glances,
  4 the pick gesture), MenuStageClass, StageLoc / StageYaw,
- BP_ReclaimedSave gets Hero (the pick, also kept on its own in slot "reclaimed_profile") and Kills,
- empty WBP_Home and WBP_Survivors.
usage: python tools/ue/uerun.py <absolute path to this file>"""
import os

import unreal

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
eal = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
BEL = unreal.BlueprintEditorLibrary
DIRECTOR = "/Game/Reclaimed/Blueprints/BP_GameDirector"
SAVE = "/Game/Reclaimed/Blueprints/BP_ReclaimedSave"
UI = "/Game/Reclaimed/UI"
HEROES = [
    ("blond_fighter", "WREN CALLOWAY", "Canal scavenger. Ran supplies by boat until the water turned on her."),
    ("black_fighter", "NIA OKAFOR", "Former paramedic. A machete for the dead, a med kit for the living."),
    ("anime_girl", "JUNO \"STATIC\" PARK", "Radio kid. Heard the relay's signal first and never stopped listening."),
    ("man_fighter", "COLE REYES", "Ex-firefighter. Took a blade off a museum wall and never looked back."),
    ("hero6", "MARA KESTREL", "Rooftop runner. Knows every fire escape from the harbour to the tower."),
    ("desert_survivalist", "SAHAR IDRIS", "Field medic from the dust towns. Walked three hundred miles to get here."),
]
CLIPS = ["/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Neutral_Stand_Idle_Loop",
         "/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Neutral_Stand_Idle_Break_v01",
         "/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Neutral_Stand_Idle_Break_v03",
         "/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Neutral_Stand_Idle_Break_v05",
         "/Game/Characters/UEFN_Mannequin/Animations/LookAtPOI/LookAtPOI_test_relaxed_gesture_come_on_in"]
STAGE_LOC = unreal.Vector(7600.0, 1950.0, 15.0)
STAGE_YAW = 180.0

if unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
    raise SystemExit("stop PIE first")

# portraits
portraits = []
for mid, _, _ in HEROES:
    folder = "/Game/Reclaimed/Heroes/" + mid
    t = unreal.AssetImportTask()
    t.filename = os.path.join(ROOT, "ue_export", "heroes", mid, "portrait.png")
    t.destination_path = folder
    t.destination_name = "T_%s_Portrait" % mid
    t.automated = True
    t.replace_existing = True
    t.save = False
    AT.import_asset_tasks([t])
    tx = eal.load_asset("%s/T_%s_Portrait" % (folder, mid))
    tx.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tx.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tx.set_editor_property("never_stream", True)
    eal.save_asset(tx.get_path_name().split(".")[0], only_if_is_dirty=False)
    portraits.append(tx)


def var(bp, name, pin):
    if name not in [str(n) for n in BEL.list_member_variable_names(bp)]:
        if not BEL.add_member_variable(bp, name, pin):
            raise RuntimeError("could not add " + name)


d = eal.load_asset(DIRECTOR)
var(d, "HeroClasses", BEL.get_array_type(BEL.get_class_reference_type(unreal.Actor)))
var(d, "HeroPortraits", BEL.get_array_type(BEL.get_object_reference_type(unreal.Texture2D)))
var(d, "HeroNames", BEL.get_array_type(BEL.get_basic_type_by_name("string")))
var(d, "HeroBios", BEL.get_array_type(BEL.get_basic_type_by_name("string")))
var(d, "MenuClips", BEL.get_array_type(BEL.get_object_reference_type(unreal.AnimSequence)))
var(d, "MenuStageClass", BEL.get_class_reference_type(unreal.Actor))
var(d, "MenuStage", BEL.get_object_reference_type(unreal.Actor))
var(d, "StageLoc", BEL.get_struct_type(unreal.Vector.static_struct()))
var(d, "StageYaw", BEL.get_basic_type_by_name("real"))
BEL.compile_blueprint(d)
cdo = unreal.get_default_object(eal.load_blueprint_class(DIRECTOR))
cdo.set_editor_property("HeroClasses", [eal.load_blueprint_class("/Game/Reclaimed/Heroes/%s/BP_Hero_%s" % (m, m)) for m, _, _ in HEROES])
cdo.set_editor_property("HeroPortraits", portraits)
cdo.set_editor_property("HeroNames", [n for _, n, _ in HEROES])
cdo.set_editor_property("HeroBios", [b for _, _, b in HEROES])
cdo.set_editor_property("MenuClips", [eal.load_asset(p) for p in CLIPS])
cdo.set_editor_property("MenuStageClass", eal.load_blueprint_class("/Game/Reclaimed/Heroes/BP_MenuStage"))
cdo.set_editor_property("StageLoc", STAGE_LOC)
cdo.set_editor_property("StageYaw", STAGE_YAW)
BEL.compile_blueprint(d)
eal.save_asset(DIRECTOR, only_if_is_dirty=False)
print("director data", len(cdo.get_editor_property("HeroClasses")), "heroes,", len(cdo.get_editor_property("MenuClips")), "clips")

s = eal.load_asset(SAVE)
var(s, "Hero", BEL.get_basic_type_by_name("int"))
var(s, "Kills", BEL.get_basic_type_by_name("int"))
BEL.compile_blueprint(s)
eal.save_asset(SAVE, only_if_is_dirty=False)

for name in ("WBP_Home", "WBP_Survivors"):
    path = "%s/%s" % (UI, name)
    if not eal.does_asset_exist(path):
        f = unreal.WidgetBlueprintFactory()
        f.set_editor_property("parent_class", unreal.UserWidget)
        AT.create_asset(name, UI, unreal.WidgetBlueprint, f)
        eal.save_asset(path, only_if_is_dirty=False)
    print("widget", name, eal.does_asset_exist(path))
print("home setup ok")

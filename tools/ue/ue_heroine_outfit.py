"""The heroine's survivor outfit: the sample's magenta shirt read as an office worker, and its contrasting lining showed
as a thin white line down the front that looked like a seam glitch. MI_Heroine_Shirt recolours fabric and lining
to one dark olive. (The sample ships only the skeleton of the casual sneakers, so she keeps the flats.)
usage: python tools/ue/uerun.py tools/ue/ue_heroine_outfit.py"""
import unreal

eal = unreal.EditorAssetLibrary
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
L = unreal.MaterialEditingLibrary
HERO = "/Game/Reclaimed/Characters/BP_Heroine"
MI = "/Game/Reclaimed/Characters/MI_Heroine_Shirt"
OLIVE = unreal.LinearColor(0.040, 0.050, 0.030, 1.0)

bp = eal.load_asset(HERO)
comps = {}
for h in sds.k2_gather_subobject_data_for_blueprint(bp):
    o = SDL.get_object(SDL.get_data(h))
    if isinstance(o, unreal.SkeletalMeshComponent):
        comps[o.get_name().replace("_GEN_VARIABLE", "")] = o

torso = comps["Torso"]
base = torso.get_material(0)
print("torso material", base.get_path_name(), base.get_class().get_name())
if not eal.does_asset_exist(MI):
    unreal.AssetToolsHelpers.get_asset_tools().create_asset("MI_Heroine_Shirt", "/Game/Reclaimed/Characters", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
mi = eal.load_asset(MI)
if mi != base:
    L.set_material_instance_parent(mi, base)
for p in ("diffuse_color_1", "diffuse_color_2", "B_diffuse_color_1", "C_color"):
    L.set_material_instance_vector_parameter_value(mi, p, OLIVE)
L.update_material_instance(mi)
eal.save_loaded_asset(mi, False)
torso.set_editor_property("override_materials", [mi])

# hidden in first person (bp/first_person.py)
for h in sds.k2_gather_subobject_data_for_blueprint(bp):
    o = SDL.get_object(SDL.get_data(h))
    n = o.get_name().replace("_GEN_VARIABLE", "")
    if n in ("Face", "Hair", "Eyebrows", "Eyelashes", "Fuzz", "Mustache", "Beard"):
        o.set_editor_property("component_tags", ["head"])
    elif n in ("Legs", "Feet"):
        o.set_editor_property("component_tags", ["legs"])

unreal.BlueprintEditorLibrary.compile_blueprint(bp)
eal.save_asset(HERO, only_if_is_dirty=False)
print("outfit ok")

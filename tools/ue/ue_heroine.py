"""The heroine: Ada (Fab "MetaHumans" sample, copied into /Game/MetaHumans/Ada) on the Game Animation Sample's
MetaHuman visual-override rig. BP_Heroine is a copy of BP_Kellan (its Body runs ABP_GenericRetarget, which copies the
player pawn's motion-matched pose) with every mesh and groom swapped for Ada's; it is added to GM_Sandbox's visual
overrides and made the default (DDCvar.VisualOverride).
usage: python tools/ue/uerun.py tools/ue/ue_heroine.py"""
import os
import re

import unreal

eal = unreal.EditorAssetLibrary
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
DST = "/Game/Reclaimed/Characters/BP_Heroine"
ENGINE_INI = os.path.join(unreal.Paths.project_config_dir(), "DefaultEngine.ini")


def components(bp):
    out = {}
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        o = SDL.get_object(SDL.get_data(h))
        if isinstance(o, unreal.ActorComponent):
            out[o.get_name().replace("_GEN_VARIABLE", "")] = o
    return out


if not eal.does_asset_exist(DST):
    eal.duplicate_asset("/Game/MetaHumans/Kellan/BP_Kellan", DST)
bp = eal.load_asset(DST)
mine, ada = components(bp), components(eal.load_asset("/Game/MetaHumans/Ada/BP_Ada"))
for name, comp in mine.items():
    src = ada.get(name)
    if isinstance(comp, unreal.SkeletalMeshComponent) and src is not None:
        comp.set_editor_property("skeletal_mesh_asset", src.get_editor_property("skeletal_mesh_asset"))
        comp.set_editor_property("override_materials", src.get_editor_property("override_materials"))
    elif isinstance(comp, unreal.GroomComponent):
        # Kellan's beard and moustache have no counterpart on Ada: those come across as empty grooms
        for prop in ("groom_asset", "binding_asset"):
            comp.set_editor_property(prop, src.get_editor_property(prop) if src is not None else None)
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
eal.save_asset(DST, only_if_is_dirty=False)

gm_cls = eal.load_blueprint_class("/Game/Blueprints/GM_Sandbox")
gm = unreal.get_default_object(gm_cls)
overrides = list(gm.get_editor_property("VisualOverrides_Soft"))
path = DST + ".BP_Heroine_C"
if path not in [o.get_path_name() for o in overrides]:
    overrides.append(eal.load_blueprint_class(DST))
    gm.set_editor_property("VisualOverrides_Soft", overrides)
    eal.save_asset("/Game/Blueprints/GM_Sandbox", only_if_is_dirty=False)
    overrides = list(gm.get_editor_property("VisualOverrides_Soft"))
index = [o.get_path_name() for o in overrides].index(path)

with open(ENGINE_INI, encoding="utf-8") as f:
    ini = f.read()
ini = re.sub(r'(Name="DDCvar\.VisualOverride",ToolTip="",DefaultValueFloat=0\.000000,DefaultValueInt=)-?\d+', r"\g<1>%d" % index, ini)
with open(ENGINE_INI, "w", encoding="utf-8") as f:
    f.write(ini)
unreal.SystemLibrary.execute_console_command(None, "DDCvar.VisualOverride %d" % index)
print("heroine ready, visual override index", index)

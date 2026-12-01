"""Ada (BP_Heroine): the peach-fuzz groom (face and neck down) showed as a gold grid over her face on the home screen stage,
where she is a child actor of BP_MenuStage. It is invisible at play distance, so it is turned off.
usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eal = unreal.EditorAssetLibrary
SDL = unreal.SubobjectDataBlueprintFunctionLibrary
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
P = "/Game/Reclaimed/Characters/BP_Heroine"
bp = eal.load_asset(P)
seen = []
for h in sds.k2_gather_subobject_data_for_blueprint(bp):
    d = SDL.get_data(h)
    o = SDL.get_object(d)
    n = str(SDL.get_variable_name(d))
    if isinstance(o, unreal.GroomComponent):
        seen.append(n)
        if "fuzz" in n.lower():
            o.set_editor_property("visible", False)
            o.set_editor_property("hidden_in_game", True)
            print("hidden", n, flush=True)
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
print("grooms", sorted(set(seen)), "saved", eal.save_asset(P, False), flush=True)

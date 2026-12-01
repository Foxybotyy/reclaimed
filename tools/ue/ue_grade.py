"""Look pass (2026-11-11): the night volume keeps a little sky light in shadow (alleys were pitch black) and the day volume gets a
gentle grade (a touch more contrast and colour). Values only; run with the City map open and PIE stopped.
usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

if unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
    raise SystemExit("stop PIE first")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
NIGHT = dict(auto_exposure_bias=3.9, lumen_skylight_leaking=0.25)
DAY = dict(color_contrast=unreal.Vector4(1.06, 1.06, 1.06, 1.0), color_saturation=unreal.Vector4(1.08, 1.08, 1.08, 1.0))
for a in eas.get_all_level_actors():
    if isinstance(a, unreal.PostProcessVolume):
        tags = [str(t) for t in a.tags]
        vals = NIGHT if "nightpp" in tags else DAY if "g:lighting" in tags else None
        if vals:
            s = a.get_editor_property("settings")
            for k, v in vals.items():
                s.set_editor_property("override_" + k, True)
                s.set_editor_property(k, v)
            a.set_editor_property("settings", s)
            print("set", a.get_actor_label(), list(vals))
print("dirty maps", [p.get_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()])
print("saved", unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level())

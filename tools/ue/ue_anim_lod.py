"""Animation update-rate optimisation on every zombie and dog mesh (URO: far or small meshes animate at a lower rate) and
only ticking poses when rendered. usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
n = 0
for a in eas.get_all_level_actors():
    if "dog" in [str(t) for t in a.tags]:
        for m in a.get_components_by_class(unreal.SkeletalMeshComponent):
            m.set_editor_property("enable_update_rate_optimizations", True)
            m.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
            n += 1
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
print("anim lod on", n, "meshes", flush=True)

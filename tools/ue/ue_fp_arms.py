"""Spawns FP_Arms (tag fparms), the first-person arms mannequin the director drives (bp/fp_arms.py), and saves the level.
usage: python tools/ue/uerun.py <absolute path to this file>"""
import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for x in eas.get_all_level_actors():
    if "fparms" in [str(t) for t in x.tags]:
        eas.destroy_actor(x)
a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, -5000))
a.tags = ["reclaimed", "g:gameplay", "fparms"]
a.set_actor_label("FP_Arms")
a.set_folder_path("Gameplay/Guns")
c = a.skeletal_mesh_component
c.set_mobility(unreal.ComponentMobility.MOVABLE)
c.set_skeletal_mesh_asset(unreal.load_object(None, "/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin.SKM_UEFN_Mannequin"))
c.set_material(0, unreal.load_object(None, "/Game/Characters/UEFN_Mannequin/Materials/MI_UEFN_Mannequin_CMC.MI_UEFN_Mannequin_CMC"))
c.set_collision_profile_name("NoCollision")
c.set_cast_shadow(False)
c.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
a.set_actor_hidden_in_game(True)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()

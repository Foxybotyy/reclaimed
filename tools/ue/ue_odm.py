"""Spawns the two ODM gear cables (thin dark cylinders, tags odml / odmr, hidden until a hook is out) into the City map.
usage: python tools/ue/uerun.py tools/ue/ue_odm.py"""
import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in eas.get_all_level_actors():
    if any(str(t) in ("odml", "odmr") for t in a.tags):
        eas.destroy_actor(a)
cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
mat = unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for tag in ("odml", "odmr"):
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, -5000))
    a.tags = ["reclaimed", "g:gameplay", tag]
    a.set_actor_label("ODM_Cable_" + tag[-1].upper())
    a.set_folder_path("Gameplay/ODM")
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(cyl)
    c.set_collision_profile_name("NoCollision")
    c.set_cast_shadow(False)
    c.set_material(0, mat)
    c.set_vector_parameter_value_on_materials("Color", unreal.Vector(0.02, 0.02, 0.02))
    a.set_actor_hidden_in_game(True)
    a.set_actor_scale3d(unreal.Vector(0.014, 0.014, 1.0))
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
print("odm cables spawned")

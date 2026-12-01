"""Weapons: the Lyra pistol / rifle meshes and the Blender knife (ue_export/weapons/knife.glb, knife_blender.py) placed
hidden in the level (tags gunp / gunr / knife) for the director to attach to the heroine's hand.
The equip / fire / reload logic is tools/ue/bp/guns.py.
usage: python tools/ue/uerun.py tools/ue/ue_weapons.py"""
import os

import unreal

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
# the upper-body clips play as dynamic montages straight from tools/ue/bp/guns.py; drop the montage assets an earlier
# version of this script made (Python could not set their slot)
if eal.does_directory_exist("/Game/Reclaimed/Anims/Montages"):
    eal.delete_directory("/Game/Reclaimed/Anims/Montages")
for a in eas.get_all_level_actors():
    if any(str(t) in ("gunp", "gunr") for t in a.tags):
        eas.destroy_actor(a)
# Lyra's guns are oversized for the heroine (pistol 24 cm, rifle 97 cm long): scale to a ~17.5 cm compact pistol and ~75 cm
# carbine (GunAlign only moves and turns the actors, so the scale stays)
for tag, mesh, scale in (("gunp", "/Game/Weapons/Pistol/Mesh/SK_Pistol", 0.72), ("gunr", "/Game/Weapons/Rifle/Mesh/SK_Rifle", 0.78)):
    a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, -5000))
    a.tags = ["reclaimed", "g:gameplay", tag]
    a.set_actor_label("Gun_" + tag)
    a.set_folder_path("Gameplay/Guns")
    c = a.skeletal_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_skeletal_mesh_asset(eal.load_asset(mesh))
    c.set_collision_profile_name("NoCollision")
    a.set_actor_hidden_in_game(True)
    a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
# Lyra's guns are bright white: gunmetal suits a ruined city
for mi_path in ("/Game/Weapons/Pistol/Materials/MI_Weapon_Pistol", "/Game/Weapons/Rifle/Materials/MI_Weapon_Rifle"):
    mi = eal.load_asset(mi_path)
    unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mi, "Team.WeaponTint", unreal.LinearColor(0.055, 0.057, 0.062, 1.0))
    unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mi, "Text_Color_01", unreal.LinearColor(0.12, 0.115, 0.1, 1.0))
    unreal.MaterialEditingLibrary.update_material_instance(mi)
    eal.save_loaded_asset(mi, False)
# the knife: import the Blender model, place it like the guns
task = unreal.AssetImportTask()
task.set_editor_property("filename", os.path.join(ROOT, "ue_export", "weapons", "knife.glb"))
task.set_editor_property("destination_path", "/Game/Reclaimed/Weapons")
task.set_editor_property("automated", True)
task.set_editor_property("replace_existing", True)
task.set_editor_property("save", True)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
knife = next(eal.load_asset(p) for p in task.get_editor_property("imported_object_paths") if isinstance(eal.load_asset(p), unreal.StaticMesh))
for a in eas.get_all_level_actors():
    if "knife" in [str(t) for t in a.tags]:
        eas.destroy_actor(a)
k = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, -5000))
k.tags = ["reclaimed", "g:gameplay", "knife"]
k.set_actor_label("Knife")
k.set_folder_path("Gameplay/Guns")
k.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
k.static_mesh_component.set_static_mesh(knife)
k.static_mesh_component.set_collision_profile_name("NoCollision")
k.set_actor_hidden_in_game(True)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
print("guns and knife placed", knife.get_path_name())

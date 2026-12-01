"""Unreal side of tools/ue/open_map.py: the visible ramp out of the harbour basin (its collider comes from the manifest).
Rebuild first: uerun ue_build_level.py colliders, uerun ue_build_level.py instances barrier.
usage: python tools/ue/uerun.py tools/ue/ue_open_map.py"""
import unreal

eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
LABEL = "BasinRamp"

for a in eas.get_all_level_actors():
    if a.get_actor_label() == LABEL:
        eas.destroy_actor(a)
a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(31965, -5000, -818), unreal.Rotator(0, -30, 0))
a.set_actor_label(LABEL)
a.set_folder_path("City/Collision")
c = a.static_mesh_component
c.set_mobility(unreal.ComponentMobility.MOVABLE)
c.set_static_mesh(eal.load_asset("/Engine/BasicShapes/Cube"))
c.set_collision_profile_name("NoCollision")
c.set_mobility(unreal.ComponentMobility.STATIC)
a.set_actor_scale3d(unreal.Vector(9.4, 10.0, 1.0))
# the quay's concrete: borrow the material from any statics actor that uses it
mat = None
for b in eas.get_all_level_actors():
    if isinstance(b, unreal.StaticMeshActor) and b.static_mesh_component.static_mesh:
        for m in b.static_mesh_component.get_materials():
            if m and "quay" in m.get_name().lower():
                mat = m
                break
    if mat:
        break
print("ramp material", mat.get_name() if mat else None)
if mat:
    c.set_material(0, mat)
les.save_current_level()
print("ramp saved")

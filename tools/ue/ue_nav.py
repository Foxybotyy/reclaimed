"""Navigation for the zombies and dogs: one NavMeshBoundsVolume over the explorable city at street and subway level (not the
roofs), then a navigation build. bp/dog.py's Move asks it for paths, so they walk round buildings and through doorways.
usage: python tools/ue/uerun.py <absolute path to this file> [place|build|info]"""
import json
import os
import sys

import unreal

ROOT = r"C:/Users/badfo/OneDrive/Documents/unclaimed"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def place():
    with open(os.path.join(ROOT, "ue_export", "manifest.json")) as f:
        b = json.load(f)["markers"]["bounds"]
    for a in eas.get_all_level_actors():
        if "navbounds" in [str(t) for t in a.tags]:
            eas.destroy_actor(a)
    # Godot metres (x, z) are Unreal (x, y) * 100; the subway is about 5 m down, nothing walkable is wanted above 15 m
    x0, x1, y0, y1 = b["x0"] * 100, b["x1"] * 100, b["z0"] * 100, b["z1"] * 100
    z0, z1 = -900.0, 1500.0
    v = eas.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    v.tags = ["reclaimed", "g:gameplay", "navbounds"]
    v.set_actor_label("NavBounds_City")
    v.set_folder_path("Gameplay/Navigation")
    # a NavMeshBoundsVolume brush is 200 units on a side at scale 1
    v.set_actor_scale3d(unreal.Vector((x1 - x0) / 200.0, (y1 - y0) / 200.0, (z1 - z0) / 200.0))
    print("bounds", v.get_actor_location(), v.get_actor_scale3d())
    les.save_current_level()


def build():
    unreal.SystemLibrary.execute_console_command(world(), "RebuildNavigation")
    print("rebuild requested")


def info():
    nav = unreal.NavigationSystemV1.get_navigation_system(world())
    rn = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "RecastNavMesh"]
    print("navsys", nav is not None, "recast", [a.get_actor_label() for a in rn])
    p = unreal.NavigationSystemV1.find_path_to_location_synchronously(world(), unreal.Vector(7000, 1950, 10), unreal.Vector(7000, 6000, 10))
    print("test path", p and len(p.get_editor_property("path_points")), p and round(p.get_path_length()))


{"place": place, "build": build, "info": info}[sys.argv[1] if len(sys.argv) > 1 else "info"]()

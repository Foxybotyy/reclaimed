"""Plays through the objectives inside a running PIE session (aims the player at each target and
runs the director's FindTarget / Interact, the same path the E key takes). usage: pie_test.py <step>"""
import math
import sys

import unreal

world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
GS = unreal.GameplayStatics
pawn = GS.get_player_pawn(world, 0)
pc = GS.get_player_controller(world, 0)
director = [a for a in GS.get_all_actors_of_class(world, unreal.Actor) if a.get_class().get_name().startswith("BP_GameDirector")][0]


def state():
    return {k: director.get_editor_property(k) for k in ("Stage", "Found", "TargetKind", "EndShown")}


def aim_at(actor, dx=150.0, dy=0.0, height=60.0):
    loc = actor.get_actor_location()
    # stand next to the object and look at it
    pos = unreal.Vector(loc.x + dx, loc.y + dy, loc.z + height)
    pawn.set_actor_location(pos, False, True)
    d = loc - (pos + unreal.Vector(0, 0, 65))  # eye height above the capsule centre
    yaw = math.degrees(math.atan2(d.y, d.x))
    pitch = math.degrees(math.atan2(d.z + 25.0, math.hypot(d.x, d.y)))
    pc.set_control_rotation(unreal.Rotator(0.0, pitch, yaw))


step = sys.argv[1] if len(sys.argv) > 1 else "state"
if step == "aim":
    tag = sys.argv[2]
    idx = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    dx = float(sys.argv[4]) if len(sys.argv) > 4 else 150.0
    dy = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0
    actors = GS.get_all_actors_with_tag(world, tag)
    aim_at(actors[idx], dx, dy)
    print("aimed", tag, idx, actors[idx].get_actor_location())
elif step == "use":
    director.call_method("FindTarget")
    print("before", state())
    if director.get_editor_property("TargetKind") > 0:
        director.call_method("Interact")
    print("after", state())
else:
    print(state())

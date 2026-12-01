"""Sets up one gameplay shot for the video autopilot (bp/demo.py) on BP_GameDirector's class defaults, or switches it off.
usage: python tools/ue/uerun.py tools/ue/cine/apply_shot.py <shot name> | off
Shots live in tools/ue/cine/shots.json: key points (UE cm) joined by navmesh paths into DemoPath, plus hour, weapon, jog,
camera offset / pitch, spawn time / count / wolves, first-person fights, flashlight. 'off' restores normal play (DemoShot 0,
FinChance 0.75)."""
import json
import sys
import unreal

eal = unreal.EditorAssetLibrary
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
NS = unreal.NavigationSystemV1
cdo = unreal.get_default_object(eal.load_blueprint_class("/Game/Reclaimed/Blueprints/BP_GameDirector"))
name = sys.argv[1]
if name == "off":
    cdo.set_editor_property("DemoShot", 0)
    cdo.set_editor_property("FinChance", 0.75)
    cdo.set_editor_property("DemoPath", [])
    print("demo off")
    raise SystemExit
shots = json.load(open(r"C:/Users/badfo/OneDrive/Documents/unclaimed/tools/ue/cine/shots.json"))
drones = json.load(open(r"C:/Users/badfo/OneDrive/Documents/unclaimed/tools/ue/cine/drones.json"))
if name in drones:
    # drone shots: Ada waits out of sight inside building 16; only the hour matters
    s = {"keys": [[9750, 2900]], "hour": drones[name].get("hour", 16.0), "weapon": 0, "hold": 9999.0, "clearR": 3000}
else:
    s = shots[name]


def nav(p):
    q = NS.project_point_to_navigation(w, unreal.Vector(p[0], p[1], p[2] if len(p) > 2 else 40), None, None, unreal.Vector(300, 300, 250))
    if q is None:
        raise RuntimeError("off the navmesh: %s" % (p,))
    return q


keys = [nav(p) for p in s["keys"]]
path = [keys[0]]
for a, b in zip(keys, keys[1:]):
    r = NS.find_path_to_location_synchronously(w, a, b)
    if r is None or not r.path_points:
        raise RuntimeError("no path %s -> %s" % (a, b))
    if r.is_partial():
        print("warning: partial path", a, b)
    for v in r.path_points[1:]:
        path.append(v)
# split long legs so the camera turns gradually
dense = [path[0]]
for v in path[1:]:
    a = dense[-1]
    d = (v - a).length()
    n = max(1, int(d // 600))
    for k in range(1, n + 1):
        dense.append(a + (v - a) * (k / n))
cdo.set_editor_property("DemoPath", dense)
first = dense[1] - dense[0] if len(dense) > 1 else unreal.Vector(1, 0, 0)
yaw = s.get("startYaw", unreal.MathLibrary.make_rot_from_x(first).yaw + s.get("yawOff", 0.0))
for k, v in (("DemoShot", 1), ("DemoHour", float(s.get("hour", 11.0))), ("DemoWeapon", int(s.get("weapon", 1))),
             ("DemoYawOff", float(s.get("yawOff", 0.0))), ("DemoPitch", float(s.get("pitch", -8.0))), ("DemoStartYaw", float(yaw)),
             ("DemoJog", bool(s.get("jog", False))), ("DemoHold", float(s.get("hold", 4.0))), ("DemoSpawnT", float(s.get("spawnT", 0.0))),
             ("DemoSpawnN", int(s.get("spawnN", 0))), ("DemoDogs", bool(s.get("dogs", False))), ("DemoFPFight", bool(s.get("fpFight", True))),
             ("DemoLight", bool(s.get("light", False))), ("DemoCamSpd", float(s.get("camSpd", 1.6))), ("FinChance", float(s.get("finChance", 0.0))), ("DemoClearR", float(s.get("clearR", 0.0))), ("DemoFightR", float(s.get("fightR", 0.0))), ("DemoSpawnD", float(s.get("spawnD", 0.0))), ("DemoFPAll", bool(s.get("fpAll", False))), ("DemoShootR", float(s.get("shootR", 0.0))), ("DemoFast", bool(s.get("fast", False)))):
    cdo.set_editor_property(k, v)
L = sum((b - a).length() for a, b in zip(dense, dense[1:])) / 100
print("shot", name, "points", len(dense), "route m", round(L), "start", dense[0], "yaw", round(yaw))

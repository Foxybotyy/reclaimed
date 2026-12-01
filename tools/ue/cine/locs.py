"""Navmesh check for the video's locations: projects each point (metres, Godot x / z = UE x / y) to the navmesh and finds a
path from the start; prints the snapped point, path length and whether it is partial."""
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
NS = unreal.NavigationSystemV1
L = {"start": (70, 19.5), "wh_door_s": (74, 328), "wh_in": (74, 300), "wh_in2": (40, 290), "wh_side_door": (15, 284),
     "yard_mid": (0, 340), "rail": (0, 395), "chimney": (-200, 364), "water_tower": (200, 345), "hall_w": (-220, 290),
     "park_pond": (-405, 135), "playground": (-345, 20), "glasshouse": (-425, 215), "park_road": (-297, 100),
     "harbour_quay": (380, 150), "harbour_wh": (420, 200), "cranes": (350, 120), "quay_road": (300, 50),
     "canal_n": (0, -64), "canal_s": (0, -36), "canal_stairs": (-60, -50), "north_q": (-300, -122), "north_q2": (-420, -122), "north_ns": (-354, -150), "scrap": (250, -120), "scrap2": (280, -150),
     "allot": (0, -165), "allot_track": (-175, -160), "avenue": (-2, 120), "subway": (-2, 60)}
st = NS.project_point_to_navigation(w, unreal.Vector(7000, 1950, 40), None, None, unreal.Vector(300, 300, 300))
for k, (x, y) in L.items():
    p = NS.project_point_to_navigation(w, unreal.Vector(x * 100, y * 100, 50), None, None, unreal.Vector(800, 800, 900))
    if p is None:
        print("LOC", k, "OFF NAV"); continue
    r = NS.find_path_to_location_synchronously(w, st, p)
    ok = r is not None and r.path_points
    print("LOC", k, "at %.0f %.0f z %.1f" % (p.x / 100, p.y / 100, p.z / 100), "path %s m" % (round(r.get_path_length() / 100) if ok else None), "PARTIAL" if ok and r.is_partial() else "")

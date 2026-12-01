"""Which walk-in buildings connect to the street on the navmesh: for each manifest 'enterable' box, a nav path from a street
point outside to the ground-floor centre. Writes ue_export/cine/enterable.json (connected ones with their path)."""
import json
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
NS = unreal.NavigationSystemV1
man = json.load(open(r"C:/Users/badfo/OneDrive/Documents/unclaimed/ue_export/manifest.json"))
out = []
for i, b in enumerate(man["markers"]["enterable"]):
    (x0, y0, z0), (x1, y1, z1) = b["min"], b["max"]
    c = unreal.Vector((x0 + x1) / 2, (y0 + y1) / 2, 40)
    inside = NS.project_point_to_navigation(w, c, None, None, unreal.Vector(400, 400, 80))
    if inside is None:
        continue
    best = None
    for o in (unreal.Vector(x0 - 900, c.y, 40), unreal.Vector(x1 + 900, c.y, 40), unreal.Vector(c.x, y0 - 900, 40), unreal.Vector(c.x, y1 + 900, 40)):
        st = NS.project_point_to_navigation(w, o, None, None, unreal.Vector(400, 400, 200))
        if st is None:
            continue
        p = NS.find_path_to_location_synchronously(w, st, inside)
        if p is None or not p.path_points or p.is_partial():
            continue
        L = p.get_path_length()
        if best is None or L < best[0]:
            best = (L, [v.to_tuple() for v in p.path_points])
    if best and best[0] < 6000:
        out.append({"i": i, "min": b["min"], "max": b["max"], "len": round(best[0]), "path": best[1]})
json.dump(out, open(r"C:/Users/badfo/OneDrive/Documents/unclaimed/ue_export/cine/enterable.json", "w"))
print("connected", len(out), "of", len(man["markers"]["enterable"]), [(o["i"], o["min"][:2], o["len"]) for o in out])

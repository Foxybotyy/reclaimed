"""Height survey of the City map for planning camera flights: a downward trace every 4 m over the map frame
(x -490..510 m, y -200..425 m). Writes ue_export/cine/heights.json (grid of top surface heights in cm).
usage: python tools/ue/uerun.py tools/ue/cine/survey.py"""
import json, os
import unreal
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
STEP = 400
xs = list(range(-49000, 51001, STEP))
ys = list(range(-20000, 42501, STEP))
H = []
for y in ys:
    row = []
    for x in xs:
        hit = unreal.SystemLibrary.line_trace_single(w, unreal.Vector(x, y, 30000), unreal.Vector(x, y, -3000), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        row.append(round(hit.to_tuple()[4].z) if hit and hit.to_tuple()[0] else -3000)
    H.append(row)
ps = [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a, unreal.PlayerStart)]
out = r"C:/Users/badfo/OneDrive/Documents/unclaimed/ue_export/cine"
os.makedirs(out, exist_ok=True)
json.dump({"step": STEP, "x0": xs[0], "y0": ys[0], "H": H, "playerstart": [p.get_actor_location().to_tuple() for p in ps]}, open(out + "/heights.json", "w"))
print("survey", len(xs), len(ys), "starts", [p.get_actor_location() for p in ps])

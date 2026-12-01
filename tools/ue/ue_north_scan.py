"""Part 1 of the north district (tools/ue/north.py is part 2): lists the city's solid buildings (their tall collider
and the architecture actors inside it) and the sizes of the prop templates, into ue_export/north/scan.json.
usage: python tools/ue/uerun.py tools/ue/ue_north_scan.py"""
import json
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "ue_export", "north", "scan.json")
MAN = json.load(open(os.path.join(HERE, "..", "..", "ue_export", "manifest.json"), encoding="utf-8"))
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh]
parts = []
for a in actors:
    o, x = a.get_actor_bounds(False)
    if abs(x.x) < 20000 and "North_" not in a.get_actor_label() and "g:north" not in [str(t) for t in a.tags]:
        parts.append({"path": a.get_path_name(), "x": o.x, "y": o.y, "z": o.z, "ex": x.x, "ey": x.y, "ez": x.z})
out = {"parts": parts, "props": {}}
for k, p in MAN["placements"].items():
    if k.startswith(("f_", "grass_", "hang_", "ivy_")):
        continue
    m = unreal.load_asset("/Game/Reclaimed/Meshes/Props/" + MAN["templates"][p["template"]]["mesh"])
    if m:
        b = m.get_bounds()
        out["props"][k] = {"o": [b.origin.x, b.origin.y, b.origin.z], "e": [b.box_extent.x, b.box_extent.y, b.box_extent.z]}
json.dump(out, open(OUT, "w"))
print("parts", len(parts))

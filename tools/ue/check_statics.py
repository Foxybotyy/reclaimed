"""Checks every architecture mesh in UE against its source glb (bounds within 10%) and flags misnamed chunk assets
(static_NN). Run after any statics import: a stale mesh shows up as a building with no walls and its props floating.
Fix with: node tools/ue/split_statics.mjs <chunk> ... ; python tools/ue/uerun.py tools/ue/ue_import_split.py
usage: python tools/ue/uerun.py tools/ue/check_statics.py"""
import json
import os
import struct

import unreal

EXPORT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ue_export", "meshes", "statics"))
bad, chunks = [], set()
for f in sorted(os.listdir(EXPORT)):
    b = open(os.path.join(EXPORT, f), "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    for node in j["nodes"]:
        if "mesh" not in node:
            continue
        mn, mx = [1e9] * 3, [-1e9] * 3
        for p in j["meshes"][node["mesh"]]["primitives"]:
            a = j["accessors"][p["attributes"]["POSITION"]]
            mn = [min(u, v) for u, v in zip(mn, a["min"])]
            mx = [max(u, v) for u, v in zip(mx, a["max"])]
        m = unreal.load_asset("/Game/Reclaimed/Meshes/Statics/" + node["name"])
        if m is None:
            bad.append(node["name"]); chunks.add(f[:-4]); continue
        e = m.get_bounds().box_extent
        src = [(mx[0] - mn[0]) * 50, (mx[2] - mn[2]) * 50, (mx[1] - mn[1]) * 50]  # glTF y-up m -> UE z-up cm
        if any(s > 1 and not 0.9 < u / s < 1.1 for u, s in zip((e.x, e.y, e.z), src)):
            bad.append(node["name"]); chunks.add(f[:-4])
odd = [str(a) for a in unreal.EditorAssetLibrary.list_assets("/Game/Reclaimed/Meshes/Statics", recursive=False) if os.path.basename(str(a)).startswith("static_")]
print("stale meshes", len(bad), bad[:20], "chunks", sorted(chunks), "misnamed", odd)

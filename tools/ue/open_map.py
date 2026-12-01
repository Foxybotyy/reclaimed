"""Opens the map (run after export_ue.mjs, before rebuilding colliders; safe to run twice). Patches ue_export:
- removes the 3 m walls capping both canal walkways at x = +-186 m and their road barriers (also gone from
  citygen props.js): they sealed off all the ground north of the canal that the map shows;
- replaces the 3 m invisible box over the barricade at the avenue's south end with one collider per barrier, 1 m high
  (the climb was going over the box, far above the concrete);
- adds a ramp from the harbour basin bed up to the canal bed at the canal mouth: the basin was a pit with no way out.
usage: python tools/ue/open_map.py   (then uerun tools/ue/ue_open_map.py)"""
import json

MAN = "ue_export/manifest.json"
RAMP = {"loc": [31965, -5000, -818], "q": [0, 0.258819, 0, 0.965926], "ext": [470, 500, 50]}
m = json.load(open(MAN, encoding="utf-8"))
before = len(m["colliders"])
m["colliders"] = [c for c in m["colliders"] if not (abs(abs(c["loc"][0]) - 18600) < 5 and c["ext"][0] == 30 and c["ext"][2] == 150 and c["ext"][1] in (300, 350))]
if RAMP not in m["colliders"]:
    m["colliders"].append(RAMP)
d = json.load(open("ue_export/instances/barrier.json", encoding="utf-8"))
wall = [c for c in m["colliders"] if c["loc"] == [0, 14450, 150] and c["ext"] == [1300, 150, 150]]
if wall:
    m["colliders"].remove(wall[0])
    for i in range(d["n"]):
        r = d["data"][i * 14:(i + 1) * 14]
        if abs(r[0]) < 1300 and 14300 < r[1] < 14500:
            m["colliders"].append({"loc": [r[0], r[1], 50], "q": r[3:7], "ext": [110, 35, 50]})
json.dump(m, open(MAN, "w", encoding="utf-8"), separators=(",", ":"))
print("colliders", before, "->", len(m["colliders"]))

p = "ue_export/instances/barrier.json"
d = json.load(open(p, encoding="utf-8"))
data, keep = d["data"], []
for i in range(d["n"]):
    row = data[i * 14:(i + 1) * 14]
    if not (abs(abs(row[0]) - 18600) < 120 and (-6900 < row[1] < -6000 or -4000 < row[1] < -3200)):
        keep += row
print("barriers", d["n"], "->", len(keep) // 14)
d["n"], d["data"] = len(keep) // 14, keep
json.dump(d, open(p, "w", encoding="utf-8"), separators=(",", ":"))

"""The north ground: the area between the canal and the map's north edge, which the citygen layout left empty. Generates
ue_export/north/ (ue_north.py builds it in Unreal, make_map.py draws it):
- North Quarter (west): overgrown streets lined with copies of real city buildings: facades, interiors, furniture,
  loot and colliders. No building is re-baked, so the rest of the city stays exactly as it is.
- Scrapyard (east): a fenced yard of wrecks, stacked cars, tyres, crates, drums.
- Allotments (behind the Relay Camp row): garden plots gone wild either side of a dirt track.
Run ue_north_scan.py first. Colliders go into manifest.json (flagged "north", replaced on re-runs), so afterwards run
ue_build_level.py colliders. usage: python tools/ue/north.py"""
import json
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
EXP = os.path.join(ROOT, "ue_export")
OUT = os.path.join(EXP, "north")
man = json.load(open(os.path.join(EXP, "manifest.json"), encoding="utf-8"))
scan = json.load(open(os.path.join(OUT, "scan.json"), encoding="utf-8"))
rng = random.Random(41)

Y_EDGE = -6880  # the north canal walkway ends here
WEST = (-48400, -19600)
EAST = (19600, 31200)
TOP = -18600
ROAD_EW = (-12800, -11600)
ROADS_NS = [(-36000, -34800), (-22800, -21600)]
TRACK = (-18000, -17100)
PARK = (-34800, -17100, -28800, -12800)
ALLOT = (-18600, -14500, 18600, TOP)

INST = {}
COLL = []
LOOT = []
CLONES = []
FOOT = []  # footprints, for the map and to keep scatter out


def load_inst(key):
    d = json.load(open(os.path.join(EXP, "instances", key + ".json"), encoding="utf-8"))
    return np.asarray(d["data"], np.float64).reshape(-1, 14)


SAMPLES = {}


def sample(key):
    if key not in SAMPLES:
        SAMPLES[key] = load_inst(key)
    return SAMPLES[key]


def qz(deg):
    a = math.radians(deg) / 2
    return (0.0, 0.0, math.sin(a), math.cos(a))


def qmul(a, b):
    return [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
            a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
            a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
            a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]]


def rot2(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def add(key, x, y, yaw=None, dz=0.0, scale=1.0, src=None):
    """an instance of the template, oriented and tinted like a random one in the city, at x, y"""
    s = sample(key)
    low = s[np.abs(s[:, 2]) < 40]  # not the ones on roofs or floors
    s = low if len(low) else s
    r = s[rng.randrange(len(s))] if src is None else src
    yaw = rng.uniform(0, 360) if yaw is None else yaw
    q = qmul(qz(yaw), r[3:7])
    row = [x, y, float(r[2]) + dz] + q + [float(r[7]) * scale, float(r[8]) * scale, float(r[9]) * scale] + [float(v) for v in r[10:14]]
    INST.setdefault(key, []).append(row)
    return row


def box(x, y, z, ex, ey, ez, yaw=0.0):
    c = {"loc": [round(x, 1), round(y, 1), round(z, 1)], "q": [round(v, 5) for v in qz(yaw)], "ext": [ex, ey, ez], "north": True}
    COLL.append(c)
    return c


# ------------------------------------------------------------------------------------------------ source buildings
COLLIDERS = [c for c in man["colliders"] if not c.get("north")]
parts = scan["parts"]
groups = {}
for p in parts:
    lo, hi = min(p["ex"], p["ey"]), max(p["ex"], p["ey"])
    if p["ez"] < 300 or lo < 600 or lo > 2200 or hi > 4700:
        continue
    groups.setdefault((round(p["x"] / 300), round(p["y"] / 300), round(p["ex"] / 300), round(p["ey"] / 300)), []).append(p)
SOURCES = []
for k, g in sorted(groups.items(), key=lambda kv: -max(p["ex"] * p["ey"] for p in kv[1])):
    if len(g) < 3:
        continue
    x = sum(p["x"] for p in g) / len(g)
    y = sum(p["y"] for p in g) / len(g)
    ex = max(p["ex"] for p in g)
    ey = max(p["ey"] for p in g)
    # whole buildings: every part inside this rectangle; solid rows and the walk-in buildings among them are separate actors
    inside = [p for p in parts if abs(p["x"] - x) < ex + 40 and abs(p["y"] - y) < ey + 40 and p["ex"] < ex + 150 and p["ey"] < ey + 150 and p["ez"] > 2]
    top = max(p["z"] + p["ez"] for p in inside)
    # a part that reaches well beyond the rectangle but covers its middle belongs to something bigger
    around = [p for p in parts if abs(p["x"] - x) < p["ex"] and abs(p["y"] - y) < p["ey"] and (p["ex"] > ex + 150 or p["ey"] > ey + 150) and p["ex"] < 20000 and p["ez"] > 150]
    if around or not 600 < top < 6600 or len(inside) < 3 or not (-30000 < x < 34000 and -3000 < y < 42000):
        continue
    if any(abs(x - s_["x"]) < s_["ex"] + ex and abs(y - s_["y"]) < s_["ey"] + ey for s_ in SOURCES):
        continue
    SOURCES.append({"x": x, "y": y, "ex": ex, "ey": ey, "top": top, "parts": [p["path"] for p in inside], "boxes": [(p["x"], p["y"], p["z"], p["ex"], p["ey"], p["ez"]) for p in inside]})
# their outer walls are in meshes outside the rectangle: the copy would show its furniture hanging in the open
OPEN_SIDED = {(50, 31)}
SOURCES = [s_ for s_ in SOURCES if (round(s_["ex"] * 2 / 100), round(s_["ey"] * 2 / 100)) not in OPEN_SIDED]
SOURCES.sort(key=lambda s: (s["x"], s["y"]))
print("source buildings", len(SOURCES), sorted((round(x["ex"] * 2 / 100), round(x["ey"] * 2 / 100), round(x["top"] / 100)) for x in SOURCES))

KEEP = ("ac", "shutter", "fe", "wallLamp", "hang_", "ivy_", "f_", "dish", "antenna", "tank", "duct", "secLight", "cage")
inst_keys = [k for k in man["placements"] if k.startswith(KEEP) and man["placements"][k].get("n", 0)]
ALL = {k: load_inst(k) for k in inst_keys}
loot_all = man["markers"]["loot"]


def clone(src, cx, cy, yaw):
    """a copy of a source building centred at cx, cy and turned by yaw (a multiple of 90)"""
    def tr(x, y):
        dx, dy = rot2(x - src["x"], y - src["y"], yaw)
        return cx + dx, cy + dy
    CLONES.append({"parts": src["parts"], "yaw": yaw, "x": tr(0.0, 0.0)[0], "y": tr(0.0, 0.0)[1]})
    pad = 60
    bx = np.asarray(src["boxes"], np.float64)

    def on_a_part(px, py, pz):  # a copied mesh is there: without one the prop would float, the collider be an invisible wall
        return bool(((np.abs(px - bx[:, 0]) < bx[:, 3] + pad) & (np.abs(py - bx[:, 1]) < bx[:, 4] + pad) & (np.abs(pz - bx[:, 2]) < bx[:, 5] + 120)).any())

    for k, arr in ALL.items():
        m = (np.abs(arr[:, 0] - src["x"]) < src["ex"] + pad) & (np.abs(arr[:, 1] - src["y"]) < src["ey"] + pad) & (arr[:, 2] < src["top"] + 200)
        for r in arr[m]:
            if not on_a_part(r[0], r[1], r[2]):
                continue
            x, y = tr(r[0], r[1])
            INST.setdefault(k, []).append([x, y, float(r[2])] + qmul(qz(yaw), r[3:7]) + [float(v) for v in r[7:14]])
    for c in COLLIDERS:
        l, e = c["loc"], c["ext"]
        if abs(l[0] - src["x"]) < src["ex"] + pad and abs(l[1] - src["y"]) < src["ey"] + pad and l[2] + e[2] > 5 and e[0] < src["ex"] + 300 and e[1] < src["ey"] + 300 and on_a_part(l[0], l[1], l[2]):
            x, y = tr(l[0], l[1])
            COLL.append({"loc": [round(x, 1), round(y, 1), l[2]], "q": [round(v, 5) for v in qmul(qz(yaw), c["q"])], "ext": e, "north": True})
    for lm in loot_all:
        l = lm["loc"]
        if abs(l[0] - src["x"]) < src["ex"] and abs(l[1] - src["y"]) < src["ey"] and on_a_part(l[0], l[1], l[2]):
            x, y = tr(l[0], l[1])
            LOOT.append({"loc": [x, y, l[2]], "kind": lm["kind"]})
    w, d = (src["ex"], src["ey"]) if yaw % 180 == 0 else (src["ey"], src["ex"])
    FOOT.append((cx - w, cy - d, cx + w, cy + d))


# the street frontages: x0, x1, the kerb's y, and which way the lots run from it (-1 = north)
FRONTS = []
for x0, x1 in [(-48000, -36000), (-34800, -22800)]:
    FRONTS.append((x0, x1, ROAD_EW[1] + 150, 1))  # south side of the street
    if x0 == -34800:  # the first half of that block's north side is the little park
        FRONTS.append((-28600, x1, ROAD_EW[0] - 150, -1))
    else:
        FRONTS.append((x0, x1, ROAD_EW[0] - 150, -1))
used = {}
for x0, x1, kerb, sgn in FRONTS:
    x = x0 + 150
    limit = abs(kerb - (Y_EDGE - 300 if sgn > 0 else TRACK[1] + 200))
    while True:
        room = x1 - 150 - x
        fits = []
        for s_ in SOURCES:
            for yaw in rng.sample([0, 90, 180, 270], 4):
                w, d = (s_["ex"], s_["ey"]) if yaw % 180 == 0 else (s_["ey"], s_["ex"])
                if 2 * w <= room and 2 * d <= limit and 2 * w > 1500:
                    fits.append((used.get(id(s_), 0), rng.random(), s_, yaw, w, d))
                    break
        if not fits:
            break
        # the least used building that still leaves room for another, or just the least used
        keep = [f for f in fits if room - 2 * f[4] > 5300 or room - 2 * f[4] < 1200] or fits
        _, _, s_, yaw, w, d = min(keep, key=lambda f: (f[0], f[1]))
        used[id(s_)] = used.get(id(s_), 0) + 1
        clone(s_, x + w, kerb + sgn * d, yaw)
        x += 2 * w + rng.uniform(300, 600)  # alleys between them
print("clones", len(CLONES), "footprints", len(FOOT))


def blocked(x, y, pad=0.0):
    return any(a - pad < x < c + pad and b - pad < y < d + pad for a, b, c, d in FOOT)


# ------------------------------------------------------------------------------------------------ the surface
# same mapping as the city's overgrowth texture: u = (x + 520) / 1040, v = (z + 240) / 1040 metres, R grass, G moss, B puddles
N = 2048
PX = N / 1040.0


def P(x, y):
    return ((x / 100.0 + 520.0) * PX, (y / 100.0 + 240.0) * PX)


def rect(d, x0, y0, x1, y1, fill):
    a, b = P(x0, y0), P(x1, y1)
    d.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], fill=fill)


grass = Image.new("L", (N, N), 245)
d = ImageDraw.Draw(grass)
for x0, x1 in ROADS_NS:
    rect(d, x0, TOP, x1, Y_EDGE + 80, 30)
rect(d, WEST[0], ROAD_EW[0], WEST[1] + 1000, ROAD_EW[1], 30)
rect(d, WEST[0], TRACK[0], EAST[0], TRACK[1], 120)  # the dirt track
for f in FOOT:
    rect(d, f[0] - 200, f[1] - 200, f[2] + 200, f[3] + 200, 70)  # paving round the buildings
rect(d, EAST[0], TOP, EAST[1], Y_EDGE + 40, 95)  # the yard's packed earth
rect(d, EAST[0] + 4500, Y_EDGE - 1600, EAST[0] + 6000, Y_EDGE + 80, 40)
plots = []
for row, (y0, y1) in enumerate([(TOP + 100, TRACK[0] - 250), (TRACK[1] + 250, ALLOT[1] - 100)]):
    x = ALLOT[0] + 200
    while x < ALLOT[2] - 1200:
        w = rng.uniform(1200, 1900)
        plots.append((x, y0, x + w, y1))
        rect(d, x, y0, x + w, y1, rng.randrange(120, 200))
        x += w + rng.uniform(200, 400)
grass = grass.filter(ImageFilter.GaussianBlur(4.0))
n1 = np.random.default_rng(3).random((N // 8, N // 8))
n1 = np.asarray(Image.fromarray((n1 * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC), np.float32) / 255
r = np.clip(np.asarray(grass, np.float32) / 255 + (n1 - 0.5) * 0.4, 0, 1)
gc = np.clip(n1 * 0.9 + 0.1, 0, 1)
puddle = np.clip((n1 - 0.62) * 3.0, 0, 1) * (r < 0.3)
Image.fromarray(np.stack([(r * 255).astype(np.uint8), (gc * 255).astype(np.uint8), (puddle * 255).astype(np.uint8)], -1)).save(os.path.join(OUT, "overgrowth.png"))
GRASS = r


def open_ground(x, y):
    u, v = P(x, y)
    return 0 <= int(u) < N and 0 <= int(v) < N and GRASS[int(v), int(u)]


# ------------------------------------------------------------------------------------------------ the scrapyard
FX0, FY0, FX1, FY1 = EAST[0], TOP + 100, EAST[1], Y_EDGE - 200
GATES = [("s", EAST[0] + 4600, EAST[0] + 5900), ("w", TRACK[0] - 100, TRACK[1] + 100)]


def fence_line(x0, y0, x1, y1, gaps=()):
    length = math.hypot(x1 - x0, y1 - y0)
    n = int(length / 192)
    yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    src = sample("fence")[0]
    run = None
    for i in range(n):
        cx, cy = x0 + ux * (i + 0.5) * 192, y0 + uy * (i + 0.5) * 192
        along = cx if abs(ux) > abs(uy) else cy
        if any(a < along < b for a, b in gaps):
            run = None
            continue
        # src is turned -90 about z: fence along its local x
        q = qmul(qz(yaw), [0.0, 0.0, 0.0, 1.0])
        INST.setdefault("fence", []).append([cx, cy, 0.0] + q + [1.0, 1.0, 1.0] + [float(v) for v in src[10:14]])
        if rng.random() < 0.25:
            INST["fence"][-1][5:7] = qmul(qz(yaw + rng.uniform(-4, 4)), [0, 0, 0, 1])[2:4]
        box(cx, cy, 110, 97, 8, 110, yaw)


fence_line(FX0, FY0, FX1, FY0)
fence_line(FX1, FY0, FX1, FY1)
fence_line(FX0, FY1, FX1, FY1, gaps=[GATES[0][1:]])
fence_line(FX0, FY0, FX0, FY1, gaps=[GATES[1][1:]])

WRECKS = ["sedan_burnt", "hatch_burnt", "van_burnt", "sedan_white", "hatch_silver", "van_white", "sedan_black", "hatch_teal", "van_blue"]
EXTS = {"sedan": (247, 96, 90), "hatch": (209, 92, 90), "van": (269, 125, 120), "truck": (405, 150, 170), "bus": (586, 150, 170)}


def wreck(key, x, y, yaw, level=0):
    row = add(key, x, y, yaw)
    row[2] = level * 150.0
    e = EXTS[key.split("_")[0]]
    box(x, y, e[2] + level * 150.0, e[0], e[1], e[2], yaw)


for row_y in range(FY0 + 700, FY1 - 900, 1500):
    x = FX0 + 900
    while x < FX1 - 900:
        if abs(x - (EAST[0] + 5250)) < 900 or (TRACK[0] - 500 < row_y < TRACK[1] + 500):  # the lane through the yard
            x += 1000
            continue
        key = rng.choice(WRECKS)
        yaw = rng.choice([0, 180]) + rng.uniform(-14, 14)
        wreck(key, x, row_y + rng.uniform(-120, 120), yaw)
        if rng.random() < 0.45:
            wreck(rng.choice(WRECKS[:6]), x + rng.uniform(-30, 30), row_y + rng.uniform(-30, 30), yaw + rng.uniform(-25, 25), level=1)
        x += rng.uniform(620, 760)
wreck("bus_burnt", FX0 + 1400, FY0 + 300, 8)
wreck("truck_white", FX1 - 700, FY1 - 800, 90)
for i in range(46):
    x, y = rng.uniform(FX0 + 300, FX1 - 300), rng.uniform(FY0 + 300, FY1 - 300)
    key = rng.choice(["tyre", "tyre", "barrel2", "barrel", "crate", "pcrate", "rim", "cardbox", "trashbag"])
    add(key, x, y)
    if key == "tyre":  # tyre piles
        for k in range(rng.randrange(1, 4)):
            add("tyre", x + rng.uniform(-8, 8), y + rng.uniform(-8, 8), dz=(k + 1) * 26.0)
for x, y in [(FX0 + 500, FY1 - 500), (FX1 - 500, FY0 + 500), (FX0 + 1700, FY1 - 400)]:
    add("dumpster", x, y, rng.choice([0, 90]))
    box(x, y, 70, 105, 62, 72)
    LOOT.append({"loc": [x, y, 72], "kind": "container", "scale": [2.4, 1.6, 1.6]})  # must enclose the dumpster's collider, or the look trace hits that first
for i in range(12):
    x, y = rng.uniform(FX0 + 500, FX1 - 500), rng.uniform(FY0 + 500, FY1 - 500)
    add("crate", x, y)
    LOOT.append({"loc": [x, y, 50], "kind": "crate"})

# ------------------------------------------------------------------------------------------------ the allotments
for (x0, y0, x1, y1) in plots:
    for a, b, c, e in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        if rng.random() < 0.65:  # half-fallen fences
            s0, s1 = sorted((rng.random(), rng.random()))
            fence_line(a + (c - a) * s0, b + (e - b) * s0, a + (c - a) * s1, b + (e - b) * s1) if (s1 - s0) > 0.25 else None
    for i in range(rng.randrange(1, 4)):
        x, y = rng.uniform(x0 + 150, x1 - 150), rng.uniform(y0 + 150, y1 - 150)
        add(rng.choice(["crate", "pcrate", "barrel2", "cardbox", "trashbag", "tyre"]), x, y)
    if rng.random() < 0.45:
        x, y = rng.uniform(x0 + 200, x1 - 200), rng.uniform(y0 + 200, y1 - 200)
        add("crate", x, y)
        LOOT.append({"loc": [x, y, 50], "kind": "crate"})

# ------------------------------------------------------------------------------------------------ the streets
for x0, x1 in ROADS_NS:  # wrecks and junk on the north-south roads
    y = TOP + 800
    while y < Y_EDGE - 800:
        if rng.random() < 0.3 and not TRACK[0] - 600 < y < TRACK[1] + 600:
            wreck(rng.choice(WRECKS), rng.choice([x0 + 280, x1 - 280]), y, 90 + rng.uniform(-10, 10))
        y += rng.uniform(1200, 2200)
x = WEST[0] + 800
while x < WEST[1] - 400:
    if rng.random() < 0.4:
        wreck(rng.choice(WRECKS + ["bus_red"] if False else WRECKS), x, rng.choice([ROAD_EW[0] + 280, ROAD_EW[1] - 280]), rng.choice([0, 180]) + rng.uniform(-10, 10))
    if rng.random() < 0.5:
        add("pole1", x, ROAD_EW[0] - 60, 0)
        box(x, ROAD_EW[0] - 60, 300, 15, 15, 300)
    x += rng.uniform(1000, 1900)

# ------------------------------------------------------------------------------------------------ plants
LX0, LX1, LY0, LY1 = WEST[0], EAST[1], TOP, Y_EDGE


def spot(tries=30):
    for _ in range(tries):
        x, y = rng.uniform(LX0, LX1), rng.uniform(LY0, LY1)
        if -19200 < x < 19200 and y > -14400:  # the relay row
            continue
        if blocked(x, y, 40):
            continue
        return x, y, float(GRASS[int(P(x, y)[1]), int(P(x, y)[0])])
    return None


TREES = ["trees_0", "trees_1", "trees_2"]
trunk = 22
placed = 0
for x0, y0, x1, y1, n in [PARK + (34,), (WEST[0], TOP, WEST[1], TRACK[0], 40), (ALLOT[0], TOP, ALLOT[2], ALLOT[1], 26), (-26000, -9500, -19700, Y_EDGE - 200, 8)]:
    for i in range(n):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if blocked(x, y, 300) or GRASS[int(P(x, y)[1]), int(P(x, y)[0])] < 0.45:
            continue
        add(rng.choice(TREES), x, y, scale=rng.uniform(0.85, 1.25))
        box(x, y, 300, trunk, trunk, 300)
        placed += 1
print("trees", placed)
for key, n, minr in [("grass_0", 30000, 0.45), ("grass_1", 30000, 0.45), ("grass_2", 30000, 0.45), ("grassTallA", 3000, 0.55), ("grassTallB", 2000, 0.55),
                     ("grassLarge", 1500, 0.6), ("grass2e", 5000, 0.45), ("fernB", 1000, 0.6), ("shrub02b", 900, 0.65), ("shrub04", 800, 0.65),
                     ("shrub01", 700, 0.65), ("nettleA", 900, 0.5), ("nettleB", 700, 0.5), ("weedA", 1300, 0.3), ("weedB", 1300, 0.3),
                     ("celA", 500, 0.5), ("dandA", 700, 0.4)]:
    for i in range(n):
        s = spot()
        if s and s[2] >= minr:
            add(key, s[0], s[1], scale=1.0)
for key, n in [("litter", 2000), ("trashbag", 120), ("cardbox", 120), ("tyre", 30), ("barrel2", 16), ("crate", 25), ("pcrate", 25)]:
    for i in range(n):
        s = spot()
        if s:
            add(key, s[0], s[1])

# ------------------------------------------------------------------------------------------------ write
man["colliders"] = COLLIDERS + COLL
json.dump(man, open(os.path.join(EXP, "manifest.json"), "w", encoding="utf-8"), separators=(",", ":"))
json.dump({"clones": CLONES, "instances": INST}, open(os.path.join(OUT, "north.json"), "w"), separators=(",", ":"))
json.dump(LOOT, open(os.path.join(OUT, "loot.json"), "w"))
json.dump({"foot": FOOT, "roads": [(a, TOP, b, Y_EDGE) for a, b in ROADS_NS] + [(WEST[0], ROAD_EW[0], WEST[1] + 1000, ROAD_EW[1]), (WEST[0], TRACK[0], EAST[0], TRACK[1])],
           "plots": plots, "yard": (FX0, FY0, FX1, FY1), "wall": (WEST[0], TOP, EAST[1], Y_EDGE)},
          open(os.path.join(OUT, "layout.json"), "w"))
print("colliders", len(COLL), "loot", len(LOOT), "instances", sum(len(v) for v in INST.values()), {k: len(v) for k, v in list(INST.items())[:6]})

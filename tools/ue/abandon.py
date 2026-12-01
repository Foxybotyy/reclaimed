"""Decay layer for the warehouses and building interiors, on top of the bake (ue_abandon.py builds it in Unreal):
- halls and warehouses (the citygen sheds): fallen roof sheets and beams, collapsed racks, a dead vehicle, junk, plants and
  trees growing through the floor, hanging vines, stains and puddles (decals);
- rooms (every f_* furniture instance, city and north copies): chairs and small tables knocked over, tall furniture tilted,
  rubbish and plants around them. Colliders of what fell get lowered, new solid things get their own.
Colliders go into manifest.json (flagged "abandon", replaced on re-runs); afterwards run ue_build_level.py colliders.
Run after north.py, which keeps them. usage: python tools/ue/abandon.py"""
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
EXP = os.path.join(ROOT, "ue_export")
OUT = os.path.join(EXP, "abandon")
os.makedirs(OUT, exist_ok=True)
man = json.load(open(os.path.join(EXP, "manifest.json"), encoding="utf-8"))
north = json.load(open(os.path.join(EXP, "north", "north.json")))
rng = random.Random(77)
rng2 = random.Random(78)  # room debris: separate, so the fallen furniture stays the same on re-runs
# x0, z0, x1, z1, height, metres: the sheds in citygen districts.js
SHEDS = [(426, 150, 494, 248, 9), (-284, 258, -156, 324, 13), (-130, 258, -19, 324, 11), (19, 258, 130, 324, 10),
         (156, 258, 284, 324, 12), (-130, 350, -19, 380, 8), (19, 350, 100, 380, 8)]
MI_SHEET = "MI_M058_pbr"  # rusty corrugated iron
MI_BEAM = "MI_M051_pbr"  # rusty metal
MI_PLASTER, MI_PLANK, MI_RUBBLE = "MI_M019_pbr", "MI_M006_pbr", "MI_M020_pbr"  # damaged plaster, weathered planks, rubble

COLLIDERS = [c for c in man["colliders"] if not c.get("abandon")]
# what a fallen chair or table used to be blocked by is rewritten below; keep the originals for re-runs
if "abandon_saved" in man:
    for idx, old in man["abandon_saved"]:
        COLLIDERS[idx]["loc"], COLLIDERS[idx]["ext"], COLLIDERS[idx]["q"] = old["loc"], old["ext"], old["q"]
saved = []
BUCKET = 500.0
grid = {}
for i, c in enumerate(COLLIDERS):
    l, e = c["loc"], c["ext"]
    if e[0] > 3000 or e[1] > 3000 or l[2] - e[2] > 4000:
        continue
    for gx in range(int((l[0] - e[0]) // BUCKET), int((l[0] + e[0]) // BUCKET) + 1):
        for gy in range(int((l[1] - e[1]) // BUCKET), int((l[1] + e[1]) // BUCKET) + 1):
            grid.setdefault((gx, gy), []).append(i)


def near(x, y):
    return grid.get((int(x // BUCKET), int(y // BUCKET)), [])


def seg_hits(x0, y0, x1, y1, z):
    """does the segment cross a wall-like collider at this height? (axis-aligned test, walls are axis aligned)"""
    steps = max(1, int(math.hypot(x1 - x0, y1 - y0) / 25))
    for s in range(steps + 1):
        px, py = x0 + (x1 - x0) * s / steps, y0 + (y1 - y0) * s / steps
        for i in near(px, py):
            c = COLLIDERS[i]
            l, e = c["loc"], c["ext"]
            if abs(px - l[0]) < e[0] + 12 and abs(py - l[1]) < e[1] + 12 and l[2] - e[2] < z + 40 and l[2] + e[2] > z + 25:
                return True
    return False


def floor_at(x, y, z):
    """the top of the floor slab under a point at about height z; None when there's no floor to stand things on"""
    best = None
    for i in near(x, y):
        c = COLLIDERS[i]
        l, e = c["loc"], c["ext"]
        top = l[2] + e[2]
        if e[0] > 60 and e[1] > 60 and e[2] < 80 and abs(x - l[0]) < e[0] and abs(y - l[1]) < e[1] and top <= z + 20 and (best is None or top > best):
            best = top
    if best is None and z < 260:
        return 0.0  # the ground slab is too big to be in the grid
    return best


def qz(deg):
    a = math.radians(deg) / 2
    return [0.0, 0.0, math.sin(a), math.cos(a)]


def qaxis(ax, ay, deg):
    a = math.radians(deg) / 2
    s = math.sin(a)
    return [ax * s, ay * s, 0.0, math.cos(a)]


def qmul(a, b):
    return [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
            a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
            a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
            a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]]


SAMPLES = {}


def sample(key):
    if key not in SAMPLES:
        d = json.load(open(os.path.join(EXP, "instances", key + ".json"), encoding="utf-8"))["data"]
        rows = [d[i * 14:(i + 1) * 14] for i in range(len(d) // 14)]
        low = [r for r in rows if abs(r[2]) < 60]
        SAMPLES[key] = low or rows
    return SAMPLES[key]


INST = {}
CUBES = {}
DECALS = []
NEW = []


def add(key, x, y, z=0.0, yaw=None, tilt=None, scale=1.0):
    """a template instance like one standing in the city. z = floor height. tilt = degrees about a random level axis"""
    r = rng.choice(sample(key))
    yaw = rng.uniform(0, 360) if yaw is None else yaw
    q = qmul(qz(yaw), r[3:7])
    h = r[2]
    if tilt:
        a = rng.uniform(0, 6.283)
        q = qmul(qaxis(math.cos(a), math.sin(a), tilt), q)
        h = max(h, 8.0) * (1.0 - 0.3 * min(abs(tilt), 90.0) / 90.0)
    INST.setdefault(key, []).append([x, y, z + h] + q + [r[7] * scale, r[8] * scale, r[9] * scale] + r[10:14])


def clutter(mid, x, y, z=0.0, yaw=None):
    yaw = rng.uniform(0, 360) if yaw is None else yaw
    INST.setdefault("c:" + mid, []).append([x, y, z + 1.0] + qz(yaw) + [1, 1, 1, 1, 1, 1, 1])


def box(x, y, z, ex, ey, ez, q=None):
    NEW.append({"loc": [round(x, 1), round(y, 1), round(z, 1)], "q": [round(v, 5) for v in (q or [0, 0, 0, 1])], "ext": [ex, ey, ez], "abandon": True})


def slab(mi, x, y, z, lx, ly, lz, q):
    CUBES.setdefault(mi, []).append([x, y, z] + q + [lx / 100.0, ly / 100.0, lz / 100.0])


def decal(kind, x, y, z, size, deep=60.0, yaw=None, wall=False):
    DECALS.append({"kind": kind, "loc": [x, y, z], "size": size, "deep": deep, "yaw": rng.uniform(0, 360) if yaw is None else yaw, "wall": wall})


# ------------------------------------------------------------------------------------------------ halls
CLUT = ["cement_bag", "compost_bags", "ladder_sectioned_01", "hand_truck", "industrial_storage_cart", "old_military_crate", "propane_tank", "plastic_crate_02", "rusted_wheel_rim_02", "barrel_stove"]
JUNK = ["crate", "pcrate", "barrel", "barrel2", "tyre", "cardbox", "trashbag", "cone"]


def free(x, y, r=120):
    return not seg_hits(x - r, y, x + r, y, 0) and not seg_hits(x, y - r, x, y + r, 0)


def tall_fall(x0, y0, x1, y1):
    for _ in range(40):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if free(x, y):
            return x, y
    return rng.uniform(x0, x1), rng.uniform(y0, y1)


for (sx0, sz0, sx1, sz1, H) in SHEDS:
    x0, y0, x1, y1 = sx0 * 100 + 90, sz0 * 100 + 90, sx1 * 100 - 90, sz1 * 100 - 90
    area = (x1 - x0) * (y1 - y0) / 10000.0
    # roof sheets that came down: flat and shallow ones are walked over, a steep one blocks
    for i in range(int(area / 130) + 5):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        lx, ly = rng.uniform(280, 620), rng.uniform(110, 230)
        tilt = rng.choice([0, 3, 6, 9, 14, 24, 38])
        yaw = rng.uniform(0, 360)
        q = qmul(qz(yaw), qaxis(0, 1, -tilt))
        z = lx / 2 * math.sin(math.radians(tilt)) + 5
        slab(MI_SHEET, x, y, z, lx, ly, 3, q)
        if tilt > 12:
            box(x, y, z, lx / 2, ly / 2, 8, q)
    # beams
    for i in range(int(area / 400) + 3):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        lx = rng.uniform(450, 950)
        tilt = rng.choice([1, 2, 5, 11, 22])
        yaw = rng.uniform(0, 360)
        q = qmul(qz(yaw), qaxis(0, 1, -tilt))
        z = lx / 2 * math.sin(math.radians(tilt)) + 14
        slab(MI_BEAM, x, y, z, lx, 26, 26, q)
        box(x, y, z, lx / 2, 15, 15, q)
    # a row of racks, half of them down
    rx, ry = tall_fall(x0 + 600, y0 + 600, x1 - 1600, y1 - 600)
    yaw = rng.choice([0, 90])
    for k in range(rng.randint(7, 12)):
        px = rx + (k * 200 if yaw == 0 else 0) + rng.uniform(-14, 14)
        py = ry + (k * 200 if yaw == 90 else 0) + rng.uniform(-14, 14)
        down = rng.random() < 0.55
        add(rng.choice(["f_shelves", "f_pshelves", "f_cabinet"]), px, py, 0, yaw + rng.uniform(-6, 6), tilt=rng.choice([82, 90, 96]) if down else rng.uniform(0, 7))
        box(px, py, 40 if down else 100, 60, 60, 40 if down else 100)
    # a dead vehicle
    vx, vy = tall_fall(x0 + 500, y0 + 500, x1 - 500, y1 - 500)
    key = rng.choice(["van_burnt", "sedan_burnt", "hatch_burnt", "coveredCar"])
    yaw = rng.uniform(0, 360)
    add(key, vx, vy, 0, yaw)
    e = {"van": (269, 125, 120), "sed": (247, 96, 90), "hat": (209, 92, 90), "cov": (219, 89, 72)}[key[:3]]
    box(vx, vy, e[2], e[0], e[1], e[2], qz(yaw))
    # junk
    for i in range(int(area / 28) + 12):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if rng.random() < 0.3:
            clutter(rng.choice(CLUT), x, y)
        else:
            add(rng.choice(JUNK), x, y, tilt=rng.choice([0, 0, 0, 40, 80]))
    # what grew in: patches under the broken roof
    for p in range(int(area / 90) + 4):
        cx, cy = rng.uniform(x0, x1), rng.uniform(y0, y1)
        rad = rng.uniform(280, 800)
        for i in range(int(rad * rad / 2600)):
            x, y = rng.gauss(cx, rad / 2), rng.gauss(cy, rad / 2)
            if x0 < x < x1 and y0 < y < y1:
                add(rng.choice(["grass_0", "grass_1", "grass_2", "grass2e", "grassTallA", "weedA", "weedB", "nettleA", "fernB", "fernC", "celA"]), x, y)
        if rng.random() < 0.3:
            decal("moss", cx, cy, 2, rad * 1.5)
    for t in range(rng.randint(1, 3)):
        x, y = tall_fall(x0 + 500, y0 + 500, x1 - 500, y1 - 500)
        add(rng.choice(["trees_0", "trees_1", "trees_2"]), x, y, scale=rng.uniform(0.7, 1.0))
        box(x, y, 300, 22, 22, 300)
    # ivy down the walls and vines from the roof steel
    for i in range(int((x1 - x0 + y1 - y0) / 700)):
        x, y = rng.uniform(x0 + 100, x1 - 100), rng.uniform(y0 + 100, y1 - 100)
        INST.setdefault("hang_7_0", []).append([x, y, H * 100 - 90] + qz(rng.uniform(0, 360)) + [1, 1, 1, 1, 1, 1, 1])
    # stains and water
    for i in range(int(area / 420) + 5):
        decal("oil", rng.uniform(x0, x1), rng.uniform(y0, y1), 2, rng.uniform(320, 1100))
    for i in range(int(area / 600) + 2):
        decal("puddle", rng.uniform(x0, x1), rng.uniform(y0, y1), 2, rng.uniform(280, 700))
    for i in range(int((x1 - x0 + y1 - y0) / 2200)):  # damp running down the walls
        side = rng.randrange(4)
        z = H * 100 * 0.45
        if side < 2:
            x, y, yaw = rng.uniform(x0, x1), (y0 - 60 if side == 0 else y1 + 60), (90 if side == 0 else -90)
        else:
            x, y, yaw = (x0 - 60 if side == 2 else x1 + 60), rng.uniform(y0, y1), (0 if side == 2 else 180)
        decal("damp", x, y, z, rng.uniform(380, 900), deep=120, yaw=yaw, wall=True)

# ------------------------------------------------------------------------------------------------ rooms
FALL = {"f_pchair", "f_schair", "f_dchair", "f_wchair", "f_stool", "f_ctable", "f_stable", "f_side", "f_tv", "f_micro", "f_table", "f_fan"}
LEAN = {"f_bookshelf", "f_cabinet", "f_drawers", "f_shelves", "f_pshelves", "f_night", "f_desk"}
SKIP = {"f_frame", "f_clock"}
SOURCES = {}
for k in man["placements"]:
    if k.startswith("f_") and man["placements"][k].get("n"):
        d = json.load(open(os.path.join(EXP, "instances", k + ".json"), encoding="utf-8"))["data"]
        SOURCES.setdefault(k, []).append(("city", [d[i * 14:(i + 1) * 14] for i in range(len(d) // 14)]))
for k, rows in north["instances"].items():
    if k.startswith("f_"):
        SOURCES.setdefault(k, []).append(("north", rows))
EDITS = {}
ROOM_LITTER = [("litter", 8), ("cardbox", 2), ("trashbag", 2), ("pcrate", 1), ("crate", 1)]
RK, RW = zip(*ROOM_LITTER)
n_fall = n_lean = n_junk = n_plant = 0
for key, srcs in SOURCES.items():
    if key in SKIP:
        continue
    for src, rows in srcs:
        for idx, r in enumerate(rows):
            x, y, z = r[0], r[1], r[2]
            floor = floor_at(x, y, z)
            if floor is None:
                continue
            standing = z - floor < 45  # not on a table or a wall (these templates have their origin at the base)
            if key in FALL and rng.random() < 0.42 and key != "f_fan" and standing:
                a = rng.uniform(0, 6.283)
                q = qmul(qaxis(math.cos(a), math.sin(a), rng.choice([88, 92, 90, 118, 180 if key in ("f_ctable", "f_stable") else 90])), list(r[3:7]))
                nz = floor + (35.0 if key in ("f_ctable", "f_table", "f_stable", "f_side") else 24.0)
                EDITS.setdefault(src + ":" + key, []).append([idx, x, y, nz] + q + list(r[7:10]))
                n_fall += 1
                for i in near(x, y):
                    c = COLLIDERS[i]
                    if c["ext"][0] < 120 and c["ext"][1] < 120 and abs(c["loc"][0] - x) < 30 and abs(c["loc"][1] - y) < 30 and abs(c["loc"][2] - z) < 100:
                        saved.append([i, {"loc": list(c["loc"]), "ext": list(c["ext"]), "q": list(c["q"])}])
                        c["loc"] = [c["loc"][0], c["loc"][1], floor + 12]
                        c["ext"] = [c["ext"][0], c["ext"][1], 12]
            elif key in LEAN and rng.random() < 0.3 and standing:
                a = rng.uniform(0, 6.283)
                q = qmul(qaxis(math.cos(a), math.sin(a), rng.uniform(3, 9)), qmul(qz(rng.uniform(-12, 12)), list(r[3:7])))
                EDITS.setdefault(src + ":" + key, []).append([idx, x, y, z] + q + list(r[7:10]))
                n_lean += 1
            # fallen ceiling, broken boards and rubble on the floor
            for kind, chance in (("plaster", 0.2), ("plaster", 0.2), ("plank", 0.3), ("plank", 0.3), ("chunks", 0.3), ("chunks", 0.3), ("litter", 0.6), ("litter", 0.6)):
                if rng2.random() > chance or floor > 2400:
                    continue
                a, d = rng2.uniform(0, 6.283), rng2.uniform(50, 380)
                px, py = x + math.cos(a) * d, y + math.sin(a) * d
                if seg_hits(x, y, px, py, floor):
                    continue
                f2 = floor_at(px, py, floor + 30)
                if f2 is None or abs(f2 - floor) > 25:
                    continue
                if kind == "litter":
                    r_ = rng2.choice(sample("litter"))
                    INST.setdefault("litter", []).append([px, py, floor + 2] + qmul(qz(rng2.uniform(0, 360)), r_[3:7]) + r_[7:14])
                elif kind == "plaster":
                    lx, tilt = rng2.uniform(90, 240), rng2.uniform(2, 24)
                    q = qmul(qz(rng2.uniform(0, 360)), qaxis(0, 1, -tilt))
                    slab(MI_PLASTER, px, py, floor + lx / 2 * math.sin(math.radians(tilt)) + 3, lx, rng2.uniform(70, 150), 4, q)
                elif kind == "plank":
                    for k in range(rng2.randint(1, 3)):
                        lx, tilt = rng2.uniform(80, 220), rng2.uniform(1, 14)
                        q = qmul(qz(rng2.uniform(0, 360)), qaxis(0, 1, -tilt))
                        slab(MI_PLANK, px + rng2.uniform(-30, 30), py + rng2.uniform(-30, 30), floor + lx / 2 * math.sin(math.radians(tilt)) + 3 + k * 3, lx, rng2.uniform(9, 18), 2.5, q)
                else:
                    for k in range(rng2.randint(3, 7)):
                        s = rng2.uniform(6, 26)
                        slab(MI_RUBBLE, px + rng2.gauss(0, 35), py + rng2.gauss(0, 35), floor + s * 0.25, s, s * rng2.uniform(0.6, 1.2), s * 0.5, qz(rng2.uniform(0, 360)))
            # rubbish and growth around it, kept inside the room
            for t in range(rng.choice([0, 0, 1, 1, 2])):
                a, d = rng.uniform(0, 6.283), rng.uniform(40, 170)
                px, py = x + math.cos(a) * d, y + math.sin(a) * d
                if seg_hits(x, y, px, py, floor):
                    continue
                f2 = floor_at(px, py, floor + 30)
                if f2 is None or abs(f2 - floor) > 25:
                    continue
                add(rng.choices(RK, RW)[0], px, py, floor, tilt=rng.choice([0, 0, 25, 70]))
                n_junk += 1
            if floor < 1200 and rng.random() < (0.16 if floor < 120 else 0.05):
                a, d = rng.uniform(0, 6.283), rng.uniform(40, 200)
                px, py = x + math.cos(a) * d, y + math.sin(a) * d
                if not seg_hits(x, y, px, py, floor):
                    add(rng.choice(["fernC", "weedA", "weedB", "grass2d", "nettleA", "grass_0", "dandA"]), px, py, floor)
                    n_plant += 1
            if floor < 500 and rng.random() < 0.012:
                decal(rng.choice(["oil", "moss", "puddle"]), x + rng.uniform(-120, 120), y + rng.uniform(-120, 120), floor + 2, rng.uniform(220, 480), deep=40)
print("rooms: fell", n_fall, "leaning", n_lean, "junk", n_junk, "plants", n_plant)

man["colliders"] = COLLIDERS + NEW
man["abandon_saved"] = saved
json.dump(man, open(os.path.join(EXP, "manifest.json"), "w", encoding="utf-8"), separators=(",", ":"))
json.dump({"instances": INST, "cubes": CUBES, "decals": DECALS, "edits": EDITS}, open(os.path.join(OUT, "abandon.json"), "w"), separators=(",", ":"))
print("instances", sum(len(v) for v in INST.values()), "slabs", sum(len(v) for v in CUBES.values()), "decals", len(DECALS), "colliders", len(NEW), "saved", len(saved))

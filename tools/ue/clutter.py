"""Street clutter for the Unreal build: downloads CC0 Poly Haven scans (2K glTF) and scatters them
around the existing trash / box placements (dumped furniture, junk, gas bottles, crates...).

usage: python tools/ue/clutter.py      -> ue_export/clutter/<id>/<id>.gltf + ue_export/clutter/placements.json
"""
import concurrent.futures as cf
import json
import math
import os
import random
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "ue_export", "clutter")
UA = {"User-Agent": "Mozilla/5.0 (Reclaimed asset fetcher)"}

# id: (weight, kind)  kind: "big" furniture against walls, "small" junk scattered near trash
MODELS = {
    "sofa_02": (3, "big"), "Sofa_01": (2, "big"), "ArmChair_01": (3, "big"), "old_bed_frame": (2, "big"),
    "wooden_bookshelf_worn": (2, "big"), "painted_wooden_cabinet_02": (2, "big"), "drawer_cabinet": (2, "big"),
    "steel_frame_shelves_02": (2, "big"), "worn_metal_rack": (2, "big"), "barrel_stove": (3, "big"),
    "industrial_storage_cart": (2, "big"), "utility_box_02": (2, "big"), "concrete_road_barrier_02": (2, "big"),
    "wheelchair_01": (1, "big"), "hand_truck": (2, "big"), "ladder_sectioned_01": (1, "big"),
    "plastic_monobloc_chair_01": (4, "small"), "SchoolChair_01": (3, "small"), "Television_01": (3, "small"),
    "television_02": (3, "small"), "vintage_microwave": (2, "small"), "propane_tank": (3, "small"),
    "small_lpg_tank": (2, "small"), "compost_bags": (3, "small"), "cement_bag": (3, "small"),
    "plastic_crate_02": (4, "small"), "plastic_crate_03": (3, "small"), "wooden_crate_02": (3, "small"),
    "wooden_military_crate": (2, "small"), "old_military_crate": (2, "small"), "metal_jerrycan_green": (2, "small"),
    "plastic_jerrycan": (3, "small"), "WetFloorSign_01": (1, "small"), "rusted_wheel_rim_02": (3, "small"),
    "can_rusted": (4, "small"), "spray_paint_bottles_02": (2, "small"), "boombox": (1, "small"),
    "vintage_suitcase": (2, "small"), "plastic_bottle_gallon": (3, "small"),
}
COUNT = {"big": 110, "small": 230}
ANCHORS = ["trashbag", "cardbox", "pcrate", "crate", "barrel", "barrel2", "trashcan", "trashcan2"]


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read())


def download(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                data = r.read()
            with open(dest + ".part", "wb") as f:
                f.write(data)
            os.replace(dest + ".part", dest)
            return
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                print("FAILED", url, e)


def fetch():
    jobs, ok = [], []
    for mid in MODELS:
        f = get_json("https://api.polyhaven.com/files/" + mid)
        g = f.get("gltf", {}).get("2k", {}).get("gltf") or f.get("gltf", {}).get("1k", {}).get("gltf")
        if not g:
            print("no gltf", mid)
            continue
        ok.append(mid)
        jobs.append((g["url"], os.path.join(OUT, mid, mid + ".gltf")))
        for rel, v in (g.get("include") or {}).items():
            jobs.append((v["url"], os.path.join(OUT, mid, rel)))
    print(len(jobs), "files")
    with cf.ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda j: download(*j), jobs))
    return ok


def place(models):
    rng = random.Random(7)
    anchors = []
    for name in ANCHORS:
        p = os.path.join(ROOT, "ue_export", "instances", name + ".json")
        if not os.path.exists(p):
            continue
        with open(p) as f:
            d = json.load(f)
        for i in range(d["n"]):
            anchors.append(d["data"][i * 14:i * 14 + 3])
    placed = []
    out = {m: [] for m in models}
    for kind in ("big", "small"):
        pool = [m for m in models if MODELS[m][1] == kind]
        weights = [MODELS[m][0] for m in pool]
        tries = 0
        n = 0
        while n < COUNT[kind] and tries < COUNT[kind] * 40:
            tries += 1
            a = rng.choice(anchors)
            ang = rng.random() * math.tau
            r = rng.uniform(0.6, 1.6) if kind == "big" else rng.uniform(0.3, 1.2)
            x, y, z = a[0] + math.cos(ang) * r * 100, a[1] + math.sin(ang) * r * 100, a[2]
            gap = 180 if kind == "big" else 70
            if any((x - px) ** 2 + (y - py) ** 2 < (gap + pg) ** 2 for px, py, pg in placed):
                continue
            m = rng.choices(pool, weights)[0]
            yaw = rng.uniform(-180, 180)
            # occasionally knocked over (small junk only)
            roll = rng.choice([0, 0, 0, 90, -90]) if kind == "small" and m not in ("cement_bag", "compost_bags") else 0
            out[m].append([round(x, 1), round(y, 1), round(z, 1), round(roll, 1), round(yaw, 1)])
            placed.append((x, y, gap * 0.5))
            n += 1
    with open(os.path.join(OUT, "placements.json"), "w") as f:
        json.dump(out, f)
    print({k: len(v) for k, v in out.items()})


if __name__ == "__main__":
    place(fetch())

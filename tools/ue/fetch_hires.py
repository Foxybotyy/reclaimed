"""Downloads high-resolution CC0 scans from Poly Haven for the Unreal build (ue_export/hires/).

- architecture / ground texture sets at 4K (2K for small surfaces), including displacement maps
  for Nanite tessellation
- 2K versions of every model texture (trees, plants, props); foliage alpha is merged into the
  base colour PNG the same way tools/merge_alpha.py does for the Godot build
usage: python tools/ue/fetch_hires.py   (needs Pillow; set PYTHONPATH to its location if needed)
"""
import concurrent.futures as cf
import json
import os
import re
import sys
import urllib.request

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "ue_export", "hires")
UA = {"User-Agent": "Mozilla/5.0 (Reclaimed asset fetcher)"}

SETS_4K = ["red_brick_03", "worn_brick_wall", "concrete_wall_008", "asphalt_02", "concrete_pavement", "worn_plaster_wall",
           "painted_plaster_wall", "peeling_painted_wall", "precast_concrete_wall", "concrete_tile_facade", "dirty_concrete",
           "leafy_grass", "brown_mud_leaves_01", "concrete_moss"]
SETS_2K = ["cracked_concrete_wall", "forest_leaves_02", "rusty_metal_02", "rusty_corrugated_iron", "rusty_metal_sheet",
           "rust_coarse_01", "green_metal_rust", "weathered_planks", "rubble"]
MAPS = {"diff": "Diffuse", "nor": "nor_gl", "arm": "arm", "disp": "Displacement"}
MODELS = ["island_tree_01", "island_tree_02", "island_tree_03", "shrub_01", "shrub_02", "shrub_03", "shrub_04", "fern_02",
          "grass_medium_01", "grass_medium_02", "nettle_plant", "weed_plant_02", "celandine_01", "dandelion_01", "covered_car",
          "old_tyre", "rusted_wheel_rim_01", "exterior_aircon_unit", "modular_fire_escape", "modular_electricity_poles",
          "modular_chainlink_fence", "street_lamp_01", "street_lamp_02", "fire_hydrant", "metal_trash_can", "utility_box_01",
          "concrete_road_barrier", "trashbag", "cardboard_box_01", "Barrel_01", "barrel_03", "wooden_crate_01", "plastic_crate_01",
          "rollershutter_door", "water_manhole_cover", "security_light", "portable_generator", "metal_jerrycan",
          "korean_public_payphone_01", "modular_airduct_circular_01", "vintage_radio_transceiver", "street_rat"]


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read())


def download(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                data = r.read()
            with open(dest + ".part", "wb") as f:
                f.write(data)
            os.replace(dest + ".part", dest)
            return dest
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                print("FAILED", url, e)
    return None


def main():
    jobs = []
    for sid in SETS_4K + SETS_2K:
        res = "4k" if sid in SETS_4K else "2k"
        f = get_json("https://api.polyhaven.com/files/" + sid)
        for short, key in MAPS.items():
            e = (f.get(key, {}).get(res, {}) or {})
            e = e.get("jpg") or e.get("png")
            if e:
                jobs.append((e["url"], os.path.join(OUT, "tex", sid, short + "." + e["url"].rsplit(".", 1)[1])))
            else:
                print("missing", sid, key, res)
    model_files = {}
    for mid in MODELS:
        f = get_json("https://api.polyhaven.com/files/" + mid)
        g = f.get("gltf", {}).get("2k", {}).get("gltf")
        if not g:
            print("no 2k gltf", mid)
            continue
        for rel, v in (g.get("include") or {}).items():
            dest = os.path.join(OUT, "models", mid, os.path.basename(rel))
            jobs.append((v["url"], dest))
            model_files.setdefault(mid, []).append(dest)
    print(len(jobs), "files")
    with cf.ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda j: download(*j), jobs))

    # merge foliage alpha maps into base colour PNGs: <name>_diff + <name>_alpha -> <name>_diff_<name>_alpha.png
    for mid, files in model_files.items():
        diffs = [p for p in files if re.search(r"_diff_2k\.(jpg|png)$", p)]
        for d in diffs:
            stem = os.path.basename(d).rsplit("_diff_2k", 1)[0]
            alpha = [p for p in files if os.path.basename(p).startswith(stem + "_alpha_2k")]
            if not alpha:
                # the glTF bundle omits opacity maps: fetch <stem>_alpha_2k.jpg from the same folder if it exists
                url = "https://dl.polyhaven.org/file/ph-assets/Models/jpg/2k/%s/%s_alpha_2k.jpg" % (mid, stem)
                dest = os.path.join(OUT, "models", mid, stem + "_alpha_2k.jpg")
                try:
                    urllib.request.urlopen(urllib.request.Request(url, headers=UA, method="HEAD"), timeout=30)
                except Exception:  # noqa: BLE001
                    continue
                if not download(url, dest):
                    continue
                alpha = [dest]
            out = os.path.join(OUT, "models", mid, stem + "_diff_" + stem + "_alpha.png")
            if os.path.exists(out):
                continue
            rgb = Image.open(d).convert("RGB")
            a = Image.open(alpha[0]).convert("L").resize(rgb.size)
            rgb.putalpha(a)
            rgb.save(out)
            print("merged", os.path.basename(out))
    print("done")


if __name__ == "__main__":
    sys.exit(main())

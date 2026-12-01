"""Downloads the CC0 Poly Haven scans used inside the walk-in buildings (wallpaper, plaster, floors) at 2K into
ue_export/hires/tex/<id>/{diff,nor,arm}.jpg, and prints each set's real-world size for materials.js TILE.
Sets without a packed ARM map get one built from their AO / roughness / metal maps.
usage: python tools/ue/fetch_interior_tex.py
"""
import io
import json
import os
import urllib.request

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "ue_export", "hires", "tex")
UA = {"User-Agent": "Mozilla/5.0 (Reclaimed asset fetcher)"}
SETS = ["decrepit_wallpaper", "damaged_plaster", "concrete_wall_004", "concrete_wall_003", "grey_plaster_02",
        "laminate_floor", "dark_wooden_planks", "dirty_tiles", "linoleum_brown", "dirty_carpet", "floor_tiles_06",
        "garage_floor"]


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        return r.read()


def main():
    sizes = {}
    for sid in SETS:
        d = os.path.join(OUT, sid)
        os.makedirs(d, exist_ok=True)
        files = json.loads(get(f"https://api.polyhaven.com/files/{sid}"))
        info = json.loads(get(f"https://api.polyhaven.com/info/{sid}"))
        sizes[sid] = round(info.get("dimensions", [2000])[0] / 1000.0, 2)

        def fetch(key):
            e = files.get(key, {}).get("2k", {})
            e = e.get("jpg") or e.get("png")
            return Image.open(io.BytesIO(get(e["url"]))) if e else None
        for short, key in (("diff", "Diffuse"), ("nor", "nor_gl")):
            p = os.path.join(d, short + ".jpg")
            if not os.path.exists(p):
                fetch(key).convert("RGB").save(p, quality=92)
        p = os.path.join(d, "arm.jpg")
        if not os.path.exists(p):
            arm = fetch("arm")
            if arm is None:
                ao, rough, metal = fetch("AO"), fetch("Rough"), fetch("Metal")
                size = rough.size
                ch = [(m.convert("L").resize(size) if m else Image.new("L", size, v)) for m, v in ((ao, 255), (rough, 200), (metal, 0))]
                arm = Image.merge("RGB", ch)
            arm.convert("RGB").save(p, quality=92)
        print("ok", sid, sizes[sid], "m")
    print(json.dumps(sizes))


if __name__ == "__main__":
    main()

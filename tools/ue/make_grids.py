"""Footstep surface grids for the director: which 4 m cells are grassy and which are wet (puddles, the drowned
street, the pond edge). Read from the baked overgrowth map (R = grass, B = wet) in Godot/Unreal-agnostic metres.
The grid covers x -520..520, z -240..440 (Godot axes) = 260 x 170 cells; index = j * 260 + i.
usage: python tools/ue/make_grids.py   -> ue_export/grassgrid.json, ue_export/puddlegrid.json
"""
import json
import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OG = dict(x0=-520.0, z0=-240.0, extent=1040.0)  # same rect as layout.js Overgrowth
GRID = dict(x0=-520.0, z0=-240.0, cell=4.0, w=260, h=170)


def main():
    img = Image.open(os.path.join(ROOT, "game", "assets", "generated", "overgrowth.png")).convert("RGB")
    W, H = img.size
    px = img.load()
    grass, wet = [], []
    for j in range(GRID["h"]):
        for i in range(GRID["w"]):
            g = w = 0.0
            # average a few samples inside the cell
            for sx in (0.25, 0.75):
                for sz in (0.25, 0.75):
                    x = GRID["x0"] + (i + sx) * GRID["cell"]
                    z = GRID["z0"] + (j + sz) * GRID["cell"]
                    u = (x - OG["x0"]) / OG["extent"]
                    v = (z - OG["z0"]) / OG["extent"]
                    if not (0 <= u < 1 and 0 <= v < 1):
                        continue
                    r, _, b = px[int(u * W), int(v * H)]
                    g += r / 255 / 4
                    w += b / 255 / 4
            grass.append(1 if g > 0.45 else 0)
            wet.append(1 if w > 0.35 else 0)
    with open(os.path.join(ROOT, "ue_export", "grassgrid.json"), "w") as f:
        json.dump(grass, f)
    with open(os.path.join(ROOT, "ue_export", "puddlegrid.json"), "w") as f:
        json.dump(wet, f)
    print("grass cells", sum(grass), "wet cells", sum(wet), "of", len(grass))


if __name__ == "__main__":
    main()

"""Clean leaf atlas for the 3D vines and ivy (tools/ue/vines_blender.py).

Takes the photo leaves in tools/citygen/public/assets/misc/leaves.png, drops the stray black alpha fragments,
keeps each leaf's largest shape, centres it in a 256 x 512 cell with the stalk at the bottom, and adds recoloured
copies (darker, autumn yellow, dry brown) for variety. usage: python tools/ue/make_leaf_atlas.py
-> ue_export/vines/leaf_atlas.png (1024 x 1024: 4 x 2 cells) and leaf_cells.json
"""
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "ue_export", "vines")
os.makedirs(OUT, exist_ok=True)
src = np.asarray(Image.open(os.path.join(ROOT, "tools", "citygen", "public", "assets", "misc", "leaves.png")).convert("RGBA")).astype(np.float32)

BOXES = [(10, 15, 155, 415), (165, 15, 350, 405), (362, 25, 500, 375), (522, 45, 670, 375), (705, 15, 840, 430),
         (10, 635, 192, 1005), (218, 585, 368, 1024), (425, 610, 580, 1015)]
leaves = []
for (x0, y0, x1, y1) in BOXES:
    c = src[y0:y1, x0:x1].copy()
    lum = c[..., :3].mean(-1)
    a = (c[..., 3] > 40) & (lum > 35)
    lab, n = ndimage.label(a)
    if n:
        sizes = ndimage.sum(a, lab, range(1, n + 1))
        a = lab == (1 + int(np.argmax(sizes)))
    a = ndimage.binary_fill_holes(a)
    soft = ndimage.gaussian_filter(a.astype(np.float32), 0.7)
    c[..., 3] = np.clip(soft * 255, 0, 255)
    ys, xs = np.nonzero(a)
    c = c[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    leaves.append(c)


def recolour(c, mul, add=(0, 0, 0)):
    d = c.copy()
    d[..., :3] = np.clip(d[..., :3] * np.array(mul) + np.array(add), 0, 255)
    return d


cells = leaves[:5] + [recolour(leaves[5], (0.62, 0.7, 0.55)), recolour(leaves[6], (1.25, 1.05, 0.45), (18, 8, 0)), recolour(leaves[7], (1.0, 0.72, 0.45), (25, 10, 0))]
atlas = np.zeros((1024, 1024, 4), np.float32)
meta = []
for i, c in enumerate(cells):
    cx, cy = (i % 4) * 256, (i // 4) * 512
    im = Image.fromarray(c.astype(np.uint8), "RGBA")
    s = min(236 / im.width, 492 / im.height)
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    ox, oy = cx + (256 - im.width) // 2, cy + 512 - im.height - 6
    atlas[oy:oy + im.height, ox:ox + im.width] = np.asarray(im, np.float32)
    # UV rectangle of the leaf (v up from the bottom of the image) and its aspect
    meta.append({"u0": ox / 1024, "u1": (ox + im.width) / 1024, "v0": 1 - (oy + im.height) / 1024, "v1": 1 - oy / 1024,
                 "aspect": im.width / im.height})
# bleed colour into the transparent texels so mips and alpha test don't fringe dark
rgb, a = atlas[..., :3], atlas[..., 3:] / 255
blur = ndimage.gaussian_filter(rgb * a, (8, 8, 0)) / np.maximum(ndimage.gaussian_filter(a, (8, 8, 0)), 1e-3)
atlas[..., :3] = np.where(a > 0.5, rgb, blur)
Image.fromarray(np.clip(atlas, 0, 255).astype(np.uint8), "RGBA").save(os.path.join(OUT, "leaf_atlas.png"))
json.dump(meta, open(os.path.join(OUT, "leaf_cells.json"), "w"), indent=1)
print("atlas", len(meta))

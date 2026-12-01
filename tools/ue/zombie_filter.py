"""Removes the leftover fish-scale pattern from a baked zombie colour map: a grey closing fills the thin dark lines between
Tripo's tiny atlas patches. Very dark and very bright areas (mouth, teeth, eyes) are protected, so faces keep their detail.
usage: python tools/ue/zombie_filter.py <id> [<id> ...]"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
for mid in sys.argv[1:]:
    d = os.path.join(ROOT, "ue_export", "zombies", mid)
    raw = Image.open(os.path.join(d, "basecolor_raw.png")).convert("RGB")
    closed = raw.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7)).filter(ImageFilter.GaussianBlur(0.6))
    luma = np.asarray(raw.convert("L"), dtype=np.float32) / 255
    # only large dark / bright shapes count: a median first, so the thin pattern lines themselves are not protected
    med = np.asarray(raw.convert("L").filter(ImageFilter.MedianFilter(9)), dtype=np.float32) / 255
    prot = np.clip((0.13 - med) / 0.05, 0, 1) + np.clip((med - 0.72) / 0.08, 0, 1)
    prot = Image.fromarray((np.clip(prot, 0, 1) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(5))
    m = np.asarray(prot, dtype=np.float32)[..., None] / 255
    r, c = np.asarray(raw, dtype=np.float32), np.asarray(closed, dtype=np.float32)
    out = r + (c - r) * 0.65 * (1 - np.clip(m * 1.5, 0, 1))
    # Tripo leaves surfaces it never saw (under the arms) black. They show when an arm lifts, so large black patches below the chin
    # become a shadowed version of the body's average colour. The opening keeps small dark details such as tears and seams.
    size = raw.size
    body = np.asarray(Image.open(os.path.join(d, "body_mask.png")).convert("L").resize(size), dtype=np.float32) / 255 > .5
    dark = Image.fromarray(((luma < .045) * 255).astype("uint8"))
    blob = dark.filter(ImageFilter.MinFilter(11)).filter(ImageFilter.MaxFilter(15))
    blob = np.asarray(blob.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32)[..., None] / 255 * body[..., None]
    lit = (luma > .08) & body
    fill = r[lit].mean(axis=0) * .42
    print(mid, "black patch share %.2f%%" % (float((blob > .5).mean()) * 100), "fill", fill.round())
    out = out + (fill - out) * blob
    Image.fromarray(np.clip(out, 0, 255).astype("uint8")).save(os.path.join(d, "basecolor.png"))
    print(mid, "filtered")

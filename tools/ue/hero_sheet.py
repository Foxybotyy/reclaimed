"""Joins hero_preview_blender.py renders into screenshots/heroes/<id>_compare.png (top: original, bottom: cleaned) or <id>.png (cleaned only).
usage: python tools/ue/hero_sheet.py <id> [<id> ...]"""
import os
import sys

from PIL import Image

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "screenshots", "heroes")
TAGS = ("front", "3q", "back", "face", "torso")
for mid in sys.argv[1:]:
    rows = [w for w in ("src", "clean") if os.path.exists(os.path.join(D, "_%s_%s_front.png" % (mid, w)))]
    g = Image.new("RGB", (450 * len(TAGS), 600 * len(rows)))
    for r, w in enumerate(rows):
        for k, t in enumerate(TAGS):
            f = os.path.join(D, "_%s_%s_%s.png" % (mid, w, t))
            g.paste(Image.open(f).convert("RGB").resize((450, 600)), (k * 450, r * 600))
    g.save(os.path.join(D, "%s_%s.png" % (mid, "compare" if len(rows) == 2 else "clean")))
    print("sheet", mid, rows)

"""Contact sheet of a zombie's animation previews. usage: python tools/ue/zombie_contact.py <id> [out.png]"""
import os, sys
from PIL import Image, ImageDraw
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
mid = sys.argv[1]
pv = os.path.join(ROOT, "ue_export", "zombies", mid, "preview")
names = ["Shamble", "Lurch", "Menace", "Grab", "Stagger", "Collapse"]
W, H = 270, 360
s = Image.new("RGB", (W * 6, H * 6))
for r, n in enumerate(names):
    for c in range(6):
        p = os.path.join(pv, "%s_%d.png" % (n, c))
        if os.path.exists(p):
            s.paste(Image.open(p).convert("RGB").resize((W, H)), (c * W, r * H))
    ImageDraw.Draw(s).text((6, r * H + 4), n, fill=(255, 255, 0))
s.save(sys.argv[2] if len(sys.argv) > 2 else os.path.join(pv, "sheet.png"))

"""Draws the measuring grid on hero_grid_blender.py's renders: thin lines every 5 cm, bold labelled lines every 10 cm, metres from the
feet (up) and from the centre line (across; front view + = the character's left, side view + = its back).
usage: python tools/ue/hero_grid_overlay.py <id> <height>"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "screenshots", "heroes")
mid, h = sys.argv[1], float(sys.argv[2])
for view in ("front", "side"):
    f = os.path.join(D, "grid_%s_%s.png" % (mid, view))
    im = Image.open(f).convert("RGB")
    W, H = im.size
    ppm = H / (h + 0.1)
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    def zy(z):
        return H - (z + 0.05) * ppm
    def xx(x):
        return W / 2 + x * ppm
    k = 0
    while k * 0.05 <= h + 0.05:
        z = k * 0.05
        y = zy(z)
        bold = k % 2 == 0
        d.line([(0, y), (W, y)], fill=(255, 210, 0) if bold else (0, 200, 255), width=2 if bold else 1)
        if bold:
            d.text((4, y - 24), "%.1f" % z, fill=(255, 255, 0), font=font)
        k += 1
    k = 0
    while k * 0.05 <= W / 2 / ppm:
        for sgn in (1, -1):
            x = sgn * k * 0.05
            bold = k % 2 == 0
            d.line([(xx(x), 0), (xx(x), H)], fill=(255, 210, 0) if bold else (0, 200, 255), width=2 if bold else 1)
            if bold and sgn == 1 or (bold and k > 0):
                d.text((xx(x) + 3, 4), "%+.1f" % x, fill=(255, 255, 0), font=font)
        k += 1
    im.save(f.replace(".png", "_g.png"))
print("grid drawn", mid)

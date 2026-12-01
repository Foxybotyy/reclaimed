"""Draws the map the minimap and the full map (M) show: a flat, dark, modern plan of the explorable city.

Sources: the street / district layout (tools/citygen/src/world/layout.js, read through node) and the building
footprints in game/level/level.json (tall collision boxes plus the walk-in buildings).
usage: python tools/ue/make_map.py      -> ue_export/map/city_map.png (2048 x 1280) and map_meta.json
Map frame (Godot metres): x -490..510 (east), z -200..425 (south); UE x = godot x * 100, UE y = godot z * 100.
"""
import json
import os
import random
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "ue_export", "map")
os.makedirs(OUT, exist_ok=True)

X0, X1, Z0, Z1 = -490.0, 510.0, -200.0, 425.0
W, H = 2048, 1280
SX, SZ = W / (X1 - X0), H / (Z1 - Z0)


def P(x, z):
    return ((x - X0) * SX, (z - Z0) * SZ)


def R(x0, z0, x1, z1):
    a, b = P(x0, z0), P(x1, z1)
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]


lay = json.loads(subprocess.run(
    ["node", "-e", "import('./tools/citygen/src/world/layout.js').then(m=>console.log(JSON.stringify({STREETS:m.STREETS,CANAL:m.CANAL,"
     "CANAL_X:m.CANAL_X,CANAL_E:m.CANAL_E,BRIDGE:m.BRIDGE,FOOTBRIDGE:m.FOOTBRIDGE,PARK:m.PARK,HARBOUR:m.HARBOUR,INDUSTRIAL:m.INDUSTRIAL,"
     "SUBWAY:m.SUBWAY,VACANT:m.VACANT,PLAY_BOUNDS:m.PLAY_BOUNDS,RELAY:m.RELAY})))"],
    cwd=ROOT, capture_output=True, text=True, check=True).stdout)
level = json.load(open(os.path.join(ROOT, "game", "level", "level.json")))

# --- base ------------------------------------------------------------------------------------------------------
img = Image.new("RGBA", (W, H), (20, 23, 28, 255))
d = ImageDraw.Draw(img, "RGBA")

INK = (214, 220, 228, 255)
NOTE = (255, 176, 82, 255)
LINE = (84, 91, 102, 255)
ROAD = (96, 103, 114, 255)
WATER = (22, 66, 92, 255)
GREEN = (31, 58, 42, 255)
BUILD = (44, 49, 58, 255)
BUILD_EDGE = (66, 72, 83, 255)
YARD = (28, 32, 38, 255)

# districts
pk = lay["PARK"]
d.rectangle(R(pk["x0"], pk["z0"], pk["x1"], pk["z1"]), fill=GREEN)
ind = lay["INDUSTRIAL"]
d.rectangle(R(ind["x0"], ind["z0"], ind["x1"], ind["z1"]), fill=YARD)
hb = lay["HARBOUR"]
d.rectangle(R(hb["x0"], hb["z0"], hb["x1"], hb["z1"]), fill=YARD)
# water: the canal from the west edge to the harbour, the harbour basin, the flooded street, the pond
c = lay["CANAL"]
d.rectangle(R(-1200, c["zTop0"], lay["CANAL_E"], c["zTop1"]), fill=WATER)
d.rectangle(R(hb["basin"]["x0"], hb["basin"]["z0"], hb["basin"]["x1"], hb["basin"]["z1"]), fill=WATER)
fl = hb["flooded"]
d.rectangle(R(fl["x0"], fl["z0"], fl["x1"], fl["z1"]), fill=(26, 74, 92, 255))
pd = pk["pond"]
a, b = P(pd["cx"] - pd["rx"], pd["cz"] - pd["rz"]), P(pd["cx"] + pd["rx"], pd["cz"] + pd["rz"])
d.ellipse([a[0], a[1], b[0], b[1]], fill=WATER, outline=LINE)
# rail yard tracks
rz0, rz1 = ind["rail"]["z0"], ind["rail"]["z1"]
for k in range(5):
    z = rz0 + 4 + k * 6.5
    d.line([P(ind["x0"], z), P(ind["x1"], z)], fill=(60, 66, 76, 255), width=2)
    for x in np.arange(ind["x0"], ind["x1"], 3.0):
        d.line([P(x, z - 0.9), P(x, z + 0.9)], fill=(60, 66, 76, 200), width=1)
# streets
for s in lay["STREETS"]:
    d.rectangle(R(s["x0"], s["z0"], s["x1"], s["z1"]), fill=ROAD)
for s in lay["STREETS"]:
    d.rectangle(R(s["x0"], s["z0"], s["x1"], s["z1"]), outline=(112, 120, 132, 255), width=1)
# bridges over the canal
for br in (lay["BRIDGE"], lay["FOOTBRIDGE"]):
    d.rectangle(R(br["x0"], c["zTop0"] - 1, br["x1"], c["zTop1"] + 1), fill=ROAD, outline=LINE, width=2)
# canal banks
for z in (c["zTop0"], c["zTop1"]):
    d.line([P(-1200, z), P(lay["CANAL_E"], z)], fill=LINE, width=2)

# buildings: tall collision boxes standing on the ground, and the walk-in buildings
foot = []
for bx in level["colliders"]["boxes"]:
    cx, cy, cz, sx, sy, sz = bx
    if sy > 3.0 and cy - sy / 2 < 1.5 and min(sx, sz) > 2.0 and sx * sz > 12:
        foot.append((cx - sx / 2, cz - sz / 2, cx + sx / 2, cz + sz / 2))
for e in level["markers"].get("enterable", []):
    foot.append((e["x0"], e["z0"], e["x1"], e["z1"]))
# halls and warehouses (their collision is thin walls), read from the district builder
import re  # noqa: E402
src = open(os.path.join(ROOT, "tools", "citygen", "src", "world", "districts.js"), encoding="utf-8").read()
sheds = [tuple(float(v) for v in m.groups()) for m in re.finditer(r"this\.shed\((-?[\d.]+), (-?[\d.]+), (-?[\d.]+), (-?[\d.]+),", src)]
foot += sheds
for f in foot:
    d.rectangle(R(*f), fill=BUILD, outline=BUILD_EDGE, width=1)
# hatch the walk-in buildings so they read as "can enter"
for e in level["markers"].get("enterable", []):
    rr = R(e["x0"], e["z0"], e["x1"], e["z1"])
    for t in np.arange(rr[0] - (rr[3] - rr[1]), rr[2], 5):
        d.line([(max(rr[0], t), rr[1] + max(0, rr[0] - t)), (min(rr[2], t + (rr[3] - rr[1])), rr[1] + min(rr[3] - rr[1], rr[2] - t))], fill=(84, 91, 102, 150), width=1)
    if e.get("climb"):
        d.rectangle(rr, outline=NOTE, width=3)

# corrugated roofs on the halls: ridge lines
for (x0, z0, x1, z1) in sheds:
    for z in np.arange(z0 + 9, z1, 9):
        d.line([P(x0, z), P(x1, z)], fill=(62, 68, 78, 255), width=1)
# chimney, water tower and tanks
for (x, z, r_, t) in ((-220, 364, 4, "chimney"), (220, 362, 5, "water tower"), (170, 358, 6, ""), (262, 374, 6, "")):
    px, pz = P(x, z)
    d.ellipse([px - r_ * SX, pz - r_ * SZ, px + r_ * SX, pz + r_ * SZ], fill=BUILD, outline=LINE, width=2)
# park trees
r2 = random.Random(3)
for _ in range(900):
    x, z = r2.uniform(pk["x0"] + 4, pk["x1"] - 4), r2.uniform(pk["z0"] + 4, pk["z1"] - 4)
    if ((x - pd["cx"]) / (pd["rx"] + 4)) ** 2 + ((z - pd["cz"]) / (pd["rz"] + 4)) ** 2 < 1:
        continue
    px, pz = P(x, z)
    rad = r2.uniform(2.0, 4.0)
    d.ellipse([px - rad, pz - rad, px + rad, pz + rad], fill=(44, 82, 58, 210))

# subway entrances
for e in lay["SUBWAY"]["entrances"]:
    rr = R(e["x0"], e["z0"], e["x1"], e["z1"])
    d.rectangle(rr, fill=(20, 23, 28, 255))
    cxp, czp = (rr[0] + rr[2]) / 2, (rr[1] + rr[3]) / 2
    d.ellipse([cxp - 9, czp - 9, cxp + 9, czp + 9], fill=NOTE, outline=(20, 23, 28, 255), width=2)

# the play area's edge (invisible walls): darker beyond it
pb = lay["PLAY_BOUNDS"]
inside = R(pb["x0"], pb["wallZ0"], pb["x1"], pb["z1"])
mask = Image.new("L", (W, H), 170)
ImageDraw.Draw(mask).rectangle(inside, fill=0)
shade = Image.new("RGBA", (W, H), (8, 9, 12, 255))
img = Image.composite(shade, img, mask)
d = ImageDraw.Draw(img, "RGBA")
d.rectangle(inside, outline=LINE, width=2)

# the north ground (tools/ue/north.py)
NPATH = os.path.join(OUT, "..", "north", "layout.json")
if os.path.exists(NPATH):
    nl = json.load(open(NPATH))
    for x0, y0, x1, y1 in nl["plots"]:
        d.rectangle(R(x0 / 100, y0 / 100, x1 / 100, y1 / 100), fill=(30, 46, 34, 255), outline=(44, 66, 50, 255))
    yd = nl["yard"]
    d.rectangle(R(yd[0] / 100, yd[1] / 100, yd[2] / 100, yd[3] / 100), fill=(38, 37, 34, 255), outline=LINE, width=2)
    for x0, y0, x1, y1 in nl["roads"]:
        d.rectangle(R(x0 / 100, y0 / 100, x1 / 100, y1 / 100), fill=ROAD)
    for f in nl["foot"]:
        d.rectangle(R(f[0] / 100, f[1] / 100, f[2] / 100, f[3] / 100), fill=BUILD, outline=BUILD_EDGE, width=1)

# labels
fonts = ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
fpath = next(f for f in fonts if os.path.exists(f))
ital = "C:/Windows/Fonts/segoeui.ttf" if os.path.exists("C:/Windows/Fonts/segoeui.ttf") else fpath


def label(text, x, z, size=30, fill=INK, angle=0.0, font=None, spacing=4):
    f = ImageFont.truetype(font or fpath, size)
    tw = sum(f.getbbox(ch)[2] for ch in text) + spacing * (len(text) - 1)
    th = size + 8
    layer = Image.new("RGBA", (int(tw + 20), int(th + 20)), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    xx = 10
    for ch in text:
        ld.text((xx + 1, 11), ch, font=f, fill=(0, 0, 0, 170))
        ld.text((xx, 10), ch, font=f, fill=fill)
        xx += f.getbbox(ch)[2] + spacing
    if angle:
        layer = layer.rotate(angle, expand=True, resample=Image.BICUBIC)
    px, pz = P(x, z)
    img.alpha_composite(layer, (int(px - layer.width / 2), int(pz - layer.height / 2)))


label("THE CANAL", -200, (c["zTop0"] + c["zTop1"]) / 2, 26, (170, 196, 214, 255), spacing=10)
label("THE CANAL", 200, (c["zTop0"] + c["zTop1"]) / 2, 26, (170, 196, 214, 255), spacing=10)
label("OLD TOWN", -110, 108, 38, spacing=12)
label("NORTH QUARTER", -340, -152, 24, spacing=6)
label("SCRAPYARD", 254, -130, 22, NOTE, spacing=5)
label("ALLOTMENTS", 0, -160, 20, (150, 190, 160, 255), spacing=5)
label("MARKET ST.", -150, 20, 22, font=ital, spacing=3)
label("OVERGROWN PARK", (pk["x0"] + pk["x1"]) / 2, 196, 21, (150, 190, 160, 255), spacing=3)
label("pond", pd["cx"], pd["cz"], 22, INK, font=ital)
label("glasshouse", pk["glasshouse"]["x"], pk["glasshouse"]["z"] + 18, 18, font=ital)
label("FLOODED HARBOUR", 405, -100, 22, INK, spacing=5)
label("INDUSTRIAL ZONE", 0, 340, 34, spacing=10)
label("RAIL YARD", 200, (rz0 + rz1) / 2, 22, INK, spacing=6)
label("SOUTH BLVD", 120, 158, 18, spacing=4)
label("RELAY CAMP", lay["RELAY"]["x"] + 6, lay["RELAY"]["z"] - 30, 20, NOTE, font=ital)
label("subway", -36, 86, 18, NOTE, font=ital)
# a hand-drawn note and the climbable tower
for e in level["markers"].get("enterable", []):
    if e.get("climb"):
        label("tall tower - roof access", e["x1"] + 52, (e["z0"] + e["z1"]) / 2, 18, NOTE, font=ital)
label("boil or filter the canal water!", -340, -80, 18, NOTE, angle=2, font=ital)
label("halls - good scrap", -200, 292, 18, NOTE, font=ital)

# compass rose (north = -z, up on the map)
cx, cz = W - 120, 120
d.ellipse([cx - 62, cz - 62, cx + 62, cz + 62], outline=INK, width=2)
d.polygon([(cx, cz - 70), (cx - 14, cz), (cx + 14, cz)], fill=INK)
d.polygon([(cx, cz + 70), (cx - 14, cz), (cx + 14, cz)], outline=INK, fill=(20, 23, 28, 255))
fN = ImageFont.truetype(fpath, 30)
d.text((cx - 10, cz - 112), "N", font=fN, fill=INK)
# scale bar: 100 m
sb = 100 * SX
d.rectangle([60, H - 70, 60 + sb, H - 62], fill=INK)
d.rectangle([60 + sb / 2, H - 70, 60 + sb, H - 62], fill=(20, 23, 28, 255), outline=INK)
d.text((60, H - 100), "0          50         100 m", font=ImageFont.truetype(fpath, 18), fill=INK)

img = img.convert("RGB")
img.save(os.path.join(OUT, "city_map.png"))
json.dump({"x0": X0, "x1": X1, "z0": Z0, "z1": Z1, "w": W, "h": H}, open(os.path.join(OUT, "map_meta.json"), "w"))
print("map", len(foot), "footprints")

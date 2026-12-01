"""Paints the lily pad / water lily texture (ue_export/textures/T_gen_lily.png, 1024x512 RGBA, same layout as citygen's
lilyTexture: the pad disc centred at (256, 256), radius 250, on the left; the flower on the right half). Waxy dark green
with branching veins, mottling, a reddish rolled rim, insect holes and yellowed, decaying patches; alpha cuts the holes
and the tattered edge. ue_lily.py imports it over /Game/Reclaimed/Textures/T_gen_lily.
usage: python tools/ue/lily_texture.py"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "ue_export", "textures", "T_gen_lily.png")
W, H = 1024, 512
rng = np.random.default_rng(7)


def noise(scale, octaves=4, seed=0):
    r = np.random.default_rng(seed)
    acc = np.zeros((H, W), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        s = max(2, int(scale * 2 ** o))
        small = r.random((s, s * 2)).astype(np.float32)
        img = Image.fromarray((small * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
        acc += amp * np.asarray(img, np.float32) / 255.0
        tot += amp
        amp *= 0.5
    return acc / tot


yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
cx, cy, R = 256.0, 256.0, 246.0
dx, dy = xx - cx, yy - cy
rad = np.sqrt(dx * dx + dy * dy)
ang = np.arctan2(dy, dx)
n1, n2, n3 = noise(6, 5, 1), noise(20, 3, 2), noise(3, 4, 3)
# ragged outline: radius wobbles a few pixels, with a couple of bites
edge_r = R - 6 * n2 - 10 * (n3 > 0.72)
inside = rad < edge_r
t = np.clip(rad / R, 0, 1)

# base waxy green: darker centre, slightly olive towards the rim, mottled
base = np.stack([0.045 + 0.03 * t, 0.095 + 0.035 * t, 0.022 + 0.012 * t], -1)
mott = (n1 - 0.5)[..., None] * np.array([0.03, 0.05, 0.012])
col = base + mott
# fine leaf cells
cells = (noise(60, 2, 4) - 0.5)[..., None] * np.array([0.02, 0.03, 0.01])
col += cells

# veins: 22 primaries from the centre, gently curving, splitting twice
img = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(img)
for i in range(22):
    a0 = i / 22 * 2 * math.pi + rng.uniform(-0.05, 0.05)
    pts, a, r = [], a0, 6.0
    bend = rng.uniform(-0.25, 0.25)
    while r < R * 0.97:
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        r += 6
        a += bend * 0.012
    d.line(pts, fill=150, width=3)
    for frac_ in (0.45, 0.7):
        k = int(len(pts) * frac_)
        if k < 2:
            continue
        sx, sy = pts[k]
        b = a0 + rng.choice([-1, 1]) * rng.uniform(0.15, 0.3)
        sub = [(sx + math.cos(b) * s, sy + math.sin(b) * s) for s in range(0, int(R * (1 - frac_) * 0.9), 6)]
        if len(sub) > 1:
            d.line(sub, fill=90, width=2)
veins = np.asarray(img.filter(ImageFilter.GaussianBlur(1.0)), np.float32) / 255.0
col += veins[..., None] * np.array([0.035, 0.045, 0.012])

# rolled rim: a reddish-brown band, lighter on its lip
rim = np.clip((rad - (edge_r - 9)) / 9, 0, 1)
col = col * (1 - rim[..., None] * 0.6) + rim[..., None] * np.array([0.13, 0.05, 0.03]) * 0.6
# yellowed, decaying patches near the rim and a few brown spots
decay = np.clip((n3 - 0.62) * 4, 0, 1) * np.clip((t - 0.55) * 3, 0, 1)
col = col * (1 - decay[..., None] * 0.7) + decay[..., None] * np.array([0.17, 0.14, 0.04]) * 0.7
spots = (noise(40, 2, 5) > 0.78) & inside
col[spots] = col[spots] * 0.55 + np.array([0.12, 0.08, 0.03]) * 0.45
# centre where the stalk meets the pad
cen = np.clip(1 - rad / 10, 0, 1)
col = col * (1 - cen[..., None] * 0.6) + cen[..., None] * np.array([0.25, 0.30, 0.12]) * 0.6

alpha = inside.astype(np.float32)
# insect holes (ragged)
for _ in range(9):
    hr = rng.uniform(R * 0.15, R * 0.85)
    ha = rng.uniform(0, 2 * math.pi)
    hx, hy, s = cx + math.cos(ha) * hr, cy + math.sin(ha) * hr, rng.uniform(3, 9)
    hole = np.sqrt((xx - hx) ** 2 + (yy - hy) ** 2) < s * (0.8 + 0.4 * n2)
    alpha[hole] = 0
    ring = (np.sqrt((xx - hx) ** 2 + (yy - hy) ** 2) < s * 1.8) & ~hole & inside
    col[ring] = col[ring] * 0.6 + np.array([0.18, 0.12, 0.05]) * 0.4

# flower (right half): white-pink petals radiating from a yellow heart, petal veins and soft shading
fx, fy = 770.0, 256.0
fdx, fdy = xx - fx, yy - fy
fr = np.sqrt(fdx ** 2 + fdy ** 2) / 200.0
fa = np.arctan2(fdy, fdx)
flower = fr < 1.0
petal = 0.5 + 0.5 * np.cos(fa * 14)
fcol = np.stack([0.85 + 0.1 * petal, 0.80 + 0.08 * petal, 0.82 + 0.08 * petal], -1) * (0.75 + 0.25 * (1 - fr))[..., None]
pink = np.clip(fr - 0.45, 0, 1)[..., None] * np.array([0.05, -0.18, -0.08])
fcol = fcol + pink
heart = np.clip(1 - fr / 0.22, 0, 1)[..., None]
fcol = fcol * (1 - heart) + heart * np.array([0.85, 0.62, 0.12])
col = np.where(flower[..., None] & (xx > 512)[..., None], fcol, col)
alpha = np.where(flower & (xx > 512), 1.0, alpha)

rgb = np.clip(col, 0, 1) ** (1 / 2.2)  # linear -> sRGB
out = np.dstack([rgb, alpha[..., None]])
os.makedirs(os.path.dirname(OUT), exist_ok=True)
Image.fromarray((out * 255).astype(np.uint8), "RGBA").save(OUT)
print("lily texture", OUT)

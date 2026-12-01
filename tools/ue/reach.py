"""Reachability scan of the exported colliders (no engine needed): voxelises every collider (0.5 m x 0.5 m x 0.25 m), then
floods from the player start with the character's capsule (30 cm radius, 1.8 m tall, 50 cm step, any drop). Writes a
picture and lists what the player cannot reach, and the "traps": places you can drop into but never leave.
usage: python tools/ue/reach.py [out.png]   (run after export_ue.mjs)"""
import json
import os
import sys
from collections import deque

import numpy as np
from PIL import Image

X0, X1, Y0, Y1, Z0, Z1 = [int(v) for v in os.environ.get("REACH_BOX", "-50000,52000,-20000,44000,-1200,1300").split(",")]
RES, ZRES, RAD = [float(v) for v in os.environ.get("REACH_RES", "50,25,30").split(",")]
NX, NY, NZ = int((X1 - X0) / RES), int((Y1 - Y0) / RES), int((Z1 - Z0) / ZRES)
CLEAR = int(180 / ZRES)
STEP = int(50 / ZRES)
man = json.load(open("ue_export/manifest.json"))
solid = np.zeros((NX, NY, NZ), dtype=bool)


def rot(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


gx = X0 + (np.arange(NX) + 0.5) * RES
gy = Y0 + (np.arange(NY) + 0.5) * RES
gz = Z0 + (np.arange(NZ) + 0.5) * ZRES
for c in man["colliders"]:
    R, loc = rot(c["q"]), np.array(c["loc"], float)
    ext = np.array(c["ext"], float) + np.array([RAD, RAD, 0.0])
    half = np.abs(R) @ ext
    i0, i1 = np.searchsorted(gx, loc[0] - half[0]), np.searchsorted(gx, loc[0] + half[0])
    j0, j1 = np.searchsorted(gy, loc[1] - half[1]), np.searchsorted(gy, loc[1] + half[1])
    k0, k1 = np.searchsorted(gz, loc[2] - half[2]), np.searchsorted(gz, loc[2] + half[2])
    if i0 >= i1 or j0 >= j1 or k0 >= k1:
        continue
    if np.allclose(R, np.eye(3), atol=1e-4):
        solid[i0:i1, j0:j1, k0:k1] = True
        continue
    # rotated box: test the voxels of its bounding box, layer by layer
    xx, yy = np.meshgrid(gx[i0:i1] - loc[0], gy[j0:j1] - loc[1], indexing="ij")
    for k in range(k0, k1):
        dz = gz[k] - loc[2]
        a = R[0, 0] * xx + R[1, 0] * yy + R[2, 0] * dz
        b = R[0, 1] * xx + R[1, 1] * yy + R[2, 1] * dz
        d = R[0, 2] * xx + R[1, 2] * yy + R[2, 2] * dz
        solid[i0:i1, j0:j1, k] |= (np.abs(a) <= ext[0]) & (np.abs(b) <= ext[1]) & (np.abs(d) <= ext[2])

# standable voxels: solid below, a capsule's height of air above
air = ~solid
clear = np.ones_like(air)
for n in range(CLEAR):
    clear[:, :, :NZ - n] &= air[:, :, n:]
    if n:
        clear[:, :, NZ - n:] = False
stand = np.zeros_like(air)
stand[:, :, 1:] = solid[:, :, :-1] & clear[:, :, 1:]
levels = {}
for i, j, k in zip(*np.nonzero(stand)):
    levels.setdefault((int(i), int(j)), []).append(int(k))
print("standable voxels", sum(len(v) for v in levels.values()), "columns", len(levels))


def neighbours(i, j, k):
    """cells one move from (i, j, k): step up to STEP, or walk off and fall (the air column must be free)."""
    for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        n = levels.get((i + a, j + b))
        if not n:
            continue
        if i + a < 0 or j + b < 0 or i + a >= NX or j + b >= NY:
            continue
        for m in n:
            if m > k + STEP:
                continue
            if m >= k:
                if clear[i + a, j + b, m] and clear[i, j, min(m, NZ - 1)]:
                    yield (i + a, j + b, m)
            elif clear[i + a, j + b, k]:  # falls from k to m if nothing is in the way
                if air[i + a, j + b, m:k].all():
                    yield (i + a, j + b, m)


def seed_of(x, y, z):
    i, j = int((x - X0) / RES), int((y - Y0) / RES)
    best = None
    for r in range(0, 12):
        for a in range(-r, r + 1):
            for b in range(-r, r + 1):
                for m in levels.get((i + a, j + b), []):
                    d = abs(m - (z - Z0) / ZRES)
                    if best is None or d < best[0]:
                        best = (d, (i + a, j + b, m))
        if best:
            return best[1]
    raise RuntimeError("no standable cell near start")


start = seed_of(*[float(v) for v in (sys.argv[2:5] or (200, 2400, 0))])
seen = {start}
q = deque([start])
back = {}  # reverse edges, to find the cells from which the start cannot be reached
while q:
    c = q.popleft()
    for n in neighbours(*c):
        back.setdefault(n, []).append(c)
        if n not in seen:
            seen.add(n)
            q.append(n)
home = {start}
q = deque([start])
while q:
    c = q.popleft()
    for p in back.get(c, ()):
        if p not in home:
            home.add(p)
            q.append(p)
traps = seen - home
print("reachable", len(seen), "of which one-way traps", len(traps))

img = np.zeros((NY, NX, 3), dtype=np.uint8)
ground = np.zeros((NX, NY), dtype=bool)
for (i, j), n in levels.items():
    ground[i, j] = True
    img[j, i] = (70, 40, 40)
reach = np.zeros((NX, NY), dtype=bool)
for i, j, k in seen:
    reach[i, j] = True
    img[j, i] = (60, 170, 80)
trap = np.zeros((NX, NY), dtype=bool)
for i, j, k in traps:
    trap[i, j] = True
    img[j, i] = (240, 180, 30)
out = sys.argv[1] if len(sys.argv) > 1 else "screenshots/reach/reach.png"
Image.fromarray(img[::-1]).save(out)
PTS = os.environ.get("REACH_POINTS")
if PTS:
    for name, x, y, z in json.loads(PTS):
        i, j = int((x - X0) / RES), int((y - Y0) / RES)
        ok = [k for r in range(0, 6) for a2 in range(-r, r + 1) for b2 in range(-r, r + 1) for k in levels.get((i + a2, j + b2), []) if (i + a2, j + b2, k) in seen and abs(Z0 + k * ZRES - z) < 80]
        print("POINT", name, "reachable" if ok else "NOT reachable", x, y, z)
print("reach area m2", reach.sum() * 0.25, "unreached ground m2", (ground & ~reach).sum() * 0.25, "trap m2", trap.sum() * 0.25)
# reachable rectangle, and where the unreached ground is (coarse 25 m grid)
ri, rj = np.nonzero(reach)
print("reach bbox x", X0 + ri.min() * RES, X0 + ri.max() * RES, "y", Y0 + rj.min() * RES, Y0 + rj.max() * RES)
np.save(out + ".npy", np.stack([reach, ground & ~reach, trap]))

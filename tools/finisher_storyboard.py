"""Storyboard of the proposed cinematic finishers (screenshots/finishers/finisher_storyboard.png), drawn with 2D puppets so the
moves can be chosen before any animation is built. usage: python tools/finisher_storyboard.py"""
import math
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "screenshots", "finishers")
os.makedirs(OUT, exist_ok=True)

PW, PH = 520, 300          # panel
LW = 330                   # left caption column
GAP = 14
S = 1.35                   # px per cm
GROUND = 262               # ground line in a panel

PLAYER = (232, 229, 222)
PLAYER_DK = (170, 166, 158)
JOINT = (214, 122, 60)
ZOMBIE = (176, 92, 48)
ZOMBIE_DK = (118, 64, 36)
SKIN = (150, 140, 112)
DOG = (120, 116, 108)
DOG_DK = (84, 80, 74)
STEEL = (210, 214, 220)
ACCENT = (240, 190, 90)
TEXT = (236, 230, 214)
DIM = (160, 152, 136)


def font(size, bold=False):
    for f in (("segoeuib.ttf" if bold else "segoeui.ttf"), ("arialbd.ttf" if bold else "arial.ttf")):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


F_T, F_B, F_S, F_H = font(30, True), font(19, True), font(16), font(42, True)


def seg(d, a, b, w, col):
    d.line([a, b], fill=col, width=w)
    r = w // 2
    for p in (a, b):
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)


def limb(p, ang, length, facing):
    """angle in degrees: 0 points down, positive swings toward where the figure faces"""
    a = math.radians(ang)
    return (p[0] + facing * math.sin(a) * length * S, p[1] + math.cos(a) * length * S)


def human(d, ox, pose, col, dk, facing=1, head=None, joint=None):
    """side-view figure. pose: x (cm), hip (pelvis height cm), lean (torso tilt, degrees forward), neck (head tilt),
    arms / legs as (upper, lower) world angles, back limb first."""
    px = ox + pose.get("x", 0) * S
    hip = (px, GROUND - pose.get("hip", 95) * S)
    lean = math.radians(pose.get("lean", 0))
    sh = (hip[0] + facing * math.sin(lean) * 55 * S, hip[1] - math.cos(lean) * 55 * S)
    nk = math.radians(pose.get("lean", 0) + pose.get("neck", 0))
    hd = (sh[0] + facing * math.sin(nk) * 17 * S, sh[1] - math.cos(nk) * 17 * S)
    parts = []
    for side, c in (("b", dk), ("f", col)):
        u, l = pose.get("leg" + side, (0, 0))
        k = limb(hip, u, 45, facing)
        parts.append(("leg", c, hip, k, limb(k, l, 45, facing)))
    for side, c in (("b", dk), ("f", col)):
        u, l = pose.get("arm" + side, (8, 20))
        e = limb(sh, u, 30, facing)
        parts.append(("arm", c, sh, e, limb(e, l, 28, facing)))
    out = {}
    for kind, c, a, b, e in parts[:2]:
        seg(d, a, b, int(15 * S), c)
        seg(d, b, e, int(13 * S), c)
    seg(d, hip, sh, int(26 * S), col)
    seg(d, sh, hd, int(9 * S), col)
    hr = 11 * S
    d.ellipse([hd[0] - hr, hd[1] - hr, hd[0] + hr, hd[1] + hr], fill=head or col)
    for i, (kind, c, a, b, e) in enumerate(parts[2:]):
        seg(d, a, b, int(11 * S), c)
        seg(d, b, e, int(9 * S), c)
        out["hand" + ("b" if i == 0 else "f")] = e
    if joint:
        for p in (hip, sh):
            d.ellipse([p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4], fill=joint)
    out.update(head=hd, sh=sh, hip=hip)
    return out


def dog(d, ox, pose, facing=1):
    x = ox + pose.get("x", 0) * S
    y = GROUND - pose.get("y", 45) * S
    pitch = math.radians(pose.get("pitch", 0))
    L = 48 * S
    fx, fy = x + facing * math.cos(pitch) * L, y - math.sin(pitch) * L
    bx, by = x - facing * math.cos(pitch) * L, y + math.sin(pitch) * L
    for (sx, sy), lg, c in (((bx, by), pose.get("hind", (10, -10)), DOG_DK), ((fx, fy), pose.get("fore", (-10, 10)), DOG_DK)):
        k = limb((sx, sy), lg[0], 24, facing)
        seg(d, (sx, sy), k, int(9 * S), c)
        seg(d, k, limb(k, lg[1], 22, facing), int(7 * S), c)
    seg(d, (bx, by), (fx, fy), int(30 * S), DOG)
    tail = limb((bx, by), -130 + pose.get("pitch", 0), 32, facing)
    seg(d, (bx, by), tail, int(6 * S), DOG)
    hp = math.radians(pose.get("pitch", 0) + pose.get("head", 10))
    hx, hy = fx + facing * math.cos(hp) * 22 * S, fy - math.sin(hp) * 22 * S
    seg(d, (fx, fy), (hx, hy), int(16 * S), DOG)
    mz = (hx + facing * 14 * S, hy + 3 * S)
    seg(d, (hx, hy), mz, int(11 * S), DOG)
    d.polygon([(hx - facing * 2 * S, hy - 8 * S), (hx + facing * 3 * S, hy - 19 * S), (hx + facing * 7 * S, hy - 7 * S)], fill=DOG_DK)
    return dict(head=(hx, hy), muzzle=mz, body=(x, y))


def knife(d, hand, ang, facing=1, length=26):
    tip = limb(hand, ang, length, facing)
    seg(d, hand, tip, 5, STEEL)
    return tip


def gun(d, hand, ang, facing=1, rifle=False):
    tip = limb(hand, ang, 78 if rifle else 26, facing)
    seg(d, hand, tip, 11 if rifle else 9, (52, 54, 58))
    return tip


def flash(d, p, r=22, col=ACCENT):
    pts = []
    for i in range(16):
        a = i * math.pi / 8
        rr = r if i % 2 == 0 else r * 0.42
        pts.append((p[0] + math.cos(a) * rr, p[1] + math.sin(a) * rr))
    d.polygon(pts, fill=col)


def arc(d, c, r, a0, a1, col=ACCENT, w=3):
    d.arc([c[0] - r, c[1] - r, c[0] + r, c[1] + r], a0, a1, fill=col, width=w)
    a = math.radians(a1)
    e = (c[0] + math.cos(a) * r, c[1] + math.sin(a) * r)
    d.ellipse([e[0] - 5, e[1] - 5, e[0] + 5, e[1] + 5], fill=col)


def wall(d, x0, x1):
    d.rectangle([x0, 40, x1, GROUND], fill=(74, 62, 54))
    for yy in range(48, GROUND, 22):
        off = 0 if (yy // 22) % 2 else 14
        for xx in range(x0 + off, x1, 30):
            d.line([(xx, yy), (xx, yy + 20)], fill=(60, 50, 44), width=2)
        d.line([(x0, yy), (x1, yy)], fill=(60, 50, 44), width=2)


def tag(d, text, xy=(14, 12), col=ACCENT):
    d.rounded_rectangle([xy[0] - 6, xy[1] - 4, xy[0] + 12 + d.textlength(text, font=F_S), xy[1] + 24], 6, fill=(20, 20, 22))
    d.text((xy[0] + 3, xy[1]), text, font=F_S, fill=col)


def cam(d, text):
    w = d.textlength(text, font=F_S)
    d.rounded_rectangle([PW - w - 30, PH - 32, PW - 8, PH - 8], 6, fill=(20, 20, 22))
    d.text((PW - w - 20, PH - 30), text, font=F_S, fill=DIM)


def panel(draw_fn, beat, timing, camera, slow=None):
    im = Image.new("RGB", (PW, PH))
    d = ImageDraw.Draw(im)
    for y in range(PH):
        t = y / PH
        d.line([(0, y), (PW, y)], fill=(int(46 + 30 * t), int(46 + 26 * t), int(50 + 18 * t)))
    d.rectangle([0, GROUND, PW, PH], fill=(40, 38, 34))
    d.line([(0, GROUND), (PW, GROUND)], fill=(96, 90, 78), width=2)
    draw_fn(d)
    tag(d, beat + "  " + timing)
    if slow:
        tag(d, slow, (PW - 30 - d.textlength(slow, font=F_S), 12), (130, 200, 255))
    cam(d, camera)
    return im


# ---- the six finishers ------------------------------------------------------------------------------------------------------
Z_LUNGE = dict(x=0, hip=92, lean=28, neck=-12, armb=(70, 85), armf=(80, 95), legb=(-22, -10), legf=(20, 0))


def f1():
    def a(d):
        human(d, 330, Z_LUNGE, ZOMBIE, ZOMBIE_DK, -1, SKIN)
        human(d, 150, dict(hip=88, lean=-14, legb=(-25, -5), legf=(18, 30), armb=(20, 70), armf=(30, 80)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        arc(d, (230, 140), 60, 200, 330)
    def b(d):
        wall(d, 400, PW)
        z = human(d, 330, dict(hip=94, lean=18, neck=10, armb=(150, 160), armf=(140, 150), legb=(-12, 0), legf=(10, 0)), ZOMBIE, ZOMBIE_DK, 1, SKIN)
        h = human(d, 230, dict(hip=94, lean=22, legb=(-20, -5), legf=(18, 10), armb=(70, 80), armf=(80, 95)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        arc(d, (300, 150), 70, 150, 300, (130, 200, 255))
    def c(d):
        wall(d, 400, PW)
        z = human(d, 345, dict(hip=88, lean=24, neck=18, armb=(165, 170), armf=(175, 175), legb=(-10, 8), legf=(5, 12)), ZOMBIE, ZOMBIE_DK, 1, SKIN)
        h = human(d, 240, dict(hip=92, lean=30, legb=(-28, -8), legf=(22, 14), armb=(60, 75), armf=(95, 105)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        knife(d, h["handf"], 105, 1, 24)
        flash(d, (z["head"][0] - 4, z["head"][1] + 6), 18, (200, 40, 30))
    return [panel(a, "1  sidestep", "0.0 s", "low, 3/4 front"), panel(b, "2  collar spin into the wall", "0.4 s", "orbit 90°", "0.3× slow-mo"),
            panel(c, "3  knife to the back of the skull", "0.9 s", "push in, hold")]


def f2():
    def a(d):
        human(d, 320, dict(hip=94, lean=10, neck=-6, armb=(30, 50), armf=(40, 60), legb=(-10, 0), legf=(10, 0)), ZOMBIE, ZOMBIE_DK, -1, SKIN)
        h = human(d, 190, dict(hip=96, lean=-18, legb=(-8, 0), legf=(78, 90), armb=(-20, 10), armf=(30, 60)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        flash(d, (300, GROUND - 45 * S), 16)
    def b(d):
        human(d, 300, dict(hip=50, lean=12, neck=6, armb=(10, 20), armf=(15, 25), legb=(-90, 0), legf=(-80, 10)), ZOMBIE, ZOMBIE_DK, -1, SKIN)
        h = human(d, 360, dict(hip=92, lean=20, legb=(-20, -5), legf=(15, 10), armb=(40, 60), armf=(-50, -40)), PLAYER, PLAYER_DK, -1, joint=JOINT)
    def c(d):
        z = human(d, 300, dict(hip=46, lean=40, neck=24, armb=(-5, 5), armf=(5, 10), legb=(-90, 0), legf=(-80, 10)), ZOMBIE, ZOMBIE_DK, -1, SKIN)
        h = human(d, 362, dict(hip=90, lean=34, legb=(-25, -5), legf=(18, 10), armb=(70, 90), armf=(-30, -20)), PLAYER, PLAYER_DK, -1, joint=JOINT)
        knife(d, h["handb"], 130, -1, 24)
        flash(d, (z["head"][0], z["head"][1]), 16, (200, 40, 30))
    return [panel(a, "1  kick the knee out", "0.0 s", "side, wide"), panel(b, "2  it drops; grab the hood", "0.5 s", "over the shoulder", "0.5× slow-mo"),
            panel(c, "3  one stab, push it down", "1.0 s", "push in to the face")]


def f3():
    def a(d):
        human(d, 290, dict(hip=94, lean=-16, neck=-14, armb=(120, 140), armf=(-40, -60), legb=(-30, -10), legf=(10, 0)), ZOMBIE, ZOMBIE_DK, -1, SKIN)
        h = human(d, 190, dict(hip=94, lean=12, legb=(-20, -5), legf=(20, 10), armb=(20, 40), armf=(90, 92)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        arc(d, (260, 140), 40, 300, 30)
    def b(d):
        human(d, 330, dict(hip=90, lean=-26, neck=-20, armb=(160, 170), armf=(-60, -80), legb=(-38, -20), legf=(15, 10)), ZOMBIE, ZOMBIE_DK, -1, SKIN)
        h = human(d, 170, dict(hip=94, lean=4, legb=(-15, -5), legf=(15, 5), armb=(10, 20), armf=(90, 90)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        gun(d, h["handf"], 90, 1)
    def c(d):
        z = human(d, 360, dict(hip=70, lean=-62, neck=-30, armb=(170, 175), armf=(-120, -130), legb=(-40, -20), legf=(30, 40)), ZOMBIE, ZOMBIE_DK, -1, SKIN)
        h = human(d, 170, dict(hip=94, lean=0, legb=(-15, -5), legf=(15, 5), armb=(10, 20), armf=(96, 96)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        t = gun(d, h["handf"], 96, 1)
        flash(d, (t[0] + 10, t[1]), 16)
        d.line([t, z["head"]], fill=ACCENT, width=2)
        flash(d, z["head"], 14, (200, 40, 30))
    return [panel(a, "1  off-hand shove", "0.0 s", "side-on"), panel(b, "2  it staggers back; aim", "0.35 s", "over the gun", "0.25× slow-mo"),
            panel(c, "3  one shot, it drops", "0.8 s", "follow the fall")]


def f4():
    def a(d):
        human(d, 310, dict(hip=94, lean=8, neck=-28, armb=(40, 60), armf=(50, 70), legb=(-10, 0), legf=(10, 0)), ZOMBIE, ZOMBIE_DK, -1, SKIN)
        h = human(d, 200, dict(hip=94, lean=14, legb=(-22, -5), legf=(20, 10), armb=(110, 120), armf=(140, 150)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        gun(d, h["handf"], 200, 1, rifle=True)
        flash(d, (285, 102), 18)
    def b(d):
        human(d, 330, dict(hip=45, lean=-70, neck=-20, armb=(170, 180), armf=(-130, -150), legb=(40, 60), legf=(60, 80)), ZOMBIE, ZOMBIE_DK, -1, SKIN)
        h = human(d, 200, dict(hip=94, lean=6, legb=(-15, -5), legf=(15, 5), armb=(40, 60), armf=(70, 80)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        gun(d, h["handf"], 75, 1, rifle=True)
    def c(d):
        d.ellipse([300, GROUND - 26, 470, GROUND + 4], fill=ZOMBIE_DK)
        d.ellipse([452, GROUND - 34, 486, GROUND - 6], fill=SKIN)
        h = human(d, 300, dict(hip=94, lean=18, legb=(-20, -5), legf=(15, 5), armb=(110, 140), armf=(130, 150)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        t = gun(d, h["handf"], 150, 1, rifle=True)
        flash(d, t, 15)
    return [panel(a, "1  rifle butt to the jaw", "0.0 s", "low, looking up"), panel(b, "2  it spins to the ground", "0.4 s", "crane up", "0.4× slow-mo"),
            panel(c, "3  finishing shot, point blank", "1.0 s", "top down, hold")]


def f5():
    def a(d):
        dog(d, 360, dict(x=0, y=95, pitch=18, fore=(70, 80), hind=(-60, -40)), -1)
        h = human(d, 180, dict(hip=92, lean=-6, legb=(-20, -5), legf=(20, 10), armb=(30, 40), armf=(120, 160)), PLAYER, PLAYER_DK, 1, joint=JOINT)
    def b(d):
        dg = dog(d, 300, dict(x=0, y=105, pitch=8, head=-10, fore=(20, 10), hind=(-10, 0)), -1)
        h = human(d, 210, dict(hip=88, lean=-20, legb=(-30, -10), legf=(25, 15), armb=(40, 70), armf=(110, 150)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        flash(d, h["handf"], 14)
    def c(d):
        dog(d, 330, dict(x=0, y=24, pitch=-6, fore=(80, 90), hind=(-80, -90)), -1)
        h = human(d, 220, dict(hip=86, lean=26, legb=(-26, -8), legf=(22, 14), armb=(80, 100), armf=(110, 140)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        knife(d, h["handb"], 105, 1, 24)
    return [panel(a, "1  it leaps; forearm up", "0.0 s", "tight side"), panel(b, "2  it clamps the sleeve; turn", "0.3 s", "orbit with the turn", "0.3× slow-mo"),
            panel(c, "3  knife strike; it drops", "0.8 s", "wide, settle")]


def f6():
    def a(d):
        dog(d, 380, dict(x=0, y=70, pitch=22, fore=(60, 70), hind=(-70, -40)), -1)
        h = human(d, 140, dict(hip=94, lean=0, legb=(-15, -5), legf=(15, 5), armb=(20, 30), armf=(80, 82)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        gun(d, h["handf"], 82, 1)
    def b(d):
        dog(d, 300, dict(x=0, y=110, pitch=10, fore=(70, 80), hind=(-80, -50)), -1)
        h = human(d, 140, dict(hip=94, lean=-4, legb=(-15, -5), legf=(15, 5), armb=(30, 40), armf=(70, 72)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        t = gun(d, h["handf"], 70, 1)
        d.line([t, (300, GROUND - 110 * S - 10)], fill=(130, 200, 255), width=1)
    def c(d):
        dog(d, 230, dict(x=0, y=40, pitch=-40, head=-30, fore=(-120, -140), hind=(-160, -150)), -1)
        h = human(d, 140, dict(hip=94, lean=-6, legb=(-15, -5), legf=(15, 5), armb=(30, 40), armf=(64, 64)), PLAYER, PLAYER_DK, 1, joint=JOINT)
        t = gun(d, h["handf"], 64, 1)
        flash(d, (t[0] + 8, t[1] - 4), 15)
    return [panel(a, "1  it launches from 3 m", "0.0 s", "behind the player"), panel(b, "2  time slows; track it", "0.2 s", "swing to the shoulder", "0.2× slow-mo"),
            panel(c, "3  shot; it tumbles past", "0.7 s", "side, follow the dog")]


ROWS = [
    ("A  Wall Pin", "Zombie · knife", "When a zombie lunges at you near a wall. You slip the grab, spin it by the collar into the wall and finish it.", f1),
    ("B  Knee Breaker", "Zombie · unarmed or knife", "Any zombie staggered or on low health. A kick drops it to its knees, then one decisive stab.", f2),
    ("C  Shove and Shoot", "Zombie · pistol", "A zombie in arm's reach while you hold the pistol. Shove it off, time slows, one shot.", f3),
    ("D  Butt Stroke", "Zombie · rifle", "A zombie in your face while you hold the rifle. Butt to the jaw, it falls, a shot to finish.", f4),
    ("E  Forearm Catch", "Dog · knife or unarmed", "A dog leaping at you. You let it bite your sleeve, turn with it and strike.", f5),
    ("F  Mid-Air Shot", "Dog · pistol or rifle", "A dog launching from a few metres. Time slows and you take it out of the air.", f6),
]


def wrap(d, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) > width:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    return lines


def main():
    W = LW + 3 * PW + 4 * GAP
    H = 120 + len(ROWS) * (PH + GAP) + 70
    sheet = Image.new("RGB", (W, H), (24, 24, 26))
    d = ImageDraw.Draw(sheet)
    d.text((GAP, 22), "CINEMATIC FINISHERS", font=F_H, fill=TEXT)
    d.text((GAP, 78), "Concept storyboard, not in the game yet. Pick the ones you want and I'll build them as real animations.", font=F_S, fill=DIM)
    for r, (name, kind, when, fn) in enumerate(ROWS):
        y = 120 + r * (PH + GAP)
        d.rounded_rectangle([GAP, y, GAP + LW - GAP, y + PH], 10, fill=(34, 34, 37))
        d.text((GAP + 18, y + 18), name, font=F_T, fill=TEXT)
        d.text((GAP + 18, y + 60), kind, font=F_B, fill=ACCENT)
        for i, ln in enumerate(wrap(d, when, F_S, LW - 2 * GAP - 30)):
            d.text((GAP + 18, y + 96 + i * 24), ln, font=F_S, fill=DIM)
        for i, p in enumerate(fn()):
            sheet.paste(p, (LW + GAP + i * (PW + GAP), y))
    d.text((GAP, H - 50), "All finishers: about 1 second, the camera cuts in and back, you can't be hurt while one plays, "
           "and they only start when the space around you is clear.", font=F_S, fill=DIM)
    path = os.path.join(OUT, "finisher_storyboard.png")
    sheet.save(path)
    print(path, sheet.size)


main()

"""Renders review screenshots of the Unreal level from the Godot cinematic camera angles.

usage: python tools/ue/shots.py [out_dir] [name ...]
Runs outside the editor and drives it through remote execution. Each view is rendered by a
SceneCapture2D into a render target (independent of the editor window), re-captured a few times so
Lumen and virtual shadow maps settle, then exported as PNG.
"""
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "screenshots", "ue")
ONLY = set(sys.argv[2:])
os.makedirs(OUT, exist_ok=True)

with open(os.path.join(ROOT, "game", "cinematic", "shots.json")) as f:
    shots = json.load(f)["shots"]


def ue(p):
    return (p[0] * 100.0, p[2] * 100.0, p[1] * 100.0)


def cam(name, pos, look, fov):
    a, b = ue(pos), ue(look)
    d = [b[i] - a[i] for i in range(3)]
    yaw = math.degrees(math.atan2(d[1], d[0]))
    pitch = math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))
    return {"name": name, "loc": a, "rot": (0.0, pitch, yaw), "fov": fov}


views = []
for s in shots:
    for frac, tag in ((0.0, "a"), (0.6, "b")):
        k = min(int(frac * (len(s["pos"]) - 1) + 0.5), len(s["pos"]) - 1)
        kl = min(int(frac * (len(s["look"]) - 1) + 0.5), len(s["look"]) - 1)
        views.append(cam("%s_%s" % (s["name"], tag), s["pos"][k], s["look"][kl], s["fov"]))
# ad-hoc views in Godot coordinates: name@x,y,z>lx,ly,lz@fov
for arg in list(ONLY):
    if "@" in arg:
        name, pl, fov = arg.split("@")
        p, l = pl.split(">")
        views.append(cam(name, [float(x) for x in p.split(",")], [float(x) for x in l.split(",")], float(fov)))
        ONLY.discard(arg)
        ONLY.add(name)
if ONLY:
    views = [v for v in views if v["name"] in ONLY or v["name"].rsplit("_", 1)[0] in ONLY]

SETUP = r'''
import unreal
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cap = [a for a in eas.get_all_level_actors() if a.get_actor_label() == "ReviewCapture"]
cap = cap[0] if cap else eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0))
cap.set_actor_label("ReviewCapture")
cap.set_folder_path("Review")
rt = unreal.RenderingLibrary.create_render_target2d(cap, 1920, 1080, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
c = cap.capture_component2d
c.set_editor_property("texture_target", rt)
c.set_editor_property("capture_source", unreal.SceneCaptureSource.CAPSRC)
c.set_editor_property("capture_every_frame", True)
c.set_editor_property("always_persist_rendering_state", True)
'''

MOVE = r'''
import unreal
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cap = [a for a in eas.get_all_level_actors() if a.get_actor_label() == "ReviewCapture"][0]
cap.set_actor_location_and_rotation(unreal.Vector(%f, %f, %f), unreal.Rotator(%f, %f, %f), False, True)
cap.capture_component2d.set_editor_property("fov_angle", %f)
'''

SAVE = r'''
import unreal
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cap = [a for a in eas.get_all_level_actors() if a.get_actor_label() == "ReviewCapture"][0]
c = cap.capture_component2d
c.capture_scene()
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
unreal.RenderingLibrary.export_render_target(w, c.get_editor_property("texture_target"), r"%s", "%s")
'''

FINISH = r'''
import unreal
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in eas.get_all_level_actors():
    if a.get_actor_label() == "ReviewCapture":
        a.capture_component2d.set_editor_property("capture_every_frame", False)
'''


def run(code):
    r = subprocess.run([sys.executable, os.path.join(HERE, "uerun.py"), "-c", code], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout, r.stderr)
    return r


# the editor renders at ~3 fps while in the background: bring it to the front so Lumen converges
subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, "front.ps1")], capture_output=True)
run(SETUP.replace("CAPSRC", os.environ.get("CAPSRC", "SCS_FINAL_TONE_CURVE_HDR")))
for v in views:
    loc, rot = v["loc"], v["rot"]
    # UE's horizontal FOV for a 16:9 frame from Godot's vertical FOV
    hfov = math.degrees(2 * math.atan(math.tan(math.radians(v["fov"]) / 2) * 16 / 9))
    run(MOVE % (loc[0], loc[1], loc[2], rot[0], rot[1], rot[2], hfov))
    time.sleep(5.0)  # capture_every_frame keeps rendering so Lumen / VSM converge at the new view
    run(SAVE % (OUT, v["name"] + ".png"))
    time.sleep(0.5)
    print("shot", v["name"], os.path.exists(os.path.join(OUT, v["name"] + ".png")))
run(FINISH)

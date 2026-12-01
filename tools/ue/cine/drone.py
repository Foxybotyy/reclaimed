"""Builds the video's drone shots as level sequences (a spawnable CineCamera with a camera cut), from the flight plans in
tools/ue/cine/drones.json: per shot, timed control points [t, x, y, z] in metres (UE x / y, z above ground) and either a look-at
point per control point or 'ahead' (look along the flight, banking into turns). Positions follow a centripetal Catmull-Rom
curve through the points, keyed 10 times a second. Every leg is checked against the city with a sphere sweep: a hit is
printed with where it is, so the plan can be moved before rendering.
usage: python tools/ue/uerun.py tools/ue/cine/drone.py <shot> [<shot> ...]   -> /Game/Reclaimed/Cine/LS_<shot>"""
import json
import math
import sys

import unreal

eal = unreal.EditorAssetLibrary
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
FPS = 30
plans = json.load(open(r"C:/Users/badfo/OneDrive/Documents/unclaimed/tools/ue/cine/drones.json"))


def V(a):
    return unreal.Vector(a[0] * 100.0, a[1] * 100.0, a[2] * 100.0)


def catmull(p0, p1, p2, p3, u):
    # uniform Catmull-Rom on tuples
    return tuple(0.5 * ((2 * b) + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u * u * u)
                 for a, b, c, d in zip(p0, p1, p2, p3))


def sample(pts, t):
    """pts: [(t, x, y, z, ...)] sorted by t; returns the interpolated tuple (without t), eased in time per segment"""
    if t <= pts[0][0]:
        return tuple(pts[0][1:])
    if t >= pts[-1][0]:
        return tuple(pts[-1][1:])
    for i in range(len(pts) - 1):
        if pts[i][0] <= t <= pts[i + 1][0]:
            break
    u = (t - pts[i][0]) / (pts[i + 1][0] - pts[i][0])
    p0 = pts[max(i - 1, 0)][1:]
    p3 = pts[min(i + 2, len(pts) - 1)][1:]
    return catmull(p0, pts[i][1:], pts[i + 1][1:], p3, u)


def ease(t, T):
    # gentle ease in / out of the whole move so it starts and lands softly
    x = t / T
    s = x * x * (3 - 2 * x)
    return T * (0.7 * x + 0.3 * s)


def build(name):
    p = plans[name]
    T = p["secs"]
    pts = [tuple(c) for c in p["path"]]
    looks = [tuple(c) for c in p.get("look", [])]
    path = "/Game/Reclaimed/Cine/LS_" + name
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset("LS_" + name, "/Game/Reclaimed/Cine", unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(FPS, 1))
    lead = int(p.get("lead", 2.0) * FPS)
    end = lead + int(T * FPS)
    seq.set_playback_start(0)
    seq.set_playback_end(end)
    cam = seq.add_spawnable_from_class(unreal.CineCameraActor)
    tmpl = cam.get_object_template()
    cc = tmpl.get_cine_camera_component() or tmpl.get_component_by_class(unreal.CineCameraComponent) or tmpl.get_editor_property("camera_component")
    cc.set_editor_property("current_focal_length", float(p.get("focal", 24.0)))
    fs = cc.get_editor_property("focus_settings")
    fs.set_editor_property("focus_method", unreal.CameraFocusMethod.DISABLE)
    cc.set_editor_property("focus_settings", fs)
    tr = cam.add_track(unreal.MovieScene3DTransformTrack)
    sec = tr.add_section()
    sec.set_range(0, end)
    ch = sec.get_all_channels()
    tick_res = seq.get_tick_resolution().numerator / FPS
    prev_yaw = None
    hits = []
    last = None
    n = int(T * 10)
    for k in range(n + 1):
        t = T * k / n
        te = ease(t, T) if p.get("ease", True) else t
        x, y, z = sample(pts, te)[:3]
        here = unreal.Vector(x * 100, y * 100, z * 100)
        if looks:
            lx, ly, lz = sample(looks, te)[:3]
            d = unreal.Vector(lx * 100, ly * 100, lz * 100) - here
            roll = 0.0
        else:
            x2, y2, z2 = sample(pts, min(T, te + 0.4))[:3]
            x0_, y0_, z0_ = sample(pts, max(0.0, te - 0.4))[:3]
            d = unreal.Vector(x2 - x0_, y2 - y0_, (z2 - z0_) * 0.6)
            # bank into turns: lateral acceleration from the yaw change
            ya = math.atan2(y2 - y, x2 - x)
            yb = math.atan2(y - y0_, x - x0_)
            turn = (ya - yb + math.pi) % (2 * math.pi) - math.pi
            roll = max(-18.0, min(18.0, -math.degrees(turn) * p.get("bank", 2.5)))
        rot = unreal.MathLibrary.make_rot_from_x(d)
        yaw = rot.yaw
        if prev_yaw is not None:
            while yaw - prev_yaw > 180:
                yaw -= 360
            while yaw - prev_yaw < -180:
                yaw += 360
        prev_yaw = yaw
        pitch = rot.pitch + p.get("pitchOff", 0.0)
        f = unreal.FrameNumber(int(round(lead + t * FPS)))  # display-rate frames (add_key's default time unit)
        for c, v in zip(ch[:6], (here.x, here.y, here.z, roll, pitch, yaw)):
            c.add_key(f, v)
        if k == 0:
            f0 = unreal.FrameNumber(0)
            for c, v in zip(ch[:6], (here.x, here.y, here.z, roll, pitch, yaw)):
                c.add_key(f0, v)
        if last is not None:
            hit = unreal.SystemLibrary.sphere_trace_single(w, last, here, 40.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
            if hit and hit.to_tuple()[0]:
                hp = hit.to_tuple()[4]
                hits.append((round(t, 1), round(hp.x / 100, 1), round(hp.y / 100, 1), round(hp.z / 100, 1), str(hit.to_tuple()[9].get_name() if hit.to_tuple()[9] else "")))
        last = here
    cut = seq.add_track(unreal.MovieSceneCameraCutTrack)
    cs = cut.add_section()
    cs.set_range(0, end)
    try:
        cs.set_camera_binding_id(seq.get_portable_binding_id(seq, cam))
    except Exception:
        cs.set_camera_binding_id(cam.get_binding_id())
    eal.save_asset(path, False)
    print("drone", name, "secs", T, "frames", end, "hits", len(hits), hits[:8])


for nm in sys.argv[1:]:
    build(nm)

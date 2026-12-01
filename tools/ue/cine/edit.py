"""Cuts the rendered shots into the showcase video with ffmpeg.
usage: python tools/ue/cine/edit.py <frames root> <edit.json> <out.mp4> [--preview]
edit.json: {"fade": 0.8, "clips": [["d1_establish", 2.0, 22.0], ...]} (shot folder, in / out seconds of that shot's render).
Each shot folder holds <seq>.<frame>.png|jpeg and <seq>.MasterSubmixDefault.wav (Movie Render Queue, 30 fps). Clips are
joined with cross-dissolves (picture and sound), the whole fades in from and out to black, gets a light filmic grade
(contrast, saturation, soft vignette, fine grain), loudness is normalised to -16 LUFS, and the result is H.264 4K."""
import glob
import json
import os
import subprocess
import sys

FPS = 30
root, edl_path, out = sys.argv[1], sys.argv[2], sys.argv[3]
preview = "--preview" in sys.argv
edl = json.load(open(edl_path))
fade = edl.get("fade", 0.8)
W, H = (1920, 1080) if preview else (3840, 2160)
tmp = os.path.join(os.path.dirname(out), "_clips")
os.makedirs(tmp, exist_ok=True)

clips = []
for k, clip in enumerate(edl["clips"]):
    shot, t0, t1 = clip[:3]
    opt = clip[3] if len(clip) > 3 else {}
    # per-clip lift for the night shots: gamma brightens the shadows, keeps the flashlight from clipping
    lift = "eq=gamma=%.2f:contrast=%.2f," % (opt.get("gamma", 1.0), opt.get("contrast", 1.0)) if ("gamma" in opt or "contrast" in opt) else ""
    d = os.path.join(root, shot)
    frames = sorted(glob.glob(os.path.join(d, "*.png")) + glob.glob(os.path.join(d, "*.jpeg")))
    wav = glob.glob(os.path.join(root, opt["wav"], "*.wav"))[0] if "wav" in opt else glob.glob(os.path.join(d, "*.wav"))[0]  # opt wav: borrow another shot's ambience (a crash left a broken .wav)
    pat = frames[0].rsplit(".", 2)[0] + ".%05d." + frames[0].rsplit(".", 1)[1]
    f0 = int(round(t0 * FPS))
    n = int(round((t1 - t0) * FPS))
    n = min(n, len(frames) - f0)
    c = os.path.join(tmp, "c%02d.mov" % k)
    cmd = ["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-start_number", str(f0), "-i", pat,
           "-ss", "%.3f" % t0, "-t", "%.3f" % (n / FPS), "-i", wav,
           "-frames:v", str(n), "-vf", "%sscale=%d:%d:flags=lanczos,format=yuv422p10le" % (lift, W, H),
           "-c:v", "prores_ks", "-profile:v", "3" if not preview else "1", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
           "-af", "apad", "-shortest", c]
    # resume: a finished intermediate with the right frame count is reused (a killed run leaves the rest unfinished)
    have = 0
    if os.path.exists(c):
        r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", c], capture_output=True, text=True)
        have = int(r.stdout.strip()) if r.stdout.strip().isdigit() else 0
    if have != n:
        subprocess.run(cmd, check=True)
    clips.append((c, n / FPS))
    print("clip", k, shot, "%.1f-%.1f" % (t0, t1), "frames", n, flush=True)

# cross-dissolve chain
inputs = []
for c, _ in clips:
    inputs += ["-i", c]
fc = []
vlast, alast = "[0:v]", "[0:a]"
offset = clips[0][1]
for i in range(1, len(clips)):
    offset -= fade
    fc.append("%s[%d:v]xfade=transition=fade:duration=%.3f:offset=%.3f[v%d]" % (vlast, i, fade, offset, i))
    fc.append("%s[%d:a]acrossfade=d=%.3f:c1=tri:c2=tri[a%d]" % (alast, i, fade, i))
    vlast, alast = "[v%d]" % i, "[a%d]" % i
    offset += clips[i][1]
total = offset
grade = ("eq=contrast=1.06:saturation=1.07:gamma=0.98,"
         "vignette=angle=PI/5.5:mode=forward,"
         "noise=c0s=3:c0f=t,"
         "fade=t=in:st=0:d=1.2,fade=t=out:st=%.3f:d=2.0,format=yuv420p" % (total - 2.0))
fc.append("%s%s[vo]" % (vlast, grade))
fc.append("%safade=t=in:st=0:d=1.0,afade=t=out:st=%.3f:d=2.0,loudnorm=I=-16:TP=-1.5:LRA=11[ao]" % (alast, total - 2.0))
cmd = ["ffmpeg", "-y", "-v", "error", "-stats"] + inputs + ["-filter_complex", ";".join(fc), "-map", "[vo]", "-map", "[ao]",
       "-c:v", "libx264", "-preset", "slow" if not preview else "fast", "-crf", "14" if not preview else "20", "-profile:v", "high",
       "-level:v", "5.2", "-pix_fmt", "yuv420p", "-tune", "film", "-x264-params", "vbv-maxrate=90000:vbv-bufsize=180000",
       "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", "-r", str(FPS), out]
subprocess.run(cmd, check=True)
print("video", out, "length %.1f s" % total)

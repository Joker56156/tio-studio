"""Sharpens and smooths finished shots, then cuts them to the song.

  python pc/finish.py up shots.json          clips/ to finished/ (Real-ESRGAN x4 blended with the original, then RIFE to 64 fps)
  python pc/finish.py cut shots.json         full cut
  python pc/finish.py cut shots.json --preview   half size, quick to check

The cut list is in bars, so every cut lands on the beat. See examples/shots.example.json.
"""
import json, os, subprocess, sys
import _path  # noqa: F401
import studio_config as cfg

FF = [cfg.ffmpeg(), "-y", "-v", "error"]


def x264(q):
    return ["-c:v", "libx264", "-crf", str(q), "-preset", "medium", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]


def seconds(path):
    """Length of a video, read by OpenCV so that ffprobe is not needed."""
    import cv2
    if not os.path.exists(path):
        return 0.0
    v = cv2.VideoCapture(path)
    n, r = v.get(cv2.CAP_PROP_FRAME_COUNT), v.get(cv2.CAP_PROP_FPS)
    v.release()
    return n / r if r else 0.0


def up(proj, base):
    v2x = cfg.load()["video2x"]
    src, out = os.path.join(base, "clips"), os.path.join(base, "finished")
    os.makedirs(out, exist_ok=True)
    w, h = proj.get("size", [1080, 1920])
    for f in sorted(os.listdir(src)):
        k, ext = os.path.splitext(f)
        dst = os.path.join(out, f)
        if ext != ".mp4" or seconds(dst) > 1:
            continue
        a, b, s = os.path.join(out, k + "_x4.mkv"), os.path.join(out, k + "_mix.mkv"), os.path.join(src, f)
        # Video2X can return an error code after a good run, so check the file and not the code.
        subprocess.run([v2x, "-i", s, "-o", a, "-p", "realesrgan", "-s", "4", "--realesrgan-model", "realesrgan-plus"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if seconds(a) < 1:
            print(k, "sharpen failed, plain resize used", flush=True)
            subprocess.run(FF + ["-i", s, "-vf", f"scale={w}:{h}:flags=lanczos,unsharp=5:5:0.5"] + x264(12) + [b], check=True)
        else:
            mix = (f"[0:v]scale={w}:{h}:flags=area,format=yuv444p[a];[1:v]scale={w}:{h}:flags=lanczos,format=yuv444p[b];"
                   "[a][b]blend=all_expr=A*0.65+B*0.35,format=yuv420p")
            subprocess.run(FF + ["-i", a, "-i", s, "-filter_complex", mix] + x264(12) + [b], check=True)
        subprocess.run([v2x, "-i", b, "-o", dst, "-p", "rife", "-m", "4"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(k, f"{seconds(dst):.1f} s", "" if seconds(dst) > 1 else "FAILED", flush=True)


def cut(proj, base, preview=False):
    fps = proj.get("fps", 30)
    w, h = proj.get("size", [1080, 1920])
    if preview:
        w, h = w // 2, h // 2
    bar, t0, total = 240 / proj["bpm"], proj.get("first_beat", 0.0), proj["length"]
    parts = os.path.join(base, "parts")
    os.makedirs(parts, exist_ok=True)
    pos, lines, rows = 0, [], proj["cut"]
    for i, c in enumerate(rows):
        end = round(total * fps) if i == len(rows) - 1 else round((t0 + bar * c["to_bar"]) * fps)
        n = end - pos
        if n <= 0:
            raise SystemExit(f"cut {i} ({c['shot']}) ends before it starts")
        src = os.path.join(base, "finished", c["shot"] + ".mp4")
        if not os.path.exists(src):
            src = os.path.join(base, "clips", c["shot"] + ".mp4")
        if not os.path.exists(src):
            raise SystemExit("missing shot " + c["shot"])
        speed, start = c.get("speed", 1), c.get("start", 0)
        if start + n / fps * speed > seconds(src) + 0.05:
            print(f"note: {c['shot']} is too short for bar {c['to_bar']}; its last frame is held")
        o = os.path.join(parts, f"{i:03d}.mp4")
        vf = (f"setpts=(PTS-STARTPTS)/{speed},fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase:flags=area,"
              f"crop={w}:{h},tpad=stop_mode=clone:stop_duration=10,noise=alls=5:allf=t,setsar=1")
        subprocess.run(FF + ["-ss", str(start), "-i", src, "-vf", vf, "-an", "-frames:v", str(n)] + x264(20 if preview else 12) + [o], check=True)
        lines.append(f"file '{os.path.abspath(o)}'\n".replace("\\", "/"))
        pos = end
    lst = os.path.join(parts, "list.txt")
    open(lst, "w", encoding="utf-8").writelines(lines)
    vf = f"fade=t=in:d=0.8,fade=t=out:st={total - 1.6}:d=1.6"
    for k, t in enumerate(proj.get("titles", [])):
        # Text goes through a file, so quotes and colons in a title are safe.
        tf = os.path.join(parts, f"title{k}.txt")
        open(tf, "w", encoding="utf-8").write(t["text"])
        esc = lambda p: os.path.abspath(p).replace("\\", "/").replace(":", "\\:")
        font = f"fontfile='{esc(os.path.join(base, t['font']))}':" if t.get("font") else ""
        a, b = t["from"], t["to"]
        vf += (f",drawtext={font}textfile='{esc(tf)}':fontsize={t.get('size', 110) * w // 1080}:fontcolor=white:borderw=4:bordercolor=black@0.7:"
               f"x=(w-tw)/2:y=h*{t.get('y', 0.3)}:alpha='clip(min((t-{a})*2\\,({b}-t)*2)\\,0\\,1)'")
    out = os.path.join(base, "preview.mp4" if preview else proj.get("out", "film_v1.mp4"))
    if not preview and os.path.exists(out):
        raise SystemExit(out + " exists. Change \"out\" to the next version; finals are never overwritten.")
    af = f"loudnorm=I=-14:TP=-1:LRA=11,afade=t=out:st={total - 1.5}:d=1.5"
    subprocess.run(FF + ["-f", "concat", "-safe", "0", "-i", lst, "-i", os.path.join(base, proj["song"]), "-map", "0:v", "-map", "1:a",
                         "-vf", vf, "-af", af, "-ar", "48000", "-t", str(total)] + x264(21 if preview else 16)
                   + ["-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", out], check=True)
    print("saved", out, f"{seconds(out):.1f} s")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("up", "cut"):
        raise SystemExit(__doc__)
    p = os.path.abspath(sys.argv[2])
    pr = json.load(open(p, encoding="utf-8"))
    up(pr, os.path.dirname(p)) if sys.argv[1] == "up" else cut(pr, os.path.dirname(p), "--preview" in sys.argv)

"""Builds scene.c and turns it into a video. No AI, no downloads: every pixel is drawn by code.

  python visualizers/motion/make.py out.mp4 [--song song.wav --start 30] [--bpm 120] [--seconds 10] [--size 1080x1920]
"""
import argparse, os, subprocess
import _path  # noqa: F401
import studio_config as cfg

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("out")
ap.add_argument("--song"); ap.add_argument("--start", type=float, default=0); ap.add_argument("--bpm", type=float, default=120)
ap.add_argument("--seconds", type=float, default=10); ap.add_argument("--size", default="1080x1920"); ap.add_argument("--fps", type=int, default=30)
a = ap.parse_args()
exe = os.path.join(HERE, "scene.exe" if os.name == "nt" else "scene.bin")
subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-fopenmp", os.path.join(HERE, "scene.c"), "-o", exe, "-lm"], check=True)
w, h = a.size.split("x")
r = subprocess.Popen([exe, w, h, str(a.fps), str(a.seconds), str(a.bpm)], stdout=subprocess.PIPE)
cmd = [cfg.ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", a.size, "-r", str(a.fps), "-i", "-"]
if a.song:
    cmd += ["-ss", str(a.start), "-t", str(a.seconds), "-i", a.song, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k"]
cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", a.out]
ok = subprocess.run(cmd, stdin=r.stdout).returncode
r.stdout.close()
if r.wait() or ok:
    raise SystemExit("render failed")
print("saved", a.out)

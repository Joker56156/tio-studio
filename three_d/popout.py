"""Makes the subject of a flat vertical clip come out of a glowing frame in 3D, with a real moving camera.

  1. python three_d/depth.py clip.mp4 depth.npy
  2. python three_d/popout.py clip.mp4 depth.npy out.mp4 [--color 30,225,245]

Needs gcc (the renderer is relief.c). Works best when one subject stands mid frame. Color is red,green,blue.
"""
import argparse, ctypes, math, os, subprocess
import _path  # noqa: F401
import studio_config as cfg
import cv2
import numpy as np
from numpy.ctypeslib import ndpointer

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, IW, IH, DW, DH, EYE = 720, 1280, 1080, 1920, 270, 480, 3.2


def library():
    so = os.path.join(HERE, "relief.dll" if os.name == "nt" else "relief.so")
    src = os.path.join(HERE, "relief.c")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-fopenmp", "-shared", "-fPIC", src, "-o", so, "-lm"], check=True)
    lib, f, b, i, fl = ctypes.CDLL(so), ndpointer(np.float32, flags="C"), ndpointer(np.uint8, flags="C"), ctypes.c_int, ctypes.c_float
    lib.render.argtypes = [b, b, i, i, f, f, f, i, i, f, fl, f, fl, f, i, i, b, i, i]
    return lib


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def smooth_time(x, s):
    k = np.exp(-.5 * (np.arange(-4 * s, 4 * s + 1) / s) ** 2)
    return np.convolve(np.pad(x, 4 * s, mode="edge"), k / k.sum(), "valid")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip"); ap.add_argument("depth"); ap.add_argument("out")
    ap.add_argument("--color", default="30,225,245")
    a = ap.parse_args()
    lib, D, cap = library(), np.load(a.depth), cv2.VideoCapture(a.clip)
    fps, n = cap.get(cv2.CAP_PROP_FPS), min(int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), len(D))
    T = n / fps
    neon = np.array([float(x) for x in a.color.split(",")][::-1], np.float32)
    lo = smooth_time(np.percentile(D, 3, axis=(1, 2)), 8)
    hi = smooth_time(np.percentile(D[:, 60:380, 150:370], 97, axis=(1, 2)), 8)
    Ds = D.copy()
    Ds[1:-1] = (D[:-2] + 2 * D[1:-1] + D[2:]) / 4
    wall = np.full((90, 120, 3), 18, np.float32)
    yy, xx = np.mgrid[0:DH, 0:DW].astype(np.float32)
    edge = ramp(0, .09, np.minimum(xx, DW - 1 - xx) / (DW - 1)) * ramp(0, .10, np.minimum(yy, DH - 1 - yy) / (DH - 1))
    enc = subprocess.Popen([cfg.ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                            "-i", a.clip, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-shortest", a.out], stdin=subprocess.PIPE)
    cut = .44
    for f in range(n):
        ok, im = cap.read()
        if not ok:
            break
        t = f / fps
        im = cv2.resize(im, (IW, IH), interpolation=cv2.INTER_AREA)
        d = np.clip((cv2.resize(Ds[f], (DW, DH)) - lo[f]) / max(hi[f] - lo[f], 1e-6), 0, 1.15).astype(np.float32)
        mask = cv2.GaussianBlur(cv2.erode(ramp(cut - .03, cut + .05, d).astype(np.float32), np.ones((3, 3))), (0, 0), .6)
        grow = float(ramp(min(.5, T * .1), min(2, T * .35), t))
        front = (np.minimum((.02 + np.maximum(cv2.GaussianBlur(cv2.dilate(d, np.ones((7, 7))), (0, 0), 2) - cut, 0) * .95) * edge - .05 * (1 - edge), .4) * grow)
        # The background behind the subject is filled in at small size, which is enough because it is mostly hidden.
        small = cv2.resize(im, (DW, DH), interpolation=cv2.INTER_AREA)
        hole = cv2.dilate((mask > .04).astype(np.uint8), np.ones((9, 9)))
        filled = cv2.resize(cv2.inpaint(small, hole, 6, cv2.INPAINT_TELEA), (IW, IH), interpolation=cv2.INTER_CUBIC)
        m = cv2.GaussianBlur(cv2.resize(hole.astype(np.float32), (IW, IH)), (0, 0), 4)[..., None]
        back = (im * (1 - m) + filled * m).astype(np.uint8)
        bd = cv2.inpaint((np.clip(d / 1.15, 0, 1) * 255).astype(np.uint8), hole, 6, cv2.INPAINT_TELEA).astype(np.float32) / 255 * 1.15
        zback = cv2.GaussianBlur((-.85 * (1 - np.clip(bd / cut, 0, 1)) * grow - .012).astype(np.float32), (0, 0), 1)
        pull = float(ramp(T * .05, T * .3, t))
        az = math.radians(16) * math.sin(t / T * 2 * math.pi) * float(ramp(T * .1, T * .3, t))
        el, R = math.radians(4) * math.sin(t / T * 3 * math.pi) * pull, EYE + 1.25 * pull
        target = np.array([0, 0, .12 * grow])
        C = target + R * np.array([math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el)])
        F = (target - C) / np.linalg.norm(target - C)
        right = np.cross(F, [0, 1, 0]); right /= np.linalg.norm(right)
        cam = np.r_[C, right, np.cross(right, F), F, EYE].astype(np.float32)
        o = np.empty((H, W, 3), np.uint8)
        lib.render(np.ascontiguousarray(im), np.ascontiguousarray(back), IW, IH, np.ascontiguousarray(front.astype(np.float32)),
                   np.ascontiguousarray(zback), np.ascontiguousarray(mask), DW, DH, cam, EYE, neon, pull, wall, 120, 90, o, W, H)
        glow = cv2.GaussianBlur(cv2.resize(cv2.subtract(o, (150, 150, 150, 0)), (W // 4, H // 4)), (0, 0), 6)
        enc.stdin.write(cv2.add(o, cv2.resize(glow, (W, H))).tobytes())
    enc.stdin.close()
    if enc.wait():
        raise SystemExit("ffmpeg failed")
    print("saved", a.out)


if __name__ == "__main__":
    main()

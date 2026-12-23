"""Checks a finished video: length, size, loudness, peaks and hard flashes. Also saves a contact sheet.

  python pc/check_video.py film.mp4
"""
import re, subprocess, sys
import _path  # noqa: F401
import studio_config as cfg
import cv2
import numpy as np


def main(path):
    v = cv2.VideoCapture(path)
    fps, n = v.get(cv2.CAP_PROP_FPS), int(v.get(cv2.CAP_PROP_FRAME_COUNT))
    light, thumbs, step = [], [], max(1, n // 24)
    i = 0
    while True:
        ok, f = v.read()
        if not ok:
            break
        if i == 0:
            size = f.shape[1], f.shape[0]
        s = cv2.resize(f, (96, 96), interpolation=cv2.INTER_AREA)
        light.append(float(cv2.cvtColor(s, cv2.COLOR_BGR2GRAY).mean()))
        if i % step == 0 and len(thumbs) < 24:
            thumbs.append(cv2.resize(f, (int(f.shape[1] * 270 / f.shape[0]), 270), interpolation=cv2.INTER_AREA))
        i += 1
    if not light:
        raise SystemExit("could not read " + path)
    print(f"{size[0]}x{size[1]}, {fps:g} fps, {i} frames, {i / fps:.2f} s")
    # A flash is a jump up or down in brightness. Two jumps make one flash.
    jumps = np.where(np.abs(np.diff(light)) > 25)[0]
    r = max(1, round(fps))
    worst = max((int(((jumps >= k) & (jumps < k + r)).sum()) for k in range(len(light))), default=0)
    print(f"brightness jumps {len(jumps)}, most in one second {worst}", "(OK)" if worst <= 6 else "(TOO MANY: over 3 flashes a second)")
    dark = sum(1 for x in light if x < 2)
    print(f"near-black frames {dark}")
    log = subprocess.run([cfg.ffmpeg(), "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"],
                         capture_output=True, text=True, errors="replace").stderr
    lufs, peak = re.findall(r"I:\s+(-?[\d.]+) LUFS", log), re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)
    print("loudness", (lufs or ["no sound"])[-1], "LUFS, true peak", (peak or ["-"])[-1], "dBFS")
    while len(thumbs) % 8:
        thumbs.append(np.zeros_like(thumbs[0]))
    sheet = path.rsplit(".", 1)[0] + "_sheet.jpg"
    cv2.imwrite(sheet, np.vstack([np.hstack(thumbs[k:k + 8]) for k in range(0, len(thumbs), 8)]))
    print("contact sheet", sheet)


if __name__ == "__main__":
    main(sys.argv[1]) if len(sys.argv) > 1 else print(__doc__)

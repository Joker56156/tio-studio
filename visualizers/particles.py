#!/usr/bin/env python3
"""
Audio-reactive particle video renderer: a song in, a video out.

  python particles.py --audio song.wav --out song.mp4
  python particles.py --job job.json
  python particles.py --selftest

What drives what:
  kick / low-end hits  -> radial particle bursts + bloom flash
  808 / sub bass       -> swirl speed of the flow field
  lead / mids          -> color shift along the palette
  hats / highs         -> sparkle and jitter
  overall loudness     -> particles pull into the shape (a ring, or your own PNG)

Engine: NumPy on any machine, or CuPy on an NVIDIA GPU (--backend cupy).
Video: FFmpeg, NVENC on NVIDIA (h264_nvenc), else libx264.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import wave

import numpy as np

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

VERSION = "1.0.0"

PRESETS = {
    "purple": {"colors": ["#12001f", "#5b0a91", "#c21dd1", "#ff6ad5", "#ffffff"], "bg": "#05000a"},
    "green": {"colors": ["#020d02", "#0b4d1a", "#39d353", "#b6ff3b", "#f4ffe0"], "bg": "#010501"},
    "orange": {"colors": ["#0d0200", "#5a1300", "#d8430b", "#ffa62b", "#fff3d6"], "bg": "#060100"},
    "blue": {"colors": ["#00060d", "#06345c", "#1f8fd1", "#7fe3ff", "#ffffff"], "bg": "#00030a"},
    "red": {"colors": ["#0a0000", "#4a0008", "#a3001c", "#ff2a3d", "#ffd6d6"], "bg": "#050000"},
    "gold": {"colors": ["#0a0600", "#4d3300", "#b8860b", "#ffd36b", "#fffaf0"], "bg": "#050300"},
}

DEFAULTS = {
    "audio": None,
    "stems": None,
    "out": None,
    "preset": "purple",
    "aspect": "16:9",
    "height": 1080,
    "fps": 30,
    "particles": 200000,
    "start": 0.0,
    "duration": None,
    "bg_image": None,
    "shape": None,
    "seed": 7,
    "backend": "auto",
    "encoder": "auto",
    "trail": 0.78,
    "exposure": 1.0,
    "bloom": 0.6,
    "burst": 1.0,
    "swirl": 1.0,
    "sparkle": 1.0,
    "shape_hold": 1.0,
    "title": None,
    "particle_height": 1080,
    "bitrate": "auto",
}


# --------------------------------------------------------------------------- utils
def log(msg):
    print(f"[particles] {msg}", flush=True)


def find_ffmpeg():
    """System FFmpeg first (Gyan builds include NVENC), else the copy bundled by imageio-ffmpeg."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("FFmpeg not found. Install it, or: pip install imageio-ffmpeg")


def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255.0


def palette_lut(colors, n=256):
    stops = np.stack([hex_rgb(c) for c in colors])
    xs = np.linspace(0, 1, len(stops))
    t = np.linspace(0, 1, n)
    return np.stack([np.interp(t, xs, stops[:, k]) for k in range(3)], 1).astype(np.float32)


def frame_size(aspect, height):
    a, b = (int(v) for v in aspect.split(":"))
    if a >= b:
        h = int(height)
        w = int(round(h * a / b))
    else:
        w = int(height)
        h = int(round(w * b / a))
    return w - (w % 2), h - (h % 2)


# --------------------------------------------------------------------------- audio
def decode_audio(ffmpeg, path, sr=44100):
    cmd = [ffmpeg, "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).copy()


def band_energies(sig, sr, fps, n_frames, bands, win=4096):
    """RMS energy per band for each video frame, from a Hann-windowed FFT centred on the frame."""
    hop = sr / fps
    pad = np.pad(sig, (win // 2, win // 2 + int(hop) + 2))
    freqs = np.fft.rfftfreq(win, 1 / sr)
    masks = [(freqs >= lo) & (freqs < hi) for lo, hi in bands]
    window = np.hanning(win).astype(np.float32)
    out = np.zeros((n_frames, len(bands)), np.float32)
    chunk = 512
    for s in range(0, n_frames, chunk):
        idx = np.arange(s, min(n_frames, s + chunk))
        starts = (idx * hop).astype(np.int64)
        frames = np.stack([pad[a:a + win] for a in starts]) * window
        spec = np.abs(np.fft.rfft(frames, axis=1)) ** 2
        for k, m in enumerate(masks):
            out[idx, k] = np.sqrt(spec[:, m].mean(axis=1) + 1e-12)
    return out


def normalize(x, pct=97):
    ref = np.percentile(x, pct) + 1e-9
    return np.clip(x / ref, 0, 1.5).astype(np.float32)


def envelope(x, attack=0.6, release=0.12):
    y = np.zeros_like(x)
    v = 0.0
    for i, s in enumerate(x):
        v += (attack if s > v else release) * (s - v)
        y[i] = v
    return y


def onsets(e, fps):
    flux = np.maximum(0, np.diff(e, prepend=e[:1]))
    k = max(3, int(fps * 0.5))
    med = np.array([np.median(flux[max(0, i - k):i + 1]) for i in range(len(flux))])
    thr = med * 1.8 + 0.04
    hit = (flux > thr) & (flux >= np.roll(flux, 1)) & (flux >= np.roll(flux, -1))
    strength = np.where(hit, flux, 0)
    return normalize(strength, 99) if strength.max() > 0 else strength.astype(np.float32)


def find_stems(stem_dir):
    found = {}
    if not stem_dir or not os.path.isdir(stem_dir):
        return found
    keys = {"drums": ("drum",), "bass": ("bass",), "vocals": ("vocal", "voice"), "other": ("other", "instrum", "lead", "melod")}
    for f in sorted(os.listdir(stem_dir)):
        low = f.lower()
        if not low.endswith((".wav", ".flac", ".mp3", ".ogg", ".m4a", ".aiff")):
            continue
        for k, words in keys.items():
            if k not in found and any(w in low for w in words):
                found[k] = os.path.join(stem_dir, f)
    return found


def analyze(ffmpeg, audio, stems_dir, fps, start, duration):
    sr = 44100
    mix = decode_audio(ffmpeg, audio, sr)
    total = len(mix) / sr
    if duration is None:
        duration = max(0.1, total - start)
    duration = min(duration, total - start)
    n = int(math.ceil(total * fps)) + 1
    log(f"audio {total:.1f}s, rendering {start:.1f}s to {start + duration:.1f}s")

    bands = [(20, 90), (90, 250), (250, 2000), (2000, 10000)]
    mixb = band_energies(mix, sr, fps, n, bands)
    sub, low, mid, high = (normalize(mixb[:, i]) for i in range(4))
    loud = normalize(np.sqrt((mixb ** 2).sum(1)))

    stems = find_stems(stems_dir)
    if stems:
        log("stems: " + ", ".join(sorted(stems)))
    if "drums" in stems:
        d = band_energies(decode_audio(ffmpeg, stems["drums"], sr), sr, fps, n, [(30, 150), (5000, 12000)])
        kick_src, high = normalize(d[:, 0]), normalize(d[:, 1])
    else:
        kick_src = normalize(sub * 0.6 + low * 0.4)
    if "bass" in stems:
        sub = normalize(band_energies(decode_audio(ffmpeg, stems["bass"], sr), sr, fps, n, [(25, 400)])[:, 0])
    lead = mid
    if "other" in stems:
        lead = normalize(band_energies(decode_audio(ffmpeg, stems["other"], sr), sr, fps, n, [(200, 6000)])[:, 0])
    vocal = None
    if "vocals" in stems:
        vocal = normalize(band_energies(decode_audio(ffmpeg, stems["vocals"], sr), sr, fps, n, [(150, 5000)])[:, 0])

    kick = onsets(kick_src, fps)
    win = max(1, int(fps * 2))
    drive = np.convolve(loud, np.ones(win) / win, mode="same")
    lo, hi = np.percentile(drive, 30), np.percentile(drive, 90)
    drive = np.clip((drive - lo) / (hi - lo + 1e-9), 0, 1).astype(np.float32)

    feats = {
        "kick": kick,
        "bass": envelope(sub, 0.5, 0.08),
        "lead": envelope(lead, 0.3, 0.05),
        "high": envelope(high, 0.7, 0.25),
        "drive": drive,
        "vocal": envelope(vocal, 0.3, 0.05) if vocal is not None else None,
    }
    return feats, duration, total


# --------------------------------------------------------------------------- backend
def get_backend(name):
    if name in ("auto", "cupy"):
        try:
            import cupy as cp
            a = cp.arange(1024, dtype=cp.float32)
            float((cp.sin(a) * 2).sum())  # forces a kernel compile, catches missing CUDA bits
            return cp, "cupy"
        except Exception as e:  # pragma: no cover
            if name == "cupy":
                log(f"CuPy unavailable ({e.__class__.__name__}: {e}); falling back to NumPy")
    return np, "numpy"


def to_host(xp, a):
    return a.get() if hasattr(a, "get") else a


# --------------------------------------------------------------------------- shapes
def shape_points(path, n, ax, rng):
    """Home positions: a ring by default, or the bright pixels of a PNG (logo, cover art)."""
    if path and cv2 is not None and os.path.exists(path):
        img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
        if img is not None:
            if img.ndim == 3 and img.shape[2] == 4:
                g = img[:, :, 3]
            else:
                g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
            ys, xs = np.nonzero(g > 128)
            if len(xs) > 50:
                pick = rng.integers(0, len(xs), n)
                x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
                w, h = x1 - x0, y1 - y0
                s = min(1.6 * ax / w, 1.5 / h)
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                px = (xs[pick] - cx) * s + rng.normal(0, 0.003, n)
                py = -(ys[pick] - cy) * s + rng.normal(0, 0.003, n)
                return np.stack([px, py], 1).astype(np.float32)
        log(f"shape image unreadable, using ring: {path}")
    th = rng.uniform(0, 2 * np.pi, n)
    r = 0.55 + rng.normal(0, 0.035, n) + (rng.random(n) < 0.25) * rng.uniform(-0.4, 0.0, n)
    return np.stack([np.cos(th) * r, np.sin(th) * r], 1).astype(np.float32)


# --------------------------------------------------------------------------- encoder
def pick_encoder(ffmpeg, choice):
    if choice in ("auto", "nvenc"):
        test = [ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.1",
                "-c:v", "h264_nvenc", "-f", "null", "-"]
        if subprocess.run(test, capture_output=True).returncode == 0:
            return "nvenc"
        if choice == "nvenc":
            log("NVENC not available, using libx264")
    return "x264"


def open_writer(ffmpeg, out, w, h, fps, audio, start, duration, enc, bitrate=0):
    mbps = bitrate if bitrate else 0
    if mbps:
        rate = ["-b:v", f"{mbps}M", "-maxrate", f"{int(mbps * 1.4)}M", "-bufsize", f"{int(mbps * 2)}M"]
        vcodec = (["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", *rate]
                  if enc == "nvenc" else ["-c:v", "libx264", "-preset", "veryfast", *rate])
    else:
        vcodec = (["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "0"]
                  if enc == "nvenc" else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"])
    cmd = [ffmpeg, "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
           "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", audio,
           "-map", "0:v", "-map", "1:a", *vcodec, "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "320k", "-shortest", "-movflags", "+faststart", out]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


# --------------------------------------------------------------------------- render
def render(cfg):
    if cv2 is None:
        sys.exit("OpenCV missing. Run: pip install opencv-python")
    ffmpeg = find_ffmpeg()
    t0 = time.time()
    fps = int(cfg["fps"])
    w, h = frame_size(cfg["aspect"], cfg["height"])
    ax = w / h
    ph_target = min(int(cfg["height"]), int(cfg.get("particle_height") or 1080))
    pw, ph = frame_size(cfg["aspect"], ph_target)
    preset = PRESETS.get(cfg["preset"], PRESETS["purple"])
    lut_host = palette_lut(preset["colors"])
    bg_rgb = (hex_rgb(preset["bg"]) * 255).astype(np.uint8)

    feats, duration, total = analyze(ffmpeg, cfg["audio"], cfg.get("stems"), fps,
                                     float(cfg["start"]), cfg.get("duration"))
    start = float(cfg["start"])
    f0 = int(round(start * fps))
    n_frames = int(round(duration * fps))

    xp, backend = get_backend(cfg["backend"])
    enc = pick_encoder(ffmpeg, cfg["encoder"])
    n = int(cfg["particles"])
    log(f"{w}x{h} (particles {pw}x{ph}) @ {fps} fps, {n_frames} frames, {n:,} particles, engine {backend}, encoder {enc}")

    rng = np.random.default_rng(int(cfg["seed"]))
    home_h = shape_points(cfg.get("shape"), n, ax, rng)
    hold = float(cfg["shape_hold"]) * (1.8 if cfg.get("shape") else 1.0)
    home = xp.asarray(home_h)
    pos = xp.asarray(home_h + rng.normal(0, 0.25, home_h.shape).astype(np.float32))
    vel = xp.zeros((n, 2), xp.float32)
    seed = xp.asarray(rng.random(n).astype(np.float32))
    big = xp.asarray(rng.random(n) < 0.22)
    lut = xp.asarray(lut_host)

    # flow field: analytic curl of a sum of travelling waves (divergence free, cheap)
    waves = [(rng.normal(0, 1.6), rng.normal(0, 1.6), rng.uniform(0.2, 0.7), rng.uniform(0, 6.28), a)
             for a in (0.55, 0.35, 0.2)]

    # static layers drawn once
    bg = np.empty((h, w, 3), np.uint8)
    bg[:] = bg_rgb
    bg_img = None
    if cfg.get("bg_image") and os.path.exists(cfg["bg_image"]):
        im = cv2.imread(cfg["bg_image"], cv2.IMREAD_COLOR)
        if im is not None:
            ih, iw = im.shape[:2]
            s = max(w / iw, h / ih)
            im = cv2.resize(im, (int(iw * s) + 1, int(ih * s) + 1), interpolation=cv2.INTER_AREA)
            y0, x0 = (im.shape[0] - h) // 2, (im.shape[1] - w) // 2
            bg_img = cv2.cvtColor(im[y0:y0 + h, x0:x0 + w], cv2.COLOR_BGR2RGB)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    vignette = np.clip(1.15 - 0.55 * d ** 1.6, 0, 1)
    vignette = (np.repeat(vignette[:, :, None], 3, 2) * 255).astype(np.uint8)
    del yy, xx, d

    acc = xp.zeros((ph * pw, 3), xp.float32)
    scale = ph / 2.0
    offs = [(0, 0), (1, 0), (0, 1), (1, 1)]
    dt = 1.0 / fps
    trail = float(cfg["trail"])
    expo = float(cfg["exposure"])
    density = float(np.clip((pw * ph) / (n * 10.0), 0.03, 2.0)) * (1.0 - trail) / 0.18
    qs = (max(2, pw // 4), max(2, ph // 4))

    out_path = cfg["out"]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    br = cfg.get("bitrate", "auto")
    if br in (None, "auto"):
        br = 45 if h >= 2160 else (24 if h >= 1440 else 12)  # upload-ready, YouTube SDR guidance
    elif str(br).lower() in ("max", "quality"):
        br = 0
    br = float(br)
    proc = open_writer(ffmpeg, out_path, w, h, fps, cfg["audio"], start, duration, enc, br)
    last_report = 0
    try:
        for i in range(n_frames):
            fi = min(f0 + i, len(feats["kick"]) - 1)
            t = (f0 + i) / fps
            kick = float(feats["kick"][fi])
            bass = float(feats["bass"][fi])
            lead = float(feats["lead"][fi])
            high = float(feats["high"][fi])
            drive = float(feats["drive"][fi])
            voc = float(feats["vocal"][fi]) if feats["vocal"] is not None else 0.0

            x, y = pos[:, 0], pos[:, 1]
            fx = xp.zeros_like(x)
            fy = xp.zeros_like(y)
            for kx, ky, om, phase, amp in waves:
                c = xp.cos(kx * x + ky * y + om * t + phase) * amp
                fx += c * ky
                fy -= c * kx
            swirl = (0.05 + 0.35 * bass) * float(cfg["swirl"])
            r = xp.sqrt(x * x + y * y) + 1e-4
            if kick > 0.05:
                push = kick * 0.9 * float(cfg["burst"]) * (0.3 + seed)
                vel[:, 0] += x / r * push
                vel[:, 1] += y / r * push
            pull = (3.0 + 6.0 * drive) * hold
            vel[:, 0] += ((home[:, 0] - x) * pull - x * 0.05) * dt
            vel[:, 1] += ((home[:, 1] - y) * pull - y * 0.05) * dt
            if high > 0.05:
                jit = high * 0.9 * float(cfg["sparkle"])
                vel += xp.random.standard_normal((n, 2)).astype(xp.float32) * jit * dt * 6
            vel *= math.exp(-3.2 * dt)
            pos[:, 0] += (vel[:, 0] + fx * swirl) * dt
            pos[:, 1] += (vel[:, 1] + fy * swirl) * dt

            out_of = (xp.abs(pos[:, 0]) > ax * 1.1) | (xp.abs(pos[:, 1]) > 1.1)
            if bool(out_of.any()):
                pos[out_of] = home[out_of]
                vel[out_of] = 0

            speed = xp.sqrt(vel[:, 0] ** 2 + vel[:, 1] ** 2)
            ci = xp.clip(speed * 0.35 + seed * 0.35 + lead * 0.35 + voc * 0.15 + kick * 0.2, 0, 0.999)
            col = lut[(ci * 255).astype(xp.int32)]
            bright = (0.25 + 0.6 * xp.clip(speed * 0.5, 0, 1) + 0.5 * high * (seed > 0.85)) * (0.6 + 0.6 * drive)
            col = col * (bright * density)[:, None]

            px = (pos[:, 0] * scale + pw / 2).astype(xp.int32)
            py = (-pos[:, 1] * scale + ph / 2).astype(xp.int32)
            acc *= trail
            for j, (ox, oy) in enumerate(offs):
                sel = big if j else xp.ones(n, bool)
                qx, qy = px + ox, py + oy
                ok = sel & (qx >= 0) & (qx < pw) & (qy >= 0) & (qy < ph)
                idx = (qy * pw + qx)[ok]
                cw = col[ok]
                for ch in range(3):
                    acc[:, ch] += xp.bincount(idx, weights=cw[:, ch], minlength=ph * pw).astype(xp.float32)

            gain = expo * (1.0 + 0.6 * kick)
            img = (1.0 - xp.exp(-acc * gain)) * 255.0
            frame = to_host(xp, img.astype(xp.uint8)).reshape(ph, pw, 3)

            small = cv2.resize(frame, qs, interpolation=cv2.INTER_AREA)
            small = cv2.GaussianBlur(small, (0, 0), 3 + 4 * kick)
            glow = cv2.resize(small, (pw, ph), interpolation=cv2.INTER_LINEAR)
            out = cv2.addWeighted(frame, 1.0, glow, float(cfg["bloom"]) * (0.7 + 0.8 * kick), 0)
            if (pw, ph) != (w, h):
                out = cv2.resize(out, (w, h), interpolation=cv2.INTER_LINEAR)
            base = bg
            if bg_img is not None:
                base = cv2.addWeighted(bg, 1.0, bg_img, 0.18 + 0.12 * bass, 0)
            out = cv2.add(out, base)
            out = cv2.multiply(out, vignette, scale=1 / 255.0)
            proc.stdin.write(out.tobytes())

            pct = (i + 1) * 100 // n_frames
            if pct >= last_report + 5 or i == n_frames - 1:
                last_report = pct
                el = time.time() - t0
                eta = el / (i + 1) * (n_frames - i - 1)
                log(f"{pct:3d}%  frame {i + 1}/{n_frames}  elapsed {el:5.0f}s  eta {eta:5.0f}s")
    finally:
        proc.stdin.close()
        rc = proc.wait()
    if rc != 0:
        sys.exit(f"FFmpeg exited with code {rc}")

    secs = time.time() - t0
    meta = {"tool": "particles", "version": VERSION, "out": os.path.abspath(out_path),
            "audio": os.path.abspath(cfg["audio"]), "stems": cfg.get("stems"),
            "title": cfg.get("title"), "preset": cfg["preset"], "size": [w, h], "fps": fps,
            "start": start, "duration": round(duration, 3), "particles": n, "engine": backend,
            "encoder": enc, "bitrate_mbps": br, "render_seconds": round(secs, 1),
            "finished": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.splitext(out_path)[0] + ".render.json", "w") as f:
        json.dump(meta, f, indent=2)
    log(f"done in {secs:.0f}s -> {out_path}")
    return meta


# --------------------------------------------------------------------------- selftest
def make_test_audio(path, seconds=8, sr=44100, bpm=140):
    t = np.arange(int(seconds * sr)) / sr
    sig = np.zeros_like(t)
    beat = 60 / bpm
    for k in np.arange(0, seconds, beat):
        m = (t >= k) & (t < k + 0.35)
        tt = t[m] - k
        sig[m] += np.sin(2 * np.pi * (45 + 120 * np.exp(-tt * 25)) * tt) * np.exp(-tt * 7) * 0.9
    for k in np.arange(beat / 2, seconds, beat / 2):
        m = (t >= k) & (t < k + 0.04)
        sig[m] += np.random.default_rng(1).normal(0, 0.15, m.sum())
    notes = [293.66, 349.23, 440.0, 415.30, 587.33, 554.37]
    for j, k in enumerate(np.arange(0, seconds, beat)):
        m = (t >= k) & (t < k + beat)
        tt = t[m] - k
        sig[m] += np.sin(2 * np.pi * notes[j % len(notes)] * 2 * tt) * np.exp(-tt * 5) * 0.25
    sig = np.clip(sig / np.abs(sig).max() * 0.9, -1, 1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((sig * 32767).astype(np.int16).tobytes())


def selftest(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    wav = os.path.join(out_dir, "selftest.wav")
    make_test_audio(wav)
    cfg = dict(DEFAULTS, audio=wav, out=os.path.join(out_dir, "selftest.mp4"),
               height=360, particles=60000, duration=6, title="selftest")
    meta = render(cfg)
    log(f"SELFTEST OK  engine={meta['engine']}  encoder={meta['encoder']}  {meta['render_seconds']}s")


# --------------------------------------------------------------------------- cli
def main():
    p = argparse.ArgumentParser(description="Audio-reactive video renderer")
    p.add_argument("--audio")
    p.add_argument("--stems", help="folder of stems (file names containing drums, bass, vocals, other)")
    p.add_argument("--out")
    p.add_argument("--job", help="JSON job file; may hold one job or {'renders': [...]}")
    p.add_argument("--preset", choices=sorted(PRESETS))
    p.add_argument("--aspect", help="16:9, 9:16 or 1:1")
    p.add_argument("--height", type=int, help="short side in pixels: 1080, 1440, 2160")
    p.add_argument("--fps", type=int)
    p.add_argument("--particles", type=int)
    p.add_argument("--start", type=float, help="clip start in seconds")
    p.add_argument("--duration", type=float, help="clip length in seconds (default: rest of song)")
    p.add_argument("--bg-image", dest="bg_image", help="cover art or still shown faintly behind")
    p.add_argument("--shape", help="PNG whose bright or opaque pixels the particles gather into")
    p.add_argument("--backend", choices=["auto", "numpy", "cupy"])
    p.add_argument("--encoder", choices=["auto", "nvenc", "x264"])
    p.add_argument("--seed", type=int)
    for k in ("trail", "exposure", "bloom", "burst", "swirl", "sparkle", "shape_hold"):
        p.add_argument(f"--{k.replace('_', '-')}", dest=k, type=float)
    p.add_argument("--title")
    p.add_argument("--particle-height", dest="particle_height", type=int, help="particle layer resolution, short side (default 1080; upscaled to the video size)")
    p.add_argument("--bitrate", help="video Mbps: auto (upload-ready: 45 at 4K, 24 at 1440p, 12 at 1080p), a number, or max for archive quality")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--version", action="version", version=VERSION)
    a = p.parse_args()

    if a.selftest:
        selftest(os.path.join(os.path.dirname(os.path.abspath(__file__)), "selftest_output"))
        return

    jobs = [{}]
    if a.job:
        with open(a.job) as f:
            data = json.load(f)
        base_dir = os.path.dirname(os.path.abspath(a.job))
        jobs = data.get("renders", [data]) if isinstance(data, dict) else data
        for j in jobs:
            for k in ("audio", "stems", "out", "bg_image", "shape"):
                if j.get(k) and not os.path.isabs(j[k]):
                    j[k] = os.path.join(base_dir, j[k])
    cli = {k: v for k, v in vars(a).items() if v is not None and k in DEFAULTS}
    for j in jobs:
        cfg = dict(DEFAULTS)
        cfg.update(j)
        cfg.update(cli)
        if not cfg.get("audio"):
            p.error("--audio is required (or set it in the job file)")
        if not cfg.get("out"):
            cfg["out"] = os.path.splitext(cfg["audio"])[0] + f"_{cfg['preset']}.mp4"
        render(cfg)


if __name__ == "__main__":
    main()

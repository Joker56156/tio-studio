#!/usr/bin/env python3
"""Audio toolbox. Runs on your own machine, so nothing here spends music-generator credits.

  toolbox.py stems IN.wav [--kind vocals|drums|best] [--out DIR]
  toolbox.py fx IN.wav OUT.wav [--preset tape|room|master]
  toolbox.py match TARGET.wav REFERENCE.wav OUT.wav
  toolbox.py beats IN.wav [--json OUT.json]

stems   vocals = MDX-Net (about 1.6 s of work per second of song), drums = drum split (fast),
        best = BS-Roformer (cleanest, very slow without a graphics card, so run it on the PC).
fx      tape = low-pass, slow warble, room, compressor, limiter;
        room = a little space and glue; master = compressor and limiter only.
match   makes TARGET sound as loud and as bright as REFERENCE (24-bit WAV out).
beats   tempo and beat times.
Outputs go where you point them. Never write over your master.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
import _path  # noqa: E402,F401
import studio_config as cfg  # noqa: E402

os.environ["PATH"] = os.path.dirname(cfg.ffmpeg()) + os.pathsep + os.environ.get("PATH", "")
MODELS = os.environ.get("STUDIO_MODELS") or os.path.join(HERE, "models")
STEM_MODELS = {
    "vocals": "UVR-MDX-NET-Inst_HQ_3.onnx",
    "drums": "kuielab_a_drums.onnx",
    "best": "model_bs_roformer_ep_317_sdr_12.9755.ckpt",
}


def stems(src, kind, out):
    from audio_separator.separator import Separator
    os.makedirs(out, exist_ok=True)
    t = time.time()
    sep = Separator(output_dir=out, model_file_dir=MODELS, output_format="WAV")
    sep.load_model(model_filename=STEM_MODELS[kind])
    files = sep.separate(src)
    print(f"stems {kind}: {len(files)} file(s) in {time.time() - t:.1f}s -> {out}")
    for f in files:
        print("  ", f)
    return files


def fx(src, dst, preset):
    import numpy as np
    import soundfile as sf
    from pedalboard import Chorus, Compressor, LadderFilter, Limiter, Pedalboard, Reverb
    x, sr = sf.read(src, dtype="float32", always_2d=True)
    chains = {
        "tape": [LadderFilter(mode=LadderFilter.Mode.LPF24, cutoff_hz=9000, resonance=0.2),
                 Chorus(rate_hz=0.55, depth=0.18, centre_delay_ms=6.0, feedback=0.0, mix=0.28),
                 Reverb(room_size=0.45, damping=0.6, wet_level=0.12, dry_level=0.9),
                 Compressor(threshold_db=-14, ratio=2.5, attack_ms=10, release_ms=120), Limiter(threshold_db=-1.0)],
        "room": [Reverb(room_size=0.3, damping=0.5, wet_level=0.08, dry_level=0.95),
                 Compressor(threshold_db=-16, ratio=2.0, attack_ms=15, release_ms=150), Limiter(threshold_db=-1.0)],
        "master": [Compressor(threshold_db=-14, ratio=2.0, attack_ms=10, release_ms=120), Limiter(threshold_db=-1.0)],
    }
    t = time.time()
    y = Pedalboard(chains[preset])(x.T.copy(), sr).T
    sf.write(dst, np.clip(y, -1, 1), sr, subtype="PCM_24")
    print(f"fx {preset}: {len(x) / sr:.1f}s of audio in {time.time() - t:.2f}s -> {dst}")


def lufs(path):
    import pyloudnorm as pyln
    import soundfile as sf
    x, sr = sf.read(path, dtype="float32")
    return round(pyln.Meter(sr).integrated_loudness(x), 2)


def match(target, reference, dst):
    import matchering as mg
    t = time.time()
    mg.process(target=target, reference=reference, results=[mg.pcm24(dst)])
    print(f"match: {time.time() - t:.1f}s  LUFS target {lufs(target)} -> {lufs(dst)} (reference {lufs(reference)}) -> {dst}")


def beats(src, js=None):
    import librosa
    import numpy as np
    t = time.time()
    y, sr = librosa.load(src, sr=22050, mono=True)
    tempo, bt = librosa.beat.beat_track(y=y, sr=sr, trim=False)
    times = librosa.frames_to_time(bt, sr=sr)
    bpm = float(np.asarray(tempo).reshape(-1)[0])
    print(f"beats: {bpm:.2f} BPM, {len(times)} beats, {time.time() - t:.1f}s")
    if js:
        json.dump({"bpm": round(bpm, 2), "beats": [round(float(v), 3) for v in times]}, open(js, "w"), indent=0)
    return bpm, len(times)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stems"); s.add_argument("src"); s.add_argument("--kind", default="vocals", choices=STEM_MODELS); s.add_argument("--out")
    f = sub.add_parser("fx"); f.add_argument("src"); f.add_argument("dst"); f.add_argument("--preset", default="tape", choices=["tape", "room", "master"])
    m = sub.add_parser("match"); m.add_argument("target"); m.add_argument("reference"); m.add_argument("dst")
    b = sub.add_parser("beats"); b.add_argument("src"); b.add_argument("--json")
    a = ap.parse_args()
    if a.cmd == "stems":
        stems(a.src, a.kind, a.out or os.path.join(os.path.dirname(os.path.abspath(a.src)), "stems"))
    elif a.cmd == "fx":
        fx(a.src, a.dst, a.preset)
    elif a.cmd == "match":
        match(a.target, a.reference, a.dst)
    else:
        beats(a.src, a.json)


if __name__ == "__main__":
    sys.exit(main())

"""Reads config.json at the top of the repo (copy config.example.json). Every script gets its paths from here."""
import json
import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))


def load():
    path = os.environ.get("STUDIO_CONFIG") or os.path.join(ROOT, "config.json")
    if not os.path.isfile(path):
        raise SystemExit("config.json not found. Copy config.example.json to config.json and set your folders.")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def folder(*parts):
    """A folder inside the work folder, made if needed."""
    p = os.path.join(load()["work"], *parts)
    os.makedirs(p, exist_ok=True)
    return p


def ffmpeg():
    """System ffmpeg, else the copy that comes with imageio-ffmpeg."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise SystemExit("ffmpeg not found. Install it, or: pip install imageio-ffmpeg")

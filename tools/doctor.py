"""Checks what is installed and what is missing.   python tools/doctor.py laptop | pc"""
import importlib.util, json, os, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "pc")]
import studio_config as cfg  # noqa: E402

role = sys.argv[1] if len(sys.argv) > 1 else "pc"
C, bad = cfg.load(), 0


def show(ok, what, fix=""):
    global bad
    bad += not ok
    print(("ok      " if ok else "MISSING ") + what + ("" if ok else "   " + fix))


mods = {"laptop": ["mcp", "rapidocr", "PIL"], "pc": ["cv2", "numpy", "onnxruntime", "pedalboard", "librosa", "audio_separator"]}[role]
for m in mods:
    show(importlib.util.find_spec(m) is not None, "python package " + m, f"run setup.bat {role}")
if role == "laptop":
    show(os.path.isdir(C["shared"]), "shared folder " + C["shared"], "set \"shared\" in config.json")
    show(os.path.isdir(C["downloads"]), "downloads folder " + C["downloads"], "make a folder and point the browser's downloads at it")
else:
    smi = shutil.which("nvidia-smi")
    card = subprocess.run([smi, "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip() if smi else ""
    show(bool(card), "graphics card " + card, "install the NVIDIA driver")
    show(bool(shutil.which("ffmpeg")), "ffmpeg", "install it from ffmpeg.org (the bundled copy also works)")
    show(os.path.isdir(os.path.join(C["comfy"], "ComfyUI")), "ComfyUI", "set \"comfy\" in config.json")
    show(os.path.isfile(C["video2x"]), "Video2X", "set \"video2x\" in config.json")
    show(os.path.isfile(C["blender"]), "Blender (3D only)", "set \"blender\" in config.json")
    show(bool(shutil.which("gcc")), "gcc (drawn motion and pop-out only)", "install MSYS2 or WinLibs")
    from fetch_models import SETS
    for name, files in SETS.items():
        miss = [f for _, f, sub in files if not os.path.exists(os.path.join(C["comfy"], "ComfyUI", "models", sub, os.path.basename(f).lstrip("*")))]
        show(not miss, f"models: {name} ({len(files) - len(miss)} of {len(files)})", f"python pc/fetch_models.py {name}")
print("\nAll set." if not bad else f"\n{bad} missing. You only need the ones for the parts you use.")

"""Watches the downloads folder. Each new picture takes the next code in the queue, gets its name and is filed.

Claude fills the queue with the server's expect_downloads tool before it downloads anything, in arrival order.
The original download is moved to a parked folder, never deleted. Padded copies (4:5, 1:1, 9:16) are never cropped.
"""
import json, os, shutil, time
import _path  # noqa: F401
import studio_config as cfg
import library as L
from PIL import Image, ImageEnhance, ImageFilter

DL = cfg.load()["downloads"]
PARK = os.path.join(DL, "_filed")
SIZES = {"4x5": (1080, 1350), "1x1": (1080, 1080), "9x16": (1080, 1920)}
EXT = {b"RIFF": ".webp", b"\x89PNG": ".png", b"\xff\xd8\xff": ".jpg"}


def kind(path):
    head = open(path, "rb").read(4)
    return next((e for k, e in EXT.items() if head.startswith(k)), None)


def pad(im, w, h):
    """The whole picture on a blurred, darkened copy of itself."""
    im = im.convert("RGB")
    s = max(w / im.width, h / im.height)
    bg = im.resize((int(im.width * s) + 1, int(im.height * s) + 1))
    x, y = (bg.width - w) // 2, (bg.height - h) // 2
    bg = ImageEnhance.Brightness(bg.crop((x, y, x + w, y + h)).filter(ImageFilter.GaussianBlur(40))).enhance(.45)
    s = min(w / im.width, h / im.height)
    fg = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    bg.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2))
    return bg


def settled(path):
    a = os.path.getsize(path)
    time.sleep(1)
    return a > 0 and a == os.path.getsize(path)


def file_one(src, job, ext):
    dest = L.inside(os.path.join(L.RENDERS, job["code"].rsplit("-P", 1)[0]))
    os.makedirs(dest, exist_ok=True)
    base = os.path.join(dest, f"{job['code']}_{job['generator']}")
    if os.path.exists(base + ext):
        raise FileExistsError(base + ext)
    shutil.copyfile(src, base + ext)
    with Image.open(base + ext) as im:
        im.load()
        os.makedirs(os.path.join(dest, "padded"), exist_ok=True)
        for k, (w, h) in SIZES.items():
            pad(im, w, h).save(os.path.join(dest, "padded", f"{os.path.basename(base)}_{k}.jpg"), quality=92)
    os.makedirs(PARK, exist_ok=True)
    shutil.move(src, os.path.join(PARK, time.strftime("%y%m%d_%H%M%S_") + os.path.basename(src)))
    print("filed", os.path.basename(base + ext), flush=True)


def main():
    os.makedirs(DL, exist_ok=True)
    seen = set(os.listdir(DL))
    print("watching", DL, flush=True)
    while True:
        time.sleep(2)
        L.write_text(os.path.join(L.STATUS, "sorter_heartbeat.txt"), str(time.time()))
        new = [f for f in os.listdir(DL) if f not in seen and os.path.isfile(os.path.join(DL, f))
               and not f.endswith((".crdownload", ".tmp", ".part"))]
        for f in sorted(new, key=lambda x: os.path.getmtime(os.path.join(DL, x))):
            p, q = os.path.join(DL, f), L.read_json(L.EXPECT, [])
            try:
                if not settled(p):
                    continue
                ext = kind(p)
                seen.add(f)
                if not ext or not q:
                    continue
                file_one(p, q[0], ext)
                # Read the queue again: Claude may have added to it meanwhile.
                L.write_text(L.EXPECT, json.dumps(L.read_json(L.EXPECT, [])[1:], indent=1))
            except Exception as e:
                print("error", f, e, flush=True)


if __name__ == "__main__":
    main()

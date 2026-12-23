"""Turns each still into a 5-second moving shot with Wan 2.2 image to video.

  python pc/animate.py shots.json [id ...]        full quality, 720x1280, about 10 minutes a shot on a 24 GB card
  python pc/animate.py shots.json --fast [id ...] quick 4-step test at 480x832

Reads id, still and motion from each shot. Writes <project>/clips/<id>.mp4 (16 frames a second). Finished shots are skipped.
The full setting leaves the speed LoRA off for the first half of the steps, which is what decides how much things move.
"""
import json, os, shutil, subprocess, sys
import _path  # noqa: F401
import studio_config as cfg
from comfy import Comfy, files, node

NEGATIVE = ("stiff, frozen, static pose, slow motion, still picture, distorted hands, extra limbs, extra fingers, "
            "morphing face, garbled text, blurry, low quality, watermark, subtitles")


def graph(image, motion, seed, prefix, w, h, frames=81, fast=False):
    steps, half = (4, 2) if fast else (10, 5)
    g = {
        "uh": node("UNETLoader", unet_name="wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", weight_dtype="default"),
        "ul": node("UNETLoader", unet_name="wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", weight_dtype="default"),
        "lh": node("LoraLoaderModelOnly", model=["uh", 0], strength_model=1.0,
                   lora_name="wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors"),
        "ll": node("LoraLoaderModelOnly", model=["ul", 0], strength_model=1.0,
                   lora_name="wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors"),
        "mh": node("ModelSamplingSD3", model=["lh" if fast else "uh", 0], shift=5.0 if fast else 8.0),
        "ml": node("ModelSamplingSD3", model=["ll", 0], shift=5.0 if fast else 8.0),
        "clip": node("CLIPLoader", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan", device="default"),
        "vae": node("VAELoader", vae_name="wan_2.1_vae.safetensors"),
        "pos": node("CLIPTextEncode", clip=["clip", 0], text=motion),
        "neg": node("CLIPTextEncode", clip=["clip", 0], text=NEGATIVE),
        "img": node("LoadImage", image=image),
        "fit": node("ImageScale", image=["img", 0], upscale_method="lanczos", width=w, height=h, crop="center"),
        "i2v": node("WanImageToVideo", positive=["pos", 0], negative=["neg", 0], vae=["vae", 0], width=w, height=h,
                    length=frames, batch_size=1, start_image=["fit", 0]),
        "k1": node("KSamplerAdvanced", model=["mh", 0], add_noise="enable", noise_seed=seed, steps=steps, cfg=1.0 if fast else 3.5,
                   sampler_name="euler", scheduler="simple", positive=["i2v", 0], negative=["i2v", 1], latent_image=["i2v", 2],
                   start_at_step=0, end_at_step=half, return_with_leftover_noise="enable"),
        "k2": node("KSamplerAdvanced", model=["ml", 0], add_noise="disable", noise_seed=seed, steps=steps, cfg=1.0,
                   sampler_name="euler", scheduler="simple", positive=["i2v", 0], negative=["i2v", 1], latent_image=["k1", 0],
                   start_at_step=half, end_at_step=10000, return_with_leftover_noise="disable"),
        "dec": node("VAEDecode", samples=["k2", 0], vae=["vae", 0]),
        "save": node("SaveImage", images=["dec", 0], filename_prefix=prefix)}
    if not fast:
        del g["lh"]
    return g


def main():
    args = [a for a in sys.argv[1:] if a != "--fast"]
    fast = "--fast" in sys.argv
    path = os.path.abspath(args[0])
    proj, base, only = json.load(open(path, encoding="utf-8")), os.path.dirname(path), args[1:]
    out = os.path.join(base, "tests" if fast else "clips")
    os.makedirs(out, exist_ok=True)
    w, h = [480, 832] if fast else proj.get("shot_size", [720, 1280])
    if proj.get("wide"):
        w, h = max(w, h), min(w, h)
    with Comfy() as c:
        for s in proj["shots"]:
            dst = os.path.join(out, s["id"] + ".mp4")
            if (only and s["id"] not in only) or os.path.exists(dst):
                continue
            img = c.upload(os.path.join(base, s["still"]), f"studio_{s['id']}{os.path.splitext(s['still'])[1]}")
            got = files(c.run(graph(img, s["motion"], s.get("seed", 1), "studio/" + s["id"], w, h, fast=fast), s["id"]))
            if not got:
                continue
            fr = os.path.join(out, s["id"] + "_frames")
            shutil.rmtree(fr, ignore_errors=True)
            os.makedirs(fr)
            for k, f in enumerate(got):
                shutil.copy(f, os.path.join(fr, f"{k:04d}.png"))
            subprocess.run([cfg.ffmpeg(), "-y", "-v", "error", "-framerate", "16", "-i", os.path.join(fr, "%04d.png"),
                            "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", dst], check=True)
            print("saved", dst, flush=True)


if __name__ == "__main__":
    main() if len(sys.argv) > 1 else print(__doc__)

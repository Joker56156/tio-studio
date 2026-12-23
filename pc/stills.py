"""Makes the starting picture of each shot from a reference picture, with Qwen Image Edit 2511 (4 steps).

  python pc/stills.py shots.json [id ...]

Each shot in shots.json needs id, reference and still_prompt. Two takes per shot go to <project>/stills.
Look at every still before animating: a bad still makes a bad shot.
"""
import json, os, shutil, sys
import _path  # noqa: F401
from comfy import Comfy, files, node


def graph(image, prompt, seed, prefix, w=864, h=1536):
    return {
        "unet": node("UNETLoader", unet_name="qwen_image_edit_2511_fp8mixed.safetensors", weight_dtype="default"),
        "lora": node("LoraLoaderModelOnly", model=["unet", 0], strength_model=1.0,
                     lora_name="Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors"),
        "shift": node("ModelSamplingAuraFlow", model=["lora", 0], shift=3.1),
        "norm": node("CFGNorm", model=["shift", 0], strength=1.0),
        "clip": node("CLIPLoader", clip_name="qwen_2.5_vl_7b_fp8_scaled.safetensors", type="qwen_image", device="default"),
        "vae": node("VAELoader", vae_name="qwen_image_vae.safetensors"),
        "img": node("LoadImage", image=image),
        "pos": node("TextEncodeQwenImageEditPlus", clip=["clip", 0], vae=["vae", 0], image1=["img", 0], prompt=prompt),
        "neg": node("TextEncodeQwenImageEditPlus", clip=["clip", 0], vae=["vae", 0], image1=["img", 0], prompt=""),
        "pref": node("FluxKontextMultiReferenceLatentMethod", conditioning=["pos", 0], reference_latents_method="index_timestep_zero"),
        "nref": node("FluxKontextMultiReferenceLatentMethod", conditioning=["neg", 0], reference_latents_method="index_timestep_zero"),
        "size": node("EmptySD3LatentImage", width=w, height=h, batch_size=1),
        "k": node("KSampler", model=["norm", 0], positive=["pref", 0], negative=["nref", 0], latent_image=["size", 0],
                  seed=seed, steps=4, cfg=1.0, sampler_name="euler", scheduler="simple", denoise=1.0),
        "dec": node("VAEDecode", samples=["k", 0], vae=["vae", 0]),
        "save": node("SaveImage", images=["dec", 0], filename_prefix=prefix)}


def main():
    path = os.path.abspath(sys.argv[1])
    proj, base = json.load(open(path, encoding="utf-8")), os.path.dirname(path)
    only = sys.argv[2:]
    out = os.path.join(base, "stills")
    os.makedirs(out, exist_ok=True)
    w, h = proj.get("still_size", [864, 1536])
    with Comfy() as c:
        for s in proj["shots"]:
            if "still_prompt" not in s or (only and s["id"] not in only):
                continue
            ref = c.upload(os.path.join(base, s["reference"]))
            for take in (1, 2):
                dst = os.path.join(out, f"{s['id']}_{take}.png")
                if os.path.exists(dst):
                    continue
                got = files(c.run(graph(ref, s["still_prompt"], s.get("seed", 1) + take, "studio/still", w, h), f"{s['id']} take {take}"))
                if got:
                    shutil.copy(got[0], dst)


if __name__ == "__main__":
    main() if len(sys.argv) > 1 else print(__doc__)

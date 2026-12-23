"""Downloads model files into ComfyUI from their official Hugging Face pages. Nothing is redistributed here.

  python pc/fetch_models.py list
  python pc/fetch_models.py stills animate          the two sets you need for films (about 70 GB)
  python pc/fetch_models.py lipsync                 InfiniteTalk lip sync
  python pc/fetch_models.py ltx                     LTX-2.3 (read and accept its license page first)
Needs: pip install huggingface_hub. Files that exist are skipped. Read each model's license before you sell work made with it.
"""
import os, shutil, sys
import _path  # noqa: F401
import studio_config as cfg

HF = "split_files/"
SETS = {
    "stills": [
        ("Comfy-Org/Qwen-Image-Edit_ComfyUI", HF + "diffusion_models/qwen_image_edit_2511_fp8mixed.safetensors", "diffusion_models"),
        ("Comfy-Org/Qwen-Image_ComfyUI", HF + "text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors", "text_encoders"),
        ("Comfy-Org/Qwen-Image_ComfyUI", HF + "vae/qwen_image_vae.safetensors", "vae"),
        ("lightx2v/Qwen-Image-Edit-2511-Lightning", "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors", "loras")],
    "animate": [
        ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged", HF + "diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "diffusion_models"),
        ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged", HF + "diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "diffusion_models"),
        ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged", HF + "loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", "loras"),
        ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged", HF + "loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors", "loras"),
        ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged", HF + "vae/wan_2.1_vae.safetensors", "vae"),
        ("Comfy-Org/Wan_2.1_ComfyUI_repackaged", HF + "text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors", "text_encoders")],
    # A leading * means: find the file by name anywhere in that repository.
    "lipsync": [
        ("Comfy-Org/Wan_2.1_ComfyUI_repackaged", HF + "clip_vision/clip_vision_h.safetensors", "clip_vision"),
        ("Kijai/WanVideo_comfy", "*Wan2_1-InfiniTetalk-Single_fp16.safetensors", "diffusion_models"),
        ("Kijai/WanVideo_comfy", "*Wan2_1-I2V-14B-480P_fp8_e4m3fn.safetensors", "diffusion_models"),
        ("Kijai/WanVideo_comfy", "*Wan2_1_VAE_bf16.safetensors", "vae"),
        ("Kijai/WanVideo_comfy", "*umt5-xxl-enc-bf16.safetensors", "text_encoders"),
        ("Kijai/WanVideo_comfy", "*lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors", "loras")],
    "ltx": [
        ("Lightricks/LTX-2.3-fp8", "ltx-2.3-22b-dev-fp8.safetensors", "checkpoints"),
        ("Comfy-Org/LTX-2.3", HF + "loras/ltx_2.3_22b_distilled_1.1_lora_dynamic_fro09_avg_rank_111_bf16.safetensors", "loras")],
}


def main():
    want = sys.argv[1:]
    if not want or want == ["list"]:
        for k, v in SETS.items():
            print(k)
            for repo, f, sub in v:
                print(f"   models/{sub}/{os.path.basename(f).lstrip('*')}   from https://huggingface.co/{repo}")
        return
    from huggingface_hub import HfApi, hf_hub_download
    root = os.path.join(cfg.load()["comfy"], "ComfyUI", "models")
    bad = 0
    for name in want:
        for repo, f, sub in SETS[name]:
            dst = os.path.join(root, sub, os.path.basename(f).lstrip("*"))
            if os.path.exists(dst):
                print("have", dst)
                continue
            try:
                if f.startswith("*"):
                    hits = [x for x in HfApi().list_repo_files(repo) if x.endswith(f[1:])]
                    if not hits:
                        raise FileNotFoundError(f"{f[1:]} is no longer in {repo}; look for its new name there")
                    f = hits[0]
                print("getting", f, flush=True)
                p = hf_hub_download(repo, f, local_dir=os.path.join(root, "_download"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.move(p, dst)
            except Exception as e:
                bad += 1
                print("FAILED", repo, f, type(e).__name__, str(e)[:200])
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()

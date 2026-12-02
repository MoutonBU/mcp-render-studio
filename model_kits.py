"""One-click model kits: the main model plus every companion file it needs (text encoder, VAE, vision encoder, fast LoRAs),
downloaded to the program's own models folder, with the workflow written automatically. The user picks a name, nothing else."""
import json
import os

import local_ai
import video_workflows as VW

W22 = "Comfy-Org/Wan_2.2_ComfyUI_Repackaged"
W21 = "Comfy-Org/Wan_2.1_ComfyUI_repackaged"
UMT5 = (W21, "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors", "text_encoders", 6.74)
VAE21 = (W21, "split_files/vae/wan_2.1_vae.safetensors", "vae", 0.25)
VAE22 = (W22, "split_files/vae/wan2.2_vae.safetensors", "vae", 1.41)
CLIPV = (W21, "split_files/clip_vision/clip_vision_h.safetensors", "clip_vision", 1.26)
T5 = ("comfyanonymous/flux_text_encoders", "t5xxl_fp8_e4m3fn.safetensors", "text_encoders", 4.89)


def f22(name, folder, gb):
    return (W22, "split_files/%s/%s" % (folder, name), folder, gb)


# key, name shown, what it is for, family, picture-to-video?, files, picks (slot -> file name), settings label
KITS = [
    dict(key="wan22_5b", name="Wan 2.2 5B  -  fast, good for most graphics cards", info="Picture to video and text to video in one model. 720p at 24 frames per second. Needs about 8 GB of video memory.",
         fam="wan22_5b", modes=(True, False), files=[f22("wan2.2_ti2v_5B_fp16.safetensors", "diffusion_models", 10.0), UMT5, VAE22],
         picks=dict(unet="wan2.2_ti2v_5B_fp16.safetensors", clip="umt5_xxl_fp8_e4m3fn_scaled.safetensors", vae="wan2.2_vae.safetensors"), label="Wan 2.2 5B"),
    dict(key="wan22_14b_i2v", name="Wan 2.2 14B  -  best quality, picture to video (fast 4-step mode)", info="The big model, made fast with the lightning LoRAs: 4 steps instead of 20. Best with 16 GB of video memory or more.",
         fam="wan22_14b", modes=(True,), files=[f22("wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "diffusion_models", 14.29), f22("wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "diffusion_models", 14.29),
                                              f22("wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", "loras", 1.23), f22("wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors", "loras", 1.23), UMT5, VAE21],
         picks=dict(high="wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", low="wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", clip="umt5_xxl_fp8_e4m3fn_scaled.safetensors",
                    vae="wan_2.1_vae.safetensors", lora_high="wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", lora_low="wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors"),
         label="Wan 2.2 14B fast"),
    dict(key="wan22_14b_t2v", name="Wan 2.2 14B  -  best quality, text to video (fast 4-step mode)", info="Text to video with the big model and the lightning LoRAs. Best with 16 GB of video memory or more.",
         fam="wan22_14b", modes=(False,), files=[f22("wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors", "diffusion_models", 14.29), f22("wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors", "diffusion_models", 14.29),
                                              f22("wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors", "loras", 1.23), f22("wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors", "loras", 1.23), UMT5, VAE21],
         picks=dict(high="wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors", low="wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors", clip="umt5_xxl_fp8_e4m3fn_scaled.safetensors",
                    vae="wan_2.1_vae.safetensors", lora_high="wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors", lora_low="wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors"),
         label="Wan 2.2 14B fast"),
    dict(key="wan21_small", name="Wan 2.1 1.3B  -  smallest, for weak graphics cards (text to video)", info="Light and quick, 480p. Works on about 6 GB of video memory.",
         fam="wan21", modes=(False,), files=[(W21, "split_files/diffusion_models/wan2.1_t2v_1.3B_fp16.safetensors", "diffusion_models", 2.84), UMT5, VAE21],
         picks=dict(unet="wan2.1_t2v_1.3B_fp16.safetensors", clip="umt5_xxl_fp8_e4m3fn_scaled.safetensors", vae="wan_2.1_vae.safetensors"), label="Wan 2.1 1.3B"),
    dict(key="ltx", name="LTX-Video 2B  -  very fast, picture to video and text to video", info="Quick results, 24 frames per second. Works on about 8 GB of video memory.",
         fam="ltxv", modes=(True, False), files=[("Lightricks/LTX-Video", "ltx-video-2b-v0.9.5.safetensors", "checkpoints", 6.34), T5],
         picks=dict(ckpt="ltx-video-2b-v0.9.5.safetensors", clip="t5xxl_fp8_e4m3fn.safetensors"), label="LTX-Video 2B"),
]


def total_gb(kit):
    return sum(f[3] for f in kit["files"])


def models_root():
    import mot_studio_render as M
    d = os.path.join(M.DATA_DIR, "comfy_models")
    for sub in ("checkpoints", "diffusion_models", "text_encoders", "vae", "clip_vision", "loras", "unet", "upscale_models"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    return d


def where(folder, name, roots):
    """The full path of a file when it is already in one of the models folders (so nothing is downloaded twice)."""
    for r in roots:
        sub = {"text_encoders": ("text_encoders", "clip"), "diffusion_models": ("diffusion_models", "unet")}.get(folder, (folder,))
        for s in sub:
            p = os.path.join(r, s, name)
            if os.path.exists(p) and os.path.getsize(p) > 1000000:
                return p
    return ""


def install(kit, roots, dest, progress=None, cancel=None):
    """Downloads what is missing, writes the workflow file(s). Returns the workflow names written."""
    todo = []
    for repo, path, folder, gb in kit["files"]:
        name = path.rsplit("/", 1)[-1]
        if not where(folder, name, roots + [dest]):
            todo.append((repo, path, folder, name, gb))
    total = sum(t[4] for t in todo) or 1.0
    done = 0.0
    for repo, path, folder, name, gb in todo:
        base = done / total
        share = gb / total
        local_ai.download(local_ai.HF % (repo, path), os.path.join(dest, folder, name),
                          (lambda fr, t, b=base, s=share: progress(b + fr * s, t)) if progress else None, cancel, name[:34])
        done += gb
    if progress:
        progress(1.0, "Making the video model...")
    import mot_studio_render as M
    os.makedirs(M.USER_WF_DIR, exist_ok=True)
    out = []
    for i2v in kit["modes"]:
        fn = VW.file_name(kit["label"], i2v)
        with open(os.path.join(M.USER_WF_DIR, fn), "w", encoding="utf-8") as f:
            json.dump(VW.build(kit["fam"], kit["picks"], i2v), f, indent=1)
        out.append(fn)
    return out

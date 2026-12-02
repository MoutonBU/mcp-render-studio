"""One-click model kits: the main model plus every companion file it needs (text encoder, VAE, vision encoder, fast LoRAs),
downloaded to the program's own models folder, with the workflow written automatically. The user picks a name, nothing else."""
import json
import re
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
H3 = "Comfy-Org/MiniMax-H3"
H3_FILES = [(H3, "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "text_encoders", 15.69), (H3, "text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "text_encoders", 27.14),
            (H3, "vae/minimax_h3_video_vae_int8_convrot.safetensors", "vae", 2.81), (H3, "vae/minimax_h3_audio_vae_fp32.safetensors", "vae", 0.61),
            (H3, "loras/minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors", "loras", 1.96), (H3, "loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors", "loras", 1.96)]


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


# ---------------------------------------------------------------- missing files: fetched by themselves when a local video model runs
LOADERS = {"UNETLoader": ("unet_name", "diffusion_models"), "CLIPLoader": ("clip_name", "text_encoders"), "VAELoader": ("vae_name", "vae"), "CLIPVisionLoader": ("clip_name", "clip_vision"),
           "LoraLoaderModelOnly": ("lora_name", "loras"), "CheckpointLoaderSimple": ("ckpt_name", "checkpoints")}


def known_files():
    out = {}
    for k in KITS:
        for f in k["files"]:
            out[f[1].rsplit("/", 1)[-1]] = f
    return out


def needed_files(wf):
    """(folder, file name) of every model file a workflow loads."""
    out = []
    for n in wf.values():
        if isinstance(n, dict) and n.get("class_type") in LOADERS:
            key, folder = LOADERS[n["class_type"]]
            v = (n.get("inputs") or {}).get(key)
            if isinstance(v, str) and v and "{{" not in v:
                out.append((folder, v))
        elif isinstance(n, dict) and n.get("class_type") == "DualCLIPLoader":
            for key in ("clip_name1", "clip_name2"):
                v = (n.get("inputs") or {}).get(key)
                if isinstance(v, str) and v:
                    out.append(("text_encoders", v))
    return out


def model_roots():
    """Every models folder the program knows: the ones you added, the engine's own, and the ComfyUI folder's models."""
    import mot_studio_render as M
    roots = [d for d in M.SETTINGS.get("model_folders", []) if os.path.isdir(d)]
    cf = (M.comfy_target()[1] or "").strip()
    for cand in (os.path.join(cf, "models"), os.path.join(cf, "ComfyUI", "models")):
        if cf and os.path.isdir(cand):
            roots.append(cand)
    own = models_root()
    if own not in roots:
        roots.append(own)
    return roots


def download_folder():
    """Where missing files go: your own models folder when you have one (for example ComfyUI-Shared\\models), else the program's own."""
    import mot_studio_render as M
    own = models_root()
    mine = [d for d in M.SETTINGS.get("model_folders", []) if os.path.isdir(os.path.join(d, "text_encoders")) or os.path.isdir(os.path.join(d, "vae"))]
    mine = [d for d in mine if os.path.normpath(d) != os.path.normpath(own)]
    if mine and not (__import__("engine").installed() and not M.SETTINGS.get("use_own_comfy")):
        return mine[0]
    return own


def ensure_files(wf, progress=None, cancel=None):
    """Downloads the text encoder, VAE, vision encoder and LoRA files a workflow needs that are missing. Returns a list of files it could not find a source for."""
    roots = model_roots()
    dest = download_folder()
    known = _known_all()
    todo, unknown = [], []
    for folder, name in needed_files(wf):
        if where(folder, name, roots):
            continue
        f = known.get(name)
        (todo if f else unknown).append((folder, name, f))
    total = sum(t[2][3] for t in todo) or 1.0
    done = 0.0
    for folder, name, f in todo:
        os.makedirs(os.path.join(dest, folder), exist_ok=True)
        b, s = done / total, f[3] / total
        local_ai.download(local_ai.HF % (f[0], f[1]), os.path.join(dest, folder, name),
                          (lambda fr, t, b=b, s=s: progress("Getting missing model files (%d%%)  %s" % (int((b + fr * s) * 100), t))) if progress else None, cancel, name[:30])
        done += f[3]
    return [n for _f, n, _x in unknown]


# ---------------------------------------------------------------- pick one model file: everything else is worked out
EXTRA_KNOWN = H3_FILES + [CLIPV, T5, UMT5, VAE21, VAE22,
               f22("wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", "loras", 1.23), f22("wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors", "loras", 1.23),
               f22("wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors", "loras", 1.23), f22("wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors", "loras", 1.23)]


def _known_all():
    out = known_files()
    for f in EXTRA_KNOWN:
        out.setdefault(f[1].rsplit("/", 1)[-1], f)
    return out


known_files_all = _known_all


LABELS = {"wan21": "Wan 2.1", "wan22_5b": "Wan 2.2 5B", "wan22_14b": "Wan 2.2 14B", "ltxv": "LTX-Video",
          "minimax_h3": "MiniMax H3 (start frame)", "minimax_h3_ref": "MiniMax H3 (reference to video)"}



def detect(name, force=""):
    """(family key, label, modes) for a model file name, or None when it is not a video model we can set up by itself. force: the kind you chose yourself."""
    n = name.lower().replace("\\", "/").rsplit("/", 1)[-1]
    if force in ("minimax_h3", "minimax_h3_ref"):
        return force, LABELS[force], (True, False)
    if force:
        modes = (False,) if "t2v" in n else (True,) if ("i2v" in n and force in ("wan21", "wan22_14b")) else (True, False)
        if force == "wan22_14b" and modes == (True, False):
            modes = (True,)
        return force, LABELS[force], modes
    if n.endswith(".gguf"):
        return None
    if re.search(r"minimax|hailuo|(^|[_-])h3([_-]|$)", n):
        key = "minimax_h3_ref" if re.search(r"ref", n) else "minimax_h3"
        return key, LABELS[key], (True, False)
    if "ltx" in n:
        return "ltxv", "LTX-Video", (True, False)
    if re.search(r"wan.?2[._]?2", n):
        if re.search(r"5b|ti2v", n):
            return "wan22_5b", "Wan 2.2 5B", (True, False)
        if re.search(r"high|low", n):
            return "wan22_14b", "Wan 2.2 14B", ((False,) if "t2v" in n else (True,))
        return None
    if re.search(r"wan", n) and re.search(r"5b|ti2v", n):
        return "wan22_5b", "Wan 2.2 5B", (True, False)
    if re.search(r"wan", n):
        return "wan21", "Wan 2.1", ((False,) if "t2v" in n else (True,) if "i2v" in n else (True, False))
    return None


def _pick(rows, folders, rx, default):
    """A file of that kind from your folders that matches, else the standard file name (downloaded the first time it runs)."""
    for r in rows:
        if r["folder"] in folders and re.search(rx, r["file"], re.I):
            return r["file"], True
    return default, False


def plan(model_row, rows, force=""):
    """What a model file needs. Returns (family key, label, modes, picks, lines describing each file and where it comes from) or None."""
    d = detect(model_row["file"], force)
    if not d:
        return None
    key, label, modes = d
    te, vae, cv = ("text_encoders", "clip"), ("vae",), ("clip_vision",)
    picks, lines = {}, []

    def add(slot, folders, rx, default, what):
        f, have = _pick(rows, folders, rx, default)
        picks[slot] = f
        lines.append((what, f, have))
    f = model_row["file"]
    if key in ("minimax_h3", "minimax_h3_ref"):
        picks["unet"] = f
        add("clip", te, r"qwen3vl.*minimax|minimax.*qwen3vl|qwen3vl_32b", "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "Text encoder (Qwen3-VL)")
        add("vae", vae, r"minimax_h3_video_vae|h3.*video.*vae", "minimax_h3_video_vae_int8_convrot.safetensors", "Video VAE")
        add("audio_vae", vae, r"minimax_h3_audio_vae|h3.*audio.*vae", "minimax_h3_audio_vae_fp32.safetensors", "Audio VAE (for the sound)")
        if key == "minimax_h3_ref":
            add("lora", ("loras",), r"ref2v.*turbo|turbo.*ref2v", "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors", "Speed LoRA (4 steps)")
        else:
            add("lora", ("loras",), r"fl2v.*turbo.*8step|fl2v.*turbo", "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors", "Speed LoRA (8 steps)")
    elif key == "ltxv":
        picks["ckpt"] = f
        add("clip", te, r"t5xxl", "t5xxl_fp8_e4m3fn.safetensors", "Text encoder")
    elif key == "wan22_14b":
        other = re.sub("high", "low", f, flags=re.I) if re.search("high", f, re.I) else re.sub("low", "high", f, flags=re.I)
        hi, lo = (f, other) if re.search("high", f, re.I) else (other, f)
        picks["high"], picks["low"] = hi, lo
        mine = {r["file"] for r in rows}
        lines.append(("Second model (the other half)", other, other in mine))
        add("clip", te, r"umt5", "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "Text encoder")
        add("vae", vae, r"wan_?2[._]1_vae|wan2\.1", "wan_2.1_vae.safetensors", "VAE")
        t = "t2v" if modes == (False,) else "i2v"
        add("lora_high", ("loras",), t + r".*lightx2v.*high|lightx2v.*" + t + r".*high", "wan2.2_%s_lightx2v_4steps_lora_v1%s_high_noise.safetensors" % (t, ".1" if t == "t2v" else ""), "Speed LoRA (high)")
        add("lora_low", ("loras",), t + r".*lightx2v.*low|lightx2v.*" + t + r".*low", "wan2.2_%s_lightx2v_4steps_lora_v1%s_low_noise.safetensors" % (t, ".1" if t == "t2v" else ""), "Speed LoRA (low)")
    else:
        picks["unet"] = f
        add("clip", te, r"umt5", "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "Text encoder")
        if key == "wan22_5b":
            add("vae", vae, r"wan2\.?2_vae|wan_2\.2", "wan2.2_vae.safetensors", "VAE (Wan 2.2)")
        else:
            add("vae", vae, r"wan_?2[._]1_vae|wan2\.1", "wan_2.1_vae.safetensors", "VAE")
            if True in modes:
                add("clip_vision", cv, r"clip_vision_h|vision", "clip_vision_h.safetensors", "Vision encoder")
    return key, label, modes, picks, lines

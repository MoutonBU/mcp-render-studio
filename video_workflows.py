"""Ready-made local video workflows (ComfyUI API format, core nodes only) for the video models people keep in ComfyUI.
Placeholders: {{prompt}} {{image}} (start picture) {{seed}} {{width}} {{height}} {{frames}} {{fps}}. Files are written as "Video - <name>.json" and show up in the Video Generator."""
import copy
import json
import os
import re

NEG = "blurry, distorted, warped geometry, flicker, jitter, text, watermark, low quality, static"
WAN_NEG = "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走"


def wan21(unet, clip, vae, clip_vision="", i2v=True):
    """Wan 2.1 (one model). With a start picture it also needs the CLIP vision file."""
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip, "type": "wan", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "{{prompt}}", "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": WAN_NEG, "clip": ["2", 0]}},
        "10": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1", 0], "shift": 8.0}},
    }
    if i2v:
        wf["6"] = {"class_type": "LoadImage", "inputs": {"image": "{{image}}"}}
        wf["7"] = {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": clip_vision}}
        wf["8"] = {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["7", 0], "image": ["6", 0], "crop": "none"}}
        wf["9"] = {"class_type": "WanImageToVideo", "inputs": {"positive": ["4", 0], "negative": ["5", 0], "vae": ["3", 0], "width": "{{width}}", "height": "{{height}}",
                                                              "length": "{{frames}}", "batch_size": 1, "start_image": ["6", 0], "clip_vision_output": ["8", 0]}}
        pos, neg, lat = ["9", 0], ["9", 1], ["9", 2]
    else:
        wf["9"] = {"class_type": "EmptyHunyuanLatentVideo", "inputs": {"width": "{{width}}", "height": "{{height}}", "length": "{{frames}}", "batch_size": 1}}
        pos, neg, lat = ["4", 0], ["5", 0], ["9", 0]
    wf["11"] = {"class_type": "KSampler", "inputs": {"model": ["10", 0], "positive": pos, "negative": neg, "latent_image": lat, "seed": "{{seed}}", "steps": 20, "cfg": 6.0,
                                                    "sampler_name": "uni_pc", "scheduler": "simple", "denoise": 1.0}}
    wf["12"] = {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["3", 0]}}
    wf["13"] = {"class_type": "CreateVideo", "inputs": {"images": ["12", 0], "fps": "{{fps}}"}}
    wf["14"] = {"class_type": "SaveVideo", "inputs": {"video": ["13", 0], "filename_prefix": "RenderStudio/wan", "format": "auto", "codec": "auto"}}
    return wf


def wan22_5b(unet, clip, vae, i2v=True):
    """Wan 2.2 TI2V 5B: one model, text or picture to video."""
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip, "type": "wan", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "{{prompt}}", "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": WAN_NEG, "clip": ["2", 0]}},
        "10": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1", 0], "shift": 8.0}},
    }
    lat = {"vae": ["3", 0], "width": "{{width}}", "height": "{{height}}", "length": "{{frames}}", "batch_size": 1}
    if i2v:
        wf["6"] = {"class_type": "LoadImage", "inputs": {"image": "{{image}}"}}
        lat["start_image"] = ["6", 0]
    wf["9"] = {"class_type": "Wan22ImageToVideoLatent", "inputs": lat}
    wf["11"] = {"class_type": "KSampler", "inputs": {"model": ["10", 0], "positive": ["4", 0], "negative": ["5", 0], "latent_image": ["9", 0], "seed": "{{seed}}", "steps": 20, "cfg": 5.0,
                                                    "sampler_name": "uni_pc", "scheduler": "simple", "denoise": 1.0}}
    wf["12"] = {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["3", 0]}}
    wf["13"] = {"class_type": "CreateVideo", "inputs": {"images": ["12", 0], "fps": "{{fps}}"}}
    wf["14"] = {"class_type": "SaveVideo", "inputs": {"video": ["13", 0], "filename_prefix": "RenderStudio/wan22", "format": "auto", "codec": "auto"}}
    return wf


def wan22_14b(high, low, clip, vae, i2v=True, lora_high="", lora_low=""):
    """Wan 2.2 14B: a high-noise and a low-noise model that take turns. With the two fast (lightning) LoRAs it needs only 4 steps instead of 20."""
    fast = bool(lora_high and lora_low)
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": high, "weight_dtype": "default"}},
        "2": {"class_type": "UNETLoader", "inputs": {"unet_name": low, "weight_dtype": "default"}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip, "type": "wan", "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": vae}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": "{{prompt}}", "clip": ["3", 0]}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": WAN_NEG, "clip": ["3", 0]}},
        "7": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1", 0], "shift": 5.0}},
        "8": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["2", 0], "shift": 5.0}},
    }
    if fast:
        wf["20"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": lora_high, "strength_model": 1.0}}
        wf["21"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["2", 0], "lora_name": lora_low, "strength_model": 1.0}}
        wf["7"]["inputs"]["model"] = ["20", 0]
        wf["8"]["inputs"]["model"] = ["21", 0]
    steps, cfg, cut = (4, 1.0, 2) if fast else (20, 3.5, 10)
    if i2v:
        wf["9"] = {"class_type": "LoadImage", "inputs": {"image": "{{image}}"}}
        wf["10"] = {"class_type": "WanImageToVideo", "inputs": {"positive": ["5", 0], "negative": ["6", 0], "vae": ["4", 0], "width": "{{width}}", "height": "{{height}}",
                                                               "length": "{{frames}}", "batch_size": 1, "start_image": ["9", 0]}}
        pos, neg, lat = ["10", 0], ["10", 1], ["10", 2]
    else:
        wf["10"] = {"class_type": "EmptyHunyuanLatentVideo", "inputs": {"width": "{{width}}", "height": "{{height}}", "length": "{{frames}}", "batch_size": 1}}
        pos, neg, lat = ["5", 0], ["6", 0], ["10", 0]
    wf["11"] = {"class_type": "KSamplerAdvanced", "inputs": {"model": ["7", 0], "add_noise": "enable", "noise_seed": "{{seed}}", "steps": steps, "cfg": cfg, "sampler_name": "euler",
                                                            "scheduler": "simple", "positive": pos, "negative": neg, "latent_image": lat, "start_at_step": 0, "end_at_step": cut,
                                                            "return_with_leftover_noise": "enable"}}
    wf["12"] = {"class_type": "KSamplerAdvanced", "inputs": {"model": ["8", 0], "add_noise": "disable", "noise_seed": 0, "steps": steps, "cfg": cfg, "sampler_name": "euler",
                                                            "scheduler": "simple", "positive": pos, "negative": neg, "latent_image": ["11", 0], "start_at_step": cut, "end_at_step": 10000,
                                                            "return_with_leftover_noise": "disable"}}
    wf["13"] = {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["4", 0]}}
    wf["14"] = {"class_type": "CreateVideo", "inputs": {"images": ["13", 0], "fps": "{{fps}}"}}
    wf["15"] = {"class_type": "SaveVideo", "inputs": {"video": ["14", 0], "filename_prefix": "RenderStudio/wan22", "format": "auto", "codec": "auto"}}
    return wf


def ltxv(ckpt, clip, i2v=True):
    """LTX-Video 0.9.x (checkpoint + T5 text encoder)."""
    wf = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip, "type": "ltxv", "device": "default"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "{{prompt}}", "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG, "clip": ["2", 0]}},
    }
    if i2v:
        wf["6"] = {"class_type": "LoadImage", "inputs": {"image": "{{image}}"}}
        wf["9"] = {"class_type": "LTXVImgToVideo", "inputs": {"positive": ["4", 0], "negative": ["5", 0], "vae": ["1", 2], "image": ["6", 0], "width": "{{width}}", "height": "{{height}}",
                                                             "length": "{{frames}}", "batch_size": 1, "strength": 1.0}}
        pos, neg, lat = ["9", 0], ["9", 1], ["9", 2]
        cond_in = (["9", 0], ["9", 1])
    else:
        wf["9"] = {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": "{{width}}", "height": "{{height}}", "length": "{{frames}}", "batch_size": 1}}
        cond_in = (["4", 0], ["5", 0])
        lat = ["9", 0]
    wf["10"] = {"class_type": "LTXVConditioning", "inputs": {"positive": cond_in[0], "negative": cond_in[1], "frame_rate": "{{fps}}"}}
    wf["11"] = {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["10", 0], "negative": ["10", 1], "latent_image": lat, "seed": "{{seed}}", "steps": 30, "cfg": 3.0,
                                                    "sampler_name": "euler", "scheduler": "normal", "denoise": 1.0}}
    wf["12"] = {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["1", 2]}}
    wf["13"] = {"class_type": "CreateVideo", "inputs": {"images": ["12", 0], "fps": "{{fps}}"}}
    wf["14"] = {"class_type": "SaveVideo", "inputs": {"video": ["13", 0], "filename_prefix": "RenderStudio/ltx", "format": "auto", "codec": "auto"}}
    return wf


# what the builder offers: key -> (label, [(slot, folder, label)], function, takes_i2v)
def minimax_h3(unet, clip, vae, audio_vae, i2v=True, lora="", ref=False):
    """MiniMax H3 (and fine-tunes such as Singularity): video WITH sound in one pass. ref=True: the picture is a reference (ref2va),
    otherwise it is the start frame (fl2va). A turbo LoRA brings it to 4 (reference) or 8 (start frame) steps."""
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip, "type": "minimax", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": audio_vae}},
    }
    model = ["1", 0]
    if lora:
        wf["20"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": lora, "strength_model": 1.0}}
        model = ["20", 0]
    steps = (4 if ref else 8) if lora else 20
    if i2v:
        wf["5"] = {"class_type": "LoadImage", "inputs": {"image": "{{image}}"}}
    if ref:
        c = {"clip": ["2", 0], "vae": ["3", 0], "audio_vae": ["4", 0], "prompt": "{{prompt}}", "width": "{{width}}", "height": "{{height}}", "length": "{{frames}}",
             "ref_image_size": "match"}
        if i2v:
            c["ref_images.ref_image_0"] = ["5", 0]
        wf["6"] = {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": c}
    else:
        c = {"clip": ["2", 0], "vae": ["3", 0], "prompt": "{{prompt}}", "width": "{{width}}", "height": "{{height}}", "length": "{{frames}}"}
        if i2v:
            c["first_frame"] = ["5", 0]
        wf["6"] = {"class_type": "MiniMaxH3ImageToVideo", "inputs": c}
    wf["7"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": "{{seed}}"}}
    wf["8"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}}
    wf["9"] = {"class_type": "BasicScheduler", "inputs": {"model": model, "scheduler": "simple", "steps": steps, "denoise": 1.0}}
    wf["10"] = {"class_type": "BasicGuider", "inputs": {"model": model, "conditioning": ["6", 0]}}
    wf["11"] = {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["7", 0], "guider": ["10", 0], "sampler": ["8", 0], "sigmas": ["9", 0], "latent_image": ["6", 1]}}
    wf["12"] = {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["3", 0]}}
    wf["13"] = {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["11", 0], "vae": ["4", 0]}}
    wf["14"] = {"class_type": "CreateVideo", "inputs": {"images": ["12", 0], "audio": ["13", 0], "fps": "{{fps}}"}}
    wf["15"] = {"class_type": "SaveVideo", "inputs": {"video": ["14", 0], "filename_prefix": "RenderStudio/minimax_h3", "format": "auto", "codec": "auto"}}
    return wf


def minimax_h3_ref(unet, clip, vae, audio_vae, i2v=True, lora=""):
    return minimax_h3(unet, clip, vae, audio_vae, i2v, lora, ref=True)


FAMILIES = {
    "wan21": ("Wan 2.1 (one model)", [("unet", "diffusion_models", "Diffusion model"), ("clip", "text_encoders", "Text encoder (umt5)"), ("vae", "vae", "VAE"),
                                      ("clip_vision", "clip_vision", "CLIP vision (needed for picture to video)")], wan21, True),
    "wan22_5b": ("Wan 2.2 5B (one model)", [("unet", "diffusion_models", "Diffusion model"), ("clip", "text_encoders", "Text encoder (umt5)"), ("vae", "vae", "VAE (wan2.2)")], wan22_5b, True),
    "wan22_14b": ("Wan 2.2 14B (high + low noise)", [("high", "diffusion_models", "High-noise model"), ("low", "diffusion_models", "Low-noise model"),
                                                    ("clip", "text_encoders", "Text encoder (umt5)"), ("vae", "vae", "VAE")], wan22_14b, True),
    "minimax_h3": ("MiniMax H3 (start frame)", [("unet", "diffusion_models", "Diffusion model"), ("clip", "text_encoders", "Text encoder (Qwen3-VL)"), ("vae", "vae", "Video VAE"),
                                                ("audio_vae", "vae", "Audio VAE"), ("lora", "loras", "Speed LoRA")], minimax_h3, True),
    "minimax_h3_ref": ("MiniMax H3 (reference to video)", [("unet", "diffusion_models", "Diffusion model"), ("clip", "text_encoders", "Text encoder (Qwen3-VL)"), ("vae", "vae", "Video VAE"),
                                                         ("audio_vae", "vae", "Audio VAE"), ("lora", "loras", "Speed LoRA")], minimax_h3_ref, True),
    "ltxv": ("LTX-Video (checkpoint)", [("ckpt", "checkpoints", "LTX checkpoint"), ("clip", "text_encoders", "Text encoder (t5xxl)")], ltxv, True),
}


def build(key, picks, i2v):
    label, slots, fn, _i2v = FAMILIES[key]
    args = [picks.get(s[0], "") for s in slots]
    if key == "wan21":
        return fn(args[0], args[1], args[2], args[3], i2v)
    if key == "wan22_14b":
        return fn(*args, i2v, picks.get("lora_high", ""), picks.get("lora_low", ""))
    if key in ("minimax_h3", "minimax_h3_ref"):
        return fn(args[0], args[1], args[2], args[3], i2v, picks.get("lora", ""))
    return fn(*args, i2v)


def file_name(label, i2v):
    return "Video - %s %s.json" % (re.sub(r"[\\/:*?\"<>|]", "_", label), "picture to video" if i2v else "text to video")


def is_video_wf(wf):
    return any(isinstance(n, dict) and re.search(r"SaveVideo|SaveAnimated|SaveWEBM|VHS_VideoCombine|CreateVideo", str(n.get("class_type", ""))) for n in wf.values())


def video_settings(wf):
    """Frames per second, the step of the frame count (4n+1 or 8n+1) and the size grid for a local video workflow."""
    s = json.dumps(wf)
    if "MiniMaxH3" in s:
        out = dict(fps=24, step=17, grid=32, offset=5)              # frame count on the 17k+5 grid
    elif "LTXV" in s:
        out = dict(fps=24, step=8, grid=32)
    elif "Wan22ImageToVideoLatent" in s:
        out = dict(fps=24, step=4, grid=32)
    else:
        out = dict(fps=16, step=4, grid=16)
    for n in wf.values():                                   # your own frames per second, saved with your own video model
        if isinstance(n, dict) and (n.get("_meta") or {}).get("rs_fps"):
            out["fps"] = int(n["_meta"]["rs_fps"])
    return out


MODEL_LOADERS = ("UNETLoader", "CheckpointLoaderSimple")


def customize(wf, steps=0, cfg=0.0, fps=0, loras=()):
    """Your own changes on top of a ready-made workflow: steps, guidance (cfg), frames per second and extra LoRAs (name, strength) on the model."""
    wf = json.loads(json.dumps(wf))
    loras = [(n, s) for n, s in loras if n]
    if loras:
        nxt = max(int(k) for k in wf if k.isdigit()) + 1
        for mid in [k for k, n in list(wf.items()) if isinstance(n, dict) and n.get("class_type") in MODEL_LOADERS]:
            prev, chain = [mid, 0], []
            this = str(wf[mid]["inputs"].get("unet_name", "")).lower()
            for name, strength in loras:
                if re.search(r"low", this) and re.search(r"high", name, re.I):          # a HIGH / LOW pair: the low-noise model gets the LOW file
                    name = re.sub(r"HIGH", "LOW", re.sub(r"high", "low", name))
                elif re.search(r"high", this) and re.search(r"(?<![a-z])low(?![a-z])|_LOW|LOW_", name):
                    name = re.sub(r"LOW", "HIGH", re.sub(r"(?<![a-z])low(?![a-z])", "high", name))
                k = str(nxt)
                nxt += 1
                wf[k] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": prev, "lora_name": name, "strength_model": float(strength)}}
                chain.append(k)
                prev = [k, 0]
            for k, n in wf.items():
                if k in chain or not isinstance(n, dict):
                    continue
                for ik, iv in (n.get("inputs") or {}).items():
                    if iv == [mid, 0]:
                        n["inputs"][ik] = prev
    for n in wf.values():
        if isinstance(n, dict) and n.get("class_type") == "BasicScheduler" and steps:
            n["inputs"]["steps"] = int(steps)
    ks = [n for n in wf.values() if isinstance(n, dict) and n.get("class_type") in ("KSampler", "KSamplerAdvanced")]
    for n in ks:
        i = n["inputs"]
        if steps:
            i["steps"] = int(steps)
        if cfg:
            i["cfg"] = float(cfg)
    adv = [n for n in ks if n["class_type"] == "KSamplerAdvanced"]
    if steps and len(adv) == 2:                              # the two halves of Wan 2.2 14B share the steps
        cut = max(1, int(steps) // 2)
        a, b = sorted(adv, key=lambda n: n["inputs"].get("start_at_step", 0))
        a["inputs"]["end_at_step"] = cut
        b["inputs"]["start_at_step"] = cut
    if fps:
        first = next(n for n in wf.values() if isinstance(n, dict))
        first.setdefault("_meta", {})["rs_fps"] = int(fps)
    return wf


def sizes(ratio, res, grid):
    """Width and height for a ratio like 16:9 and a quality like 720p (short side), on the model's grid."""
    short = {"480p": 480, "540p": 540, "720p": 720, "1080p": 1080}.get(res, 480)
    try:
        a, b = [float(x) for x in ratio.split(":")]
    except Exception:
        a, b = 16.0, 9.0
    if a >= b:
        h, w = short, short * a / b
    else:
        w, h = short, short * b / a
    r = lambda v: max(grid, int(round(v / grid)) * grid)       # noqa: E731
    return r(w), r(h)


def frames_for(seconds, fps, step, offset=1):
    n = max(1, int(round((seconds * fps - offset) / float(step))))
    return n * step + offset


SAMPLER_USERS = ("KSampler", "KSamplerAdvanced", "BasicGuider", "CFGGuider", "BasicScheduler")


def speedup(wf):
    """Sparse attention (sol-attn, needs no special training) on the model right before it samples: long video sequences run much faster.
    Comfy Kitchen INT8 attention and fp16 accumulation are switched on for the whole engine when it starts (see ensure_comfy)."""
    wf = json.loads(json.dumps(wf))
    if any(isinstance(n, dict) and n.get("class_type") == "BlockSparseAttention" for n in wf.values()):
        return wf
    nxt = max(int(k) for k in wf if k.isdigit()) + 1
    made = {}
    for k, n in list(wf.items()):
        if not isinstance(n, dict) or n.get("class_type") not in SAMPLER_USERS:
            continue
        src = (n.get("inputs") or {}).get("model")
        if not isinstance(src, list):
            continue
        key = tuple(src)
        if key not in made:
            sid = str(nxt)
            nxt += 1
            wf[sid] = {"class_type": "BlockSparseAttention", "inputs": {"model": list(src), "selection": "sol-attn", "selection.tau": 1.3, "start_percent": 0.2,
                                                                       "end_percent": 1.0, "dense_blocks": "", "min_tokens": 12288, "extra_tokens": 256,
                                                                       "sink_conditioning": "exact_kv_and_rows", "verbose": False}}
            made[key] = [sid, 0]
        n["inputs"]["model"] = made[key]
    return wf


SPEED_LORA = re.compile(r"turbo|lightx2v|lightning|[48]step|distill|causvid|fastwan", re.I)
QUALITIES = ("Fast", "Balanced", "Best")


def quality(wf, level, sparse=True):
    """Low: speed LoRA + its few steps + sparse attention. Medium: speed LoRA with twice the steps, full attention, bigger references.
    High: no speed LoRA, full steps and guidance, full attention, references at full size (best detail, several times slower)."""
    wf = json.loads(json.dumps(wf))
    lvl = {"low": 0, "fast": 0, "medium": 1, "balanced": 1, "high": 2, "best": 2}.get(str(level).split()[0].lower(), 0)
    if "MiniMaxH3" in json.dumps(wf):
        return _quality_h3(wf, lvl, sparse)
    has_speed = any(isinstance(n, dict) and n.get("class_type") == "LoraLoaderModelOnly" and SPEED_LORA.search(str(n["inputs"].get("lora_name", ""))) for n in wf.values())
    if has_speed and lvl < 2:                 # a speed LoRA on the card: its few steps without guidance (Fast 4, Balanced 8)
        st = (4, 8)[lvl]
        for n in wf.values():
            if isinstance(n, dict) and n.get("class_type") == "KSampler":
                n["inputs"]["steps"], n["inputs"]["cfg"] = st, 1.0
        adv = sorted([n for n in wf.values() if isinstance(n, dict) and n.get("class_type") == "KSamplerAdvanced"], key=lambda n: n["inputs"].get("start_at_step", 0))
        if len(adv) == 2:
            for n in adv:
                n["inputs"]["steps"], n["inputs"]["cfg"] = st, 1.0
            adv[0]["inputs"]["end_at_step"] = st // 2
            adv[1]["inputs"]["start_at_step"] = st // 2
        for n in wf.values():
            if isinstance(n, dict) and n.get("class_type") == "MiniMaxH3ReferenceToVideo" and lvl == 1:
                n["inputs"]["ref_image_size"] = "max"
        return speedup(wf) if sparse else wf
    if lvl == 0:
        return speedup(wf) if sparse else wf
    for n in wf.values():
        if isinstance(n, dict) and n.get("class_type") == "MiniMaxH3ReferenceToVideo":
            n["inputs"]["ref_image_size"] = "max"
    if lvl == 1:                                                  # Medium: double the steps (a speed LoRA still gains from a few more), full attention
        for n in wf.values():
            if isinstance(n, dict) and n.get("class_type") in ("BasicScheduler", "KSampler"):
                n["inputs"]["steps"] = int(n["inputs"].get("steps", 20)) * 2 if int(n["inputs"].get("steps", 20)) < 15 else n["inputs"]["steps"]
        adv = sorted([n for n in wf.values() if isinstance(n, dict) and n.get("class_type") == "KSamplerAdvanced"], key=lambda n: n["inputs"].get("start_at_step", 0))
        if len(adv) == 2 and adv[0]["inputs"]["steps"] < 15:
            st = adv[0]["inputs"]["steps"] * 2
            for n in adv:
                n["inputs"]["steps"] = st
            adv[0]["inputs"]["end_at_step"] = st // 2
            adv[1]["inputs"]["start_at_step"] = st // 2
        return wf
    # High: take the speed LoRAs out and give the model its full steps back
    speed = [k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "LoraLoaderModelOnly" and SPEED_LORA.search(str(n["inputs"].get("lora_name", "")))]
    for k in speed:
        src = wf[k]["inputs"]["model"]
        del wf[k]
        for n in wf.values():
            if isinstance(n, dict):
                for ik, iv in (n.get("inputs") or {}).items():
                    if iv == [k, 0]:
                        n["inputs"][ik] = src
    s = json.dumps(wf)
    h3 = "MiniMaxH3" in s
    for n in wf.values():
        if not isinstance(n, dict):
            continue
        i = n.get("inputs") or {}
        if n.get("class_type") == "BasicScheduler":
            i["steps"] = max(int(i.get("steps", 20)), 30 if h3 else 20)
            if "MiniMaxH3ReferenceToVideo" in s:
                i["scheduler"] = "beta"                       # works better than simple for reference-heavy H3 prompts (ComfyUI's H3 template)
        elif n.get("class_type") == "KSampler":
            i["steps"] = max(int(i.get("steps", 20)), 30)
            i["cfg"] = max(float(i.get("cfg", 5.0)), 3.0)
    adv = sorted([n for n in wf.values() if isinstance(n, dict) and n.get("class_type") == "KSamplerAdvanced"], key=lambda n: n["inputs"].get("start_at_step", 0))
    if len(adv) == 2:
        for n in adv:
            n["inputs"]["steps"] = max(int(n["inputs"]["steps"]), 20)
            n["inputs"]["cfg"] = max(float(n["inputs"]["cfg"]), 3.5)
        cut = adv[0]["inputs"]["steps"] // 2
        adv[0]["inputs"]["end_at_step"] = cut
        adv[1]["inputs"]["start_at_step"] = cut
    if not h3:
        wf = easycache(wf)                 # the full steps of Best, about 1.5 to 2 times faster, with hardly any visible difference
    return wf


def local_durations(wf):
    """Clip lengths (seconds) a local model is made for: MiniMax H3 is trained on about 5 to 15 seconds, Wan and LTX on short clips."""
    s = json.dumps(wf)
    if "MiniMaxH3" in s:
        return list(range(3, 16))
    return list(range(1, 11))


def easycache(wf, threshold=0.15):
    """EasyCache: skips steps whose result barely changes (ComfyUI's own, near lossless at a low threshold). Only worth it with many steps."""
    wf = json.loads(json.dumps(wf))
    nxt = max(int(k) for k in wf if k.isdigit()) + 1
    made = {}
    for k, n in list(wf.items()):
        if not isinstance(n, dict) or n.get("class_type") not in ("KSampler", "KSamplerAdvanced", "BasicGuider", "CFGGuider"):
            continue
        src = n["inputs"].get("model")
        if not isinstance(src, list):
            continue
        key = tuple(src)
        if key not in made:
            wf[str(nxt)] = {"class_type": "EasyCache", "inputs": {"model": list(src), "reuse_threshold": threshold, "start_percent": 0.2, "end_percent": 0.95, "verbose": False}}
            made[key] = [str(nxt), 0]
            nxt += 1
        n["inputs"]["model"] = made[key]
    return wf


def local_caps(wf):
    """(pictures, videos, audio files) a local video workflow can take."""
    s = json.dumps(wf)
    if "MiniMaxH3ReferenceToVideo" in s:
        return 9, 3, 3                     # MiniMax H3 reference to video: up to 9 pictures, 3 videos (with their sound) and 3 audio clips
    return (1, 0, 0) if "{{image}}" in s else (0, 0, 0)


def set_references(wf, imgs=(), vids=(), auds=()):
    """Fills the MiniMax H3 reference node with uploaded file names: pictures, videos (frames + their own sound) and audio clips."""
    wf = json.loads(json.dumps(wf))
    rid = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "MiniMaxH3ReferenceToVideo"), None)
    if not rid:
        return wf
    ins = wf[rid]["inputs"]
    for k in [k for k in ins if k.startswith(("ref_images.", "ref_videos.", "ref_video_audios.", "ref_audios."))]:
        del ins[k]
    used = json.dumps({k: n for k, n in wf.items() if k != "5"})
    if "5" in wf and wf["5"].get("class_type") == "LoadImage" and '["5", 0]' not in used:
        del wf["5"]
    nxt = max(int(k) for k in wf if k.isdigit()) + 1
    for i, name in enumerate(list(imgs)[:9]):
        wf[str(nxt)] = {"class_type": "LoadImage", "inputs": {"image": name}}
        ins["ref_images.ref_image_%d" % i] = [str(nxt), 0]
        nxt += 1
    for i, item in enumerate(list(vids)[:3]):
        name, sound = item if isinstance(item, tuple) else (item, True)
        wf[str(nxt)] = {"class_type": "LoadVideo", "inputs": {"file": name}}
        wf[str(nxt + 1)] = {"class_type": "GetVideoComponents", "inputs": {"video": [str(nxt), 0]}}
        ins["ref_videos.ref_video_%d" % i] = [str(nxt + 1), 0]
        if sound:                                  # the video's own sound goes with it (only when it has one)
            ins["ref_video_audios.ref_video_audio_%d" % i] = [str(nxt + 1), 1]
        nxt += 2
    for i, name in enumerate(list(auds)[:3]):
        wf[str(nxt)] = {"class_type": "LoadAudio", "inputs": {"audio": name}}
        ins["ref_audios.ref_audio_%d" % i] = [str(nxt), 0]
        nxt += 1
    return wf


def tag_prompt(text, pics, vids, auds):
    """@names in the prompt become the tags MiniMax H3 understands: <Picture 1>, <Video 1>, <Audio 1> (in the order they are sent)."""
    for tag, nodes in (("Picture", pics), ("Video", vids), ("Audio", auds)):
        for i, n in enumerate(nodes):
            nm = n.title.replace(" ", "_")
            text = re.sub(r"@" + re.escape(nm) + r"\b", "<%s %d>" % (tag, i + 1), text, flags=re.I)
    return text


def _insert_after(wf, src_class, out_index, make):
    """Puts a node after every node of src_class and moves its users over. make(src_ref) -> node dict."""
    nxt = max(int(k) for k in wf if k.isdigit()) + 1
    for k in [k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == src_class]:
        nid = str(nxt)
        nxt += 1
        for n in wf.values():
            if isinstance(n, dict):
                for ik, iv in (n.get("inputs") or {}).items():
                    if iv == [k, out_index]:
                        n["inputs"][ik] = [nid, 0]
        wf[nid] = make([k, out_index])
    return wf


def multigpu(wf, gpus):
    """Two or more graphics cards: the text encoder and the VAEs run on the second card, so the first card keeps all its memory for the
    video model (no swapping, faster, longer clips fit). With guidance above 1 (Best on Wan / LTX) the two halves of each step are
    also shared between the cards (ComfyUI's MultiGPU CFG Split)."""
    if gpus < 2:
        return wf
    wf = json.loads(json.dumps(wf))
    if any(isinstance(n, dict) and n.get("class_type") in ("SelectCLIPDevice", "SelectVAEDevice") for n in wf.values()):
        return wf
    wf = _insert_after(wf, "CLIPLoader", 0, lambda r: {"class_type": "SelectCLIPDevice", "inputs": {"clip": r, "device": "gpu:1"}})
    wf = _insert_after(wf, "VAELoader", 0, lambda r: {"class_type": "SelectVAEDevice", "inputs": {"vae": r, "device": "gpu:1"}})
    cfg = [float(n["inputs"].get("cfg", 1)) for n in wf.values() if isinstance(n, dict) and n.get("class_type") in ("KSampler", "KSamplerAdvanced")]
    if cfg and max(cfg) > 1.0:
        nxt = max(int(k) for k in wf if k.isdigit()) + 1
        made = {}
        for n in list(wf.values()):
            if isinstance(n, dict) and n.get("class_type") in ("KSampler", "KSamplerAdvanced"):
                src = tuple(n["inputs"]["model"])
                if src not in made:
                    wf[str(nxt)] = {"class_type": "MultiGPU_WorkUnits", "inputs": {"model": list(src), "max_gpus": int(gpus)}}
                    made[src] = [str(nxt), 0]
                    nxt += 1
                n["inputs"]["model"] = made[src]
    return wf


H3_UPSCALER = ("LBH-123-AI/Minimax_h3_latent_Upscaler", "minimax_h3_latent_upscaler_3d_conv_v1/minimax_h3_latent_upscaler_3d_conv_v1_fp16.safetensors",
               "latent_upscale_models", 0.69)


H3_UPSCALER_2D = ("LBH-123-AI/Minimax_h3_latent_Upscaler", "minimax_h3_latent_upscaler_2d_conv_v1/minimax_h3_latent_upscaler_2d_conv_v1_fp16.safetensors",
                  "latent_upscale_models", 0.36)
H3_UPSCALER_LMS = ("Alissonerdx/Minimax-H3-ComfyUI", "latent_upscaler/h3_upscaler_lms_v0.1.safetensors", "latent_upscale_models", 0.69)       # sharpness-tuned 3D upscaler (same loader and node as the 3D one)
SOURCE_MATCH_NODE = "MOTSourceMatch"                         # MOT Studio's own node (mot_nodes/mot_source_match.py)
ANCHOR_NODE = "MOTAnchorLowFrequencies"                    # MOT Studio's own node (mot_nodes/mot_anchor.py)
UP2D_NODE = "MOTH3LatentUpscale2D"                         # MOT Studio's own node (folder mot_nodes, copied into the engine when the 2D upscaler is chosen)


def _latent_up(wf, ids, src, hi_w, hi_h, up2d):
    """Adds the node(s) that enlarge latent `src` to hi_w x hi_h pixels; ids = (loader id, node id). The 3D model uses core nodes. The 2D one (newer: 182M parameters, any size
    from 1.1x to 4x, with a sharpness setting) is MOT Studio's own node (mot_nodes/h3_upscale2d.py), checked to give bit-identical results to the reference network on the same weights."""
    up_l, up = ids
    if up2d is True or up2d == 1:
        wf[up] = {"class_type": UP2D_NODE, "inputs": {"latent": src, "model_name": H3_UPSCALER_2D[1].rsplit("/", 1)[-1], "mode": "target dimensions", "width": int(hi_w), "height": int(hi_h),
                                                      "scale": 2.0, "megapixels": 1.0, "sharpness": 5, "align": 32, "chunk_frames": 32, "precision": "fp16", "device": "cuda", "force_unload": True}}
    else:
        wf[up_l] = {"class_type": "LatentUpscaleModelLoader", "inputs": {"model_name": (H3_UPSCALER_LMS if up2d == 2 else H3_UPSCALER)[1].rsplit("/", 1)[-1]}}
        wf[up] = {"class_type": "MiniMaxH3LatentUpscaleWithModel", "inputs": {"model": [up_l, 0], "samples": src, "width": int(hi_w), "height": int(hi_h)}}


def h3_upscale(wf, lo_w, lo_h, hi_w, hi_h, reanchor=False, up2d=False):
    """Fast high resolution for MiniMax H3: make the clip at low resolution (about a quarter of the work), enlarge it inside the model's own
    latent space with a trained H3 latent upscaler (no slow decode / encode round trip), then 3 short refine steps at full size bring the
    detail back. The sound passes through unchanged.
    reanchor=True: the anchored pictures (MiniMaxH3AddGuide) were set at the small size, so the refine pass gets its own copies at the full size
    (the guide node resizes the picture to its latent), and the Fun ControlNet re-reads its control video at the full size by itself."""
    wf = json.loads(json.dumps(wf))
    cond = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") in ("MiniMaxH3ReferenceToVideo", "MiniMaxH3ImageToVideo")), None)
    samp = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "SamplerCustomAdvanced"), None)
    if not cond or not samp:
        return wf
    wf[cond]["inputs"]["width"], wf[cond]["inputs"]["height"] = int(lo_w), int(lo_h)
    s = wf[samp]["inputs"]
    nxt = max(int(k) for k in wf if k.isdigit()) + 1
    up_l, up, sig, smp, ref = (str(nxt + i) for i in range(5))
    _latent_up(wf, (up_l, up), [samp, 0], hi_w, hi_h, up2d)
    wf[sig] = {"class_type": "ManualSigmas", "inputs": {"sigmas": ("0.6316, 0.3158, 0.0000" if reanchor else "0.9035, 0.6316, 0.3158, 0.0000")}}     # an edit starts the refine lower (less re-drawn: people, pool and plants stay as filmed)
    wf[smp] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}}
    guider = s["guider"]
    if reanchor:
        g0 = wf.get(guider[0]) if isinstance(guider, list) else None
        chain = []
        c = g0["inputs"].get("conditioning") if g0 else None
        while isinstance(c, list) and isinstance(wf.get(c[0]), dict) and wf[c[0]].get("class_type") == "MiniMaxH3AddGuide":
            chain.append(c[0])
            c = wf[c[0]]["inputs"]["positive"]
        # The first conditioning encoded "match" references at draft area.
        # Re-read the same LoadImage nodes for the full-size refinement, without
        # changing the seed, latent motion, guide chain or original audio.
        inputs = wf[cond]["inputs"]
        images = sum(k.startswith("ref_images.") for k in inputs)
        refresh = (images and wf[cond]["class_type"]=="MiniMaxH3ReferenceToVideo"
                   and inputs.get("ref_image_size","match")=="match" and c==[cond,0]
                   and hi_w*hi_h>lo_w*lo_h)
        if chain or refresh:
            base_pos = [cond, 0]
            nx = nxt + 5
            if refresh:
                node = str(nx)
                nx += 1
                wf[node] = {"class_type":wf[cond]["class_type"],
                            "inputs":dict(inputs,width=int(hi_w),height=int(hi_h))}
                base_pos = [node,0]
            for gid in reversed(chain):                         # oldest guide first, the way it was chained
                ni = dict(wf[gid]["inputs"])
                ni["positive"], ni["latent"] = base_pos, [up, 0]
                wf[str(nx)] = {"class_type": "MiniMaxH3AddGuide", "inputs": ni}
                base_pos = [str(nx), 0]
                nx += 1
            gi = dict(g0["inputs"])
            gi["conditioning"] = base_pos
            wf[str(nx)] = {"class_type": g0["class_type"], "inputs": gi}
            guider = [str(nx), 0]
    wf[ref] = {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": s["noise"], "guider": guider, "sampler": [smp, 0], "sigmas": [sig, 0], "latent_image": [up, 0]}}
    for k, n in wf.items():
        if isinstance(n, dict) and n.get("class_type") == "VAEDecode" and n["inputs"].get("samples") == [samp, 0]:
            n["inputs"]["samples"] = [ref, 0]                  # only the picture goes through the enlarge and refine; the sound is read from the first stage, where it is full strength
    return wf


def h3_enhance(wf, src, lo_w, lo_h, hi_w, hi_h, up2d=False, sigmas="0.7250, 0.5900, 0.4400, 0.2900, 0.1400, 0.0000", hold=0.0, sampler="er_sde", frac=None, anchor=0.0, crisp=0.0, smatch=0.0, dehalo=0.0, person_tex=0.0, stages=1):
    """Upscale a finished clip in the model's own latent space, as in the Timeline workflow's upscale: the clip (already at lo_w x lo_h) is encoded into the H3 latent, enlarged by the
    trained H3 latent upscaler to hi_w x hi_h (no pixel resize), and a few refine steps at the full size bring the detail back. Only part of the noise is put back (sigmas start at 0.63),
    so the picture and the motion stay as made. The clip's own sound is kept unchanged. Returns a new workflow, or None when `wf` is not a MiniMax H3 reference workflow."""
    wf = json.loads(json.dumps(wf))
    r2v = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "MiniMaxH3ReferenceToVideo"), None)
    samp = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "SamplerCustomAdvanced"), None)
    if not r2v or not samp:
        return None
    s = wf[samp]["inputs"]
    vae = wf[r2v]["inputs"]["vae"]
    wf[r2v]["inputs"]["width"], wf[r2v]["inputs"]["height"] = int(hi_w), int(hi_h)               # the pictures you gave are read at the full size, so faces and fine detail come from them
    n = max(int(k) for k in wf if k.isdigit()) + 1
    lv, gv, enc, sep, cat, up_l, up, sig, smp, ref = (str(n + i) for i in range(10))
    wf[lv] = {"class_type": "LoadVideo", "inputs": {"file": src}}
    wf[gv] = {"class_type": "GetVideoComponents", "inputs": {"video": [lv, 0]}}
    wf[enc] = {"class_type": "VAEEncode", "inputs": {"pixels": [gv, 0], "vae": vae}}
    wf[sep] = {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": [r2v, 1]}}                # only for the shape of the sound latent
    wf[cat] = {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": [enc, 0], "audio_latent": [sep, 1]}}
    prev = [cat, 0]
    stages = max(1, min(4, int(stages or 1)))
    for i in range(1, stages):                                   # stepped upscaling: enlarge a part of the way in the latent space, redraw the detail lightly, then go on
        k = n + 40 + i * 6
        sw = int(round(lo_w * (float(hi_w) / lo_w) ** (i / float(stages)) / 32.0)) * 32
        sh_ = int(round(lo_h * (float(hi_h) / lo_h) ** (i / float(stages)) / 32.0)) * 32
        l_i, u_i, sg_i, sm_i, r_i = str(k), str(k + 1), str(k + 2), str(k + 3), str(k + 4)
        _latent_up(wf, (l_i, u_i), prev, sw, sh_, up2d)
        wf[sg_i] = {"class_type": "ManualSigmas", "inputs": {"sigmas": "0.5900, 0.2900, 0.0000"}}
        wf[sm_i] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": sampler}}
        wf[r_i] = {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": s["noise"], "guider": s["guider"], "sampler": [sm_i, 0], "sigmas": [sg_i, 0], "latent_image": [u_i, 0]}}
        prev = [r_i, 0]
    _latent_up(wf, (up_l, up), prev, hi_w, hi_h, up2d)
    wf[sig] = {"class_type": "ManualSigmas", "inputs": {"sigmas": sigmas}}
    if frac:                                                     # the refine is the tail of the model's OWN noise schedule (whatever turbo, LoRA or shift it has): frac of its steps
        sg0 = s.get("sigmas")
        bs0 = wf.get(sg0[0]) if isinstance(sg0, list) else None
        try:
            if bs0 and bs0.get("class_type") == "BasicScheduler":
                S = int(bs0["inputs"]["steps"])
                k = max(1, int(round(S * float(frac))))
                bi = dict(bs0["inputs"])
                bi["steps"], bi["denoise"] = k, k / (S + 0.5)         # the node makes a schedule of int(steps / denoise) = S steps and keeps its last k + 1 levels
                wf[sig] = {"class_type": "BasicScheduler", "inputs": bi}
        except (KeyError, TypeError, ValueError):
            pass
    wf[smp] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": sampler}}
    guider = s["guider"]
    g0 = wf.get(guider[0]) if isinstance(guider, list) else None
    if smatch and smatch > 0 and g0 and isinstance(g0["inputs"].get("model"), list):        # source matching inside the model's own latent space, at every refine step
        sm_id, gd_id = str(n + 10), str(n + 11)
        wf[sm_id] = {"class_type": SOURCE_MATCH_NODE, "inputs": {"model": g0["inputs"]["model"], "source": [up, 0], "strength": 0.0, "sigma_cells": 3.0, "tone": float(smatch)}}
        gi = dict(g0["inputs"])
        gi["model"] = [sm_id, 0]
        wf[gd_id] = {"class_type": g0["class_type"], "inputs": gi}
        guider = [gd_id, 0]
    wf[ref] = {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": s["noise"], "guider": guider, "sampler": [smp, 0], "sigmas": [sig, 0], "latent_image": [up, 0]}}
    for x in wf.values():
        if isinstance(x, dict) and x.get("class_type") == "VAEDecode" and x["inputs"].get("samples") == [samp, 0]:
            x["inputs"]["samples"] = [ref, 0]
        if isinstance(x, dict) and x.get("class_type") == "CreateVideo":
            x["inputs"]["audio"] = [gv, 1]                                                           # the clip's own sound, untouched
    pm = _hold_people(wf, gv, hi_w, hi_h, float(hold)) if (hold and hold > 0) else None
    tm_ = pm if pm else (_hold_people(wf, gv, hi_w, hi_h, 1.0) if (person_tex and person_tex > 0) else None)          # SAM 3 person mask for the person texture
    if (anchor and anchor > 0) or pm or tm_:                            # large shapes and tones come from the original clip, fine detail from the refine (no wavy blotches on roofs, brick, fences)
        m0 = max(int(k) for k in wf if k.isdigit()) + 1
        ref_i, anc = str(m0), str(m0 + 1)
        wf[ref_i] = {"class_type": "ImageScale", "inputs": {"image": [gv, 0], "upscale_method": "lanczos", "width": int(hi_w), "height": int(hi_h), "crop": "disabled"}}
        for x in list(wf.values()):
            if isinstance(x, dict) and x.get("class_type") == "CreateVideo":
                ai = {"refined": x["inputs"]["images"], "reference": [ref_i, 0], "sigma": float(anchor or hi_w / 60.0), "strength": 1.0 if anchor else 0.0}
                if dehalo and dehalo > 0:
                    ai["dehalo"] = float(dehalo)
                if pm:
                    ai["mask"] = pm
                    ai["mask_scale"] = max(0.0, min(1.0, float(hold)))
                    ai["sigma_in"] = round(hi_w / (250.0 + 350.0 * min(1.0, float(hold))), 2)
                wf[anc] = {"class_type": ANCHOR_NODE, "inputs": ai}
                x["inputs"]["images"] = [anc, 0]
                if person_tex and person_tex > 0 and tm_:
                    ai["tex"] = float(person_tex)
                    ai["tex_mask"] = tm_
                if crisp and crisp > 0:                          # a light sharpening so the matched picture stays crisp (inside the anchor node, a few frames at a time)
                    ai["crisp"] = float(crisp)
                break
    used = json.dumps({k: x for k, x in wf.items() if x.get("class_type") != "VAEDecodeAudio"})
    for k in [k for k, x in wf.items() if x.get("class_type") == "VAEDecodeAudio" and '["%s", 0]' % k not in used]:
        del wf[k]
    return wf


def _hold_people(wf, gv, hi_w, hi_h, hold):
    """Holds the people still. ComfyUI's own SAM 3 finds every person in the ORIGINAL clip and follows them through it. Returns that mask (soft edged, scaled by `hold`); inside it the
    source matching follows the original clip more closely, so people cannot morph or drift, with no pasted-on edge. Everything around them is refined as before."""
    n = max(int(k) for k in wf if k.isdigit()) + 1
    ids = [str(n + i) for i in range(20)]
    sam, txt, sm, trk, tm, tb, tc, im, gr, b1, b2, b3, sol, mul, bs, sh = ids[:16]
    wf[sam] = {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": SAM3_FILE}}
    wf[txt] = {"class_type": "CLIPTextEncode", "inputs": {"text": "person", "clip": [sam, 1]}}
    wf[sm] = {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": [gv, 0], "upscale_method": "area", "megapixels": 0.4, "resolution_steps": 1}}
    wf[trk] = {"class_type": "SAM3_VideoTrack", "inputs": {"images": [sm, 0], "model": [sam, 0], "conditioning": [txt, 0], "detection_threshold": 0.5, "max_objects": 12, "detect_interval": 6}}
    wf[tm] = {"class_type": "SAM3_TrackToMask", "inputs": {"track_data": [trk, 0], "object_indices": ""}}
    # everything on the small copy SAM 3 looked at (ComfyUI's stock image nodes cannot take a long clip at 2K in one piece): grow and soften the mask here, the MOT node enlarges it a few frames at a time
    wf[gr] = {"class_type": "GrowMask", "inputs": {"mask": [tm, 0], "expand": 3, "tapered_corners": True}}              # a little wider than the person, so no edge of the old picture shows
    wf[b1] = {"class_type": "MaskToImage", "inputs": {"mask": [gr, 0]}}
    wf[b2] = {"class_type": "ImageBlur", "inputs": {"image": [b1, 0], "blur_radius": 9, "sigma": 3.0}}                     # soft edge, so the join does not show
    wf[b3] = {"class_type": "ImageToMask", "inputs": {"image": [b2, 0], "channel": "red"}}
    return [b3, 0]                                                # the person mask (small size, 0 outside, 1 inside; the node scales it by the hold amount), used by the source-matching step


def h3_pins(wf, pins):
    """Pins: pictures that must appear at chosen frames of the new video. pins = [(uploaded picture name, frame index)]. Each becomes a MiniMaxH3AddGuide on the
    guider's conditioning, so it also works with the context clips from h3_context. Returns a new workflow (unchanged when there are no pins)."""
    wf = json.loads(json.dumps(wf))
    r2v = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "MiniMaxH3ReferenceToVideo"), None)
    guider = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "BasicGuider"), None)
    if not r2v or not guider or not pins:
        return wf
    vae = wf[r2v]["inputs"]["vae"]
    pos = wf[guider]["inputs"]["conditioning"]
    n = max(int(k) for k in wf if k.isdigit()) + 1
    for name, idx in pins:
        li, ag = str(n), str(n + 1)
        n += 2
        wf[li] = {"class_type": "LoadImage", "inputs": {"image": name}}
        wf[ag] = {"class_type": "MiniMaxH3AddGuide", "inputs": {"positive": pos, "vae": vae, "latent": [r2v, 1], "image": [li, 0], "frame_idx": int(idx)}}
        pos = [ag, 0]
    wf[guider]["inputs"]["conditioning"] = pos
    return wf


def h3_dual(wf, lo_w, lo_h, hi_w, hi_h, up2d=False):
    """Two-stage generation ("dual stage"): the clip is made at a small size with the FULL step curve (composition and motion), the clean result is enlarged inside the model's
    latent space by the H3 latent upscaler, and a short re-noised refine at the full size puts the detail back. The anchored clips and pins are set again at the full size."""
    wf = json.loads(json.dumps(wf))
    cond = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") in ("MiniMaxH3ReferenceToVideo", "MiniMaxH3ImageToVideo")), None)
    samp = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "SamplerCustomAdvanced"), None)
    if not cond or not samp:
        return wf
    s = wf[samp]["inputs"]
    sg = s.get("sigmas")
    sched = wf.get(sg[0]) if isinstance(sg, list) else None
    if not sched or sched.get("class_type") != "BasicScheduler":
        return h3_upscale(wf, lo_w, lo_h, hi_w, hi_h, reanchor=True, up2d=up2d)
    # The first stage runs its whole curve, so the latent is CLEAN when it is enlarged: the trained upscaler only knows clean latents. (Cutting the curve in half and enlarging a
    # half-finished, still noisy latent printed a grid of 16 px cells into the picture, worst with 4-step turbo models.) The short refine at full size puts the detail back.
    return h3_upscale(wf, lo_w, lo_h, hi_w, hi_h, reanchor=True, up2d=up2d)


def h3_profile(wf):
    """How a MiniMax H3 job should be sampled, read from the model and LoRA names:
    'fused'  - a model with the turbo baked in (for example MATLOWAI Fused Turbo): 4 steps, res_multistep, simple
    'fusion' - LightX2V Turbo Fusion LoRA: its own 4 or 8 steps, euler, simple (video shift 12 / audio 3 = H3's own)
    'turbo'  - other turbo LoRAs: 8 steps, euler, beta (steadier than 4)
    ''       - no speed LoRA."""
    unet = " ".join(str(n["inputs"].get("unet_name", "")) for n in wf.values() if isinstance(n, dict) and n.get("class_type") == "UNETLoader").lower()
    loras = [str(n["inputs"].get("lora_name", "")) for n in wf.values() if isinstance(n, dict) and n.get("class_type") == "LoraLoaderModelOnly"]
    if re.search(r"fused.*turbo|turbo.*fus|turbofusion|turbo_fusion", unet):
        return "fused", 4
    for nm in loras:
        if re.search(r"turbo[_-]?fusion", nm, re.I):
            m = re.search(r"(\d+)\s*step", nm, re.I)
            return "fusion", int(m.group(1)) if m else 8
    if any(SPEED_LORA.search(nm) for nm in loras):
        return "turbo", 8
    return "", 0


def _quality_h3(wf, lvl, sparse=True):
    """MiniMax H3: settings follow what the model is (fused turbo model, Turbo Fusion LoRA, other turbo LoRA, or plain). Best: no speed LoRA,
    full steps; a fused turbo model keeps its turbo (it is inside) and gets 25 steps."""
    kind, n = h3_profile(wf)
    speed = [k for k, x in wf.items() if isinstance(x, dict) and x.get("class_type") == "LoraLoaderModelOnly" and SPEED_LORA.search(str(x["inputs"].get("lora_name", "")))]
    if lvl == 2 and kind != "fused":
        for k in speed:
            src = wf[k]["inputs"]["model"]
            del wf[k]
            for x in wf.values():
                if isinstance(x, dict):
                    for ik, iv in (x.get("inputs") or {}).items():
                        if iv == [k, 0]:
                            x["inputs"][ik] = src
        kind = ""
    if kind == "fused":
        steps, sampler, sched = (4, 6, 25)[lvl], "res_multistep", "simple"
    elif kind == "fusion":
        steps, sampler, sched = (n, int(round(n * 1.5)))[lvl], "euler", "simple"
    elif kind == "turbo":
        steps, sampler, sched = (8, 12)[lvl], "euler", "beta"
    else:
        steps, sampler, sched = (20, 24, 30)[lvl], "euler", "beta"
    for x in wf.values():
        if not isinstance(x, dict):
            continue
        if x.get("class_type") == "BasicScheduler":
            x["inputs"]["steps"] = steps
            x["inputs"]["scheduler"] = sched
        elif x.get("class_type") == "KSamplerSelect" and x["inputs"].get("sampler_name") in ("res_multistep", "euler"):
            x["inputs"]["sampler_name"] = sampler
        elif x.get("class_type") == "MiniMaxH3ReferenceToVideo" and lvl >= 1:
            x["inputs"]["ref_image_size"] = "max"
    if lvl < 2 and sparse:
        wf = speedup(wf)                   # sparse attention on Fast and Balanced (you asked for it); Best stays dense
    return wf


def strip_loras(wf):
    """The model without any LoRA inside it (the card adds its own)."""
    wf = json.loads(json.dumps(wf))
    for k in [k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "LoraLoaderModelOnly"]:
        src = wf[k]["inputs"]["model"]
        del wf[k]
        for n in wf.values():
            if isinstance(n, dict):
                for ik, iv in (n.get("inputs") or {}).items():
                    if iv == [k, 0]:
                        n["inputs"][ik] = src
    return wf


def suggested_loras(wf):
    """LoRAs to put on the card when this model is chosen: the ones saved as suggestions, plus any inside an older saved model
    (of a HIGH / LOW pair only the HIGH file, the LOW one follows by itself)."""
    out = []
    for n in wf.values():
        if isinstance(n, dict):
            out += list((n.get("_meta") or {}).get("rs_loras") or [])
    for n in wf.values():
        if isinstance(n, dict) and n.get("class_type") == "LoraLoaderModelOnly":
            out.append(n["inputs"].get("lora_name", ""))
    # MiniMax H3 reference: the older 4-step turbo LoRA is replaced by LightX2V Turbo Fusion (turbo + Pika Flex + Turbo v4 in one LoRA)
    unet = " ".join(str(n["inputs"].get("unet_name", "")) for n in wf.values() if isinstance(n, dict) and n.get("class_type") == "UNETLoader").lower()
    if "MiniMaxH3ReferenceToVideo" in json.dumps(wf):
        fusion = ("minimax_h3_ref2v_turbo_fusion_8step_v1.0_lite_r32_pruned_comfyui.safetensors" if "pruned" in unet
                  else "minimax_h3_ref2v_turbo_fusion_8step_v1.0_lite_r32_comfyui.safetensors")
        out = [fusion if re.search(r"ref2v_turbo_\d+step|ref2va.*acc", nm, re.I) else nm for nm in out]
    seen, res = set(), []
    for nm in out:
        if not nm or nm in seen:
            continue
        if re.search(r"low", nm, re.I) and any(re.sub(r"low", "high", nm, flags=re.I).lower() == o.lower() for o in out):
            continue
        seen.add(nm)
        res.append(nm)
    return res


def without_loras(wf, suggest):
    """Saves a model with no LoRA inside, remembering which LoRAs to suggest on the card."""
    wf = strip_loras(wf)
    first = next(n for n in wf.values() if isinstance(n, dict))
    first.setdefault("_meta", {})["rs_loras"] = [s for s in suggest if s]
    return wf


SAM3_FILE = "sam3.1_multiplex_fp16.safetensors"
H3_FUN_PATCH = "minimax_h3_fun_controlnet_union_pruned_int8_convrot.safetensors"


def h3_mask_edit(wf, src, mask, invert, patch=H3_FUN_PATCH, strength=1.0, subject=None, whole=False, edges=False):
    """MiniMax H3 video editing under a mask (ComfyUI's own Fun ControlNet node): the clip `src` stays as it is wherever the mask video is 0 and is
    made again from the prompt (and any reference picture) wherever it is 1. invert=True flips a mask video (white = keep -> keep). The clip's own sound is kept.
    wf: a MiniMax H3 reference workflow (API format). Returns a new workflow, or None when it is not one."""
    wf = json.loads(json.dumps(wf))
    r2v = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "MiniMaxH3ReferenceToVideo"), None)
    guider = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "BasicGuider"), None)
    if not r2v or not guider:
        return None
    vae = wf[r2v]["inputs"]["vae"]
    model = wf[guider]["inputs"]["model"]
    n = max(int(k) for k in wf if k.isdigit()) + 1
    ids = [str(n + i) for i in range(8)]
    pl, lv, gv, lm, gm, im, iv, ctl = ids
    wf[pl] = {"class_type": "ModelPatchLoader", "inputs": {"name": patch}}
    wf[lv] = {"class_type": "LoadVideo", "inputs": {"file": src}}
    wf[gv] = {"class_type": "GetVideoComponents", "inputs": {"video": [lv, 0]}}
    if whole:                                                # whole frame: no mask. The clip's edges steer a full redraw, so the motion and layout stay and the look, weather and light change
        wf[lm] = {"class_type": "Canny", "inputs": {"image": [gv, 0], "low_threshold": 0.15, "high_threshold": 0.45}}
        wf[ctl] = {"class_type": "MiniMaxH3FunControlNetApply", "inputs": {"model": model, "model_patch": [pl, 0], "vae": vae, "strength": float(strength), "start_percent": 0.0,
                                                                      "end_percent": 1.0, "control_video": [lm, 0]}}
        m = None
    elif subject:                                              # SAM 3 (built into ComfyUI) finds the named subject and tracks it through the clip: white = the subject
        sam, txt, trk = (str(n + 20 + i) for i in range(3))
        wf[sam] = {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": SAM3_FILE}}
        wf[txt] = {"class_type": "CLIPTextEncode", "inputs": {"text": subject, "clip": [sam, 1]}}
        sm, tm, tb, tc = (str(n + 24 + i) for i in range(4))
        wf[sm] = {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": [gv, 0], "upscale_method": "area", "megapixels": 0.4, "resolution_steps": 1}}      # SAM 3 looks at a small picture anyway: track on a small copy
        wf[trk] = {"class_type": "SAM3_VideoTrack", "inputs": {"images": [sm, 0], "model": [sam, 0], "conditioning": [txt, 0], "detection_threshold": 0.5, "max_objects": 12, "detect_interval": 6}}
        wf[tm] = {"class_type": "SAM3_TrackToMask", "inputs": {"track_data": [trk, 0], "object_indices": ""}}
        wf[tb] = {"class_type": "MaskToImage", "inputs": {"mask": [tm, 0]}}
        wf[tc] = {"class_type": "ImageScale", "inputs": {"image": [tb, 0], "upscale_method": "bilinear", "width": "{{width}}", "height": "{{height}}", "crop": "disabled"}}
        wf[im] = {"class_type": "ImageToMask", "inputs": {"image": [tc, 0], "channel": "red"}}
    else:
        wf[lm] = {"class_type": "LoadVideo", "inputs": {"file": mask}}
        wf[gm] = {"class_type": "GetVideoComponents", "inputs": {"video": [lm, 0]}}
        wf[im] = {"class_type": "ImageToMask", "inputs": {"image": [gm, 0], "channel": "red"}}
    if not whole:
        m = [im, 0]
        if invert:
            wf[iv] = {"class_type": "InvertMask", "inputs": {"mask": m}}
            m = [iv, 0]
        wf[ctl] = {"class_type": "MiniMaxH3FunControlNetApply", "inputs": {"model": model, "model_patch": [pl, 0], "vae": vae, "strength": float(strength), "start_percent": 0.0,
                                                                      "end_percent": 1.0, "mask": m, "source_video": [gv, 0]}}
        if edges:                                              # also hold every line of the clip (walls, wings, roofs, plants) so nothing is moved or invented
            ed = str(n + 50)
            wf[ed] = {"class_type": "Canny", "inputs": {"image": [gv, 0], "low_threshold": 0.15, "high_threshold": 0.45}}
            wf[ctl]["inputs"]["control_video"] = [ed, 0]
    for k, x in wf.items():
        if isinstance(x, dict) and x.get("class_type") in ("BasicGuider", "BasicScheduler") and x["inputs"].get("model") == model:
            x["inputs"]["model"] = [ctl, 0]
    for k, x in list(wf.items()):
        if isinstance(x, dict) and x.get("class_type") == "CreateVideo":
            x["inputs"]["audio"] = [gv, 1]                    # keep the clip's own sound
            if not whole:                                     # the model only steers the redraw; the kept area is pasted back from the original, pixel for pixel
                kp, gr, cp, b1, b2, b3 = (str(n + 40 + i) for i in range(6))
                keep = [im, 0]
                if not invert:
                    wf[kp] = {"class_type": "InvertMask", "inputs": {"mask": keep}}
                    keep = [kp, 0]
                wf[gr] = {"class_type": "GrowMask", "inputs": {"mask": keep, "expand": -4, "tapered_corners": True}}      # a hair smaller, so the old sky at the edge is not pasted in as a bright halo
                wf[b1] = {"class_type": "MaskToImage", "inputs": {"mask": [gr, 0]}}
                wf[b2] = {"class_type": "ImageBlur", "inputs": {"image": [b1, 0], "blur_radius": 4, "sigma": 2.0}}      # soft edge, so the join does not show
                wf[b3] = {"class_type": "ImageToMask", "inputs": {"image": [b2, 0], "channel": "red"}}
                wf[cp] = {"class_type": "ImageCompositeMasked", "inputs": {"destination": x["inputs"]["images"], "source": [gv, 0], "x": 0, "y": 0, "resize_source": False, "mask": [b3, 0]}}
                x["inputs"]["images"] = [cp, 0]
    used = json.dumps({k: x for k, x in wf.items() if x.get("class_type") != "VAEDecodeAudio"})
    for k in [k for k, x in wf.items() if x.get("class_type") == "VAEDecodeAudio" and '["%s", 0]' % k not in used]:
        del wf[k]
    return wf


def h3_vid2vid(wf, src, denoise=0.6):
    """MiniMax H3 restyle: the sampler starts from YOUR clip (encoded into the model's latent, with only `denoise` of it redrawn) instead of from blank noise,
    so the layout, the plants, the colours and the motion carry over, and the prompt (snow, rain, night...) is painted into them. The clip's sound is kept.
    Returns a new workflow, or None when `wf` is not a MiniMax H3 reference workflow."""
    wf = json.loads(json.dumps(wf))
    r2v = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "MiniMaxH3ReferenceToVideo"), None)
    samp = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "SamplerCustomAdvanced"), None)
    if not r2v or not samp:
        return None
    vae = wf[r2v]["inputs"]["vae"]
    n = max(int(k) for k in wf if k.isdigit()) + 1
    lv, gv, enc, sep, cat = (str(n + i) for i in range(5))
    wf[lv] = {"class_type": "LoadVideo", "inputs": {"file": src}}
    wf[gv] = {"class_type": "GetVideoComponents", "inputs": {"video": [lv, 0]}}
    wf[enc] = {"class_type": "VAEEncode", "inputs": {"pixels": [gv, 0], "vae": vae}}
    wf[sep] = {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": [r2v, 1]}}                # the model's own (empty) sound latent
    wf[cat] = {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": [enc, 0], "audio_latent": [sep, 1]}}
    wf[samp]["inputs"]["latent_image"] = [cat, 0]
    for x in wf.values():
        if isinstance(x, dict) and x.get("class_type") == "BasicScheduler":
            x["inputs"]["denoise"] = float(denoise)
        if isinstance(x, dict) and x.get("class_type") == "CreateVideo":
            x["inputs"]["audio"] = [gv, 1]
    used = json.dumps({k: x for k, x in wf.items() if x.get("class_type") != "VAEDecodeAudio"})
    for k in [k for k, x in wf.items() if x.get("class_type") == "VAEDecodeAudio" and '["%s", 0]' % k not in used]:
        del wf[k]
    return wf


def h3_context(wf, head=None, tail=None, ctx=22):
    """Continues or bridges clips with MiniMax H3's own clip anchors: `head` (a clip of exactly `ctx` frames, the end of the clip before) is anchored at the start of the new
    video, `tail` (the start of the clip after, also `ctx` frames) at its end. The new video begins and ends inside frames that already exist, so the join is made by dissolving
    over those shared frames. Returns a new workflow, or None when `wf` is not a MiniMax H3 reference workflow."""
    wf = json.loads(json.dumps(wf))
    r2v = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "MiniMaxH3ReferenceToVideo"), None)
    guider = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "BasicGuider"), None)
    if not r2v or not guider or not (head or tail):
        return None
    vae = wf[r2v]["inputs"]["vae"]
    n = max(int(k) for k in wf if k.isdigit()) + 1
    pos = [r2v, 0]
    for name, idx in ((head, 0), (tail, -int(ctx))):
        if not name:
            continue
        lv, gv, ag = str(n), str(n + 1), str(n + 2)
        n += 3
        wf[lv] = {"class_type": "LoadVideo", "inputs": {"file": name}}
        wf[gv] = {"class_type": "GetVideoComponents", "inputs": {"video": [lv, 0]}}
        wf[ag] = {"class_type": "MiniMaxH3AddGuide", "inputs": {"positive": pos, "vae": vae, "latent": [r2v, 1], "image": [gv, 0], "frame_idx": int(idx)}}
        pos = [ag, 0]
    wf[guider]["inputs"]["conditioning"] = pos
    return wf


def h3_firstframe(wf, image_name, frame_idx=0):
    """Anchors a finished picture (the approved season frame) as the first frame of a MiniMax H3 video: the clip then grows from that picture, with the look it shows.
    Returns a new workflow, or None when `wf` is not a MiniMax H3 reference workflow."""
    wf = json.loads(json.dumps(wf))
    r2v = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "MiniMaxH3ReferenceToVideo"), None)
    guider = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "BasicGuider"), None)
    if not r2v or not guider:
        return None
    n = max(int(k) for k in wf if k.isdigit()) + 1
    li, ag = str(n), str(n + 1)
    wf[li] = {"class_type": "LoadImage", "inputs": {"image": image_name}}
    wf[ag] = {"class_type": "MiniMaxH3AddGuide", "inputs": {"positive": [r2v, 0], "vae": wf[r2v]["inputs"]["vae"], "latent": [r2v, 1], "image": [li, 0], "frame_idx": int(frame_idx)}}
    wf[guider]["inputs"]["conditioning"] = [ag, 0]
    return wf


LTX_ALPHA_FILES = dict(lora="ltx-2.5-22b-ic-lora-alpha-gen-0.9.safetensors", unet="ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors",
                       vae="ltx-2.5-video-vae-bf16.safetensors", avae="ltx-2.5-audio-vae-bf16.safetensors",
                       clip="gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors")


def ltx_alpha_wf(clip_name, wd, ht, n, seed, fps=24):
    """LTX-2.5 Alpha Gen (IC-LoRA) with ComfyUI's own LTX nodes: the clip goes in as the reference video, an empty prompt, and the matte (white = the subject) comes out.
    wd x ht is the size of the reference; the matte is made at twice that, the size the LoRA card asks for. n must be 8k+1 frames."""
    f = LTX_ALPHA_FILES
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": f["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": f["lora"], "strength_model": 1.0}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": f["clip"], "type": "ltxv", "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": f["vae"]}},
        "5": {"class_type": "VAELoader", "inputs": {"vae_name": f["avae"]}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["3", 0]}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["3", 0]}},
        "8": {"class_type": "LTXVConditioning", "inputs": {"positive": ["6", 0], "negative": ["7", 0], "frame_rate": float(fps)}},
        "9": {"class_type": "LoadVideo", "inputs": {"file": clip_name}},
        "10": {"class_type": "GetVideoComponents", "inputs": {"video": ["9", 0]}},
        "11": {"class_type": "GetICLoRAParameters", "inputs": {"iclora_model": ["2", 0]}},
        "12": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": wd * 2, "height": ht * 2, "length": n, "batch_size": 1}},
        "13": {"class_type": "LTXVAddGuide", "inputs": {"positive": ["8", 0], "negative": ["8", 1], "vae": ["4", 0], "latent": ["12", 0], "image": ["10", 0],
                                                        "frame_idx": 0, "strength": 1.0, "iclora_parameters": ["11", 0]}},
        "14": {"class_type": "LTXVEmptyLatentAudio", "inputs": {"audio_vae": ["5", 0], "frames_number": n, "frame_rate": int(fps), "batch_size": 1}},
        "15": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["13", 2], "audio_latent": ["14", 0]}},
        "16": {"class_type": "KSampler", "inputs": {"model": ["2", 0], "positive": ["13", 0], "negative": ["13", 1], "latent_image": ["15", 0], "seed": seed, "steps": 8, "cfg": 1.0,
                                                    "sampler_name": "euler_ancestral", "scheduler": "linear_quadratic", "denoise": 1.0}},
        "17": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["16", 0]}},
        "18": {"class_type": "LTXVCropGuides", "inputs": {"positive": ["13", 0], "negative": ["13", 1], "latent": ["17", 0]}},
        "19": {"class_type": "VAEDecodeTiled", "inputs": {"samples": ["18", 2], "vae": ["4", 0], "tile_size": 512, "overlap": 64, "temporal_size": 64, "temporal_overlap": 16}},
        "20": {"class_type": "CreateVideo", "inputs": {"images": ["19", 0], "fps": float(fps)}},
        "21": {"class_type": "SaveVideo", "inputs": {"video": ["20", 0], "filename_prefix": "RenderStudio/alpha", "format": "auto", "codec": "auto"}},
    }
    return wf


ESRGAN_FILE = "RealESRGAN_x4plus.safetensors"


def model_upscale_wf(clip_name, wd, ht, fps=24):
    """A short clip enlarged frame by frame with an ESRGAN-type picture model (4x), then scaled to exactly wd x ht. Sharper than a plain resize; no motion model, so the piece length is only about memory."""
    return {
        "1": {"class_type": "LoadVideo", "inputs": {"file": clip_name}},
        "2": {"class_type": "GetVideoComponents", "inputs": {"video": ["1", 0]}},
        "3": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": ESRGAN_FILE}},
        "4": {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["3", 0], "image": ["2", 0]}},
        "5": {"class_type": "ImageScale", "inputs": {"image": ["4", 0], "upscale_method": "lanczos", "width": int(wd), "height": int(ht), "crop": "disabled"}},
        "6": {"class_type": "CreateVideo", "inputs": {"images": ["5", 0], "fps": float(fps)}},
        "7": {"class_type": "SaveVideo", "inputs": {"video": ["6", 0], "filename_prefix": "RenderStudio/esrgan", "format": "auto", "codec": "auto"}},
    }


INTERP_FILES = {"rife": "rife_v4.26_heavy.safetensors", "film": "film_net_fp16.safetensors"}


def interp_wf(clip_name, kind, mult, fps=24):
    """A short clip with in-between frames made by ComfyUI's own frame interpolation (RIFE or FILM): mult x the frames at mult x the frame rate."""
    return {
        "1": {"class_type": "LoadVideo", "inputs": {"file": clip_name}},
        "2": {"class_type": "GetVideoComponents", "inputs": {"video": ["1", 0]}},
        "3": {"class_type": "FrameInterpolationModelLoader", "inputs": {"model_name": INTERP_FILES.get(kind, INTERP_FILES["rife"])}},
        "4": {"class_type": "FrameInterpolate", "inputs": {"interp_model": ["3", 0], "images": ["2", 0], "multiplier": int(mult)}},
        "5": {"class_type": "CreateVideo", "inputs": {"images": ["4", 0], "fps": float(fps) * int(mult)}},
        "6": {"class_type": "SaveVideo", "inputs": {"video": ["5", 0], "filename_prefix": "RenderStudio/interp", "format": "auto", "codec": "auto"}},
    }


SOL_VAE = "minimax_h3_sol_vae_int8_convrot.safetensors"


def sol_path():
    """Full path of the Sol-H3-VAE file when it is on this computer ('' when not)."""
    import model_kits
    import mot_studio_render as M
    roots = [model_kits.models_root()] + [r for r in (M.SETTINGS.get("model_folders") or []) if isinstance(r, str)]
    for r in roots:
        for base in (r, os.path.join(r, "models")):
            f = os.path.join(base, "vae", SOL_VAE)
            if os.path.isfile(f):
                return f
    return ""


ANYFLOW_R2V = "anyflow2_h3_ref2va_33b_4step_bf16.safetensors"


def anyflow(wf):
    """AnyFlow 2 four-step mode in ComfyUI (Models page tick-box "tela_anyflow", which also drives the Tela engine). Only for MiniMax H3 reference (ref2va) jobs and only when the LoRA file is in the app's loras folder:
    other speed LoRAs come off, the AnyFlow LoRA goes on at 1.0, and the first pass runs 4 steps with euler / simple (guidance stays 1.0)."""
    import mot_studio_render as M
    if not M.SETTINGS.get("tela_anyflow"):
        return wf
    if not any(isinstance(n, dict) and n.get("class_type") == "MiniMaxH3ReferenceToVideo" for n in wf.values()):
        return wf
    try:
        import model_kits
        if not os.path.isfile(os.path.join(model_kits.models_root(), "loras", ANYFLOW_R2V)):
            return wf
    except Exception:
        return wf
    wf = strip_loras(wf)
    unet = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "UNETLoader"), None)
    if not unet:
        return wf
    nid = "anyflow_lora"
    wf[nid] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": [unet, 0], "lora_name": ANYFLOW_R2V, "strength_model": 1.0}}
    for k, n in wf.items():
        if k == nid or not isinstance(n, dict):
            continue
        for ik, iv in (n.get("inputs") or {}).items():
            if iv == [unet, 0]:
                n["inputs"][ik] = [nid, 0]
        if n.get("class_type") == "BasicScheduler" and float(n["inputs"].get("denoise", 1.0)) >= 1.0:
            n["inputs"]["steps"], n["inputs"]["scheduler"] = 4, "simple"
        elif n.get("class_type") == "KSamplerSelect":
            n["inputs"]["sampler_name"] = "euler"
    wf[nid]["inputs"]["model"] = [unet, 0]
    return wf


def sol_decode(wf):
    """Only when ticked on the Models page and the file is here: the video is decoded with Sol-H3-VAE (about 3 to 8 times faster than the normal decoder). The picture encoder stays as it is."""
    import mot_studio_render as M
    if not M.SETTINGS.get("sol_vae") or not sol_path():
        return wf
    nid = "sol_vae_loader"
    done = False
    for k, n in list(wf.items()):
        if isinstance(n, dict) and n.get("class_type") == "VAEDecode":
            v = n["inputs"].get("vae")
            src = wf.get(v[0]) if isinstance(v, list) and v else None
            if src and src.get("class_type") == "VAELoader" and "video_vae" in str(src["inputs"].get("vae_name", "")).lower():
                wf[nid] = {"class_type": "VAELoader", "inputs": {"vae_name": SOL_VAE}}
                n["inputs"]["vae"] = [nid, 0]
                done = True
    return wf


def get_sol(progress=None, cancel=None):
    """Downloads the Sol-H3-VAE (INT8, about 2 GB) into the app's models folder. Returns '' or an error text."""
    import local_ai
    import model_kits
    try:
        model_kits.apply_token()
    except Exception:
        pass
    dst = os.path.join(model_kits.models_root(), "vae", SOL_VAE)
    try:
        local_ai.download(local_ai.HF % ("Comfy-Org/MiniMax-H3", "vae/" + SOL_VAE), dst, progress, cancel, SOL_VAE[:34])
    except Exception as ex:
        return "Download stopped: %s" % str(ex)[:140]
    return "" if os.path.isfile(dst) else "The file is still missing."

"""Fix faces: the face of a finished take is tracked, cut out, redrawn by MiniMax H3 (reference to video + the FaceSwap LoRA, so it is the person from your reference
picture, with the clip's own expression and head movement) and pasted back with a soft edge. Everything else in the clip stays exactly as it was.
Runs on your own computer through the local engine: no credits. Built from core ComfyUI nodes plus our own crop / paste-back nodes (mot_nodes/mot_face.py)."""
import math

TRIGGER = "Faceswap"
MAX_FRAMES = 121                                    # one pass; a longer take is done in pieces


def frames_for(n):
    """H3 works in groups of 8 frames plus one: the largest 8k+1 that fits n frames (at least 9), never more than MAX_FRAMES."""
    n = max(9, min(int(n), MAX_FRAMES))
    return 8 * ((n - 1) // 8) + 1


def prompt_for(extra=""):
    base = ("%s. Replace the face of the person with the face and identity of the reference picture. Keep the exact head movement, expression, lip movement, "
            "lighting, skin tone and camera of the video. Natural skin, sharp eyes and teeth, no change to hair, clothes or background." % TRIGGER)
    return (base + " " + extra.strip()).strip()


def workflow(unet, clip, vae, audio_vae, speed_lora, swap_lora="SS_FaceSwap_MiniMax_H3_REF2VA.safetensors", sam3="sam3.1_multiplex_fp16.safetensors",
             steps=8, zoom=1.6, size=640, feather=40, color_match=0.6, grow=12):
    """The API workflow. Placeholders filled by the caller: {{video}} (file in the engine's input folder), {{face}} (the reference face picture),
    {{prompt}}, {{seed}}, {{frames}} (see frames_for). Output: the whole clip with the new face, with the original sound."""
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip, "type": "minimax", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": audio_vae}},
        "5": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": speed_lora, "strength_model": 1.0}},
        "6": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["5", 0], "lora_name": swap_lora, "strength_model": 1.0}},
        # the clip
        "10": {"class_type": "LoadVideo", "inputs": {"file": "{{video}}"}},
        "11": {"class_type": "GetVideoComponents", "inputs": {"video": ["10", 0]}},
        "12": {"class_type": "ImageFromBatch", "inputs": {"image": ["11", 0], "batch_index": 0, "length": "{{frames}}"}},
        # find and follow the face
        "13": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": sam3}},
        "14": {"class_type": "CLIPTextEncode", "inputs": {"text": "face", "clip": ["13", 1]}},
        "15": {"class_type": "SAM3_VideoTrack", "inputs": {"images": ["12", 0], "model": ["13", 0], "conditioning": ["14", 0], "detection_threshold": 0.5,
                                                         "max_objects": 1, "detect_interval": 1}},
        "16": {"class_type": "SAM3_TrackToMask", "inputs": {"track_data": ["15", 0], "object_indices": "0"}},
        "17": {"class_type": "GrowMask", "inputs": {"mask": ["16", 0], "expand": int(grow), "tapered_corners": False}},
        "18": {"class_type": "MOTFaceCrop", "inputs": {"images": ["12", 0], "masks": ["17", 0], "zoom": float(zoom), "smooth_frames": 8, "multiple": 32, "size": int(size)}},
        "19": {"class_type": "GetImageSize", "inputs": {"image": ["18", 0]}},
        # the model redraws the cropped face
        "20": {"class_type": "LoadImage", "inputs": {"image": "{{face}}"}},
        "21": {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": {
            "clip": ["2", 0], "vae": ["3", 0], "audio_vae": ["4", 0], "prompt": "{{prompt}}", "width": ["19", 0], "height": ["19", 1], "length": ["19", 2],
            "ref_image_size": "match", "ref_images.ref_image_0": ["20", 0], "ref_videos.ref_video_0": ["18", 0]}},
        "22": {"class_type": "VAEEncode", "inputs": {"pixels": ["18", 0], "vae": ["3", 0]}},
        "23": {"class_type": "MOTMaskToVideoLatent", "inputs": {"masks": ["18", 1], "spatial": 32, "temporal": 8, "grow_cells": 1}},
        "24": {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["22", 0], "mask": ["23", 0]}},
        "25": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["21", 1]}},
        "26": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["24", 0], "audio_latent": ["25", 1]}},
        "27": {"class_type": "RandomNoise", "inputs": {"noise_seed": "{{seed}}"}},
        "28": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "29": {"class_type": "BasicScheduler", "inputs": {"model": ["6", 0], "scheduler": "simple", "steps": int(steps), "denoise": 1.0}},
        "30": {"class_type": "BasicGuider", "inputs": {"model": ["6", 0], "conditioning": ["21", 0]}},
        "31": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["27", 0], "guider": ["30", 0], "sampler": ["28", 0], "sigmas": ["29", 0], "latent_image": ["26", 0]}},
        "32": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["31", 0]}},
        "33": {"class_type": "VAEDecode", "inputs": {"samples": ["32", 0], "vae": ["3", 0]}},
        # back into the original frames
        "34": {"class_type": "MOTFaceUncrop", "inputs": {"cropped_images": ["33", 0], "original_images": ["12", 0], "boxes": ["18", 2], "feather": int(feather),
                                                        "color_match": float(color_match), "cropped_masks": ["18", 1]}},
        "35": {"class_type": "CreateVideo", "inputs": {"images": ["34", 0], "audio": ["11", 1], "fps": ["11", 2]}},
        "36": {"class_type": "SaveVideo", "inputs": {"video": ["35", 0], "filename_prefix": "RenderStudio/face_fix", "format": "auto", "codec": "auto"}},
    }
    return wf


def fill(wf, video, face, prompt, seed, frames):
    """Puts the real values into the placeholders (strings that are exactly {{name}} become the value, with its own type)."""
    vals = {"video": video, "face": face, "prompt": prompt, "seed": int(seed), "frames": int(frames)}
    out = {}
    for k, n in wf.items():
        ins = {}
        for name, v in n["inputs"].items():
            if isinstance(v, str) and v.startswith("{{") and v.endswith("}}"):
                v = vals[v[2:-2]]
            ins[name] = v
        out[k] = {"class_type": n["class_type"], "inputs": ins}
    return out


def needed():
    """What must be present on the computer: [(kind, file name)] checked against the models folders by the caller."""
    return [("loras", "SS_FaceSwap_MiniMax_H3_REF2VA.safetensors"), ("checkpoints", "sam3.1_multiplex_fp16.safetensors"),
            ("vae", "minimax_h3_sol_vae_int8_convrot.safetensors"), ("vae", "minimax_h3_audio_vae_fp32.safetensors")]


def _files(root, subs):
    import os
    out = []
    for s in subs:
        d = os.path.join(root, s)
        if os.path.isdir(d):
            out += [f for f in os.listdir(d) if f.lower().endswith((".safetensors", ".gguf", ".pt", ".pth"))]
    return out


def pick_models(roots):
    """Chooses the files to use from the models folders (a list of folders). Returns (picks, missing): picks has unet, clip, vae, audio_vae, speed_lora, swap_lora, sam3, steps."""
    allf = {"unet": [], "clip": [], "vae": [], "lora": [], "ckpt": []}
    for r in roots:
        allf["unet"] += _files(r, ("diffusion_models", "unet"))
        allf["clip"] += _files(r, ("text_encoders", "clip"))
        allf["vae"] += _files(r, ("vae",))
        allf["lora"] += _files(r, ("loras",))
        allf["ckpt"] += _files(r, ("checkpoints",))

    def first(names, *wants):
        for w in wants:
            for n in sorted(names):
                if all(x in n.lower() for x in w):
                    return n
        return ""
    picks = dict(
        unet=first(allf["unet"], ("h3", "ref2va", "int8"), ("h3", "ref2va"), ("h3", "fused", "refdelta")),
        clip=first(allf["clip"], ("qwen3vl", "h3"), ("qwen3vl", "32b"), ("qwen3vl", "int8"), ("qwen3vl",)),
        vae=first(allf["vae"], ("h3", "vae", "int8"), ("h3", "video_vae")),
        audio_vae=first(allf["vae"], ("h3", "audio_vae")),
        speed_lora=first(allf["lora"], ("ref2va", "acc", "8step"), ("ref2va", "turbo", "8step"), ("ref2v", "turbo", "8step"), ("ref2v", "turbo", "4step"), ("ref2va", "4step")),
        swap_lora=first(allf["lora"], ("faceswap", "h3")),
        sam3=first(allf["ckpt"], ("sam3",)),
    )
    picks["steps"] = 8 if "8step" in picks["speed_lora"].lower() else 4
    names = dict(unet="the MiniMax H3 reference model", clip="the Qwen3-VL text encoder", vae="the H3 video VAE", audio_vae="the H3 audio VAE",
                 speed_lora="an H3 reference speed LoRA", swap_lora="the FaceSwap LoRA (SS_FaceSwap_MiniMax_H3_REF2VA)", sam3="the SAM 3 checkpoint")
    missing = [v for k, v in names.items() if not picks.get(k)]
    return picks, missing


def chunks(n_frames):
    """[(start, length)] pieces of at most MAX_FRAMES frames, each 8k+1 long, one after the other; the last few frames that do not fill a piece are left as they were (returned as the tail start)."""
    out, s = [], 0
    while n_frames - s >= 9:
        L = frames_for(n_frames - s)
        out.append((s, L))
        s += L
    return out, s

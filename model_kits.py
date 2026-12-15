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


KJ = "Kijai/MiniMax-H3-experimental"
KW = "Kijai/WanVideo_comfy"
H3_BASE = [(H3, "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "text_encoders", 15.69), (H3, "vae/minimax_h3_video_vae_int8_convrot.safetensors", "vae", 2.81),
           (H3, "vae/minimax_h3_audio_vae_fp32.safetensors", "vae", 0.61),
           ("LBH-123-AI/Minimax_h3_latent_Upscaler", "minimax_h3_latent_upscaler_3d_conv_v1/minimax_h3_latent_upscaler_3d_conv_v1_fp16.safetensors", "latent_upscale_models", 0.69)]
TF = "lightx2v/Minimax-H3-Turbo-Fusion"
TF8_PRUNED = (TF, "pruned/minimax_h3_ref2v_turbo_fusion_8step_v1.0_lite_r32_pruned_comfyui.safetensors", "loras", 0.82)
H3_PICKS = dict(clip="qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", vae="minimax_h3_video_vae_int8_convrot.safetensors", audio_vae="minimax_h3_audio_vae_fp32.safetensors")
KITS += [
    dict(key="h3_ref", name="MiniMax H3 - reference to video, with sound (pruned int8)", info="MiniMax's own open model, made fit for ComfyUI by Comfy-Org. Your pictures are references; "
         "it makes the sound itself. Very heavy: 24 GB of video memory or more.", fam="minimax_h3_ref", modes=(True, False),
         files=[(H3, "diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors", "diffusion_models", 20.97)] + H3_BASE +
               [TF8_PRUNED],
         picks=dict(H3_PICKS, unet="minimax_h3_ref2va_pruned_int8_convrot.safetensors", lora=TF8_PRUNED[1].rsplit("/", 1)[-1]), label="MiniMax H3 reference"),
    dict(key="h3_fl", name="MiniMax H3 - start frame to video, with sound (pruned int8)", info="The same model family, made to start from your picture. Makes the sound itself. "
         "24 GB of video memory or more.", fam="minimax_h3", modes=(True, False),
         files=[(H3, "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors", "diffusion_models", 20.97)] + H3_BASE +
               [(H3, "loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors", "loras", 1.96)],
         picks=dict(H3_PICKS, unet="minimax_h3_fl2va_pruned_int8_convrot.safetensors", lora="minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors"), label="MiniMax H3 start frame"),
    dict(key="h3_sing", name="MiniMax H3 Singularity v2 - community fine-tune (pruned int8)", info="WarmBloodAban's fine-tune of MiniMax H3 (sharper action and effects, HDR look); "
         "text, picture and reference to video. Pruned build by WAS. 24 GB of video memory or more.", fam="minimax_h3_ref", modes=(True, False),
         files=[("WAS/Minimax-h3_Singularity_v2_pruned", "Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot_r2.safetensors", "diffusion_models", 20.97)] + H3_BASE +
               [TF8_PRUNED],
         picks=dict(H3_PICKS, unet="Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot_r2.safetensors", lora=TF8_PRUNED[1].rsplit("/", 1)[-1]),
         label="MiniMax H3 Singularity v2"),
]

KITS += [
    dict(key="h3_fused", name="MiniMax H3 Fused Turbo - one file, 4 steps, with sound (MATLOWAI)", info="MiniMax H3 with the turbo and a motion-smoothing LoRA baked in: "
         "text, picture and reference to video in 4 steps, no speed LoRA needed. 24 GB of video memory or more.", fam="minimax_h3_ref", modes=(True, False),
         files=[("MATLOWAI/minimax-h3-fused-turbo-int8-convrot", "diffusion_models/minimax_h3_fused_refdelta_r1024_turbo8_mystic07_int8_convrot.safetensors", "diffusion_models", 20.98)] + H3_BASE,
         picks=dict(H3_PICKS, unet="minimax_h3_fused_refdelta_r1024_turbo8_mystic07_int8_convrot.safetensors", lora=""), label="MiniMax H3 Fused Turbo"),
]

# LoRAs worth having for each kind of model: (repo, path, size GB, what it is for). Pairs (HIGH + LOW) for Wan 2.2 14B are one entry with two files.
RECOMMENDED = {
    "minimax_h3": [
        ([("Momoking/MiniMax-H3-Turbo-Lora-ComfyUI", "minimax_h3_turbo_v4_step600_ema_pruned_comfyui.safetensors", 0.62)],
         "Speed: Turbo v4 (larryvrh), the community's favourite at 8 steps; clean sound. ComfyUI version by Momoking.", True),
        ([(H3, "loras/minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors", 1.96)], "Speed: 4 steps (start frame, made at 768p). Comfy-Org."),
        ([(H3, "loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors", 1.96)], "Speed: 8 steps (start frame). Comfy-Org."),
        ([(KJ, "loras/MiniMax-H3-FL2VA-Acc-8Step_pruned_comfy.safetensors", 1.73)], "Speed: 8 steps, accelerated (start frame, for pruned models). Kijai.", True),
        ([(KJ, "loras/minimax_h3_DMAD_4step_full_lora_avg_rank_39_bf16.safetensors", 0.37)], "Speed: 4 steps, DMAD distill, small file. Kijai, experimental."),
        ([(KJ, "loras/minimax_h3_singularity_v2_lora_avg_rank_351_bf16.safetensors", 3.3)], "Look: the Singularity v2 fine-tune as a LoRA, on top of the normal model. Kijai."),
        ([(KJ, "loras/minimax_h3_open_regenerate_2k_refiner_rank_16_bf16.safetensors", 0.16)], "Detail: 2K refiner. Kijai, experimental."),
        ([(H3, "loras/pika_h3_flex_fl2va_v1_bf16.safetensors", 1.96)], "Style: Pika H3 Flex (start frame). Comfy-Org."),
    ],
    "minimax_h3_ref": [
        ([TF8_PRUNED[:2] + (0.82,)], "Speed: LightX2V Turbo Fusion 8 steps (lite, for pruned models) - turbo, Pika Flex and Turbo v4 in one LoRA. Use it alone.", True),
        ([(TF, "pruned/minimax_h3_ref2v_turbo_fusion_4step_v1.0_lite_r32_pruned_comfyui.safetensors", 0.82)], "Speed: LightX2V Turbo Fusion 4 steps (lite, for pruned models)."),
        ([(TF, "minimax_h3_ref2v_turbo_fusion_8step_v1.0_lite_r32_comfyui.safetensors", 0.81)], "Speed: LightX2V Turbo Fusion 8 steps (lite, for full, not pruned, H3 models)."),
        ([(TF, "minimax_h3_ref2v_turbo_fusion_8step_v1.0_comfyui.safetensors", 5.21)], "Speed: LightX2V Turbo Fusion 8 steps, full (for full, not pruned, H3 models)."),
        ([(H3, "loras/minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors", 1.96)], "Speed: 4 steps (reference). Comfy-Org."),
        ([(KJ, "loras/MiniMax-H3-Ref2VA-Acc-8Step_pruned_comfy.safetensors", 1.73)], "Speed: 8 steps, accelerated (reference, for pruned models). Kijai."),
        ([(KJ, "loras/minimax_h3_pdmd_4step_lora_avg_rank_57_bf16.safetensors", 0.56)], "Speed: 4 steps, PDMD distill, small file. Kijai, experimental."),
        ([(KJ, "loras/minimax_h3_singularity_v2_lora_avg_rank_351_bf16.safetensors", 3.3)], "Look: the Singularity v2 fine-tune as a LoRA, on top of the normal model. Kijai."),
        ([(KJ, "loras/minimax_h3_open_regenerate_2k_refiner_rank_16_bf16.safetensors", 0.16)], "Detail: 2K refiner. Kijai, experimental."),
        ([(H3, "loras/pika_h3_flex_ref2va_v1_bf16.safetensors", 1.96)], "Style: Pika H3 Flex (reference). Comfy-Org."),
    ],
    "wan22_14b": [
        ([(KW, "LoRAs/Wan22_Lightx2v/Wan_2_2_I2V_A14B_HIGH_lightx2v_4step_lora_260412_rank_64_fp16.safetensors", 0.63),
          (KW, "LoRAs/Wan22_Lightx2v/Wan_2_2_I2V_A14B_LOW_lightx2v_4step_lora_260412_rank_64_fp16.safetensors", 0.63)], "Speed: newer lightx2v 4-step pair (picture to video). Kijai.", True),
        ([(KW, "LoRAs/Stable-Video-Infinity/v2.0/SVI_v2_PRO_Wan2.2-I2V-A14B_HIGH_lora_rank_128_fp16.safetensors", 1.23),
          (KW, "LoRAs/Stable-Video-Infinity/v2.0/SVI_v2_PRO_Wan2.2-I2V-A14B_LOW_lora_rank_128_fp16.safetensors", 1.23)], "Long clips: Stable Video Infinity v2 PRO pair (picture to video). Kijai."),
        ([(KW, "LoRAs/Wan22-Lightning/Wan22_A14B_T2V_HIGH_Lightning_4steps_lora_250928_rank128_fp16.safetensors", 1.23),
          (KW, "LoRAs/Wan22-Lightning/Wan22_A14B_T2V_LOW_Lightning_4steps_lora_250928_rank64_fp16.safetensors", 0.61)], "Speed: Lightning 4-step pair (text to video). Kijai."),
    ],
    "wan22_5b": [
        ([(KW, "LoRAs/Wan22-Turbo/Wan22_TI2V_5B_Turbo_lora_rank_64_fp16.safetensors", 0.33)], "Speed: Turbo LoRA for Wan 2.2 5B. Kijai.", True),
        ([(KW, "FastWan/Wan2_2_5B_FastWanFullAttn_lora_rank_128_bf16.safetensors", 0.66)], "Speed: FastWan (few steps) for Wan 2.2 5B. Kijai."),
    ],
    "wan21": [
        ([(KW, "Lightx2v/lightx2v_T2V_14B_cfg_step_distill_v2_lora_rank64_bf16.safetensors", 0.63)], "Speed: lightx2v step distill (Wan 2.1 14B). Kijai.", True),
        ([(KW, "LoRAs/CineScale/Wan2.1_T2V_1.3B_CineScale_ntk20_lora_rank16_fp16.safetensors", 0.04)], "Bigger sizes: CineScale for Wan 2.1 1.3B. Kijai."),
        ([(KW, "LoRAs/CineScale/Wan2.1_T2V_14B_CineScale_ntk20_lora_rank16_fp16.safetensors", 0.15)], "Bigger sizes: CineScale for Wan 2.1 14B text to video. Kijai."),
    ],
    "ltxv": [],
}


def recommended(fam):
    """[(files, description, comes along by itself)] for a kind of model."""
    return [(e[0], e[1], len(e) > 2 and bool(e[2])) for e in RECOMMENDED.get(fam, [])]


MOSS = "Comfy-Org/MOSS-Image"


def moss_wf(picks):
    """MOSS-Image text to image (it has no picture input). Settings follow the maker's example workflow; the shift is the native ComfyUI one."""
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": picks["unet"], "weight_dtype": "default"}, "_meta": {"title": "MOSS-Image"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": picks["clip"], "type": "moss_image", "device": "default"}, "_meta": {"title": "Text encoder"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": picks["vae"]}, "_meta": {"title": "VAE"}},
        "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 1.0}, "_meta": {"title": "Shift"}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": "{{prompt}}", "clip": ["2", 0]}, "_meta": {"title": "Prompt"}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["2", 0]}, "_meta": {"title": "Negative"}},
        "7": {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": "{{width}}", "height": "{{height}}", "batch_size": 1}, "_meta": {"title": "Size"}},
        "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": "{{seed}}",
                                                   "steps": 50, "cfg": 3.0, "sampler_name": "euler", "scheduler": "sgm_uniform", "denoise": 1.0}, "_meta": {"title": "KSampler"}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}, "_meta": {"title": "Decode"}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "RenderStudio/moss"}, "_meta": {"title": "Save"}},
    }


MOSS_VAE = (MOSS, "vae/flux2-vae_small.safetensors", "vae", 0.25)
KITS += [
    dict(key="moss_int8", vram=8, name="MOSS Image (int8)  -  picture from text, best at text and layout (image)", info="OpenMOSS 5B model, Apache 2.0 (commercial use allowed). Makes pictures from text only; it cannot start from "
         "a screenshot. About 8 GB of video memory. Needs a ComfyUI newer than v0.41.3; if it says the model type is unknown, install the engine again.", fam="image", image=True, modes=(False,),
         files=[(MOSS, "diffusion_models/moss_image_sft_int8_convrot.safetensors", "diffusion_models", 5.41), (MOSS, "text_encoders/qwen3.5_9b_int8_convrot.safetensors", "text_encoders", 9.75), MOSS_VAE],
         picks=dict(unet="moss_image_sft_int8_convrot.safetensors", clip="qwen3.5_9b_int8_convrot.safetensors", vae="flux2-vae_small.safetensors"), build=moss_wf, label="MOSS Image int8"),
    dict(key="moss_bf16", vram=16, name="MOSS Image (bf16)  -  same model, full precision (image)", info="The same model at full quality. 12 to 16 GB of video memory. Text to picture only.",
         fam="image", image=True, modes=(False,),
         files=[(MOSS, "diffusion_models/moss_image_sft_bf16.safetensors", "diffusion_models", 10.16), (MOSS, "text_encoders/qwen3.5_9b_bf16.safetensors", "text_encoders", 19.31), MOSS_VAE],
         picks=dict(unet="moss_image_sft_bf16.safetensors", clip="qwen3.5_9b_bf16.safetensors", vae="flux2-vae_small.safetensors"), build=moss_wf, label="MOSS Image bf16"),
]


# ---------------------------------------------------------------- FLUX.2 klein 4B, Z-Image-Turbo, Qwen-Image 2512 (text to picture)
def _t2i(picks, clip_type, latent, shift, steps, cfg, sampler, scheduler, neg, prefix, title, unet_dtype="default"):
    """The usual ComfyUI text to image graph. neg = "zero" (zeroed positive, for models without a negative prompt) or "empty" (an empty text)."""
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": picks["unet"], "weight_dtype": unet_dtype}, "_meta": {"title": title}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": picks["clip"], "type": clip_type, "device": "default"}, "_meta": {"title": "Text encoder"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": picks["vae"]}, "_meta": {"title": "VAE"}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": "{{prompt}}", "clip": ["2", 0]}, "_meta": {"title": "Prompt"}},
        "7": {"class_type": latent, "inputs": {"width": "{{width}}", "height": "{{height}}", "batch_size": 1}, "_meta": {"title": "Size"}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}, "_meta": {"title": "Decode"}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": prefix}, "_meta": {"title": "Save"}},
    }
    model = ["1", 0]
    if shift:
        wf["4"] = {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": shift}, "_meta": {"title": "Shift"}}
        model = ["4", 0]
    if neg == "zero":
        wf["6"] = {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}, "_meta": {"title": "Negative"}}
    else:
        wf["6"] = {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["2", 0]}, "_meta": {"title": "Negative"}}
    wf["8"] = {"class_type": "KSampler", "inputs": {"model": model, "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": "{{seed}}",
                                                  "steps": steps, "cfg": cfg, "sampler_name": sampler, "scheduler": scheduler, "denoise": 1.0}, "_meta": {"title": "KSampler"}}
    return wf


def klein_wf(picks):
    """FLUX.2 klein 4B (the distilled one): 4 steps, cfg 1, as in ComfyUI's own template."""
    return _t2i(picks, "flux2", "EmptyFlux2LatentImage", 0, 4, 1.0, "euler", "simple", "zero", "RenderStudio/klein", "FLUX.2 klein 4B")


def zimage_wf(picks):
    """Z-Image-Turbo: 8 steps, cfg 1 (do not raise it), res_multistep, shift 3, no negative prompt."""
    return _t2i(picks, "lumina2", "EmptySD3LatentImage", 3.0, 8, 1.0, "res_multistep", "simple", "zero", "RenderStudio/zimage", "Z-Image-Turbo")


def qwen_wf(picks):
    """Qwen-Image 2512: shift 3.1, euler/simple, cfg 4 with a real (empty) negative prompt."""
    return _t2i(picks, "qwen_image", "EmptySD3LatentImage", 3.1, 30, 4.0, "euler", "simple", "empty", "RenderStudio/qwen", "Qwen-Image 2512", unet_dtype="default")


def klein_edit_wf(picks):
    """FLUX.2 klein 4B starting from your picture: the picture is scaled to the chosen size, encoded and given to the model as a reference (ReferenceLatent) on both sides."""
    wf = klein_wf(picks)
    wf["20"] = {"class_type": "LoadImage", "inputs": {"image": "{{image}}"}, "_meta": {"title": "Your picture"}}
    wf["21"] = {"class_type": "ImageScale", "inputs": {"image": ["20", 0], "upscale_method": "lanczos", "width": "{{width}}", "height": "{{height}}", "crop": "center"}, "_meta": {"title": "Fit to size"}}
    wf["22"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["21", 0], "vae": ["3", 0]}, "_meta": {"title": "Encode picture"}}
    wf["23"] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": ["5", 0], "latent": ["22", 0]}, "_meta": {"title": "Picture for prompt"}}
    wf["24"] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": ["6", 0], "latent": ["22", 0]}, "_meta": {"title": "Picture for negative"}}
    wf["8"]["inputs"]["positive"] = ["23", 0]
    wf["8"]["inputs"]["negative"] = ["24", 0]
    return wf


def flux3_wf(picks):
    """FLUX 3 Image Klein (distilled), edit mode, wired like ComfyUI's own template: your picture is scaled to the chosen size and given to the model as the reference
    (ReferenceMultiLatent). steps and cfg come from the card ({{steps}} {{cfg}}), euler/simple. The prompt upsampler is left out: the 'Write prompt for model' tick does that job."""
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": picks["unet"], "weight_dtype": "default"}, "_meta": {"title": "FLUX 3 Image Klein"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": picks["clip"], "type": "flux3", "device": "default"}, "_meta": {"title": "Text encoder"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": picks["vae"]}, "_meta": {"title": "VAE"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "{{prompt}}", "clip": ["2", 0]}, "_meta": {"title": "Prompt"}},
        "5": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["4", 0]}, "_meta": {"title": "Negative"}},
        "6": {"class_type": "LoadImage", "inputs": {"image": "{{image}}"}, "_meta": {"title": "Your picture"}},
        "7": {"class_type": "ImageScale", "inputs": {"image": ["6", 0], "upscale_method": "lanczos", "width": "{{width}}", "height": "{{height}}", "crop": "center"}, "_meta": {"title": "Fit to size"}},
        "8": {"class_type": "ReferenceMultiLatent", "inputs": {"positive": ["4", 0], "negative": ["5", 0], "vae": ["3", 0], "resolution": "keep resolution", "images.image0": ["7", 0]},
              "_meta": {"title": "Picture as reference"}},
        "9": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["8", 0], "negative": ["8", 1], "latent_image": ["8", 2], "seed": "{{seed}}", "steps": "{{steps}}", "cfg": "{{cfg}}",
                                                  "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0},
              "_meta": {"title": "KSampler", "rs_defaults": picks["defaults"], "rs_presets": picks["presets"]}},
        "10": {"class_type": "VAEDecode", "inputs": {"samples": ["9", 0], "vae": ["3", 0]}, "_meta": {"title": "Decode"}},
        "11": {"class_type": "SaveImage", "inputs": {"images": ["10", 0], "filename_prefix": "RenderStudio/flux3"}, "_meta": {"title": "Save"}},
    }


F3 = "black-forest-labs/flux-3-image-klein-comfy"
F3_TE = (F3, "text_encoders/qwen3vl_4b_int8_convrot.safetensors", "text_encoders", 4.9)
F3_VAE = (F3, "vae/flux2-vae.safetensors", "vae", 0.34)
F3_LIC = "FLUX Kommunity License: commercial output only for businesses under US$5M a year. Gated model: the program walks you through a one-time free sign-in."
# my own presets (steps, cfg), not the maker's: the maker's defaults are 16 steps / no guidance (distilled) and 50 steps / cfg 3.5 (Base)
F3_PRESETS = {"fast": dict(defaults=dict(steps=16, cfg=1.0), presets={"Low": [8, 1.0], "Medium": [16, 1.0], "High": [24, 1.0]}),
              "base": dict(defaults=dict(steps=50, cfg=3.5), presets={"Low": [25, 3.5], "Medium": [50, 3.5], "High": [70, 3.5]})}
for _kind, _kn, _file, _speed in (("fast", "", "flux3-image-klein", "16 steps, quick"), ("base", " Base", "flux3-image-klein-base", "50 steps, about three times slower, the most controllable")):
    for _q, _qn, _gb, _vr, _why in (("int8-convrot", "INT8", 5.8, 8, "compressed, runs on an 8 GB card"), ("bf16", "bf16", 11.1, 16, "full precision, a little cleaner, 16 GB card or more"),
                                    ("nvfp4", "NVFP4", 5.3, 8, "smallest and fastest, but only for RTX 50-series (Blackwell) cards")):
        _fn = "%s-%s.safetensors" % (_file, _q)
        _lab = "FLUX 3 Image Klein%s%s from picture" % (_kn, "" if (_q == "int8-convrot" and _kind == "fast") else " " + _qn)
        KITS.append(dict(key="flux3_%s_%s" % (_kind, _qn.lower()), name="FLUX 3 Image Klein%s (%s)  -  %s (image)" % (_kn, _qn, _why),
             info="Black Forest Labs' 5.6B picture model. Your picture is the reference, so the building, camera and layout carry over and it becomes a realistic photograph. %s. "
                  "About %.0f GB to download (the text encoder and VAE are shared between all FLUX 3 kits). %s" % (_speed[0].upper() + _speed[1:], _gb + 5.2, F3_LIC),
             fam="image", image=True, modes=(False,), vram=_vr, blackwell=(_q == "nvfp4"),
             files=[(F3, "diffusion_models/" + _fn, "diffusion_models", _gb), F3_TE, F3_VAE],
             picks=dict(unet=_fn, clip="qwen3vl_4b_int8_convrot.safetensors", vae="flux2-vae.safetensors", **F3_PRESETS[_kind]), build=flux3_wf, label=_lab,
             gated=dict(repo=F3, name="FLUX 3 Image Klein")))
KITS.sort(key=lambda k: not k["key"].startswith("flux3_"))          # the FLUX 3 family first


KL = "Comfy-Org/flux2-klein-4B"
ZI = "Comfy-Org/z_image_turbo"
QW = "Comfy-Org/Qwen-Image_ComfyUI"
QWEN3_4B = (ZI, "split_files/text_encoders/qwen_3_4b.safetensors", "text_encoders", 8.04)          # the same file serves Z-Image and FLUX.2 klein 4B (downloaded once)
KITS += [
    dict(key="klein4b", vram=12, name="FLUX.2 klein 4B  -  very fast, 4 steps, sharp (image)", info="Black Forest Labs' small FLUX, Apache 2.0 (commercial use allowed). Makes pictures from text in 4 steps (use the \"from your picture\" version to start from a screenshot). "
         "About 12 to 16 GB of video memory. Needs a recent ComfyUI engine.", fam="image", image=True, modes=(False,),
         files=[(KL, "split_files/diffusion_models/flux-2-klein-4b.safetensors", "diffusion_models", 7.75), QWEN3_4B, (KL, "split_files/vae/flux2-vae.safetensors", "vae", 0.34)],
         picks=dict(unet="flux-2-klein-4b.safetensors", clip="qwen_3_4b.safetensors", vae="flux2-vae.safetensors"), build=klein_wf, label="FLUX.2 klein 4B"),
    dict(key="klein4b_edit", vram=12, name="FLUX.2 klein 4B  -  from your picture: edits a screenshot, keeps the layout (image)", info="Same model and files as the text version (nothing extra to download), "
         "but it takes the connected picture as a reference, so your ArchiCAD screenshot is turned into the render. Connect a picture first.", fam="image", image=True, modes=(False,),
         files=[(KL, "split_files/diffusion_models/flux-2-klein-4b.safetensors", "diffusion_models", 7.75), QWEN3_4B, (KL, "split_files/vae/flux2-vae.safetensors", "vae", 0.34)],
         picks=dict(unet="flux-2-klein-4b.safetensors", clip="qwen_3_4b.safetensors", vae="flux2-vae.safetensors"), build=klein_edit_wf, label="FLUX.2 klein 4B from picture"),
    dict(key="zimage_bf16", vram=16, name="Z-Image-Turbo  -  fast and photographic, 8 steps (image)", info="Alibaba's 6B model, Apache 2.0 (commercial use allowed). Natural photographic look in 8 steps, English and Chinese text. "
         "About 12 to 16 GB of video memory.", fam="image", image=True, modes=(False,),
         files=[(ZI, "split_files/diffusion_models/z_image_turbo_bf16.safetensors", "diffusion_models", 12.31), QWEN3_4B, (ZI, "split_files/vae/ae.safetensors", "vae", 0.34)],
         picks=dict(unet="z_image_turbo_bf16.safetensors", clip="qwen_3_4b.safetensors", vae="ae.safetensors"), build=zimage_wf, label="Z-Image-Turbo"),
    dict(key="zimage_int8", vram=8, name="Z-Image-Turbo (int8)  -  half the size, for smaller cards (image)", info="The same model squeezed to int8: about 6 GB file, around 8 GB of video memory. Needs a recent ComfyUI engine; "
         "if it complains, install the engine again.", fam="image", image=True, modes=(False,),
         files=[(ZI, "split_files/diffusion_models/z_image_turbo_int8_convrot.safetensors", "diffusion_models", 6.20), QWEN3_4B, (ZI, "split_files/vae/ae.safetensors", "vae", 0.34)],
         picks=dict(unet="z_image_turbo_int8_convrot.safetensors", clip="qwen_3_4b.safetensors", vae="ae.safetensors"), build=zimage_wf, label="Z-Image-Turbo int8"),
    dict(key="qwen2512_fp8", vram=24, name="Qwen-Image 2512 (fp8)  -  strongest text and detail, heavy (image)", info="Alibaba's 20B model, Apache 2.0 (commercial use allowed). Best at readable text and fine detail, "
         "but slow and big: 24 GB of video memory or more, and about 30 GB to download.", fam="image", image=True, modes=(False,),
         files=[(QW, "split_files/diffusion_models/qwen_image_2512_fp8_e4m3fn.safetensors", "diffusion_models", 20.43),
                (QW, "split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors", "text_encoders", 9.38), (QW, "split_files/vae/qwen_image_vae.safetensors", "vae", 0.25)],
         picks=dict(unet="qwen_image_2512_fp8_e4m3fn.safetensors", clip="qwen_2.5_vl_7b_fp8_scaled.safetensors", vae="qwen_image_vae.safetensors"), build=qwen_wf, label="Qwen-Image 2512"),
]


QE = "Comfy-Org/Qwen-Image-Edit_ComfyUI"


def qwen_edit_wf(picks):
    """Qwen-Image-Edit 2511, wired like ComfyUI's own template (your picture goes in as the reference and as the starting latent). Steps and cfg come from the card."""
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": picks["unet"], "weight_dtype": "default"}, "_meta": {"title": "Qwen-Image-Edit 2511"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": picks["clip"], "type": "qwen_image", "device": "default"}, "_meta": {"title": "Text encoder"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": picks["vae"]}, "_meta": {"title": "VAE"}},
        "4": {"class_type": "LoadImage", "inputs": {"image": "{{image}}"}, "_meta": {"title": "Your picture"}},
        "5": {"class_type": "ImageScale", "inputs": {"image": ["4", 0], "upscale_method": "lanczos", "width": "{{width}}", "height": "{{height}}", "crop": "center"}, "_meta": {"title": "Fit to size"}},
        "6": {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["2", 0], "prompt": "{{prompt}}", "vae": ["3", 0], "image1": ["5", 0]}, "_meta": {"title": "Prompt"}},
        "7": {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["2", 0], "prompt": "", "vae": ["3", 0], "image1": ["5", 0]}, "_meta": {"title": "Negative"}},
        "8": {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": ["6", 0], "reference_latents_method": "index_timestep_zero"}, "_meta": {"title": "Reference method +"}},
        "9": {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": ["7", 0], "reference_latents_method": "index_timestep_zero"}, "_meta": {"title": "Reference method -"}},
        "10": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.1}, "_meta": {"title": "Shift"}},
        "11": {"class_type": "CFGNorm", "inputs": {"model": ["10", 0], "strength": 1.0}, "_meta": {"title": "CFG norm"}},
        "12": {"class_type": "VAEEncode", "inputs": {"pixels": ["5", 0], "vae": ["3", 0]}, "_meta": {"title": "Encode picture"}},
        "13": {"class_type": "KSampler", "inputs": {"model": ["11", 0], "positive": ["8", 0], "negative": ["9", 0], "latent_image": ["12", 0], "seed": "{{seed}}", "steps": "{{steps}}", "cfg": "{{cfg}}",
                                                   "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0},
               "_meta": {"title": "KSampler", "rs_defaults": picks["defaults"], "rs_presets": picks["presets"]}},
        "14": {"class_type": "VAEDecode", "inputs": {"samples": ["13", 0], "vae": ["3", 0]}, "_meta": {"title": "Decode"}},
        "15": {"class_type": "SaveImage", "inputs": {"images": ["14", 0], "filename_prefix": "RenderStudio/qwenedit"}, "_meta": {"title": "Save"}},
    }


QE_PRE = dict(defaults=dict(steps=40, cfg=3.0), presets={"Low": [25, 3.0], "Medium": [40, 3.0], "High": [50, 3.0]})      # 40 steps / cfg 3 are ComfyUI's own template values; Low and High are my picks
for _q, _qn, _fn, _gb, _vr in (("fp8", "fp8", "qwen_image_edit_2511_fp8mixed.safetensors", 20.53, 26), ("int8", "int8", "qwen_image_edit_2511_int8_convrot.safetensors", 20.5, 26)):
    KITS.append(dict(key="qwenedit2511_" + _q, name="Qwen-Image-Edit 2511 (%s)  -  edits your picture, strong at keeping the structure, heavy (image)" % _qn,
         info="Alibaba's 20B picture-editing model, Apache 2.0 (commercial use allowed). Your picture is the reference; describe the change or the finished look. 24 GB of video memory is the "
              "least: on a 24 GB card it runs tight (ComfyUI moves parts to memory, so it is slower). About 30 GB to download; the text encoder and VAE are shared with Qwen-Image 2512.",
         fam="image", image=True, modes=(False,), vram=_vr,
         files=[(QE, "split_files/diffusion_models/" + _fn, "diffusion_models", _gb), (QW, "split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors", "text_encoders", 9.38),
                (QW, "split_files/vae/qwen_image_vae.safetensors", "vae", 0.25)],
         picks=dict(unet=_fn, clip="qwen_2.5_vl_7b_fp8_scaled.safetensors", vae="qwen_image_vae.safetensors", **QE_PRE), build=qwen_edit_wf, label="Qwen-Image-Edit 2511 %s from picture" % _qn))


def fit(kit):
    """(state, why) for the user's graphics cards: 'ok' (fits), 'tight', 'no', or '' when the kit has no size figure. One model runs on one card; a second card only takes
    the text encoder and VAE (Models > two cards), so the biggest single card decides."""
    need = kit.get("vram")
    if not need:
        return "", ""
    try:
        import engine
        g = engine.gpu_memory()
    except Exception:
        g = []
    if not g:
        return "", "No NVIDIA card found, so the fit cannot be checked."
    names = ", ".join("%s %.0f GB" % (n.replace("NVIDIA GeForce ", ""), m) for n, m in g)
    if kit.get("blackwell") and not any(re.search(r"RTX (PRO )?[56]\d{3}|B[123]00|GB[12]\d\d", n) for n, _m in g):
        return "no", "Does not fit: needs an RTX 50-series (Blackwell) card. Yours: %s." % names
    best = g[0][1]
    extra = " The second card takes the text encoder and VAE." if len(g) > 1 else ""
    if need <= best + 0.5:
        return "ok", "Fits your graphics card (needs about %d GB; yours: %s).%s" % (need, names, extra)
    if need <= best * 1.2:
        return "tight", "Tight: needs about %d GB, your biggest card has %.0f GB. It may run slowly or fail." % (need, best)
    return "no", "Does not fit: needs about %d GB, your biggest card has %.0f GB." % (need, best)


def wf_name(kit, i2v=False):
    return "Image - %s.json" % kit["label"] if kit.get("image") else VW.file_name(kit["label"], i2v)


def total_gb(kit):
    return sum(f[3] for f in kit["files"])


def models_root():
    """Where downloaded models go: the folder you chose under "Get a video model" (Save to), else MOT_Studio_Render\\comfy_models in your user folder."""
    import mot_studio_render as M
    d = M.SETTINGS.get("download_dir") or os.path.join(M.DATA_DIR, "comfy_models")
    for sub in ("checkpoints", "diffusion_models", "text_encoders", "vae", "clip_vision", "loras", "unet", "upscale_models", "latent_upscale_models", "vae_approx"):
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


def apply_token():
    """Hands the Hugging Face token saved in the settings to the downloader (for gated models)."""
    try:
        import mot_studio_render as M
        import secrets_store
        local_ai.set_token(secrets_store.unprotect(M.SETTINGS.get("hf_token_enc", "")))
    except Exception:
        pass


def downloads(kit, roots, dest, extra=()):
    """The files a kit needs: [dict(name, folder, url, path, gb, have)] (have = already in one of your folders)."""
    apply_token()
    out = []
    for repo, path, folder, gb in list(kit["files"]) + [(r, p, "loras", g) for r, p, g in extra]:
        name = path.rsplit("/", 1)[-1]
        if any(o["name"] == name for o in out):
            continue
        out.append(dict(name=name, folder=folder, url=local_ai.HF % (repo, path), path=os.path.join(dest, folder, name), gb=gb,
                        have=bool(where(folder, name, roots + [dest])), source=repo))
    return out


def finish(kit):
    """Writes the video model (without LoRAs; its speed LoRA is suggested on the card). Returns the workflow names."""
    import mot_studio_render as M
    os.makedirs(M.USER_WF_DIR, exist_ok=True)
    out = []
    suggest = [kit["picks"].get(s, "") for s in ("lora", "lora_high")]       # only the model's own speed LoRA goes on the card at first (two speed LoRAs fight)
    for i2v in kit["modes"]:
        fn = wf_name(kit, i2v)
        with open(os.path.join(M.USER_WF_DIR, fn), "w", encoding="utf-8") as f:
            json.dump(kit["build"](kit["picks"]) if kit.get("build") else VW.without_loras(VW.build(kit["fam"], kit["picks"], i2v), suggest), f, indent=1)
        out.append(fn)
    return out


def install(kit, roots, dest, progress=None, cancel=None, extra=()):
    """Downloads what is missing (and the chosen recommended LoRAs: extra = [(repo, path, gb)]), writes the workflow file(s). Returns the workflow names."""
    todo = [d for d in downloads(kit, roots, dest, extra) if not d["have"]]
    total = sum(t["gb"] for t in todo) or 1.0
    done = 0.0
    for t in todo:
        base, share = done / total, t["gb"] / total
        local_ai.download(t["url"], t["path"], (lambda fr, tx, b=base, s=share: progress(b + fr * s, tx)) if progress else None, cancel, t["name"][:34])
        done += t["gb"]
    if progress:
        progress(1.0, "Making the video model...")
    return finish(kit)


# ---------------------------------------------------------------- missing files: fetched by themselves when a local video model runs
LOADERS = {"UNETLoader": ("unet_name", "diffusion_models"), "CLIPLoader": ("clip_name", "text_encoders"), "VAELoader": ("vae_name", "vae"), "CLIPVisionLoader": ("clip_name", "clip_vision"),
           "LoraLoaderModelOnly": ("lora_name", "loras"), "CheckpointLoaderSimple": ("ckpt_name", "checkpoints"),
           "LatentUpscaleModelLoader": ("model_name", "latent_upscale_models"), "ModelPatchLoader": ("name", "model_patches"),
           "MinimaxH3LatentUpscalerNode2D": ("model_name", "latent_upscale_models"), "MOTH3LatentUpscale2D": ("model_name", "latent_upscale_models"), "UpscaleModelLoader": ("model_name", "upscale_models"), "FrameInterpolationModelLoader": ("model_name", "frame_interpolation")}


EXTRA_FILES = [("Comfy-Org/SeedVR2", "diffusion_models/seedvr2_3b_int8_convrot.safetensors", "diffusion_models", 3.5),
               ("Comfy-Org/SeedVR2", "vae/seedvr2_ema_vae_fp16.safetensors", "vae", 0.5),
               ("LBH-123-AI/Minimax_h3_latent_Upscaler", "minimax_h3_latent_upscaler_2d_conv_v1/minimax_h3_latent_upscaler_2d_conv_v1_fp16.safetensors", "latent_upscale_models", 0.36),
               ("Comfy-Org/Real-ESRGAN_repackaged", "RealESRGAN_x4plus.safetensors", "upscale_models", 0.07),
               ("Comfy-Org/frame_interpolation", "frame_interpolation/rife_v4.26_heavy.safetensors", "frame_interpolation", 0.02),
               ("Comfy-Org/frame_interpolation", "frame_interpolation/film_net_fp16.safetensors", "frame_interpolation", 0.07)]       # the newer 2D H3 latent upscaler; a general 4x picture upscaler


def known_files():
    out = {}
    for k in KITS:
        for f in k["files"]:
            out[f[1].rsplit("/", 1)[-1]] = f
    for f in EXTRA_FILES:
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


_SKIP = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "system volume information", "appdata", "node_modules", ".git", "recovery",
         "proc", "sys", "dev", "usr", "bin", "lib", "etc", "var", "snap", "__pycache__", "site-packages"}
_SUBS = ("text_encoders", "clip", "vae", "diffusion_models", "unet", "loras", "checkpoints")


def _drives():
    if os.name == "nt":
        return [c + ":\\" for c in "CDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.isdir(c + ":\\")]
    out = [os.path.expanduser("~")]
    for b in ("/mnt", "/media", "/Volumes"):
        if os.path.isdir(b):
            out += [os.path.join(b, x) for x in sorted(os.listdir(b))]
    return out


def scan_model_roots(seconds=40, depth=7):
    """Looks on every drive for ComfyUI models folders (a folder that holds text_encoders, vae, diffusion_models...). Returns their paths."""
    import time
    end, found = time.time() + seconds, []
    stack = [(d, 0) for d in _drives()]
    while stack and time.time() < end:
        d, lvl = stack.pop()
        try:
            with os.scandir(d) as it:
                names = [e for e in it if e.is_dir(follow_symlinks=False)]
        except OSError:
            continue
        low = {e.name.lower() for e in names}
        if len(low & {"text_encoders", "vae", "diffusion_models", "clip", "unet", "checkpoints", "loras"}) >= 2:
            found.append(d)                                  # a models folder: do not look inside it any further
            continue
        if lvl >= depth:
            continue
        for e in names:
            if e.name.lower() not in _SKIP and not e.name.startswith("."):
                stack.append((e.path, lvl + 1))
    return found


def find_existing(files, roots_known=()):
    """Which of a kit's files are already somewhere on this computer. files = [(name, folder, gb)]. Returns ({name: models folder}, [folders searched])."""
    roots = scan_model_roots()
    hit = {}
    for name, folder, gb in files:
        for r in list(roots_known) + roots:
            if where(folder, name, [r]):
                p = where(folder, name, [r])
                if os.path.getsize(p) >= gb * 0.9e9:           # a cut-off or partial download does not count
                    hit[name] = r
                    break
    return hit, roots


def adopt(hit):
    """Makes the engine see the folders where files were found (so nothing is downloaded twice). Returns how many folders were added."""
    import my_models
    import mot_studio_render as M
    lst = M.SETTINGS.setdefault("model_folders", [])
    new = [r for r in dict.fromkeys(hit.values()) if os.path.normpath(r) not in [os.path.normpath(x) for x in lst]]
    if new:
        lst.extend(os.path.normpath(r) for r in new)
        M.save_settings()
        my_models.write_paths(M.EXTRA_PATHS_FILE, [d for d in lst if os.path.isdir(d)])
    return len(new)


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
    apply_token()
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
H3_FUN = (H3, "model_patches/minimax_h3_fun_controlnet_union_pruned_int8_convrot.safetensors", "model_patches", 2.30)      # edits a region of a clip under a mask
SAM3 = ("Comfy-Org/sam3.1", "checkpoints/sam3.1_multiplex_fp16.safetensors", "checkpoints", 1.63)      # finds and tracks a named subject through a clip
LTXR = "Lightricks/LTX-2.5"
LTX_ALPHA = [("Lightricks/LTX-2.5-22b-IC-LoRA-Alpha-Gen", "ltx-2.5-22b-ic-lora-alpha-gen-0.9.safetensors", "loras", 2.0),      # gated: needs the Hugging Face sign-in and the LTX licence
             (LTXR, "diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors", "diffusion_models", 22.0),
             (LTXR, "vae/ltx-2.5-video-vae-bf16.safetensors", "vae", 1.5), (LTXR, "vae/ltx-2.5-audio-vae-bf16.safetensors", "vae", 0.3),
             (LTXR, "text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", "text_encoders", 13.0)]
EXTRA_KNOWN = H3_FILES + LTX_ALPHA + [H3_FUN, SAM3, CLIPV, T5, UMT5, VAE21, VAE22,
               f22("wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", "loras", 1.23), f22("wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors", "loras", 1.23),
               f22("wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors", "loras", 1.23), f22("wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors", "loras", 1.23)]


def _known_all():
    out = known_files()
    for f in EXTRA_KNOWN + [VW.H3_UPSCALER, VW.H3_UPSCALER_LMS, VW.H3_UPSCALER_2D]:
        out.setdefault(f[1].rsplit("/", 1)[-1], f)
    for lst in RECOMMENDED.values():
        for e in lst:
            for r, p, g in e[0]:
                out.setdefault(p.rsplit("/", 1)[-1], (r, p, "loras", g))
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
        if re.search(r"fused.*turbo|turbo.*fus|turbofusion|turbo_fusion", f, re.I):
            picks["lora"] = ""                                   # the turbo is already inside this model: no speed LoRA on top
            lines.append(("Speed LoRA", "none needed - the turbo is built into this model", True))
        elif key == "minimax_h3_ref":
            pr = "pruned" in f.lower()
            add("lora", ("loras",), r"turbo[_-]?fusion_8step.*%s" % ("pruned" if pr else "comfyui"),
                ("minimax_h3_ref2v_turbo_fusion_8step_v1.0_lite_r32_pruned_comfyui.safetensors" if pr else "minimax_h3_ref2v_turbo_fusion_8step_v1.0_lite_r32_comfyui.safetensors"),
                "Speed LoRA (LightX2V Turbo Fusion, 8 steps)")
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


TAEH3 = ("OzzyGT/taeh3", "taeh3.safetensors")                                    # madebyollin's TAEH3, the file ComfyUI's own H3 preview reads (22.7 MB)
TAEH3_SHA = "4fd022bfcab08772fe0536b17ea1a3bbb5625be11e397868d1c5d891863d4c13"
TAEH3_MARK = "taeh3.checked"                                                     # written once the right file was fetched: an older, unreadable copy is replaced only once


def disable_preview_decoder():
    """A taeh3 file this engine cannot read makes every MiniMax job crash at its first step ('show_progress_bar'). Renamed so the engine uses plain colours for the preview instead. Returns how many files were turned off."""
    n = 0
    try:
        for r in model_roots():
            f = os.path.join(r, "vae_approx", "taeh3.safetensors")
            if os.path.exists(f):
                try:
                    os.replace(f, f + ".disabled")
                    n += 1
                except OSError:
                    pass
    except Exception:
        pass
    return n


def _sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def ensure_preview_decoder(progress=None):
    """The tiny MiniMax H3 preview decoder (taeh3) for the live preview while a clip is made. True when it was just downloaded (the engine must then restart).
    An older copy that this engine could not read (turned off earlier) is replaced once by the correct file, which is checked against its known fingerprint."""
    roots = model_roots()
    for r in roots:
        d = os.path.join(r, "vae_approx")
        if os.path.exists(os.path.join(d, TAEH3_MARK)):
            return False                              # the right file was fetched before (and is either working or was turned off because this engine could not read it)
    dest = os.path.join(models_root(), "vae_approx", "taeh3.safetensors")
    try:
        if progress:
            progress("Getting the live preview decoder (small, once)...")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        for r in roots:                               # a wrong or turned-off copy out of the way
            for nm in ("taeh3.safetensors", "taeh3.safetensors.disabled"):
                f = os.path.join(r, "vae_approx", nm)
                if os.path.exists(f):
                    try:
                        os.remove(f)
                    except OSError:
                        pass
        local_ai.download(local_ai.HF % TAEH3, dest, None, None, "Preview decoder")
        if _sha256(dest) != TAEH3_SHA:
            os.remove(dest)
            return False
        open(os.path.join(os.path.dirname(dest), TAEH3_MARK), "w").write("ok")
        import my_models
        import mot_studio_render as M
        my_models.write_paths(M.EXTRA_PATHS_FILE, [d for d in M.SETTINGS.get("model_folders", []) if os.path.isdir(d)])
        return True
    except Exception:
        return False                                  # no preview decoder: the preview uses rough colours instead

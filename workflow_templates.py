"""Built-in ComfyUI workflows (API format). They live in code so that fixing one is a quick update.
Your own workflows can be added with Models > Import ComfyUI workflow (saved from ComfyUI with Save (API format))."""

BUILTIN = {
    "Seedream 5.5 - edit (cloud)": {
        "1": {"class_type": "LoadImage", "inputs": {"image": "{{markup}}"}, "_meta": {"title": "Screenshot with markup"}},
        "2": {"class_type": "ByteDanceSeedreamNode", "inputs": {
            "model": "seedream 5.5", "prompt": "{{prompt}}", "image": ["1", 0], "size_preset": "(2K) 2048x2048 (1:1)",
            "width": 2048, "height": 2048, "num_images": 1, "seed": "{{seed}}", "watermark": False}, "_meta": {"title": "Seedream 5.5"}},
        "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 0], "filename_prefix": "RenderStudio/seedream"}, "_meta": {"title": "Save"}},
    },
    "Seedream 5.5 - text to image (cloud)": {
        "1": {"class_type": "ByteDanceSeedreamNode", "inputs": {
            "model": "seedream 5.5", "prompt": "{{prompt}}", "size_preset": "(2K) 2048x2048 (1:1)",
            "width": 2048, "height": 2048, "num_images": 1, "seed": "{{seed}}", "watermark": False}, "_meta": {"title": "Seedream 5.5"}},
        "2": {"class_type": "SaveImage", "inputs": {"images": ["1", 0], "filename_prefix": "RenderStudio/seedream_t2i"}, "_meta": {"title": "Save"}},
    },
    "SDXL - from your screenshot (local)": {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "sd_xl_base_1.0.safetensors"}, "_meta": {"title": "Checkpoint"}},
        "2": {"class_type": "LoadImage", "inputs": {"image": "{{markup}}"}, "_meta": {"title": "Screenshot with markup"}},
        "3": {"class_type": "VAEEncode", "inputs": {"pixels": ["2", 0], "vae": ["1", 2]}, "_meta": {"title": "Encode"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": "{{prompt}}", "clip": ["1", 1]}, "_meta": {"title": "Prompt"}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": "blurry, distorted geometry, warped lines, text, watermark, low quality", "clip": ["1", 1]}, "_meta": {"title": "Negative"}},
        "6": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["4", 0], "negative": ["5", 0], "latent_image": ["3", 0], "seed": "{{seed}}",
                                                   "steps": 28, "cfg": 6.5, "sampler_name": "dpmpp_2m", "scheduler": "karras", "denoise": 0.6},
              "_meta": {"title": "KSampler (denoise = how far it departs from your screenshot)"}},
        "7": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}, "_meta": {"title": "Decode"}},
        "8": {"class_type": "SaveImage", "inputs": {"images": ["7", 0], "filename_prefix": "RenderStudio/sdxl"}, "_meta": {"title": "Save"}},
    },
}

PRESETS = {
    "Photoreal exterior": "Photorealistic architectural exterior render of this building. Keep the exact massing, proportions, openings and camera angle from the image. Natural daylight, realistic materials, landscaping and context, Western Cape setting.",
    "Photoreal interior": "Photorealistic architectural interior render. Keep the exact layout, proportions, openings and camera angle from the image. Soft natural light, realistic materials and furniture.",
    "Site / massing in context": "Realistic aerial view of this site and massing in its surroundings. Keep building footprints, heights and positions exactly as drawn. Realistic ground, vegetation, roads and neighbouring buildings.",
    "Material and colour study": "Apply realistic materials and colours as annotated on the image. Keep all geometry, lines and proportions unchanged.",
    "Presentation sketch": "Clean architectural presentation sketch of this view, hand-drawn marker and watercolour style. Keep geometry and proportions unchanged.",
    "Custom (empty)": "",
}

# What fits which graphics card (video memory), for the Models page. (name, note, licence)
MODEL_GUIDE = [
    ("Small cards, about 8 GB", [
        ("MOSS Image (int8)", "5B. Best at text and layout. Cannot start from a screenshot (no image input).", "Apache 2.0, commercial use allowed"),
        ("FLUX 3 Image Klein (INT8)", "5.6B. Edits pictures.", "FLUX Kommunity License"),
        ("SD 3.5 Medium", "2.5B. About 10 GB without the text encoders.", "Stability Community License"),
        ("SDXL 1.0", "Oldest, but the most add-ons. Works on 8 GB.", "Open RAIL++-M"),
    ]),
    ("Medium cards, 12 to 16 GB (most of your users)", [
        ("FLUX.2 [klein] 4B", "About 13 GB, less in FP8. Edits pictures and keeps the look of a screenshot.", "Apache 2.0, commercial use allowed"),
        ("Z-Image-Turbo", "6B, 16 GB. Fast.", "Apache 2.0, commercial use allowed"),
        ("LongCat-Image", "6B, about 17 GB with CPU offload.", "Apache 2.0, commercial use allowed"),
        ("MOSS Image (bf16)", "Same model, full precision.", "Apache 2.0, commercial use allowed"),
    ]),
    ("Large cards, 24 GB and more", [
        ("Ideogram 4.0 (nf4)", "9.3B. The best text and layout of the open models.", "Weights non-commercial; commercial licence from Ideogram"),
        ("ERNIE-Image", "8B, 24 GB.", "Apache 2.0, commercial use allowed"),
        ("Qwen-Image (20B)", "Strong text rendering. Qwen-Image 2.1 is non-commercial.", "Apache 2.0 (20B)"),
        ("Krea 2", "12B.", "Krea 2 Community License"),
        ("FLUX.2 [klein] 9B / [dev] 32B", "29 GB and up.", "Non-commercial"),
    ]),
    ("Cloud (any computer, paid with Comfy credits)", [
        ("Seedream 5.5", "Edits your screenshot with several reference pictures. Needs your Comfy API key and credits.", "Pay per picture"),
    ]),
]

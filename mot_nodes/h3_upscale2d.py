"""MOT H3 latent upscaler (2D): enlarges MiniMax H3 video latents in latent space with a trained network, so the picture is bigger before it is ever decoded.

This is MOT Studio's own implementation: one file, inference only, written for the program. The network layout follows the public checkpoint format of
LBH-123-AI/Comfyui_Minimax_h3_latent_Upscaler (MIT licence, (c) LBH-123-AI): the weights only load when the layer names and shapes match that format, so the
layer names below are fixed by it. The architecture is read back from the weights, so every released 2D checkpoint loads without settings."""
import gc
import math
import os
import re

import torch
import torch.nn as nn
import torch.nn.functional as F

try:
    import folder_paths
except ImportError:                                  # tests outside ComfyUI
    folder_paths = None
try:
    import comfy.model_management as mm
except ImportError:
    mm = None

FOLDER = "latent_upscale_models"
DOWN = 16                                            # pixels per latent cell
CHUNK = 32                                           # frames per piece when a long clip is done in pieces
MEAN = (0.858090341091156, -0.9606591463088989, 1.0661640167236328, -0.5090325474739075, -0.2727581858634949, -1.3675414323806763, -0.2553254961967468, -0.26907554268836975,
        -0.5376840829849243, -0.0464097298681736, 0.6657370328903198, 0.19690127670764923, -0.5460608005523682, -0.4035342037677765, -0.23683024942874908, 0.25928452610969543,
        -0.30133944749832153, 0.211341992020607, -1.1206848621368408, 0.3581933379173279, -0.04225143790245056, 0.2604829967021942, 0.22864092886447906, 0.7056031823158264)
STD = (1.2223774194717407, 1.2767263650894165, 1.6831774711608887, 1.7549455165863037, 1.5636216402053833, 2.194143533706665, 0.9653137922286987, 1.0569885969161987,
       0.841948926448822, 0.7729952931404114, 1.8955937623977661, 0.946841835975647, 0.7996809482574463, 0.44988900423049927, 0.7197399735450745, 0.6936293244361877,
       2.961095094680786, 2.7694199085235596, 3.0496184825897217, 2.1088054180145264, 3.276226282119751, 3.1627357006073, 2.2816812992095947, 2.6127843856811523)


def _gn(ch):
    return nn.GroupNorm(32 if ch >= 32 else ch, ch)


def _flat(x):                                        # b c t h w -> (b t) c h w
    b, c, t, h, w = x.shape
    return x.permute(0, 2, 1, 3, 4).reshape(b * t, c, h, w)


def _unflat(x, b, t):                                # (b t) c h w -> b c t h w
    bt, c, h, w = x.shape
    return x.reshape(b, t, c, h, w).permute(0, 2, 1, 3, 4)


class ScaleEmbed(nn.Module):
    """The enlargement factors (and the sharpness step, when the weights have one) as a Fourier code."""

    def __init__(self, dim, freqs=16, tier_dim=0):
        super().__init__()
        self.freqs, self.tier_dim = freqs, tier_dim
        self.linear = nn.Sequential(nn.Linear(4 * freqs + tier_dim, dim), nn.SiLU(), nn.Linear(dim, dim))

    def forward(self, sh, sw, tier=None):
        dev = self.linear[0].weight.device
        f = 2.0 ** torch.arange(self.freqs, device=dev).float()

        def code(v):
            v = torch.tensor([float(v)], device=dev, dtype=torch.float32).unsqueeze(1) * f.unsqueeze(0)
            return torch.cat([torch.sin(v), torch.cos(v)], 1)
        e = torch.cat([code(sh), code(sw)], 1)
        if self.tier_dim:                                  # sharpness step 1 is the zero point
            e = torch.cat([e, code((1.0 if tier is None else float(tier)) - 1.0)], 1)
        return self.linear(e.to(self.linear[0].weight.dtype))


class SE(nn.Module):
    def __init__(self, ch, red=8):
        super().__init__()
        mid = max(ch // red, 16)
        self.fc = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(ch, mid), nn.SiLU(True), nn.Linear(mid, ch), nn.Sigmoid())

    def forward(self, x):
        return x * self.fc(x)[:, :, None, None]


class ResBlock(nn.Module):
    def __init__(self, ch, emb, use_se, red):
        super().__init__()
        self.in_layers = nn.Sequential(_gn(ch), nn.SiLU(), nn.Conv2d(ch, ch, 3, padding=1))
        self.emb_layers = nn.Sequential(nn.SiLU(), nn.Linear(emb, 2 * ch))
        self.out_norm = _gn(ch)
        self.out_layers = nn.Sequential(nn.SiLU(), nn.Dropout(0.0), nn.Conv2d(ch, ch, 3, padding=1))
        self.skip = nn.Identity()
        self.se = SE(ch, red) if use_se else None

    def forward(self, x, emb):
        h = self.in_layers(x)
        scale, shift = torch.chunk(self.emb_layers(emb).type(h.dtype)[:, :, None, None], 2, dim=1)
        h = self.out_layers(self.out_norm(h) * (1 + scale) + shift)
        if self.se is not None:
            h = self.se(h)
        return self.skip(x) + h


class LargeKernel(nn.Module):
    def __init__(self, ch, ks):
        super().__init__()
        self.norm = _gn(ch)
        self.dw = nn.Conv2d(ch, ch, ks, padding=ks // 2, groups=ch)
        self.pw = nn.Conv2d(ch, ch, 1)

    def forward(self, x):
        return x + self.pw(self.dw(F.silu(self.norm(x))))


class PostRefine(nn.Module):
    def __init__(self, ch, n):
        super().__init__()
        layers = []
        for i in range(n):
            layers.append(nn.Conv2d(ch, ch, 3, padding=1))
            if i < n - 1:
                layers.append(nn.SiLU(True))
        self.refine = nn.Sequential(*layers)

    def forward(self, x):
        return x + self.refine(x)


class TimeConv(nn.Module):
    """One temporal convolution (k frames) as a residual step. Layer names dwconv / pwconv are the checkpoint's."""

    def __init__(self, ch, ks):
        super().__init__()
        self.norm = _gn(ch)
        self.dwconv = nn.Conv3d(ch, ch, (ks, 1, 1), padding=(ks // 2, 0, 0), groups=ch)
        self.pwconv = nn.Conv3d(ch, ch, 1)

    def forward(self, x):
        b, c, t, h, w = x.shape
        return x + self.pwconv(self.dwconv(F.silu(_unflat(self.norm(_flat(x)), b, t))))


class MultiTimeConv(nn.Module):
    """Several temporal kernels side by side, fused."""

    def __init__(self, ch, sizes):
        super().__init__()
        self.norm = _gn(ch)
        self.branches = nn.ModuleList([nn.Sequential(nn.Conv3d(ch, ch, (k, 1, 1), padding=(k // 2, 0, 0), groups=ch), nn.Conv3d(ch, ch, 1)) for k in sizes])
        self.fusion = nn.Conv3d(ch * len(sizes), ch, 1)

    def forward(self, x):
        b, c, t, h, w = x.shape
        y = F.silu(_unflat(self.norm(_flat(x)), b, t))
        return x + self.fusion(torch.cat([br(y) for br in self.branches], 1))


def _taps(k):
    out = []
    for a in range(k):
        t = (a + 0.5) / k - 0.5
        lo = math.floor(t)
        v = torch.zeros(3)
        v[lo + 1], v[lo + 2] = 1.0 - (t - lo), t - lo
        out.append(v)
    return out


class PixelShuffleUp(nn.Module):
    def __init__(self, ch, k):
        super().__init__()
        self.k = k
        self.conv = nn.Conv2d(ch, k * k * ch, 3, padding=1, padding_mode="replicate")
        self.ps = nn.PixelShuffle(k)

    def forward(self, x):
        return self.ps(self.conv(x))


class PixelShuffleBank(nn.Module):
    def __init__(self, ch, ks):
        super().__init__()
        self.ks = sorted(set(int(k) for k in ks))
        self.branches = nn.ModuleDict({str(k): PixelShuffleUp(ch, k) for k in self.ks})

    def pick(self, s):
        for k in self.ks:
            if abs(k - s) <= 1e-3:
                return k
        return next((k for k in self.ks if k > s), self.ks[-1])


class Resizer(nn.Module):
    def __init__(self, c):
        super().__init__()
        ch, emb = c["channels"], c["embed_dim"]
        self.use_coord, self.tier_dim = c["coord"], c["tier_dim"]
        self.embed = ScaleEmbed(emb, c["freqs"], c["tier_dim"])
        self.conv_in = nn.Conv2d(c["in_ch"] + (2 if c["coord"] else 0), ch, 3, padding=1)
        self.learned_up = PixelShuffleBank(ch, c["ps_ks"]) if c["ps_ks"] else None

        def stack(n):
            m = nn.ModuleList()
            for b in range(n):
                m.append(ResBlock(ch, emb, c["se"], 8))
                if c["lk"] and b % 3 == 2:
                    m.append(LargeKernel(ch, c["lk"]))
            return m
        self.in_blocks, self.out_blocks = stack(c["in_blocks"]), stack(c["out_blocks"])
        self.post_up = PostRefine(ch, c["post"]) if c["post"] else None
        self.norm_out = _gn(ch)
        self.conv_out = nn.Conv2d(ch, c["in_ch"], 3, padding=1)

    def up_mid(self, x, size):
        s = min(size[0] / x.shape[-2], size[1] / x.shape[-1])
        if self.learned_up is not None:
            k = self.learned_up.pick(s)
            if abs(k - s) <= 1e-3 and x.shape[-2] * k >= size[0] and x.shape[-1] * k >= size[1]:
                y = self.learned_up.branches[str(k)](x)
                return y[..., :size[0], :size[1]]
        return F.interpolate(x, size=size, mode="bilinear")


class VideoResizer(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.resizer = Resizer(c)
        self.every = c["t_every"]
        ch = c["channels"]
        mk = (lambda: MultiTimeConv(ch, c["t_sizes"])) if c["t_multi"] else (lambda: TimeConv(ch, c["t_kernel"]))
        self.temporal_blocks = nn.ModuleList([mk(), mk()]) if self.every > 0 else nn.ModuleList()

    def overlap(self):
        """Frames of real neighbours a piece needs on each side: the whole temporal reach of the network."""
        if not len(self.temporal_blocks):
            return 0
        t0 = self.temporal_blocks[0]
        k = t0.dwconv.weight.shape[2] if isinstance(t0, TimeConv) else max(b[0].weight.shape[2] for b in t0.branches)
        n = sum(1 for i in range(len(self.resizer.in_blocks)) if i % self.every == 0) + sum(1 for i in range(len(self.resizer.out_blocks)) if i % self.every == 0)
        return max(k // 2, 1) * max(n, 1)

    def run(self, x, size, tier=None):
        b, c, t, h, w = x.shape
        r = self.resizer
        emb = r.embed(size[0] / h, size[1] / w, tier)
        xf = _flat(x)
        out = r.conv_in(torch.cat([xf, *_coords(xf)], 1) if r.use_coord else xf)
        for i, blk in enumerate(r.in_blocks):
            out = blk(out, emb.expand(b * t, -1)) if isinstance(blk, ResBlock) else blk(out)
            if i % self.every == 0 and len(self.temporal_blocks):
                out = _flat(self.temporal_blocks[0](_unflat(out, b, t)))
        out = r.up_mid(out, size)
        if r.post_up is not None:
            out = r.post_up(out)
        for i, blk in enumerate(r.out_blocks):
            out = blk(out, emb.expand(b * t, -1)) if isinstance(blk, ResBlock) else blk(out)
            if i % self.every == 0 and len(self.temporal_blocks) > 1:
                out = _flat(self.temporal_blocks[1](_unflat(out, b, t)))
        return _unflat(r.conv_out(F.silu(r.norm_out(out))), b, t)

    def forward(self, x, size, chunk=CHUNK, tier=None):
        b, c, t, h, w = x.shape
        if not chunk or t <= chunk or not len(self.temporal_blocks):
            return self.run(x, size, tier)
        ov = self.overlap()
        out = torch.zeros(b, c, t, size[0], size[1], device=x.device, dtype=x.dtype)
        for a in range(0, t, chunk):
            e = min(t, a + chunk)
            lo, hi = max(0, a - ov), min(t, e + ov)
            y = self.run(x[:, :, lo:hi].contiguous(), size, tier)
            out[:, :, a:e] = y[:, :, a - lo:a - lo + (e - a)]
            del y
        return out


def _coords(x):
    b, c, h, w = x.shape
    yc = torch.linspace(-1, 1, h, device=x.device, dtype=x.dtype).view(1, 1, h, 1).expand(b, 1, h, w)
    xc = torch.linspace(-1, 1, w, device=x.device, dtype=x.dtype).view(1, 1, 1, w).expand(b, 1, h, w)
    return yc, xc


def read_arch(sd):
    """Works out the network's layout from the weights themselves."""
    c = dict(in_ch=24, in_blocks=8, out_blocks=8, channels=768, embed_dim=128, freqs=16, tier_dim=0, coord=True, se=False, lk=0, post=0, ps_ks=[],
             t_every=2, t_multi=False, t_sizes=(3, 5, 9), t_kernel=5)
    w = sd["resizer.conv_in.weight"]
    c["channels"], c["in_ch"] = w.shape[0], sd["resizer.conv_out.weight"].shape[0]
    c["coord"] = w.shape[1] == c["in_ch"] + 2
    # resblocks are the layers that own an embedding projection; large-kernel blocks sit between them
    for side in ("in_blocks", "out_blocks"):
        ids = {int(m.group(1)) for k in sd for m in [re.match(r"resizer\.%s\.(\d+)\.emb_layers\.1\.weight" % side, k)] if m}
        c[side] = len(ids)
    c["se"] = any(".se.fc." in k for k in sd)
    for k in sd:
        if k.startswith("resizer.in_blocks.") and k.endswith(".dw.weight"):
            c["lk"] = sd[k].shape[2]
            break
    c["post"] = len({int(m.group(1)) for k in sd for m in [re.match(r"resizer\.post_up\.refine\.(\d+)\.weight", k)] if m})
    c["ps_ks"] = sorted({int(m.group(1)) for k in sd for m in [re.match(r"resizer\.learned_up\.branches\.(\d+)\.", k)] if m})
    e = sd["resizer.embed.linear.0.weight"]
    c["embed_dim"], c["tier_dim"] = int(e.shape[0]), (32 if e.shape[1] == 96 else 0)
    c["freqs"] = 16 if e.shape[1] == 96 else e.shape[1] // 4
    if any("temporal_blocks.0.branches." in k for k in sd):
        c["t_multi"] = True
        c["t_sizes"] = tuple(sorted({sd[k].shape[2] for k in sd if re.match(r"temporal_blocks\.0\.branches\.\d+\.0\.weight", k)}))
    else:
        k = next((k for k in sd if re.match(r"temporal_blocks\.0\.dw(conv)?\.weight", k)), None)
        if k:
            c["t_kernel"] = sd[k].shape[2]
    if not any(k.startswith("temporal_blocks.") for k in sd):
        c["t_every"] = 0
    return c


_CACHE = {}


def load(name, device, precision):
    key = (name, str(device), precision)
    if key in _CACHE:
        return _CACHE[key].to(device)
    path = folder_paths.get_full_path_or_raise(FOLDER, name) if os.path.sep not in name else name
    if path.endswith(".safetensors"):
        from safetensors.torch import load_file
        sd = load_file(path, device="cpu")
    else:
        sd = torch.load(path, map_location="cpu", weights_only=True)
        sd = sd.get("model", sd) if isinstance(sd, dict) else sd
    sd = {k[len("upscaler."):] if k.startswith("upscaler.") else k: (v.to(torch.float16) if v.dtype == torch.float8_e4m3fn else v) for k, v in sd.items()}
    m = VideoResizer(read_arch(sd))
    missing, extra = m.load_state_dict(sd, strict=False)
    if missing:
        raise RuntimeError("MOT H3 upscaler: this file does not match the 2D upscaler layout (%d layers missing, first: %s)." % (len(missing), missing[0]))
    dt = {"fp32": torch.float32, "fp16": torch.float16, "bf16": torch.bfloat16}[precision]
    m = m.to(device).eval().requires_grad_(False)
    _CACHE[key] = m.to(dt)
    return _CACHE[key]


def target_cells(w_in, h_in, mode, scale, width, height, mp, align):
    """Output size in latent cells for the chosen way of asking."""
    if mode == "scale by multiplier":
        wt, ht = w_in * DOWN * scale, h_in * DOWN * scale
    elif mode == "megapixels":
        ht = (mp * 1024 * 1024 / (w_in / h_in)) ** 0.5
        wt = ht * w_in / h_in
    else:
        wt, ht = float(width), float(height)
    a = max(1, int(align))
    wp, hp = round(round(wt / a) * a / DOWN) * DOWN, round(round(ht / a) * a / DOWN) * DOWN
    return max(1, wp // DOWN), max(1, hp // DOWN)


class MOTH3LatentUpscale2D:
    CATEGORY = "video/MOT"
    FUNCTION = "go"
    RETURN_TYPES = ("LATENT",)

    @classmethod
    def INPUT_TYPES(cls):
        names = [n for n in (folder_paths.get_filename_list(FOLDER) if folder_paths else []) if n.lower().endswith((".safetensors", ".pth"))]
        return {"required": {
            "latent": ("LATENT",),
            "model_name": (names or ["(none found)"],),
            "mode": (["target dimensions", "scale by multiplier", "megapixels"],),
            "width": ("INT", {"default": 1280, "min": 64, "max": 8192, "step": 8}),
            "height": ("INT", {"default": 704, "min": 64, "max": 8192, "step": 8}),
            "scale": ("FLOAT", {"default": 2.0, "min": 1.0, "max": 4.0, "step": 0.05}),
            "megapixels": ("FLOAT", {"default": 1.0, "min": 0.1, "max": 16.0, "step": 0.1}),
            "sharpness": ("INT", {"default": 3, "min": 1, "max": 6, "step": 1}),
            "align": ("INT", {"default": 32, "min": 1, "max": 512}),
            "chunk_frames": ("INT", {"default": 32, "min": 0, "max": 256, "step": 4}),
            "precision": (["fp16", "bf16", "fp32"],),
            "device": (["cuda", "cpu"],),
            "force_unload": ("BOOLEAN", {"default": True}),
        }}

    def go(self, latent, model_name, mode, width, height, scale, megapixels, sharpness, align, chunk_frames, precision, device, force_unload):
        if model_name.startswith("("):
            raise ValueError("Put the 2D upscaler file into the latent_upscale_models folder.")
        dev = torch.device("cuda" if (device == "cuda" and torch.cuda.is_available()) else "cpu")
        dt = {"fp32": torch.float32, "fp16": torch.float16, "bf16": torch.bfloat16}[precision]
        full = latent["samples"]
        parts = None
        if not torch.is_tensor(full) and hasattr(full, "tensors"):          # a video + sound latent (nested): the picture is the first part, the sound goes through untouched
            parts = list(full.tensors)
            src = parts[0]
        else:
            src = full
        four = src.dim() == 4
        s = src.to(device=dev, dtype=dt, copy=True)
        if four:
            s = s.unsqueeze(2)
        b, c, t, h, w = s.shape
        wo, ho = target_cells(w, h, mode, scale, width, height, megapixels, align)
        if wo < w or ho < h:
            raise ValueError("This upscaler only makes pictures bigger.")
        if wo == w and ho == h:
            return (latent,)
        m = load(model_name, dev, precision)
        mean = torch.tensor(MEAN, dtype=dt, device=dev).view(1, -1, 1, 1, 1)
        std = torch.tensor(STD, dtype=dt, device=dev).view(1, -1, 1, 1, 1)
        with torch.inference_mode():
            y = m((s - mean) / std, (ho, wo), chunk=chunk_frames or None, tier=int(sharpness) if m.resizer.tier_dim else None) * std + mean
        y = y.squeeze(2) if four else y
        y = y.to(device="cpu", dtype=src.dtype)
        if dev.type == "cuda":
            if force_unload:
                m.to("cpu")
            (mm.soft_empty_cache() if mm else torch.cuda.empty_cache())
            gc.collect()
        out = dict(latent)
        if parts is not None:
            parts[0] = y
            out["samples"] = type(full)(tuple(parts))
            nm = latent.get("noise_mask")                                    # the picture part of the mask must grow with the picture
            if nm is not None:
                try:
                    mparts = list(nm.tensors) if (not torch.is_tensor(nm) and hasattr(nm, "tensors")) else None
                    if mparts is not None and torch.is_tensor(mparts[0]) and mparts[0].dim() == 5:
                        mparts[0] = F.interpolate(mparts[0].float(), size=(mparts[0].shape[2], y.shape[-2], y.shape[-1]), mode="nearest").to(mparts[0].dtype)
                        out["noise_mask"] = type(nm)(tuple(mparts))
                    else:
                        out.pop("noise_mask", None)
                except Exception:
                    out.pop("noise_mask", None)
            return (out,)
        out["samples"] = y
        return (out,)


NODE_CLASS_MAPPINGS = {"MOTH3LatentUpscale2D": MOTH3LatentUpscale2D}
NODE_DISPLAY_NAME_MAPPINGS = {"MOTH3LatentUpscale2D": "MOT H3 Latent Upscaler (2D)"}

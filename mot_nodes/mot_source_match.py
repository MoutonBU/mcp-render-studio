"""MOT Source Match: keeps a refine pass true to its source, inside the model's own latent space.
At every denoising step the model's clean-picture estimate gets the large-scale structure and the per-channel tone of the SOURCE latent put back (blurred source in, blurred estimate out),
while all fine detail stays what the model draws. The picture therefore cannot drift from the original clip in shapes, colour or brightness, yet it is redrawn sharp.
Safe by design: if anything about the latent is not as expected, the node leaves the sampling untouched and says so once in the console."""
import torch
import torch.nn.functional as F

_WARNED = set()


def _warn(msg):
    if msg not in _WARNED:
        _WARNED.add(msg)
        print("[MOT Source Match] " + msg)


def _blur_cells(x, sigma):
    """Gaussian blur over the two spatial axes of x (..., H, W) with sigma in latent cells."""
    if sigma <= 0:
        return x
    sh = x.shape
    h, w = sh[-2], sh[-1]
    y = x.reshape(-1, 1, h, w)
    r = max(1, int(round(sigma * 3)))
    k = torch.arange(-r, r + 1, device=y.device, dtype=y.dtype)
    k = torch.exp(-(k * k) / (2 * sigma * sigma))
    k = k / k.sum()
    mode_w = "reflect" if r < w else "replicate"
    mode_h = "reflect" if r < h else "replicate"
    y = F.conv2d(F.pad(y, (r, r, 0, 0), mode=mode_w), k.view(1, 1, 1, -1))
    y = F.conv2d(F.pad(y, (0, 0, r, r), mode=mode_h), k.view(1, 1, -1, 1))
    return y.reshape(sh)


def match_video(est, src, sigma, strength, tone):
    """est, src: video latents [B, C, T, H, W]. Returns est with the source's large structure (blur sigma cells) and per-channel mean/std put back."""
    if est.shape != src.shape:
        src = F.interpolate(src.flatten(0, 1), size=est.shape[-2:], mode="bilinear", align_corners=False).reshape(src.shape[0], src.shape[1], src.shape[2], *est.shape[-2:]) if est.shape[-2:] != src.shape[-2:] else src
        if est.shape != src.shape:
            return est
    e = est.float()
    s = src.float()
    out = e + float(strength) * (_blur_cells(s, sigma) - _blur_cells(e, sigma)) if strength > 0 else e
    if tone > 0:                                                    # the same overall tone per channel, over the whole clip
        dims = (0, 2, 3, 4)
        em, es = out.mean(dims, keepdim=True), out.std(dims, keepdim=True) + 1e-6
        sm, ss = s.mean(dims, keepdim=True), s.std(dims, keepdim=True) + 1e-6
        adj = (out - em) / es * ss + sm
        out = out + float(tone) * (adj - out)
    return out.to(est.dtype)


class MOTSourceMatch:
    @classmethod
    def INPUT_TYPES(s):
        return {"required": {
            "model": ("MODEL",),
            "source": ("LATENT", {"tooltip": "The enlarged original (the latent the refine starts from)."}),
            "strength": ("FLOAT", {"default": 0.8, "min": 0.0, "max": 1.0, "step": 0.05, "tooltip": "How firmly the source's large structure is held. 0 = off."}),
            "sigma_cells": ("FLOAT", {"default": 1.5, "min": 0.25, "max": 8.0, "step": 0.25, "tooltip": "Structure larger than this many latent cells (16 pixels each) comes from the source; finer detail is drawn by the model."}),
            "tone": ("FLOAT", {"default": 0.8, "min": 0.0, "max": 1.0, "step": 0.05, "tooltip": "Matches each channel's overall mean and spread to the source (colour and brightness)."}),
        }}

    RETURN_TYPES = ("MODEL",)
    FUNCTION = "patch"
    CATEGORY = "MOT Studio"

    def patch(self, model, source, strength, sigma_cells, tone):
        if strength <= 0 and tone <= 0:
            return (model,)
        m = model.clone()
        cache = {}

        def video(x):
            ts = getattr(x, "tensors", None)
            return ts[0] if ts else x

        def post(args):
            den = args["denoised"]
            try:
                key = (str(den.device) if not hasattr(den, "tensors") else str(den.tensors[0].device))
                if key not in cache:
                    src = source["samples"]
                    pm = args.get("model")
                    cache[key] = pm.process_latent_in(src) if pm is not None and hasattr(pm, "process_latent_in") else src
                v = video(den)
                sv = video(cache[key]).to(v.device)
                if v.ndim != 5 or sv.ndim != 5:
                    _warn("the latent is not a video latent (%s): left untouched" % (tuple(v.shape),))
                    return den
                nv = match_video(v, sv, sigma_cells, strength, tone)
                if hasattr(den, "tensors"):
                    return type(den)((nv,) + tuple(den.tensors[1:]))
                return nv
            except Exception as ex:                                  # never break the user's render
                _warn("skipped (%s: %s)" % (type(ex).__name__, str(ex)[:120]))
                return den
        m.set_model_sampler_post_cfg_function(post)
        return (m,)


NODE_CLASS_MAPPINGS = {"MOTSourceMatch": MOTSourceMatch}
NODE_DISPLAY_NAME_MAPPINGS = {"MOTSourceMatch": "MOT Source Match"}

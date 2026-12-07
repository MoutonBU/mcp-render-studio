"""MOT Anchor Low Frequencies: keeps the colour and brightness of the large areas of a picture from a reference, and the fine detail from the refined picture.
Used by the Timeline upscale: the refine pass can invent wavy blotches on fine repeating textures (a corrugated roof, brick, fences). The large shapes and tones of the
original clip are put back, so only real fine detail comes from the refine. Pure torch, no extra packages."""
import torch
import torch.nn.functional as F


def _gauss(x, sigma):
    """Gaussian blur of x (N, C, H, W) with the given sigma in pixels; done on a shrunk copy so large sigmas stay cheap."""
    n, c, h, w = x.shape
    f = max(1, int(sigma // 3))
    if f > 1:
        x = F.interpolate(x, size=(max(1, h // f), max(1, w // f)), mode="area")
        sigma = sigma / f
    r = max(1, int(round(sigma * 3)))
    k = torch.arange(-r, r + 1, device=x.device, dtype=x.dtype)
    k = torch.exp(-(k * k) / (2 * sigma * sigma))
    k = k / k.sum()
    hh, ww = x.shape[2], x.shape[3]
    xp = F.pad(x, (r, r, 0, 0), mode="replicate" if r >= ww else "reflect")
    x = F.conv2d(xp, k.view(1, 1, 1, -1).repeat(c, 1, 1, 1), groups=c)
    xp = F.pad(x, (0, 0, r, r), mode="replicate" if r >= hh else "reflect")
    x = F.conv2d(xp, k.view(1, 1, -1, 1).repeat(c, 1, 1, 1), groups=c)
    if f > 1:
        x = F.interpolate(x, size=(h, w), mode="bilinear", align_corners=False)
    return x


def anchor(refined, reference, sigma, strength, chunk=8):
    """refined, reference: (T, H, W, C) in 0..1. Returns refined + strength * (blur(reference) - blur(refined))."""
    out = torch.empty_like(refined)
    dev = refined.device
    if reference.shape[1:3] != refined.shape[1:3]:
        reference = F.interpolate(reference.permute(0, 3, 1, 2), size=refined.shape[1:3], mode="bilinear", align_corners=False).permute(0, 2, 3, 1)
    for i in range(0, refined.shape[0], chunk):
        a = refined[i:i + chunk].to(dev).permute(0, 3, 1, 2).float()
        b = reference[i:i + chunk].to(dev).permute(0, 3, 1, 2).float()
        o = a + float(strength) * (_gauss(b, sigma) - _gauss(a, sigma))
        out[i:i + chunk] = o.clamp(0, 1).permute(0, 2, 3, 1).to(out.device, out.dtype)
    return out


class MOTAnchorLowFrequencies:
    @classmethod
    def INPUT_TYPES(s):
        return {"required": {
            "refined": ("IMAGE",),
            "reference": ("IMAGE",),
            "sigma": ("FLOAT", {"default": 28.0, "min": 1.0, "max": 200.0, "step": 0.5, "tooltip": "Detail finer than this (in pixels) comes from the refined picture; larger shapes and tones come from the reference."}),
            "strength": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.05}),
        }, "optional": {
            "mask": ("MASK", {"tooltip": "Where the mask is white (people) the picture follows the reference more closely."}),
            "sigma_in": ("FLOAT", {"default": 4.0, "min": 1.0, "max": 200.0, "step": 0.5}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "run"
    CATEGORY = "MOT Studio"

    def run(self, refined, reference, sigma, strength, mask=None, sigma_in=4.0):
        n = refined.shape[0]
        if reference.shape[0] != n:
            idx = torch.clamp(torch.arange(n) * reference.shape[0] // max(1, n), max=reference.shape[0] - 1)
            reference = reference[idx]
        out = anchor(refined, reference, sigma, strength) if strength > 0 else refined
        if mask is not None:                                      # inside the mask (people) the picture follows the original more closely, with a smooth change, no pasted edge
            inner = anchor(refined, reference, sigma_in, 1.0)
            m = mask
            if m.ndim == 2:
                m = m[None]
            if m.shape[0] != n:
                m = m[torch.clamp(torch.arange(n) * m.shape[0] // max(1, n), max=m.shape[0] - 1)]
            if m.shape[1:] != out.shape[1:3]:
                m = F.interpolate(m[:, None].float(), size=out.shape[1:3], mode="bilinear", align_corners=False)[:, 0]
            m = m.to(out.device, out.dtype).clamp(0, 1)[..., None]
            out = out + m * (inner - out)
        return (out,)


NODE_CLASS_MAPPINGS = {"MOTAnchorLowFrequencies": MOTAnchorLowFrequencies}
NODE_DISPLAY_NAME_MAPPINGS = {"MOTAnchorLowFrequencies": "MOT Anchor Low Frequencies"}

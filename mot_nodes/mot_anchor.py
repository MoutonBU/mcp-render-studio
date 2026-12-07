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


def _edge_weight(a, tau=0.08):
    """1 in flat areas, near 0 on and next to strong edges (a: N,C,H,W in 0..1). Used so the correction never reaches across an edge, which is what draws halos."""
    lum = (0.299 * a[:, 0:1] + 0.587 * a[:, 1:2] + 0.114 * a[:, 2:3]) if a.shape[1] >= 3 else a[:, 0:1]
    gx = F.pad(lum[..., :, 1:] - lum[..., :, :-1], (0, 1, 0, 0))
    gy = F.pad(lum[..., 1:, :] - lum[..., :-1, :], (0, 0, 0, 1))
    g = _gauss(torch.sqrt(gx * gx + gy * gy + 1e-12), 1.0)                 # covers the pixels next to the edge as well
    return 1.0 / (1.0 + (g / tau) ** 2)


def _gauss_w(x, w, sigma):
    """Edge-aware blur (normalised convolution): pixels with a small weight w do not contribute, so colours do not bleed across edges."""
    return _gauss(x * w, sigma) / (_gauss(w, sigma) + 1e-4)


def anchor(refined, reference, sigma, strength, chunk=8, tau=0.08):
    """refined, reference: (T, H, W, C) in 0..1. Returns refined + strength * w * (blur_w(reference) - blur_w(refined)), where w is 0 on strong edges: the large tones and
    shapes come from the reference, and nothing is pulled across an edge (no halos)."""
    out = torch.empty_like(refined)
    dev = refined.device
    if reference.shape[1:3] != refined.shape[1:3]:
        reference = F.interpolate(reference.permute(0, 3, 1, 2), size=refined.shape[1:3], mode="bilinear", align_corners=False).permute(0, 2, 3, 1)
    for i in range(0, refined.shape[0], chunk):
        a = refined[i:i + chunk].to(dev).permute(0, 3, 1, 2).float()
        b = reference[i:i + chunk].to(dev).permute(0, 3, 1, 2).float()
        w = torch.minimum(_edge_weight(a), _edge_weight(b))                 # flat in both pictures
        d = _gauss_w(b, w, sigma) - _gauss_w(a, w, sigma)
        big = d.abs().mean(1, keepdim=True)                                   # a large difference means the two pictures show different things there (a head that moved), not a tone drift:
        k = 2 * int(min(40, 2 * sigma)) + 1                                  # the difference of a blur fades out around a mismatch: spread the "mismatch" zone wide enough to cover that fade
        big = F.max_pool2d(big, k, stride=1, padding=k // 2)
        gate = _gauss(1.0 / (1.0 + (big / tau) ** 6), 1.0)                               # then nothing is pulled, so no ghost of the original appears
        o = a + float(strength) * _gauss(w, 1.0) * gate * d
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
            inner = anchor(refined, reference, sigma_in, 1.0, tau=0.035)          # around people: only the smallest tone drift is corrected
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

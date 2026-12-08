"""MOT Anchor Low Frequencies: keeps the colour and brightness of the large areas of a picture from a reference, and the fine detail from the refined picture.
Used by the Timeline upscale: the refine pass can invent wavy blotches on fine repeating textures (a corrugated roof, brick, fences). The large shapes and tones of the
original clip are put back, so only real fine detail comes from the refine. Pure torch, no extra packages."""
import torch
import torch.nn.functional as F


def _dev(like):
    """The graphics card the engine uses. The pictures between two nodes sit in ordinary memory, so the maths must be moved to the card or it runs on the processor, many times slower."""
    try:
        import comfy.model_management as mm
        return mm.get_torch_device()
    except Exception:
        return torch.device("cuda") if torch.cuda.is_available() else like.device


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


def anchor(refined, reference, sigma, strength, chunk=4, tau=0.08, gated=True):
    """refined, reference: (T, H, W, C) in 0..1. Returns refined + strength * w * (blur_w(reference) - blur_w(refined)), where w is 0 on strong edges: the large tones and
    shapes come from the reference, and nothing is pulled across an edge (no halos)."""
    out = torch.empty_like(refined)
    dev = _dev(refined)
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
        if not gated:
            gate = torch.ones_like(gate)
        o = a + float(strength) * _gauss(w, 1.0) * gate * d
        out[i:i + chunk] = o.clamp(0, 1).permute(0, 2, 3, 1).to(out.device, out.dtype)
    return out


def dehalo(a, strength=1.0, reach=0.05, cap=0.12, person=None):
    """Removes the soft glow that grows around strong edges (a bright band in the sky along a roof line, a pale ring around a person on a plain wall).
    a: (N, 3, H, W) in 0..1. Near a strong edge the tone of a flat area is compared with the tone of the same kind of area further away (same colour, same side of the edge);
    only a brightening beyond that is taken out, and never more than cap, so real shading, clouds and detail stay. Works on a small copy: cheap."""
    n, c, h, w = a.shape
    f = max(2, int(round(w / 288.0)))
    s = F.interpolate(a, size=(max(8, h // f), max(8, w // f)), mode="area")
    sh, sw = s.shape[2], s.shape[3]
    lum = 0.299 * s[:, 0:1] + 0.587 * s[:, 1:2] + 0.114 * s[:, 2:3]
    gx = F.pad(lum[..., :, 1:] - lum[..., :, :-1], (0, 1, 0, 0))
    gy = F.pad(lum[..., 1:, :] - lum[..., :-1, :], (0, 0, 0, 1))
    g = torch.sqrt(gx * gx + gy * gy + 1e-12)
    edge = (_gauss(g, 0.7) > 0.035).float()                                  # strong edges (the roof line, the outline of a person)
    rad = max(2, int(round(reach * w / f)))                                   # how far a halo reaches, in small-picture pixels
    if person is not None:                                                    # the outline of a person counts as an edge, whatever the tones next to it
        pm = F.interpolate(person, size=(sh, sw), mode="area")
        pm = (pm > 0.15).float()
        edge = torch.maximum(edge, (F.max_pool2d(pm, 3, stride=1, padding=1) - pm).clamp(0, 1))
    near = F.max_pool2d(edge, 2 * rad + 1, stride=1, padding=rad)             # the zone around an edge
    flat = (F.max_pool2d(g, 3, stride=1, padding=1) < 0.02).float()           # calm areas only
    far = flat * (1.0 - near)                                                 # trusted: calm and away from edges
    kr = 2 * rad + 1
    pad = kr // 2
    sp = F.pad(s, (pad, pad, pad, pad), mode="replicate")
    fp = F.pad(far, (pad, pad, pad, pad), mode="constant", value=0.0)
    yy, xx = torch.meshgrid(torch.arange(kr, device=a.device, dtype=a.dtype) - pad, torch.arange(kr, device=a.device, dtype=a.dtype) - pad, indexing="ij")
    ws = torch.exp(-(yy * yy + xx * xx) / (2.0 * (rad * 0.8) ** 2))
    S = [torch.zeros_like(lum) for _ in range(6)]                             # sums of w, w*dx, w*dy, w*dx*dx, w*dx*dy, w*dy*dy
    R = [torch.zeros_like(s) for _ in range(3)]                               # sums of w*q, w*q*dx, w*q*dy
    step = 2 if kr > 21 else 1
    for dy in range(0, kr, step):
        for dx in range(0, kr, step):
            q = sp[:, :, dy:dy + sh, dx:dx + sw]
            wq = fp[:, :, dy:dy + sh, dx:dx + sw]
            dc = ((q - s) ** 2).sum(1, keepdim=True)
            wt = ws[dy, dx] * wq * torch.exp(-dc / (2 * 0.12 ** 2))          # same colour only: sky from sky, wall from wall
            ox, oy = float(dx - pad) / rad, float(dy - pad) / rad
            S[0] = S[0] + wt
            S[1] = S[1] + wt * ox
            S[2] = S[2] + wt * oy
            S[3] = S[3] + wt * ox * ox
            S[4] = S[4] + wt * ox * oy
            S[5] = S[5] + wt * oy * oy
            R[0] = R[0] + wt * q
            R[1] = R[1] + wt * q * ox
            R[2] = R[2] + wt * q * oy
    den = S[0]
    ridge = 0.05 * den + 1e-4                                                 # a plane (so a sky that gets darker upward is carried on, not flattened); leans to a flat fit when little is known
    M = torch.stack([torch.stack([S[0], S[1], S[2]], -1), torch.stack([S[1], S[3] + ridge, S[4]], -1), torch.stack([S[2], S[4], S[5] + ridge], -1)], -2)    # (N,1,H,W,3,3)
    M = M + torch.eye(3, device=a.device, dtype=a.dtype) * 1e-6
    rhs = torch.stack(R, -1)                                                  # (N,3,H,W,3)
    sol = torch.linalg.solve(M.expand(-1, 3, -1, -1, -1, -1).reshape(-1, 3, 3), rhs.reshape(-1, 3, 1)).reshape(n, 3, sh, sw, 3)
    bg = sol[..., 0].clamp(0, 1)
    ok = (den > 0.05).float() * near * flat                                   # only calm pixels in the zone around an edge, where a trusted neighbour of the same colour exists
    exc = ((lum - (0.299 * bg[:, 0:1] + 0.587 * bg[:, 1:2] + 0.114 * bg[:, 2:3])).clamp(min=0.0, max=cap)) * ok     # only a brightening is removed
    exc = _gauss(exc, 1.5)
    corr = F.interpolate(exc, size=(h, w), mode="bilinear", align_corners=False)
    return (a - float(strength) * corr).clamp(0, 1)


def dehalo_pass(a, strength, person=None):
    """A wide pass (the glow in the sky along a roof) and a narrow one (the pale rim hugging an outline); with the people mask, a wider one around people (the pale arch behind a person on a wall)."""
    if person is not None:
        a = dehalo(a, strength, reach=0.05, cap=0.10, person=person)
    a = dehalo(a, strength, reach=0.022, cap=0.08)
    return dehalo(a, strength, reach=0.008, cap=0.05)


def person_texture(out, mask, tex, refined=None, chunk=4):
    """Inside `mask` (white = person) lifts the fine local contrast (pores, hair strands, cloth weave) and lays a fine, even grain, a few frames at a time on the graphics card. The rest of the
    picture is untouched. tex 0..1."""
    n = out.shape[0]
    if out is refined:
        out = refined.clone()
    m = mask if mask.ndim == 3 else mask[None]
    if m.shape[0] != n:
        m = m[torch.clamp(torch.arange(n) * m.shape[0] // max(1, n), max=m.shape[0] - 1)]
    dev = _dev(out)
    gen = torch.Generator(device="cpu")
    for i in range(0, n, chunk):
        a = out[i:i + chunk].to(dev).permute(0, 3, 1, 2).float()
        mt = m[i:i + chunk].to(dev).float()[:, None]
        if mt.shape[-2:] != a.shape[-2:]:
            mt = F.interpolate(mt, size=a.shape[-2:], mode="bilinear", align_corners=False)
        mt = F.avg_pool2d(mt.clamp(0, 1), 5, 1, 2)                                   # a soft edge, no cut-out look
        bl = F.avg_pool2d(F.pad(a, (4, 4, 4, 4), mode="reflect"), 9, 1)               # a wide blur: what is left after subtracting it is the fine detail
        fine = a - bl
        b2 = F.avg_pool2d(F.pad(a, (1, 1, 1, 1), mode="reflect"), 3, 1)
        a2 = a + (0.9 * tex) * fine + (0.5 * tex) * (a - b2)                           # local contrast of the medium and the finest detail
        gen.manual_seed(1234 + i)
        g_ = torch.randn((a.shape[0], 1) + a.shape[-2:], generator=gen).to(dev) * (0.014 * tex)
        a2 = a2 + g_ * (0.35 + 0.65 * a.mean(1, keepdim=True).clamp(0, 1))           # grain a little stronger in the mid tones and highlights than in the deep shadows
        a = a + mt * (a2 - a)
        out[i:i + chunk] = a.clamp(0, 1).permute(0, 2, 3, 1).to(out.device, out.dtype)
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
            "dehalo": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.05, "tooltip": "Takes out the soft glow around strong edges (a pale band in the sky along a roof line, a ring around a person)."}),
            "crisp": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 2.0, "step": 0.05, "tooltip": "A light sharpening of the finished picture, done a few frames at a time."}),
            "tex": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.05, "tooltip": "Fine skin, hair and fabric texture inside the people (SAM 3 mask), against a plastic look."}),
            "tex_mask": ("MASK", {"tooltip": "Where the people are (white)."}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "run"
    CATEGORY = "MOT Studio"

    def run(self, refined, reference, sigma, strength, mask=None, sigma_in=4.0, dehalo=0.0, crisp=0.0, tex=0.0, tex_mask=None):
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
            dev = _dev(out)
            res = torch.empty_like(out)
            for i in range(0, n, 4):                              # in small batches on the graphics card
                o = out[i:i + 4].to(dev).permute(0, 3, 1, 2).float()
                inn = inner[i:i + 4].to(dev).permute(0, 3, 1, 2).float()
                mt = m[i:i + 4].to(dev).permute(0, 3, 1, 2).float()
                o = o + mt * (inn - o)
                res[i:i + 4] = o.clamp(0, 1).permute(0, 2, 3, 1).to(res.device, res.dtype)
            out = res
        if dehalo and dehalo > 0:
            dev = _dev(out)
            o2 = torch.empty_like(out)
            pmk = None
            if mask is not None:
                pmk = mask if mask.ndim == 3 else mask[None]
                if pmk.shape[0] != n:
                    pmk = pmk[torch.clamp(torch.arange(n) * pmk.shape[0] // max(1, n), max=pmk.shape[0] - 1)]
            for i in range(0, n, 4):
                a = out[i:i + 4].to(dev).permute(0, 3, 1, 2).float()
                try:
                    pi = pmk[i:i + 4].to(dev).float()[:, None] if pmk is not None else None
                    a = dehalo_pass(a, float(dehalo), person=pi)
                except Exception as e:                                  # never lose the clip over this
                    print("[MOT] halo clean-up skipped:", e)
                o2[i:i + 4] = a.permute(0, 2, 3, 1).to(o2.device, o2.dtype)
            out = o2
        if tex and tex > 0 and tex_mask is not None:                  # SAM 3 person detail: only inside the people, give skin, hair and fabric back their fine texture (local contrast and a fine grain)
            out = person_texture(out, tex_mask, float(tex), refined)
        if crisp and crisp > 0:                                       # the light sharpening, a few frames at a time (ComfyUI's own ImageSharpen takes the whole clip at once and fails on long 2K clips)
            if out is refined:
                out = refined.clone()
            dev = _dev(out)
            k1 = torch.exp(-torch.tensor([-1.0, 0.0, 1.0], device=dev) ** 2 / (2 * 0.8 ** 2))
            k2 = (k1[:, None] * k1[None, :])
            k2 = (k2 / k2.sum())[None, None].repeat(3, 1, 1, 1)
            for i in range(0, out.shape[0], 4):
                a = out[i:i + 4].to(dev).permute(0, 3, 1, 2).float()
                bl = F.conv2d(F.pad(a, (1, 1, 1, 1), mode="reflect"), k2, groups=3)
                a = (a + float(crisp) * (a - bl)).clamp(0, 1)
                out[i:i + 4] = a.permute(0, 2, 3, 1).to(out.device, out.dtype)
        return (out,)


NODE_CLASS_MAPPINGS = {"MOTAnchorLowFrequencies": MOTAnchorLowFrequencies}
NODE_DISPLAY_NAME_MAPPINGS = {"MOTAnchorLowFrequencies": "MOT Anchor Low Frequencies"}

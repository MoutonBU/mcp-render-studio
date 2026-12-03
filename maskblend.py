"""Keeps everything outside the painted mask exactly as it was: the AI picture is blended over the original only where the mask is, with a soft edge.
Used when the chosen model has no mask input of its own (most local models), so "only change the painted area" always holds."""
import io

from PIL import Image, ImageFilter


def blend(original_png, result_png, mask_png, feather=6):
    """original, result and mask are PNG bytes (mask: white where the brush went). Returns PNG bytes at the original's size."""
    orig = Image.open(io.BytesIO(original_png)).convert("RGB")
    res = Image.open(io.BytesIO(result_png)).convert("RGB")
    mask = Image.open(io.BytesIO(mask_png)).convert("L")
    if res.size != orig.size:
        res = res.resize(orig.size, Image.LANCZOS)            # the model may work at its own size
    if mask.size != orig.size:
        mask = mask.resize(orig.size, Image.BILINEAR)
    mask = mask.point(lambda v: 255 if v > 24 else 0)         # the brush edge is soft already: make the painted area solid first
    if feather:
        mask = mask.filter(ImageFilter.GaussianBlur(feather))  # then soften the join so no hard line shows
    out = Image.composite(res, orig, mask)
    buf = io.BytesIO()
    out.save(buf, "PNG")
    return buf.getvalue()

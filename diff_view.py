"""Show what an edit changed: the new picture with every changed pixel painted pink, plus the share of the picture that changed."""
import os
import tempfile


def changes(a_path, b_path, tol=12):
    """-> (png path, percent changed). Compares the two pictures at the size of the first; fine noise below `tol` counts as unchanged."""
    from PIL import Image
    import numpy as np
    a = Image.open(a_path).convert("RGB")
    b = Image.open(b_path).convert("RGB").resize(a.size)
    A = np.asarray(a).astype("int16")
    B = np.asarray(b).astype("int16")
    d = np.abs(A - B).max(axis=2) > tol
    pct = 100.0 * float(d.mean())
    out = np.asarray(b).copy()
    out[d] = (0.35 * out[d] + 0.65 * np.array([255, 70, 160])).astype("uint8")
    p = os.path.join(tempfile.mkdtemp(), "changes.png")
    Image.fromarray(out).save(p)
    return p, pct

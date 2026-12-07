"""Tiled upscale: a big picture is upscaled in overlapping pieces (tiles), each piece through the full upscale, and the pieces are blended back together with soft seams.
Every tile is smaller, so it needs less memory and the model spends all its detail on that part of the picture. Plain ffmpeg and PIL, nothing extra to install."""
import os

OVERLAP = 128                                  # pixels of overlap between neighbouring tiles at the final size (a multiple of 32)
AUTO_MAX = 3072                                # automatic: pieces only when the final picture is wider or taller than this (a 24 GB card does 2304 wide in one piece, and one piece keeps every person and object whole)
GRIDS = [None, (1, 1), (2, 1), (1, 2), (2, 2), (3, 2), (3, 3)]       # None = automatic; (columns, rows)


def _r32(v):
    return max(32, int(round(v / 32.0)) * 32)


def pick_grid(choice, hi_w, hi_h):
    """(columns, rows) for the final size hi_w x hi_h. choice: index into GRIDS (0 = automatic)."""
    g = GRIDS[choice] if 0 <= choice < len(GRIDS) else None
    if g is None:
        cols = max(1, -(-hi_w // AUTO_MAX))
        rows = max(1, -(-hi_h // AUTO_MAX))
        g = (cols, rows)
    return g


def layout(hi_w, hi_h, cols, rows, ov=OVERLAP):
    """Tiles at the final size: [dict(x, y, w, h, col, row, ox, oy)] in reading order; ox, oy = how many pixels this tile overlaps the one before it (left, above). All sizes are multiples of 32."""
    def axis(total, n):
        if n <= 1:
            return [(0, total)]
        size = min(total, -(-int((total + (n - 1) * ov + n - 1) // n) // 32) * 32)       # rounded UP to the 32 pixel grid so the tiles always cover the whole picture
        step = size - ov
        out = []
        for i in range(n):
            x = min(i * step, total - size)
            out.append((x, size))
        return out
    xs, ys = axis(hi_w, cols), axis(hi_h, rows)
    tiles = []
    for r, (y, h) in enumerate(ys):
        for c, (x, w) in enumerate(xs):
            ox = (xs[c - 1][0] + xs[c - 1][1] - x) if c else 0
            oy = (ys[r - 1][0] + ys[r - 1][1] - y) if r else 0
            tiles.append(dict(x=x, y=y, w=w, h=h, col=c, row=r, ox=max(0, ox), oy=max(0, oy)))
    return tiles


def mask_png(path, w, h, ox, oy):
    """Alpha for a tile: fully opaque, except a soft ramp over the first ox pixels from the left and the first oy pixels from the top (where it lies over the previous tile)."""
    from PIL import Image, ImageChops
    def ramp(n, o):
        row = Image.new("L", (n, 1), 255)
        if o > 0:
            row.putdata([min(255, int(255 * (i + 0.5) / o)) for i in range(n)])
        return row
    hx = ramp(w, ox).resize((w, h), Image.NEAREST)
    vy = ramp(h, oy).transpose(Image.Transpose.ROTATE_270).resize((w, h), Image.NEAREST)          # a column: left to right becomes top to bottom
    m = ImageChops.multiply(hx, vy)
    m.save(path)
    return path


def crop_args(t, hi_w, hi_h, lo_w, lo_h, tile_lo_w, tile_lo_h):
    """ffmpeg -vf crop+scale that cuts this tile out of the (lo_w x lo_h) source and sizes it to the tile's own small size."""
    cx, cy = t["x"] * lo_w / float(hi_w), t["y"] * lo_h / float(hi_h)
    cw, ch = t["w"] * lo_w / float(hi_w), t["h"] * lo_h / float(hi_h)
    return "crop=%d:%d:%d:%d,scale=%d:%d:flags=lanczos" % (round(cw), round(ch), round(cx), round(cy), tile_lo_w, tile_lo_h)


def blend_args(tiles, tile_paths, mask_paths, hi_w, hi_h, audio_src, out):
    """The ffmpeg arguments that put every tile on a canvas at its place, each with its soft mask; the sound comes from audio_src."""
    args = ["-f", "lavfi", "-i", "color=c=black:s=%dx%d:r=24" % (hi_w, hi_h)]
    for p in tile_paths:
        args += ["-i", p]
    for m in mask_paths:
        args += ["-loop", "1", "-framerate", "24", "-i", m]
    args += ["-i", audio_src]
    n = len(tile_paths)
    fc, last = [], "0:v"
    for i, t in enumerate(tiles):
        fc.append("[%d:v]format=gray[m%d]" % (1 + n + i, i))
        fc.append("[%d:v]scale=%d:%d[s%d]" % (1 + i, t["w"], t["h"], i))                       # each piece is exactly its place's size
        fc.append("[s%d][m%d]alphamerge[t%d]" % (i, i, i))
        fc.append("[%s][t%d]overlay=%d:%d:shortest=1:format=auto[o%d]" % (last, i, t["x"], t["y"], i))
        last = "o%d" % i
    fc.append("[%s]format=yuv420p[vout]" % last)
    args += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "%d:a?" % (1 + 2 * n), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out]
    return args

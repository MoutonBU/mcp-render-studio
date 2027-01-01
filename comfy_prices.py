"""ComfyUI's published partner-node price table (docs.comfy.org/tutorials/partner-nodes/pricing), used when the Router
cannot quote a model. Returns credits PER SECOND for a model id, resolution and sound setting, or None if not in the table."""

_MAGI = 16.88                       # all three MAGI-2 models, 1080p fixed; sound and references do not change the price
_NODE = 1.43                        # the newer partner nodes in ComfyUI cost 1.43 times the maker's price; the Router, which this program uses, charges the maker's price

# (model-id substring, {resolution: (mute, sound)})   -- credits per second
# Kling 4.x: ComfyUI's list of 1 January 2027 (node prices), brought back to the maker's price.
# More exact keys come first: "kling-4.0" would also match "kling-4.0-flash".
def _k(**rows):
    return {r.strip("_"): (round(v / _NODE, 2),) * 2 for r, v in rows.items()}


_K45 = _k(_480p=19.91, _1080p=74.23)
_EST = ()
_TABLE = [
    ("kling-4.5", _K45), ("kling-v4.5", _K45), ("kling-4-5", _K45), ("kling-v4-5", _K45),
    ("kling-4.0-flash", _k(_720p=28.36)),
    ("kling-4.0", _k(_720p=47.37, _1080p=70.91, _4k=165.65)),
    ("kling-3.0-turbo", {"720p": (23.63, 23.63), "1080p": (29.54, 29.54)}),
    ("kling-v3-omni", {"720p": (17.72, 23.63), "1080p": (23.63, 29.54), "4k": (88.62, 88.62), "std": (17.72, 23.63), "pro": (23.63, 29.54)}),
    ("kling-v3", {"720p": (17.72, 26.59), "1080p": (23.63, 35.45), "4k": (88.62, 88.62), "std": (17.72, 26.59), "pro": (23.63, 35.45)}),
    ("minimax-h3", {"768p": (18.99, 18.99), "2k": (27.43, 27.43)}),                                    # 0.09 / 0.13 dollars per second, sound included, x 211
    ("veo-3.1-fast", {"720p": (16.88, 21.1), "1080p": (21.1, 25.32), "4k": (52.75, 63.3)}),
    ("happywan-prime", {"480p": (14.35, 14.35), "720p": (29.54, 29.54), "1080p": (59.08, 59.08), "4k": (107.61, 107.61)}),      # Alibaba list: 0.068 / 0.14 / 0.28 / 0.51 dollars per second, sound included, x 211
    ("happywan", {"480p": (10.55, 10.55), "720p": (21.1, 21.1), "1080p": (42.2, 42.2)}),               # Alibaba list: 0.05 / 0.10 / 0.20 dollars per second, sound included, x 211
    ("veo-3.1-lite", {"720p": (6.33, 10.55), "1080p": (10.55, 16.88)}),
    ("veo-3.1", {"720p": (42.2, 84.4), "1080p": (42.2, 84.4), "4k": (84.4, 126.6)}),
]


def is_estimate(mid):
    """True when the price in the table is a third-party figure, not a published ComfyUI price."""
    m = (mid or "").lower()
    return any(k in m for k in _EST)


def per_second(mid, res, sound):
    m = (mid or "").lower()
    if "magi-2-" in m:
        return _MAGI
    if "image" in m:
        return None                      # a picture model: these are prices per second of video
    for key, rows in _TABLE:
        if key in m:
            r = rows.get((res or "").lower())
            if r:
                return r[1] if sound else r[0]
    return None

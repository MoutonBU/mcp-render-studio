"""ComfyUI's published partner-node price table (docs.comfy.org/tutorials/partner-nodes/pricing), used when the Router
cannot quote a model. Returns credits PER SECOND for a model id, resolution and sound setting, or None if not in the table."""

_MAGI = 24.14                       # all three MAGI-2 nodes, 1080p fixed; sound and references do not change the price

# (model-id substring, {resolution: (mute, sound)})   -- credits per second
# Kling 4.5 Preview: Kling has not published an API price (web plans only, 14 Dec 2026). Third-party sites quote 0.014 dollars per second at 480p (draft) and 0.072 at 1080p; x 211 credits a dollar.
# Shown as an unconfirmed estimate until the Router quotes the model itself.
_EST = ("kling-4.5", "kling-v4.5", "kling-4-5", "kling-v4-5")
_TABLE = [
    ("kling-4.5", {"480p": (2.95, 2.95), "1080p": (15.19, 15.19)}),
    ("kling-v4.5", {"480p": (2.95, 2.95), "1080p": (15.19, 15.19)}),
    ("kling-4-5", {"480p": (2.95, 2.95), "1080p": (15.19, 15.19)}),
    ("kling-v4-5", {"480p": (2.95, 2.95), "1080p": (15.19, 15.19)}),
    ("kling-4.0", {"720p": (47.37, 47.37), "1080p": (70.91, 70.91), "4k": (165.65, 165.65)}),
    ("kling-v3", {"720p": (17.72, 26.59), "1080p": (23.63, 35.45), "4k": (88.62, 88.62)}),
    ("veo-3.1-fast", {"720p": (16.88, 21.1), "1080p": (21.1, 25.32), "4k": (52.75, 63.3)}),
    ("happywan-prime", {"480p": (14.35, 14.35), "720p": (29.54, 29.54), "1080p": (59.08, 59.08)}),      # Alibaba list: 0.068 / 0.14 / 0.28 dollars per second, sound included, x 211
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
    if "magi-2-reference" in m:
        return _MAGI                     # the only Magi 2 node the Router cannot quote (text / image to video are 16.88 per second, quoted exactly)
    if "magi-2" in m:
        return 16.88
    for key, rows in _TABLE:
        if key in m:
            r = rows.get((res or "").lower())
            if r:
                return r[1] if sound else r[0]
    return None

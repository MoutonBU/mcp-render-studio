"""MOT Studio's own ComfyUI nodes. Loaded by the engine from custom_nodes/mot_nodes (the program copies this folder in by itself)."""
from .h3_upscale2d import NODE_CLASS_MAPPINGS as _A, NODE_DISPLAY_NAME_MAPPINGS as _B
from .mot_anchor import NODE_CLASS_MAPPINGS as _C, NODE_DISPLAY_NAME_MAPPINGS as _D

NODE_CLASS_MAPPINGS = {**_A, **_C}
NODE_DISPLAY_NAME_MAPPINGS = {**_B, **_D}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]

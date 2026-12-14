"""MOT Studio's own ComfyUI nodes. Loaded by the engine from custom_nodes/mot_nodes (the program copies this folder in by itself)."""
from .h3_upscale2d import NODE_CLASS_MAPPINGS as _A, NODE_DISPLAY_NAME_MAPPINGS as _B
from .mot_anchor import NODE_CLASS_MAPPINGS as _C, NODE_DISPLAY_NAME_MAPPINGS as _D
from .mot_source_match import NODE_CLASS_MAPPINGS as _E, NODE_DISPLAY_NAME_MAPPINGS as _F
from .mot_face import NODE_CLASS_MAPPINGS as _G, NODE_DISPLAY_NAME_MAPPINGS as _H

NODE_CLASS_MAPPINGS = {**_A, **_C, **_E, **_G}
NODE_DISPLAY_NAME_MAPPINGS = {**_B, **_D, **_F, **_H}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]

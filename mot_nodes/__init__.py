"""MOT Studio's own ComfyUI nodes. Loaded by the engine from custom_nodes/mot_nodes (the program copies this folder in by itself)."""
from .h3_upscale2d import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]

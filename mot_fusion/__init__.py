bl_info = {
    "name": "MOT Fusion",
    "author": "MCP Architecture & Interiors",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "location": "3D View > Sidebar > Fusion",
    "description": "3ds Max style create and modify, Houdini style procedural chains and USD assets, in one easy panel (work in progress)",
    "category": "3D View",
}
import importlib
from . import maxmods, proc, usdtools, ui

_mods = (maxmods, proc, usdtools, ui)


def register():
    for m in _mods:
        importlib.reload(m) if getattr(m, "_loaded", False) else None
        m._loaded = True
        m.register()


def unregister():
    for m in reversed(_mods):
        try:
            m.unregister()
        except Exception:
            pass

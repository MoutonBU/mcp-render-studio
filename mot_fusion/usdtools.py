"""USD assets: make them from the selection, keep a library folder, place them, reload them when the file changes on disk."""
import os
import bpy
try:
    from . import mtlxtools
except ImportError:                                     # loaded by itself, outside the add-on
    import mtlxtools
from bpy.props import StringProperty

USD_EXT = (".usd", ".usda", ".usdc", ".usdz")


def library(context=None):
    sc = (context or bpy.context).scene
    return bpy.path.abspath(getattr(sc, "fusion_usd_lib", "") or "")


def list_assets(folder):
    if not folder or not os.path.isdir(folder):
        return []
    return sorted(f for f in os.listdir(folder) if f.lower().endswith(USD_EXT))


def export_selected(path, y_up=True, meters=True):
    """Writes the selected objects as USD. Every material goes in twice: as MaterialX for Karma, Arnold and RenderMan, and as the simple preview surface for viewports and programs without MaterialX."""
    kw = dict(filepath=path, selected_objects_only=True, export_materials=True, generate_preview_surface=True, export_textures_mode="NEW",
              export_uvmaps=True, export_normals=True, use_instancing=True, evaluation_mode="RENDER", generate_materialx_network=True, convert_scene_units="METERS" if meters else "CUSTOM",
              convert_orientation=bool(y_up), export_global_forward_selection="NEGATIVE_Z", export_global_up_selection="Y", relative_paths=True,
              convert_world_material=False, export_lights=False, export_cameras=False)
    known = bpy.ops.wm.usd_export.get_rna_type().properties.keys()          # names differ a little between versions of the engine
    bpy.ops.wm.usd_export(**{k: v for k, v in kw.items() if k in known})
    return path


def has_materialx(path):
    """how many materials of a USD file carry a MaterialX network"""
    try:
        return len(mtlxtools.from_usd(path))
    except Exception:
        return 0


def patterns():
    """the objects that are copied by instancers (one leaf, one twig): they are never shown themselves"""
    r = set()
    for g in bpy.data.node_groups:
        for n in g.nodes:
            if n.bl_idname == "GeometryNodeCollectionInfo" and n.inputs[0].default_value is not None:
                r |= set(n.inputs[0].default_value.all_objects)
    return r


def import_usd(path, collection_name=None):
    """Imports a USD file into its own collection. Returns the collection."""
    name = collection_name or os.path.splitext(os.path.basename(path))[0]
    col = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    layer_col = bpy.context.view_layer.layer_collection.children.get(col.name)
    if layer_col is not None:
        bpy.context.view_layer.active_layer_collection = layer_col
    before, mats = set(bpy.data.objects), set(bpy.data.materials)
    bpy.ops.wm.usd_import(filepath=path, support_scene_instancing=True, import_materials=True, import_usd_preview=True, create_collection=False)
    col["mtlx"] = mtlxtools.dress_usd(path, list(set(bpy.data.materials) - mats))
    keep = patterns()
    for ob in set(bpy.data.objects) - before:
        if ob in keep:                                            # the pattern leaf of an instancer lives in a hidden collection and must stay there, or all its copies vanish
            continue
        for c in list(ob.users_collection):
            if c is not col:
                c.objects.unlink(ob)
        if ob.name not in col.objects:
            col.objects.link(ob)
    col["usd_src"] = path
    col["usd_mtime"] = os.path.getmtime(path)
    return col


def reload_collection(col):
    """Throws away the collection's objects and imports the file again (the file was edited elsewhere)."""
    path = col.get("usd_src", "")
    if not path or not os.path.exists(path):
        return None
    for ob in list(col.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    return import_usd(path, col.name)


def stale(col):
    p = col.get("usd_src", "")
    return bool(p) and os.path.exists(p) and os.path.getmtime(p) > float(col.get("usd_mtime", 0)) + 1


class FUSION_OT_usd_make(bpy.types.Operator):
    bl_idname = "fusion.usd_make"
    bl_label = "Make USD asset from selection"
    bl_options = {"REGISTER", "UNDO"}
    name: StringProperty(default="asset")

    def execute(self, context):
        lib = library(context)
        if not lib:
            self.report({"WARNING"}, "Choose the USD library folder first")
            return {"CANCELLED"}
        if not context.selected_objects:
            self.report({"WARNING"}, "Select what should become the asset")
            return {"CANCELLED"}
        os.makedirs(lib, exist_ok=True)
        export_selected(os.path.join(lib, self.name + ".usdc"))
        self.report({"INFO"}, "Saved %s.usdc" % self.name)
        return {"FINISHED"}


class FUSION_OT_usd_place(bpy.types.Operator):
    bl_idname = "fusion.usd_place"
    bl_label = "Place USD asset"
    bl_options = {"REGISTER", "UNDO"}
    filename: StringProperty()

    def execute(self, context):
        p = os.path.join(library(context), self.filename)
        if not os.path.exists(p):
            return {"CANCELLED"}
        import_usd(p)
        return {"FINISHED"}


class FUSION_OT_usd_reload(bpy.types.Operator):
    bl_idname = "fusion.usd_reload"
    bl_label = "Reload USD assets that changed"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        n = 0
        for col in list(bpy.data.collections):
            if stale(col):
                reload_collection(col)
                n += 1
        self.report({"INFO"}, "%d asset(s) reloaded" % n)
        return {"FINISHED"}


CLASSES = (FUSION_OT_usd_make, FUSION_OT_usd_place, FUSION_OT_usd_reload)


def register():
    bpy.types.Scene.fusion_usd_lib = StringProperty(name="USD library", subtype="DIR_PATH", description="The folder that holds your USD assets")
    bpy.types.Scene.fusion_asset_name = StringProperty(name="Asset name", default="asset")
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
    del bpy.types.Scene.fusion_usd_lib
    del bpy.types.Scene.fusion_asset_name

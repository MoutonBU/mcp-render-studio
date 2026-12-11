"""The Fusion sidebar: four plain panels (Create, Modify, Procedural, USD) and a Q pie menu, in the order of how people work."""
import bpy
from . import maxmods, proc, usdtools

SKIP = {"name", "type", "show_viewport", "show_render", "show_in_editmode", "show_on_cage", "show_expanded", "is_active", "is_override_data", "use_pin_to_last",
        "persistent_uid", "rna_type", "node_group", "show_group_selector"}


def _tab(cls):
    cls.bl_space_type = "VIEW_3D"
    cls.bl_region_type = "UI"
    cls.bl_category = "Fusion"
    return cls


@_tab
class FUSION_PT_create(bpy.types.Panel):
    bl_label = "Create"
    bl_idname = "FUSION_PT_create"

    def draw(self, context):
        col = self.layout.column(align=True)
        grid = col.grid_flow(columns=2, align=True)
        for nm, _op, _kw in maxmods.PRIMS:
            grid.operator("fusion.create", text=nm).kind = nm
        col.separator()
        grid = col.grid_flow(columns=3, align=True)
        for nm in ("Omni", "Spot", "Sun", "Area", "Camera"):
            grid.operator("fusion.create", text=nm).kind = nm


@_tab
class FUSION_PT_modify(bpy.types.Panel):
    bl_label = "Modify"
    bl_idname = "FUSION_PT_modify"

    def draw(self, context):
        lay = self.layout
        ob = context.active_object
        if ob is None:
            lay.label(text="Select an object")
            return
        lay.label(text=ob.name, icon="OBJECT_DATA")
        lay.operator_menu_enum("fusion.pick_max", "name", text="Modifier List", icon="MODIFIER")
        for i, mod in enumerate(ob.modifiers):
            box = lay.box()
            row = box.row(align=True)
            row.prop(mod, "show_viewport", text="")
            row.prop(mod, "name", text="")
            op = row.operator("fusion.mod_move", text="", icon="TRIA_UP")
            op.index, op.direction = i, -1
            op = row.operator("fusion.mod_move", text="", icon="TRIA_DOWN")
            op.index, op.direction = i, 1
            row.operator("fusion.mod_remove", text="", icon="X").index = i
            col = box.column(align=True)
            if mod.type == "NODES":
                I = proc.inputs_of(mod)
                for nm, ident in proc.sockets(mod):
                    if I is not None and hasattr(I, ident):
                        col.prop(getattr(I, ident), "value", text=nm)
                    elif ident in mod.keys():
                        col.prop(mod, '["%s"]' % ident, text=nm)
            else:
                n = 0
                for p in mod.bl_rna.properties:
                    if p.identifier in SKIP or p.is_readonly or p.type in {"COLLECTION"}:
                        continue
                    col.prop(mod, p.identifier)
                    n += 1
                    if n >= 8:
                        break


class FUSION_OT_pick_max(bpy.types.Operator):
    bl_idname = "fusion.pick_max"
    bl_label = "Modifier List"
    bl_options = {"REGISTER", "UNDO"}
    name: bpy.props.EnumProperty(items=[(k, k, v[2]) for k, v in maxmods.MAX.items()])

    def execute(self, context):
        return bpy.ops.fusion.max_modifier(name=self.name)


class FUSION_OT_pick_proc(bpy.types.Operator):
    bl_idname = "fusion.pick_proc"
    bl_label = "Add procedural node"
    bl_options = {"REGISTER", "UNDO"}
    name: bpy.props.EnumProperty(items=[(k, k, v[1]) for k, v in proc.NODES.items()])

    def execute(self, context):
        return bpy.ops.fusion.proc_add(name=self.name)


@_tab
class FUSION_PT_proc(bpy.types.Panel):
    bl_label = "Procedural"
    bl_idname = "FUSION_PT_proc"

    def draw(self, context):
        lay = self.layout
        lay.operator_menu_enum("fusion.pick_proc", "name", text="Add node", icon="NODETREE")
        lay.label(text="Select the object that carries the nodes,")
        lay.label(text="then the object to copy (Scatter, Copy to Points).")
        lay.label(text="The stack under Modify is the network, top to bottom.")


@_tab
class FUSION_PT_usd(bpy.types.Panel):
    bl_label = "USD"
    bl_idname = "FUSION_PT_usd"

    def draw(self, context):
        sc = context.scene
        lay = self.layout
        lay.prop(sc, "fusion_usd_lib", text="Library")
        row = lay.row(align=True)
        row.prop(sc, "fusion_asset_name", text="")
        row.operator("fusion.usd_make", text="Make asset").name = sc.fusion_asset_name
        lay.separator()
        lib = usdtools.library(context)
        files = usdtools.list_assets(lib)
        if not files:
            lay.label(text="No USD files in the library yet")
        for f in files:
            lay.operator("fusion.usd_place", text=f, icon="IMPORT").filename = f
        lay.separator()
        stale = [c.name for c in bpy.data.collections if usdtools.stale(c)]
        if stale:
            lay.label(text="Changed on disk: " + ", ".join(stale[:3]), icon="ERROR")
        lay.operator("fusion.usd_reload", icon="FILE_REFRESH")


class FUSION_MT_pie(bpy.types.Menu):
    bl_label = "Fusion"
    bl_idname = "FUSION_MT_pie"

    def draw(self, context):
        pie = self.layout.menu_pie()
        pie.operator_menu_enum("fusion.pick_max", "name", text="Modifier List", icon="MODIFIER")
        pie.operator_menu_enum("fusion.pick_proc", "name", text="Procedural node", icon="NODETREE")
        pie.operator("fusion.create", text="Box", icon="MESH_CUBE").kind = "Box"
        pie.operator("fusion.usd_reload", text="Reload USD", icon="FILE_REFRESH")


CLASSES = (FUSION_OT_pick_max, FUSION_OT_pick_proc, FUSION_PT_create, FUSION_PT_modify, FUSION_PT_proc, FUSION_PT_usd, FUSION_MT_pie)
_keys = []


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    kc = bpy.context.window_manager.keyconfigs.addon if bpy.context.window_manager else None
    if kc:
        km = kc.keymaps.new(name="3D View", space_type="VIEW_3D")
        kmi = km.keymap_items.new("wm.call_menu_pie", "Q", "PRESS")
        kmi.properties.name = "FUSION_MT_pie"
        _keys.append((km, kmi))


def unregister():
    for km, kmi in _keys:
        km.keymap_items.remove(kmi)
    _keys.clear()
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)

"""3ds Max style: the Create panel and the Modifier List. Every Max modifier name is mapped onto the Blender modifier that does the same job."""
import bpy
from bpy.props import EnumProperty

# Max name -> (Blender modifier type, settings, what it does)
MAX = {
    "Bend": ("SIMPLE_DEFORM", {"deform_method": "BEND", "angle": 0.785398}, "Bends the object round an axis"),
    "Taper": ("SIMPLE_DEFORM", {"deform_method": "TAPER", "factor": 0.5}, "Narrows one end"),
    "Twist": ("SIMPLE_DEFORM", {"deform_method": "TWIST", "angle": 0.785398}, "Twists round an axis"),
    "Stretch": ("SIMPLE_DEFORM", {"deform_method": "STRETCH", "factor": 0.5}, "Stretches and squashes"),
    "Noise": ("DISPLACE", {"strength": 0.2, "_noise": True}, "Random bumps (noise displace)"),
    "Push": ("DISPLACE", {"strength": 0.05, "direction": "NORMAL"}, "Pushes every surface out along its normal"),
    "Shell": ("SOLIDIFY", {"thickness": 0.05, "offset": 1.0}, "Gives a surface a thickness"),
    "TurboSmooth": ("SUBSURF", {"levels": 2, "render_levels": 2}, "Smooths with subdivision"),
    "Symmetry": ("MIRROR", {}, "Mirrors the object across an axis"),
    "Array": ("ARRAY", {"count": 4}, "Repeats the object in a row"),
    "Chamfer": ("BEVEL", {"width": 0.02, "segments": 2}, "Rounds or chamfers edges"),
    "Relax": ("SMOOTH", {"factor": 0.5, "iterations": 5}, "Relaxes the surface"),
    "Optimize": ("DECIMATE", {"ratio": 0.5}, "Reduces the number of faces"),
    "Spherify": ("CAST", {"cast_type": "SPHERE", "factor": 1.0}, "Pulls the shape towards a sphere"),
    "Cylindrify": ("CAST", {"cast_type": "CYLINDER", "factor": 1.0}, "Pulls the shape towards a cylinder"),
    "Wave": ("WAVE", {}, "A moving wave across the surface"),
    "Skin": ("SKIN", {}, "Turns a line of edges into a solid skin"),
    "Boolean": ("BOOLEAN", {"operation": "DIFFERENCE"}, "Cuts with another object (select it too)"),
    "FFD (Lattice)": ("LATTICE", {"_lattice": True}, "Free-form deformation on a lattice box"),
    "Edge Split (Smooth Normals)": ("EDGE_SPLIT", {}, "Hard edges where the angle is sharp"),
    "Weld": ("WELD", {"merge_threshold": 0.001}, "Joins vertices that lie together"),
    "Triangulate": ("TRIANGULATE", {}, "Splits every face into triangles"),
    "Remesh": ("REMESH", {}, "Rebuilds the surface evenly"),
    "Mask Hide": ("MASK", {}, "Hides parts of the object"),
}


def _noise_tex():
    t = bpy.data.textures.get("MOT_noise") or bpy.data.textures.new("MOT_noise", "CLOUDS")
    return t


def _lattice_for(ob):
    from mathutils import Vector
    bb = [Vector(c) for c in ob.bound_box]
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    lat = bpy.data.lattices.new(ob.name + "_ffd")
    lat.points_u = lat.points_v = lat.points_w = 4
    lo_ = ob.matrix_world @ lo
    hi_ = ob.matrix_world @ hi
    lob = bpy.data.objects.new(ob.name + "_FFD", lat)
    (ob.users_collection[0] if ob.users_collection else bpy.context.scene.collection).objects.link(lob)
    lob.location = (lo_ + hi_) / 2
    lob.scale = ((hi_ - lo_).x or 1, (hi_ - lo_).y or 1, (hi_ - lo_).z or 1)
    return lob


def add_max_modifier(ob, name, other=None):
    """Adds the Max modifier `name` to object `ob`; returns the new Blender modifier."""
    typ, st, _doc = MAX[name]
    mod = ob.modifiers.new(name=name, type=typ)
    for k, v in st.items():
        if k == "_noise":
            mod.texture = _noise_tex()
        elif k == "_lattice":
            mod.object = _lattice_for(ob)
        else:
            setattr(mod, k, v)
    if typ == "BOOLEAN" and other is not None:
        mod.object = other
    return mod


class FUSION_OT_max_modifier(bpy.types.Operator):
    bl_idname = "fusion.max_modifier"
    bl_label = "Add modifier"
    bl_description = "Add a 3ds Max style modifier to the selected objects"
    bl_options = {"REGISTER", "UNDO"}
    name: bpy.props.StringProperty(default="Bend")

    def execute(self, context):
        sel = [o for o in context.selected_objects if o.type in {"MESH", "CURVE", "SURFACE", "FONT"}]
        if not sel:
            self.report({"WARNING"}, "Select an object first")
            return {"CANCELLED"}
        act = context.active_object
        other = next((o for o in sel if o is not act), None)
        for ob in sel:
            if ob is other and self.name == "Boolean":
                continue
            add_max_modifier(ob, self.name, other if self.name == "Boolean" else None)
        return {"FINISHED"}


class FUSION_OT_mod_move(bpy.types.Operator):
    bl_idname = "fusion.mod_move"
    bl_label = "Move modifier"
    bl_options = {"REGISTER", "UNDO"}
    index: bpy.props.IntProperty()
    direction: bpy.props.IntProperty(default=-1)

    def execute(self, context):
        ob = context.active_object
        if ob is None:
            return {"CANCELLED"}
        i, j = self.index, self.index + self.direction
        if 0 <= i < len(ob.modifiers) and 0 <= j < len(ob.modifiers):
            ob.modifiers.move(i, j)
        return {"FINISHED"}


class FUSION_OT_mod_remove(bpy.types.Operator):
    bl_idname = "fusion.mod_remove"
    bl_label = "Remove modifier"
    bl_options = {"REGISTER", "UNDO"}
    index: bpy.props.IntProperty()

    def execute(self, context):
        ob = context.active_object
        if ob is not None and 0 <= self.index < len(ob.modifiers):
            ob.modifiers.remove(ob.modifiers[self.index])
        return {"FINISHED"}


# ---- Create panel (Max: Standard Primitives)
PRIMS = [("Box", "primitive_cube_add", {}), ("Sphere", "primitive_uv_sphere_add", {}), ("Cylinder", "primitive_cylinder_add", {}),
         ("Cone", "primitive_cone_add", {}), ("Torus", "primitive_torus_add", {}), ("Plane", "primitive_plane_add", {}),
         ("Geosphere", "primitive_ico_sphere_add", {}), ("Grid", "primitive_grid_add", {})]


class FUSION_OT_create(bpy.types.Operator):
    bl_idname = "fusion.create"
    bl_label = "Create"
    bl_options = {"REGISTER", "UNDO"}
    kind: bpy.props.StringProperty(default="Box")

    def execute(self, context):
        for nm, op, kw in PRIMS:
            if nm == self.kind:
                getattr(bpy.ops.mesh, op)(**kw)
                context.active_object.name = nm
                return {"FINISHED"}
        if self.kind in ("Omni", "Spot", "Sun", "Area"):
            typ = {"Omni": "POINT", "Spot": "SPOT", "Sun": "SUN", "Area": "AREA"}[self.kind]
            bpy.ops.object.light_add(type=typ)
            return {"FINISHED"}
        if self.kind == "Camera":
            bpy.ops.object.camera_add()
            return {"FINISHED"}
        return {"CANCELLED"}


CLASSES = (FUSION_OT_max_modifier, FUSION_OT_mod_move, FUSION_OT_mod_remove, FUSION_OT_create)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)

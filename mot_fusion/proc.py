"""Houdini style: a chain of small procedural nodes (like SOPs) kept as Geometry Nodes groups. Each one is built once, with clear parameter names,
then stacked on an object: the order of the stack is the order of the network."""
import bpy

PREFIX = "MOT_"


def _new_group(name, inputs, outputs=(("Geometry", "NodeSocketGeometry"),)):
    ng = bpy.data.node_groups.new(PREFIX + name, "GeometryNodeTree")
    ng.is_modifier = True
    for nm, typ, *rest in inputs:
        s = ng.interface.new_socket(nm, in_out="INPUT", socket_type=typ)
        if rest:
            d = rest[0]
            if "default" in d:
                s.default_value = d["default"]
            if "min" in d:
                s.min_value = d["min"]
            if "max" in d:
                s.max_value = d["max"]
    for nm, typ in outputs:
        ng.interface.new_socket(nm, in_out="OUTPUT", socket_type=typ)
    gi = ng.nodes.new("NodeGroupInput")
    go = ng.nodes.new("NodeGroupOutput")
    gi.location = (-900, 0)
    go.location = (900, 0)
    return ng, gi, go


def _n(ng, idname, x, y, **props):
    n = ng.nodes.new(idname)
    n.location = (x, y)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def _l(ng, a, b):
    ng.links.new(a, b)


def _in(node, *names):
    for nm in names:
        if nm in node.inputs:
            return node.inputs[nm]
    raise KeyError("%s has no input %s (has %s)" % (node.name, names, [s.name for s in node.inputs]))


def _out(node, *names):
    for nm in names:
        if nm in node.outputs:
            return node.outputs[nm]
    raise KeyError("%s has no output %s (has %s)" % (node.name, names, [s.name for s in node.outputs]))


def build_scatter():
    """Scatter: random points on the surface, each carrying a copy of the Instance."""
    ng, gi, go = _new_group("Scatter", [("Geometry", "NodeSocketGeometry"), ("Instance", "NodeSocketObject"),
                                        ("Density", "NodeSocketFloat", {"default": 5.0, "min": 0.0}), ("Seed", "NodeSocketInt", {"default": 0}),
                                        ("Scale min", "NodeSocketFloat", {"default": 0.8, "min": 0.01}), ("Scale max", "NodeSocketFloat", {"default": 1.2, "min": 0.01}),
                                        ("Random turn", "NodeSocketBool", {"default": True})])
    d = _n(ng, "GeometryNodeDistributePointsOnFaces", -500, 100, distribute_method="RANDOM")
    ins = _n(ng, "GeometryNodeInstanceOnPoints", -100, 100)
    rs = _n(ng, "FunctionNodeRandomValue", -400, -200, data_type="FLOAT")
    rr = _n(ng, "FunctionNodeRandomValue", -400, -450, data_type="FLOAT_VECTOR")
    sw = _n(ng, "GeometryNodeSwitch", -250, -400, input_type="VECTOR")
    comb = _n(ng, "ShaderNodeCombineXYZ", -250, -250)
    _l(ng, gi.outputs["Geometry"], _in(d, "Mesh"))
    _l(ng, gi.outputs["Density"], _in(d, "Density"))
    _l(ng, gi.outputs["Seed"], _in(d, "Seed"))
    _l(ng, _out(d, "Points"), _in(ins, "Points"))
    oi = _n(ng, "GeometryNodeObjectInfo", -500, 400, transform_space="RELATIVE")
    _l(ng, gi.outputs["Instance"], _in(oi, "Object"))
    _l(ng, _out(oi, "Geometry"), _in(ins, "Instance"))
    _l(ng, gi.outputs["Scale min"], _in(rs, "Min"))
    _l(ng, gi.outputs["Scale max"], _in(rs, "Max"))
    _l(ng, gi.outputs["Seed"], _in(rs, "Seed"))
    _l(ng, _out(rs, "Value"), _in(comb, "X"))
    _l(ng, _out(rs, "Value"), _in(comb, "Y"))
    _l(ng, _out(rs, "Value"), _in(comb, "Z"))
    _l(ng, comb.outputs[0], _in(ins, "Scale"))
    rr.inputs["Max"].default_value = (0.0, 0.0, 6.283185)
    rr.inputs["Min"].default_value = (0.0, 0.0, 0.0)
    _l(ng, gi.outputs["Seed"], _in(rr, "Seed"))
    _l(ng, gi.outputs["Random turn"], _in(sw, "Switch"))
    sw.inputs["True"].default_value = (0.0, 0.0, 0.0)
    _l(ng, _out(rr, "Value"), _in(sw, "True"))
    _l(ng, _out(sw, "Output"), _in(ins, "Rotation"))
    _l(ng, _out(ins, "Instances"), go.inputs["Geometry"])
    return ng


def build_copy_to_points():
    ng, gi, go = _new_group("Copy to Points", [("Geometry", "NodeSocketGeometry"), ("Instance", "NodeSocketObject"),
                                               ("Scale", "NodeSocketFloat", {"default": 1.0, "min": 0.001})])
    ins = _n(ng, "GeometryNodeInstanceOnPoints", -100, 0)
    comb = _n(ng, "ShaderNodeCombineXYZ", -300, -200)
    _l(ng, gi.outputs["Geometry"], _in(ins, "Points"))
    oi = _n(ng, "GeometryNodeObjectInfo", -500, 200, transform_space="RELATIVE")
    _l(ng, gi.outputs["Instance"], _in(oi, "Object"))
    _l(ng, _out(oi, "Geometry"), _in(ins, "Instance"))
    for ax in "XYZ":
        _l(ng, gi.outputs["Scale"], comb.inputs[ax])
    _l(ng, comb.outputs[0], _in(ins, "Scale"))
    _l(ng, _out(ins, "Instances"), go.inputs["Geometry"])
    return ng


def build_polyextrude():
    ng, gi, go = _new_group("PolyExtrude", [("Geometry", "NodeSocketGeometry"), ("Distance", "NodeSocketFloat", {"default": 0.3}),
                                            ("Individual", "NodeSocketBool", {"default": True})])
    ex = _n(ng, "GeometryNodeExtrudeMesh", -200, 0, mode="FACES")
    _l(ng, gi.outputs["Geometry"], _in(ex, "Mesh"))
    _l(ng, gi.outputs["Distance"], _in(ex, "Offset Scale"))
    _l(ng, gi.outputs["Individual"], _in(ex, "Individual"))
    _l(ng, _out(ex, "Mesh"), go.inputs["Geometry"])
    return ng


def build_subdivide():
    ng, gi, go = _new_group("Subdivide", [("Geometry", "NodeSocketGeometry"), ("Level", "NodeSocketInt", {"default": 2, "min": 0, "max": 6})])
    sd = _n(ng, "GeometryNodeSubdivisionSurface", -200, 0)
    _l(ng, gi.outputs["Geometry"], _in(sd, "Mesh"))
    _l(ng, gi.outputs["Level"], _in(sd, "Level"))
    _l(ng, _out(sd, "Mesh"), go.inputs["Geometry"])
    return ng


def build_mountain():
    """Mountain: lifts the surface with fractal noise, like the Houdini Mountain SOP."""
    ng, gi, go = _new_group("Mountain", [("Geometry", "NodeSocketGeometry"), ("Height", "NodeSocketFloat", {"default": 1.0}),
                                         ("Element size", "NodeSocketFloat", {"default": 3.0, "min": 0.01}), ("Roughness", "NodeSocketFloat", {"default": 0.5, "min": 0.0, "max": 1.0}),
                                         ("Seed", "NodeSocketFloat", {"default": 0.0})])
    pos = _n(ng, "GeometryNodeInputPosition", -900, -300)
    sub = _n(ng, "ShaderNodeVectorMath", -700, -300, operation="ADD")
    nz = _n(ng, "ShaderNodeTexNoise", -500, -300, noise_dimensions="4D")
    cen = _n(ng, "ShaderNodeMath", -300, -300, operation="SUBTRACT")
    mul = _n(ng, "ShaderNodeMath", -100, -300, operation="MULTIPLY")
    comb = _n(ng, "ShaderNodeCombineXYZ", 100, -300)
    sp = _n(ng, "GeometryNodeSetPosition", 400, 0)
    _l(ng, gi.outputs["Geometry"], _in(sp, "Geometry"))
    _l(ng, pos.outputs[0], nz.inputs["Vector"])
    _l(ng, gi.outputs["Seed"], nz.inputs["W"])
    inv = _n(ng, "ShaderNodeMath", -700, -450, operation="DIVIDE")
    inv.inputs[0].default_value = 1.0
    _l(ng, gi.outputs["Element size"], inv.inputs[1])
    _l(ng, inv.outputs[0], nz.inputs["Scale"])
    _l(ng, gi.outputs["Roughness"], nz.inputs["Roughness"])
    nz.inputs["Detail"].default_value = 6.0
    _l(ng, nz.outputs["Fac"], cen.inputs[0])
    cen.inputs[1].default_value = 0.5
    _l(ng, cen.outputs[0], mul.inputs[0])
    _l(ng, gi.outputs["Height"], mul.inputs[1])
    _l(ng, mul.outputs[0], comb.inputs["Z"])
    _l(ng, comb.outputs[0], _in(sp, "Offset"))
    _l(ng, sp.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def build_array():
    """Linear array of copies (Max Array / Houdini copy with an offset)."""
    ng, gi, go = _new_group("Array", [("Geometry", "NodeSocketGeometry"), ("Count", "NodeSocketInt", {"default": 5, "min": 1}),
                                      ("Offset", "NodeSocketVector", {"default": (2.0, 0.0, 0.0)})])
    line = _n(ng, "GeometryNodeMeshLine", -500, -200, mode="OFFSET")
    ins = _n(ng, "GeometryNodeInstanceOnPoints", -200, 0)
    real = _n(ng, "GeometryNodeRealizeInstances", 100, 0)
    _l(ng, gi.outputs["Count"], _in(line, "Count"))
    _l(ng, gi.outputs["Offset"], _in(line, "Offset"))
    _l(ng, _out(line, "Mesh"), _in(ins, "Points"))
    _l(ng, gi.outputs["Geometry"], _in(ins, "Instance"))
    _l(ng, _out(ins, "Instances"), _in(real, "Geometry"))
    _l(ng, _out(real, "Geometry"), go.inputs["Geometry"])
    return ng


def build_transform():
    ng, gi, go = _new_group("Transform", [("Geometry", "NodeSocketGeometry"), ("Move", "NodeSocketVector"), ("Rotate", "NodeSocketVector", {"default": (0.0, 0.0, 0.0)}),
                                          ("Scale", "NodeSocketVector", {"default": (1.0, 1.0, 1.0)})])
    tr = _n(ng, "GeometryNodeTransform", -100, 0)
    _l(ng, gi.outputs["Geometry"], _in(tr, "Geometry"))
    _l(ng, gi.outputs["Move"], _in(tr, "Translation"))
    _l(ng, gi.outputs["Rotate"], _in(tr, "Rotation"))
    _l(ng, gi.outputs["Scale"], _in(tr, "Scale"))
    _l(ng, _out(tr, "Geometry"), go.inputs["Geometry"])
    return ng


def build_resample():
    ng, gi, go = _new_group("Resample", [("Geometry", "NodeSocketGeometry"), ("Count", "NodeSocketInt", {"default": 32, "min": 2})])
    rs = _n(ng, "GeometryNodeResampleCurve", -100, 0)
    _l(ng, gi.outputs["Geometry"], _in(rs, "Curve"))
    _l(ng, gi.outputs["Count"], _in(rs, "Count"))
    _l(ng, _out(rs, "Curve"), go.inputs["Geometry"])
    return ng


def build_blast_flat():
    """Blast: deletes the faces that point more than the chosen angle away from up (roofs and floors stay, walls go, or the other way round)."""
    ng, gi, go = _new_group("Blast by Normal", [("Geometry", "NodeSocketGeometry"), ("Keep up-facing", "NodeSocketBool", {"default": True}),
                                                ("Angle", "NodeSocketFloat", {"default": 0.785398, "min": 0.0, "max": 3.14159})])
    nrm = _n(ng, "GeometryNodeInputNormal", -700, -200)
    dot = _n(ng, "ShaderNodeVectorMath", -500, -200, operation="DOT_PRODUCT")
    dot.inputs[1].default_value = (0.0, 0.0, 1.0)
    cosn = _n(ng, "ShaderNodeMath", -500, -400, operation="COSINE")
    gt = _n(ng, "FunctionNodeCompare", -300, -200, data_type="FLOAT", operation="GREATER_THAN")
    inv = _n(ng, "FunctionNodeBooleanMath", -100, -200, operation="XOR")
    dl = _n(ng, "GeometryNodeDeleteGeometry", 200, 0, domain="FACE")
    _l(ng, nrm.outputs[0], dot.inputs[0])
    _l(ng, gi.outputs["Angle"], cosn.inputs[0])
    _l(ng, dot.outputs["Value"], gt.inputs["A"])
    _l(ng, cosn.outputs[0], gt.inputs["B"])
    _l(ng, gt.outputs["Result"], inv.inputs[0])
    _l(ng, gi.outputs["Keep up-facing"], inv.inputs[1])
    _l(ng, gi.outputs["Geometry"], _in(dl, "Geometry"))
    _l(ng, inv.outputs[0], _in(dl, "Selection"))
    _l(ng, _out(dl, "Geometry"), go.inputs["Geometry"])
    return ng


NODES = {          # name -> (builder, one-line help)
    "Scatter": (build_scatter, "Random copies of an object over a surface (Instance socket)"),
    "Copy to Points": (build_copy_to_points, "Puts a copy of an object on every point"),
    "PolyExtrude": (build_polyextrude, "Extrudes every face"),
    "Subdivide": (build_subdivide, "Smooths with subdivision"),
    "Mountain": (build_mountain, "Fractal noise lifts the surface into hills"),
    "Array": (build_array, "Linear row of copies"),
    "Transform": (build_transform, "Move, rotate, scale"),
    "Resample": (build_resample, "Evenly spaced points on a curve"),
    "Blast by Normal": (build_blast_flat, "Keeps (or removes) faces by the way they face"),
}


def inputs_of(mod):
    """Where a modifier keeps its parameters: Blender 5 has mod.properties.inputs.<id>.value, older versions use id properties on the modifier."""
    p = getattr(mod, "properties", None)
    return getattr(p, "inputs", None) if p is not None else None


def set_input(mod, ident, value):
    I = inputs_of(mod)
    if I is not None and hasattr(I, ident):
        getattr(I, ident).value = value
    else:
        mod[ident] = value


def get_input(mod, ident):
    I = inputs_of(mod)
    if I is not None and hasattr(I, ident):
        return getattr(I, ident).value
    return mod[ident]


def has_input(mod, ident):
    I = inputs_of(mod)
    return hasattr(I, ident) if I is not None else ident in mod.keys()


def get_group(name):
    g = bpy.data.node_groups.get(PREFIX + name)
    return g if g is not None else NODES[name][0]()


def add_node(ob, name, instance=None):
    """Stacks the procedural node `name` on object `ob`. Returns the modifier."""
    g = get_group(name)
    mod = ob.modifiers.new(name=name, type="NODES")
    mod.node_group = g
    if instance is not None:
        for it in g.interface.items_tree:
            if getattr(it, "in_out", "") == "INPUT" and it.name == "Instance":
                set_input(mod, it.identifier, instance)
                try:
                    instance.hide_set(True)                        # the source copy stays out of the way
                except Exception:
                    pass
    return mod


def sockets(mod):
    """The parameters of a procedural node: (name, id) for every input but the geometry."""
    g = mod.node_group
    out = []
    if g is None:
        return out
    for it in g.interface.items_tree:
        if getattr(it, "item_type", "") == "SOCKET" and it.in_out == "INPUT" and it.socket_type != "NodeSocketGeometry":
            out.append((it.name, it.identifier))
    return out


class FUSION_OT_proc_add(bpy.types.Operator):
    bl_idname = "fusion.proc_add"
    bl_label = "Add procedural node"
    bl_description = "Add a Houdini style procedural node to the selected objects"
    bl_options = {"REGISTER", "UNDO"}
    name: bpy.props.StringProperty(default="Scatter")

    def execute(self, context):
        sel = [o for o in context.selected_objects if o.type in {"MESH", "CURVE"}]
        if not sel:
            self.report({"WARNING"}, "Select an object first")
            return {"CANCELLED"}
        act = context.active_object
        other = next((o for o in sel if o is not act), None)
        targets = [act] if (other is not None and act in sel) else sel
        for ob in targets:
            add_node(ob, self.name, other)
        return {"FINISHED"}


CLASSES = (FUSION_OT_proc_add,)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)

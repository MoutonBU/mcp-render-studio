"""The settings of every MOT Forge modifier and procedural node, as plain data (no Blender needed to read this file).
MOT Forge draws its Modify panel from it and the hidden Blender engine applies it, so both always agree."""


def P(key, label, typ="float", default=0.0, lo=None, hi=None, attr=None, deg=False, items=None, step=None):
    return dict(key=key, label=label, type=typ, default=default, lo=lo, hi=hi, attr=attr or key, deg=deg, items=items, step=step)


AX = ["X", "Y", "Z"]

# Max style modifiers: name -> (one-line help, settings)
MODS = {
    "Bend": ("Bends the shape round an axis", [P("angle", "Angle", "float", 45.0, -360, 360, deg=True), P("axis", "Axis", "enum", "Z", items=AX, attr="deform_axis")]),
    "Taper": ("Narrows one end", [P("factor", "Amount", "float", 0.5, -3, 3, step=0.05), P("axis", "Axis", "enum", "Z", items=AX, attr="deform_axis")]),
    "Twist": ("Twists the shape round an axis", [P("angle", "Angle", "float", 45.0, -720, 720, deg=True), P("axis", "Axis", "enum", "Z", items=AX, attr="deform_axis")]),
    "Stretch": ("Stretches and squashes", [P("factor", "Amount", "float", 0.5, -3, 3, step=0.05), P("axis", "Axis", "enum", "Z", items=AX, attr="deform_axis")]),
    "Noise": ("Random bumps over the surface", [P("strength", "Strength", "float", 0.2, -10, 10, step=0.05), P("size", "Size", "float", 0.5, 0.01, 50, attr="tex:noise_scale")]),
    "Push": ("Pushes every surface out (or in)", [P("strength", "Distance", "float", 0.05, -10, 10, step=0.01)]),
    "Shell": ("Gives a surface thickness", [P("thickness", "Thickness", "float", 0.05, -5, 5, step=0.01), P("offset", "Side", "float", 1.0, -1, 1, step=0.1)]),
    "TurboSmooth": ("Smooths with subdivision", [P("levels", "Levels", "int", 2, 0, 5, attr="levels")]),
    "Symmetry": ("Mirrors across an axis", [P("x", "Mirror X", "bool", True, attr="use_axis.0"), P("y", "Mirror Y", "bool", False, attr="use_axis.1"), P("z", "Mirror Z", "bool", False, attr="use_axis.2")]),
    "Array": ("Repeats the shape in a row", [P("count", "Copies", "int", 4, 1, 200, attr="count"), P("dx", "Gap X", "float", 1.1, -20, 20, attr="relative_offset_displace.0", step=0.1),
                                              P("dy", "Gap Y", "float", 0.0, -20, 20, attr="relative_offset_displace.1", step=0.1), P("dz", "Gap Z", "float", 0.0, -20, 20, attr="relative_offset_displace.2", step=0.1)]),
    "Chamfer": ("Rounds or chamfers the edges", [P("width", "Size", "float", 0.05, 0, 5, step=0.01), P("segments", "Steps", "int", 2, 1, 12)]),
    "Relax": ("Relaxes and evens out the surface", [P("factor", "Amount", "float", 0.5, 0, 2, step=0.1), P("iterations", "Repeats", "int", 5, 1, 100)]),
    "Optimize": ("Reduces the number of faces", [P("ratio", "Keep", "float", 0.5, 0.01, 1, attr="ratio", step=0.05)]),
    "Spherify": ("Pulls the shape towards a ball", [P("factor", "Amount", "float", 1.0, -1, 1, step=0.1)]),
    "Cylindrify": ("Pulls the shape towards a cylinder", [P("factor", "Amount", "float", 1.0, -1, 1, step=0.1)]),
    "Wave": ("A wave across the surface", [P("height", "Height", "float", 0.3, -10, 10, step=0.05), P("width", "Wave length", "float", 1.5, 0.05, 50, step=0.1)]),
    "Boolean": ("Cuts with, or joins, another shape", [P("operation", "Mode", "enum", "DIFFERENCE", items=["DIFFERENCE", "UNION", "INTERSECT"]), P("object", "With shape", "object", "")]),
    "Edge Split": ("Hard edges where the angle is sharp", [P("split_angle", "Angle", "float", 30.0, 0, 180, deg=True)]),
    "Weld": ("Joins points that lie together", [P("merge_threshold", "Distance", "float", 0.001, 0, 1, step=0.001)]),
    "Triangulate": ("Splits every face into triangles", []),
    "Remesh": ("Rebuilds the surface evenly", [P("voxel_size", "Detail", "float", 0.1, 0.01, 5, step=0.01)]),
}

# Houdini style procedural nodes: name -> (one-line help, settings). Setting keys are the socket names inside the Blender node groups.
NODES = {
    "Scatter": ("Random copies of a shape over a surface", [P("Instance", "Shape to scatter", "object", ""), P("Density", "Density", "float", 5.0, 0, 1000, step=0.5), P("Seed", "Seed", "int", 0, -9999, 9999),
                                                           P("Scale min", "Smallest", "float", 0.8, 0.01, 50, step=0.05), P("Scale max", "Biggest", "float", 1.2, 0.01, 50, step=0.05), P("Random turn", "Random turn", "bool", True)]),
    "Copy to Points": ("A copy of a shape on every point", [P("Instance", "Shape to copy", "object", ""), P("Scale", "Scale", "float", 1.0, 0.001, 50, step=0.1)]),
    "PolyExtrude": ("Extrudes every face", [P("Distance", "Distance", "float", 0.3, -50, 50, step=0.05), P("Individual", "Each face alone", "bool", True)]),
    "Subdivide": ("Smooths with subdivision", [P("Level", "Level", "int", 2, 0, 6)]),
    "Mountain": ("Fractal noise lifts the surface into hills", [P("Height", "Height", "float", 1.0, -50, 50, step=0.1), P("Element size", "Hill size", "float", 3.0, 0.01, 100, step=0.1),
                                                              P("Roughness", "Roughness", "float", 0.5, 0, 1, step=0.05), P("Seed", "Seed", "float", 0.0, -999, 999, step=0.5)]),
    "Array": ("A row of copies", [P("Count", "Copies", "int", 5, 1, 500), P("Offset", "Step", "vec", [2.0, 0.0, 0.0], -100, 100)]),
    "Transform": ("Move, turn and scale the result", [P("Move", "Move", "vec", [0.0, 0.0, 0.0], -1000, 1000), P("Rotate", "Turn", "vec", [0.0, 0.0, 0.0], -360, 360, deg=True), P("Scale", "Scale", "vec", [1.0, 1.0, 1.0], 0.001, 1000)]),
    "Blast by Normal": ("Keeps or removes faces by the way they face", [P("Keep up-facing", "Keep up-facing", "bool", True), P("Angle", "Angle", "float", 45.0, 0, 180, deg=True)]),
}

LIGHTS = {
    "Sun": [P("energy", "Strength", "float", 3.0, 0, 100, step=0.5), P("height", "Sun height (deg)", "float", 45.0, 1, 90, step=1), P("direction", "Sun direction (deg)", "float", 135.0, -360, 360, step=5)],
    "Light": [P("energy", "Power (W)", "float", 1000.0, 0, 100000, step=100), P("radius", "Size", "float", 0.2, 0, 20, step=0.1)],
    "Spot": [P("energy", "Power (W)", "float", 1500.0, 0, 100000, step=100), P("angle", "Cone (deg)", "float", 45.0, 1, 170, step=5), P("tx", "Aim X", "float", 0.0, -1000, 1000),
             P("ty", "Aim Y", "float", 0.0, -1000, 1000), P("tz", "Aim Z", "float", 0.0, -1000, 1000)],
    "Camera": [P("lens", "Lens (mm)", "float", 35.0, 8, 300, step=1), P("tx", "Aim X", "float", 0.0, -1000, 1000), P("ty", "Aim Y", "float", 0.0, -1000, 1000), P("tz", "Aim Z", "float", 0.5, -1000, 1000)],
}


def defaults(spec):
    out = {}
    for p in spec:
        d = p["default"]
        out[p["key"]] = list(d) if isinstance(d, list) else d
    return out

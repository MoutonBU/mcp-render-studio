"""The hidden engine of MOT Forge: Blender in the background, reading one JSON command per line on stdin and answering one line per command on stdout.
Every answer line starts with 'MOTJ ' so Blender's own chatter is ignored. Geometry goes back as base64 float32 / int32 arrays.
Run as:  blender -b --factory-startup --python engine_server.py"""
import base64
import json
import math
import os
import sys
import traceback

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from mot_fusion import maxmods, proc, usdtools, usdsave, mtlxtools, params          # noqa: E402

OUT = sys.__stdout__


def say(obj):
    OUT.write("MOTJ " + json.dumps(obj) + "\n")
    OUT.flush()


def enc(a, dt):
    return base64.b64encode(np.ascontiguousarray(a, dtype=dt).tobytes()).decode("ascii")


# ------------------------------------------------------------------ scene building
def wipe():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.lattices, bpy.data.lights, bpy.data.cameras, bpy.data.materials):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)
    for c in list(bpy.data.collections):                    # what an imported plant left behind: its hidden pattern leaves and their instancers
        bpy.data.collections.remove(c)
    for g in list(bpy.data.node_groups):
        if g.users == 0 and g.name.startswith("Instances"):
            bpy.data.node_groups.remove(g)
    for c in list(getattr(bpy.data, "pointclouds", [])):
        if c.users == 0:
            bpy.data.pointclouds.remove(c)


def set_attr(mod, spec, value):
    attr = spec["attr"]
    if spec.get("deg"):
        value = math.radians(float(value))
    if attr.startswith("tex:"):
        setattr(mod.texture, attr[4:], float(value))
        return
    if "." in attr:
        a, i = attr.rsplit(".", 1)
        getattr(mod, a)[int(i)] = value
        return
    setattr(mod, attr, value)


def make_mesh(sp, name):
    v = np.asarray(sp["base"]["v"], float) * np.asarray(sp["size"], float)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(x) for x in v], [], [tuple(f) for f in sp["base"]["f"]])
    me.update()
    return me


def add_auto(ob, m, objs):
    """a modifier found by the catalog (new in the engine): its Blender type id is in m["bl"], settings are keyed by the property names"""
    mod = ob.modifiers.new(name=m["name"], type=m["bl"])
    for k, v in m.get("params", {}).items():
        try:
            pr = mod.bl_rna.properties[k]
            if pr.type == "POINTER":
                v = objs.get(v)
                if v is None:
                    continue
            elif pr.subtype in ("ANGLE", "EULER") or getattr(pr, "unit", "") == "ROTATION":
                v = [math.radians(x) for x in v] if isinstance(v, (list, tuple)) else math.radians(float(v))
            elif isinstance(v, list):
                v = tuple(v)
            setattr(mod, k, v)
        except Exception:
            pass
    return mod


SKIP_TYPES = {"NODES", "CLOTH", "COLLISION", "DYNAMIC_PAINT", "EXPLODE", "FLUID", "OCEAN", "PARTICLE_INSTANCE", "PARTICLE_SYSTEM", "SOFT_BODY", "SURFACE", "HOOK", "ARMATURE", "LATTICE", "CURVE",
              "MESH_CACHE", "MESH_SEQUENCE_CACHE", "USD_MESH_CACHE", "MESH_DEFORM", "SURFACE_DEFORM", "CORRECTIVE_SMOOTH_BIND", "SKIN", "MULTIRES", "VOLUME_DISPLACE", "VOLUME_TO_MESH", "WARP", "UV_PROJECT",
              "UV_WARP", "DATA_TRANSFER", "NORMAL_EDIT", "WEIGHTED_NORMAL", "VERTEX_WEIGHT_EDIT", "VERTEX_WEIGHT_MIX", "VERTEX_WEIGHT_PROXIMITY", "LAPLACIANDEFORM", "MESH_TO_VOLUME", "GREASE_PENCIL"}
SKIP_PROPS = {"name", "type", "persistent_uid", "show_viewport", "show_render", "show_in_editmode", "show_on_cage", "show_expanded", "use_pin_to_last", "is_override_data", "is_active", "is_override_data"}


def cmd_catalog(msg):
    """list every modifier this engine can add to a mesh, with its settings, so the Modifier List always matches the engine in use"""
    known = {v[0] for v in maxmods.MAX.values()}
    wipe()
    me = bpy.data.meshes.new("cat")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("cat", me)
    bpy.context.scene.collection.objects.link(ob)
    items = bpy.types.Modifier.bl_rna.properties["type"].enum_items
    out = {}
    for it in items:
        t = it.identifier
        if t in SKIP_TYPES or t in known:
            continue
        try:
            mod = ob.modifiers.new(name="t", type=t)
        except Exception:
            continue
        if mod is None:
            continue
        specs = []
        for pr in mod.bl_rna.properties:
            k = pr.identifier
            if k in SKIP_PROPS or pr.is_readonly or pr.is_hidden or k.startswith(("show_", "is_")):
                continue
            d = {"key": k, "label": pr.name or k, "attr": k, "deg": False, "items": None, "step": None, "lo": None, "hi": None}
            try:
                val = getattr(mod, k)
                if pr.type == "FLOAT" and pr.array_length == 0:
                    ang = pr.subtype == "ANGLE"
                    d.update(type="float", default=math.degrees(val) if ang else float(val), deg=ang, lo=math.degrees(pr.hard_min) if ang else pr.hard_min, hi=math.degrees(pr.hard_max) if ang else pr.hard_max, step=0.1)
                elif pr.type == "FLOAT" and pr.array_length == 3:
                    ang = pr.subtype in ("EULER", "ANGLE")
                    d.update(type="vec", default=[math.degrees(x) if ang else float(x) for x in val], deg=ang, lo=-1000.0, hi=1000.0)
                elif pr.type == "INT" and pr.array_length == 0:
                    d.update(type="int", default=int(val), lo=pr.hard_min, hi=pr.hard_max)
                elif pr.type == "BOOLEAN" and pr.array_length == 0:
                    d.update(type="bool", default=bool(val))
                elif pr.type == "ENUM" and not pr.is_enum_flag:
                    d.update(type="enum", default=str(val), items=[e.identifier for e in pr.enum_items])
                elif pr.type == "POINTER" and pr.fixed_type is not None and pr.fixed_type.identifier == "Object":
                    d.update(type="object", default="")
                else:
                    continue
            except Exception:
                continue
            specs.append(d)
        label = mod.bl_rna.name.replace(" Modifier", "")
        out[label] = {"bl": t, "doc": it.description or label, "params": specs}
        ob.modifiers.remove(mod)
    return {"catalog": out, "engine": bpy.app.version_string}


LAST_SEL = {}
LAST_P = {}


def _elems(bm, mode, ids):
    seq = {"vertex": bm.verts, "edge": bm.edges, "face": bm.faces}[mode]
    seq.ensure_lookup_table()
    return [seq[i] for i in ids if 0 <= i < len(seq)]


def _verts_of(mode, els):
    vs = set()
    for x in els:
        if mode == "vertex":
            vs.add(x)
        else:
            vs.update(x.verts)
    return list(vs)


def _center(vs):
    from mathutils import Vector
    return sum((v.co for v in vs), Vector()) / max(1, len(vs))


def apply_edit(ob, ops, name):
    """Edit Poly: bake what the modifiers before it made into a plain mesh, then run its operations one after another with bmesh.
    Selections are lists of point / edge / face numbers of the mesh as it was before that operation."""
    import bmesh
    from mathutils import Vector
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bm = bmesh.new()
    bm.from_mesh(me)
    sel = ("face", [])
    for op in ops:
        mode, ids, kind = op.get("mode", "face"), op.get("ids", []), op["op"]
        els = _elems(bm, mode, ids)
        if not els:
            continue
        sel = (mode, [])
        if kind == "move":
            bmesh.ops.translate(bm, vec=Vector(op.get("delta", (0, 0, 0))), verts=_verts_of(mode, els))
            sel = (mode, list(ids))
        elif kind == "scale":
            vs = _verts_of(mode, els)
            bmesh.ops.scale(bm, vec=Vector((op.get("factor", 1.0),) * 3), space=__import__("mathutils").Matrix.Translation(-_center(vs)), verts=vs)
            sel = (mode, list(ids))
        elif kind == "extrude" and mode == "face":
            if op.get("individual"):
                r = bmesh.ops.extrude_discrete_faces(bm, faces=els)
                for f in r["faces"]:
                    bmesh.ops.translate(bm, vec=f.normal * op.get("amount", 0.2), verts=list(f.verts))
                new = list(r["faces"])
            else:
                nrm = sum((f.normal for f in els), Vector())
                nrm = nrm.normalized() if nrm.length > 1e-9 else Vector((0, 0, 1))
                r = bmesh.ops.extrude_face_region(bm, geom=els)
                bmesh.ops.translate(bm, vec=nrm * op.get("amount", 0.2), verts=[x for x in r["geom"] if isinstance(x, bmesh.types.BMVert)])
                new = [x for x in r["geom"] if isinstance(x, bmesh.types.BMFace)]
                bmesh.ops.delete(bm, geom=els, context="FACES_ONLY")
            bm.faces.index_update()
            sel = ("face", [f.index for f in new if f.is_valid])
        elif kind == "extrude" and mode == "edge":
            r = bmesh.ops.extrude_edge_only(bm, edges=els)
            vs = [x for x in r["geom"] if isinstance(x, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, vec=Vector(op.get("dir", (0, 0, op.get("amount", 0.2)))), verts=vs)
            bm.edges.index_update()
            sel = ("edge", [x.index for x in r["geom"] if isinstance(x, bmesh.types.BMEdge) and x.is_valid and all(v in vs for v in x.verts)])
        elif kind == "inset" and mode == "face":
            r = bmesh.ops.inset_region(bm, faces=els, thickness=op.get("thickness", 0.1), depth=op.get("depth", 0.0), use_even_offset=True)
            bm.faces.index_update()
            sel = ("face", [f.index for f in els if f.is_valid])
        elif kind == "bevel" and mode in ("edge", "vertex"):
            r = bmesh.ops.bevel(bm, geom=els, offset=op.get("width", 0.05), segments=int(op.get("segments", 2)), affect="EDGES" if mode == "edge" else "VERTICES")
            bm.faces.index_update()
            sel = ("face", [f.index for f in r["faces"] if f.is_valid])
        elif kind == "delete":
            bmesh.ops.delete(bm, geom=els, context={"vertex": "VERTS", "edge": "EDGES", "face": "FACES"}[mode])
            sel = (mode, [])
        elif kind == "subdivide" and mode in ("edge", "face"):
            ed = els if mode == "edge" else list({e for f in els for e in f.edges})
            bmesh.ops.subdivide_edges(bm, edges=ed, cuts=int(op.get("cuts", 1)), use_grid_fill=True)
            sel = (mode, [])
        elif kind == "flip" and mode == "face":
            bmesh.ops.reverse_faces(bm, faces=els)
            sel = (mode, list(ids))
        elif kind == "weld" and mode == "vertex":
            bmesh.ops.pointmerge(bm, verts=els, merge_co=_center(els))
            sel = (mode, [])
        for seq in (bm.verts, bm.edges, bm.faces):
            seq.index_update()
            seq.ensure_lookup_table()
    bm.to_mesh(me)
    bm.free()
    LAST_SEL[name] = {"mode": sel[0], "ids": sel[1]}
    if old.users == 0:
        bpy.data.meshes.remove(old)


def add_mods(ob, sp, objs):
    for m in sp.get("mods", []):
        if not m.get("on", True):
            continue
        name, vals = m["name"], m.get("params", {})
        if m["type"] == "edit":
            apply_edit(ob, m.get("ops", []), sp["name"])
            continue
        if m["type"] == "auto":
            add_auto(ob, m, objs)
            continue
        if m["type"] == "max":
            spec = {p["key"]: p for p in params.MODS[name][1]}
            other = objs.get(vals.get("object")) if name == "Boolean" else None
            if name == "Boolean" and other is None:
                continue
            mod = maxmods.add_max_modifier(ob, name, other)
            for k, v in vals.items():
                if k == "object" or k not in spec:
                    continue
                try:
                    set_attr(mod, spec[k], v)
                except Exception:
                    pass
            if name == "TurboSmooth":
                mod.render_levels = mod.levels
            if name == "Remesh":
                mod.mode = "VOXEL"
        else:
            spec = {p["key"]: p for p in params.NODES[name][1]}
            inst = objs.get(vals.get("Instance")) if "Instance" in vals else None
            if "Instance" in vals and inst is None:
                continue
            mod = proc.add_node(ob, name, inst)
            ids = {n: i for n, i in proc.sockets(mod)}
            for k, v in vals.items():
                if k == "Instance" or k not in ids or k not in spec:
                    continue
                if spec[k].get("deg"):
                    v = [math.radians(x) for x in v] if isinstance(v, (list, tuple)) else math.radians(float(v))
                try:
                    proc.set_input(mod, ids[k], tuple(v) if isinstance(v, list) else v)
                except Exception:
                    pass


def material_for(color, mat=None):
    """a surface: colour plus roughness, metallic, glass, glow and an optional picture (mapped in a box shape, so it needs no UV layout)"""
    import hashlib
    mat = mat or {}
    key = "MOT_%02x%02x%02x_%s" % (int(color[0]), int(color[1]), int(color[2]), hashlib.md5(json.dumps(mat, sort_keys=True).encode()).hexdigest()[:8])
    m = bpy.data.materials.get(key)
    if m is None and mat.get("mtlx") and os.path.exists(mat["mtlx"]):          # a material from a .mtlx file
        return mtlxtools.load(mat["mtlx"], mat.get("mtlx_name") or None)
    if m is None:
        m = bpy.data.materials.new(key)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes.get("Principled BSDF")
        if b is not None:
            col = (color[0] / 255.0, color[1] / 255.0, color[2] / 255.0, 1.0)
            b.inputs["Base Color"].default_value = col
            b.inputs["Roughness"].default_value = float(mat.get("rough", 0.55))
            b.inputs["Metallic"].default_value = float(mat.get("metal", 0.0))
            for k, v in (("Transmission Weight", float(mat.get("glass", 0.0))), ("Emission Strength", float(mat.get("glow", 0.0)))):
                try:
                    b.inputs[k].default_value = v
                except Exception:
                    pass
            try:
                b.inputs["Emission Color"].default_value = col
            except Exception:
                pass
            tex = mat.get("tex", "")
            if tex and os.path.exists(tex):
                try:
                    tc = nt.nodes.new("ShaderNodeTexCoord")
                    mp = nt.nodes.new("ShaderNodeMapping")
                    s = 1.0 / max(0.01, float(mat.get("tex_scale", 1.0)))
                    mp.inputs["Scale"].default_value = (s, s, s)
                    im = nt.nodes.new("ShaderNodeTexImage")
                    im.image = bpy.data.images.load(tex)
                    im.projection = "BOX"
                    im.projection_blend = 0.2
                    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
                    nt.links.new(mp.outputs["Vector"], im.inputs["Vector"])
                    nt.links.new(im.outputs["Color"], b.inputs["Base Color"])
                except Exception:
                    pass
    return m


def box_uv(ob):
    """a shape without its own unwrapping gets one, laid on from the six sides, one repeat for each metre: pictures of MaterialX materials need it"""
    me = ob.data
    if ob.type != "MESH" or not len(me.polygons) or len(me.uv_layers):
        return
    n = len(me.loops)
    vi, co, nr, tot = np.empty(n, np.int32), np.empty(len(me.vertices) * 3, np.float32), np.empty(len(me.polygons) * 3, np.float32), np.empty(len(me.polygons), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    me.vertices.foreach_get("co", co)
    me.polygons.foreach_get("normal", nr)
    me.polygons.foreach_get("loop_total", tot)
    p, nr = co.reshape(-1, 3)[vi], np.repeat(nr.reshape(-1, 3), tot, axis=0)
    ax, r = np.abs(nr).argmax(1), np.arange(n)
    sg = np.where(nr[r, ax] < 0, -1.0, 1.0)
    u = np.where(ax == 0, p[:, 1] * sg, np.where(ax == 1, -p[:, 0] * sg, p[:, 0]))
    w = np.where(ax == 2, p[:, 1] * sg, p[:, 2])
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.stack([u, w], 1).astype(np.float32).ravel())


MODEL_EXT = (".obj", ".fbx", ".glb", ".gltf", ".stl", ".ply", ".usd", ".usda", ".usdc", ".usdz")


def import_model(path, name, up="Y"):
    """reads a model file (ArchiCAD export: OBJ, FBX, glTF; also STL, PLY, USD) and returns its objects"""
    ext = os.path.splitext(path)[1].lower()
    before = set(bpy.data.objects)
    if ext.startswith(".usd"):
        col = usdtools.import_usd(path, "usd_" + name)
        return [o for o in col.objects]
    ops = {".obj": ("wm", "obj_import"), ".fbx": ("wm", "fbx_import"), ".stl": ("wm", "stl_import"), ".ply": ("wm", "ply_import"), ".glb": ("wm", "gltf_import"), ".gltf": ("wm", "gltf_import")}
    group, op = ops[ext]
    fn = getattr(getattr(bpy.ops, group), op, None)
    if ext in (".glb", ".gltf"):                          # bpy.ops answers for names it does not have, so glTF is asked for by its own name
        fn = bpy.ops.import_scene.gltf
    if fn is None and ext == ".fbx":
        fn = bpy.ops.import_scene.fbx
    if fn is None and ext in (".glb", ".gltf"):
        fn = bpy.ops.import_scene.gltf
    kw = {"filepath": path}
    if up == "Z" and ext in (".obj", ".ply", ".stl"):           # a file whose vertical axis is Z (CAD style) instead of Y
        kw.update(forward_axis="Y", up_axis="Z")
    fn(**kw)
    return list(set(bpy.data.objects) - before)


CLOUDS = {}                                                  # leaves, twigs and flowers of an imported plant: name of the cloud of copies -> name of the shape it belongs to
MAX_TRIS = 1200000                                           # what the window shows of all copies together; a render always uses every one


def build(specs, want_render=False):
    """Creates every shape of the request. Returns {name: object}. Positions are NOT applied for geometry requests: the window moves shapes itself."""
    wipe()
    CLOUDS.clear()
    objs = {}
    for sp in specs:
        if sp.get("usd"):
            continue
        ob = bpy.data.objects.new(sp["name"], make_mesh(sp, sp["name"]))
        bpy.context.scene.collection.objects.link(ob)
        objs[sp["name"]] = ob
    for sp in specs:
        if sp.get("usd"):
            objs_in = import_model(sp["src"], sp["name"], sp.get("up", "Y"))
            for o in objs_in:                            # the importers put objects in the active collection; bring them into the scene
                if o.name not in bpy.context.scene.collection.all_objects:
                    bpy.context.scene.collection.objects.link(o)
            pat = usdtools.patterns()
            meshes = [o for o in objs_in if o.type == "MESH" and o not in pat]
            clouds = [o for o in objs_in if o.type in ("POINTCLOUD", "CURVES") and o not in pat and o.modifiers]
            if clouds and not meshes:                          # a plant without wood: an empty shape carries its leaves
                host = bpy.data.objects.new(sp["name"], bpy.data.meshes.new(sp["name"]))
                bpy.context.scene.collection.objects.link(host)
                meshes = [host]
            bpy.context.view_layer.update()
            at = {o.name: o.matrix_world.copy() for o in clouds}
            stand = {o.name: o.matrix_world.copy() for o in meshes}
            for o in meshes:                                   # loose from the frame of the file (which may lie on its side: Y up), so that it turns round its own upright axis
                o.parent = None
            for o in meshes:
                o.matrix_world = stand[o.name]
            if meshes:
                for o in bpy.context.scene.objects:
                    o.select_set(False)
                for o in meshes:
                    o.select_set(True)
                bpy.context.view_layer.objects.active = meshes[0]
                if len(meshes) > 1:
                    bpy.ops.object.join()
                ob = bpy.context.view_layer.objects.active
                bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
                dims = max(ob.dimensions) if len(ob.dimensions) else 0
                f = 0.001 if dims > 1000 else 1.0                  # a model saved in millimetres is brought to metres
                size = [float(s) * f for s in sp.get("size", [1, 1, 1])]
                ob.scale = size
                bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
                ob.name = sp["name"]
                objs[sp["name"]] = ob
                from mathutils import Matrix
                S = Matrix.Diagonal((*size, 1.0))
                if clouds and any(m.get("on", True) for m in sp.get("mods", [])):          # a bend or a twist has to take the leaves along: they become part of the shape
                    _realise(ob, clouds, S, at)
                    clouds = []
                for c in clouds:
                    c.parent = ob
                    c.matrix_parent_inverse = Matrix.Identity(4)
                    c.matrix_basis = S @ at[c.name]
                    CLOUDS[c.name] = ob.name
    for sp in specs:
        ob = objs.get(sp["name"])
        if ob is not None and not sp.get("usd"):
            add_mods(ob, sp, objs)
        elif ob is not None:
            add_mods(ob, sp, objs)
    return objs


def _realise(ob, clouds, S, at):
    """joins the copies (leaves, twigs, flowers) to the shape as real faces"""
    parts = []
    for c in clouds:
        c.parent, c.matrix_world = None, S @ at[c.name]
        g = bpy.data.node_groups.new("Instances_real", "GeometryNodeTree")
        g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        i, r, o = g.nodes.new("GeometryNodeObjectInfo"), g.nodes.new("GeometryNodeRealizeInstances"), g.nodes.new("NodeGroupOutput")
        i.transform_space = "RELATIVE"
        i.inputs[0].default_value = c
        g.links.new(i.outputs["Geometry"], r.inputs[0])
        g.links.new(r.outputs[0], o.inputs[0])
        h = bpy.data.objects.new("leaves", bpy.data.meshes.new("leaves"))
        bpy.context.scene.collection.objects.link(h)
        h.modifiers.new("real", "NODES").node_group = g
        parts.append(h)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    done = []
    for h in parts:
        me = bpy.data.meshes.new_from_object(h.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        q = bpy.data.objects.new("leaves_real", me)
        bpy.context.scene.collection.objects.link(q)
        done.append(q)
    for x in parts + list(clouds):
        bpy.data.objects.remove(x, do_unlink=True)
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for q in done + [ob]:
        q.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()


def _collect_clouds(mine, dg, V, T, E, P):
    """the leaves, twigs and flowers of an imported plant, a fair share of them when there are very many"""
    shapes, at = {}, {}
    for inst in dg.object_instances:
        if not inst.is_instance or inst.parent is None or inst.parent.original.name not in mine or inst.object.type != "MESH":
            continue
        k = inst.object.original.name
        if k not in shapes:
            me = inst.object.to_mesh()
            me.calc_loop_triangles()
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            t = np.empty(len(me.loop_triangles) * 3, np.int32)
            me.loop_triangles.foreach_get("vertices", t)
            shapes[k] = (co.reshape(-1, 3), t.reshape(-1, 3))
            inst.object.to_mesh_clear()
            at[k] = []
        at[k].append(np.array(inst.matrix_world, np.float64))
    total = sum(len(at[k]) * len(shapes[k][1]) for k in at)
    step = max(1, int(math.ceil(total / float(MAX_TRIS))))
    base = 0
    for k, ms in at.items():
        co, t = shapes[k]
        if not len(co) or not len(t):
            continue
        M = np.array(ms[::step])
        n = len(M)
        V.append((np.einsum("nij,vj->nvi", M[:, :3, :3], co) + M[:, None, :3, 3]).reshape(-1, 3).astype(np.float32))
        T.append((t[None] + (np.arange(n) * len(co))[:, None, None]).reshape(-1, 3).astype(np.int32) + base)
        P.append(np.arange(n * len(t), dtype=np.int32))
        base += n * len(co)
    return base


def collect(ob, dg):
    """The finished geometry of one shape (modifiers and procedural copies included) as arrays in the shape's own space."""
    V, T, E, P = [], [], [], []
    base = 0
    mine = {c for c, h in CLOUDS.items() if h == ob.name}
    if mine:
        base = _collect_clouds(mine, dg, V, T, E, P)
    for inst in dg.object_instances:
        host = inst.parent.original if inst.is_instance and inst.parent is not None else (inst.object.original if inst.object else None)
        if host is not ob:
            continue
        ev = inst.object
        if ev.type != "MESH":
            continue
        me = ev.to_mesh()
        try:
            n = len(me.vertices)
            if n == 0:
                continue
            co = np.empty(n * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            M = np.array(inst.matrix_world, np.float64)
            if inst.is_instance:
                co = co @ M[:3, :3].T + M[:3, 3]
            me.calc_loop_triangles()
            t = np.empty(len(me.loop_triangles) * 3, np.int32)
            me.loop_triangles.foreach_get("vertices", t)
            e = np.empty(len(me.edges) * 2, np.int32)
            me.edges.foreach_get("vertices", e)
            try:
                pl = np.empty(len(me.loop_triangles), np.int32)
                me.loop_triangle_polygons.foreach_get("value", pl)
            except Exception:
                pl = np.array([x.polygon_index for x in me.loop_triangles], np.int32)
            P.append(pl)
            V.append(co)
            T.append(t.reshape(-1, 3) + base)
            E.append(e.reshape(-1, 2) + base)
            base += n
        finally:
            ev.to_mesh_clear()
    LAST_P[ob.name] = np.concatenate(P) if P else np.zeros(0, np.int32)
    if not V:
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.int32), np.zeros((0, 2), np.int32)
    return np.concatenate(V), np.concatenate(T), np.concatenate(E)


def cmd_geometry(msg):
    objs = build(msg["specs"])
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for name in msg["want"]:
        ob = objs.get(name)
        if ob is None:
            out[name] = {"error": "missing"}
            continue
        V, T, E = collect(ob, dg)
        out[name] = {"nv": len(V), "v": enc(V, np.float32), "t": enc(T, np.int32), "e": enc(E, np.int32), "p": enc(LAST_P.get(name, np.zeros(0, np.int32)), np.int32)}
        if name in LAST_SEL:
            out[name]["sel"] = LAST_SEL[name]
    LAST_SEL.clear()
    return {"geo": out}


# ------------------------------------------------------------------ USD
def cmd_usd_export(msg):
    names, place, path = msg["names"], bool(msg.get("place")), msg["path"]
    want = [sp for sp in msg["specs"] if sp["name"] in names]
    referred = [sp for sp in want if usdsave.can_refer(sp)]                   # plants that were only placed go in as they are
    rest = [sp for sp in msg["specs"] if sp not in referred]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    folder = os.path.join(os.path.dirname(os.path.abspath(path)), "textures")
    before = set(os.listdir(folder)) if os.path.isdir(folder) else set()
    if os.path.exists(path):
        os.remove(path)
    simple = {}
    objs = build(rest) if any(sp["name"] in names for sp in rest) else {}
    sel = [objs[n] for n in names if n in objs]
    if not sel and not referred:
        raise RuntimeError("Nothing to export")
    if sel:
        for o in bpy.data.objects:
            o.select_set(False)
        for sp in rest:
            o = objs.get(sp["name"])
            if o is None or "color" not in sp:
                continue
            box_uv(o)
            if not sp.get("own_mats"):
                m = material_for(sp["color"], sp.get("mat"))
                o.data.materials.clear()
                o.data.materials.append(m)
                if not (sp.get("mat") or {}).get("mtlx"):
                    simple[m.name] = (sp["color"], sp.get("mat") or {})
            if place and "pos" in sp:
                o.location = sp["pos"]
                o.rotation_euler = (0, 0, math.radians(sp["rot"]))
        for o in sel:
            o.select_set(True)
            for c in o.children:
                c.select_set(True)
        bpy.context.view_layer.objects.active = sel[0]
        usdtools.export_selected(path)
    origin = {m.name: (m["mtlx_usd"], m["mtlx_prim"]) for m in bpy.data.materials if m.get("mtlx_usd")}
    files = {m.name: (m["mtlx_file"], m["mtlx_name"]) for m in bpy.data.materials if m.get("mtlx_file")}
    usdsave.finish(path, referred, place, origin, simple, files, before)
    return {"path": path, "exists": os.path.exists(path), "materialx": usdtools.has_materialx(path), "referred": len(referred)}


# ------------------------------------------------------------------ scenes for MOT Flora: any model file, or the scene of the Forge window, as one GLB in metres
SCENE_EXT = MODEL_EXT + (".abc", ".blend")


def _glb(path):
    """Everything on show as one GLB: modifiers applied, instances made real, textures inside. Returns what is in it."""
    sc = bpy.context.scene
    for o in list(sc.objects):                           # scattered copies from Houdini or Blender become real objects
        if o.type == "EMPTY" and o.instance_type != "NONE" or any(m.type == "NODES" for m in o.modifiers) or o.type == "POINTCLOUD" or o.is_instancer:
            for q in sc.objects:
                q.select_set(False)
            try:
                o.select_set(True)
                bpy.context.view_layer.objects.active = o
                bpy.ops.object.duplicates_make_real(use_base_parent=False, use_hierarchy=False)
            except Exception:
                pass
    bpy.context.view_layer.update()
    for o in list(sc.objects):                           # what only served as a stamp, and what the exporter has no use for
        if o.type in ("POINTCLOUD", "VOLUME", "LIGHT", "CAMERA", "SPEAKER", "LATTICE", "ARMATURE") or not o.visible_get() or o.hide_render:
            for c in list(o.children):
                m = c.matrix_world.copy()
                c.parent = None
                c.matrix_world = m
            bpy.data.objects.remove(o, do_unlink=True)
    dg = bpy.context.evaluated_depsgraph_get()
    tris = 0
    meshes = 0
    for o in list(sc.objects):
        if o.type in ("CURVE", "SURFACE", "FONT", "META"):
            continue
        if o.type != "MESH" or o.hide_render:
            continue
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        meshes += 1
        o.evaluated_get(dg).to_mesh_clear()
    if not meshes and not any(o.type in ("CURVE", "SURFACE", "FONT", "META") for o in sc.objects):
        raise RuntimeError("There is no mesh in it")
    if tris > 12000000:
        raise RuntimeError("It has %.0f million triangles. Up to 12 million can be used" % (tris / 1e6))
    for o in sc.objects:
        o.select_set(False)
    kw = dict(filepath=path, export_format="GLB", export_apply=True, export_yup=True, export_animations=False, export_cameras=False, export_lights=False,
              export_normals=True, export_materials="EXPORT", use_renderable=True)
    bpy.ops.export_scene.gltf(**kw)
    return {"path": path, "tris": tris, "meshes": meshes}


def cmd_convert(msg):
    """reads one file from Houdini, Blender, Maya or a CAD program and writes it as GLB"""
    wipe()
    src = msg["src"]
    ext = os.path.splitext(src)[1].lower()
    sc = bpy.context.scene
    if ext not in SCENE_EXT:
        raise RuntimeError("%s files cannot be read" % (ext or "These"))
    if ext == ".abc":
        bpy.ops.wm.alembic_import(filepath=src, as_background_job=False, set_frame_range=False)
    elif ext.startswith(".usd"):
        bpy.ops.wm.usd_import(filepath=src, support_scene_instancing=True, import_materials=True, import_usd_preview=True, create_collection=False, set_frame_range=False)
    elif ext == ".blend":
        with bpy.data.libraries.load(src, link=False) as (a, b):
            b.scenes = a.scenes[:1]
        for s in b.scenes:
            for o in list(s.collection.all_objects):
                if o.name not in sc.collection.all_objects:
                    sc.collection.objects.link(o)
    else:
        for o in import_model(src, "scene", msg.get("up", "Y")):
            if o.name not in sc.collection.all_objects:
                sc.collection.objects.link(o)
    bpy.context.view_layer.update()
    return _glb(msg["path"])


def cmd_scene_glb(msg):
    """the shapes of the Forge window, each at its place with its own surface"""
    objs = build(msg["specs"])
    for sp in msg["specs"]:
        ob = objs.get(sp["name"])
        if ob is None:
            continue
        ob.location = sp["pos"]
        ob.rotation_euler = (0, 0, math.radians(sp["rot"]))
        if not sp.get("visible", True):
            bpy.data.objects.remove(ob, do_unlink=True)
            continue
        if not sp.get("own_mats"):
            ob.data.materials.clear()
            ob.data.materials.append(material_for(sp["color"], sp.get("mat")))
            if (sp.get("mat") or {}).get("mtlx"):
                box_uv(ob)
    bpy.context.view_layer.update()
    return _glb(msg["path"])


# ------------------------------------------------------------------ rendering
def look_at(ob, pos, target):
    from mathutils import Vector
    d = Vector(target) - Vector(pos)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


DEVICE = {}


def pick_device(want="auto"):
    """the graphics card if Cycles can use one (OptiX first, the fastest on RTX cards), otherwise the processor. Returns (kind, names)"""
    if want == "cpu":
        return "CPU", "processor"
    if "auto" in DEVICE:
        return DEVICE["auto"]
    r = ("CPU", "processor")
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                pr.compute_device_type = kind
            except TypeError:                                # this build of the engine does not know the kind
                continue
            try:
                pr.refresh_devices()
            except Exception:
                pr.get_devices()
            on = [d for d in pr.devices if d.type == kind]
            if on:
                for d in pr.devices:
                    d.use = d.type == kind
                r = (kind, ", ".join(sorted({d.name for d in on})))
                break
        else:
            pr.compute_device_type = "NONE"
    except Exception:
        pass
    DEVICE["auto"] = r
    return r


def cmd_render(msg):
    specs = msg["specs"]
    objs = build(specs)
    sc = bpy.context.scene
    for sp in specs:
        ob = objs.get(sp["name"])
        if ob is None:
            continue
        ob.location = sp["pos"]
        ob.rotation_euler = (0, 0, math.radians(sp["rot"]))
        if not sp.get("visible", True):
            ob.hide_render = True
            for c in ob.children:
                c.hide_render = True
        if not sp.get("own_mats"):                       # an imported model keeps the surfaces it came with
            ob.data.materials.clear()
            ob.data.materials.append(material_for(sp["color"], sp.get("mat")))
            if (sp.get("mat") or {}).get("mtlx"):
                box_uv(ob)
    cam = None
    has_sun = False
    for lt in msg.get("lights", []):
        k = lt["kind"]
        pr = lt["params"]
        if k == "Camera":
            cd = bpy.data.cameras.new("cam")
            cd.lens = pr["lens"]
            cam = bpy.data.objects.new("cam", cd)
            sc.collection.objects.link(cam)
            cam.location = lt["pos"]
            look_at(cam, lt["pos"], (pr["tx"], pr["ty"], pr["tz"]))
            continue
        typ = {"Sun": "SUN", "Light": "POINT", "Spot": "SPOT"}[k]
        ld = bpy.data.lights.new(k, typ)
        ld.energy = pr["energy"]
        ob = bpy.data.objects.new(k, ld)
        sc.collection.objects.link(ob)
        ob.location = lt["pos"]
        if k == "Sun":
            has_sun = True
            ld.energy = pr["energy"]
            ob.rotation_euler = (math.radians(90 - pr["height"]), 0, math.radians(pr["direction"] + 90))
        elif k == "Light":
            ld.shadow_soft_size = pr["radius"]
        else:
            ld.spot_size = math.radians(pr["angle"])
            look_at(ob, lt["pos"], (pr["tx"], pr["ty"], pr["tz"]))
    if not msg.get("lights"):
        ld = bpy.data.lights.new("sun", "SUN")
        ld.energy = 3.0
        ob = bpy.data.objects.new("sun", ld)
        sc.collection.objects.link(ob)
        ob.rotation_euler = (math.radians(50), 0, math.radians(135))
    if cam is None:
        v = msg["view"]
        cd = bpy.data.cameras.new("cam")
        cd.lens = 41.0
        cam = bpy.data.objects.new("cam", cd)
        sc.collection.objects.link(cam)
        cam.location = v["eye"]
        look_at(cam, v["eye"], v["ctr"])
        if v.get("tan"):                                   # frame exactly like the Forge view does (used by the live preview)
            cd.sensor_width = cd.sensor_height = 24.0
            cd.sensor_fit = "VERTICAL" if int(msg["w"]) >= int(msg["h"]) else "HORIZONTAL"
            cd.lens = 12.0 / float(v["tan"])
    sc.camera = cam
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.62, 0.70, 0.80, 1.0)
    bg.inputs["Strength"].default_value = 0.9
    sc.world = w
    r = sc.render
    r.engine = "CYCLES"
    kind, card = pick_device(msg.get("device", "auto"))
    sc.cycles.device = "CPU" if kind == "CPU" else "GPU"
    sc.cycles.samples = int(msg.get("samples", 64))
    for k, v in (("use_denoising", True), ("denoising_use_gpu", kind != "CPU"), ("transparent_max_bounces", 24), ("transmission_bounces", 8)):
        try:
            setattr(sc.cycles, k, v)
        except Exception:
            pass
    r.resolution_x, r.resolution_y = int(msg["w"]), int(msg["h"])
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.filepath = msg["path"]
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    if os.path.exists(msg["path"]):                       # so that an old picture cannot pass for a new one
        try:
            os.remove(msg["path"])
        except OSError:
            pass
    try:
        bpy.ops.render.render(write_still=True)
        ok = os.path.exists(msg["path"])
    except Exception:
        if kind == "CPU":
            raise
        ok = False
    if not ok and kind != "CPU":                           # too little memory on the card, or a driver that is too old: the processor always works
        DEVICE["auto"] = kind, card = "CPU", "processor, because the graphics card could not render this scene"
        sc.cycles.device = "CPU"
        bpy.ops.render.render(write_still=True)
    return {"path": msg["path"], "exists": os.path.exists(msg["path"]), "device": kind, "card": card}


def handle(msg):
    c = msg["cmd"]
    if c == "hello":
        return {"blender": bpy.app.version_string}
    if c == "geometry":
        return cmd_geometry(msg)
    if c == "catalog":
        return cmd_catalog(msg)
    if c == "usd_export":
        return cmd_usd_export(msg)
    if c == "render":
        return cmd_render(msg)
    if c == "convert":
        return cmd_convert(msg)
    if c == "scene_glb":
        return cmd_scene_glb(msg)
    if c == "quit":
        say({"id": msg.get("id"), "ok": True})
        sys.exit(0)
    raise RuntimeError("unknown command " + c)


def main():
    say({"id": 0, "ok": True, "ready": True, "blender": bpy.app.version_string})
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        try:
            r = handle(msg)
            r.update({"id": msg.get("id"), "ok": True})
            say(r)
        except SystemExit:
            raise
        except Exception as e:
            say({"id": msg.get("id"), "ok": False, "error": "%s: %s" % (type(e).__name__, e), "trace": traceback.format_exc()[-600:]})


main()

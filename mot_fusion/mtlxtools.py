"""MaterialX in MOT Forge. Cycles cannot read MaterialX itself, so a MaterialX material is translated into Cycles nodes when a file is opened.
Two sources: the networks inside a USD file (Houdini, Maya, MOT Flora) and .mtlx documents. Saving goes the other way through the USD exporter."""
import os
import re
import xml.etree.ElementTree as ET
import bpy

TYPES = ("surfaceshader", "displacementshader", "volumeshader", "material", "color3", "color4", "vector2", "vector3", "vector4", "float", "integer",
         "boolean", "string", "filename", "matrix33", "matrix44", "color3FA", "color4FA", "vector2FA", "vector3FA", "vector4FA", "BSDF", "EDF", "VDF")
SURFACES = ("standard_surface", "open_pbr_surface", "gltf_pbr", "UsdPreviewSurface", "disney_principled", "surface_unlit")
SRGB = ("srgb_texture", "srgb", "srgb_tx", "srgb_displayp3", "g22_rec709", "sRGB")


class Node:
    """one MaterialX node: kind (image, multiply, standard_surface...), type of its result, and its inputs as ("v", value, colour space) or ("n", name, output)"""
    def __init__(self, name, cat, typ):
        self.name, self.cat, self.typ, self.inp = name, cat, typ, {}
        self.tin, self.ver = {}, ""                         # from a .mtlx file: the type of each input, and the version of the document


def _split_id(i):
    """ND_multiply_color3FA -> multiply, color3"""
    s = re.sub(r"^ND_", "", i or "")
    parts = s.split("_")
    typ = ""
    while len(parts) > 1 and (parts[-1] in TYPES or re.fullmatch(r"\d+", parts[-1])):
        t = parts.pop()
        typ = typ if typ and not typ.isdigit() else t
    first = [p for p in s.split("_") if p in TYPES]
    cat = "_".join(parts)
    if cat == "convert" and len(first) > 1:
        typ = first[-1]
    elif first:
        typ = first[0] if cat not in ("extract", "dotproduct", "luminance") else first[0]
    return cat, typ.replace("FA", "")


def _num(v, typ):
    if isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, str):
        if typ in ("string", "filename"):
            return v
        if typ == "boolean":
            return v.strip().lower() == "true"
        p = [float(x) for x in re.split(r"[,\s]+", v.strip()) if x]
        return p[0] if len(p) == 1 else tuple(p)
    try:
        return tuple(float(x) for x in v)
    except TypeError:
        return v


# ------------------------------------------------------------------ sources
def from_mtlx(path):
    """reads a .mtlx document: {material name: (nodes, name of the surface node)}"""
    root = ET.parse(path).getroot()
    folder = os.path.dirname(os.path.abspath(path))
    doc_cs = root.get("colorspace", "")
    nodes, mats, outs = {}, {}, {}

    def read(parent, pre, iface, fpre, cs0):
        for e in parent:
            if not isinstance(e.tag, str) or e.tag in ("nodedef", "implementation", "typedef", "unitdef", "unittypedef", "look", "collection", "geominfo"):
                continue
            nm = pre + (e.get("name") or "")
            fp = fpre + (e.get("fileprefix") or "")
            cs = e.get("colorspace") or cs0
            if e.tag == "nodegraph":
                defaults = {i.get("name"): i for i in e if i.tag == "input"}
                read(e, nm + "/", defaults, fp, cs)
                continue
            if e.tag == "output":
                outs[nm] = (pre + (e.get("nodename") or ""), e.get("output"), pre + e.get("nodegraph", "") if e.get("nodegraph") else None)
                continue
            if e.tag == "input":
                continue
            n = nodes[nm] = Node(nm, e.tag, e.get("type", ""))
            n.ver = root.get("version", "1.38")
            for i in e:
                if i.tag not in ("input", "parameter"):
                    continue
                k, t, src = i.get("name"), i.get("type", ""), i
                n.tin[k] = t
                if i.get("interfacename") and i.get("interfacename") in iface:
                    src = iface[i.get("interfacename")]
                if src.get("nodegraph"):
                    n.inp[k] = ("n", src.get("nodegraph") + "/" + (src.get("output") or "out"), None)
                elif src.get("nodename"):
                    n.inp[k] = ("n", (pre if src is i else "") + src.get("nodename"), src.get("output"))
                elif src.get("output") and src.get("output") in outs:
                    n.inp[k] = ("n", src.get("output"), None)
                elif src.get("value") is not None:
                    v = src.get("value")
                    if t == "filename":
                        v = fp + v
                        v = v if os.path.isabs(v) else os.path.join(folder, v)
                    n.inp[k] = ("v", _num(v, t), i.get("colorspace") or (cs if t in ("filename", "color3", "color4") else ""))
            if e.tag == "surfacematerial":
                mats[nm] = n
    read(root, "", {}, root.get("fileprefix") or "", doc_cs)

    def through(n):                                         # an output of a node graph stands for the node behind it
        seen = 0
        while n in outs and seen < 20:
            n, seen = outs[n][0], seen + 1
        return n
    for n in nodes.values():
        for k, v in list(n.inp.items()):
            if v[0] == "n":
                t = through(v[1])
                if t == v[1] and t not in nodes and t.endswith("/out"):     # a graph with one output of another name
                    g = [o for o in outs if o.startswith(t[:-3])]
                    t = through(g[0]) if g else t
                n.inp[k] = ("n", t, v[2])
    r = {}
    for nm, m in mats.items():
        s = m.inp.get("surfaceshader")
        if s and s[0] == "n" and s[1] in nodes:
            r[nm] = (nodes, s[1])
    if not r:                                               # a file that holds only surfaces
        for nm, n in nodes.items():
            if n.cat in SURFACES:
                r[nm] = (nodes, nm)
    return r


def from_usd(path):
    """the MaterialX networks of a USD file: {prim name: (nodes, surface)}. Materials without MaterialX are left out"""
    from pxr import Usd, UsdShade
    st = Usd.Stage.Open(path)
    r = {}
    if not st:
        return r
    for p in Usd.PrimRange.Stage(st, Usd.TraverseInstanceProxies()):
        if not p.IsA(UsdShade.Material):
            continue
        o = UsdShade.Material(p).GetSurfaceOutput("mtlx")
        if not o or not o.HasConnectedSource():
            continue
        nodes = {}

        def source(inp):
            """the shader output behind an input, through node graphs, or its value"""
            at = UsdShade.Utils.GetValueProducingAttributes(inp)
            return at[0] if at else None

        def walk(prim):
            nm = str(prim.GetPath())
            if nm in nodes:
                return nm
            sh = UsdShade.Shader(prim)
            cat, typ = _split_id(sh.GetIdAttr().Get())
            n = nodes[nm] = Node(nm, cat, typ)
            for i in sh.GetInputs():
                a = source(i)
                if a is None:
                    continue
                if UsdShade.Output.IsOutput(a):
                    n.inp[i.GetBaseName()] = ("n", walk(a.GetPrim()), UsdShade.Output(a).GetBaseName())
                else:
                    v = a.Get()
                    cs = a.GetColorSpace() or ""
                    if hasattr(v, "resolvedPath"):
                        v = v.resolvedPath or v.path
                        if v and not os.path.isabs(v) and not v.startswith(("http", "omniverse")):
                            v = os.path.join(os.path.dirname(os.path.abspath(path)), v)
                    if v is not None:
                        n.inp[i.GetBaseName()] = ("v", v if isinstance(v, (str, bool, int, float)) else _num(v, ""), cs)
            return nm
        a = UsdShade.Utils.GetValueProducingAttributes(o)
        if a:
            r[p.GetName()] = (nodes, walk(a[0].GetPrim()))
    return r


# ------------------------------------------------------------------ translation
class Build:
    """turns one network into Cycles nodes. val() gives a number, a colour (tuple) or the socket of a node"""
    def __init__(self, nt, nodes):
        self.nt, self.nodes, self.done, self.x, self.simple = nt, nodes, {}, -300, []

    def new(self, kind, **kw):
        n = self.nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        self.x -= 40
        n.location = (self.x, -(len(self.nt.nodes) % 9) * 180)
        return n

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
            return
        d = sock.default_value
        try:
            n = len(d)
        except TypeError:
            sock.default_value = float(v[0] if isinstance(v, tuple) else v)
            return
        v = v if isinstance(v, tuple) else (float(v),) * 3
        v = tuple(v) + (0.0,) * 3
        sock.default_value = (tuple(v[:3]) + (1.0,)) if n == 4 else tuple(v[:n])

    def arg(self, n, k, d=None):
        i = n.inp.get(k)
        if i is None:
            return d
        if i[0] == "v":
            return i[1]
        t = self.nodes.get(i[1])
        return d if t is None else self.pick(self.val(t), i[2], t)

    def pick(self, v, out, t):
        """one channel of a node that gives several (separate3: outr, outg, outb)"""
        ch = {"outr": 0, "outx": 0, "outg": 1, "outy": 1, "outb": 2, "outz": 2, "outa": 3, "outw": 3}.get(out or "")
        return self.channel(v, ch) if ch is not None and t.cat.startswith("separate") else v

    def channel(self, v, i):
        if isinstance(v, tuple):
            return v[i] if i < len(v) else 1.0
        if not isinstance(v, bpy.types.NodeSocket):
            return v
        if i == 3:                                          # the transparency of a picture is an output of its own
            a = v.node.outputs.get("Alpha")
            return a if a is not None else 1.0
        s = self.new("ShaderNodeSeparateColor") if v.type == "RGBA" else self.new("ShaderNodeSeparateXYZ")
        self.nt.links.new(v, s.inputs[0])
        return s.outputs[i]

    def scalar(self, n):
        return n.typ in ("float", "integer", "boolean")

    def math(self, op, *a, clamp=False):
        if all(not isinstance(x, bpy.types.NodeSocket) for x in a):
            f = {"MULTIPLY": lambda x, y: x * y, "ADD": lambda x, y: x + y, "SUBTRACT": lambda x, y: x - y, "DIVIDE": lambda x, y: x / y if y else 0.0,
                 "POWER": lambda x, y: max(0.0, x) ** y, "MAXIMUM": max, "MINIMUM": min}.get(op)
            if f:
                b = [x[0] if isinstance(x, tuple) else x for x in a]
                return f(*b[:2])
        m = self.new("ShaderNodeMath", operation=op, use_clamp=clamp)
        for s, v in zip(m.inputs, a):
            self.put(s, v)
        return m.outputs[0]

    def vmath(self, op, *a):
        if all(not isinstance(x, bpy.types.NodeSocket) for x in a) and len(a) == 2:
            f = {"MULTIPLY": lambda x, y: x * y, "ADD": lambda x, y: x + y, "SUBTRACT": lambda x, y: x - y, "DIVIDE": lambda x, y: x / y if y else 0.0,
                 "MAXIMUM": max, "MINIMUM": min}.get(op)
            if f:
                p = [x if isinstance(x, tuple) else (x,) * 3 for x in a]
                return tuple(f(x, y) for x, y in zip(p[0], p[1]))
        m = self.new("ShaderNodeVectorMath", operation=op)
        for s, v in zip([i for i in m.inputs if i.type == "VECTOR"], a):
            self.put(s, v)
        return m.outputs[0]

    def op(self, n, name, *a):
        return self.math(name, *a) if self.scalar(n) else self.vmath(name, *a)

    def mix(self, n, bg, fg, f):
        if self.scalar(n):
            m = self.new("ShaderNodeMix", data_type="FLOAT", clamp_factor=False)
        else:
            m = self.new("ShaderNodeMix", data_type="RGBA", clamp_factor=False)
        i = [s for s in m.inputs if s.enabled]
        self.put(i[0], f)
        self.put(i[1], bg)
        self.put(i[2], fg)
        return [o for o in m.outputs if o.enabled][0]

    def val(self, n):
        if n.name not in self.done:
            self.done[n.name] = None                        # a network that bites its own tail stops here
            self.done[n.name] = self.make(n)
        return self.done[n.name]

    def image(self, n):
        t = self.new("ShaderNodeTexImage")
        i = n.inp.get("file")
        if i and i[0] == "v" and i[1]:
            fp = i[1].replace("<UDIM>", "1001")
            try:
                t.image = bpy.data.images.load(fp, check_existing=True)
                cs = (i[2] or "").strip()
                srgb = cs in SRGB or (not cs and n.typ in ("color3", "color4") and not fp.lower().endswith((".exr", ".hdr", ".tx")))
                t.image.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
                t.image.alpha_mode = "CHANNEL_PACKED"
                if "<UDIM>" in i[1]:
                    t.image.source = "TILED"
            except Exception:
                self.simple.append("picture not found: " + os.path.basename(fp))
        if self.arg(n, "uaddressmode") in ("clamp", "constant"):
            t.extension = "EXTEND" if self.arg(n, "uaddressmode") == "clamp" else "CLIP"
        uv = self.arg(n, "texcoord")
        if n.cat == "tiledimage" and (n.inp.get("uvtiling") or n.inp.get("uvoffset")):
            uv = uv or self.new("ShaderNodeUVMap").outputs[0]
            if self.arg(n, "uvtiling") is not None:
                uv = self.vmath("MULTIPLY", uv, self.arg(n, "uvtiling"))
            if self.arg(n, "uvoffset") is not None:
                uv = self.vmath("ADD", uv, self.arg(n, "uvoffset"))
        self.put(t.inputs[0], uv)
        return t.outputs[0]

    def make(self, n):
        c, a = n.cat, lambda k, d=None: self.arg(n, k, d)
        if c in ("image", "tiledimage", "gltf_image", "gltf_colorimage", "gltf_normalmap", "UsdUVTexture"):
            s = self.image(n)
            return self.normal(s, a("scale", 1.0)) if c == "gltf_normalmap" else s
        if c == "triplanarprojection":                      # one picture laid on from three sides; three different ones become the first
            t = self.new("ShaderNodeTexImage", projection="BOX", projection_blend=min(1.0, float(a("blend", 1.0) or 0.0)) if not isinstance(a("blend", 1.0), bpy.types.NodeSocket) else 0.3)
            files = [n.inp[k] for k in ("filex", "filey", "filez") if k in n.inp and n.inp[k][0] == "v"]
            if files and os.path.isfile(str(files[0][1])):
                t.image = bpy.data.images.load(files[0][1], check_existing=True)
                if files[0][2] not in SRGB:
                    t.image.colorspace_settings.name = "Non-Color"
            if len({f[1] for f in files}) > 1:
                self.simple.append(c)
            p = a("position")
            if p is None:
                p = self.new("ShaderNodeTexCoord").outputs["Object"]
            self.put(t.inputs[0], p)
            return t.outputs[0]
        if c == "constant":
            return a("value")
        if c in ("multiply", "add", "subtract", "divide", "power", "max", "min"):
            o = {"multiply": "MULTIPLY", "add": "ADD", "subtract": "SUBTRACT", "divide": "DIVIDE", "power": "POWER", "max": "MAXIMUM", "min": "MINIMUM"}[c]
            d = 1.0 if c in ("multiply", "divide", "power") else 0.0
            if c == "power" and not self.scalar(n):
                g = self.new("ShaderNodeGamma")
                self.put(g.inputs[0], a("in1", d))
                e = a("in2", d)
                self.put(g.inputs[1], self.channel(e, 0) if isinstance(e, (tuple, bpy.types.NodeSocket)) else e)
                return g.outputs[0]
            return self.op(n, o, a("in1", 0.0), a("in2", d))
        if c in ("mix", "ifgreater", "ifequal", "ifgreatereq"):
            if c != "mix":
                return a("in1", 0.0)
            return self.mix(n, a("bg", 0.0), a("fg", 0.0), a("mix", 0.0))
        if c == "invert":
            return self.op(n, "SUBTRACT", a("amount", 1.0), a("in", 0.0))
        if c == "absval":
            return self.op(n, "ABSOLUTE", a("in", 0.0))
        if c == "clamp":
            return self.op(n, "MINIMUM", self.op(n, "MAXIMUM", a("in", 0.0), a("low", 0.0)), a("high", 1.0))
        if c in ("remap", "range", "smoothstep"):
            m = self.new("ShaderNodeMapRange", data_type="FLOAT" if self.scalar(n) else "FLOAT_VECTOR", clamp=c != "remap")
            i = [s for s in m.inputs if s.enabled]
            for s, v in zip(i[:5], (a("in", 0.0), a("inlow", a("low", 0.0)), a("inhigh", a("high", 1.0)), a("outlow", 0.0), a("outhigh", 1.0))):
                self.put(s, v)
            return [o for o in m.outputs if o.enabled][0]
        if c in ("sin", "cos", "sqrt", "floor", "ceil", "sign", "exp") and self.scalar(n):
            return self.math({"sin": "SINE", "cos": "COSINE", "sqrt": "SQRT", "floor": "FLOOR", "ceil": "CEIL", "sign": "SIGN", "exp": "EXPONENT"}[c], a("in", 0.0))
        if c == "dotproduct":
            m = self.new("ShaderNodeVectorMath", operation="DOT_PRODUCT")
            self.put(m.inputs[0], a("in1", 0.0))
            self.put(m.inputs[1], a("in2", 0.0))
            return m.outputs["Value"]
        if c in ("hsvtorgb", "rgbtohsv"):
            x, y = self.new("ShaderNodeSeparateColor", mode="HSV" if c == "rgbtohsv" else "RGB"), self.new("ShaderNodeCombineColor", mode="HSV" if c == "hsvtorgb" else "RGB")
            self.put(x.inputs[0], a("in", (0.0, 0.0, 0.0)))
            for i in range(3):
                self.nt.links.new(x.outputs[i], y.inputs[i])
            return y.outputs[0]
        if c == "extract":
            return self.channel(a("in", 0.0), int(a("index", 0) or 0))
        if c.startswith("separate"):
            return a("in", 0.0)
        if c == "swizzle":
            ch = str(a("channels", "rgb"))
            v = a("in", 0.0)
            if len(ch) == 1 or len(set(ch)) == 1:
                return self.channel(v, {"r": 0, "x": 0, "g": 1, "y": 1, "b": 2, "z": 2, "a": 3, "w": 3}.get(ch[0], 0))
            return v
        if c.startswith("combine"):
            v = [a("in1", 0.0), a("in2", 0.0), a("in3", 0.0)]
            if not any(isinstance(x, bpy.types.NodeSocket) for x in v):
                return tuple(x[0] if isinstance(x, tuple) else float(x) for x in v)
            m = self.new("ShaderNodeCombineColor" if n.typ.startswith("color") else "ShaderNodeCombineXYZ")
            for s, x in zip(m.inputs, v):
                self.put(s, x)
            return m.outputs[0]
        if c == "luminance":
            m = self.new("ShaderNodeRGBToBW")
            self.put(m.inputs[0], a("in", 0.0))
            return m.outputs[0]
        if c in ("saturate", "hsvadjust"):
            m = self.new("ShaderNodeHueSaturation")
            self.put(m.inputs["Color"], a("in", 0.0))
            if c == "saturate":
                self.put(m.inputs["Saturation"], a("amount", 1.0))
            else:
                h = a("amount", (0.0, 1.0, 1.0))
                if isinstance(h, tuple):
                    m.inputs["Hue"].default_value, m.inputs["Saturation"].default_value, m.inputs["Value"].default_value = 0.5 + h[0], h[1], h[2]
            return m.outputs[0]
        if c == "contrast":
            p = a("pivot", 0.5)
            return self.op(n, "ADD", self.op(n, "MULTIPLY", self.op(n, "SUBTRACT", a("in", 0.0), p), a("amount", 1.0)), p)
        if c in ("texcoord", "geompropvalue", "geomcolor", "UsdPrimvarReader"):
            name = str(a("geomprop", "") or a("varname", "") or "")
            if c == "texcoord" or n.typ == "vector2" or name.lower() in ("st", "uv", "uv0", "map1"):
                u = self.new("ShaderNodeUVMap")
                if name and name.lower() not in ("uv0",):
                    u.uv_map = name
                return u.outputs[0]
            t = self.new("ShaderNodeAttribute", attribute_name=name or "displayColor")
            return t.outputs["Fac"] if self.scalar(n) else t.outputs["Color"]
        if c == "position":
            return self.new("ShaderNodeTexCoord").outputs["Object"]
        if c == "normal":
            return self.new("ShaderNodeNewGeometry").outputs["Normal"]
        if c == "place2d":
            m = self.new("ShaderNodeMapping", vector_type="TEXTURE")
            self.put(m.inputs["Vector"], a("texcoord") or self.new("ShaderNodeUVMap").outputs[0])
            for s, k, d in (("Location", "offset", (0.0, 0.0)), ("Scale", "scale", (1.0, 1.0))):
                v = a(k, d)
                if isinstance(v, tuple):
                    m.inputs[s].default_value = (v[0], v[1], 0.0 if s == "Location" else 1.0)
            r = a("rotate", 0.0)
            if isinstance(r, (int, float)):
                m.inputs["Rotation"].default_value[2] = -r * 0.0174533
            return m.outputs[0]
        if c == "normalmap":
            s = a("scale", 1.0)
            return self.normal(a("in"), s[0] if isinstance(s, tuple) else s)
        if c in ("bump", "heighttonormal"):
            b = self.new("ShaderNodeBump")
            self.put(b.inputs["Height"], a("height", a("in", 0.0)))
            self.put(b.inputs["Strength"], a("scale", 1.0))
            return b.outputs[0]
        if c in ("noise2d", "noise3d", "fractal3d", "fractal2d", "cellnoise2d", "cellnoise3d", "worleynoise2d", "worleynoise3d"):
            t = self.new("ShaderNodeTexVoronoi" if "worley" in c or "cell" in c else "ShaderNodeTexNoise")
            self.put(t.inputs["Vector"], a("texcoord") if n.inp.get("texcoord") else a("position") if n.inp.get("position") else self.new("ShaderNodeUVMap" if "2d" in c else "ShaderNodeTexCoord").outputs[0 if "2d" in c else "Object"])
            t.inputs["Scale"].default_value = 1.0
            if "fractal" in c and isinstance(a("octaves", 3), (int, float)):
                t.inputs["Detail"].default_value = float(a("octaves", 3)) - 1
            v = t.outputs[0]
            if "fractal" in c or c.startswith("noise"):      # MaterialX noise lies round zero, that of Cycles round one half
                v = self.math("MULTIPLY_ADD", v, 2.0, -1.0)
                g = a("amplitude", 1.0)
                v = self.math("ADD", self.math("MULTIPLY", v, self.channel(g, 0)), a("pivot", 0.0))
            return v
        if c in ("convert", "dot", "UsdTransform2d", "rotate2d"):
            return a("in", 0.0)
        self.simple.append(c)
        for k in ("in", "in1", "fg", "bg", "color", "default"):
            if k in n.inp:
                return a(k)
        return None

    def normal(self, col, strength):
        m = self.new("ShaderNodeNormalMap")
        self.put(m.inputs["Color"], col)
        self.put(m.inputs["Strength"], strength)
        return m.outputs[0]


def _white(v):
    return isinstance(v, tuple) and all(abs(x - 1) < 1e-4 for x in v[:3])


def translate(mat, nodes, surface):
    """fills the material with Cycles nodes for the network. Returns the kinds of node that had to be made simpler"""
    try:
        mat.use_nodes = True
    except Exception:
        pass
    nt = mat.node_tree
    nt.nodes.clear()
    b = Build(nt, nodes)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (300, 0)
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    s = nodes[surface]
    a = lambda k, d=None: b.arg(s, k, d)
    col = lambda w, c: c if w is None or w == 1 or w == 1.0 else b.vmath("MULTIPLY", c, w)
    put = lambda k, v: b.put(p.inputs[k], v) if v is not None and k in p.inputs else None
    link = lambda x: isinstance(x, bpy.types.NodeSocket)
    thin, back, bw = False, None, 0.0
    if s.cat == "open_pbr_surface":
        put("Base Color", col(a("base_weight", 1.0), a("base_color", (0.8, 0.8, 0.8))))
        for k, q, d in (("Metallic", "base_metalness", 0.0), ("Roughness", "specular_roughness", 0.3), ("IOR", "specular_ior", 1.5), ("Transmission Weight", "transmission_weight", 0.0),
                        ("Coat Weight", "coat_weight", 0.0), ("Coat Roughness", "coat_roughness", 0.0), ("Coat IOR", "coat_ior", 1.6), ("Coat Tint", "coat_color", None),
                        ("Sheen Weight", "fuzz_weight", 0.0), ("Sheen Tint", "fuzz_color", None), ("Sheen Roughness", "fuzz_roughness", 0.5), ("Alpha", "geometry_opacity", 1.0),
                        ("Normal", "geometry_normal", None), ("Coat Normal", "geometry_coat_normal", None), ("Emission Color", "emission_color", (1.0, 1.0, 1.0)),
                        ("Anisotropic", "specular_roughness_anisotropy", 0.0), ("Diffuse Roughness", "base_diffuse_roughness", 0.0)):
            put(k, a(q, d))
        put("Specular IOR Level", b.math("MULTIPLY", a("specular_weight", 1.0), 0.5))
        put("Emission Strength", b.math("MULTIPLY", a("emission_luminance", 0.0), 0.001))
        thin, bw, back = bool(a("geometry_thin_walled", False)), a("subsurface_weight", 0.0), a("subsurface_color", (0.8, 0.8, 0.8))
    elif s.cat == "gltf_pbr":
        for k, q, d in (("Base Color", "base_color", (1.0, 1.0, 1.0)), ("Metallic", "metallic", 1.0), ("Roughness", "roughness", 1.0), ("IOR", "ior", 1.5), ("Transmission Weight", "transmission", 0.0),
                        ("Alpha", "alpha", 1.0), ("Normal", "normal", None), ("Coat Weight", "clearcoat", 0.0), ("Coat Roughness", "clearcoat_roughness", 0.0), ("Sheen Tint", "sheen_color", None),
                        ("Emission Color", "emissive", (0.0, 0.0, 0.0)), ("Emission Strength", "emissive_strength", 1.0)):
            put(k, a(q, d))
        put("Specular IOR Level", b.math("MULTIPLY", a("specular", 1.0), 0.5))
    elif s.cat == "UsdPreviewSurface":
        for k, q, d in (("Base Color", "diffuseColor", (0.18, 0.18, 0.18)), ("Metallic", "metallic", 0.0), ("Roughness", "roughness", 0.5), ("IOR", "ior", 1.5), ("Alpha", "opacity", 1.0),
                        ("Normal", "normal", None), ("Coat Weight", "clearcoat", 0.0), ("Coat Roughness", "clearcoatRoughness", 0.01), ("Emission Color", "emissiveColor", (0.0, 0.0, 0.0))):
            put(k, a(q, d))
        p.inputs["Emission Strength"].default_value = 1.0
    elif s.cat == "surface_unlit":
        put("Base Color", (0.0, 0.0, 0.0))
        put("Emission Color", a("emission_color", (1.0, 1.0, 1.0)))
        put("Emission Strength", a("emission", 1.0))
        put("Alpha", a("opacity", 1.0))
    else:                                                   # standard_surface, and any surface whose inputs carry the same names
        if s.cat not in SURFACES:
            b.simple.append(s.cat)
        put("Base Color", col(a("base", 1.0), a("base_color", a("baseColor", (0.8, 0.8, 0.8)))))
        for k, q, d in (("Metallic", "metalness", 0.0), ("Roughness", "specular_roughness", 0.2), ("IOR", "specular_IOR", 1.5), ("Transmission Weight", "transmission", 0.0),
                        ("Coat Weight", "coat", 0.0), ("Coat Roughness", "coat_roughness", 0.1), ("Coat IOR", "coat_IOR", 1.5), ("Coat Tint", "coat_color", None), ("Coat Normal", "coat_normal", None),
                        ("Sheen Weight", "sheen", 0.0), ("Sheen Tint", "sheen_color", None), ("Sheen Roughness", "sheen_roughness", 0.3), ("Normal", "normal", None),
                        ("Anisotropic", "specular_anisotropy", 0.0), ("Emission Color", "emission_color", (1.0, 1.0, 1.0)), ("Emission Strength", "emission", 0.0),
                        ("Diffuse Roughness", "diffuse_roughness", 0.0), ("Thin Film Thickness", "thin_film_thickness", 0.0), ("Thin Film IOR", "thin_film_IOR", 1.5)):
            put(k, a(q, d))
        put("Specular IOR Level", b.math("MULTIPLY", a("specular", 1.0), 0.5))
        o = a("opacity", (1.0, 1.0, 1.0))
        if not _white(o):
            put("Alpha", b.channel(o, 1) if link(o) or isinstance(o, tuple) else o)
        thin, bw, back = bool(a("thin_walled", False)), a("subsurface", 0.0), a("subsurface_color", (1.0, 1.0, 1.0))
    if isinstance(bw, tuple):
        bw = bw[0]
    if link(bw) or bw:
        if thin:                                            # a leaf, a curtain, paper: part of the light comes out on the other side
            t = b.new("ShaderNodeBsdfTranslucent")
            b.put(t.inputs["Color"], back)
            nl = p.inputs["Normal"].links
            if nl:
                nt.links.new(nl[0].from_socket, t.inputs["Normal"])
            m = b.new("ShaderNodeMixShader")
            m.location = (150, 0)
            b.put(m.inputs[0], bw)
            nt.links.new(p.outputs[0], m.inputs[1])
            nt.links.new(t.outputs[0], m.inputs[2])
            if not link(bw):                                # the shine lies over both halves, so it is not thinned out by the mix
                lv = p.inputs["Specular IOR Level"]
                if not lv.links:
                    lv.default_value = min(1.0, lv.default_value / max(0.2, 1 - bw))
            shader = m.outputs[0]
            al = p.inputs["Alpha"].links                    # cut-out leaves are cut on both halves
            if al or p.inputs["Alpha"].default_value < 1:
                src = al[0].from_socket if al else p.inputs["Alpha"].default_value
                for l in list(al):
                    nt.links.remove(l)
                p.inputs["Alpha"].default_value = 1.0
                tr = b.new("ShaderNodeBsdfTransparent")
                m2 = b.new("ShaderNodeMixShader")
                m2.location = (230, 0)
                b.put(m2.inputs[0], b.math("GREATER_THAN", src, 0.4) if link(src) else src)
                nt.links.new(tr.outputs[0], m2.inputs[1])
                nt.links.new(shader, m2.inputs[2])
                shader = m2.outputs[0]
            nt.links.new(shader, out.inputs["Surface"])
            return b.simple
        put("Subsurface Weight", bw)
        r = a("subsurface_radius", None)
        if isinstance(r, tuple):
            put("Subsurface Radius", r)
    nt.links.new(p.outputs[0], out.inputs["Surface"])
    return b.simple


# ------------------------------------------------------------------ what the engine calls
def load(path, name=None):
    """a material from a .mtlx file, ready to put on a shape. name: which one, when the file holds several"""
    ms = from_mtlx(path)
    if not ms:
        raise RuntimeError("There is no material in %s" % os.path.basename(path))
    k = name if name in ms else next(iter(ms))
    key = "MTLX_%s_%s" % (os.path.splitext(os.path.basename(path))[0], k)
    m = bpy.data.materials.get(key) or bpy.data.materials.new(key)
    m["mtlx_simple"] = ", ".join(sorted(set(translate(m, *ms[k]))))
    m["mtlx_file"], m["mtlx_name"] = path, k
    return m


def names(path):
    return list(from_mtlx(path))


def dress_usd(path, mats):
    """gives the materials of a USD file that was just opened their MaterialX look. mats: the materials the importer made. Returns how many"""
    n = 0
    try:
        nets = from_usd(path)
    except Exception:
        return 0
    for m in mats:
        k = m.name if m.name in nets else re.sub(r"\.\d{3}$", "", m.name)
        if k in nets:
            try:
                m["mtlx_simple"] = ", ".join(sorted(set(translate(m, *nets[k]))))
                m["mtlx_usd"], m["mtlx_prim"] = path, k            # so that it can be saved again word for word
                n += 1
            except Exception as e:
                print("MaterialX", m.name, repr(e))
    return n

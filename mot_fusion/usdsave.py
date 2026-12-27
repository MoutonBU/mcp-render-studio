"""Saving a scene as USD so that Houdini, Maya and other programs get it ready to render.
Shapes go through Blender's own exporter. What that exporter cannot do is done here: a plant that was only placed goes in as a reference to its own file (copies, wind and materials stay
as they were), MaterialX that came in with a USD file goes out word for word, and the plain MOT Forge surfaces become short, clean standard_surface materials."""
import math
import os
import re
import shutil

from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade, UsdUtils

try:
    from . import mtlxtools
except ImportError:
    import mtlxtools


def ident(s):
    s = re.sub(r"[^A-Za-z0-9_]", "_", s)
    return "_" + s if not s or s[0].isdigit() else s


def _copy(src, folder, taken):
    """a texture into the folder next to the scene; two different files with one name get two names"""
    b, k = os.path.basename(src), os.path.normcase(os.path.abspath(src))
    if k in taken:
        return taken[k]
    stem, ext = os.path.splitext(b)
    n = 1
    while b.lower() in {v.lower() for v in taken.values()}:
        n += 1
        b = "%s_%d%s" % (stem, n, ext)
    os.makedirs(folder, exist_ok=True)
    d = os.path.join(folder, b)
    if os.path.abspath(d) != os.path.abspath(src):
        shutil.copyfile(src, d)
    taken[k] = b
    return b


# ------------------------------------------------------------------ plants and other USD files that were only placed
def can_refer(sp):
    """an imported USD file without any change to its shape or surfaces"""
    return bool(sp.get("usd") and sp.get("own_mats") and not [m for m in sp.get("mods", []) if m.get("on", True)] and str(sp.get("src", "")).lower().endswith((".usd", ".usda", ".usdc", ".usdz"))
                and os.path.exists(sp["src"]))


def bring(src, out):
    """copies a USD file with everything it needs into '<scene>_assets' and gives the path of the copy. A file that reaches outside its own folder stays where it is"""
    base = os.path.dirname(os.path.abspath(src))
    stem = os.path.splitext(os.path.basename(src))[0]
    try:
        layers, assets, _missing = UsdUtils.ComputeAllDependencies(src)
    except Exception:
        return os.path.abspath(src)
    files = {os.path.abspath(l.realPath) for l in layers if l.realPath} | {os.path.abspath(str(a)) for a in assets}
    files = {f for f in files if os.path.isfile(f)}
    if not files or any(os.path.relpath(f, base).startswith("..") for f in files):
        return os.path.abspath(src)
    to = os.path.join(os.path.dirname(os.path.abspath(out)), os.path.splitext(os.path.basename(out))[0] + "_assets", stem)
    if os.path.abspath(to) == base:
        return os.path.abspath(src)
    for f in files:
        d = os.path.join(to, os.path.relpath(f, base))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copyfile(f, d)
    return os.path.join(to, os.path.basename(src))


def refer(st, root, sp, place, out):
    """one placed USD file, as a reference with its place, turn and size. The scene is Y up in metres; MOT Forge itself works Z up"""
    src = Usd.Stage.Open(sp["src"], Usd.Stage.LoadNone)
    f = float(UsdGeom.GetStageMetersPerUnit(src) or 1.0)
    zup = UsdGeom.GetStageUpAxis(src) == UsdGeom.Tokens.z
    path = root.AppendChild(ident(sp["name"]))
    x = UsdGeom.Xform.Define(st, path)
    pos, rot = (sp.get("pos") or [0, 0, 0], sp.get("rot") or 0.0) if place else ([0, 0, 0], 0.0)
    size = [float(s) for s in sp.get("size", [1, 1, 1])]
    lies = abs(UsdGeom.Xformable(st.GetPrimAtPath(root)).GetLocalTransformation()[1][1]) < 0.5          # Blender keeps its own Z up below a turned root; then the places are Z up as well
    if any(abs(float(p)) > 1e-9 for p in pos):
        x.AddTranslateOp().Set(Gf.Vec3d(*[float(p) for p in pos]) if lies else Gf.Vec3d(float(pos[0]), float(pos[2]), -float(pos[1])))
    if rot:
        (x.AddRotateZOp() if lies else x.AddRotateYOp()).Set(float(rot))
    if size != [1.0, 1.0, 1.0]:
        x.AddScaleOp().Set(Gf.Vec3f(*size) if lies else Gf.Vec3f(size[0], size[2], size[1]))
    inner = path.AppendChild("asset")                        # the file keeps its own frame: units and the axis that is up are matched one level higher
    if zup != lies or abs(f - 1) > 1e-6:
        turn = UsdGeom.Xform.Define(st, path.AppendChild("frame"))
        if zup != lies:
            turn.AddRotateXOp().Set(90.0 if lies else -90.0)
        if abs(f - 1) > 1e-6:
            turn.AddScaleOp().Set(Gf.Vec3f(f, f, f))
        inner = turn.GetPath().AppendChild("asset")
    inner = UsdGeom.Xform.Define(st, inner)
    q = bring(sp["src"], out)
    here = os.path.dirname(os.path.abspath(out))
    try:
        r = os.path.relpath(q, here).replace("\\", "/")
    except ValueError:                                       # another drive
        r = None
    r = "./" + r if r and not r.startswith("..") else q.replace("\\", "/")
    dp = src.GetDefaultPrim()
    if dp:
        inner.GetPrim().GetReferences().AddReference(r)
    else:
        top = [p for p in src.GetPseudoRoot().GetChildren()]
        for p in top:                                        # a file that names no main part: every part is brought in
            st.DefinePrim(inner.GetPath().AppendChild(p.GetName())).GetReferences().AddReference(r, p.GetPath())


# ------------------------------------------------------------------ materials
def _clear(prim, keep=("displayName",)):
    st = prim.GetStage()
    for c in list(prim.GetChildren()):
        st.RemovePrim(c.GetPath())
    for p in list(prim.GetProperties()):
        prim.RemoveProperty(p.GetName())


def original(st, prim, src, name, texdir, taken):
    """puts the material of the USD file it came from back in place"""
    so = Usd.Stage.Open(src, Usd.Stage.LoadNone)
    p = next((q for q in so.Traverse() if q.IsA(UsdShade.Material) and q.GetName() == name), None) if so else None
    if not p:
        return False
    flat = so.Flatten()
    if not flat.GetPrimAtPath(p.GetPath()):
        return False
    dst, base = st.GetRootLayer(), os.path.dirname(os.path.abspath(src))
    keep = prim.GetPath()
    if not Sdf.CopySpec(flat, p.GetPath(), dst, keep):
        return False
    for q in Usd.PrimRange(st.GetPrimAtPath(keep)):
        for a in q.GetAttributes():
            v = a.Get() if a.GetTypeName() == Sdf.ValueTypeNames.Asset else None
            if not v or not v.path:
                continue
            f = v.path if os.path.isabs(v.path) else os.path.join(base, v.path)
            if os.path.isfile(f):
                a.Set(Sdf.AssetPath("./textures/" + _copy(f, texdir, taken)))
    return True


UT = {"color3": "Color3f", "color4": "Color4f", "vector2": "Float2", "vector3": "Float3", "vector4": "Float4", "float": "Float", "integer": "Int", "boolean": "Bool", "string": "String",
      "filename": "Asset"}
SAME = ("image tiledimage triplanarprojection constant ramplr ramptb ramp4 splitlr splittb cellnoise2d cellnoise3d worleynoise2d worleynoise3d unifiednoise2d unifiednoise3d geompropvalue geomcolor "
        "position normal tangent bitangent texcoord place2d rotate2d rotate3d combine2 combine3 combine4 normalize crossproduct saturate hsvadjust hsvtorgb rgbtohsv colorcorrect premult unpremult "
        "plus minus difference burn dodge screen overlay inside outside sin cos tan asin acos atan2 sqrt ln exp sign floor ceil absval blur heighttonormal bump time frame").split()
FA = {k: a for k, a in [(c, "in2") for c in "add subtract multiply divide modulo power safepower min max".split()] + [("clamp", "low"), ("smoothstep", "low"), ("remap", "inlow"), ("range", "inlow"),
      ("contrast", "amount"), ("invert", "amount"), ("noise2d", "amplitude"), ("noise3d", "amplitude"), ("fractal2d", "amplitude"), ("fractal3d", "amplitude")]}


def node_id(n):
    """the name of the MaterialX node definition for a node of a .mtlx file, or None when this program does not know the kind"""
    c, t = n.cat, n.typ
    if c in ("standard_surface", "open_pbr_surface", "gltf_pbr", "UsdPreviewSurface"):
        return "ND_%s_surfaceshader" % c
    if c == "surface_unlit":
        return "ND_surface_unlit"
    if c in SAME:
        return "ND_%s_%s" % (c, t)
    if c in FA:
        f = next((v for k, v in n.tin.items() if k in (FA[c], "in2", "high", "inhigh", "outlow", "outhigh", "pivot")), "")
        return "ND_%s_%s%s" % (c, t, "FA" if f == "float" and t != "float" else "")
    if c == "mix":
        return "ND_mix_%s%s" % (t, "_" + t if t != "float" and n.tin.get("mix") == t else "")
    if c == "normalmap":
        old = tuple(int(x) for x in (n.ver.split(".") + ["0"])[:2]) < (1, 39)
        return "ND_normalmap" if old else "ND_normalmap_%s" % (n.tin.get("scale") or "float")
    if c in ("extract", "luminance", "magnitude", "separate2", "separate3", "separate4") and n.tin.get("in"):
        return "ND_%s_%s" % (c, n.tin["in"])
    if c == "dotproduct" and n.tin.get("in1"):
        return "ND_dotproduct_" + n.tin["in1"]
    if c == "convert" and n.tin.get("in"):
        return "ND_convert_%s_%s" % (n.tin["in"], t)
    if c in ("ifgreater", "ifgreatereq", "ifequal"):
        return "ND_%s_%s%s" % (c, t, {"integer": "I", "boolean": "B"}.get(n.tin.get("value1"), ""))
    if c == "switch":
        return "ND_switch_%s%s" % (t, "I" if n.tin.get("which") == "integer" else "")
    return None


def document(st, prim, path, name, texdir, taken):
    """writes a material of a .mtlx file into the scene node by node, instead of the longer copy that went through Blender. A file with kinds of nodes it does not know keeps Blender's version"""
    ms = mtlxtools.from_mtlx(path)
    if name not in ms:
        return False
    nodes, top = ms[name]
    order, todo = [], [top]
    while todo:
        k = todo.pop()
        if k in order:
            continue
        if k not in nodes or not node_id(nodes[k]):
            return False
        if any(v[0] == "v" and nodes[k].tin.get(i) not in UT for i, v in nodes[k].inp.items()):
            return False
        order.append(k)
        todo += [v[1] for v in nodes[k].inp.values() if v[0] == "n"]
    m = UsdShade.Material(prim)
    out = m.CreateSurfaceOutput("mtlx")
    out.ClearSources()
    for c in list(prim.GetChildren()):                       # what Blender wrote for MaterialX; its preview surface stays
        if c.GetName().startswith("bnode_") or c.IsA(UsdShade.NodeGraph):
            st.RemovePrim(c.GetPath())
    if not prim.HasAPI("MaterialXConfigAPI"):
        prim.AddAppliedSchema("MaterialXConfigAPI")
    prim.CreateAttribute("config:mtlx:version", Sdf.ValueTypeNames.String, False).Set(".".join(nodes[top].ver.split(".")[:2]))
    T, at = Sdf.ValueTypeNames, {}
    for i, k in enumerate(order):
        s = at[k] = UsdShade.Shader.Define(st, prim.GetPath().AppendChild("mtlx_" + ident(k)))
        s.CreateIdAttr(node_id(nodes[k]))
    for k in order:
        n, s = nodes[k], at[k]
        for i, v in n.inp.items():
            t = n.tin.get(i, "float")
            q = s.CreateInput(i, getattr(T, UT.get(t, "Float")))
            if v[0] == "n":
                src = nodes[v[1]]
                o = v[2] or "out"
                ot = src.typ if src.typ in UT else {"separate2": "float", "separate3": "float", "separate4": "float"}.get(src.cat, t)
                q.ConnectToSource(at[v[1]].CreateOutput(o, getattr(T, UT.get(ot, "Float"))))
                continue
            w = v[1]
            if t == "filename":
                if os.path.isfile(w):
                    w = "./textures/" + _copy(w, texdir, taken)
                w = Sdf.AssetPath(w)
            elif t in ("integer", "boolean"):
                w = int(w) if t == "integer" else bool(w)
            elif t in ("color3", "vector3", "color4", "vector4", "vector2"):
                cls = {"2": Gf.Vec2f, "3": Gf.Vec3f, "4": Gf.Vec4f}[t[-1]]
                w = cls(*[float(x) for x in w]) if isinstance(w, tuple) else cls(float(w))
            q.Set(w)
            if v[2] and t in ("filename", "color3", "color4"):
                q.GetAttr().SetColorSpace(v[2])
    out.ConnectToSource(at[top].CreateOutput("out", T.Token))
    return True


def _lin(c):
    return tuple(max(0.0, float(x) / 255.0) for x in c[:3])


def plain(st, prim, color, mat, texdir, taken):
    """the surface of a MOT Forge shape: colour, roughness, metal, glass, glow, and a picture that is laid on from three sides"""
    _clear(prim)
    T = Sdf.ValueTypeNames
    m = UsdShade.Material(prim)
    base = prim.GetPath()
    prim.AddAppliedSchema("MaterialXConfigAPI")
    prim.CreateAttribute("config:mtlx:version", T.String, False).Set("1.38")
    c = Gf.Vec3f(*_lin(color))
    rough, metal, glass, glow = (float(mat.get(k, d)) for k, d in (("rough", 0.55), ("metal", 0.0), ("glass", 0.0), ("glow", 0.0)))
    s = UsdShade.Shader.Define(st, base.AppendChild("mtlx_surface"))
    s.CreateIdAttr("ND_standard_surface_surfaceshader")
    col = s.CreateInput("base_color", T.Color3f)
    s.CreateInput("base", T.Float).Set(1.0)
    s.CreateInput("specular_roughness", T.Float).Set(rough)
    s.CreateInput("metalness", T.Float).Set(metal)
    if glass:
        s.CreateInput("transmission", T.Float).Set(glass)
        s.CreateInput("transmission_color", T.Color3f).Set(c)
    if glow:
        s.CreateInput("emission", T.Float).Set(glow)
        s.CreateInput("emission_color", T.Color3f).Set(c)
    p = UsdShade.Shader.Define(st, base.AppendChild("preview_surface"))
    p.CreateIdAttr("UsdPreviewSurface")
    p.CreateInput("diffuseColor", T.Color3f).Set(c)
    p.CreateInput("roughness", T.Float).Set(rough)
    p.CreateInput("metallic", T.Float).Set(metal)
    p.CreateInput("opacity", T.Float).Set(max(0.15, 1.0 - 0.85 * glass))
    if glow:
        p.CreateInput("emissiveColor", T.Color3f).Set(c * min(1.0, glow))
    tex = mat.get("tex", "")
    if tex and os.path.isfile(tex):
        k = 1.0 / max(0.01, float(mat.get("tex_scale", 1.0)))
        pos = UsdShade.Shader.Define(st, base.AppendChild("position"))
        pos.CreateIdAttr("ND_position_vector3")
        pos.CreateInput("space", T.String).Set("object")
        pos.CreateOutput("out", T.Float3)
        mul = UsdShade.Shader.Define(st, base.AppendChild("size"))
        mul.CreateIdAttr("ND_multiply_vector3FA")
        mul.CreateInput("in1", T.Float3).ConnectToSource(pos.ConnectableAPI(), "out")
        mul.CreateInput("in2", T.Float).Set(k)
        mul.CreateOutput("out", T.Float3)
        tri = UsdShade.Shader.Define(st, base.AppendChild("picture"))
        tri.CreateIdAttr("ND_triplanarprojection_color3")
        f = Sdf.AssetPath("./textures/" + _copy(tex, texdir, taken))
        for a in ("filex", "filey", "filez"):
            i = tri.CreateInput(a, T.Asset)
            i.Set(f)
            i.GetAttr().SetColorSpace("srgb_texture")
        tri.CreateInput("position", T.Float3).ConnectToSource(mul.ConnectableAPI(), "out")
        tri.CreateInput("blend", T.Float).Set(0.2)
        tri.CreateOutput("out", T.Color3f)
        col.ConnectToSource(tri.ConnectableAPI(), "out")
    else:
        col.Set(c)
    m.CreateSurfaceOutput("mtlx").ConnectToSource(s.CreateOutput("out", T.Token))
    m.CreateSurfaceOutput().ConnectToSource(p.CreateOutput("surface", T.Token))
    return True


def finish(out, referred, place, origin, simple, files=None, before=()):
    """out: the file Blender wrote, or None-existent when every shape goes in as a reference.  origin: {material name: (usd file, name in it)}
    simple: {material name: (colour, settings)}.  files: {material name: (.mtlx file, name in it)}.  before: what already lay in the textures folder"""
    if os.path.exists(out):
        st = Usd.Stage.Open(out)
    else:
        st = Usd.Stage.CreateNew(out)
        UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.y)
        UsdGeom.SetStageMetersPerUnit(st, 1.0)
        st.SetDefaultPrim(UsdGeom.Xform.Define(st, "/root").GetPrim())
    root = st.GetDefaultPrim().GetPath() if st.GetDefaultPrim() else Sdf.Path("/root")
    texdir, taken = os.path.join(os.path.dirname(os.path.abspath(out)), "textures"), {}
    origin, simple, files = ({ident(k): v for k, v in d.items()} for d in (origin, simple, files or {}))
    for p in [q for q in st.Traverse() if q.IsA(UsdShade.Material) and q.GetName() not in origin and q.GetName() not in simple]:            # pictures Blender itself wrote keep their names
        for q in Usd.PrimRange(p):
            for a in q.GetAttributes():
                v = a.Get() if a.GetTypeName() == Sdf.ValueTypeNames.Asset else None
                if v and v.path:
                    b = os.path.basename(v.path)
                    taken["blender:" + b] = b
    for p in [q.GetPath() for q in st.Traverse() if q.IsA(UsdShade.Material)]:
        prim = st.GetPrimAtPath(p)
        try:
            if p.name in origin:
                original(st, prim, *origin[p.name], texdir, taken)
            elif p.name in files:
                document(st, prim, *files[p.name], texdir, taken)
            elif p.name in simple:
                plain(st, prim, *simple[p.name], texdir, taken)
        except Exception as e:
            print("USD material", p, repr(e))
    for sp in referred:
        refer(st, root, sp, place, out)
    st.GetRootLayer().Save()
    if os.path.isdir(texdir):                                # pictures of materials that were replaced: only what this export itself wrote is cleared away
        need = set(taken.values())
        for f in set(os.listdir(texdir)) - set(before) - need:
            try:
                os.remove(os.path.join(texdir, f))
            except OSError:
                pass
        if not os.listdir(texdir):
            os.rmdir(texdir)

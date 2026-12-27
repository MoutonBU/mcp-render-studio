"""MaterialX in MOT Forge: reading .mtlx, translating for Cycles, and saving a scene as USD. Needs the bpy module; skipped where it is not installed."""
import os

import pytest

bpy = pytest.importorskip("bpy")
from mot_fusion import mtlxtools, usdsave          # noqa: E402

DOC = """<?xml version="1.0"?>
<materialx version="1.38" colorspace="lin_rec709">
  <nodegraph name="NG">
    <position name="pos" type="vector3"/>
    <multiply name="sc" type="vector3"><input name="in1" type="vector3" nodename="pos"/><input name="in2" type="float" value="4"/></multiply>
    <fractal3d name="fr" type="float"><input name="position" type="vector3" nodename="sc"/><input name="octaves" type="integer" value="4"/></fractal3d>
    <mix name="mx" type="color3"><input name="bg" type="color3" value="0.8, 0.8, 0.75"/><input name="fg" type="color3" value="0.05, 0.1, 0.3"/><input name="mix" type="float" nodename="fr"/></mix>
    <output name="out" type="color3" nodename="mx"/>
  </nodegraph>
  <standard_surface name="S" type="surfaceshader"><input name="base_color" type="color3" nodegraph="NG" output="out"/><input name="specular_roughness" type="float" value="0.15"/></standard_surface>
  <surfacematerial name="Marble" type="material"><input name="surfaceshader" type="surfaceshader" nodename="S"/></surfacematerial>
</materialx>"""


@pytest.fixture
def marble(tmp_path):
    p = tmp_path / "marble.mtlx"
    p.write_text(DOC)
    return str(p)


def test_read_and_translate(marble):
    assert mtlxtools.names(marble) == ["Marble"]
    m = mtlxtools.load(marble)
    assert m["mtlx_simple"] == ""
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    assert b.inputs["Base Color"].links and abs(b.inputs["Roughness"].default_value - 0.15) < 1e-5


def test_node_names(marble):
    nodes, top = mtlxtools.from_mtlx(marble)["Marble"]
    ids = {usdsave.node_id(n) for n in nodes.values() if n.cat != "surfacematerial"}
    assert ids == {"ND_position_vector3", "ND_multiply_vector3FA", "ND_fractal3d_float", "ND_mix_color3", "ND_standard_surface_surfaceshader"}


def test_scene_to_usd_and_back(tmp_path, marble):
    out = str(tmp_path / "scene.usda")
    st = usdsave.Usd.Stage.CreateNew(out)
    root = usdsave.UsdGeom.Xform.Define(st, "/root").GetPrim()
    st.SetDefaultPrim(root)
    for n in ("Stone", "Paint"):
        usdsave.UsdShade.Material.Define(st, "/root/_materials/" + n)
    st.GetRootLayer().Save()
    plant = tmp_path / "plant" / "plant.usda"
    plant.parent.mkdir()
    plant.write_text('#usda 1.0\n(\n defaultPrim = "Plant"\n metersPerUnit = 1\n upAxis = "Y"\n)\ndef Xform "Plant"\n{\n def Cube "c"\n {\n  double size = 1\n }\n}\n')
    sp = {"name": "my plant", "usd": True, "own_mats": True, "src": str(plant), "mods": [], "pos": [1, 2, 3], "rot": 90, "size": [2, 2, 2]}
    assert usdsave.can_refer(sp) and not usdsave.can_refer(dict(sp, mods=[{"name": "Bend", "on": True}]))
    usdsave.finish(out, [sp], True, {}, {"Paint": ([200, 40, 30], {"rough": 0.3, "glass": 0.0})}, {"Stone": (marble, "Marble")})
    nets = mtlxtools.from_usd(out)
    assert set(nets) == {"Stone", "Paint"}
    nodes, top = nets["Stone"]
    assert nodes[top].cat == "standard_surface" and len(nodes) == 5
    st = usdsave.Usd.Stage.Open(out)
    p = st.GetPrimAtPath("/root/my_plant/asset/c")
    assert p and os.path.exists(tmp_path / "scene_assets" / "plant" / "plant.usda")
    m = usdsave.UsdGeom.Xformable(p).ComputeLocalToWorldTransform(usdsave.Usd.TimeCode.Default())
    assert [round(x, 4) for x in m.ExtractTranslation()] == [1, 3, -2]           # Z up in MOT Forge, Y up in the file

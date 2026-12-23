# PyInstaller spec - builds the folder dist/MOT_Studio_Render
import glob as _glob
import os as _os
datas = [("MOT-Flora.html", "."), ("mot_h3_v2.py", "."), ("version.txt", "."), ("app_config.json", "."), ("RELEASE_NOTES.md", "."), ("obvpm_pack", "obvpm_pack"), ("mot_nodes", "mot_nodes"), ("howto", "howto"), ("mot_fusion", "mot_fusion"), ("mot_logo.png", ".")]   # obvpm_pack: the node packs and workflows of the obvpm Timeline (copied, not downloaded)
try:                                                    # the small ffmpeg that joins and upscales video clips
    from PyInstaller.utils.hooks import collect_data_files as _cdf
    datas += _cdf("imageio_ffmpeg")
except Exception:
    pass
try:                                                    # the 3D model readers of the Site viewer (ifcopenshell carries compiled parts)
    from PyInstaller.utils.hooks import collect_all as _ca
    _bins = []
    for _m in ("ifcopenshell", "trimesh", "onnxruntime", "numpy"):
        _d, _b, _h = _ca(_m)
        datas += _d
        _bins += _b
except Exception:
    _bins = []
# Every program module goes in (some are opened by name at run time and PyInstaller cannot see those)
hidden = [_os.path.splitext(_os.path.basename(f))[0] for f in _glob.glob("*.py") if _os.path.basename(f) not in ("launcher.py", "release_kind.py")]
a = Analysis(["launcher.py"], datas=datas, binaries=_bins, hiddenimports=hidden + ["OpenEXR", "PyOpenColorIO", "mot_studio_render", "PySide6.QtSvg", "trimesh", "ifcopenshell", "ifcopenshell.geom", "onnxruntime", "imageio_ffmpeg", "PIL", "numpy", "sounddevice", "pywhispercpp", "pywhispercpp.model", "websocket", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebChannel", "PySide6.QtMultimedia", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets"],
             excludes=["tkinter", "PySide6.Qt3DCore", "PySide6.QtMultimedia",
                       "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtPdf", "PySide6.QtPdfWidgets", "IPython", "pytest", "sphinx", "PyQt5", "PyQt6"])      # numpy stays IN: the Room viewer, Show changes and Distant faces need it
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="MOT_Studio_Render", console=False, icon="mot_logo.ico")
coll = COLLECT(exe, a.binaries, a.datas, name="MOT_Studio_Render")
# MOT Flora cannot open without these, so a build that lacks them stops here
for _need in ("QtWebEngineProcess.exe", "qtwebengine_resources.pak", "MOT-Flora.html"):
    if not _glob.glob(_os.path.join(DISTPATH, "MOT_Studio_Render", "**", _need), recursive=True):
        raise SystemExit("The build has no " + _need)

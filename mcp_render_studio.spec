# PyInstaller spec - builds the folder dist/MCP_Render_Studio
import glob as _glob
import os as _os
datas = [("version.txt", "."), ("app_config.json", "."), ("RELEASE_NOTES.md", ".")]
try:                                                    # the small ffmpeg that joins and upscales video clips
    from PyInstaller.utils.hooks import collect_data_files as _cdf
    datas += _cdf("imageio_ffmpeg")
except Exception:
    pass
# Every program module goes in (some are opened by name at run time and PyInstaller cannot see those)
hidden = [_os.path.splitext(_os.path.basename(f))[0] for f in _glob.glob("*.py") if _os.path.basename(f) not in ("launcher.py", "release_kind.py")]
a = Analysis(["launcher.py"], datas=datas, hiddenimports=hidden + ["mcp_render_studio", "PySide6.QtSvg", "imageio_ffmpeg", "PIL", "numpy", "sounddevice", "pywhispercpp", "pywhispercpp.model"],
             excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQuick", "PySide6.QtQml", "PySide6.Qt3DCore", "PySide6.QtMultimedia",
                       "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtPdf", "PySide6.QtPdfWidgets", "IPython", "pytest", "sphinx", "PyQt5", "PyQt6", "numpy"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="MCP_Render_Studio", console=False, icon="mcp_logo.ico")
coll = COLLECT(exe, a.binaries, a.datas, name="MCP_Render_Studio")

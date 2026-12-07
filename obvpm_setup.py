"""The obvpm Timeline for MiniMax H3 (chanon/comfyui-obvpm-timeline), run as a copy inside this program's engine: the node packs and the workflow ship with the installer
(folder obvpm_pack), so nothing is downloaded. They are copied into ComfyUI's custom_nodes folder and workflow list, the engine restarts to see them, and ComfyUI opens in
the browser, where the workflow has its own timeline editor. The packs keep their own licences (see obvpm_pack/README.txt)."""
import os
import shutil
import sys

PACKS = ["comfyui-obvpm-timeline", "comfyui-obvpm", "ComfyUI-KJNodes", "Comfyui_Minimax_h3_latent_Upscaler", "ComfyUI-MiniMax-H3-Turbo", "ComfyUI-Spectrum-MiniMax-H3", "rgthree-comfy"]
CONFLICT = "Comfyui_Minimax_h3_latent_Upscaler-Plus"       # registers the same node name with other widgets; only one of the two can be installed
STAMP = ".mot_bundled"


def bundle_dir():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    return os.path.join(base, "obvpm_pack")


def comfy_main(folder):
    if not folder:
        return ""
    return folder if os.path.exists(os.path.join(folder, "main.py")) else os.path.join(folder, "ComfyUI")


def _marker(pack):
    """Changes whenever the bundled copy changes (its newest file time and size), so an updated installer refreshes the engine's copy."""
    n, t = 0, 0
    for r, _d, fs in os.walk(os.path.join(bundle_dir(), pack)):
        for f in fs:
            try:
                st = os.stat(os.path.join(r, f))
                n += st.st_size
                t = max(t, int(st.st_mtime))
            except OSError:
                pass
    return "%d-%d" % (n, t)


def workflows():
    d = os.path.join(bundle_dir(), "workflows")
    return sorted(os.listdir(d)) if os.path.isdir(d) else []


MOT_NODES = "mot_nodes"                                   # MOT Studio's own ComfyUI nodes (written for this program, not part of obvpm_pack)


def own_dir():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    return os.path.join(base, MOT_NODES)


def install_own(folder):
    """Copies MOT Studio's own node folder into the engine's custom_nodes (only when missing or changed). Returns True when something was copied (the engine must restart)."""
    main = comfy_main(folder)
    src, dst = own_dir(), os.path.join(main, "custom_nodes", MOT_NODES)
    if not main or not os.path.isdir(main) or not os.path.isdir(src):
        raise RuntimeError("The MOT node files are not part of this copy of the program. Install the latest installer.")
    n, t = 0, 0
    for r, _d, fs in os.walk(src):
        for f in fs:
            if f.endswith(".py"):
                st = os.stat(os.path.join(r, f))
                n += st.st_size
                t = max(t, int(st.st_mtime))
    mk = "%d-%d" % (n, t)
    try:
        have = open(os.path.join(dst, STAMP), encoding="utf-8").read().strip()
    except OSError:
        have = ""
    if os.path.isdir(dst) and have == mk:
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    with open(os.path.join(dst, STAMP), "w", encoding="utf-8") as f:
        f.write(mk)
    return True


def install_pack(folder, pack):
    """Copies one bundled pack into the engine's custom_nodes folder (only when missing or older). Returns True when something was copied, which needs an engine restart."""
    main = comfy_main(folder)
    src, dst = os.path.join(bundle_dir(), pack), os.path.join(main, "custom_nodes", pack)
    if not main or not os.path.isdir(main) or not os.path.isdir(src):
        raise RuntimeError("The %s files are not part of this copy of the program. Install the latest installer." % pack)
    mk = _marker(pack)
    try:
        have = open(os.path.join(dst, STAMP), encoding="utf-8").read().strip()
    except OSError:
        have = ""
    if os.path.isdir(dst) and have == mk:
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst)
    with open(os.path.join(dst, STAMP), "w", encoding="utf-8") as f:
        f.write(mk)
    return True


def ready_2d_upscaler(folder, url, prog=lambda s: None):
    """Makes sure the engine has the 2D H3 latent upscaler node: copies the program's own node folder (mot_nodes) and restarts the engine when it was new. Returns '' or a message."""
    import time
    import mot_studio_render as M
    if install_own(folder):
        prog("Adding MOT Studio's own nodes to the engine...")
        M.restart_engine_later()
        time.sleep(2)
        return M.ensure_comfy(url, folder)
    return ""


def install(folder):
    """Copies the packs that are missing or older into custom_nodes and the workflows into ComfyUI's workflow list. Returns (changed, notes, first workflow name)."""
    main = comfy_main(folder)
    if not main or not os.path.isdir(main):
        raise RuntimeError("ComfyUI's folder was not found. Install the built-in engine, or set the folder under Models.")
    if not os.path.isdir(bundle_dir()):
        raise RuntimeError("The obvpm Timeline files are not part of this copy of the program (folder obvpm_pack). Install the latest installer.")
    cn = os.path.join(main, "custom_nodes")
    os.makedirs(cn, exist_ok=True)
    changed, notes = False, []
    for p in PACKS:
        src, dst = os.path.join(bundle_dir(), p), os.path.join(cn, p)
        if not os.path.isdir(src):
            raise RuntimeError("The bundled pack %s is missing." % p)
        mk = _marker(p)
        try:
            have = open(os.path.join(dst, STAMP), encoding="utf-8").read().strip()
        except OSError:
            have = ""
        if os.path.isdir(dst) and have == mk:
            continue
        if os.path.isdir(dst) and not have:
            notes.append("%s was already in custom_nodes and was replaced by the bundled copy." % p)
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(src, dst)
        with open(os.path.join(dst, STAMP), "w", encoding="utf-8") as f:
            f.write(mk)
        changed = True
    if os.path.isdir(os.path.join(cn, CONFLICT)):
        notes.append("The '-Plus' latent upscaler fork is in custom_nodes too. The timeline needs the original one: remove the folder %s." % CONFLICT)
    wd = os.path.join(main, "user", "default", "workflows")
    os.makedirs(wd, exist_ok=True)
    names = workflows()
    for n in names:
        shutil.copyfile(os.path.join(bundle_dir(), "workflows", n), os.path.join(wd, n))
    main_wf = next((n for n in names if n.endswith("-012-pro.json")), names[0] if names else "")
    return changed, notes, main_wf

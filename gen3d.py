"""Picture to 3D object with a generator that runs in the ComfyUI engine (TRELLIS.2, Hunyuan3D, anything that ends in a Save 3D / Save GLB node).
The program does not carry the generator's nodes: you install them once in the engine (for TRELLIS.2 on a 24 GB card such as the 4090: the community node pack ComfyUI-Trellis2 by visualbruno or PozzettiAndrea's ComfyUI-TRELLIS2, with its model files),
build the small workflow  Load Image -> (remove background) -> TRELLIS image to 3D -> Save GLB  in ComfyUI, put {{image}} in the Load Image node's image field and use "Save (API Format)".
This module then sends your picture through that workflow, waits for the .glb, and reads it back WITH its baked colours for the Room viewer."""
import json
import os
import random
import time
import urllib.parse

import numpy as np

MESH_EXT = (".glb", ".gltf", ".obj", ".ply")
HOW = ("One-time setup in the engine (ComfyUI):\n"
       "1. Install a TRELLIS.2 node pack (ComfyUI Manager: search TRELLIS; or visualbruno/ComfyUI-Trellis2, PozzettiAndrea/ComfyUI-TRELLIS2) and let it fetch its models. TRELLIS.2 needs about 9 to 24 GB of graphics memory, the RTX 4090 is fine. "
       "(Hunyuan3D 2.1 makes slightly better textures but its textured pipeline wants about 29 GB, more than the 4090 has.)\n"
       "2. In ComfyUI build: Load Image -> TRELLIS image to 3D (with its texture / PBR step) -> Save GLB. A remove-background node before it helps a lot.\n"
       "3. In the Load Image node type  {{image}}  as the image name, then use Save (API Format) and pick that file here. It is remembered.")


def workflow_file():
    import mot_studio_render as M
    return os.path.join(M.DATA_DIR, "img3d_workflow.json")


def saved_workflow():
    p = workflow_file()
    return p if os.path.isfile(p) else ""


def remember(path):
    """Checks the chosen workflow file and keeps a copy; returns '' or a plain message."""
    try:
        txt = open(path, encoding="utf-8").read()
        json.loads(txt)
    except Exception as ex:
        return "That is not a ComfyUI workflow file: %s" % str(ex)[:120]
    if "{{image}}" not in txt:
        return "The workflow has no {{image}}. In the Load Image node type {{image}} as the image name, then save it again with Save (API Format)."
    if '"class_type"' not in txt:
        return "This looks like the normal workflow save. Use Save (API Format) in ComfyUI."
    open(workflow_file(), "w", encoding="utf-8").write(txt)
    return ""


def _files(node):
    """Every output file entry of a history node that is a 3D file."""
    out = []

    def walk(v):
        if isinstance(v, dict):
            if str(v.get("filename", "")).lower().endswith(MESH_EXT):
                out.append(v)
            else:
                for x in v.values():
                    walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(node)
    return out


def builtin_missing(folder):
    """The TRELLIS.2 model files not yet in the engine's models folder (names), or [] when all are there."""
    out = []
    for sub, fn, _u in __import__("trellis2_wf").FILES:
        if not os.path.isfile(os.path.join(folder, "ComfyUI", "models", sub, fn)) and not os.path.isfile(os.path.join(folder, "models", sub, fn)):
            out.append(fn)
    return out


def builtin_workflow(whole=False):
    """TRELLIS.2 as built into ComfyUI itself: a fresh copy of the ready workflow with random seeds.
    whole=True: no background removal and no crop to the foreground, so the whole picture (a whole room) is what the generator builds, not just the biggest piece of furniture."""
    import copy
    import trellis2_wf
    wf = copy.deepcopy(trellis2_wf.WORKFLOW)
    if whole:
        wf["299"]["inputs"]["image"] = ["122", 0]
        for k in ("302", "303", "312", "192", "193"):
            wf.pop(k, None)
    for n in wf.values():
        if n.get("class_type") == "KSampler":
            n["inputs"]["seed"] = random.randint(1, 2 ** 31 - 1)
    return wf


def run(picture, progress=None, timeout=1800, whole=False):
    """Sends the picture through the chosen workflow (or, when none is chosen, the built-in TRELLIS.2 one) in the local engine; returns the path of the .glb it made."""
    import comfy_client as CC
    import mot_studio_render as M
    wf_path = saved_workflow()
    wf = json.loads(open(wf_path, encoding="utf-8").read()) if wf_path else builtin_workflow(whole)
    url, folder = M.comfy_target()
    if progress:
        progress("Starting the engine...")
    msg = M.ensure_comfy(url, folder)
    if msg:
        raise RuntimeError(msg)
    c = CC.ComfyClient(url)
    with open(picture, "rb") as f:
        raw = f.read()
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if whole and not wf_path:                                            # the whole picture on a square dark canvas with a margin (the generator takes a square picture), as the cropped piece always was
        side = int(max(im.width, im.height) * 1.1)
        sq = Image.new("RGB", (side, side), (0, 0, 0))
        sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
        im = sq.resize((1024, 1024), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    name = c.upload("room_to_3d.png", buf.getvalue())
    wf = CC.fill_workflow(wf, {"seed": random.randint(1, 2 ** 31 - 1), "width": im.width, "height": im.height, "prompt": "", "image": name}) if wf_path else json.loads(json.dumps(wf).replace("{{image}}", name))
    if progress:
        progress("Generating the 3D object (a minute or two)...")
    pid = c.queue(wf)
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(1.5)
        if progress:
            progress("Generating the 3D object... %d s" % (time.time() - t0))
        try:
            with c._req("/history/" + pid) as r:
                h = json.loads(r.read().decode("utf-8")).get(pid)
        except Exception:
            continue
        if not h:
            continue
        st = h.get("status", {})
        if st.get("status_str") == "error":
            for m in st.get("messages", []):
                if m and m[0] == "execution_error":
                    raise RuntimeError("The engine stopped: " + str(m[1].get("exception_message") or "error").strip()[:500])
            raise RuntimeError("The engine reported an error.")
        files = [f for node in (h.get("outputs") or {}).values() for f in _files(node) if f.get("type") != "temp"]
        if files:
            f = files[0]
            q = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""), "type": f.get("type", "output")})
            with c._req("/view?" + q, timeout=300) as r:
                data = r.read()
            import site_guide as S
            out = os.path.join(S.cache_dir("generated3d"), "obj_%d%s" % (int(time.time()), os.path.splitext(f["filename"])[1].lower()))
            with open(out, "wb") as fh:
                fh.write(data)
            return out
        if st.get("completed"):
            raise RuntimeError("The workflow finished but saved no 3D file. It needs a Save GLB (or Save 3D model) node at the end.")
    raise RuntimeError("Timed out waiting for the 3D generator.")


def load_colored(path, fit=None):
    """(soup, info) from a GLB / glTF / OBJ / PLY with its baked texture colours (trimesh samples the texture at every point). z up, centred on the ground at 0,0 with its base at z = 0.
    fit = the largest dimension in metres to scale it to (generated objects have no real size)."""
    import trimesh
    sc = trimesh.load(path, force="scene")
    geoms = list(sc.dump()) if hasattr(sc, "dump") else [sc]
    Vs, Fs, Cs, base = [], [], [], 0
    for g in geoms:
        if not hasattr(g, "faces") or len(g.faces) == 0:
            continue
        try:
            vc = np.asarray(g.visual.to_color().vertex_colors)[:, :3]
        except Exception:
            vc = np.full((len(g.vertices), 3), 205, dtype=np.uint8)
        Vs.append(np.asarray(g.vertices, dtype=np.float64))
        Fs.append(np.asarray(g.faces, dtype=np.int64) + base)
        Cs.append(vc.astype(np.uint8))
        base += len(g.vertices)
    if not Vs:
        raise RuntimeError("That file has no 3D surfaces in it.")
    V = np.concatenate(Vs)
    F = np.concatenate(Fs)
    VC = np.concatenate(Cs)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], axis=1)              # glTF is y-up: make it z-up
    mn, mx = V.min(axis=0), V.max(axis=0)
    size = float((mx - mn).max())
    k = (fit / size) if (fit and size > 0) else 1.0
    V = (V - np.array([(mn[0] + mx[0]) / 2.0, (mn[1] + mx[1]) / 2.0, mn[2]])) * k
    col = VC[F].astype(np.float64).mean(axis=1).astype(np.uint8)       # one colour per triangle: the mean of its three corners
    d = (mx - mn) * k
    return (V.astype(np.float32), F.astype(np.int32), col), "%d triangles, %.2f x %.2f m on the ground, %.2f m tall" % (len(F), d[0], d[1], d[2])

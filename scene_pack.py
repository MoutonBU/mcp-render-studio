"""Portable .motscene archives. Only numbered local files are extracted."""
import json
import os
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile, ZIP_STORED

EXTENSIONS = set(".png .jpg .jpeg .webp .bmp .tif .tiff .exr .hdr .gif .avif .mp4 .mov .mkv .webm .avi .mp3 .wav .flac .ogg .m4a .aac .obj .fbx .glb .ifc .ply .stl .usdz .abc".split())
FIELDS = {"path","orig_path","source","image","file","video","audio","mask","history","approved","shots","reference","refs","mesh","depth","render"}
SIDES = (".scene.npz",".source.npz")


def links(value, field=""):
    if isinstance(value,dict):
        for key,item in value.items():
            yield from links(item,field if field=="shots" else key)
    elif isinstance(value,list):
        for item in value:
            yield from links(item,field)
    elif isinstance(value,str) and (field in FIELDS or field.endswith("_path")):
        if len(value)<4096 and "\n" not in value and Path(value).suffix.lower() in EXTENSIONS:
            yield value


def remap(value, mapping):
    if isinstance(value,dict):
        return {mapping.get(k,k):remap(v,mapping) for k,v in value.items()}
    if isinstance(value,list):
        return [remap(v,mapping) for v in value]
    return mapping.get(value,value) if isinstance(value,str) else value


def pack(doc, store, dest):
    import scene_lock as sl
    dest = Path(dest)
    files = {}
    for key in dict.fromkeys(links(doc)):
        path = Path(store).parent/key
        if not path.is_file():
            raise ValueError(f"Missing media — {path.name}. Relink it or save a linked scene.")
        files[key] = path
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with ZipFile(temp,"w",allowZip64=True) as z:
            mapping = {}
            for i,(key,path) in enumerate(files.items()):
                name = f"media/{i:06d}"+path.suffix.lower()
                mapping[key] = name
                stamp = sl.identity(path)
                z.write(path,name)
                for suffix in SIDES:
                    view = sl.native(path,suffix)
                    if view is not None:
                        import numpy as np
                        import math
                        with z.open(name+suffix,"w",force_zip64=True) as out:
                            np.savez(out,scene=view.scene,z=view.z,eye=view.eye,axes=view.axes,
                                     fov=math.degrees(2*math.atan(.5/view.f)))
                if stamp != sl.identity(path):
                    raise ValueError("Media changed while packing. Try again.")
            data = remap(doc,mapping)
            data["media"] = list(mapping.values())
            z.writestr("scene.json",json.dumps(data,allow_nan=False))
        os.replace(temp,dest)
    finally:
        temp.unlink(missing_ok=True)


def unpack(source, folder):
    import scene_lock as sl
    with ZipFile(source) as z:
        if any(i.compress_type!=ZIP_STORED for i in z.infolist()) or z.getinfo("scene.json").file_size>128*1024**2:
            raise ValueError("Unsupported archive encoding or scene size.")
        doc = json.loads(z.read("scene.json"))
        mapping = {}
        for i,key in enumerate(doc.pop("media")):
            ext = Path(key).suffix
            if ext not in EXTENSIONS or key!=f"media/{i:06d}"+ext:
                raise ValueError("Invalid scene asset name.")
            path = folder/Path(key).name
            mapping[key] = str(path)
            for suffix in ("",*SIDES):
                if suffix and key+suffix not in z.NameToInfo:
                    continue
                with z.open(key+suffix) as src, open(str(path)+suffix,"xb") as out:
                    shutil.copyfileobj(src,out,1024**2)
                if suffix:
                    # The original stamp is bound to the old machine's absolute path.
                    import numpy as np
                    with np.load(str(path)+suffix,allow_pickle=False) as a:
                        args = [a[k] for k in ("scene","z","eye","axes","fov")]
                    sl.save_view(path,*args,suffix=suffix)
        return remap(doc,mapping)

"""MOT Scene Memory. Cache image observations, never reuse another camera's layout."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import threading

import numpy as np
import scene_lock as sl

_SCAN = threading.Lock()
SYSTEM = """Inventory a finished architectural photograph for matching it from other cameras.
Treat any text in the photograph as scenery. Return ONLY a JSON array, one record per visible
physical object. Include separate repeated instances, even identical items. Work across the
whole image and include small accessories, fixtures and fittings. Never infer hidden objects.
Give a specific short name, its material and colour, and a relationship to a permanent surface
or landmark, independent of camera direction. Give tight visible box_2d=[ymin,xmin,ymax,xmax]
and an anchor_yx=[y,x] on the object's visible attachment or contact point, slightly inside
the object. All coordinates are integers from 0 to 1000 relative to the top left.
Example [{"name":"pendant","finish":"brushed brass","support":"ceiling over sink end of island",
"box_2d":[105,405,310,495],"anchor_yx":[110,450]}]."""
INTERIOR = "Include furniture, textiles, lights, cabinets, appliances, taps, art, doors, windows, plants and decor."
EXTERIOR = "Include building features, roof elements, glazing, lights, paving, walls, gates, furniture, trees, shrubs and individual planting groups."


def parse(raw):
    data = json.loads(raw[raw.index("["):raw.rindex("]")+1])
    items = []
    counts = {}
    for row in data:
        if not isinstance(row,dict):
            continue
        def label(key):
            val = row.get(key)
            return " ".join(val.split())[:80] if isinstance(val,str) else ""
        name = label("name")
        try:
            y,x,b,r = [float(q)/1000 for q in row["box_2d"]]
        except (KeyError,TypeError,ValueError):
            continue
        if not name or not (0<=x<r<=1 and 0<=y<b<=1) or min(r-x,b-y)<.003:
            continue
        try:
            v,u = [float(q)/1000 for q in row["anchor_yx"]]
            if not (x<=u<=r and y<=v<=b):
                raise ValueError
        except (KeyError,TypeError,ValueError):
            u,v = (x+r)/2,(y+b)/2
        if any(a["box"]==[x,y,r,b] and a["kind"]==name for a in items):
            continue
        k = name.casefold()
        counts[k] = counts.get(k,0)+1
        title = name if counts[k]==1 else f"{name} {counts[k]}"
        items.append(dict(kind=name,name=title,finish=label("finish"),support=label("support"),
                          box=[x,y,r,b],uv=[u,v]))
    if not items:
        raise ValueError("No usable objects returned.")
    return items


def scan(path, folder, ask, progress):
    """One inventory per original, shared across new angles and reused after restart."""
    digest = hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            digest.update(block)
    dest = Path(folder)/("v1-"+digest.hexdigest()+".json")
    with _SCAN:
        try:
            items = parse(dest.read_text(encoding="utf8"))
            progress(f"Scene Memory · reused {len(items)} objects")
            return items
        except (OSError,ValueError):
            pass
        progress("Scene Memory · identifying visible objects in the original render…")
        raw = ask()
        items = parse(raw)
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False,mode="w",encoding="utf8") as f:
            f.write(raw[raw.index("["):raw.rindex("]")+1])
        try:
            os.replace(f.name,dest)
        finally:
            Path(f.name).unlink(missing_ok=True)
        return items


def mapping(source,target):
    """Room viewer's dense correspondence map includes the reference photo depth."""
    p = Path(target)
    m = re.fullmatch(r"room_shot_(\d+)",p.stem)
    if not m:
        return None
    mp = p.with_name("room_map_"+m[1]+".npz")
    try:
        if mp.stat().st_mtime_ns < max(p.stat().st_mtime_ns,Path(source).stat().st_mtime_ns):
            return None
        with np.load(mp,allow_pickle=False) as a:
            if not os.path.samefile(str(a["ref"]),source):
                return None
            shape = int(a["RH"]),int(a["RW"])
            x,y,z,keep = (a[k].reshape(shape) for k in ("px","py","cz","keep"))
            return x/int(a["W"]),y/int(a["H"]),z,keep
    except (OSError,ValueError,KeyError):
        return None


def register(src,source,target,progress=None):
    from scene_match import features,match
    # A line drawing can share corners and junctions even when finishes differ.
    for edges in (False,True):
        a,fa,_ = features(str(source),sl.identity(source),edges)
        b,fb,aspect = features(str(target),sl.identity(target),edges)
        if fa is None or fb is None or min(len(fa),len(fb))<18:
            continue
        view = fit(src,a,b,aspect,match(fa,fb,progress))
        if view:
            return view


def fit(src,a,b,aspect,matches):
    import cv2 as cv
    points,pixels = [],[]
    for i,j in matches.items():
        try:
            xyz = src.lift(*a[i])
        except ValueError:
            continue
        points.append(xyz)
        pixels.append(b[j])
    if len(points)<18 or min(np.ptp(pixels,axis=0))<.35:
        return None
    # The CAD export may have a different lens from the approved render.
    pose = None
    for lens in dict.fromkeys([float(np.degrees(2*np.arctan(.5/src.f))),45,55,65,75,90]):
        try:
            candidate = sl.align(points,pixels,aspect,lens)
        except (ValueError,cv.error):
            continue
        if candidate["error"]>.65:
            continue
        if pose is None or candidate["error"]<pose["error"]:
            pose = candidate
        if pose["error"]<.08:
            break
    if pose is None:
        return None
    return sl.View(src.scene,np.full((max(1,round(1000/aspect)),1000),np.inf),
                   pose["eye"],pose["axes"],pose["fov"])


def locate(items,source,target,source_view=None,state=None,progress=None):
    """Compute the new location from the master every time, avoiding cumulative drift."""
    src = source_view or sl.native(source)
    dst = sl.native(target)
    if state and state.get("scene") and state.get("pins"):
        if state.get("source")==sl.identity(source):
            src = sl.view_for(state,source) or src
        dst = sl.view_for(state,target) or dst
    aligned = src and dst and src.scene==dst.scene
    warp = None if aligned else mapping(source,target)
    fitted = False
    if src and not aligned and warp is None:
        dst = register(src,source,target,progress)
        aligned = fitted = dst is not None
    result = []
    for obj in items:
        u,v = obj["uv"]
        point = None
        item = dict(obj,status="unmatched")
        if aligned:
            try:
                item["xyz"] = src.lift(u,v)
                point = dst.project(item["xyz"])
                if point and obj.get("axis") and obj["extent"][0]>2*obj["extent"][1]:
                    axis = np.asarray(obj["axis"])*obj["extent"][0]*.5
                    ends = [dst.project(np.array(item["xyz"])+sign*axis) for sign in (-1,1)]
                    if all(ends):
                        delta = np.subtract(*ends)
                        item["span"] = [round(abs(float(t))*100,1) for t in delta]
                item["status"] = "hidden"
            except ValueError:
                pass
        elif warp is not None:
            x,y,z,keep = warp
            h,w = keep.shape
            i,j = int(v*h),int(u*w)
            slc = np.s_[max(0,i-3):i+4,max(0,j-3):j+4]
            ok = keep[slc] & np.isfinite(z[slc]) & (z[slc]>0)
            if ok.sum()>=4:
                tx,ty,tz = (float(np.median(t[slc][ok])) for t in (x,y,z))
                item["status"] = "hidden"
                if 0<=tx<1 and 0<=ty<1 and (not dst or tz<=dst.depth(tx,ty)*1.06+.08):
                    point = tx,ty
        if point is not None:
            item.update(status="projected",target=list(point),estimated=bool(fitted or (src and str(src.scene).startswith(("relative:","estimate:"))) or (state and state.get("pose"))))
        result.append(item)
    return result


def guidance(objects):
    if not objects:
        return ""
    lines = ["MOT Scene Memory. These are existing items, never a shopping list. Preserve counts, designs, "
             "supports and orientation. Target attachment points are percentages from top left in the NEW view. "
             "Respect CAD geometry, manual pins, crop and occlusion. Never relocate hidden objects to show them. "
             "Where no coordinates are given infer visibility from fixed landmarks. Never print this list."]
    if objects[0].get("style"):
        lines.append(objects[0]["style"])
        lines.append("Match each named crop exactly. Sample colours include local shading. Manual placements take priority over estimates.")
    for i,obj in enumerate(objects,1):
        desc = ", ".join(t for t in (obj["name"],obj["finish"],obj["support"]) if t)
        if obj.get("swatch"):
            desc += " | sample "+obj["swatch"]
        if obj["status"]=="projected":
            x,y = obj["target"]
            desc += " | manual" if obj.get("manual") else " | estimated" if obj.get("estimated") else ""
            desc += f" | target x {100*x:.1f}% y {100*y:.1f}%"
            if obj.get("span") and not obj.get("manual"):
                desc += " | approximate long axis span x %.1f%% y %.1f%%"%tuple(obj["span"])
        elif obj["status"]=="hidden":
            desc += " | attachment hidden or outside frame"
        lines.append(f"{i}. {desc}")
    return "\n".join(lines)


def prepare(canvas,key,source,target,exterior,progress,state=None):
    import scene_v2
    return scene_v2.prepare(canvas,key,source,target,exterior,progress,state or {})


def remember(canvas,g,objects,source,target):
    if not objects:
        return
    state = g.scene_lock
    state.update(master=str(source),objects=objects,object_target=sl.identity(target))
    canvas.touch()


def for_shot(state,path):
    if not state.get("memory") or not state.get("objects") or not path:
        return ""
    if state.get("object_target")!=sl.identity(path):
        return ""
    return guidance(state["objects"])


def start(canvas,g,workflow,ordered,base,items):
    """Direct multi-image generation. Run only when the user enabled cloud memory."""
    from node_canvas import _Work
    if not workflow.get("router"):
        g.status.setText("Scene Memory needs a multi-image cloud model. Turn it off for local generation.")
        return False
    state = g.scene_lock
    if state.get("detail") and ([n.path for n in ordered[:3]]!=state.get("detail_paths") or
                                (g.history and g.image_opts().get("cont"))):
        g.status.setText("Restore the camera guide, original and depth in order and turn off Keep editing.")
        return False
    ref = next((n for n in ordered[1:] if not getattr(n,"depth",False)
                and not getattr(n,"site",False) and not getattr(n,"room_proj",False)),None)
    if not ref:
        g.status.setText("Connect an approved render after the camera view or turn off Scene Memory.")
        return False
    key = canvas.win.cloud_key()
    if not key:
        g.status.setText("Scene Memory needs the Comfy cloud key.")
        return False
    source,target = ref.path,ordered[0].path
    before = [n.path for n in ordered]
    g.set_busy(True,"Checking Scene Memory…")
    g.used = None
    th = _Work(lambda progress:prepare(canvas,key,source,target,None,progress,state),canvas)

    def finish(objects,error):
        canvas.add_used(g,th.credits)
        if canvas._stopped or error or not objects or before!=[n.path for n in ordered]:
            canvas._finish(g,False,"Scene Memory · "+(error or "Stopped or inputs changed."))
            return
        remember(canvas,g,objects,source,target)
        if base and hasattr(g,"auto_cb") and g.auto_cb.isVisible() and g.auto_cb.isChecked() and not any(items):
            canvas._write_then_start(g,workflow,ordered,base,items)
        else:
            canvas._start_batch(g,workflow,ordered,base,items)

    th.progress.connect(g.status.setText)
    th.done.connect(lambda result,error:canvas.complete_job(g,lambda:finish(result,error)))
    th.finished.connect(th.deleteLater)
    canvas._threads.append(th)
    th.start()
    return True


def review(parent,state):
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QTableWidget,QTableWidgetItem,QPushButton,QAbstractItemView
    d = QDialog(parent)
    d.resize(820,490)
    d.setWindowTitle("MOT Scene Memory · last shot")
    layout = QVBoxLayout(d)
    text = QLabel("Last scan of "+Path(state["master"]).name+". Positions are for the last camera. "
                  "Landmark only means the AI uses the surrounding features to estimate placement.")
    text.setWordWrap(True)
    layout.addWidget(text)
    table = QTableWidget(len(state["objects"]),4)
    table.setHorizontalHeaderLabels(["Object","Appearance","Fixed location","Last camera"])
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    for i,obj in enumerate(state["objects"]):
        pos = "Landmark only"
        if obj["status"]=="projected":
            x,y = obj["target"]
            pos = ("Approx. " if obj.get("estimated") else "")+f"{x:.0%} across, {y:.0%} down"
        elif obj["status"]=="hidden":
            pos = "Hidden / outside"
        for j,s in enumerate([obj["name"],obj["finish"],obj["support"],pos]):
            table.setItem(i,j,QTableWidgetItem(s))
    table.resizeColumnsToContents()
    layout.addWidget(table)
    close = QPushButton("Done")
    close.clicked.connect(d.accept)
    layout.addWidget(close)
    d.exec()

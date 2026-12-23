"""Local, one-click camera coverage and repair mask preparation."""
from pathlib import Path
import tempfile
import math
import numpy as np
from PIL import Image
import scene_lock as sl
from angle_projection import project, compatible


def write_view(folder, name, guide, covered):
    Image.fromarray(guide).save(folder/(name+".png"))
    Image.fromarray(~covered).save(folder/(name+"-repair.png"))
    tint = np.where(covered[...,None], [20,195,120], [232,68,60])
    overlay = (.53*guide+.47*tint).astype(np.uint8)
    Image.fromarray(overlay).save(folder/(name+"-coverage.png"))
    return name, float(covered.mean())


def output_folder():
    import mot_studio_render as M
    root = Path(M.DATA_DIR)/"Angle checks"
    root.mkdir(parents=True,exist_ok=True)
    return Path(tempfile.mkdtemp(dir=root))


def angle(target, refs, folder, locks=()):
    view = sl.native(target)
    with Image.open(target) as im:
        if not compatible(view,*im.size):
            raise ValueError("Use a Room or Site capture with camera and depth data as the new angle.")
        base = np.asarray(im.convert("RGB"))
    owners = np.zeros(base.shape[:2],np.uint16) if locks else None
    guide,mask = project(base,view,refs,locks=locks,owners=owners)
    if locks:
        for index in range(1,len(locks)+1):
            Image.fromarray(owners==index).save(folder/f"object-{index}.png")
        overlay = guide.copy()
        overlay[owners>0] = (.5*guide[owners>0]+[15,120,100]).astype(np.uint8)
        Image.fromarray(overlay).save(folder/"Angle-objects.png")
    return folder,[write_view(folder,"Angle",guide,mask)]


def panorama(source, refs, cad, fov, n, folder, stop, progress):
    import pano360 as p
    import pano_job
    if cad:
        if isinstance(cad[0],list):
            cad = (pano_job.site_mesh(cad[0]),*cad[1:])
    else:
        original = p.read(source)
        view = sl.native(source)
        if view:
            fov = math.degrees(2*math.atan(.5/view.f))
    rows = []
    for i,name in enumerate(p.NAMES):
        if stop.is_set():
            raise ValueError("Coverage check stopped.")
        progress(f"Checking {name} · {i+1}/6")
        if cad:
            base,_,view = pano_job.capture(cad,i,n)
            guide,mask = project(base,view,[source]+refs)
        else:
            guide,alpha = p.guide(i,n,[],original,fov)
            mask = alpha > .05
        rows.append(write_view(folder,name,guide,mask))
    return folder,rows


def show(parent, result):
    from PySide6 import QtWidgets as W, QtCore as C, QtGui as G
    folder,rows = result
    dlg = W.QDialog(parent)
    dlg.setWindowTitle("Angle check · Local preview")
    layout = W.QVBoxLayout(dlg)
    layout.addWidget(W.QLabel("Green = reference coverage     Red = needs filling     •     Coverage is not an accuracy score"))
    mode = W.QComboBox()
    mode.addItems(["Coverage","Projected guide","Repair mask · white areas need filling"])
    if (folder/"Angle-objects.png").is_file():
        mode.addItem("Object Lock · teal highlights visible selections")
    layout.addWidget(mode)
    grid = W.QGridLayout()
    layout.addLayout(grid)
    images = []
    for i,(name,ratio) in enumerate(rows):
        label = W.QLabel()
        label.setAlignment(C.Qt.AlignCenter)
        images.append(label)
        grid.addWidget(label,2*(i//3),i%3)
        grid.addWidget(W.QLabel(f"{name}   {ratio:.1%} covered"),2*(i//3)+1,i%3)
    def refresh(index):
        suffix = ("-coverage.png",".png","-repair.png","-objects.png")[index]
        w,h = (680,390) if len(rows)==1 else (202,202)
        for label,(name,_) in zip(images,rows):
            pix = G.QPixmap(str(folder/(name+suffix)))
            label.setPixmap(pix.scaled(w,h,C.Qt.KeepAspectRatio,C.Qt.SmoothTransformation))
    mode.currentIndexChanged.connect(refresh)
    refresh(0)
    if not any(r for _,r in rows):
        layout.addWidget(W.QLabel("No overlap found. Check the camera data or add a matching view."))
    open_btn = W.QPushButton("Open guides and masks folder")
    open_btn.clicked.connect(lambda: G.QDesktopServices.openUrl(C.QUrl.fromLocalFile(str(folder))))
    layout.addWidget(open_btn)
    dlg.exec()


def check_card(card):
    from node_angle import roles
    from node_canvas import _Work
    c = card.canvas
    refs,new = roles(c,card)
    if new is None:
        card.status.setText("Connect a finished render and a new camera capture.")
        return
    target = new.path
    paths = [r.path for r in refs[:5]]
    card.check_btn.setEnabled(False)
    locks = list(card.object_locks)
    thread = _Work(lambda progress: angle(target,paths,output_folder(),locks),c)
    def finish(result,error):
        c._threads = [t for t in c._threads if t.isRunning()]
        if card not in c.nodes:
            return
        card.check_btn.setEnabled(True)
        card.status.setText(error or "Local guides and masks saved.")
        if not error:
            show(c.window(),result)
    thread.done.connect(finish)
    thread.finished.connect(thread.deleteLater)
    c._threads.append(thread)
    thread.start()

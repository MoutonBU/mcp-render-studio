"""Offline 360 lessons with a practice panorama in the real Studio viewer."""
import numpy as np
import cv2
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QPushButton,QLabel,
                               QComboBox,QFileDialog,QMessageBox)
from PySide6.QtCore import Qt

CARDS = [
    ("Start with a render",25,-12,
     "From Home, open MOT 360 Studio and choose an approved render. In Workspace you can also right-click a picture and choose Create 360° experience.",
     "Choose Interior for a room or Exterior for a site. One panorama lets you look in every direction from one fixed spot."),
    ("Use a single photo",45,0,
     "Choose Photo · estimate. Enter the horizontal field of view in degrees if you know it. Otherwise start at 70°. A saved camera takes priority.",
     "Drag across the corner here. The six views overlap. The AI invents areas outside your original photo, including what is behind you."),
    ("Use a CAD model",90,0,
     "For a room, choose Interior and Open Room viewer. Outdoors, choose Exterior and Open Site viewer. Load your model and move to the spot where the viewer should stand.",
     "Face the same direction as your render. Leave the viewer open, return to 360 Studio and use CAD · current viewer. Studio captures all six depth maps."),
    ("Check IFC coverage",130,0,
     "In CAD mode choose IFC Geometry Lock · Scan coverage. Select a direction to inspect its model and depth. No match means Studio could not verify that view locally.",
     "Pick a reference manually or use the paid visual check. Generate one view, inspect its green outlines and approve. Stitch when all six are approved. The separate main Generate button creates a fresh batch."),
    ("Keep the same scene",180,0,
     "Enable Scene Memory V2. Use Choose extra approved views to select other finished images of this same room or site together.",
     "A view behind the camera can help identify missing objects. Extra views guide appearance and placement. Check for repeated furniture or trees."),
    ("Estimate and generate",0,62,
     "Choose a model. Start with 1K per view and a 4K panorama. For more detail try 2K per view. Larger outputs can include upscaling.",
     "Estimate and generate 360° shows a price before confirmation. Six cloud images plus any new memory scans can use credits. Stop after request leaves completed views in the output folder."),
    ("Inspect the panorama",0,-60,
     "Drag to look around and scroll to zoom. Check the floor, ceiling or sky and the corners where walls or paths continue. Reset view returns to the front.",
     "Try it here. Find the door marked FRONT, then turn around to find BACK. You can reopen a saved 2:1 image with Open panorama."),
    ("Share an offline tour",0,0,
     "Use Export HTML in Studio, save the file and open it in a WebGL browser. Send that single HTML file to your client. Open folder shows the original panorama and individual views.",
     "Practise with Export sample HTML below. The sample contains only this demonstration room. No cloud credits are used.")
]


def sample():
    import pano360 as p
    frames = []
    for i,name in enumerate(p.NAMES):
        xyz = p.square_rays(512,i)
        xyz /= np.max(np.abs(xyz),axis=2,keepdims=True)
        x,y,z = np.moveaxis(xyz,-1,0)
        wall = np.abs(y)<1
        u = np.where(np.abs(z)>.999,x,z)
        rgb = np.full(xyz.shape,[166,185,166],np.uint8)
        rgb[np.abs(x)==1] = [113,147,142]
        rgb[y==-1] = [233,227,204]
        rgb[y==1] = [152,115,86]
        rgb[(y==1)&((x*5%1<.023)|(z*5%1<.023))] = [96,74,60]
        rgb[wall&(y>.91)] = [247,227,187]
        rgb[wall&(np.abs(u)<.34)&(y>-.48)] = [44,66,62]
        rgb[wall&(np.abs(u)<.29)&(y>-.43)] = [65,96,83]
        rgb[(y==-1)&(x*x+z*z<.09)] = [255,255,248]
        label = name.upper()
        size = cv2.getTextSize(label,0,.8,2)[0]
        cv2.putText(rgb,label,(256-size[0]//2,264),0,.8,(245,245,228) if i!=4 else (38,49,43),2,cv2.LINE_AA)
        frames.append(rgb)
    out = np.empty((768,1536,3),np.uint8)
    p.cpu(np.stack(frames),1536,out)
    return out


def tutorial(parent):
    from pano_ui import Viewer
    d = QDialog(parent)
    d.setWindowTitle("MOT 360 Studio · How-to cards")
    d.resize(880,650)
    layout = QVBoxLayout(d)
    cards = QComboBox()
    cards.addItems([f"{i+1} / {len(CARDS)}    {c[0]}" for i,c in enumerate(CARDS)])
    layout.addWidget(cards)
    viewer = Viewer()
    viewer.image = sample()
    layout.addWidget(viewer,1)
    layout.addWidget(QLabel("Practice room   ·   Drag to look around   ·   Scroll to zoom   ·   No credits used"))
    body = QLabel()
    body.setWordWrap(True)
    body.setMinimumHeight(114)
    body.setStyleSheet("background:#212925;color:#eef5e6;padding:14px;border-radius:8px")
    layout.addWidget(body)
    row = QHBoxLayout()
    layout.addLayout(row)
    def button(text,fn):
        b = QPushButton(text)
        b.clicked.connect(fn)
        row.addWidget(b)
        return b

    def export():
        import tempfile
        from pathlib import Path
        from PIL import Image
        import pano_web
        path,_ = QFileDialog.getSaveFileName(d,"Save practice panorama","MOT 360 Practice.html","HTML (*.html)")
        if path:
            try:
                with tempfile.TemporaryDirectory() as folder:
                    source = Path(folder)/"room.png"
                    Image.fromarray(viewer.image).save(source)
                    pano_web.export(source,path)
                QMessageBox.information(d,"Practice export","Open the saved HTML file in your browser to try it offline.")
            except Exception as exc:
                QMessageBox.warning(d,"Export failed",str(exc))

    prev = button("Back",lambda:cards.setCurrentIndex(cards.currentIndex()-1))
    button("Reset view",viewer.reset)
    button("Export sample HTML…",export)
    row.addStretch()
    nxt = button("Next",lambda:d.accept() if cards.currentIndex()==len(CARDS)-1 else cards.setCurrentIndex(cards.currentIndex()+1))

    def select(index):
        _,yaw,pitch,first,second = CARDS[index]
        viewer.reset()
        viewer.yaw,viewer.pitch,viewer.fov = yaw,pitch,113
        body.setText(first+"\n\n"+second)
        prev.setEnabled(index>0)
        nxt.setText("Finish" if index==len(CARDS)-1 else "Next →")
    cards.currentIndexChanged.connect(select)
    select(0)
    d.exec()

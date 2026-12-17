"""Self-contained Studio help illustrations. No customer images or network access."""
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter,QPixmap,QColor,QFont,QPen,QPolygonF

CARDS = [
    ("Interior · new view","Keep the same room", "Start with the finished picture you like best.",[
        ("Choose your original","In Workspace, right-click the finished render. Choose New angle → Interior. Studio saves it as the reference."),
        ("Drop in the new CAD view","Export the new camera view as a PNG or JPG. Drag it onto the canvas. Drag from its output circle to an image input on the new Match Angle card."),
        ("Add depth","Right-click the CAD image → Create depth map. Connect that new grey image to the same card. If Room viewer already connected a depth map, skip this step."),
        ("Make the picture","Open Scene Lock or Lock on. Tick Lock scene and MOT Scene Memory. Save, choose a multi-image model and press New angle. No manual points are needed to start.")],
        "The first scan uses cloud vision credits. Open Lock on → Review remembered objects after the scan."),
    ("Exterior · new view","Keep the same garden", "Use the approved exterior as the reference for every angle.",[
        ("Start from the approved view","Right-click the finished exterior → New angle → Exterior. Studio remembers the original. Keep the new card."),
        ("Show the new camera","Drop a PNG or JPG of the new CAD angle into Workspace. Connect its output circle to an image input on the Match Angle card."),
        ("Connect the matching depth","Right-click that new image → Create depth map. Connect the grey result too. A Site viewer capture can supply both the view and depth."),
        ("Generate and check","Open Scene Lock or Lock on. Enable both switches and Save. Select a multi-image model and press New angle. Check the tree bases, lights, paving and gate.")],
        "Use the same site and model coordinates for reliable placement. A screenshot alone only gives an estimate."),
    ("Where to put a point","Pin the part that stays put", "A point tells Studio where an object touches a surface.",[
        ("Try automatic placement first","If something keeps moving, open Scene Lock or Lock on. The preview shows the target camera. Check the depth map matches it."),
        ("Click the fixed part","Click where a sofa leg touches the floor, the pendant meets the ceiling or the tree trunk meets the soil. Avoid shadows, leaves and empty sky."),
        ("Give it a short name","Type a clear label like “left sofa front foot” and confirm. Pin a second foot to help describe the sofa’s direction. Press Save."),
        ("Keep the same points","Reuse this card for the next shot. With matching 3D cameras the pins move into place. A dash can mean a point is hidden or outside the frame.")],
        "Points do not move furniture. If the preview says Prompt only, connect depth before adding a point."),
    ("Match a CAD screenshot","Help Studio find the camera", "Only use this when the next view cannot align automatically.",[
        ("Prepare the original camera","On the first view with depth, pin six or more fixed landmarks. Spread them near and far, high and low, across several surfaces. Save."),
        ("Change the view","Keep the same card. Replace the camera picture and its depth map with the new matching pair. Open Lock on and tick Match existing points."),
        ("Match the same places","Select a name in the list. Click that exact landmark in the new picture. Repeat for at least six visible points. Skip hidden ones."),
        ("Check the fit","Set Horizontal FOV to the CAD camera’s horizontal angle in degrees. Press Fit camera. Check every marker, correct mismatches and Save.")],
        "If too few points overlap, use the 3D viewer or a closer camera angle. Do not guess hidden locations."),
    ("Detail shot · camera move","Point the way", "Drag an arrow on the picture. No text or subject selection is required.",[
        ("Choose the camera move","Right-click a finished render → Detail shot. Choose Move toward arrow to travel into the scene."),
        ("Draw the direction","Drag from the foreground toward a doorway or garden path. The arrowhead shows where you want to go. A longer arrow moves farther. Draw again to change it."),
        ("Try another movement","Slide camera moves sideways or vertically. Turn camera looks in the direction you drag. Orbit a subject lets you draw a box and move around it."),
        ("Review before spending","Press Create camera guide. Grey gaps show unseen areas. Try a shorter arrow if needed. Select a multi-image model and press Generate when ready.")],
        "The full original stays connected. The arrow only guides the camera and never appears in the submitted images.")
]


def draw(index):
    _,title,sub,steps,tip = CARDS[index]
    pix = QPixmap(1100,850)
    pix.fill(QColor("#111416"))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    white,muted,lime = "#f5f5ef","#c3cbd0","#c4ef80"
    def rect(x,y,w,h,fill,r=10):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(fill))
        p.drawRoundedRect(QRectF(x,y,w,h),r,r)
    def text(x,y,w,h,t,size=18,color=white,bold=False):
        f=QFont("Segoe UI")
        f.setPixelSize(size)
        f.setBold(bold)
        p.setFont(f)
        p.setPen(QColor(color))
        p.drawText(QRectF(x,y,w,h),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter|Qt.TextFlag.TextWordWrap,t)
    def line(x,y,a,b,color=muted,width=3):
        p.setPen(QPen(QColor(color),width))
        p.drawLine(x,y,a,b)
    def dot(x,y):
        p.setPen(QPen(QColor("#1c3020"),3))
        p.setBrush(QColor(lime))
        p.drawEllipse(QPointF(x,y),10,10)
    text(40,22,840,29,"MOT    /    SCENE MEMORY",17,lime,True)
    text(958,22,112,29,f"0{index+1}   /   05",17,muted,True)
    text(38,54,1020,64,title,40,white,True)
    text(40,118,1020,38,sub,21,muted)
    for i,(heading,body) in enumerate(steps):
        y=182+i*137
        rect(38,y,674,127,"#202528")
        rect(55,y+17,34,34,lime,17)
        text(66,y+17,26,33,str(i+1),18,"#111416",True)
        text(106,y+9,586,38,heading,21,white,True)
        text(106,y+44,582,76,body,17,muted)
    rect(732,182,330,538,"#1a2121")
    text(758,198,288,42,"WHERE TO CLICK" if index in (2,3) else "CAMERA GUIDE",16,lime,True)
    if index in (0,1):
        for j,(name,desc) in enumerate([("Approved render","Finishes and objects"),("New CAD view","Camera and layout"),("Depth map","Near and far surfaces")]):
            y=258+j*99
            rect(756,y,279,78,"#303b3b")
            text(773,y+7,254,31,name,19,white,True)
            text(773,y+37,254,29,desc,16,muted)
            line(1034,y+39,1046,y+39,lime,2)
        line(1046,297,1046,619,lime,2)
        line(1046,619,1030,619,lime,2)
        rect(756,575,278,88,lime)
        text(773,580,250,37,"Match Angle",22,"#152018",True)
        text(773,619,245,32,"Interior" if index==0 else "Exterior",18,"#152018")
    elif index in (2,3):
        line(772,323,870,323)
        rect(783,270,78,42,"#788f8b")
        rect(775,286,94,29,"#c7d4ca")
        for x in (786,855):
            line(x,313,x,323)
        dot(786,323)
        text(890,263,150,69,"Sofa foot\non the floor",17)
        line(772,410,870,410)
        line(820,410,820,462)
        rect(791,456,59,24,"#d3ac72")
        dot(820,410)
        text(890,410,156,74,"Light fitting\nat the ceiling",17)
        rect(784,546,76,75,"#67836d",36)
        line(822,591,822,658,"#c49c78",8)
        line(770,658,872,658)
        dot(822,658)
        text(890,582,148,75,"Tree trunk\nat ground level",17)
    else:
        rect(755,273,281,202,"#33413f")
        rect(758,398,275,74,"#9a8574")
        line(884,398,884,334,white,8)
        line(884,334,937,334,white,8)
        line(937,334,937,351,white,8)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(lime),3))
        line(806,448,978,326,lime,5)
        dot(806,448)
        line(975,327,944,332,lime,5)
        line(975,327,963,355,lime,5)
        text(757,497,266,50,"Move toward arrow",19,white,True)
        text(757,557,266,106,"Short drag for a small move.\\nLong drag for a larger move.",17,muted)
    rect(38,742,1024,84,"#293828")
    text(60,748,980,72,tip,18,lime,True)
    p.end()
    return pix

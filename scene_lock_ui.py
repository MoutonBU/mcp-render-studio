"""Edit persistent attachment points on a generation card."""
import copy
from pathlib import Path
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QPainter, QColor, QImageReader
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,
    QCheckBox,QInputDialog,QListWidget,QDoubleSpinBox,QWidget,QMessageBox)
import scene_lock as sl


def target_for(c,g):
    if g.kind=="roomangle":
        from node_roomangle import room_roles
        return room_roles(c,g)[1]
    if g.kind=="angle":
        from node_angle import roles
        return roles(c,g)[1]
    return next((n for n in c.inputs_of(g) if n.out_type=="image" and n.path
                 and not getattr(n,"depth",False) and not getattr(n,"room_proj",False)),None)


class Preview(QWidget):
    def __init__(self, path, click):
        super().__init__()
        self.click = click
        self.setMinimumSize(480,320)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.points = {}
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        reader.setScaledSize(reader.size().scaled(1600,1000,Qt.AspectRatioMode.KeepAspectRatio))
        self.image = reader.read()
        if self.image.isNull():
            raise ValueError("Could not open this target image.")

    def frame(self):
        size = self.image.size().scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
        return QRectF((self.width()-size.width())/2,(self.height()-size.height())/2,
                      size.width(),size.height())

    def paintEvent(self,event):
        p = QPainter(self)
        p.fillRect(self.rect(),QColor("#101215"))
        r = self.frame()
        p.drawImage(r,self.image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for number,(x,y) in self.points.items():
            pt = QPointF(r.left()+x*r.width(),r.top()+y*r.height())
            p.setPen(QColor("#101215"))
            p.setBrush(QColor("#c7f570"))
            p.drawEllipse(pt,11,11)
            p.drawText(QRectF(pt.x()-11,pt.y()-11,22,22),Qt.AlignmentFlag.AlignCenter,str(number))
        p.end()

    def mousePressEvent(self,e):
        r,q = self.frame(),e.position()
        if r.contains(q) and e.button()==Qt.MouseButton.LeftButton:
            self.click((q.x()-r.left())/r.width(),(q.y()-r.top())/r.height())


def edit(c,g):
    if g.busy:
        return
    target = target_for(c,g)
    state = copy.deepcopy(getattr(g,"scene_lock",{}))
    d = QDialog(c)
    d.setWindowTitle("MOT Scene Lock")
    d.resize(1060,650)
    layout = QVBoxLayout(d)
    enable = QCheckBox("Lock scene across camera angles")
    enable.setChecked(state.get("enabled",True))
    layout.addWidget(enable)
    from howto_dialog import scene_help
    layout.addWidget(scene_help(d,getattr(g,"outdoor",False)))
    memory = QCheckBox("MOT Scene Memory · identify objects on first generation (cloud vision credits)")
    memory.setChecked(state.get("memory",g.kind=="roomangle"))
    memory.setEnabled(enable.isChecked())
    enable.toggled.connect(memory.setEnabled)
    if g.kind in ("gen","roomangle"):
        layout.addWidget(memory)
    if state.get("objects"):
        from scene_memory import review
        inspect = QPushButton("Review %d remembered objects" % len(state["objects"]))
        inspect.clicked.connect(lambda:review(d,state))
        layout.addWidget(inspect)
    note = QLabel("Use the new camera view first, then finished references and the matching depth map. "
                  "Only the camera moves. Pins guide the generator and cannot guarantee exact placement.")
    note.setWordWrap(True)
    layout.addWidget(note)
    pins = state.setdefault("pins",[])
    path = str(target.path) if target and target.path else ""
    if path and Path(path).is_file():
        depth = next((n.path for n in c.inputs_of(g) if getattr(n,"depth",False) and n.path),None)
        key = sl.identity(path)
        line = QHBoxLayout()
        layout.addLayout(line,1)
        panel = QVBoxLayout()
        info = QLabel()
        info.setFixedWidth(265)
        info.setWordWrap(True)
        panel.addWidget(info)
        items = QListWidget()
        items.setFixedWidth(265)
        panel.addWidget(items,1)
        lens = QDoubleSpinBox()
        lens.setRange(15,135)
        lens.setPrefix("Horizontal FOV   ")
        lens.setSuffix("°")
        lens.setValue(state.get("fov",65))
        panel.addWidget(lens)
        align = QCheckBox("Match existing points")
        panel.addWidget(align)
        matches = {}
        native = sl.native(path)
        view = sl.view_for(state,path) if pins else native

        def button(title,fn):
            b = QPushButton(title)
            b.clicked.connect(fn)
            panel.addWidget(b)
            return b

        def refresh():
            row = items.currentRow()
            items.clear()
            preview.points = {}
            for i,p in enumerate(pins):
                xy = matches.get(i) if align.isChecked() else (view.project(p["xyz"]) if view else None)
                items.addItem(f"{i+1}   {p['name']}"+("" if xy else "  ·  —"))
                if xy:
                    preview.points[i+1] = xy
            items.setCurrentRow(max(0,min(row,len(pins)-1)))
            preview.update()
            lens.setEnabled(align.isChecked() or not pins and not native)
            if align.isChecked():
                text = (f"{len(matches)} matched. Select each landmark and click its new position. "
                        "Use at least six spread across different depths, then fit the camera.")
            elif view:
                if state.get("pose") and state.get("target")==key and view is not native:
                    text = f"Estimated camera · {state['pose']['error']:.2f}% mean fit error. Check all pins. Visibility is approximate."
                elif view.scene.startswith("relative:"):
                    text = "Estimated 3D from depth. Match landmarks for each new imported angle."
                else:
                    text = "3D camera and depth loaded. Hidden points are marked with a dash."
            elif pins:
                text = "Different camera. Match points to align this view or reset to start a new scene."
            else:
                text = ("Connected depth · set the horizontal lens angle before placing pins." if depth else
                        "Prompt only. Add a depth map or capture with depth in the Room or Site viewer to place 3D points.")
            info.setText(text)

        def click(x,y):
            nonlocal view
            if align.isChecked():
                i = items.currentRow()
                if i>=0:
                    matches[i] = [x,y]
                    refresh()
                    items.setCurrentRow(min(i+1,len(pins)-1))
                return
            try:
                if not view and not pins and depth:
                    view = sl.relative(path,depth,lens.value())
                if not view or (state.get("pose") and state.get("target")==key):
                    info.setText("Add points on the source view with its depth map.")
                    return
                xyz = view.lift(x,y)
            except (OSError,ValueError) as ex:
                info.setText(str(ex))
                return
            name,ok = QInputDialog.getText(d,"Name attachment point","Object and fixed point, e.g. sink tap base")
            if ok and name.strip():
                if not pins:
                    state.update(scene=view.scene,source=key,target=key,fov=lens.value(),depth=depth)
                    state.pop("pose",None)
                pins.append(dict(name=" ".join(name.split())[:96],xyz=xyz))
                refresh()
                items.setCurrentRow(len(pins)-1)
            elif not pins:
                view = native

        def fit():
            nonlocal view
            if not align.isChecked():
                align.setChecked(True)
                return
            try:
                pose = sl.align([pins[i]["xyz"] for i in matches],list(matches.values()),
                                preview.image.width()/preview.image.height(),lens.value())
            except ValueError as ex:
                info.setText(str(ex))
                return
            state.update(target=key,pose=pose)
            view = sl.view_for(state,path)
            align.setChecked(False)
            refresh()

        def remove():
            if items.currentRow()>=0:
                pins.pop(items.currentRow())
                matches.clear()
                if not pins:
                    reset()
                refresh()

        def reset():
            nonlocal view
            pins.clear()
            keep = {k:state[k] for k in ("detail","detail_paths") if k in state}
            state.clear()
            state.update(keep)
            state["pins"] = pins
            matches.clear()
            view = native
            align.setChecked(False)
            refresh()

        preview = Preview(path,click)
        line.addWidget(preview,1)
        line.addLayout(panel)
        align.toggled.connect(refresh)
        button("Fit camera",fit)
        button("Remove selected point",remove)
        button("Reset points",reset)
        layout.addWidget(QLabel("Click a fixed surface to name a point. Save on this card or duplicate it for another view."))
        refresh()
    else:
        layout.addWidget(QLabel("Connect a camera image to place or inspect pins."))
    row = QHBoxLayout()
    layout.addLayout(row)
    row.addStretch()
    for name,fn in (("Cancel",d.reject),("Save",d.accept)):
        b = QPushButton(name)
        b.clicked.connect(fn)
        row.addWidget(b)
    if d.exec():
        state["enabled"] = enable.isChecked()
        state["memory"] = memory.isChecked()
        g.scene_lock = state
        update_button(g)
        c.touch()


def update_button(g):
    if hasattr(g,"scene_btn"):
        active = getattr(g,"scene_lock",{}).get("enabled")
        g.scene_btn.setText("Lock on" if active else "Scene Lock")
        g.scene_btn.setToolTip("MOT Scene Lock · set up 3D points and camera guidance")


def open_editor(c,g):
    try:
        edit(c,g)
    except (OSError,ValueError,KeyError) as ex:
        QMessageBox.warning(c,"MOT Scene Lock",str(ex))


def focus(c,g):
    c.scene().clearSelection()
    g.setSelected(True)
    c.ensureVisible(g)
    c.touch()
    c.refresh_costs()


def angle(c,source,exterior):
    g = c.add_tool("roomangle",source.pos()+QPointF(source.w+110,0))
    g.mode_cb.setCurrentIndex(int(exterior))
    previous = getattr(source,"scene_lock",{})
    master = previous.get("master","") if previous.get("enabled") else ""
    g.ref_path = master if master and Path(master).is_file() else source.path
    g.ref_btn.setText("Reference: "+Path(g.ref_path).name[:18])
    g.scene_lock = copy.deepcopy(getattr(source,"scene_lock",{}))
    g.scene_lock.pop("detail",None)
    g.scene_lock.pop("detail_paths",None)
    g.scene_lock["enabled"] = True
    g.scene_lock["memory"] = previous.get("memory",True)
    for field in ("objects","object_target","arrow_view","arrow_notes"):
        g.scene_lock.pop(field,None)
    update_button(g)
    g.update_roles()
    g.status.setText("Draw direction, import a CAD view or open the viewer. Scene Memory uses cloud credits on first scan.")
    focus(c,g)
    return g


class Selection(Preview):
    mode = "move"
    origin = end = None
    dragging = False

    def reset(self):
        self.origin = self.end = None
        self.dragging = False
        self.update()

    def normalized(self,pos):
        r = self.frame()
        return (min(1,max(0,(pos.x()-r.left())/r.width())),
                min(1,max(0,(pos.y()-r.top())/r.height())))

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton and self.frame().contains(e.position()):
            self.origin = self.end = self.normalized(e.position())
            self.dragging = True
            self.update()

    def mouseMoveEvent(self,e):
        if self.dragging:
            self.end = self.normalized(e.position())
            if self.mode!="orbit" and self.click:
                from scene_detail import arrow_angles
                self.click(*arrow_angles(self.origin,self.end,self.image.width()/self.image.height()))
            self.update()

    def mouseReleaseEvent(self,e):
        self.mouseMoveEvent(e)
        self.dragging = False

    def paintEvent(self,e):
        super().paintEvent(e)
        if self.end is None:
            return
        from PySide6.QtGui import QPen,QPolygonF
        r = self.frame()
        a,b = [QPointF(r.left()+x*r.width(),r.top()+y*r.height()) for x,y in (self.origin,self.end)]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.mode=="orbit":
            p.setPen(QPen(QColor("#c7f570"),2))
            p.setBrush(QColor(160,215,90,38))
            p.drawRect(QRectF(a,b).normalized())
        else:
            v = b-a
            length = (v.x()**2+v.y()**2)**.5
            if length>4:
                v = v*(min(19,length*.45)/length)
                n = QPointF(-v.y(),v.x())*.52
                for color,width in (("#101415",7),("#c7f570",3)):
                    p.setPen(QPen(QColor(color),width))
                    p.setBrush(QColor(color))
                    p.drawLine(a,b-v*.7)
                    p.drawEllipse(a,5,5)
                    p.drawPolygon(QPolygonF([b,b-v+n,b-v-n]))
        p.end()

    def region(self):
        if self.end is None:
            return None
        x,y = self.origin
        a,b = self.end
        if self.mode!="orbit":
            return None
        if min(abs(x-a)*self.frame().width(),abs(y-b)*self.frame().height())<6:
            return None
        return min(x,a),min(y,b),abs(x-a),abs(y-b)


def detail(c,source,for_angle=False):
    from PySide6.QtWidgets import QLineEdit,QFormLayout,QProgressDialog,QComboBox
    from node_canvas import _Work
    import scene_detail
    if getattr(source,"_detail_busy",False):
        return
    store,path = c.store,reference(source) if for_angle else source.path
    rev = getattr(source,"_camera_revision",0)
    title = ("Exterior" if source.outdoor else "Interior")+" · Draw direction" if for_angle else "Detail shot"
    folder = Path(store).parent/"node_images"/"detail"
    d = QDialog(c)
    d.setWindowTitle("MOT Scene Lock · "+title)
    d.resize(1120,640)
    layout = QVBoxLayout(d)
    hint = QLabel()
    layout.addWidget(hint)
    row = QHBoxLayout()
    layout.addLayout(row,1)
    try:
        preview = Selection(path,None)
    except ValueError as ex:
        QMessageBox.warning(c,"Detail shot",str(ex))
        return
    row.addWidget(preview,1)
    form = QFormLayout()
    row.addLayout(form)
    mode = QComboBox()
    mode.addItems(["Move toward arrow","Slide camera","Turn camera","Orbit a subject"])
    form.addRow("Movement",mode)
    subject = QLineEdit()
    subject.setPlaceholderText("Tap, oven, outdoor light…")
    form.addRow("Subject",subject)

    def spin(title,lo,hi,value,suffix):
        b = QDoubleSpinBox()
        b.setRange(lo,hi)
        b.setValue(value)
        b.setSuffix(suffix)
        form.addRow(title,b)
        return b

    side = spin("Left − / right +",-20,20,3,"°")
    rise = spin("Lower − / higher +",-20,20,3,"°")
    closer = spin("Move closer",0,40,0,"%")
    centre = QCheckBox("Centre the selected subject")
    form.addRow(centre)
    if sl.native(path):
        form.addRow(QLabel("Using the saved camera and depth"))
        lens = None
    else:
        lens = spin("Horizontal FOV",20,120,65,"°")
    notes = QLineEdit()
    notes.setPlaceholderText("Keep the scullery in view…")
    form.addRow("Notes (optional)",notes)
    reset = QPushButton("Clear direction")
    form.addRow(reset)

    def direction(horizontal,vertical):
        side.setValue(horizontal)
        rise.setValue(vertical)

    preview.click = direction

    def change_mode(*args):
        preview.reset()
        preview.mode = ("travel","move","turn","orbit")[mode.currentIndex()]
        orbiting = preview.mode=="orbit"
        form.setRowVisible(closer,preview.mode!="travel")
        form.setRowVisible(subject,orbiting)
        form.setRowVisible(centre,orbiting)
        form.setRowVisible(side,orbiting)
        form.setRowVisible(rise,orbiting)
        direction(3 if orbiting else 0,3 if orbiting else 0)
        closer.setValue(0)
        centre.setChecked(False)
        hint.setText({"travel":"Drag toward where you want to go. The arrowhead aims the camera move. Drag farther to travel farther.",
                      "move":"Drag an arrow to move the camera left, right, higher or lower. A longer arrow moves farther.",
                      "turn":"Drag an arrow to look in that direction. Leave Move closer at zero to turn in place.",
                      "orbit":"Draw a box around the subject, then set the camera angles."}[preview.mode])
    mode.currentIndexChanged.connect(change_mode)
    reset.clicked.connect(change_mode)
    change_mode()
    help_text = QLabel("Start with a small move. Unseen surfaces will need AI reconstruction. "
                       "The guide uses local depth estimation when camera data is missing. "
                       "Model files may download on first use. No generation runs until you press Generate.")
    help_text.setWordWrap(True)
    help_text.setMaximumWidth(310)
    form.addRow(help_text)
    memory = QCheckBox("Scene Memory · cloud scan on Generate")
    memory.setToolTip("Identifies objects once per original using cloud vision credits. Reuses the saved list on later shots.")
    memory.setChecked(getattr(source,"scene_lock",{}).get("memory",True) if for_angle else True)
    if for_angle:
        memory.setText("Scene Memory · cloud scan on New angle")
        help_text.setText("The guide and depth will replace this card’s camera inputs. Your original stays connected. Review the new view before pressing New angle.")
    form.addRow(memory)
    from howto_dialog import scene_help
    form.addRow(scene_help(d,detail=True))
    make = QPushButton("Create camera guide")
    form.addRow(make)
    def accept():
        if preview.mode=="orbit" and not preview.region():
            help_text.setText("Draw a box around the subject first.")
        elif preview.mode!="orbit" and not closer.value() and (not preview.end or
                max(abs(a-b) for a,b in zip(preview.origin,preview.end))<.01):
            help_text.setText("Drag across the image to draw a direction arrow.")
        elif not any((side.value(),rise.value(),closer.value(),centre.isChecked())):
            help_text.setText("Drag an arrow or increase Move closer.")
        else:
            d.accept()
    make.clicked.connect(accept)
    make.setDefault(True)
    if not d.exec():
        return
    args = (path,folder,preview.region(),side.value(),rise.value(),closer.value(),centre.isChecked(),
            lens.value() if lens else 65,subject.text().strip(),notes.text().strip())
    use_memory = memory.isChecked()
    progress = QProgressDialog("Preparing full scene…","Hide",0,0,c)
    progress.setWindowTitle(title)
    progress.show()
    movement = preview.mode
    arrow = (preview.origin,preview.end) if preview.end else None
    worker = _Work(lambda report:scene_detail.build(*args,report,mode=movement,arrow=arrow),c)
    source._detail_busy = True

    def done(result,error):
        source._detail_busy = False
        progress.close()
        progress.deleteLater()
        if c.store!=store or source not in c.nodes:
            return
        if for_angle and (source.busy or rev!=getattr(source,"_camera_revision",0)):
            return
        if (reference(source) if for_angle else source.path)!=path:
            return
        if error or not result:
            QMessageBox.warning(c,"Detail shot",error or "No guide produced.")
            return
        if for_angle:
            guide,dp,_,coverage,_ = result
            if not hasattr(source,"scene_lock"):
                source.scene_lock = {}
            try:
                attach_camera(c,source,guide,dp,"Arrow view · %.0f%% coverage"%(coverage*100),args[-1])
            except ValueError as ex:
                source.status.setText(str(ex))
                return
            source.scene_lock.update(enabled=True,memory=use_memory)
            update_button(source)
            c.touch()
        else:
            place_detail(c,source,result,use_memory)

    worker.progress.connect(progress.setLabelText)
    worker.done.connect(done)
    worker.finished.connect(worker.deleteLater)
    c._threads.append(worker)
    worker.start()


def place_detail(c,source,result,use_memory=True):
    guide,depth,text,share,measured = result
    pos = source.pos()+QPointF(source.w+100,0)
    inputs = []
    for path,title in ((guide,"New camera · guide"),(source.path,"Approved full view"),(depth,"New camera · depth")):
        card = c.add_image(path,pos,title=title)
        if card is None:
            QMessageBox.warning(c,"Detail shot","Could not open "+path)
            return
        inputs.append(card)
        pos += QPointF(0,card.h+40)
    inputs[2].site = inputs[2].depth = True
    g = c.add_tool("gen",inputs[0].pos()+QPointF(inputs[0].w+110,0),title="Detail shot")
    models = [g.model.itemText(i) for i in range(g.model.count())]
    preferred = source.model.currentText() if hasattr(source,"model") else ""
    for name in [preferred]+[s for s in models if "nano banana" in s.lower()]+models:
        if name in models and (c.win.workflow_by_name(name) or {}).get("router"):
            g.model.setCurrentText(name)
            break
    g.auto_cb.setChecked(False)
    g.cont_cb.setChecked(False)
    g.prompt.setPlainText(text)
    g.scene_lock = dict(enabled=True,detail=True,memory=use_memory,detail_paths=[card.path for card in inputs])
    previous = getattr(source,"scene_lock",{})
    if previous.get("approved"):
        g.scene_lock["approved"] = list(previous["approved"])
    if previous.get("pins") and sl.view_for(previous,guide):
        g.scene_lock.update(scene=previous["scene"],pins=copy.deepcopy(previous["pins"]))
    update_button(g)
    for i,card in enumerate(inputs):
        c.connect_nodes(card,g,i)
    g.status.setText(("Saved" if measured else "Estimated")+" depth · %.0f%% projected coverage. Review before generating."%(share*100))
    focus(c,g)
    return g


def reference(g):
    path,_ = g._ref_source()
    return path or ""


def draw_angle(g):
    if g.busy or getattr(g,"_detail_busy",False):
        return
    if not reference(g):
        g._pick_ref()
    if reference(g):
        detail(g.canvas,g,for_angle=True)


def clear_camera(c,g):
    """Disconnect the previous shot and its companion layers, preserving source cards."""
    from node_roomangle import room_roles
    refs,old = room_roles(c,g)
    if not g.ref_path and refs:
        g.ref_path = refs[0].path
        g.ref_btn.setText("Reference: "+Path(g.ref_path).name[:18])
    g.swapped = False
    for wire in list(c.wires):
        n = wire.src
        if wire.dst is g and (n is old or any(getattr(n,k,False) for k in
                                              ("room_live","room_shot","depth","room_proj"))):
            c._drop_wire(wire)
    g.view_marks = ()
    g._live_fresh = False
    state = getattr(g,"scene_lock",{})
    for k in ("objects","object_target","arrow_view","arrow_notes"):
        state.pop(k,None)
    g._camera_revision = getattr(g,"_camera_revision",0)+1


def attach_camera(c,g,path,depth,title,notes=None,node=None):
    """Only switch once the requested camera and depth are both ready."""
    pos = g.pos()-QPointF(450,0)
    shot = node or c.add_image(str(path),pos,title=title)
    if shot is None:
        raise ValueError("Could not open the camera image.")
    def arrange(item, point):
        bounds = [x.sceneBoundingRect() for x in c.nodes if x is not item]
        while True:
            box = item.boundingRect().translated(point).adjusted(-20,-30,20,20)
            hits = [b.bottom() for b in bounds if b.intersects(box)]
            if not hits:
                break
            point += QPointF(0,max(hits)-box.top()+10)
        item.setPos(point)
    arrange(shot,pos)
    layer = c.add_image(str(depth),shot.pos()+QPointF(0,shot.h+45),title=title+" · depth")
    if layer is None:
        raise ValueError("Could not open the matching depth map.")
    arrange(layer,layer.pos())
    clear_camera(c,g)
    layer.site = layer.depth = True
    c.connect_nodes(shot,g)
    c.connect_nodes(layer,g)
    if notes is not None:
        g.scene_lock.update(arrow_view=sl.identity(path),arrow_notes=notes)
    g.update_roles()
    focus(c,g)
    g.status.setText(title+" and depth connected. Review the guide, then press New angle.")


def import_cad(g):
    from PySide6.QtWidgets import QFileDialog
    from node_canvas import _Work
    import uuid
    c = g.canvas
    if g.busy or getattr(g,"_detail_busy",False):
        return
    path,_ = QFileDialog.getOpenFileName(c,"Choose a CAD camera image","","Images (*.png *.jpg *.jpeg *.webp)")
    if not path:
        return
    store = c.store
    rev = getattr(g,"_camera_revision",0)
    def build(progress):
        import node_dof
        out = Path(store).parent/"node_images"/(uuid.uuid4().hex+"_zdepth.png")
        out.parent.mkdir(parents=True,exist_ok=True)
        return node_dof.make_depth_pass(path,str(out),progress=progress,detail=2)

    def done(result,error):
        g._detail_busy = False
        if c.store!=store or g not in c.nodes or g.busy or rev!=getattr(g,"_camera_revision",0):
            return
        if error or not result:
            g.status.setText(error or "Could not estimate depth.")
            return
        try:
            attach_camera(c,g,path,result,"CAD view")
        except ValueError as ex:
            g.status.setText(str(ex))
    g._detail_busy = True
    th = _Work(build,c)
    th.progress.connect(g.status.setText)
    th.done.connect(done)
    th.finished.connect(th.deleteLater)
    c._threads.append(th)
    th.start()


def viewer(g):
    import node_angle as A
    c = g.canvas
    if g.busy or getattr(g,"_detail_busy",False):
        return
    if g.outdoor:
        d = A.open_site_viewer(c)
        if d:
            d._angle_target = g
            d.status.setText("The next capture and depth map will connect to "+g.title)
    else:
        c.scene().clearSelection()
        g.setSelected(True)
        d = A.open_room_viewer(c)
        if d:
            d.refresh_targets()
            for i in range(d.to_box.count()):
                if d.to_box.itemData(i) is g:
                    d.to_box.setCurrentIndex(i)
                    break
            if g.ref_path:
                d.ref_box.setCurrentIndex(0)
            d.depth_cb.setChecked(True)

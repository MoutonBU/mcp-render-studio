"""B-roll shots: new camera views of a finished room, made from ONE reference picture (Seedream 5 Pro, Nano Banana or any picture model that accepts references).
A vision assistant looks at the picture and suggests shots that use the real furniture in it (close-up of the side table, over the bed to the armchairs, straight across the bed to the fireplace...).
Tick the shots you want: each becomes one picture, made with the reference attached and a strict 'same room, only the camera moves' brief."""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout)

LOCK = ("Picture 1 is a finished photograph of a real room: the REFERENCE. Make a NEW photograph of exactly the same room from a different camera position, as a b-roll shot for a showcase film. "
        "THE ROOM IS LOCKED. The architecture (walls, ceiling, bulkheads, windows, sliding doors, openings, floor, built-in joinery, light fittings), every piece of furniture and decor (its design, count, size, colour, fabric and place in the room), "
        "all materials and finishes, the colour palette, the daylight direction, the time of day and the view outside must be exactly as in the reference, only seen from the new camera. "
        "Do not add, remove, restyle, recolour, resize or move anything. A part of the room that the reference never showed continues in the same style, with the same materials and the same light. "
        "Keep the same photographic style, lens feel, colour grade and image quality. No text, logos or watermarks. THE NEW CAMERA: ")

PRESETS = ("Close-up detail of the nearest side table and what stands on it, camera at table height, shallow depth of field",
           "Over the bed, looking across it toward the seating area and the armchairs",
           "Straight-on view across the bed toward the fireplace and the wall behind it",
           "Low angle from the floor near the foot of the bed, looking toward the windows",
           "Wide view from the opposite corner of the room, standing height, showing as much of the room as possible",
           "Detail of the curtains, the light falling through them and the floor in front of them")

SYSTEM = ("You are an art director planning b-roll shots for an architectural showcase film. You are shown ONE finished picture of a room. "
          "List exactly 8 different shots of THIS SAME ROOM from other camera positions. Every shot is one line: where the camera stands (height, direction) and what it looks at, naming real objects that are visible in the picture "
          "(for example: Close-up of the round timber side table with the lamp and the book, camera at table height). Mix: two close-up details, two over-the-shoulder or over-the-bed views toward other furniture, two straight-on views toward a feature, "
          "one low angle and one wide view from another corner. Only use things that exist in the picture; never invent furniture. Each camera position must be a real place inside the room that makes sense for the furniture layout. No numbering, no extra words, one shot per line.")


MAP_SYSTEM = ("You are surveying a room from ONE photograph to write its fixed floor plan, so that other photographs of the same room keep every object in the same place. "
              "Write at most 18 short lines, facts only: first the room itself (which walls and openings are where, as seen in this picture: left, right, back, front; ceiling height changes; windows and sliding doors and what wall they are in). "
              "Then every major object (bed, armchairs, side tables, lamps, fireplace, desk, chair, wardrobe, plants, rug, artwork, mirror): which wall or object it stands against or beside, left or right of what, in front of or behind what, which way it faces "
              "(for example the headboard is against the right wall and the bed's foot points to the left), its approximate distance from its neighbours in metres, and its size compared with its neighbours. "
              "Finally say where the camera of this photo stands and which way it looks. No opinions, no styling words, no numbering.")


def layout_map(key, path, progress=None):
    """One vision call: the room's fixed floor plan in words (where every object stands), written into every shot's brief so furniture cannot move."""
    import local_ai
    jp = _jpeg(path)
    return local_ai.clean_reply(local_ai.Llm.chat(key, MAP_SYSTEM, "Write the fixed floor plan of this room.", max_tokens=900, temperature=0.2, progress=progress, images=[jp] if jp else None)).strip()


def lock_with(plan):
    if not plan:
        return LOCK
    return (LOCK.replace("THE NEW CAMERA: ", "") + "FIXED FLOOR PLAN of the room, written from the reference (positions relative to the walls and to each other; it does not change): " + plan.strip() +
            " Work out where the new camera stands in this floor plan and draw every object where it really is when seen from there: each keeps its place against its wall, its distance from its neighbours, its facing direction and its left-to-right order. "
            "THE NEW CAMERA: ")


def _jpeg(path, side=1024):
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    im = QImage(path)
    if im.isNull():
        return b""
    if max(im.width(), im.height()) > side:
        im = im.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    ba, bf = QByteArray(), QBuffer()
    bf.setBuffer(ba)
    bf.open(QIODevice.OpenModeFlag.WriteOnly)
    im.save(bf, "JPEG", 88)
    bf.close()
    return bytes(ba)


def shots_from(lines):
    """The tick-list items -> the shot lines, each with the room lock in front."""
    return [s.strip() for s in lines if s.strip()]


def open_dialog(canvas, g):
    """The B-roll window for an image generator card whose connected picture is the reference."""
    _t, _l, pics = canvas._gather(g)
    if not pics:
        g.status.setText("Connect the finished room picture to this card first.")
        return
    w = canvas.win.workflow_by_name(g.model.currentText())
    if not w:
        g.status.setText("Pick a picture model first (Seedream 5.0 Pro is a good one for this).")
        return
    ref = pics[0]
    dlg = QDialog(canvas.window())
    dlg.setWindowTitle("B-roll shots from this picture")
    dlg.resize(640, 640)
    v = QVBoxLayout(dlg)
    top = QHBoxLayout()
    th = QLabel()
    pm = QPixmap(ref.path)
    th.setPixmap(pm.scaledToWidth(200, Qt.TransformationMode.SmoothTransformation) if not pm.isNull() else QPixmap())
    top.addWidget(th)
    info = QLabel("Reference: the picture connected to this card.\nEach ticked shot becomes one picture from a new camera position, with the architecture, furniture and materials kept exactly.\n"
                  "Model: %s" % g.model.currentText())
    info.setWordWrap(True)
    top.addWidget(info, 1)
    v.addLayout(top)
    lst = QListWidget()

    def add(text, on=False):
        it = QListWidgetItem(text)
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
        it.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        lst.addItem(it)
    for p in PRESETS:
        add(p)
    v.addWidget(lst, 1)
    st = QLabel("")
    st.setWordWrap(True)
    sug = QPushButton("Suggest shots from this picture (the assistant looks at it)")
    v.addWidget(sug)
    row = QHBoxLayout()
    ed = QLineEdit()
    ed.setPlaceholderText("Your own shot, e.g. Close-up of the bedside lamp and the book, camera at lamp height")
    ab = QPushButton("Add")
    row.addWidget(ed, 1)
    row.addWidget(ab)
    v.addLayout(row)
    v.addWidget(st)
    btns = QHBoxLayout()
    go = QPushButton("Make the ticked shots")
    go.setDefault(True)
    allb = QPushButton("Tick all")
    cancel = QPushButton("Cancel")
    btns.addWidget(allb)
    btns.addStretch(1)
    btns.addWidget(cancel)
    btns.addWidget(go)
    v.addLayout(btns)

    def add_own():
        if ed.text().strip():
            add(ed.text().strip(), True)
            ed.clear()
    ab.clicked.connect(add_own)
    ed.returnPressed.connect(add_own)
    allb.clicked.connect(lambda: [lst.item(i).setCheckState(Qt.CheckState.Checked) for i in range(lst.count())])
    cancel.clicked.connect(dlg.reject)

    def suggest():
        import ai_ui
        import local_ai
        from node_canvas import _Work
        k = ai_ui.llm_key()
        if not local_ai.llm_ready(k) and not ai_ui.ensure_llm(dlg, canvas.win):
            st.setText("The writing assistant is not installed.")
            return
        sug.setEnabled(False)
        st.setText("Looking at the picture...")
        jp = _jpeg(ref.path)
        t = _Work(lambda prog: local_ai.Llm.chat(k, SYSTEM, "Plan the 8 b-roll shots for this room.", max_tokens=700, temperature=0.6, progress=prog, images=[jp] if jp else None), canvas)
        t.progress.connect(st.setText)

        def fin(res, err):
            sug.setEnabled(True)
            if not str(k).startswith("cloud:"):
                try:
                    local_ai.Llm.stop()
                except Exception:
                    pass
            if err or not res:
                st.setText("Could not get suggestions (%s)." % (err or "empty answer")[:90])
                return
            got = [ln.strip(" \t-*•") for ln in local_ai.clean_reply(res).splitlines()]
            got = [ln.lstrip("0123456789.) ").strip() for ln in got if len(ln.strip()) > 12]
            lst.clear()
            for s in got[:10]:
                add(s, True)
            for p in PRESETS[:0]:
                add(p)
            st.setText("%d shots suggested from the picture. Untick the ones you do not want; double-click a line to change it." % min(len(got), 10))
        t.done.connect(fin)
        t.finished.connect(t.deleteLater)
        canvas._threads.append(t)
        t.start()
    sug.clicked.connect(suggest)

    def make():
        chosen = shots_from([lst.item(i).text() for i in range(lst.count()) if lst.item(i).checkState() == Qt.CheckState.Checked])
        if not chosen:
            st.setText("Tick at least one shot.")
            return
        dlg.accept()
        _run(canvas, g, w, pics, chosen)
    go.clicked.connect(make)
    dlg.exec()


def _run(canvas, g, w, pics, chosen):
    """Floor plan first (once per picture, kept on the card), then one picture per shot. With no writing assistant the shots still run with the room lock alone."""
    import ai_ui
    import local_ai
    from node_canvas import _Work
    ref = pics[0].path
    try:
        stamp = (ref, os.path.getmtime(ref))
    except OSError:
        stamp = (ref, 0)
    cached = getattr(g, "_broll_plan", None)
    if cached and cached[0] == stamp:
        g.status.setText("B-roll: %d shot(s), same floor plan as before..." % len(chosen))
        canvas._start_batch(g, w, pics[:1], lock_with(cached[1]), chosen)
        return
    k = ai_ui.llm_key()
    if not local_ai.llm_ready(k) and not ai_ui.ensure_llm(canvas.window(), canvas.win):
        g.status.setText("B-roll: no writing assistant, so the shots use the room lock without a floor plan.")
        canvas._start_batch(g, w, pics[:1], LOCK, chosen)
        return
    g.set_busy(True, "Reading the room's floor plan from the picture...")
    t = _Work(lambda prog: layout_map(k, ref, prog), canvas)
    t.progress.connect(g.status.setText)

    def fin(res, err):
        canvas._threads = [x for x in canvas._threads if x.isRunning()]
        if not str(k).startswith("cloud:"):
            try:
                local_ai.Llm.stop()
            except Exception:
                pass
        plan = "" if err else (res or "")
        if plan:
            g._broll_plan = (stamp, plan)
            g.status.setToolTip("Floor plan used for the B-roll shots:\n\n" + plan)
        else:
            g.status.setText("Could not read the floor plan (%s): the shots use the room lock alone." % (err or "empty")[:70])
        canvas._start_batch(g, w, pics[:1], lock_with(plan), chosen)
    t.done.connect(fin)
    t.finished.connect(t.deleteLater)
    canvas._threads.append(t)
    t.start()

"""The Gallery page: every picture you made, with folders you can make, pictures you can drag into them, right-click actions, and multi-select delete.
Folders are real folders inside Pictures\\MOT Studio Render, so they also show up in Windows. Deleting sends things to the Recycle Bin (nothing is lost for good)."""
import ctypes
import glob
import os
import shutil
import sys
import time

from PySide6.QtCore import QEvent, QObject, QProcess, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImageReader, QKeySequence, QPainter, QPixmap, QPolygonF, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QVBoxLayout, QWidget)

import look

EXTS = (".png", ".jpg", ".jpeg", ".webp")
MAX_SHOWN = 400
ROLE_PATH, ROLE_KIND = Qt.ItemDataRole.UserRole, Qt.ItemDataRole.UserRole + 1          # kind: "pic", "dir" or "up"


VIDEO_EXTS = (".mp4", ".mov", ".webm", ".m4v")


def video_of(png):
    """The clip a still belongs to (a clip's poster picture sits beside it with the same name), or ''."""
    base = os.path.splitext(png)[0]
    for e in VIDEO_EXTS:
        if os.path.exists(base + e):
            return base + e
    return ""


class HoverPlay(QObject):
    """Rest the mouse on a clip's thumbnail and it plays a few frames (ffmpeg cuts them once, they are kept in a cache folder)."""

    def __init__(self, lst, cache_dir):
        super().__init__(lst)
        self.lst, self.cache = lst, cache_dir
        self.item, self.frames, self.i, self.proc, self.orig = None, [], 0, None, None
        self.timer = QTimer(self)
        self.timer.setInterval(260)
        self.timer.timeout.connect(self._next)
        self.wait = QTimer(self)                                   # a short rest first, so moving across the list does not start work
        self.wait.setSingleShot(True)
        self.wait.setInterval(350)
        self.wait.timeout.connect(self._start)
        lst.setMouseTracking(True)
        lst.viewport().installEventFilter(self)

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Type.MouseMove:
            it = self.lst.itemAt(ev.position().toPoint())
            if it is not self.item:
                self._stop()
                if it is not None and it.data(ROLE_KIND) == "pic" and video_of(it.data(ROLE_PATH)):
                    self.item, self.orig = it, it.icon()
                    self.wait.start()
        elif t in (QEvent.Type.Leave, QEvent.Type.Hide):
            self._stop()
        return False

    def _stop(self):
        self.wait.stop()
        self.timer.stop()
        if self.proc is not None:
            try:
                self.proc.finished.disconnect()
            except Exception:
                pass
            self.proc.kill()
            self.proc = None
        try:
            if self.item is not None and self.orig is not None:
                self.item.setIcon(self.orig)
        except RuntimeError:
            pass                                                   # the list was rebuilt meanwhile
        self.item, self.orig, self.frames, self.i = None, None, [], 0

    def _start(self):
        if self.item is None:
            return
        v = video_of(self.item.data(ROLE_PATH))
        key = "%s_%d" % (abs(hash(v)) % 10 ** 8, int(os.path.getmtime(v)))
        d = os.path.join(self.cache, key)
        if os.path.isdir(d) and len([f for f in os.listdir(d) if f.endswith(".jpg")]) >= 3:
            return self._play(d)
        exe = None
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            pass
        exe = exe if exe and os.path.exists(exe) else shutil.which("ffmpeg")
        if not exe:
            return
        os.makedirs(d, exist_ok=True)
        self.proc = QProcess(self)
        self.proc.setProgram(exe)
        self.proc.setArguments(["-y", "-v", "error", "-i", v, "-vf", "fps=3,scale=220:-2", "-frames:v", "14", os.path.join(d, "f%02d.jpg")])
        it = self.item
        self.proc.finished.connect(lambda *_a, d=d, it=it: self._play(d) if self.item is it else None)
        self.proc.start()

    def _play(self, d):
        if self.item is None:
            return
        self.frames = [QPixmap(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".jpg")]
        self.frames = [p for p in self.frames if not p.isNull()]
        if len(self.frames) >= 2:
            self.i = 0
            self.timer.start()

    def _next(self):
        if self.item is None or not self.frames:
            return self.timer.stop()
        self.i = (self.i + 1) % len(self.frames)
        try:
            self.item.setIcon(QIcon(self.frames[self.i]))
        except RuntimeError:
            self._stop()


def play_badge(pm):
    """A small play triangle on a clip's thumbnail, so clips and pictures can be told apart."""
    pm = QPixmap(pm)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = 11
    cx, cy = pm.width() - r - 6, pm.height() - r - 6
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 170))
    p.drawEllipse(cx - r, cy - r, 2 * r, 2 * r)
    p.setBrush(QColor("#eceef0"))
    from PySide6.QtCore import QPointF
    p.drawPolygon(QPolygonF([QPointF(cx - 3.5, cy - 5.5), QPointF(cx - 3.5, cy + 5.5), QPointF(cx + 6, cy)]))
    p.end()
    return pm


def recycle(paths):
    """Sends files or folders to the Windows Recycle Bin (anywhere else they are deleted). Returns an error text or ''."""
    paths = [os.path.normpath(p) for p in paths if os.path.exists(p)]
    if not paths:
        return ""
    if sys.platform == "win32":
        class FILEOP(ctypes.Structure):
            _fields_ = [("hwnd", ctypes.c_void_p), ("wFunc", ctypes.c_uint), ("pFrom", ctypes.c_wchar_p), ("pTo", ctypes.c_wchar_p), ("fFlags", ctypes.c_ushort),
                        ("fAnyOperationsAborted", ctypes.c_int), ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.c_wchar_p)]
        op = FILEOP()
        op.wFunc = 3                                                     # FO_DELETE
        op.pFrom = "\0".join(paths) + "\0\0"
        op.fFlags = 0x40 | 0x10 | 0x4 | 0x400                           # allow undo (Recycle Bin), no prompts, silent, no error dialog
        rc = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        return "" if rc == 0 and not op.fAnyOperationsAborted else "Windows could not move some of them to the Recycle Bin."
    err = ""
    for p in paths:
        try:
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        except OSError as ex:
            err = str(ex)
    return err


def unique(dest_dir, name):
    base, ext = os.path.splitext(name)
    p, k = os.path.join(dest_dir, name), 1
    while os.path.exists(p):
        k += 1
        p = os.path.join(dest_dir, "%s (%d)%s" % (base, k, ext))
    return p


def move_into(paths, dest_dir):
    """Moves pictures or folders into a folder. Returns (how many moved, error text)."""
    n, err = 0, ""
    for p in paths:
        if os.path.normpath(os.path.dirname(p)) == os.path.normpath(dest_dir):
            continue
        if os.path.isdir(p) and os.path.normcase(os.path.normpath(dest_dir)).startswith(os.path.normcase(os.path.normpath(p)) + os.sep):
            err = "A folder cannot go inside itself."
            continue
        try:
            shutil.move(p, unique(dest_dir, os.path.basename(p)))
            n += 1
        except OSError as ex:
            err = str(ex)
    return n, err


class GalleryList(QListWidget):
    dropped = Signal(list, str)                       # paths, folder they were dropped on

    def __init__(self):
        super().__init__()
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setIconSize(QSize(220, 160))
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setMovement(QListWidget.Movement.Static)
        self.setSpacing(10)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)      # Ctrl and Shift click, Ctrl+A
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.setWordWrap(True)

    def _target(self, e):
        it = self.itemAt(e.position().toPoint())
        return it if it is not None and it.data(ROLE_KIND) in ("dir", "up") else None

    def dragEnterEvent(self, e):
        e.acceptProposedAction()

    def dragMoveEvent(self, e):
        e.acceptProposedAction() if self._target(e) else e.ignore()

    def dropEvent(self, e):
        t = self._target(e)
        if t is None:
            e.ignore()
            return
        paths = [i.data(ROLE_PATH) for i in self.selectedItems() if i.data(ROLE_KIND) in ("pic", "dir") and i is not t]
        e.accept()
        if paths:
            self.dropped.emit(paths, t.data(ROLE_PATH))


class GalleryWidget(QWidget):
    def __init__(self, win, root, on_edit):
        super().__init__()
        self.win, self.root, self.on_edit = win, root, on_edit
        self.cur = root
        self._thumbs = {}
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.up_btn = QPushButton("← Up")
        self.up_btn.clicked.connect(self.go_up)
        self.where = QLabel("")
        self.where.setObjectName("xaSub")
        bar.addWidget(self.up_btn)
        bar.addWidget(self.where, 1)
        for txt, fn in (("New folder", self.new_folder), ("Select all", lambda: self.list.selectAll()), ("Delete selected", self.delete_selected),
                        ("Open in Windows", self.open_here)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, f=fn: f())
            bar.addWidget(b)
        v.addLayout(bar)
        self.list = GalleryList()
        self.list.itemDoubleClicked.connect(self._open_item)
        self.list.customContextMenuRequested.connect(self._menu)
        self.list.dropped.connect(self._dropped)
        self.hover = HoverPlay(self.list, os.path.join(root, ".hover"))                  # frames for the hover play (a hidden folder, skipped by the folder list)
        self.list.itemSelectionChanged.connect(self._count)
        v.addWidget(self.list, 1)
        self.info = QLabel("")
        self.info.setObjectName("xaSub")
        v.addWidget(self.info)
        QShortcut(QKeySequence.StandardKey.Delete, self.list, activated=self.delete_selected, context=Qt.ShortcutContext.WidgetShortcut)
        QShortcut(QKeySequence("Ctrl+A"), self.list, activated=self.list.selectAll, context=Qt.ShortcutContext.WidgetShortcut)
        QShortcut(QKeySequence("Backspace"), self.list, activated=self.go_up, context=Qt.ShortcutContext.WidgetShortcut)
        self._key = None

    # ---------- showing
    def _folders(self):
        return sorted([d for d in glob.glob(os.path.join(self.cur, "*")) if os.path.isdir(d)], key=lambda d: os.path.basename(d).lower())

    def _pictures(self):
        fs = [f for f in glob.glob(os.path.join(self.cur, "*")) if f.lower().endswith(EXTS)]
        return sorted(fs, key=os.path.getmtime, reverse=True)

    def refresh(self, force=False):
        os.makedirs(self.root, exist_ok=True)
        if not os.path.isdir(self.cur):
            self.cur = self.root
        dirs, pics = self._folders(), self._pictures()
        key = (self.cur, tuple(dirs), tuple((f, os.path.getmtime(f)) for f in pics[:MAX_SHOWN]))
        if key == self._key and not force:
            return                                            # nothing new: keep what is shown (and the selection)
        self._key = key
        self.list.clear()
        fold = QIcon(look.icon_pixmap("folder", "#b39a55", 96, 4))
        if self.cur != self.root:
            it = QListWidgetItem(fold, "← back")
            it.setData(ROLE_PATH, os.path.dirname(self.cur))
            it.setData(ROLE_KIND, "up")
            it.setToolTip("Drop pictures here to take them out of this folder")
            self.list.addItem(it)
        for d in dirs:
            n = len(glob.glob(os.path.join(d, "*")))
            it = QListWidgetItem(fold, "%s\n(%d)" % (os.path.basename(d), n))
            it.setData(ROLE_PATH, d)
            it.setData(ROLE_KIND, "dir")
            it.setToolTip("Double-click to open. Drop pictures here to put them in this folder.")
            self.list.addItem(it)
        for f in pics[:MAX_SHOWN]:
            vid = video_of(f)
            it = QListWidgetItem(QIcon(play_badge(self._thumb(f)) if vid else self._thumb(f)), time.strftime("%d %b %H:%M", time.localtime(os.path.getmtime(f))))
            it.setData(ROLE_PATH, f)
            it.setData(ROLE_KIND, "pic")
            it.setToolTip(os.path.basename(f) + ("\nA clip: rest the mouse on it to see it move, double-click to play it large." if vid else ""))
            self.list.addItem(it)
        rel = os.path.relpath(self.cur, self.root)
        self.where.setText("All pictures" if rel == "." else "All pictures  ›  " + rel.replace(os.sep, "  ›  "))
        self.up_btn.setEnabled(self.cur != self.root)
        self.info.setText("%d pictures%s. Right-click for more. Ctrl or Shift click to pick several, drag onto a folder to move them." % (
            len(pics), " (showing the newest %d)" % MAX_SHOWN if len(pics) > MAX_SHOWN else ""))

    def _thumb(self, f):
        k = (f, os.path.getmtime(f))
        if k not in self._thumbs:
            rd = QImageReader(f)
            sz = rd.size()
            if sz.isValid():
                rd.setScaledSize(sz.scaled(220, 160, Qt.AspectRatioMode.KeepAspectRatio))    # decode small, not the full picture
            self._thumbs[k] = QPixmap.fromImage(rd.read())
            if len(self._thumbs) > 1500:
                self._thumbs.clear()
        return self._thumbs[k]

    def _count(self):
        n = len([i for i in self.list.selectedItems() if i.data(ROLE_KIND) in ("pic", "dir")])
        if n:
            self.info.setText("%d selected. Delete key or right-click to delete, drag onto a folder to move." % n)

    # ---------- going around
    def go_up(self):
        if self.cur != self.root:
            self.cur = os.path.dirname(self.cur)
            self.refresh(True)

    def _open_item(self, it):
        k, p = it.data(ROLE_KIND), it.data(ROLE_PATH)
        if k in ("dir", "up"):
            self.cur = p
            self.refresh(True)
        elif k == "pic":
            v = video_of(p)
            if v:
                import video_viewer
                video_viewer.open_full(v, self.window())                     # a clip: plays large
            else:
                self.on_edit(p)

    def open_here(self):
        self.win._open_folder(self.cur)

    # ---------- folders
    def new_folder(self, move_these=None):
        name, ok = QInputDialog.getText(self, "New folder", "Folder name:")
        name = "".join(c for c in (name or "") if c not in '\\/:*?"<>|').strip()
        if not ok or not name:
            return None
        p = os.path.join(self.cur, name)
        try:
            os.makedirs(p, exist_ok=True)
        except OSError as ex:
            QMessageBox.warning(self, "New folder", str(ex))
            return None
        if move_these:
            self._move(move_these, p)
        self.refresh(True)
        return p

    def rename_folder(self, d):
        name, ok = QInputDialog.getText(self, "Rename folder", "New name:", text=os.path.basename(d))
        name = "".join(c for c in (name or "") if c not in '\\/:*?"<>|').strip()
        if ok and name and name != os.path.basename(d):
            try:
                os.rename(d, os.path.join(os.path.dirname(d), name))
            except OSError as ex:
                QMessageBox.warning(self, "Rename folder", str(ex))
            self.refresh(True)

    def all_folders(self):
        out = []
        for dp, dn, _f in os.walk(self.root):
            dn.sort(key=str.lower)
            for d in dn:
                out.append(os.path.join(dp, d))
        return out

    # ---------- moving and deleting
    def _paths(self, kinds=("pic",)):
        return [i.data(ROLE_PATH) for i in self.list.selectedItems() if i.data(ROLE_KIND) in kinds]

    def _move(self, paths, dest):
        n, err = move_into(paths, dest)
        if err:
            QMessageBox.warning(self, "Gallery", err)
        self.refresh(True)

    def _dropped(self, paths, dest):
        self._move(paths, dest)

    def delete_paths(self, paths):
        if not paths:
            return
        dirs = [p for p in paths if os.path.isdir(p)]
        what = "%d picture%s" % (len(paths) - len(dirs), "" if len(paths) - len(dirs) == 1 else "s") if len(paths) > len(dirs) else ""
        if dirs:
            what += (" and " if what else "") + "%d folder%s with everything in %s" % (len(dirs), "" if len(dirs) == 1 else "s", "it" if len(dirs) == 1 else "them")
        if QMessageBox.question(self, "Delete", "Move %s to the Recycle Bin?" % what, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        err = recycle(paths)
        if err:
            QMessageBox.warning(self, "Delete", err)
        self.refresh(True)

    def delete_selected(self):
        self.delete_paths(self._paths(("pic", "dir")))

    # ---------- right click
    def _menu(self, pos):
        self._make_menu(pos).exec(self.list.viewport().mapToGlobal(pos))

    def _make_menu(self, pos):
        it = self.list.itemAt(pos)
        m = QMenu(self)
        if it is not None and not it.isSelected():
            if not (QApplication_keys() & Qt.KeyboardModifier.ControlModifier):
                self.list.clearSelection()
            it.setSelected(True)
        pics, dirs = self._paths(("pic",)), self._paths(("dir",))
        if pics:
            if len(pics) == 1:
                m.addAction("Edit in the Render tab (paint a part to change)", lambda p=pics[0]: self.on_edit(p))
                m.addAction("Show in Windows", lambda p=pics[0]: self.win._open_folder(os.path.dirname(p)))
            sub = m.addMenu("Move to folder")
            sub.addAction("New folder...", lambda ps=pics: self.new_folder(ps))
            sub.addSeparator()
            if self.cur != self.root:
                sub.addAction("All pictures (main folder)", lambda ps=pics: self._move(ps, self.root))
            for d in self.all_folders():
                if os.path.normpath(d) != os.path.normpath(self.cur):
                    sub.addAction(os.path.relpath(d, self.root).replace(os.sep, "  ›  "), lambda ps=pics, dd=d: self._move(ps, dd))
            m.addSeparator()
        if len(dirs) == 1 and not pics:
            m.addAction("Open", lambda d=dirs[0]: (setattr(self, "cur", d), self.refresh(True)))
            m.addAction("Rename...", lambda d=dirs[0]: self.rename_folder(d))
        if pics or dirs:
            n = len(pics) + len(dirs)
            m.addAction("Delete" if n == 1 else "Delete %d selected" % n, lambda ps=pics + dirs: self.delete_paths(ps))
        if it is None or not (pics or dirs):
            m.addAction("New folder...", self.new_folder)
            m.addAction("Select all", self.list.selectAll)
        return m


def QApplication_keys():
    from PySide6.QtWidgets import QApplication
    return QApplication.keyboardModifiers()

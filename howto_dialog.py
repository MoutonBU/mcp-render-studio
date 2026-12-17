"""How to: the step-by-step cards (what node to use, what to press) inside the program, for new users."""
import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QListWidget, QPushButton, QScrollArea, QLabel, QVBoxLayout

CARDS = [
    ("1_new_angle.png", "Make a new angle of the room"),
    ("2_whole_room.png", "Keep the whole room the same"),
    ("3_first_last_frame.png", "First and last frame for video"),
    ("4_edit_objects.png", "Change one thing in a picture"),
    ("5_depth_of_field.png", "Depth of field from the depth map"),
    ("6_match_reference_camera.png", "Put everything where it stands"),
    ("7_mark_up_any_picture.png", "Mark up any picture, then generate"),
]


import scene_cards
FIRST_SCENE = len(CARDS)
CARDS.extend(("",card[0]) for card in scene_cards.CARDS)


def scene_help(parent,exterior=False,detail=False):
    b = QPushButton("How to use Scene Memory…")
    b.setAutoDefault(False)
    b.clicked.connect(lambda:open_howto(parent,FIRST_SCENE+(4 if detail else int(exterior))))
    return b


def card_dir():
    for base in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.abspath(__file__))):
        d = os.path.join(base, "howto") if base else ""
        if d and os.path.isdir(d):
            return d
    return ""


class HowToDialog(QDialog):
    def __init__(self, parent=None, start=0):
        super().__init__(parent)
        self.setWindowTitle("How to")
        size = self.screen().availableGeometry()
        self.resize(min(1390,size.width()-60),min(900,size.height()-80))
        self.dir = card_dir()
        self.pix = None
        lay = QHBoxLayout(self)
        left = QVBoxLayout()
        self.lst = QListWidget()
        self.lst.setFixedWidth(286)
        self.lst.setWordWrap(True)
        for f, t in CARDS:
            self.lst.addItem("%d.  %s" % (CARDS.index((f, t)) + 1, t))
        self.lst.currentRowChanged.connect(self.show_card)
        left.addWidget(self.lst, 1)
        row = QHBoxLayout()
        self.prev = QPushButton("< Back")
        self.nxt = QPushButton("Next >")
        self.prev.clicked.connect(lambda: self.lst.setCurrentRow(max(0, self.lst.currentRow() - 1)))
        self.nxt.clicked.connect(lambda: self.lst.setCurrentRow(min(len(CARDS) - 1, self.lst.currentRow() + 1)))
        row.addWidget(self.prev)
        row.addWidget(self.nxt)
        left.addLayout(row)
        lay.addLayout(left)
        self.view = QLabel()
        self.view.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(self.view)
        self.sa = sa
        lay.addWidget(sa, 1)
        self.lst.setCurrentRow(max(0, min(start, len(CARDS) - 1)))

    def show_card(self, i):
        if i < 0:
            return
        self.sa.verticalScrollBar().setValue(0)
        if i>=FIRST_SCENE:
            self.pix = scene_cards.draw(i-FIRST_SCENE)
            self.fit()
            return
        p = os.path.join(self.dir, CARDS[i][0]) if self.dir else ""
        self.pix = QPixmap(p) if p and os.path.exists(p) else None
        self.fit()

    def fit(self):
        if self.pix is None or self.pix.isNull():
            self.view.setText("This card is missing from the installation.")
            return
        w = max(300, self.sa.viewport().width() - 8)
        self.view.setPixmap(self.pix.scaledToWidth(w, Qt.TransformationMode.SmoothTransformation))

    def showEvent(self, e):
        super().showEvent(e)
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self.fit)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fit()


def open_howto(parent=None, start=0):
    HowToDialog(parent, start).exec()

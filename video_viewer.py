"""Full size video viewer: a large window that plays a clip with sound, a scrub bar, and the space key for play / pause.
Uses Qt's own player (the same one the cards use); when it is missing the computer's video player opens instead."""
import look as _palette
import os

from PySide6.QtCore import Qt, QUrl
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
    OK = True
except Exception:
    OK = False

_OPEN = []


def _t(ms):
    s = max(0, int(ms / 1000))
    return "%d:%02d" % (s // 60, s % 60)


class _Split(QWidget):
    """Before / after in one picture: the new clip on the left of the divider, the original on the right. Drag the divider."""

    def __init__(self, names, parent=None):
        super().__init__(parent)
        self.a = self.b = None
        self.frac = 0.5
        self.names = names
        self.setMinimumSize(320, 180)
        self.setCursor(Qt.CursorShape.SplitHCursor)

    def set_a(self, img):
        self.a = img
        self.update()

    def set_b(self, img):
        self.b = img
        self.update()

    def _move(self, e):
        self.frac = min(1.0, max(0.0, e.position().x() / max(1, self.width())))
        self.update()

    mousePressEvent = _move
    mouseMoveEvent = _move

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor(0, 0, 0))
        ref = self.a or self.b
        if ref is None:
            return
        s = ref.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        r = QRectF((self.width() - s.width()) / 2, (self.height() - s.height()) / 2, s.width(), s.height())
        x = r.x() + r.width() * self.frac
        if self.b is not None:
            p.drawImage(r, self.b)
        if self.a is not None:
            p.save()
            p.setClipRect(QRectF(r.x(), r.y(), x - r.x(), r.height()))
            p.drawImage(r, self.a)
            p.restore()
        p.setPen(QPen(QColor(_palette.theme_qss("#b39a55")), 2))
        p.drawLine(int(x), int(r.top()), int(x), int(r.bottom()))
        p.setBrush(QColor(_palette.theme_qss("#b39a55")))
        p.drawEllipse(QRectF(x - 9, r.center().y() - 9, 18, 18))
        p.setPen(QColor("#fff"))
        p.setBrush(QColor(0, 0, 0, 150))
        for txt, left in ((self.names[0], True), (self.names[1], False)):
            w = p.fontMetrics().horizontalAdvance(txt) + 16
            tx = r.x() + 10 if left else r.right() - w - 10
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(tx, r.y() + 10, w, 22), 11, 11)
            p.setPen(QColor("#fff"))
            p.drawText(QRectF(tx, r.y() + 10, w, 22), Qt.AlignmentFlag.AlignCenter, txt)
        p.end()


class ViewerDialog(QDialog):
    def __init__(self, path, parent=None, other=None, names=("New", "Original")):
        super().__init__(parent)
        self.setWindowTitle(os.path.basename(path) + ("   (drag the divider to compare)" if other else ""))
        self.resize(1280, 760)
        self.setStyleSheet("QDialog{background:#000;} QLabel{color:#ddd;} QPushButton{padding:6px 14px;}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        self.split = _Split(names) if other else None
        self.view = QLabel("Loading...")
        self.view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.view.setMinimumSize(320, 180)
        lay.addWidget(self.split if other else self.view, 1)
        if other:
            self.view.hide()
        row = QHBoxLayout()
        self.play = QPushButton("Pause")
        self.play.clicked.connect(self.toggle)
        self.bar = QSlider(Qt.Orientation.Horizontal)
        self.bar.setRange(0, 1000)
        self.bar.sliderPressed.connect(lambda: setattr(self, "_drag", True))
        self.bar.sliderReleased.connect(self._release)
        self.bar.sliderMoved.connect(self._moved)
        self.time = QLabel("0:00 / 0:00")
        self.time.setMinimumWidth(90)
        row.addWidget(self.play)
        row.addWidget(self.bar, 1)
        row.addWidget(self.time)
        lay.addLayout(row)
        self._drag = False
        self._img = None
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.9)
        self.player.setAudioOutput(self.audio)
        try:
            import inline_player
            inline_player.bind_default_output(self.audio)                   # follow the computer's current speakers
        except Exception:
            pass
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._frame)
        self.player.positionChanged.connect(self._pos)
        self.player.mediaStatusChanged.connect(self._status)
        self._path = path
        self.player.errorOccurred.connect(self._error)
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player2 = None
        if other:                                                  # the original runs silently beside it and follows its position
            self.player2 = QMediaPlayer(self)
            self.sink2 = QVideoSink(self)
            self.player2.setVideoSink(self.sink2)
            self.sink2.videoFrameChanged.connect(self._frame2)
            self.player2.setSource(QUrl.fromLocalFile(other))
        self.player.play()
        if self.player2:
            self.player2.play()

    def _error(self, *_a):
        """Qt cannot play this file here: the computer's own player takes over."""
        QDesktopServices.openUrl(QUrl.fromLocalFile(self._path))
        self.close()

    def _frame(self, f):
        if not f.isValid():
            return
        img = f.toImage()
        if not img.isNull():
            self._img = img
            if self.split is not None:
                self.split.set_a(img)
            else:
                self._paint()

    def _frame2(self, f):
        if f.isValid() and self.split is not None:
            img = f.toImage()
            if not img.isNull():
                self.split.set_b(img)

    def _both(self, fn):
        for pl in (self.player, self.player2):
            if pl is not None:
                fn(pl)

    def _paint(self):
        if self._img is None:
            return
        pm = QPixmap.fromImage(self._img).scaled(self.view.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.view.setPixmap(pm)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._paint()

    def _pos(self, ms):
        d = max(1, self.player.duration())
        if self.player2 is not None and abs(self.player2.position() - ms) > 150:
            self.player2.setPosition(ms)                         # keep the two clips together
        if not self._drag:
            self.bar.setValue(int(ms * 1000 / d))
        self.time.setText("%s / %s" % (_t(ms), _t(d)))

    def _moved(self, v):
        t = int(v * max(1, self.player.duration()) / 1000)
        self._both(lambda pl: pl.setPosition(t))

    def _release(self):
        self._drag = False
        self._moved(self.bar.value())

    def _status(self, st):
        if st == QMediaPlayer.MediaStatus.EndOfMedia:
            self.play.setText("Play again")

    def toggle(self):
        if self.player.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia:
            self._both(lambda pl: pl.setPosition(0))
            self._both(lambda pl: pl.play())
            self.play.setText("Pause")
        elif self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._both(lambda pl: pl.pause())
            self.play.setText("Play")
        else:
            self._both(lambda pl: pl.play())
            self.play.setText("Pause")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Space:
            self.toggle()
        elif e.key() == Qt.Key.Key_Left:
            t = max(0, self.player.position() - 1000)
            self._both(lambda pl: pl.setPosition(t))
        elif e.key() == Qt.Key.Key_Right:
            t = self.player.position() + 1000
            self._both(lambda pl: pl.setPosition(t))
        elif e.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self._both(lambda pl: pl.stop())
        if self in _OPEN:
            _OPEN.remove(self)
        super().closeEvent(e)


def open_full(path, parent=None, other=None, names=("New", "Original")):
    """Opens the clip in the large viewer (or the computer's player when Qt cannot show it). With `other` (a second clip, e.g. the original) a before / after divider appears."""
    if not path or not os.path.exists(path):
        return
    if not OK:
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        return
    d = ViewerDialog(path, parent, other if other and os.path.exists(other) else None, names)
    _OPEN.append(d)
    d.show()

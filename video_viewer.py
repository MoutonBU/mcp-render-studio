"""Full size video viewer: a large window that plays a clip with sound, a scrub bar, and the space key for play / pause.
Uses Qt's own player (the same one the cards use); when it is missing the computer's video player opens instead."""
import os

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
    OK = True
except Exception:
    OK = False

_OPEN = []


def _t(ms):
    s = max(0, int(ms / 1000))
    return "%d:%02d" % (s // 60, s % 60)


class ViewerDialog(QDialog):
    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.setWindowTitle(os.path.basename(path))
        self.resize(1280, 760)
        self.setStyleSheet("QDialog{background:#000;} QLabel{color:#ddd;} QPushButton{padding:6px 14px;}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        self.view = QLabel("Loading...")
        self.view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.view.setMinimumSize(320, 180)
        lay.addWidget(self.view, 1)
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
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._frame)
        self.player.positionChanged.connect(self._pos)
        self.player.mediaStatusChanged.connect(self._status)
        self._path = path
        self.player.errorOccurred.connect(self._error)
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()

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
            self._paint()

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
        if not self._drag:
            self.bar.setValue(int(ms * 1000 / d))
        self.time.setText("%s / %s" % (_t(ms), _t(d)))

    def _moved(self, v):
        self.player.setPosition(int(v * max(1, self.player.duration()) / 1000))

    def _release(self):
        self._drag = False
        self._moved(self.bar.value())

    def _status(self, st):
        if st == QMediaPlayer.MediaStatus.EndOfMedia:
            self.play.setText("Play again")

    def toggle(self):
        if self.player.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia:
            self.player.setPosition(0)
            self.player.play()
            self.play.setText("Pause")
        elif self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.play.setText("Play")
        else:
            self.player.play()
            self.play.setText("Pause")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Space:
            self.toggle()
        elif e.key() == Qt.Key.Key_Left:
            self.player.setPosition(max(0, self.player.position() - 1000))
        elif e.key() == Qt.Key.Key_Right:
            self.player.setPosition(self.player.position() + 1000)
        elif e.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self.player.stop()
        if self in _OPEN:
            _OPEN.remove(self)
        super().closeEvent(e)


def open_full(path, parent=None):
    """Opens the clip in the large viewer (or the computer's player when Qt cannot show it)."""
    if not path or not os.path.exists(path):
        return
    if not OK:
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        return
    d = ViewerDialog(path, parent)
    _OPEN.append(d)
    d.show()

"""Plays videos inside their card in the Workspace (picture and sound), instead of the computer's own player.
One video plays at a time. Click to play / pause; it stops at the end. Falls back to the computer's player when Qt's media part is missing."""
import os

from PySide6.QtCore import QObject, QUrl

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
    OK = True
except Exception:                      # an older build without the media part
    OK = False


class _Player(QObject):
    def __init__(self):
        super().__init__()
        self.node = None
        self.path = ""
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.9)
        self.player.setAudioOutput(self.audio)
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._frame)
        self.player.mediaStatusChanged.connect(self._status)
        self.player.errorOccurred.connect(lambda *_a: self._external())

    def _frame(self, f):
        n = self.node
        if n is None or not f.isValid():
            return
        img = f.toImage()
        if not img.isNull():
            n._frame = img
            n._pos = (self.player.position(), max(1, self.player.duration()))
            n.update()

    def _status(self, st):
        if st == QMediaPlayer.MediaStatus.EndOfMedia:
            self.stop()

    def _external(self):
        p = self.path
        self.stop()
        if p:
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(p))

    def toggle(self, node, path):
        if self.node is node and self.path == path:
            if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                self.player.pause()
                node._paused = True
            else:
                self.player.play()
                node._paused = False
            node.update()
            return
        self.stop()
        self.node, self.path = node, path
        node._paused = False
        self.player.setSource(QUrl.fromLocalFile(os.path.abspath(path)))
        self.player.play()

    def seek(self, node, frac):
        if self.node is node:
            self.player.setPosition(int(frac * max(1, self.player.duration())))

    def stop(self):
        n = self.node
        self.node, self.path = None, ""
        try:
            self.player.stop()
        except Exception:
            pass
        if n is not None:
            n._frame = None
            n._paused = False
            n.update()

    def playing(self, node):
        return self.node is node


_P = []


def player():
    if not OK:
        return None
    if not _P:
        _P.append(_Player())
    return _P[0]


def toggle(node, path):
    """Plays (or pauses) path inside node. Without the media part the computer's own player opens it."""
    p = player()
    if p is None:
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        return
    p.toggle(node, path)


def stop_node(node):
    p = player()
    if p is not None and p.playing(node):
        p.stop()


def paint_frame(node, p, ir):
    """Draws the playing frame and a thin progress line into the picture area. True when it drew something."""
    img = getattr(node, "_frame", None)
    if img is None:
        return False
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QPolygonF
    s = img.size().scaled(ir.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
    r = QRectF(ir.x() + (ir.width() - s.width()) / 2, ir.y() + (ir.height() - s.height()) / 2, s.width(), s.height())
    p.fillRect(ir, QColor(0, 0, 0))
    p.drawImage(r, img)
    pos, dur = getattr(node, "_pos", (0, 1))
    p.fillRect(QRectF(ir.x(), ir.bottom() - 4, ir.width(), 4), QColor(0, 0, 0, 160))
    p.fillRect(QRectF(ir.x(), ir.bottom() - 4, ir.width() * min(1.0, pos / float(dur)), 4), QColor("#b39a55"))
    if getattr(node, "_paused", False):
        cx, cy = ir.center().x(), ir.center().y()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 140))
        p.drawEllipse(QPointF(cx, cy), 26, 26)
        p.setBrush(QColor("#eceef0"))
        p.drawPolygon(QPolygonF([QPointF(cx - 8, cy - 13), QPointF(cx - 8, cy + 13), QPointF(cx + 14, cy)]))
    return True

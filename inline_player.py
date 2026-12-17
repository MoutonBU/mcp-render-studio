"""Plays videos inside their card in the Workspace (picture and sound), instead of the computer's own player.
One video plays at a time. Click to play / pause; it stops at the end. Falls back to the computer's player when Qt's media part is missing."""
import look as _palette
import os

from PySide6.QtCore import QObject, QUrl

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer, QVideoSink
    OK = True
except Exception:                      # an older build without the media part
    OK = False

_DEVICES = []


def bind_default_output(audio):
    """Points a QAudioOutput at the computer's CURRENT default speakers, now and whenever the default changes. A QAudioOutput made at start-up keeps the device it saw then, so after the
    default moved (headphones or Bluetooth plugged in, HDMI screen switched on or off, a call app taking over) the video played in silence."""
    if not OK:
        return

    def refresh(*_a):
        try:
            d = QMediaDevices.defaultAudioOutput()
            if not d.isNull():
                audio.setDevice(d)
            audio.setMuted(False)
        except Exception:
            pass
    refresh()
    try:
        md = QMediaDevices(audio)                      # lives as long as the audio output
        md.audioOutputsChanged.connect(refresh)
        audio._mot_devices = md
    except Exception:
        pass
    audio._mot_refresh = refresh


def no_sound_device():
    """True when the computer reports no audio output at all."""
    try:
        return OK and not QMediaDevices.audioOutputs()
    except Exception:
        return False


class _Player(QObject):
    def __init__(self):
        super().__init__()
        self.node = None
        self.path = ""
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.9)
        self.player.setAudioOutput(self.audio)
        bind_default_output(self.audio)
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._frame)
        self.player.mediaStatusChanged.connect(self._status)
        self.player.errorOccurred.connect(lambda *_a: self._fallback())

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
            self.complete()

    def complete(self):
        if self.node is not None and hasattr(self.node,"ended"):
            self.node.ended = True
        self.stop()

    def _fallback(self):
        """Qt could not play it: the program's own ffmpeg player takes over from now on."""
        n, path = self.node, self.path
        self.stop()
        ff = _FfPlayer()
        _P[:] = [ff]
        if n is not None and path:
            ff.toggle(n, path)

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
        getattr(self.audio, "_mot_refresh", lambda: None)()                 # the speakers may have changed since the last clip
        if no_sound_device():
            try:
                node.status.setText("No sound device found on this computer: playing without sound.")
            except Exception:
                pass
        self.apply(node)
        url = QUrl.fromLocalFile(os.path.abspath(path))
        data = getattr(node, "_media_bytes", None)
        if data:
            from PySide6.QtCore import QBuffer, QIODevice
            self._buffer = QBuffer()
            self._buffer.setData(data)
            self._buffer.open(QIODevice.OpenModeFlag.ReadOnly)
            self.player.setSourceDevice(self._buffer, url)
        else:
            self.player.setSource(url)
        self.player.play()

    def apply(self, node):
        if self.node is node and hasattr(node, "sound_level"):
            self.audio.setVolume(node.sound_level())

    def seek(self, node, frac):
        if self.node is node:
            self.player.setPosition(int(frac * max(1, self.player.duration())))

    def stop(self):
        n = self.node
        self.node, self.path = None, ""
        try:
            self.player.stop()
            if getattr(self, "_buffer", None) is not None:
                self.player.setSource(QUrl())
                self._buffer = None
        except Exception:
            pass
        if n is not None:
            n._frame = None
            n._paused = False
            n.update()

    def playing(self, node):
        return self.node is node


class _FfPlayer(QObject):
    """Plays with the program's own ffmpeg: frames drawn into the card, sound through the sound card (sounddevice). No Qt media part needed."""
    from PySide6.QtCore import Signal as _Sig
    frame_ready = _Sig(object, object, int, int, int)
    ended = _Sig(int)

    def __init__(self):
        super().__init__()
        self.node, self.path = None, ""
        self.gen = 0
        self.gain = 0.9
        self.paused = False
        self.pos_ms, self.dur_ms = 0, 1
        self.frame_ready.connect(self._show)
        self.ended.connect(self._complete)
        from PySide6.QtCore import QCoreApplication
        app = QCoreApplication.instance()
        if app:
            app.aboutToQuit.connect(self.stop)

    def _complete(self,g):
        if g==self.gen:
            if self.node is not None and hasattr(self.node,"ended"):
                self.node.ended = True
            self.stop()

    def _show(self, node, img, pos, dur, generation):
        if node is self.node and generation == self.gen:
            node._frame = img
            node._pos = (pos, max(1, dur))
            node.update()

    def toggle(self, node, path):
        if self.node is node and self.path == path:
            self.paused = not self.paused
            node._paused = self.paused
            node.update()
            return
        self.stop()
        self.node, self.path, self.paused = node, path, False
        node._paused = False
        self.apply(node)
        self._start(0)

    def apply(self, node):
        if self.node is node and hasattr(node, "sound_level"):
            self.gain = node.sound_level()

    def seek(self, node, frac):
        if self.node is node:
            self._start(int(frac * self.dur_ms))

    def _start(self, start_ms):
        import threading
        self.gen += 1
        g = self.gen
        data = getattr(self.node, "_media_bytes", None)
        width = getattr(self.node, "playback_width", lambda: 960)()
        threading.Thread(target=self._run, args=(g, self.node, self.path, start_ms, data, width), daemon=True).start()

    def _run(self, g, node, path, start_ms, data, width):
        import re
        import subprocess
        import sys
        import time
        import node_media as NM
        from PySide6.QtGui import QImage
        exe = NM.ffmpeg_exe()
        if not exe:
            return
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        # Rendered previews are fast-start MP4s. Feed independent audio and video
        # decoders from the same immutable bytes, even if the file has gone away.
        import threading
        source = "pipe:0" if data else path
        def decoder(args):
            proc = subprocess.Popen([exe,"-v","quiet","-threads","4",*ss,"-i",source,*args,"-"],
                                    stdin=subprocess.PIPE if data else None,
                                    stdout=subprocess.PIPE,creationflags=flags)
            if data:
                def feed():
                    try:
                        with proc.stdin:
                            proc.stdin.write(data)
                    except OSError:
                        pass  # decoder stopped on seek or clip change
                threading.Thread(target=feed,daemon=True).start()
            return proc
        info = subprocess.run([exe,"-hide_banner","-i",source],input=data,
                              capture_output=True,creationflags=flags).stderr.decode(errors="replace")
        if g != self.gen:
            return
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
        self.dur_ms = int((int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) * 1000) if m else 1
        fm = re.search(r"([\d.]+) fps", info)
        fps = float(fm.group(1)) if fm else 24.0
        dims = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", info)
        w0,h0 = map(int,dims.groups()) if dims else NM.video_size(path)
        if data:
            # Keep native detail for short previews, with a bounded decode size
            # for 4K/8K clips on smaller monitors, including portrait footage.
            scale = min(1.,max(2560,width)/max(w0,h0))
            w,h = (max(2,round(n*scale/2)*2) for n in (w0,h0))
        else:
            w = min(width,w0) // 2 * 2
            h = max(2,round(h0*w/max(1,w0)/2)*2)
        ss = ["-ss", "%.3f" % (start_ms / 1000.0)] if start_ms else []
        vp = decoder(["-vf", "scale=%d:%d:flags=lanczos" % (w,h), "-f","rawvideo","-pix_fmt","rgb24"])
        size = w*h*3
        # Start the audio and playback clock only when video is ready.
        first = vp.stdout.read(size)
        audio = None
        if self.gen==g and len(first)==size and re.search(r"Audio:", info):
            try:
                ap = decoder(["-vn","-f","f32le","-ac","2","-ar","48000"])
                finished = threading.Event()

                def pump():
                    # A seek may stop the decoder during a blocking write.
                    # Only this thread owns the stream, including teardown.
                    try:
                        import sounddevice as sd
                        if finished.is_set() or self.gen != g:
                            return
                        with sd.RawOutputStream(samplerate=48000, channels=2, dtype="float32") as stream:
                            while self.gen == g and not finished.is_set():
                                if self.paused:
                                    finished.wait(.05)
                                    continue
                                b = ap.stdout.read(4800 * 8)
                                if not b or self.gen != g or finished.is_set():
                                    break
                                if self.gain < .999:
                                    import numpy as np
                                    b = (np.frombuffer(b, dtype=np.float32) * np.float32(self.gain)).tobytes()
                                stream.write(b)
                    except Exception:
                        pass  # Video can continue without an output device.
                    finally:
                        if ap.poll() is None:
                            ap.kill()
                        ap.wait()
                        ap.stdout.close()

                threading.Thread(target=pump, daemon=False).start()
                audio = (ap, finished)
            except Exception:
                audio = None
        t0, shown = time.time(), 0
        paused_for = 0.0
        while self.gen == g:
            if self.paused:
                ps = time.time()
                while self.paused and self.gen == g:
                    time.sleep(0.05)
                paused_for += time.time() - ps
                continue
            buf = first if not shown else vp.stdout.read(size)
            if len(buf) < size:
                break
            shown += 1
            due = t0 + paused_for + shown / fps
            delay = due - time.time()
            if delay > 0:
                time.sleep(delay)
            elif delay < -0.2:
                continue                                  # running late: skip this frame
            img = QImage(buf, w, h, w * 3, QImage.Format.Format_RGB888).copy()
            self.frame_ready.emit(node, img, start_ms + int(shown * 1000 / fps), self.dur_ms, g)
        if audio:
            audio[1].set()
        for pr in (vp, audio[0] if audio else None):
            try:
                if pr:
                    pr.kill()
            except OSError:
                pass
        vp.wait()
        vp.stdout.close()
        if self.gen == g:                                  # reached the end
            self.ended.emit(g)

    def stop(self):
        self.gen += 1
        n = self.node
        self.node, self.path = None, ""
        if n is not None:
            n._frame = None
            n._paused = False
            n.update()

    def playing(self, node):
        return self.node is node


_P = []


def player():
    """The player: Qt's media part when it is there and works, else the program's own ffmpeg player."""
    if not _P:
        _P.append(_Player() if OK else _FfPlayer())
    return _P[0]


def toggle(node, path):
    """Plays (or pauses) path inside node."""
    player().toggle(node, path)


def apply_sound(node):
    """The card's mute / volume changed: takes effect at once if this card is the one playing."""
    if _P:
        _P[0].apply(node)


def stop_node(node):
    p = player()
    if p.playing(node):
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
    p.fillRect(QRectF(ir.x(), ir.bottom() - 4, ir.width() * min(1.0, pos / float(dur)), 4), QColor(_palette.theme_qss("#b39a55")))
    if getattr(node, "_paused", False):
        cx, cy = ir.center().x(), ir.center().y()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 140))
        p.drawEllipse(QPointF(cx, cy), 26, 26)
        p.setBrush(QColor("#eceef0"))
        p.drawPolygon(QPolygonF([QPointF(cx - 8, cy - 13), QPointF(cx - 8, cy + 13), QPointF(cx + 14, cy)]))
    return True

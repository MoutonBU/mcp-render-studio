"""Live preview on the card: while the Depth of field or Lens FX dialog is open, every change is worked out (in a background thread, on a smaller copy of the latest picture) and shown on the card itself.
Nothing is added to the history until Apply; Cancel puts the card back as it was."""
import os
import threading

from PySide6.QtCore import QObject, QTimer, Signal


class Live(QObject):
    done = Signal(str, int)

    def __init__(self, g):
        super().__init__()
        self.g = g
        self.gen = 0
        self.busy = False
        self.pending = None
        self.t = QTimer(self)
        self.t.setSingleShot(True)
        self.t.timeout.connect(self._go)
        self.done.connect(self._show)
        self.src = self._latest()
        self.small = ""
        self.hi0 = getattr(g, "hi", 0)

    def _latest(self):
        g = self.g
        for p in [getattr(g, "path", "")] + list(reversed(getattr(g, "history", []) or [])):
            if isinstance(p, str) and os.path.exists(p) and p.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and not p.endswith(("_dof.png", "_fx.png", "_live.png")):
                return p
        return ""

    def _small(self):
        if self.small and os.path.exists(self.small):
            return self.small
        import cv2
        im = cv2.imread(self.src)
        if im is None:
            return ""
        h, w = im.shape[:2]
        s = min(1.0, 960.0 / w)
        if s < 1:
            im = cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        self.small = os.path.splitext(self.src)[0] + "_live_src.png"
        cv2.imwrite(self.small, im)
        return self.small

    def schedule(self, dof, lfx):
        """dof: the depth of field settings (or {}), lfx: the Lens FX settings (or None)."""
        if not self.src:
            return
        self.pending = (dict(dof or {}), dict(lfx) if lfx else None)
        self.t.start(280)

    def _go(self):
        if self.busy or self.pending is None:
            if self.pending is not None:
                self.t.start(200)
            return
        dof, lfx = self.pending
        self.pending = None
        self.busy = True
        self.gen += 1
        gen = self.gen
        src = self._small()
        g = self.g
        try:
            import node_dof
            dp = node_dof._depth_path(g.canvas, g)
            mm = dof.get("mm") or node_dof.shot_mm(g.canvas, g)
        except Exception:
            dp, mm = "", None

        def work():
            out = ""
            try:
                import node_dof
                import lensfx
                cur = src
                if dof and dof.get("lens") not in (None, "deep"):
                    o = node_dof.apply_blur(cur, dp, dof, out_path=os.path.splitext(src)[0] + "_live_dof.png", mm=mm)
                    cur = o or cur
                if lfx and lfx.get("on"):
                    ent = node_dof._COC.get(cur)
                    cur = lensfx.apply_file(cur, lfx, os.path.splitext(src)[0] + "_live.png", sharp_path=(ent[0] if ent else None), coc=(ent[1] if ent else None), dof=dof)
                out = cur
            except Exception as ex:
                out = ""
                try:
                    print("live preview failed:", ex)
                except Exception:
                    pass
            self.done.emit(out, gen)
        threading.Thread(target=work, daemon=True).start()

    def _show(self, path, gen):
        self.busy = False
        if path and gen == self.gen and os.path.exists(path):
            try:                                              # only the painted picture is swapped: no fade-in, no reload of the card (that was the flashing)
                from PySide6.QtGui import QImage, QPixmap
                im = QImage(path)
                if not im.isNull():
                    self.g.pix = QPixmap.fromImage(im)
                    self.g.update()
            except Exception:
                pass
        if self.pending is not None:
            self.t.start(50)

    def restore(self):
        """Cancel: the card shows what it showed before."""
        self.pending = None
        try:
            self.g.show_history(self.hi0)
        except Exception:
            pass

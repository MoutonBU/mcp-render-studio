"""Keep Qt workers alive independently of transient cards and windows."""
from PySide6.QtCore import QCoreApplication, QThread, Slot


class StudioThread(QThread):
    def __init__(self, parent=None):
        # A card can disappear while its request is still running.
        app = QCoreApplication.instance()
        super().__init__(app if app is not None else parent)
        self.finished.connect(self.deleteLater)
        if app is not None:
            app.aboutToQuit.connect(self._drain)

    @Slot()
    def _drain(self):
        if self.isRunning():
            self.requestInterruption()
            self.wait()

"""Voice button, the 'Voice and assistant' block of the Models page, the download dialog, and the Prompt Agent node."""
import threading
import time

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressDialog, QPushButton, QVBoxLayout, QWidget)

import local_ai
from node_canvas import COSTERS, ENTRY_STYLE, EXTRA_ENTRIES, RUNNERS, AssistantNode, NodeCanvas
from node_media import combo, local_call, row2


def settings():
    import mot_studio_render as M
    return M.SETTINGS


def save():
    import mot_studio_render as M
    M.save_settings()


def voice_key():
    return settings().get("voice_tier", "medium")


def llm_key():
    return settings().get("llm_key", "gemma4b")


def llm_key_local():
    """The writing assistant for clips made on this computer. When the assistant is set to a cloud one (only the Comfy credits one spends credits on every clip), local clips use the best local writer that is installed instead.
    Set "cloud_writer_local_too" to true in settings.json to keep the cloud writer for local clips."""
    k = llm_key()
    if not str(k).startswith("cloud:") or settings().get("cloud_writer_local_too"):
        return k
    if str(k) != "cloud:comfy":       # Claude/ChatGPT/Gemini with the user's own key are billed by that company, not in Comfy credits
        return k
    import local_ai
    for cand in (settings().get("llm_local_key"), "gemma12b", "gemma4b", "gemma1b"):
        try:
            if cand and local_ai.llm_ready(cand):
                return cand
        except Exception:
            pass
    return "gemma4b" if not settings().get("llm_local_key") else settings().get("llm_local_key")


class Job(QThread):
    progress = Signal(float, str)
    done = Signal(object, str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn
        self.stop = False

    def run(self):
        try:
            res = self.fn(lambda f, t="": self.progress.emit(float(f), t), lambda: self.stop)
            self.done.emit(res, "")
        except local_ai.Cancelled:
            self.done.emit(None, "Cancelled.")
        except Exception as ex:
            self.done.emit(None, str(ex) or ex.__class__.__name__)


def run_with_progress(parent, title, fn, size_text=""):
    """Runs fn(progress, cancelled) with a progress window (modal). Returns (result, error)."""
    dlg = QProgressDialog(title, "Cancel", 0, 1000, parent)
    dlg.setWindowTitle(title)
    dlg.setMinimumDuration(0)
    dlg.setWindowModality(Qt.WindowModality.WindowModal)
    dlg.setMinimumWidth(460)
    dlg.setValue(0)
    th = Job(fn, dlg)
    out = {}
    th.progress.connect(lambda f, t: (dlg.setValue(int(f * 1000)), dlg.setLabelText(t or title)))
    th.done.connect(lambda r, e: (out.update(r=r, e=e), dlg.reset()))
    dlg.canceled.connect(lambda: setattr(th, "stop", True))
    th.start()
    while th.isRunning() or "e" not in out:
        QApplication.processEvents()
        time.sleep(0.02)
        if "e" in out:
            break
    th.wait(2000)
    dlg.close()
    return out.get("r"), out.get("e", "")


def ensure_voice(parent):
    k = voice_key()
    if local_ai.whisper_ready(k):
        return True
    w = local_ai.whisper_item(k)
    if QMessageBox.question(parent, "Voice", "Voice typing needs a one-time download (%d MB, %s). Download it now?" % (w[4], w[1])) != QMessageBox.StandardButton.Yes:
        return False
    _r, err = run_with_progress(parent, "Downloading the voice model", lambda prog, cancel: local_ai.install_whisper(k, prog, cancel))
    if err:
        QMessageBox.warning(parent, "Voice", err)
        return False
    return True


def ensure_llm(parent, win=None):
    k = llm_key()
    if local_ai.llm_ready(k):
        return True
    if k.startswith("cloud:"):
        import cloud_llm
        QMessageBox.information(parent, "Writing assistant", "%s needs your key first. Open Models > Voice and assistant, paste the key and press Save key." % cloud_llm.label(k))
        return False
    m = local_ai.llm_item(k)
    need_engine = not local_ai.llama_exe()
    gb = (m[4] + (150 if need_engine else 0)) / 1024.0
    if QMessageBox.question(parent, "Writing assistant", "The writing assistant needs a one-time download (about %.1f GB: %s). It runs on this computer. Download it now?" % (gb, m[1].split(" (")[0])) != QMessageBox.StandardButton.Yes:
        return False
    nv = bool(getattr(win or parent.window(), "gpu_gb", 0))

    def work(prog, cancel):
        if not local_ai.llama_exe():
            local_ai.install_llama(nv, lambda f, t: prog(f * 0.1, t), cancel)
        if not local_ai.os.path.exists(local_ai.llm_path(k)):
            local_ai.install_llm_model(k, lambda f, t: prog(0.1 + f * 0.9, t), cancel)
    _r, err = run_with_progress(parent, "Downloading the writing assistant", work)
    if err:
        QMessageBox.warning(parent, "Writing assistant", err)
        return False
    return True


# ---------------------------------------------------------------- microphone
class Recorder(QObject):
    """Microphone through PortAudio (the sounddevice package): 16 kHz mono, ready for Whisper."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.stream = None
        self.chunks = []

    def start(self):
        try:
            import sounddevice as sd
        except Exception:
            raise RuntimeError("The microphone part is missing from this build.")
        self.chunks = []

        def cb(indata, frames, t, status):
            self.chunks.append(indata.copy())
        try:
            self.stream = sd.InputStream(samplerate=16000, channels=1, dtype="float32", callback=cb)
            self.stream.start()
        except Exception as ex:
            self.stream = None
            raise RuntimeError("No microphone could be opened. Check that one is connected and allowed in Windows privacy settings.\n(%s)" % ex)

    def stop(self):
        import numpy as np
        if self.stream is None:
            return None
        self.stream.stop()
        self.stream.close()
        self.stream = None
        return np.concatenate(self.chunks)[:, 0].astype("float32") if self.chunks else None


class VoiceButton(QPushButton):
    """Click, speak, click again: the words arrive as text. With the writing assistant installed, they are turned into a proper prompt."""
    text_ready = Signal(str)

    def __init__(self, kind="image", parent=None, polish=True):
        super().__init__("Mic", parent)
        self.kind, self.polish = kind, polish
        self.rec = Recorder(self)
        self.state = "idle"
        self.t0 = 0
        self.setFixedWidth(48)
        self.setToolTip("Speak instead of typing. Click to start, click again to stop.")
        self.clicked.connect(self.toggle)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self._tick)

    def _win(self):
        return self.window()

    def toggle(self):
        if self.state == "idle":
            if not ensure_voice(self.window()):
                return
            try:
                self.rec.start()
            except Exception as ex:
                QMessageBox.warning(self.window(), "Voice", str(ex))
                return
            self.state, self.t0 = "rec", time.time()
            self.setStyleSheet("background:#c0504d;color:#fff;")
            self.tick.start(300)
            self._tick()
        elif self.state == "rec":
            self.tick.stop()
            audio = self.rec.stop()
            self.setStyleSheet("")
            if audio is None or len(audio) < 8000:
                self.state = "idle"
                self.setText("Mic")
                return
            self.state = "work"
            self.setText("...")
            self.setEnabled(False)
            k, kind, pol = voice_key(), self.kind, self.polish and settings().get("voice_polish", True)
            ll = llm_key()

            def work(prog, cancel):
                text = local_ai.transcribe(k, audio, lambda t: prog(0, t))
                if text and pol and local_ai.llm_ready(ll):
                    try:
                        text = local_ai.write_prompt(ll, text, kind)
                    except Exception:
                        pass
                return text
            th = Job(work, self)
            th.done.connect(self._got)
            th.finished.connect(th.deleteLater)
            self._th = th
            th.start()

    def _tick(self):
        self.setText("%ds" % int(time.time() - self.t0))

    def _got(self, text, err):
        self.state = "idle"
        self.setEnabled(True)
        self.setText("Mic")
        if err:
            QMessageBox.warning(self.window(), "Voice", err)
            return
        if text:
            self.text_ready.emit(text)


# ---------------------------------------------------------------- the Models page block
class AssistantSetup(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        note = QLabel("Speak what you want and let the assistant write the prompt. The voice model and the local assistants run on this computer and are downloaded once, only when you ask. "
                      "A cloud assistant (Claude, ChatGPT or Gemini) gives better wording and reads pictures well, but your words, and pictures when a card sends them, go to that company and it costs a little per use.")
        note.setWordWrap(True)
        v.addWidget(note)
        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Voice (Whisper)"))
        self.w_cb = QComboBox()
        for k, lab, _r, _f, mb in local_ai.WHISPER:
            self.w_cb.addItem("%s  -  %d MB" % (lab, mb), k)
        self.w_cb.setCurrentIndex(max(0, self.w_cb.findData(voice_key())))
        self.w_cb.currentIndexChanged.connect(self._w_changed)
        self.w_btn = QPushButton("")
        self.w_btn.clicked.connect(self._w_install)
        r1.addWidget(self.w_cb, 1)
        r1.addWidget(self.w_btn)
        v.addLayout(r1)
        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Writing assistant"))
        import cloud_llm
        self.l_cb = QComboBox()
        for k, lab, _r, _f, mb, _v in local_ai.LLMS:
            self.l_cb.addItem("%s  -  %.1f GB" % (lab, mb / 1024.0), k)
        for pk, pv in cloud_llm.PROVIDERS.items():
            self.l_cb.addItem("%s  -  cloud (needs a key)" % pv["label"], cloud_llm.PREFIX + pk)
        self.l_cb.setCurrentIndex(max(0, self.l_cb.findData(llm_key())))
        self.l_cb.currentIndexChanged.connect(self._l_changed)
        self.l_btn = QPushButton("")
        self.l_btn.clicked.connect(self._l_install)
        r2.addWidget(self.l_cb, 1)
        r2.addWidget(self.l_btn)
        v.addLayout(r2)
        import cloud_llm
        self.cloud_row = QWidget()                     # only for a cloud assistant: key, model name and a test
        cr = QHBoxLayout(self.cloud_row)
        cr.setContentsMargins(0, 0, 0, 0)
        self.key_ed = QLineEdit()
        self.key_ed.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_ed.setPlaceholderText("Paste your key here")
        self.key_ed.setToolTip("Stored encrypted for this Windows user. It is only sent to the company you chose.")
        self.model_cb = QComboBox()
        self.model_cb.setEditable(True)
        self.model_cb.setMinimumWidth(170)
        self.model_cb.setToolTip("Model name. Pick one or type a newer one from the company's model list.")
        self.effort_cb = QComboBox()
        for lab, val in cloud_llm.EFFORTS:
            self.effort_cb.addItem("Thinking: " + lab, val)
        self.effort_cb.setToolTip("How hard the model thinks before it answers. Low is quicker and costs least; High thinks longer and costs more.")
        save_b = QPushButton("Save key")
        save_b.clicked.connect(self._save_cloud)
        test_b = QPushButton("Test")
        test_b.setToolTip("Sends one tiny request to check the key and the model name")
        test_b.clicked.connect(self._test_cloud)
        self.get_key = QLabel("")
        self.get_key.setOpenExternalLinks(True)
        for w_ in (self.key_ed, self.model_cb, self.effort_cb, save_b, test_b):
            cr.addWidget(w_, 1 if w_ is self.key_ed else 0)
        v.addWidget(self.cloud_row)
        v.addWidget(self.get_key)
        self.polish = QCheckBox("Turn spoken words into a finished prompt")
        self.polish.setChecked(settings().get("voice_polish", True))
        self.polish.toggled.connect(lambda on: (settings().__setitem__("voice_polish", on), save()))
        v.addWidget(self.polish)
        tr = QHBoxLayout()
        self.test = QLineEdit()
        self.test.setPlaceholderText("Try it: type a few words, for example: modern kitchen oak and dusk")
        self.mic = VoiceButton("image", self, polish=False)
        self.mic.text_ready.connect(self.test.setText)
        go = QPushButton("Write prompt")
        go.clicked.connect(self._try)
        tr.addWidget(self.test, 1)
        tr.addWidget(self.mic)
        tr.addWidget(go)
        v.addLayout(tr)
        self.out = QLabel("")
        self.out.setWordWrap(True)
        self.out.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(self.out)
        self.refresh()

    def refresh(self):
        import cloud_llm
        wk, lk = self.w_cb.currentData(), self.l_cb.currentData()
        self.w_btn.setText("Installed" if local_ai.whisper_ready(wk) else "Download")
        self.w_btn.setEnabled(not local_ai.whisper_ready(wk))
        cloud = cloud_llm.is_cloud(lk)
        self.cloud_row.setVisible(cloud)
        self.get_key.setVisible(cloud)
        if cloud:
            pv = cloud_llm.PROVIDERS[cloud_llm.provider_of(lk)]
            self.l_btn.setText("Key saved" if cloud_llm.has_key(lk) else "No key yet")
            self.l_btn.setEnabled(False)
            self.model_cb.blockSignals(True)
            self.model_cb.clear()
            self.model_cb.addItems(list(pv["models"]))
            self.model_cb.setCurrentText(cloud_llm.model_of(cloud_llm.provider_of(lk)))
            self.model_cb.blockSignals(False)
            pk = cloud_llm.provider_of(lk)
            self.effort_cb.setCurrentIndex(max(0, self.effort_cb.findData(cloud_llm.effort_of(pk))))
            comfy = pk == "comfy"
            self.key_ed.setPlaceholderText(("Uses your Comfy key (paste another to replace it)" if comfy else "Key saved (paste a new one to replace it)") if cloud_llm.has_key(lk) else "Paste your key here")
            if comfy:
                self.get_key.setText('Uses the same Comfy key as the cloud picture and video models and costs Comfy credits (shown on the card). Get a key: <a href="%s">%s</a>. Your words, and pictures when a card sends them, go through Comfy to Anthropic, OpenAI or Google.' % (pv["url"], pv["url"].split("/")[2]))
            else:
                self.get_key.setText('Get a key: <a href="%s">%s</a>. Your words, and pictures when a card sends them, are sent to %s.' % (pv["url"], pv["url"].split("/")[2], pv["short"]))
            return
        self.l_btn.setText("Installed" if local_ai.llm_ready(lk) else "Download")
        self.l_btn.setEnabled(not local_ai.llm_ready(lk))

    def _save_cloud(self):
        import cloud_llm
        pk = cloud_llm.provider_of(self.l_cb.currentData())
        if self.key_ed.text().strip():
            cloud_llm.set_api_key(pk, self.key_ed.text())
            self.key_ed.clear()
        cloud_llm.set_model(pk, self.model_cb.currentText())
        cloud_llm.set_effort(pk, self.effort_cb.currentData())
        self.out.setText("Saved.")
        self.refresh()

    def _test_cloud(self):
        import cloud_llm
        self._save_cloud()
        k = self.l_cb.currentData()
        if not cloud_llm.has_key(k):
            self.out.setText("Paste your key first.")
            return
        self.out.setText("Testing...")
        th = Job(lambda prog, cancel: cloud_llm.test(k), self)
        th.done.connect(lambda r, e: self.out.setText(("It works: %s answered." % cloud_llm.PROVIDERS[cloud_llm.provider_of(k)]["short"]) if r else e))
        th.finished.connect(th.deleteLater)
        self._th = th
        th.start()

    def _w_changed(self):
        settings()["voice_tier"] = self.w_cb.currentData()
        save()
        self.refresh()

    def _l_changed(self):
        settings()["llm_key"] = self.l_cb.currentData()
        save()
        self.refresh()

    def _w_install(self):
        ensure_voice(self.window())
        self.refresh()

    def _l_install(self):
        ensure_llm(self.window(), self.win)
        self.refresh()

    def recommend(self, gpu_gb):
        k = local_ai.recommend_llm(gpu_gb)
        if not settings().get("llm_key"):
            self.l_cb.setCurrentIndex(max(0, self.l_cb.findData(k)))

    def _try(self):
        t = self.test.text().strip()
        if not t:
            return
        if not ensure_llm(self.window(), self.win):
            return
        self.out.setText("Writing...")
        th = Job(lambda prog, cancel: local_ai.write_prompt(llm_key(), t, "image", lambda s: prog(0, s)), self)
        th.done.connect(lambda r, e: self.out.setText(r if r else "Error: " + e))
        th.finished.connect(th.deleteLater)
        self._th = th
        th.start()


# ---------------------------------------------------------------- Prompt Agent node
class AgentNode(AssistantNode):
    """Prompt Agent: say what you want in a few words (typed or spoken); Gemma or Qwen on this computer writes the prompt for the image or video generator after it."""
    kind = "agent"
    in_types = ("text",)
    PANEL_H = 132
    TARGETS = (("Image prompt", "image"), ("Video prompt", "video"), ("Edit instruction", "edit"), ("Fix wording only", "fix"))

    def build_panel(self):
        self.prompt.setPlaceholderText("Say what you want, in your own words (English or Afrikaans)...")
        self.model.hide()
        self.target = combo([t[0] for t in self.TARGETS], self.canvas.touch)
        self.mic = VoiceButton("image", None, polish=False)
        self.mic.setParent(self.gw)
        self.mic.text_ready.connect(self._voice)
        self.row.insertWidget(0, self.target, 1)
        self.row.insertWidget(1, self.mic)

    def kind_key(self):
        return self.TARGETS[self.target.currentIndex()][1]

    def _voice(self, text):
        cur = self.prompt.toPlainText().strip()
        self.prompt.setPlainText((cur + " " + text).strip())

    def empty_text(self):
        return "Type or speak what you want, press Write,\nthen connect the result to a generator"

    def run_label(self):
        return "Write"

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), target=self.target.currentIndex())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.target.setCurrentIndex(int(d.get("target", 0)))


def run_agent(c, g):
    texts, lists, _pics = c._gather(g)
    own = g.prompt.toPlainText().strip()
    src = "\n".join(texts + [x for lst in lists for x in lst] + ([own] if own else []))
    if not src:
        g.status.setText("Type or speak what you want first.")
        return False
    if not ensure_llm(c.window(), c.win):
        return False
    k, kind = llm_key(), g.kind_key()
    return local_call(c, g, lambda prog: local_ai.write_prompt(k, src, kind, prog), lambda t: g.add_result(t), "Done. Connect it to a generator (double-click the text to copy it).")


def add_voice_button(g, kind):
    """A Mic button on a generator's prompt row: the spoken words (made into a prompt when the assistant is installed) go into the prompt."""
    b = VoiceButton(kind, g.gw)
    b.setToolTip("Speak what you want. Click to start, click again to stop.")

    def got(t):
        cur = g.prompt.toPlainText().strip()
        g.prompt.setPlainText((cur + "\n" + t).strip() if cur and not settings().get("voice_polish", True) else t if settings().get("voice_polish", True) and local_ai.llm_ready(llm_key()) else (cur + " " + t).strip())
    b.text_ready.connect(got)
    g.row.addWidget(b)
    g.mic_btn = b
    return b


# ---------------------------------------------------------------- register
NodeCanvas.TOOLS.update({"agent": (AgentNode, "Prompt Agent")})
RUNNERS.update({"agent": run_agent})
COSTERS.update({"agent": lambda c, g: "Free (this computer)"})
ENTRY_STYLE.update({"Prompt agent": ("star", "Text")})
EXTRA_ENTRIES.extend([("agent", "Prompt agent", "Gemma / Qwen on this computer writes the prompt from a few words or your voice", ("text",))])

"""Your own models: use the model folders you already have (ComfyUI portable, a shared models folder) without copying anything.
- scan: lists what is in them (image and video model files, loras, vae, text encoders...)
- extra paths: ComfyUI, when this program starts it, is told to look in those folders too
- checkpoints become picture models in the program (a ready-made screenshot-to-picture workflow per file)
- saved ComfyUI workflows found in the ComfyUI folder can be imported when they are in API format"""
import look as _palette
import copy
import glob
import json
import os
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFormLayout, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import video_workflows as VW
import workflow_templates as WT

EXTS = (".safetensors", ".ckpt", ".pt", ".pth", ".gguf", ".bin", ".sft")
FOLDERS = [("checkpoints", "Checkpoint"), ("diffusion_models", "Diffusion model"), ("unet", "Diffusion model"), ("loras", "LoRA"), ("vae", "VAE"),
           ("text_encoders", "Text encoder"), ("clip", "Text encoder"), ("clip_vision", "Vision encoder"), ("controlnet", "ControlNet"),
           ("upscale_models", "Upscaler"), ("frame_interpolation", "Frame interpolation"), ("latent_upscale_models", "Latent upscaler"),
           ("diffusers", "Diffusers"), ("embeddings", "Embedding"), ("model_patches", "Patch")]
YAML_KEYS = {"checkpoints": ["checkpoints"], "diffusion_models": ["diffusion_models", "unet"], "text_encoders": ["text_encoders", "clip"], "clip_vision": ["clip_vision"],
             "controlnet": ["controlnet"], "loras": ["loras"], "vae": ["vae"], "upscale_models": ["upscale_models"], "embeddings": ["embeddings"], "vae_approx": ["vae_approx"],
             "latent_upscale_models": ["latent_upscale_models"], "configs": ["configs"], "audio_encoders": ["audio_encoders"], "model_patches": ["model_patches"],
             "frame_interpolation": ["frame_interpolation"]}
FAMILIES = [("Wan video", r"wan[\d._-]|wan_|wan2", True), ("LTX video", r"ltx", True), ("HunyuanVideo", r"hunyuan.?video|hyvideo|hunyuanvideo", True), ("CogVideoX", r"cogvideo", True),
            ("Mochi video", r"mochi", True), ("MiniMax / Hailuo", r"minimax|hailuo", True), ("AnimateDiff / SVD", r"animatediff|svd|stable.?video|mm_sd", True),
            ("FLUX", r"flux", False), ("Qwen-Image", r"qwen.?image", False), ("HiDream", r"hidream", False), ("Z-Image", r"z.?image", False), ("SD 3.5", r"sd3|sd_3", False),
            ("SDXL", r"sdxl|sd_xl|xl[_-]base|pony|illustrious", False), ("SD 1.5", r"sd.?1[._]?5|v1-5|realistic.?vision|dreamshaper", False), ("Kandinsky", r"kandinsky", False)]


def family(name):
    n = name.lower()
    for label, rx, video in FAMILIES:
        if re.search(rx, n):
            return label, video
    return "", False


def normalize(path):
    """A models folder from whatever the user picked: the models folder itself, a ComfyUI folder, or a folder that holds models."""
    p = os.path.normpath(path or "")
    for cand in (p, os.path.join(p, "models"), os.path.join(p, "ComfyUI", "models")):
        if os.path.isdir(cand) and any(os.path.isdir(os.path.join(cand, f)) for f, _t in FOLDERS[:3]):
            return cand
    return ""


def scan(models_dir):
    out = []
    seen = set()
    for folder, label in FOLDERS:
        base = os.path.join(models_dir, folder)
        if not os.path.isdir(base):
            continue
        for root, _d, files in os.walk(base):
            for f in files:
                if not f.lower().endswith(EXTS):
                    continue
                full = os.path.join(root, f)
                rel = os.path.relpath(full, base).replace("\\", "/")
                if (folder, rel) in seen:
                    continue
                seen.add((folder, rel))
                try:
                    size = os.path.getsize(full)
                except OSError:
                    size = 0
                fam, video = family(rel) if folder in ("checkpoints", "diffusion_models", "unet", "loras", "diffusers") else ("", False)
                out.append(dict(folder=folder, type=label, file=rel, size=size, family=fam, video=video, models_dir=models_dir))
    out.sort(key=lambda r: (r["type"], r["file"].lower()))
    return out


def fmt_size(b):
    return "%.1f GB" % (b / 1073741824.0) if b >= 1073741824 else "%d MB" % (b / 1048576)


def lora_folders():
    """Folders of LoRAs you pointed the program at (for example your old ComfyUI's models\\loras)."""
    import mot_studio_render as M
    return [d for d in M.SETTINGS.get("lora_folders", []) if os.path.isdir(d)]


def yaml_text(dirs):
    lines = ["# Written by MOT Studio Render. It tells ComfyUI where your own models are. Change the folders in the program (Models > My models)."]
    try:
        extra = lora_folders()
    except Exception:
        extra = []
    for i, d in enumerate(extra):
        lines.append("renderstudio_loras_%d:" % i)
        lines.append("    base_path: \"%s\"" % d.replace("\\", "/"))
        lines.append("    loras: |")
        lines.append("        ./")
    for i, d in enumerate(dirs):
        lines.append("renderstudio_%d:" % i)
        lines.append("    base_path: \"%s\"" % d.replace("\\", "/"))
        for key, subs in YAML_KEYS.items():
            have = [s for s in subs if os.path.isdir(os.path.join(d, s))]
            if have:
                lines.append("    %s: |" % key)
                lines += ["        %s/" % s for s in have]
    return "\n".join(lines) + "\n"


def write_paths(path, dirs):
    """Writes the extra paths file for ComfyUI (removes it when there are no folders)."""
    try:
        has_loras = bool(lora_folders())
    except Exception:
        has_loras = False
    if not dirs and not has_loras:
        try:
            os.remove(path)
        except OSError:
            pass
        return ""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(yaml_text(dirs))
    return path


def checkpoint_workflow(ckpt, fam=""):
    """The program's screenshot-to-picture workflow for one checkpoint. FLUX style checkpoints get their own sampler settings."""
    wf = copy.deepcopy(next(iter(WT.BUILTIN.values())))
    wf["1"]["inputs"]["ckpt_name"] = ckpt
    k = wf["6"]["inputs"]
    if fam in ("FLUX", "Z-Image", "Qwen-Image", "HiDream"):
        k.update(steps=20, cfg=1.0, sampler_name="euler", scheduler="simple", denoise=0.7)
    elif fam == "SD 3.5":
        k.update(steps=28, cfg=4.5, sampler_name="dpmpp_2m", scheduler="sgm_uniform", denoise=0.65)
    elif fam == "SD 1.5":
        k.update(steps=28, cfg=7.0, denoise=0.6)
    return wf


def wf_name(ckpt):
    return "My model - " + re.sub(r"[\\/:*?\"<>|]", "_", os.path.splitext(ckpt)[0].replace("/", " - "))


def add_checkpoints(rows, wf_dir):
    """Writes one workflow file per checkpoint. Returns how many were written."""
    os.makedirs(wf_dir, exist_ok=True)
    n = 0
    for r in rows:
        if r["folder"] != "checkpoints" or r["video"]:
            continue
        with open(os.path.join(wf_dir, wf_name(r["file"]) + ".json"), "w", encoding="utf-8") as f:
            json.dump(checkpoint_workflow(r["file"], r["family"]), f, indent=1)
        n += 1
    return n


def find_saved_workflows(comfy_dir):
    """Workflow files saved in ComfyUI, split into API format (can be imported) and the normal editor format (need Save (API format) once)."""
    api, ui = [], []
    roots = [os.path.join(comfy_dir, "user", "default", "workflows"), os.path.join(comfy_dir, "ComfyUI", "user", "default", "workflows")]
    for r in roots:
        for f in glob.glob(os.path.join(r, "**", "*.json"), recursive=True):
            try:
                with open(f, encoding="utf-8") as fh:
                    d = json.load(fh)
            except Exception:
                continue
            if isinstance(d, dict) and any(isinstance(v, dict) and "class_type" in v for v in d.values()):
                api.append(f)
            elif isinstance(d, dict) and "nodes" in d:
                ui.append(f)
    return api, ui


PICK_HINT = {"clip": r"umt5|t5", "vae": r"wan|vae", "clip_vision": r"vision", "high": r"high", "low": r"low", "ckpt": r"ltx", "unet": r"wan"}
SLOT_FOLDERS = {"diffusion_models": ("diffusion_models", "unet"), "text_encoders": ("text_encoders", "clip")}


def lora_files():
    """Every LoRA in your model folders and in the engine's own folder (names as they are inside the loras folder)."""
    import model_kits as K
    import mot_studio_render as M
    seen = []
    for d in [x for x in M.SETTINGS.get("model_folders", []) if os.path.isdir(x)] + [K.models_root()]:
        for r in scan(d):
            if r["folder"] == "loras" and r["file"] not in seen:
                seen.append(r["file"])
    for d in lora_folders():
        for root, _d, files in os.walk(d):
            for f in files:
                if f.lower().endswith((".safetensors", ".pt", ".ckpt", ".bin")):
                    rel = os.path.relpath(os.path.join(root, f), d).replace("\\", "/")
                    if rel not in seen:
                        seen.append(rel)
    return sorted(seen, key=str.lower)


def find_lora_folder(parent):
    """Asks for the folder where your LoRAs are (your ComfyUI folder, its models folder or the loras folder itself) and adds it.
    Returns the folder added, or ''."""
    import mot_studio_render as M
    p = QFileDialog.getExistingDirectory(parent, "Where are your LoRAs? (your ComfyUI folder, its models folder, or the loras folder)", os.path.expanduser("~"))
    if not p:
        return ""
    cands = [os.path.join(p, "models", "loras"), os.path.join(p, "ComfyUI", "models", "loras"), os.path.join(p, "loras"), p]
    d = next((c for c in cands if os.path.isdir(c)), p)
    d = os.path.normpath(d)
    lst = M.SETTINGS.setdefault("lora_folders", [])
    if d not in lst:
        lst.append(d)
    M.save_settings()
    write_paths(M.EXTRA_PATHS_FILE, [x for x in M.SETTINGS.get("model_folders", []) if os.path.isdir(x)])
    M.restart_engine_later()                     # the engine sees the new LoRA folder when it starts again
    return d


def presets_dir():
    import mot_studio_render as M
    d = os.path.join(M.DATA_DIR, "video_presets")
    os.makedirs(d, exist_ok=True)
    return d


class GatedDialog(QDialog):
    """One-time, three-step help for a model whose maker wants the licence accepted: open the licence page, make a free token, paste it. Checks it, saves it encrypted."""

    def __init__(self, parent, gated, url, status):
        super().__init__(parent)
        self.g, self.url = gated, url
        self.setWindowTitle("One-time setup for " + gated["name"])
        self.setMinimumWidth(560)
        self.setStyleSheet(_palette.theme_qss("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QLineEdit{background:#151412;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:6px;} "
                           "QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:6px 12px;}"))
        v = QVBoxLayout(self)
        intro = QLabel("<b>%s</b> is free to download, but its maker asks everyone to accept the licence first. This takes two minutes and you only do it once. "
                       "You need a free Hugging Face account (the page offers to make one)." % gated["name"])
        intro.setWordWrap(True)
        v.addWidget(intro)
        b1 = QPushButton("Step 1:  Open the licence page, sign in, and press the agree button")
        b1.clicked.connect(lambda: self._open("https://huggingface.co/" + gated["repo"]))
        b2 = QPushButton("Step 2:  Open the page that makes your free access token, press Create token, and copy it")
        b2.clicked.connect(lambda: self._open("https://huggingface.co/settings/tokens/new?tokenType=read"))
        v.addWidget(b1)
        v.addWidget(b2)
        v.addWidget(QLabel("Step 3:  Paste the token here (it starts with hf_):"))
        self.ed = QLineEdit()
        self.ed.setEchoMode(QLineEdit.EchoMode.Password)
        self.ed.setPlaceholderText("hf_...")
        v.addWidget(self.ed)
        self.msg = QLabel(self._text(status))
        self.msg.setWordWrap(True)
        self.msg.setStyleSheet(_palette.theme_qss("color:#cdb675;"))
        v.addWidget(self.msg)
        bt = QHBoxLayout()
        bt.addStretch(1)
        c = QPushButton("Cancel")
        c.clicked.connect(self.reject)
        self.ok = QPushButton("Save and check")
        self.ok.setStyleSheet(_palette.theme_qss("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;"))
        self.ok.clicked.connect(self.check)
        bt.addWidget(c)
        bt.addWidget(self.ok)
        v.addLayout(bt)

    def _open(self, link):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(link))

    @staticmethod
    def _text(status):
        return {"no_token": "Do the three steps below, then press Save and check.",
                "bad_token": "That token was not accepted. Copy it again from the token page (the whole text, starting with hf_) and paste it here.",
                "no_licence": "Your token works, but the licence is not accepted yet. Do step 1, press the agree button on that page, then press Save and check again.",
                "offline": "Could not reach Hugging Face. Check your internet connection."}.get(status, "")

    def check(self):
        import local_ai
        import mot_studio_render as M
        import secrets_store
        t = self.ed.text().strip()
        if t:
            local_ai.set_token(t)
        if not local_ai.hf_token():
            self.msg.setText(self._text("no_token"))
            return
        st = local_ai.check_access(self.url)
        if st == "ok":
            if t:
                try:
                    M.SETTINGS["hf_token_enc"] = secrets_store.protect(t)
                    M.save_settings()
                except Exception:
                    pass                    # not saved for next time, but it works for this download
            self.accept()
            return
        self.msg.setText(self._text(st))


class VideoBuilder(QDialog):
    """Your own video model: pick the base model file, the kind is recognised (or chosen by you), the text encoder, VAE, vision encoder and speed LoRAs
    are filled in from your folders (missing ones download by themselves), and you can change every file, add your own LoRAs and set steps, guidance and
    frames per second. Saved under your own name, and you can open it again to change it."""

    BIG = ("diffusion_models", "unet", "checkpoints")

    def __init__(self, parent, rows):
        super().__init__(parent)
        import model_kits as K
        from PySide6.QtWidgets import QDoubleSpinBox, QScrollArea, QSpinBox
        self.K = K
        self.setWindowTitle("My own video model")
        self.resize(760, 720)
        self.rows = rows
        self.setStyleSheet(_palette.theme_qss("QDialog,QScrollArea,QWidget#host{background:#0d0d0c;} QLabel,QCheckBox{color:#eceef0;} "
                           "QComboBox,QLineEdit,QSpinBox,QDoubleSpinBox{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:4px 8px;}"
                           "QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 12px;} QPushButton:hover{border-color:#b39a55;}"))
        outer = QVBoxLayout(self)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        host = QWidget()
        host.setObjectName("host")
        v = QVBoxLayout(host)
        sc.setWidget(host)
        outer.addWidget(sc, 1)

        top = QHBoxLayout()
        top.addWidget(QLabel("Start from"))
        self.preset = QComboBox()
        self.preset.addItem("A new video model")
        for f in sorted(glob.glob(os.path.join(presets_dir(), "*.json"))):
            self.preset.addItem(os.path.splitext(os.path.basename(f))[0])
        top.addWidget(self.preset, 1)
        self.del_btn = QPushButton("Delete")
        self.del_btn.clicked.connect(self.delete_preset)
        top.addWidget(self.del_btn)
        v.addLayout(top)

        f = QFormLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("Your name for it, for example: Wan 14B archviz")
        f.addRow("Name", self.name)
        self.model = QComboBox()
        self.cands = [r for r in rows if r["folder"] in self.BIG and not r["file"].lower().endswith(".gguf")]
        for r in self.cands:
            d = K.detect(r["file"])
            self.model.addItem("%s   -   %s" % (r["file"], d[1] if d else "kind not recognised: choose below"))
        f.addRow("Base model", self.model)
        self.fam = QComboBox()
        for k_, lab in K.LABELS.items():
            self.fam.addItem(lab, k_)
        f.addRow("Kind of model", self.fam)
        mrow = QHBoxLayout()
        self.m_i2v = QCheckBox("Picture to video")
        self.m_t2v = QCheckBox("Text to video")
        mrow.addWidget(self.m_i2v)
        mrow.addWidget(self.m_t2v)
        mrow.addStretch(1)
        f.addRow("Makes", mrow)
        v.addLayout(f)

        v.addWidget(self._head("Files it needs (filled in by itself; change any of them)"))
        self.slot_host = QWidget()
        self.slot_form = QFormLayout(self.slot_host)
        v.addWidget(self.slot_host)
        self.slots = {}

        v.addWidget(self._head("LoRAs to suggest on the Video Generator card (optional; they are not built into the model)"))
        lr = [r["file"] for r in rows if r["folder"] == "loras"]
        self.my_loras = []
        for i in range(3):
            h = QHBoxLayout()
            cb = QComboBox()
            cb.addItem("(none)")
            cb.addItems(sorted(lr, key=str.lower))
            st = QDoubleSpinBox()
            st.setRange(-2.0, 3.0)
            st.setSingleStep(0.05)
            st.setValue(1.0)
            h.addWidget(cb, 1)
            h.addWidget(QLabel("strength"))
            h.addWidget(st)
            v.addLayout(h)
            self.my_loras.append((cb, st))

        v.addWidget(self._head("Settings (0 = the model's normal setting)"))
        g = QFormLayout()
        self.steps = QSpinBox()
        self.steps.setRange(0, 100)
        self.cfg = QDoubleSpinBox()
        self.cfg.setRange(0.0, 20.0)
        self.cfg.setSingleStep(0.5)
        self.fps = QSpinBox()
        self.fps.setRange(0, 60)
        g.addRow("Steps", self.steps)
        g.addRow("Guidance (cfg)", self.cfg)
        g.addRow("Frames per second", self.fps)
        self.speed = QCheckBox("Speed-ups: sparse attention (much faster on long clips). Comfy Kitchen attention and fp16 run for every model anyway.")
        self.speed.setChecked(True)
        g.addRow("", self.speed)
        v.addLayout(g)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color:#9aa0a8;")
        v.addWidget(self.info)
        v.addStretch(1)

        bt = QHBoxLayout()
        bt.addStretch(1)
        c = QPushButton("Cancel")
        c.clicked.connect(self.reject)
        self.ok = QPushButton("Save my video model")
        self.ok.setStyleSheet(_palette.theme_qss("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;"))
        self.ok.clicked.connect(self.accept)
        bt.addWidget(c)
        bt.addWidget(self.ok)
        outer.addLayout(bt)

        self.model.currentIndexChanged.connect(self.model_changed)
        self.fam.currentIndexChanged.connect(lambda _i: self.fill_slots())
        self.preset.currentIndexChanged.connect(self.load_preset)
        if not self.cands:
            self.ok.setEnabled(False)
            self.info.setText("No model files found in your folders. Add your models folder first.")
        self.model_changed()

    def _head(self, t):
        lb = QLabel(t)
        lb.setStyleSheet(_palette.theme_qss("color:#cdb675;font-weight:700;margin-top:10px;"))
        return lb

    def row(self):
        i = self.model.currentIndex()
        return self.cands[i] if 0 <= i < len(self.cands) else None

    def model_changed(self, *_a):
        r = self.row()
        if not r:
            return
        d = self.K.detect(r["file"])
        if d:
            self.fam.blockSignals(True)
            self.fam.setCurrentIndex(self.fam.findData(d[0]))
            self.fam.blockSignals(False)
        self.name.setPlaceholderText("%s - %s" % ((d[1] if d else self.fam.currentText()), os.path.splitext(os.path.basename(r["file"]))[0]))
        self.fill_slots()

    def slot_list(self, key):
        sl = [s for s in VW.FAMILIES[key][1] if s[0] not in ("unet", "high", "ckpt")]
        if key == "wan22_14b":
            sl = [("low", "diffusion_models", "Second model (low noise)")] + [s for s in sl if s[0] != "low"] + \
                 [("lora_high", "loras", "Speed LoRA (high)"), ("lora_low", "loras", "Speed LoRA (low)")]
        return sl

    def fill_slots(self, keep=None):
        r = self.row()
        if not r:
            return
        key = self.fam.currentData()
        p = self.K.plan(r, self.rows, key)
        _k, _l, modes, picks, _lines = p
        if keep is None:
            self.m_i2v.setChecked(True in modes)
            self.m_t2v.setChecked(False in modes)
        while self.slot_form.rowCount():
            self.slot_form.removeRow(0)
        self.slots = {}
        mine = {x["file"] for x in self.rows}
        for slot, folder, label in self.slot_list(key):
            fs = SLOT_FOLDERS.get(folder, (folder,)) if folder != "diffusion_models" else ("diffusion_models", "unet")
            items = sorted({x["file"] for x in self.rows if x["folder"] in fs}, key=str.lower)
            cb = QComboBox()
            cb.setEditable(True)
            if slot.startswith("lora"):
                cb.addItem("(none - no speed LoRA)")
            cb.addItems(items)
            want = (keep or {}).get(slot, picks.get(slot, ""))
            if want and cb.findText(want) < 0:
                cb.addItem(want)
            if want:
                cb.setCurrentText(want)
            st = QLabel("")
            st.setMinimumWidth(130)
            h = QHBoxLayout()
            h.addWidget(cb, 1)
            h.addWidget(st)
            cb.currentTextChanged.connect(lambda t, st=st: st.setText("in your folder" if t in mine else ("" if t.startswith("(none") else "downloads by itself")))
            st.setText("in your folder" if cb.currentText() in mine else ("" if cb.currentText().startswith("(none") else "downloads by itself"))
            self.slot_form.addRow(label, h)
            self.slots[slot] = cb
        self.info.setText("Files marked \"downloads by itself\" are fetched when you save (only the standard ones; a file name you typed yourself must be in your folders).")

    def picks(self):
        r = self.row()
        key = self.fam.currentData()
        p = {s: ("" if cb.currentText().startswith("(none") else cb.currentText().strip()) for s, cb in self.slots.items()}
        p["high" if key == "wan22_14b" else "ckpt" if key == "ltxv" else "unet"] = r["file"]
        return p

    def modes(self):
        return tuple(m for m, cb in ((True, self.m_i2v), (False, self.m_t2v)) if cb.isChecked())

    def loras(self):
        return [(cb.currentText(), st.value()) for cb, st in self.my_loras if not cb.currentText().startswith("(none")]

    def state(self):
        return dict(name=self.final_name(), model=self.row()["file"], family=self.fam.currentData(), picks=self.picks(), modes=list(self.modes()),
                    loras=self.loras(), steps=self.steps.value(), cfg=self.cfg.value(), fps=self.fps.value(), speed=self.speed.isChecked())

    def final_name(self):
        return re.sub(r"[\\/:*?\"<>|]", "_", (self.name.text().strip() or self.name.placeholderText())).strip()

    def load_preset(self, i):
        if i <= 0:
            return
        try:
            with open(os.path.join(presets_dir(), self.preset.currentText() + ".json"), encoding="utf-8") as fh:
                s = json.load(fh)
        except Exception:
            return
        j = next((k for k, r in enumerate(self.cands) if r["file"] == s.get("model")), -1)
        if j < 0:
            self.info.setText("The base model of this one (%s) is not in your folders any more." % s.get("model"))
            return
        self.model.blockSignals(True)
        self.model.setCurrentIndex(j)
        self.model.blockSignals(False)
        self.fam.blockSignals(True)
        self.fam.setCurrentIndex(self.fam.findData(s.get("family")))
        self.fam.blockSignals(False)
        self.fill_slots(keep=s.get("picks") or {})
        self.m_i2v.setChecked(True in s.get("modes", []))
        self.m_t2v.setChecked(False in s.get("modes", []))
        self.name.setText(s.get("name", ""))
        for (cb, st), (n, v) in zip(self.my_loras, (s.get("loras") or []) + [("(none)", 1.0)] * 3):
            k = cb.findText(n)
            cb.setCurrentIndex(k if k >= 0 else 0)
            st.setValue(float(v))
        self.steps.setValue(int(s.get("steps") or 0))
        self.cfg.setValue(float(s.get("cfg") or 0))
        self.fps.setValue(int(s.get("fps") or 0))
        self.speed.setChecked(bool(s.get("speed", True)))

    def delete_preset(self):
        i = self.preset.currentIndex()
        if i <= 0:
            return
        nm = self.preset.currentText()
        if QMessageBox.question(self, "Delete", "Delete your video model \"%s\"?" % nm) != QMessageBox.StandardButton.Yes:
            return
        import mot_studio_render as M
        for p in [os.path.join(presets_dir(), nm + ".json")] + [os.path.join(M.USER_WF_DIR, VW.file_name(nm, m)) for m in (True, False)]:
            try:
                os.remove(p)
            except OSError:
                pass
        self.preset.removeItem(i)
        self.preset.setCurrentIndex(0)
        self.parent().win.refresh_workflows()


class MyModelsWidget(QWidget):
    """The 'My models' block of the Models page."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.rows = []
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        note = QLabel("Point the program at the folders where your models already are (your ComfyUI portable folder, or a shared models folder). Nothing is copied: ComfyUI is told to read them where they are.")
        note.setWordWrap(True)
        v.addWidget(note)
        self.folders = QListWidget()
        self.folders.setMaximumHeight(90)
        v.addWidget(self.folders)
        br = QHBoxLayout()
        for txt, fn in (("Add models folder...", self.add_folder), ("Remove selected", self.remove_folder), ("Rescan", self.rescan)):
            b = QPushButton(txt)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, f=fn: f())
            br.addWidget(b)
        br.addStretch(1)
        v.addLayout(br)
        fr = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.addItems(["All", "Video models", "Picture models", "Checkpoints", "LoRAs", "Other"])
        self.kind.currentIndexChanged.connect(self.fill)
        self.find = QLineEdit()
        self.find.setPlaceholderText("Search my models")
        self.find.textChanged.connect(self.fill)
        fr.addWidget(self.kind)
        fr.addWidget(self.find, 1)
        v.addLayout(fr)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Type", "File", "Size", "Looks like"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for c in (0, 2, 3):
            self.table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setMinimumHeight(220)
        v.addWidget(self.table)
        self.msg = QLabel("")
        self.msg.setWordWrap(True)
        v.addWidget(self.msg)
        ar = QHBoxLayout()
        for txt, fn in (("Get a video model (one click)", self.get_kit), ("Add my checkpoints as picture models", self.add_ckpts), ("My own video model...", self.build_video), ("Import my saved ComfyUI workflows", self.import_saved)):
            b = QPushButton(txt)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, f=fn: f())
            ar.addWidget(b)
        ar.addStretch(1)
        v.addLayout(ar)
        tip = QLabel("Video models: \"Add my video model\" - pick your Wan 2.1, Wan 2.2 or LTX file and the text encoder, VAE and speed files are found or downloaded by themselves. Other video models (HunyuanVideo, Mochi...) work too: "
                     "save their workflow in ComfyUI with Save (API format) and import it. Video workflows show up in the Video Generator, under the cloud models.")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#9aa0a8;")
        v.addWidget(tip)
        self.reload()

    # ---- folders
    def dirs(self):
        return [d for d in self.win_settings().get("model_folders", []) if os.path.isdir(d)]

    def win_settings(self):
        import mot_studio_render as M
        return M.SETTINGS

    def reload(self):
        self.folders.clear()
        for d in self.win_settings().get("model_folders", []):
            self.folders.addItem(d)
        self.rescan()

    def add_folder(self):
        p = QFileDialog.getExistingDirectory(self, "Your models folder (or your ComfyUI folder)", os.path.expanduser("~"))
        if not p:
            return
        md = normalize(p)
        if not md:
            QMessageBox.information(self, "My models", "No models folder found there. Pick the folder that contains checkpoints, loras, vae... (usually called models), or the ComfyUI folder that holds it.")
            return
        s = self.win_settings()
        lst = s.setdefault("model_folders", [])
        if md not in lst:
            lst.append(md)
        self.save()
        self.reload()

    def remove_folder(self):
        it = self.folders.currentItem()
        if not it:
            return
        s = self.win_settings()
        s["model_folders"] = [d for d in s.get("model_folders", []) if d != it.text()]
        self.save()
        self.reload()

    def save(self):
        import mot_studio_render as M
        M.save_settings()
        write_paths(M.EXTRA_PATHS_FILE, self.dirs())

    def rescan(self):
        self.rows = []
        for d in self.dirs():
            self.rows += scan(d)
        self.fill()
        n_video = sum(1 for r in self.rows if r["video"] and r["folder"] in ("diffusion_models", "unet", "checkpoints"))
        self.msg.setText("%d model files found (%d look like video models). ComfyUI sees these folders the next time the program starts it." % (len(self.rows), n_video) if self.rows
                         else "No model folders added yet.")

    def fill(self):
        k = self.kind.currentIndex()
        q = self.find.text().strip().lower()
        rows = []
        for r in self.rows:
            if q and q not in r["file"].lower() and q not in r["family"].lower():
                continue
            big = r["folder"] in ("diffusion_models", "unet", "checkpoints")
            if k == 1 and not (r["video"] and big):
                continue
            if k == 2 and not (big and not r["video"]):
                continue
            if k == 3 and r["folder"] != "checkpoints":
                continue
            if k == 4 and r["folder"] != "loras":
                continue
            if k == 5 and big:
                continue
            rows.append(r)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for c, val in enumerate((r["type"], r["file"], fmt_size(r["size"]), r["family"] or "")):
                self.table.setItem(i, c, QTableWidgetItem(val))

    def add_ckpts(self):
        import mot_studio_render as M
        n = add_checkpoints(self.rows, M.USER_WF_DIR)
        if not n:
            QMessageBox.information(self, "My models", "No picture checkpoints found in your folders.")
            return
        self.win.refresh_workflows()
        QMessageBox.information(self, "My models", "%d picture model(s) added. They appear as \"My model - ...\" in the model lists (Render page and Workspace). "
                                "They run through ComfyUI on your graphics card, so ComfyUI must be started by this program once so that it sees your folders." % n)

    def import_saved(self):
        import mot_studio_render as M
        d = (self.win_settings().get("comfy_dir") or "").strip()
        if not d:
            QMessageBox.information(self, "My models", "Set the ComfyUI folder first (Cloud account page, Local models).")
            return
        api, ui = find_saved_workflows(d)
        os.makedirs(M.USER_WF_DIR, exist_ok=True)
        for f in api:
            with open(f, encoding="utf-8") as fh:
                data = json.load(fh)
            with open(os.path.join(M.USER_WF_DIR, os.path.basename(f)), "w", encoding="utf-8") as out:
                json.dump(data, out, indent=1)
        if api:
            self.win.refresh_workflows()
        txt = "%d workflow(s) imported." % len(api) if api else "No API-format workflows found."
        if ui:
            txt += "\n\n%d saved workflow(s) are in the normal editor format, which cannot be run from outside ComfyUI. Open each in ComfyUI and use Save (API format), then import it with Import ComfyUI workflow." % len(ui)
        QMessageBox.information(self, "My models", txt)

    def get_kit(self):
        """Pick a model to download. The program gets the right text encoder, VAE and speed files with it, and lists the LoRAs worth having for it."""
        import ai_ui
        import engine
        import model_kits as K
        import mot_studio_render as M
        from PySide6.QtWidgets import QListWidgetItem
        have = {os.path.basename(r["file"]).lower() for r in self.rows}
        d = QDialog(self)
        d.setWindowTitle("Get a model")
        d.resize(860, 600)
        d.setStyleSheet(_palette.theme_qss("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QListWidget{background:#151412;color:#eceef0;border:1px solid #3a352b;border-radius:8px;} QListWidget::item{padding:7px;} "
                        "QListWidget::item:selected{background:#3a3320;} QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 12px;}"
                        "QListWidget::indicator{width:15px;height:15px;border:1px solid #8a7a4a;border-radius:4px;background:#0d0d0c;} QListWidget::indicator:checked{background:#b39a55;border-color:#b39a55;}"))
        v = QVBoxLayout(d)
        v.addWidget(QLabel("1. Pick a model. Everything it needs comes with it (text encoder, VAEs, speed LoRA, upscaler) and is set up by itself. Nothing to search for.\n"
                           "A green \u2713 means it fits your graphics card, ! is tight, a red \u2717 does not fit."))
        lw = QListWidget()
        for kit in K.KITS:
            got = all(os.path.basename(f[1]).lower() in have for f in kit["files"])
            st, why = K.fit(kit)
            lw.addItem("%s%s   (%.0f GB%s)" % ({"ok": "\u2713  ", "tight": "!  ", "no": "\u2717  "}.get(st, ""), kit["name"], K.total_gb(kit), ", already downloaded" if got else ""))
            it = lw.item(lw.count() - 1)
            if st:
                it.setForeground(QColor({"ok": "#5fcf80", "tight": "#e0b040", "no": "#e06060"}[st]))
                it.setToolTip(why)
        lw.setMaximumHeight(270)
        lw.currentRowChanged.connect(lambda r: lw.scrollToItem(lw.item(r)) if r >= 0 else None)
        v.addWidget(lw)
        info = QLabel("")
        info.setWordWrap(True)
        info.setStyleSheet("color:#9aa0a8;")
        v.addWidget(info)
        v.addWidget(QLabel("2. LoRAs that go well with it. The best ones are ticked already and come along by themselves; tick more if you like:"))
        rl = QListWidget()
        v.addWidget(rl, 1)
        tot = QLabel("")
        tot.setStyleSheet(_palette.theme_qss("color:#cdb675;"))
        v.addWidget(tot)
        sv = QHBoxLayout()
        save_lbl = QLabel("")
        save_lbl.setStyleSheet("color:#9aa0a8;")
        save_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        def show_dest():
            save_lbl.setText("Saving to:  " + K.models_root())

        def pick_dest():
            from PySide6.QtWidgets import QFileDialog
            p = QFileDialog.getExistingDirectory(d, "Where should the models be saved? (pick a drive with plenty of space)", K.models_root())
            if p:
                M.SETTINGS["download_dir"] = os.path.normpath(p)
                M.save_settings()
                show_dest()
        chg = QPushButton("Change...")
        chg.clicked.connect(pick_dest)
        sv.addWidget(save_lbl, 1)
        sv.addWidget(chg)
        v.addLayout(sv)
        show_dest()

        def files_of(row):
            return [] if row < 0 else K.recommended(K.KITS[row]["fam"])

        def update_total():
            row = lw.currentRow()
            if row < 0:
                return
            kit = K.KITS[row]
            gb = sum(f[3] for f in kit["files"] if os.path.basename(f[1]).lower() not in have)
            for i in range(rl.count()):
                it = rl.item(i)
                if it.checkState() == Qt.CheckState.Checked:
                    gb += sum(g for _r, p, g in it.data(Qt.ItemDataRole.UserRole) if os.path.basename(p).lower() not in have)
            tot.setText("To download: %.1f GB" % gb if gb else "Everything is already here.")

        def show(row):
            if row < 0:
                return
            kit = K.KITS[row]
            info.setText(kit["info"] + ("\n\n" + K.fit(kit)[1] if K.fit(kit)[1] else ""))
            rl.clear()
            in_kit = {os.path.basename(f[1]).lower() for f in kit["files"]}
            for files, desc, auto in sorted(files_of(row), key=lambda e: not e[2]):
                if all(os.path.basename(p).lower() in in_kit for _r, p, _g in files):
                    continue                                    # already part of the model's own download
                if "singularity" in kit["key"] + kit["name"].lower() and "singularity" in desc.lower():
                    continue                                    # the Singularity look as a LoRA, for a model that already is Singularity
                got = all(os.path.basename(p).lower() in have for _r, p, _g in files)
                it = QListWidgetItem("%s%s   (%.2f GB%s)" % ("Included: " if auto else "", desc, sum(g for _r, _p, g in files), ", already here" if got else ""))
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(Qt.CheckState.Checked if (got or auto) else Qt.CheckState.Unchecked)
                it.setData(Qt.ItemDataRole.UserRole, files)
                it.setToolTip("\n".join(os.path.basename(p) for _r, p, _g in files))
                rl.addItem(it)
            if not rl.count():
                rl.addItem("No extra LoRAs recommended for this model yet.")
            update_total()
        lw.currentRowChanged.connect(show)
        rl.itemChanged.connect(lambda _it: update_total())
        lw.setCurrentRow(0)
        bt = QHBoxLayout()
        bt.addStretch(1)
        c = QPushButton("Cancel")
        c.clicked.connect(d.reject)
        ok = QPushButton("Download and set up")
        ok.setStyleSheet(_palette.theme_qss("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;"))
        ok.clicked.connect(d.accept)
        bt.addWidget(c)
        bt.addWidget(ok)
        v.addLayout(bt)
        if not d.exec():
            return
        kit = K.KITS[lw.currentRow()]
        extra = []
        for i in range(rl.count()):
            it = rl.item(i)
            if it.flags() & Qt.ItemFlag.ItemIsUserCheckable and it.checkState() == Qt.CheckState.Checked:
                extra += list(it.data(Qt.ItemDataRole.UserRole))
        if not engine.installed() and not (M.SETTINGS.get("comfy_dir") or "").strip():          # no engine yet and no ComfyUI folder of your own: install the built-in engine first
            if not self.win.install_engine():
                return
        try:                                  # look on every drive first: a text encoder or VAE you already have is used, not downloaded again
            import account
            from PySide6.QtWidgets import QApplication
            self.win.statusBar().showMessage("Looking on your drives for files this model needs...")
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                hit, _roots = account._wait(self, K.find_existing, [(os.path.basename(f[1]), f[2], f[3]) for f in kit["files"]] + [(os.path.basename(p), "loras", g) for _r, p, g in extra], K.model_roots())
            finally:
                QApplication.restoreOverrideCursor()
                self.win.statusBar().clearMessage()
            if hit and K.adopt(hit):
                self.reload()
                QMessageBox.information(self, "Get a model", "Found on your computer, so not downloaded again:\n\n" + "\n".join(
                    "%s\n   in %s" % (n, r) for n, r in hit.items()))
        except Exception:
            pass                              # the search is a bonus: if it fails, the normal download carries on
        dest = K.models_root()
        s = self.win_settings()
        lst = s.setdefault("model_folders", [])
        if dest not in lst:
            lst.append(dest)
            self.save()
            self.reload()
        roots = [x for x in lst if x != dest and os.path.isdir(x)]
        import download_manager

        def done(ok, msg, kit=kit, extra=extra):
            self.rescan()
            if not ok:
                return
            K.finish(kit)
            M.restart_engine_later()             # the engine reads the models folders when it starts: it starts again on the next video
            self.win.refresh_workflows()
            box = QMessageBox(QMessageBox.Icon.Information, "Get a video model", "%s is ready. In a generator card pick \"%s\" from the model list.%s" % (
                kit["label"], K.wf_name(kit, kit["modes"][0])[:-5], "\n\nThe LoRAs you ticked are in the card's LoRA list." if extra else ""), parent=self.win)
            box.setModal(False)
            box.show()
            self._ready_box = box
        items = K.downloads(kit, roots, dest, extra)
        if kit.get("gated") and not self._gated_ok(kit, items):
            return
        download_manager.start(self, "Getting " + kit["label"], items, dest, done)

    def _gated_ok(self, kit, items):
        """Gated models (the maker wants the licence accepted): checks access and, when needed, walks the user through the one-time sign-in. True when the download can start."""
        import local_ai
        import mot_studio_render as M
        g = kit["gated"]
        todo = [d for d in items if not d["have"] and d["source"] == g["repo"]]
        if not todo:
            return True
        status = local_ai.check_access(todo[0]["url"])
        if status == "ok":
            return True
        if status == "offline":
            QMessageBox.warning(self, "Get a model", "Could not reach Hugging Face. Check your internet connection and try again.")
            return False
        d = GatedDialog(self, g, todo[0]["url"], status)
        return bool(d.exec())

    def build_video(self):
        import ai_ui
        import model_kits as K
        import mot_studio_render as M
        if not self.rows:
            QMessageBox.information(self, "My models", "Add your models folder first.")
            return
        d = VideoBuilder(self, self.rows)
        if not d.exec():
            return
        s = d.state()
        if not s["modes"]:
            QMessageBox.information(self, "My models", "Tick picture to video, text to video, or both.")
            return
        os.makedirs(M.USER_WF_DIR, exist_ok=True)
        wfs = []
        for i2v in s["modes"]:
            wf = VW.customize(VW.build(s["family"], s["picks"], i2v), s["steps"], s["cfg"], s["fps"], [])
            wf = VW.without_loras(wf, [s["picks"].get("lora", ""), s["picks"].get("lora_high", "")] + [nm for nm, _w in s["loras"]])
            if not s.get("speed", True):
                next(n for n in wf.values() if isinstance(n, dict)).setdefault("_meta", {})["rs_nospeed"] = True
            with open(os.path.join(M.USER_WF_DIR, VW.file_name(s["name"], i2v)), "w", encoding="utf-8") as f:
                json.dump(wf, f, indent=1)
            wfs.append(wf)
        with open(os.path.join(presets_dir(), s["name"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(s, f, indent=1)
        _r, err = ai_ui.run_with_progress(self, "Getting the missing files", lambda pr, c: [K.ensure_files(w, lambda t: pr(0.5, t), c) for w in wfs])
        if err:
            QMessageBox.warning(self, "My models", err + "\n\nYour video model is saved anyway: missing files are fetched when you first generate.")
        self.rescan()
        self.win.refresh_workflows()
        QMessageBox.information(self, "My models", "Saved \"%s\". It is in the Video Generator's model list. Open \"My own video model\" again to change it." % s["name"])

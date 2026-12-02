"""Your own models: use the model folders you already have (ComfyUI portable, a shared models folder) without copying anything.
- scan: lists what is in them (image and video model files, loras, vae, text encoders...)
- extra paths: ComfyUI, when this program starts it, is told to look in those folders too
- checkpoints become picture models in the program (a ready-made screenshot-to-picture workflow per file)
- saved ComfyUI workflows found in the ComfyUI folder can be imported when they are in API format"""
import copy
import glob
import json
import os
import re

from PySide6.QtCore import Qt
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


def yaml_text(dirs):
    lines = ["# Written by MOT Studio Render. It tells ComfyUI where your own models are. Change the folders in the program (Models > My models)."]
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
    if not dirs:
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


class VideoBuilder(QDialog):
    """Pick one video model file. The program works out the text encoder, VAE, vision encoder and speed LoRAs, takes them from your folders when you
    have them, and downloads the rest."""

    def __init__(self, parent, rows):
        super().__init__(parent)
        import model_kits as K
        self.K = K
        self.setWindowTitle("Add a video model from my files")
        self.resize(680, 440)
        self.rows = rows
        self.setStyleSheet("QDialog{background:#0d0d0c;} QLabel,QCheckBox{color:#eceef0;} QComboBox{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 8px;}"
                           "QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 12px;} QPushButton:hover{border-color:#b39a55;}")
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Pick your video model. Everything else it needs is found or fetched by itself."))
        self.model = QComboBox()
        self.cands = []
        for r in rows:
            if r["folder"] in ("diffusion_models", "unet", "checkpoints") and K.detect(r["file"]):
                if K.detect(r["file"])[0] == "wan22_14b" and re.search("low", r["file"], re.I):
                    continue                                         # the 14B pair is listed once (by its high-noise half)
                self.cands.append(r)
                self.model.addItem("%s   -   %s" % (r["file"], K.detect(r["file"])[1]))
        v.addWidget(self.model)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.RichText)
        self.info.setStyleSheet("color:#c7cbd1;")
        v.addWidget(self.info)
        v.addStretch(1)
        bt = QHBoxLayout()
        bt.addStretch(1)
        c = QPushButton("Cancel")
        c.clicked.connect(self.reject)
        self.ok = QPushButton("Add to the Video Generator")
        self.ok.setStyleSheet("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;")
        self.ok.clicked.connect(self.accept)
        bt.addWidget(c)
        bt.addWidget(self.ok)
        v.addLayout(bt)
        self.model.currentIndexChanged.connect(self.show_plan)
        self.show_plan()

    def plan(self):
        i = self.model.currentIndex()
        return self.K.plan(self.cands[i], self.rows) if 0 <= i < len(self.cands) else None

    def show_plan(self):
        p = self.plan()
        if not p:
            self.ok.setEnabled(False)
            self.info.setText("No Wan or LTX video model files found in your folders. Other kinds (HunyuanVideo, Mochi...): save their workflow in ComfyUI "
                              "with Save (API format) and use Import my saved ComfyUI workflows.")
            return
        self.ok.setEnabled(True)
        key, label, modes, picks, lines = p
        rows = "".join("<tr><td style='padding-right:14px;color:#9aa0a8'>%s</td><td>%s</td><td style='padding-left:14px;color:%s'>%s</td></tr>" %
                       (w, f, "#cdb675" if have else "#d4a373", "in your folder" if have else "downloads by itself")
                       for w, f, have in lines)
        what = " and ".join({True: "picture to video", False: "text to video"}[m] for m in modes)
        self.info.setText("<p><b>%s</b> - makes %s.</p><table>%s</table>" % (label, what, rows))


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
        for txt, fn in (("Get a video model (one click)", self.get_kit), ("Add my checkpoints as picture models", self.add_ckpts), ("Add my video model...", self.build_video), ("Import my saved ComfyUI workflows", self.import_saved)):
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
        """Pick a model by name; the program downloads it with everything it needs and sets it up."""
        import model_kits as K
        import ai_ui
        import mot_studio_render as M
        d = QDialog(self)
        d.setWindowTitle("Get a video model")
        d.resize(620, 360)
        d.setStyleSheet("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QListWidget{background:#151412;color:#eceef0;border:1px solid #3a352b;border-radius:8px;} QListWidget::item{padding:8px;} "
                        "QListWidget::item:selected{background:#3a3320;} QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 12px;}")
        v = QVBoxLayout(d)
        v.addWidget(QLabel("Pick one. The program downloads it with its text encoder, VAE and speed files and sets everything up. Nothing else to do."))
        lw = QListWidget()
        for k in K.KITS:
            lw.addItem("%s   (%.0f GB download)" % (k["name"], K.total_gb(k)))
        lw.setCurrentRow(0)
        v.addWidget(lw, 1)
        info = QLabel("")
        info.setWordWrap(True)
        info.setStyleSheet("color:#9aa0a8;")
        v.addWidget(info)
        lw.currentRowChanged.connect(lambda i: info.setText(K.KITS[i]["info"] if i >= 0 else ""))
        info.setText(K.KITS[0]["info"])
        bt = QHBoxLayout()
        bt.addStretch(1)
        c = QPushButton("Cancel")
        c.clicked.connect(d.reject)
        ok = QPushButton("Download and set up")
        ok.setStyleSheet("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;")
        ok.clicked.connect(d.accept)
        bt.addWidget(c)
        bt.addWidget(ok)
        v.addLayout(bt)
        if not d.exec():
            return
        kit = K.KITS[lw.currentRow()]
        import engine
        if not engine.installed() and not (M.SETTINGS.get("comfy_dir") or "").strip():          # no engine yet and no ComfyUI folder of your own: install the built-in engine first
            if not self.win.install_engine():
                return
        dest = K.models_root()
        s = self.win_settings()
        lst = s.setdefault("model_folders", [])
        if dest not in lst:
            lst.append(dest)
            self.save()
            self.reload()
        roots = [x for x in lst if x != dest and os.path.isdir(x)]
        res, err = ai_ui.run_with_progress(self, "Getting " + kit["label"], lambda p, c: K.install(kit, roots, dest, p, c))
        self.rescan()
        if err:
            QMessageBox.warning(self, "Get a video model", err + "\n\nPress the button again to carry on where it stopped.")
            return
        self.win.refresh_workflows()
        QMessageBox.information(self, "Get a video model", "%s is ready. Open the Workspace, add a Video Generator and pick \"%s\" from the model list." % (kit["label"], VW.file_name(kit["label"], kit["modes"][0])[:-5]))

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
        p = d.plan()
        if not p:
            return
        key, label, modes, picks, lines = p
        name = label + " - " + os.path.splitext(os.path.basename(picks.get("unet") or picks.get("high") or picks.get("ckpt")))[0]
        os.makedirs(M.USER_WF_DIR, exist_ok=True)
        wfs = []
        for i2v in modes:
            wf = VW.build(key, picks, i2v)
            with open(os.path.join(M.USER_WF_DIR, VW.file_name(name, i2v)), "w", encoding="utf-8") as f:
                json.dump(wf, f, indent=1)
            wfs.append(wf)
        if any(not have for _w, _f, have in lines):
            res, err = ai_ui.run_with_progress(self, "Getting the missing files", lambda pr, c: [K.ensure_files(w, lambda t: pr(0.5, t), c) for w in wfs])
            if err:
                QMessageBox.warning(self, "My models", err + "\n\nThe model is added anyway: the missing files are fetched when you first generate.")
        self.rescan()
        self.win.refresh_workflows()
        QMessageBox.information(self, "My models", "Added. Open the Workspace, add a Video Generator and pick \"%s\" from the model list." % VW.file_name(name, modes[0])[:-5])

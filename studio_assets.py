"""Studio asset generators. One explicit submission per click."""
import base64
import uuid
from pathlib import Path
from PySide6 import QtWidgets as W
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
import cloud_client as cloud


AUDIO = {
    "Seed Audio 1.5": "byteplus/seed-audio-1-5-261128",
    "Seed Audio 1.0": "byteplus/seed-audio-1.0",
    "Seed Audio 1.0 multilingual": "byteplus/seed-audio-1.0-multilingual",
    "ElevenLabs · Sound effects V3": "elevenlabs/eleven_sfx_v3",
    "ElevenLabs · Voice V3": "elevenlabs/eleven_v3",
    "Lyria 3.5 · Music": "gemini-interactions/lyria-3.5",
}
AUDIO_VISION = {
    "byteplus/seed-audio-1-5-261128": "seed",
    "gemini-interactions/lyria-3.5": "lyria",
}


def audio_reference(mid, path):
    from PySide6.QtGui import QImageReader
    provider = AUDIO_VISION[mid]
    reader = QImageReader(str(path))
    fmt = bytes(reader.format()).decode("ascii").lower()
    if fmt not in ("jpeg", "png", "webp"):
        raise ValueError("Choose a PNG, JPEG or WebP image.")
    size = reader.size()
    w, h = size.width(), size.height()
    if provider == "seed" and not (300 <= min(w,h) and max(w,h) <= 6000 and .4 <= w/h <= 2.5):
        raise ValueError("Seed Audio needs 300–6000 pixels per side and a width/height ratio of 0.4–2.5.")
    if provider == "seed" and Path(path).stat().st_size >= 10_000_000:
        raise ValueError("Choose a reference image under 10 MB.")
    if reader.read().isNull():
        raise ValueError("Could not decode the reference image.")
    data = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    mime = "image/" + fmt
    if provider == "seed":
        return dict(type="image_url", role="reference_image",
                    image_url=dict(url=f"data:{mime};base64,{data}"))
    return dict(type="image", mime_type=mime, data=data)


MODELS = {
    "Local · TRELLIS.2 / saved workflow": "",
    "Seed3D 3.0 · Image": "byteplus/seed3d-3.0",
    "Meshy 7.5 · Image": "meshy/meshy-7.5-image-to-3d",
    "Meshy 7.5 · Text": "meshy/meshy-7.5",
    "Tripo H3.5 · Image": "tripo/v3.5-20261108-image-to-model",
    "Tripo H3.5 · Text": "tripo/v3.5-20261108-text-to-model",
    "Hunyuan 3D 3.6 · Image": "tencent/hy-3d-3.6",
    "Hunyuan 3D 3.6 · Text": "tencent/hy-3d-3.6",
    "Hi3D 3.0 · Image": "hi3d/hi3dv3.0",
}


LANGUAGES = "zh en ja ko de fr pt-BR th id vi ms fil it ru nl pl tr sv es-ES es-MX ar pt-PT fi da no cs hu el ro hi".split()


def video_request(mid, path, text, target):
    if AUDIO_VISION.get(mid) != "seed":
        raise ValueError("This model has no video input.")
    clip = Path(path)
    mime = {".mp4": "video/mp4", ".mov": "video/quicktime"}.get(clip.suffix.lower())
    if not mime or not clip.is_file() or not 0 < clip.stat().st_size <= 47_000_000:
        raise ValueError("Choose an MP4 or MOV up to 47 MB for inline upload.")
    if target and target not in LANGUAGES:
        raise ValueError("Choose a supported translation language.")
    if not target and not text.strip():
        raise ValueError("Enter the dubbing script.")
    encoded = base64.b64encode(clip.read_bytes()).decode("ascii")
    part = dict(type="video_url", role="dubbing_video" if target else "reference_video",
                video_url=dict(url=f"data:{mime};base64,{encoded}"))
    if target:
        return dict(content=[part], dubbing_config=dict(target_language=target))
    return dict(content=[dict(type="text", text=text), part])


def save_dub(result, folder):
    def links(node):
        if isinstance(node, dict):
            if isinstance(node.get("video_url"), str):
                yield node["video_url"]
            for k, v in node.items():
                if k not in ("input", "request"):
                    yield from links(v)
        elif isinstance(node, list):
            for v in node:
                yield from links(v)
    for url in links(result):
        if url.startswith("https://"):
            data = cloud._download(url)
            if data[4:8] == b"ftyp":
                suffix = ".mov" if data[8:12] == b"qt  " else ".mp4"
                out = Path(folder)/("MOT Dub "+uuid.uuid4().hex[:10]+suffix)
                out.write_bytes(data)
                return str(out)
    raise ValueError("No dubbed video found. Check cloud history before retrying.")


def body(mid, text, image, seconds):
    if mid in AUDIO.values() and image:
        if mid not in AUDIO_VISION or not text.strip():
            raise ValueError("Choose a vision-capable audio model and enter a text prompt.")
        parts = [dict(type="text", text=text), audio_reference(mid, image)]
        if AUDIO_VISION[mid] == "seed":
            return dict(content=parts, output_format="mp3")
        return dict(input=parts, stream=False)
    if mid.startswith("byteplus/seed-audio-1-5"):
        return dict(content=[dict(type="text", text=text)], output_format="mp3")
    if mid.startswith("byteplus/seed-audio"):
        return dict(text_prompt=text, audio_config=dict(format="wav", sample_rate=24000))
    if mid.endswith("sfx_v3"):
        return dict(text=text, duration_seconds=seconds)
    if mid.endswith("eleven_v3"):
        return dict(inputs=[dict(text=text, voice_id="21m00Tcm4TlvDq8ikWAM")])
    if mid.startswith("gemini-"):
        return dict(input=text, stream=False)
    if image:
        path = Path(image)
        mime = "jpeg" if path.suffix.lower() in (".jpg",".jpeg") else "png"
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        url = f"data:image/{mime};base64,{encoded}"
        if mid.startswith("byteplus/"):
            return dict(content=[dict(image_url=dict(url=url), role="front_view", type="image_url")],
                        file_format="glb", geometry_quality="high", texture=True, texture_resolution="4k")
        if mid.startswith("tripo/"):
            return dict(input=url)
        if mid.startswith("hi3d/"):
            return dict(images=url, request_type="3", format="2", resolution="2048quality")
        if mid.startswith("tencent/"):
            return dict(image_base64=encoded, generate_type="Geometry")
        return dict(image_url=url, should_texture=True)
    if mid.startswith("meshy/"):
        return dict(mode="preview", prompt=text)
    return dict(prompt=text)


def candidates(value, key=""):
    if isinstance(value, bytes):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from candidates(item, key)
    elif isinstance(value, dict):
        if value.get("type") in ("image", "image_url", "model_input", "user_input"):
            return
        for name, item in value.items():
            if name.lower() not in ("input","thumbnail","preview","thumbnail_url","preview_url","texture_urls"):
                yield from candidates(item, name.lower())
    elif isinstance(value, str):
        if value.startswith("https://") and (key in ("url","uri","glb","model","file","audio")
                or key.endswith("_url") or value.split("?")[0].lower().endswith((".glb",".zip",".wav",".mp3"))):
            yield value
        elif value.startswith("data:") or (key in ("audio","data","audio_base64") and len(value)>100):
            try:
                yield base64.b64decode(value.split(",")[-1], validate=True)
            except ValueError:
                pass


def extension(data, model):
    if model:
        if data.startswith(b"glTF"):
            return ".glb"
        if data.startswith(b"PK\x03\x04"):
            return ".zip"
    else:
        if data.startswith(b"RIFF") and data[8:12]==b"WAVE":
            return ".wav"
        if data.startswith(b"ID3") or (len(data)>1 and data[0]==255 and data[1]&224==224):
            return ".mp3"
        if data.startswith(b"fLaC"):
            return ".flac"
        if data.startswith(b"OggS"):
            return ".ogg"
        if data[4:8]==b"ftyp":
            return ".m4a"


def save_result(result, model, folder):
    for value in candidates(result):
        data = cloud._download(value) if isinstance(value,str) else value
        suffix = extension(data, model)
        if suffix:
            path = Path(folder)/("MOT "+("Model " if model else "Audio ")+uuid.uuid4().hex[:10]+suffix)
            path.write_bytes(data)
            return str(path)
    raise ValueError("No supported output in the provider response. Check cloud history before retrying.")


def visual_audio_models(media):
    return {name: mid for name, mid in AUDIO.items()
            if mid in AUDIO_VISION and (media == "image" or
                (media == "video" and AUDIO_VISION[mid] == "seed"))}


def show(win, model=False, desk=None, canvas=None, reference=None, task=None):
    from node_canvas import _Work
    choices = MODELS if model else AUDIO
    if reference:
        media, filename = reference
        choices = visual_audio_models(media)
        if not choices or not Path(filename).is_file():
            win.toast("Reference unavailable. Choose another file.")
            return
    dialog = W.QDialog(win)
    dialog.setWindowTitle("MOT Studio  /  "+("3D Model" if model else "Audio"))
    dialog.setMinimumWidth(480)
    layout = W.QVBoxLayout(dialog)
    layout.setContentsMargins(24,24,24,24)
    layout.setSpacing(14)
    selector = W.QComboBox()
    selector.addItems(list(choices))
    defaults={"voice":"elevenlabs/eleven_v3","effects":"elevenlabs/eleven_sfx_v3",
              "music":"gemini-interactions/lyria-3.5"}
    if task in defaults:
        for title,mid in choices.items():
            if mid==defaults[task]:
                selector.setCurrentText(title)
                break
    mode = W.QComboBox()
    mode.addItems(["Audio", "Dub video from script", "Translate video"])
    language = W.QComboBox()
    language.addItems(LANGUAGES)
    language.setCurrentText("en")
    language.setToolTip("Target language code")
    prompt = W.QPlainTextEdit()
    prompt.setPlaceholderText("Describe the object" if model else "Enter your script or describe the sound or music")
    prompt.setMaximumHeight(118)
    image = W.QPushButton("Choose a reference image…")
    clear = W.QPushButton("Remove reference")
    clear.hide()
    duration = W.QSpinBox()
    duration.setRange(1,22)
    duration.setValue(5)
    duration.setSuffix(" seconds")
    status = W.QLabel()
    status.setTextFormat(Qt.TextFormat.PlainText)
    status.setWordWrap(True)
    run = W.QPushButton()
    run.setObjectName("primary")
    reveal = W.QPushButton("Show output folder")
    reveal.hide()
    for widget in (selector,mode,language,prompt,image,clear,duration,status,run,reveal):
        layout.addWidget(widget)
    store = canvas.store if canvas else None
    selected = ""
    folder = win.outputs_dir()
    node = desk.node if desk else None
    def choose():
        nonlocal selected
        formats = "Images (*.png *.jpg *.jpeg)" if model else "Images (*.png *.jpg *.jpeg *.webp)"
        video = mode.currentIndex() != 0
        path = W.QFileDialog.getOpenFileName(dialog,"Choose video" if video else "Reference image","",
                                            "Video (*.mp4 *.mov)" if video else formats)[0]
        if path:
            selected = path
            image.setText(Path(path).name)
            clear.setVisible(not model)
    def remove_reference():
        nonlocal selected
        selected = ""
        clear.hide()
        image.setText("Choose video…" if mode.currentIndex() else "Optional reference image…")
    def change():
        title = selector.currentText()
        mid = choices[title]
        use_image = model and not title.endswith("Text")
        supported = AUDIO_VISION.get(mid) == "seed" and (not reference or media == "video")
        mode.setVisible(supported)
        if not supported:
            mode.blockSignals(True)
            mode.setCurrentIndex(0)
            mode.blockSignals(False)
        video = mode.currentIndex()
        language.setVisible(video == 2)
        prompt.setVisible(not use_image and video != 2)
        if not model and not reference:
            remove_reference()
        elif not model and not selected:
            remove_reference()
        image.setVisible(use_image or mid in AUDIO_VISION)
        duration.setVisible(mid.endswith("sfx_v3"))
        status.setText("Cloud generation uses Comfy credits. Review the estimate before submitting."
                       if mid else "Runs through your local ComfyUI installation. A saved 3D workflow takes priority.")
        if mid in AUDIO_VISION:
            status.setText("Optional visual reference. The cost check sends the prompt and selected image to Comfy. Generation uses credits.")
        if video:
            status.setText("MP4 or MOV with audio, 4–360 seconds, 480p–1080p, up to 47 MB. Checking cost sends the clip to Comfy. " +
                           ("Choose the target language above." if video == 2 else "Enter the dubbing script above."))
        run.setText("Check cloud cost" if mid else "Generate locally")
    def busy(on):
        for widget in (selector,mode,language,prompt,image,clear,duration,run):
            widget.setEnabled(not on)
    def work(fn,done):
        busy(True)
        worker = _Work(fn,dialog)
        def complete(result,error):
            busy(False)
            if error:
                status.setText(error[-400:])
            else:
                done(result)
        worker.done.connect(complete)
        worker.progress.connect(status.setText)
        worker.start()
    def finished(path):
        reveal.show()
        status.setText("Saved "+path)
        if canvas is not None and not model and store==canvas.store:
            canvas.add_media("vfile" if Path(path).suffix in (".mov",".mp4") else "afile",path,canvas._view_center())
        if node is not None and desk.node is node and node.scene() is not None:
            import node_timeline_edit as edit
            edit._tl_add(node,[path])
            edit._tl_fit(node)
            desk.sync()
    def start():
        mid = choices[selector.currentText()]
        source = selected if not image.isHidden() else ""
        text = prompt.toPlainText().strip() if not prompt.isHidden() else ""
        video = mode.currentIndex()
        target = language.currentText() if video == 2 else ""
        if video and not source:
            status.setText("Choose a video first.")
            return
        if not model and not text and not target:
            status.setText("Enter a script or describe the audio before checking the cost.")
            return
        if not (text or source):
            status.setText("Choose an image or enter your prompt first.")
            return
        seconds = duration.value()
        if not mid:
            import gen3d, shutil
            def local(progress):
                path = gen3d.run(source,progress)
                return shutil.copy2(path,Path(folder)/("MOT Model "+uuid.uuid4().hex[:10]+Path(path).suffix))
            work(local,finished)
            return
        key = win.comfy_key()
        if not key:
            status.setText("Add a Comfy key under Cloud account first.")
            return
        def quote(progress):
            progress("Checking the Comfy estimate…")
            payload = video_request(mid,source,text,target) if video else body(mid,text,source,seconds)
            try:
                price = cloud.estimate(key,mid,payload).get("credits")
            except cloud.CloudError:
                price = None
            return payload,price
        def confirm(result):
            payload,price = result
            message = ("Estimate unavailable. This job may incur charges." if price is None
                       else f"Estimated cost  {price:.2f} Comfy credits")
            status.setText(message)
            if not dialog.isVisible():
                return
            if W.QMessageBox.question(dialog,selector.currentText(),message+"\nSend to Comfy and generate?",
                    W.QMessageBox.Yes|W.QMessageBox.No,W.QMessageBox.No)!=W.QMessageBox.Yes:
                return
            def generate(progress):
                progress("Generating…")
                result = cloud._queue(key,mid,payload,progress)
                return save_dub(result, folder) if video else save_result(result,model,folder)
            work(generate,finished)
        work(quote,confirm)
    mode.currentIndexChanged.connect(change)
    selector.currentIndexChanged.connect(change)
    image.clicked.connect(choose)
    clear.clicked.connect(remove_reference)
    run.clicked.connect(start)
    reveal.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
    if reference and media == "video":
        mode.setCurrentIndex(1)
        mode.model().item(0).setEnabled(False)
    change()
    if reference:
        selected = str(filename)
        image.setText(Path(selected).name)
        clear.show()
    dialog.exec()
    if run.isEnabled():
        dialog.deleteLater()


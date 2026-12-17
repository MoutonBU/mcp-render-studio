"""Local SDR finishing for Director's Cut. FFmpeg and optional local AI models."""
import os
from pathlib import Path
import subprocess
import tempfile
import time

MODES = ("Fast · local filters", "Pro · Real-ESRGAN", "Ultra V2 · SeedVR2 + Fusion V7", "Fusion V7 · motion and texture")
ULTRA = ("Turbo","Balanced","Master")
TEXTURES = ("Off","Balanced","Strong","Auto by detail preset")
STYLES = ("Natural", "Architecture", "Clean up noise")
SIZES = ("Original size", "1080p", "4K", "8K")
RATES = ("Original fps", "24 fps", "30 fps", "60 fps")


def settings(data=None):
    data = data if isinstance(data,dict) else {}
    def index(key, choices, default=0):
        value = data.get(key,default)
        return value if isinstance(value,int) and 0 <= value < len(choices) else default
    opts = dict(protect=data.get("protect",True) is not False, mode=index("mode",MODES), style=index("style",STYLES,1), size=index("size",SIZES),
                rate=index("rate",RATES), auto=data.get("auto") is True)
    if opts["mode"] in (2,3) and isinstance(data.get("drift"),bool):
        opts["drift"] = data["drift"]
    if opts["mode"]==2:
        opts["ultra"] = index("ultra",ULTRA,1)
    if data.get("texture") in (0,1,2):
        opts["texture"] = index("texture",TEXTURES,3)
    if isinstance(data.get("fusion_image"),str) and data["fusion_image"]:
        opts["fusion_image"] = data["fusion_image"]
    if data.get("fusion_ai") is True:
        opts["fusion_ai"] = True
    return opts


def with_references(node,options,clip=None):
    """Snapshot connected originals on the UI thread for manual and H3 jobs."""
    if options.get("mode") not in (2,3):
        return dict(options)
    chosen = options.get("fusion_image")
    if chosen:
        images = [] if chosen=="off" else [chosen]
    else:
        import node_media
        images = [pic.path for pic in node_media.pics_in(node.canvas,node)][:9]
        if clip:
            for item in getattr(node,"items",[]):
                if item.get("path")==clip["path"]:
                    images = list((item.get("recipe") or {}).get("original_images",[]))+images
                    break
        lock = (getattr(node,"arch_reference",{}) or {}).get("path")
        if lock and lock not in images:
            images.append(lock)
    return dict(options,references=list(dict.fromkeys(images)))


def draft_filter(w,h):
    # Only for viewing low-resolution drafts. The original is kept for the remake.
    return ("unsharp=5:5:0.50:3:3:0,"
            f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos+accurate_rnd,"
            "unsharp=7:7:0.32:3:3:0,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24,format=yuv420p")


def filters(opts, *, adaptive=False):
    chain = [
        "hqdn3d=0.5:0.4:1.0:0.8,unsharp=5:5:0.22:3:3:0",
        "hqdn3d=0.45:0.35:0.8:0.6,unsharp=5:5:0.46:3:3:0",
        "hqdn3d=1.6:1.2:2.5:1.8,unsharp=5:5:0.24:3:3:0",
    ][opts["style"]]
    # Sharpen luminance only. Keep temporal smoothing for noisy clips
    # and the existing finishing chain for AI outputs.
    if adaptive and opts["style"] in (0,1):
        strength = ("0.15","0.30")[opts["style"]]
        chain = f"cas=strength={strength}:planes=1"
    if adaptive and opts.get("mode")==3:
        import enhance_fusion
        chain = enhance_fusion.chain(opts)
    if opts.get("motion_finished"):
        chain = "null"
    fps = (0,24,30,60)[opts["rate"]]
    if fps:
        chain += f",fps={fps}"
    height = (0,1080,2160,4320)[opts["size"]]
    if opts.get("restore_size"):
        w,h = opts["restore_size"]
        chain += f",scale={w}:{h}:flags=lanczos"
    elif height:
        width = height*16//9
        chain += (f",scale=w='if(gte(iw,ih),{width},{height})':h='if(gte(iw,ih),{height},{width})'"
                  ":force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos")
    return chain + ",pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p"


def process(exe, clip, dest, opts, preview, progress, stopped):
    dest = Path(dest)
    if not exe or not Path(clip["path"]).is_file():
        raise RuntimeError("Missing video or local FFmpeg.")
    if dest.exists():
        raise RuntimeError("Choose a new output path.")
    args = []
    if clip.get("in"):
        args += ["-ss",str(clip["in"])]
    args += ["-i",clip["path"]]
    duration = clip.get("dur")
    if preview:
        duration = min(2.,duration or 2.)
    if duration:
        args += ["-t",str(duration)]
    if opts.get("mode")==3:
        import enhance_fusion
        references = opts.get("references")
        opts = enhance_fusion.plan(clip,duration,dict(opts,fusion_ai=False) if references else opts,progress,stopped)
        if opts["mode"]==3 and (references or (opts.get("protect",True) and opts.get("fusion_temporal"))):
            import fusion_reference
            try:
                if fusion_reference.render(exe,clip,args,dest,opts,progress,stopped):
                    return str(dest)
                reason = "No reliable image match"
            except (OSError,RuntimeError,AttributeError,ValueError,enhance_fusion.cv.error) as exc:
                if stopped() or str(exc)=="Stopped.":
                    raise RuntimeError("Stopped.") from exc
                reason = str(exc)[:100]
            progress(f"{reason} · using local video only")
            opts = dict(opts,reference_skipped=True)
    if opts.get("mode") in (1,2):
        import mot_ai
        try:
            return mot_ai.restore(exe,args,dest,opts,progress,stopped)
        except Exception as exc:
            raise RuntimeError(str(exc)) from exc
    args += ["-map","0:v:0","-map","0:a:0?","-vf",filters(opts,adaptive=True),"-c:a","aac","-b:a","192k",
             "-movflags","+faststart"]
    try:
        return encode(exe,args,dest,opts,progress,stopped)
    except RuntimeError as exc:
        if "No such filter" not in str(exc) or not any(name in str(exc) for name in ("cas","atadenoise")):
            raise
        # Older external FFmpeg builds can lack contrast adaptive sharpening.
        progress("Adaptive filters unavailable · using standard local filters")
        args[args.index("-vf")+1] = filters(opts)
        return encode(exe,args,dest,opts,progress,stopped)


def encode(exe,args,dest,opts,progress,stopped):
    import engine
    description = STYLES[opts["style"]]
    if opts.get("mode")==3:
        description = ("Fusion V7 · video only · " + opts["fusion_detail"] + " input · " + description)
    dual = "-vf" in args and os.name=="nt" and engine.want_both_gpus()
    prefix = [exe,"-nostdin","-hide_banner","-loglevel","error"]
    flags = getattr(subprocess,"CREATE_NO_WINDOW",0)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp)/"finish.mp4"
        encoders = [("CPU",[],["libx264","-preset","fast","-crf","15"])]
        if os.name=="nt":
            codec = "hevc_nvenc" if opts["size"] == 3 else "h264_nvenc"
            encoder = [codec,"-preset","p4","-cq","16","-b:v","0"]
            encoders.insert(0,("NVIDIA",[],encoder))
            if dual:
                encoders.insert(0,("GPU 2 decode + GPU 1 encode",
                                   ["-filter_threads","8","-init_hw_device","cuda=enc:0","-init_hw_device","cuda=dec:1",
                                    "-filter_hw_device","enc","-hwaccel","cuda","-hwaccel_device","dec"],encoder+["-gpu","0"]))
        for label,decoder,encoder in encoders:
            if stopped():
                raise RuntimeError("Stopped.")
            command = list(args)
            if decoder:
                # NVENC otherwise reuses the decoder device even with an explicit -gpu.
                slot = command.index("-vf")+1
                command[slot] = command[slot].removesuffix(",format=yuv420p")+",format=nv12,hwupload"
            start = time.monotonic()
            stats = Path(tmp)/"speed.txt"
            if "_meter" in opts:
                command += ["-progress",str(stats),"-stats_period","0.25"]
            with tempfile.TemporaryFile() as log:
                with subprocess.Popen(prefix+decoder+command+["-c:v",*encoder,"-y",str(out)],creationflags=flags,
                                      stdout=subprocess.DEVNULL,stderr=log) as job:
                    try:
                        while job.poll() is None:
                            if stopped():
                                raise RuntimeError("Stopped.")
                            if "_meter" in opts:
                                try:
                                    frame = int(stats.read_text().rsplit("frame=",1)[1].splitlines()[0])
                                    opts["_meter"]["speed"] = f"Encode {frame/max(.01,time.monotonic()-start):.1f} fps"
                                except (OSError,IndexError,ValueError):
                                    pass
                            progress("MOT Enhance · %s · %s · %ds" % (description,
                                     label,time.monotonic()-start))
                            try:
                                job.wait(timeout=.25)
                            except subprocess.TimeoutExpired:
                                pass
                    finally:
                        if job.poll() is None:
                            job.kill()
                if not job.returncode and out.is_file() and out.stat().st_size:
                    if stopped():
                        raise RuntimeError("Stopped.")
                    out.rename(dest)
                    return str(dest)
                log.seek(max(0,log.tell()-600))
                error = log.read().decode(errors="replace")
        raise RuntimeError("MOT Enhance failed. " + error[-300:])


def measured(node,exe,clip,dst,options,preview,progress,stopped):
    import cv2 as cv
    meter = {"start":time.monotonic(),"speed":"Preparing"}
    node._enhance_meter = meter
    try:
        job = dict(options,_meter=meter)
        if preview and options["mode"]==2:
            if not hasattr(node,"_ultra_cache"):
                node._ultra_cache = {}
            job["_ultra_cache"] = node._ultra_cache
        path = process(exe,clip,dst,job,preview,progress,stopped)
        elapsed = max(.001,time.monotonic()-meter["start"])
        cap = cv.VideoCapture(str(path))
        frames = cap.get(cv.CAP_PROP_FRAME_COUNT)
        cap.release()
        meter["speed"] = f"Render {frames/elapsed:.1f} fps" if frames>0 else ""
        return path
    except Exception:
        meter["speed"] = ""
        raise


def finish(canvas,node,path,progress,opts):
    import node_media, node_vedit
    result = node_vedit._finish(canvas,node,path,progress)
    if not opts["auto"]:
        return result, ""
    dst = node_media.new_video_path(canvas,"enhanced")
    try:
        out = measured(node,node_media.ffmpeg_exe(),dict(path=result),dst,opts,False,progress,lambda:canvas._stopped)
    except (RuntimeError,OSError) as error:
        if canvas._stopped or str(error) == "Stopped.":
            raise
        return result, "Final saved without MOT Enhance. " + str(error)[:160]
    node._auto_inspection = (dict(path=result),out,False,node._enhance_meter["speed"])
    node_media.make_poster(out)
    return out, "MOT Enhance finished. The original final is also on disk."


def preview_signature(clip,options):
    try:
        stamps = []
        for path in [clip["path"],*options.get("references",[])]:
            info = Path(path).stat()
            stamps.append((str(path),info.st_size,info.st_mtime_ns))
    except (OSError,TypeError):
        return None
    return (stamps,clip.get("in"),clip.get("dur"),dict(options))


def replay_preview(node):
    import node_timeline_edit as edit
    player = node.tl_prev
    if not player.preview_cache:
        return
    node._tl_timer.stop()
    path,data = player.preview_cache
    if hasattr(player,"preview_pair"):
        player.inspection = player.preview_pair
    player.load(path)
    player.previewing = True
    player.proxy._pos = (0,1)
    player.proxy._media_bytes = data
    player.play_from(0)
    edit._tl_set_play_text(node)


def switch_preview(node):
    import node_timeline_edit as edit
    if node.tl_prev.previewing:
        node.tl_prev.leave_preview()
        edit._tl_set_play_text(node)
        edit._tl_frame(node)
    else:
        replay_preview(node)


def preview_in_studio(node,path):
    node.tl_prev.pause()
    node._pv_key = None
    node._pv_file = path
    node._pv_failed = True
    node.tl_prev.load(path)
    node.tl_prev.play_from(0)


def show(node):
    from PySide6 import QtWidgets as W
    import node_media, node_timeline_edit as edit
    view = node.tl_view
    selected = view.get(view.sel) if view.sel is not None else None
    clip = dict(selected) if selected and selected["track"].startswith("V") else None
    opts = settings(getattr(node,"enhance_options",None))
    d = W.QDialog(node.canvas.window())
    d.setWindowTitle("MOT Enhance")
    d.setFixedWidth(460)
    form = W.QFormLayout(d)
    form.setContentsMargins(22,22,22,22)
    form.setSpacing(14)
    def text(value):
        lab = W.QLabel(value)
        lab.setWordWrap(True)
        form.addRow(lab)
    text(Path(clip["path"]).name if clip else "Select a video on the timeline to preview or enhance it.")
    fields = {}
    for key,title,values in (("mode","Engine",MODES),("style","Detail",STYLES),("size","Fit within",SIZES),("rate","Frame rate",RATES)):
        combo = W.QComboBox()
        combo.addItems(values)
        combo.setCurrentIndex(opts[key])
        fields[key] = combo
        form.addRow(title,combo)
    import engine
    dual = engine.want_both_gpus()
    texture = W.QComboBox()
    texture.addItems(TEXTURES)
    texture.setCurrentIndex(opts.get("texture",3))
    texture.setToolTip("Recover missing texture from the original without extra sharpening. Auto uses Strong for Architecture, Balanced for Natural and Off for noise cleanup. Strong may bring back grain.")
    form.addRow("Source texture",texture)
    fields["texture"] = texture
    ultra = W.QComboBox()
    ultra.addItems(ULTRA)
    ultra.setCurrentIndex(opts.get("ultra",1))
    ultra.setToolTip("SeedVR2 works up to 480p in Turbo, 720p in Balanced and 1080p in Master. Fusion preserves native source detail.")
    form.addRow("Ultra quality",ultra)
    fields["ultra"] = ultra
    original = W.QComboBox()
    original.addItem("Auto · linked originals","")
    original.addItem("Video only","off")
    images = with_references(node,{"mode":3},clip)["references"]
    selected_image = opts.get("fusion_image","")
    if selected_image and selected_image!="off" and selected_image not in images:
        images.append(selected_image)
    for path in images:
        original.addItem(Path(path).name,path)
    original.setCurrentIndex(max(0,original.findData(selected_image)))
    original.setMinimumWidth(80)
    original.setSizeAdjustPolicy(W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    browse = W.QPushButton("Browse…")
    def choose():
        path,_ = W.QFileDialog.getOpenFileName(d,"Original image","","Images (*.jpg *.jpeg *.png *.webp *.tif *.tiff *.bmp)")
        if path:
            if original.findData(path)<0:
                original.addItem(Path(path).name,path)
            original.setCurrentIndex(original.findData(path))
    browse.clicked.connect(choose)
    image_row = W.QHBoxLayout()
    image_row.addWidget(original,1)
    image_row.addWidget(browse)
    form.addRow("Original image",image_row)
    note = W.QLabel()
    note.setWordWrap(True)
    form.addRow(note)
    def describe(i):
        texture.setEnabled(i==1)
        form.setRowVisible(texture,i==1)
        form.setRowVisible(ultra,i==2)
        form.setRowVisible(image_row,i in (2,3))
        desc = ("Fast sharpens fine detail using local contrast. Choose Clean up noise for grainy footage.", "Pro restores each frame separately. Fine textures may shimmer.",
                "",  # Ultra description depends on the selected inference size.
                "Fusion V7 uses small frame shifts to recover texture when upscaling. Unmatched areas keep the video.")[i]
        if i==1:
            desc += " AI up to 1080p. Source texture can recover finer detail before resizing. Missing weights download on first use."
        if i==3 and (original.currentData()=="off" or not (images or original.currentData())):
            desc = "Video only. Connect an original or browse for one to recover matching texture."
        elif dual:
            desc += (" Both GPUs share matched frames." if i==3 else " GPU 2 decodes and GPU 1 encodes supported formats." if i==0 else
                     " Two GPUs process separate sections when the built-in engine is free. Short clips may use one.")
        if i==2:
            limit = ("480p","720p","1080p")[ultra.currentIndex()]
            desc = f"SeedVR2 up to {limit}, then Fusion V7 at your chosen size. AI can change detail. Missing weights download on first use."
            if dual:
                desc += " Both GPUs share eligible clips."
        note.setText(desc+" Frame rate changes repeat or drop frames.")
        note.setMinimumHeight(note.heightForWidth(385)+10)
        if d.isVisible():
            d.adjustSize()
    ultra.currentIndexChanged.connect(lambda *_: describe(fields["mode"].currentIndex()))
    fields["mode"].currentIndexChanged.connect(describe)
    describe(opts["mode"])
    protect = W.QCheckBox()
    protect.setChecked(opts["protect"])
    allow_ai = W.QCheckBox("Use slower Pro AI for soft clips up to 720p",d)
    allow_ai.setToolTip("Uses the local Real-ESRGAN model with source protection. Missing weights download on first use. Skipped for noise cleanup.")
    allow_ai.setChecked(opts.get("fusion_ai",False))
    drift = W.QCheckBox("MOT Surface Lock",d)
    drift.setChecked(opts.get("drift",opts["style"]==1))
    drift.setToolTip("Track stable texture against the original image. Moving leaves use short video tracks. Without a reliable image match, only video tracking is used.")
    def sync_drift():
        drift.setVisible(fields["mode"].currentIndex() in (2,3))
        drift.setEnabled(fields["mode"].currentIndex()==2 or protect.isChecked())
    protect.toggled.connect(lambda *_: sync_drift())
    fields["style"].currentIndexChanged.connect(lambda index: drift.setChecked(index==1))
    def update_protection():
        sync_drift()
        fusion = fields["mode"].currentIndex()==3
        uses_image = original.currentData()!="off" and bool(original.currentData() or images)
        allow_ai.setVisible(fusion and not uses_image)
        allow_ai.setEnabled(fields["style"].currentIndex()!=2)
        protect.setVisible(fields["mode"].currentIndex()!=2)
        if fusion:
            protect.setEnabled(True)
            protect.setText("Track detail and recover subpixel texture")
            protect.setToolTip("Align up to nine frames and track a clearer source frame for up to 18 frames. Reject cuts and conflicting movement. Optional Pro processing always protects the source.")
            return
        motion = fields["style"].currentIndex()==1
        protect.setEnabled(bool(fields["mode"].currentIndex()))
        protect.setText("Preserve structure and stabilise moving detail" if motion else "Keep source colour and 40% of original luminance")
        protect.setToolTip("Align nearby frames and limit unsupported AI detail. Uses additional CPU time." if motion else "Blend the source back into each restored frame.")
    original.currentIndexChanged.connect(update_protection)
    original.currentIndexChanged.connect(lambda *_: describe(fields["mode"].currentIndex()))
    fields["mode"].currentIndexChanged.connect(update_protection)
    fields["style"].currentIndexChanged.connect(update_protection)
    update_protection()
    form.addRow(protect)
    form.addRow(drift)
    form.addRow(allow_ai)
    auto = W.QCheckBox("Enhance joined H3 finals automatically")
    auto.setChecked(opts["auto"])
    form.addRow(auto)
    text("Runs after existing Finish settings. Drafts stay unchanged. Manual rendering appends a new clip.")
    def save():
        node.enhance_options = dict(drift=drift.isChecked(),fusion_image=original.currentData(),fusion_ai=allow_ai.isChecked(),protect=protect.isChecked(),auto=auto.isChecked(),**{k:w.currentIndex() for k,w in fields.items()})
        node.canvas.touch()
        d.accept()
    def launch(trial):
        if node.busy or not clip:
            return
        save()
        canvas = node.canvas
        canvas._stopped = False
        options = with_references(node,node.enhance_options,clip)
        preview_key = None
        if trial and options["mode"]==2:
            preview_key = preview_signature(clip,options)
            if (preview_key and getattr(node.tl_prev,"_ultra_preview",None)==preview_key
                    and node.tl_prev.preview_cache and getattr(node.tl_prev,"preview_pair",None)
                    and Path(node.tl_prev.preview_cache[0]).is_file()):
                replay_preview(node)
                return
        dst = node_media.new_video_path(canvas,"enhance preview" if trial else "enhanced")
        def work(progress):
            path = measured(node,node_media.ffmpeg_exe(),clip,dst,options,trial,progress,lambda:canvas._stopped)
            return (path,Path(path).read_bytes()) if trial else path
        def ready(path):
            pair = (clip,path[0] if trial else path,trial,node._enhance_meter["speed"])
            node.tl_prev.inspection = pair
            if trial:
                node.tl_prev._ultra_preview = preview_key
                node.tl_prev.preview_pair = pair
                node.tl_prev.preview_cache = path
                replay_preview(node)
            else:
                edit._tl_add(node,[path])
                # Save only the source mapping, never cached preview bytes.
                for added in reversed(node.tl_view.m["clips"]):
                    if added.get("path")==path:
                        added["inspection_source"] = dict(path=clip["path"],**{"in":clip.get("in",0)})
                        break
                edit._tl_fit(node)
        node_media.local_call(canvas,node,work,ready,"Preview ready." if trial else "Enhanced copy added to the timeline.")
    buttons = W.QHBoxLayout()
    for title,trial in (("Preview 2s",True),("Enhance clip",False)):
        b = W.QPushButton(title)
        b.setEnabled(bool(clip) and not node.busy)
        b.clicked.connect(lambda checked=False,t=trial:launch(t))
        buttons.addWidget(b)
    done = W.QPushButton("Save settings")
    done.clicked.connect(save)
    buttons.addWidget(done)
    form.addRow(buttons)
    d.exec()
    d.deleteLater()

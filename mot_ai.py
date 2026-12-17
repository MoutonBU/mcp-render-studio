"""Local ComfyUI finishing. Never send video to a remote engine."""
import json
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlsplit

DIT = "seedvr2_3b_int8_convrot.safetensors"
VAE = "seedvr2_ema_vae_fp16.safetensors"


def workflow(mode, name, width, height, fps):
    import video_workflows as vw
    graph = vw.model_upscale_wf(name,width,height,fps)
    if mode == 1:
        return graph
    if mode != 2:
        raise ValueError("Choose an AI mode.")
    def add(key,kind,**inputs):
        graph[key] = {"class_type":kind,"inputs":inputs}
    add("3","VAELoader",vae_name=VAE)
    add("4","UNETLoader",unet_name=DIT,weight_dtype="default")
    graph["5"]["inputs"]["image"] = ["2",0]
    tile = dict(vae=["3",0],tile_size=512,overlap=128,temporal_size=64,temporal_overlap=8)
    add("8","SeedVR2Preprocess",resized_images=["5",0])
    add("9","VAEEncodeTiled",pixels=["8",0],**tile)
    add("10","SeedVR2TemporalChunk",latent=["9",0],temporal_overlap=1,chunking_mode="auto")
    add("11","SeedVR2Conditioning",model=["4",0],vae_conditioning=["10",0])
    add("12","KSampler",model=["4",0],positive=["11",0],negative=["11",1],
        latent_image=["10",0],seed=959948902156062,steps=1,cfg=1.,sampler_name="euler",scheduler="simple",denoise=1.)
    add("13","SeedVR2TemporalMerge",latents=["12",0],temporal_overlap=["10",1])
    add("14","VAEDecodeTiled",samples=["13",0],**tile)
    # For smaller frames let Comfy choose the VAE memory strategy. Its
    # automatic tiling fallback avoids processing overlapping tiles by default.
    if width*height<=1280*720:
        add("9","VAEEncode",pixels=["8",0],vae=["3",0])
        add("14","VAEDecode",samples=["13",0],vae=["3",0])
    add("15","SeedVR2PostProcessing",images=["14",0],original_resized_images=["5",0],color_correction_method="lab")
    graph["6"]["inputs"]["images"] = ["15",0]
    graph["7"]["inputs"]["filename_prefix"] = "RenderStudio/seedvr2"
    return graph


def local_url(url):
    parsed = urlsplit(url)
    if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1","localhost") or parsed.username:
        raise RuntimeError("AI finishing requires ComfyUI on this PC.")
    return "http://127.0.0.1:%d" % (parsed.port or 80)


def client(mode,progress,stopped):
    import mot_studio_render as M
    from comfy_client import ComfyClient
    url,folder = M.comfy_target()
    url = local_url(url)
    cl = ComfyClient(url)
    if not cl.alive():
        error = M.ensure_comfy(url,folder)
        if error:
            raise RuntimeError(error)
    return check_models(cl,mode,progress,stopped)


def check_models(cl,mode,progress,stopped):
    import video_workflows as vw
    import model_kits
    expected = [("upscale_models",vw.ESRGAN_FILE)] if mode==1 else [("diffusion_models",DIT),("vae",VAE)]
    def missing():
        for group,filename in expected:
            with cl._req("/models/"+group) as resp:
                if filename not in json.load(resp):
                    return True
        return False
    if missing():
        unknown = model_kits.ensure_files(workflow(mode,"probe.mp4",640,360,24),progress,stopped)
        if unknown or missing():
            raise RuntimeError("Missing AI weights. Check local model folders and refresh the engine.")
    return cl


def segment(cl,mode,source,dest,w,h,fps,progress,stopped):
    if stopped():
        raise RuntimeError("Stopped.")
    name = cl.upload("mot_"+uuid.uuid4().hex+".mp4",Path(source).read_bytes())
    pid = cl.queue(workflow(mode,name,w,h,fps))
    queued = last_tick = None
    def tick(seconds):
        nonlocal queued, last_tick
        if stopped():
            # Do not clear the queue or interrupt a different generation.
            for route,body in (("/queue",{"delete":[pid]}),("/interrupt",{"prompt_id":pid})):
                try:
                    cl._req(route,data=json.dumps(body).encode(),headers={"Content-Type":"application/json"},timeout=3).close()
                except Exception:
                    pass
            raise RuntimeError("Stopped.")
        if seconds == last_tick:
            return
        last_tick = seconds
        # A cancelled queue entry may never receive a history record.
        if queued is None or queued or int(seconds)%5 == 0:
            try:
                with cl._req("/queue",timeout=2) as resp:
                    state = json.load(resp)
                queued = any(item[1]==pid for item in state["queue_pending"])
                if not queued and not any(item[1]==pid for item in state["queue_running"]):
                    with cl._req("/history/"+pid,timeout=3) as resp:
                        history = json.load(resp)
                    if pid not in history:
                        raise RuntimeError("The AI job was removed from the local queue. Retry when the engine is ready.")
            except (OSError,ValueError,KeyError,IndexError):
                pass
        progress(int(seconds), queued)
    result = cl.wait(pid,tick,timeout=7200,want="video",poll_interval=.2)[0]
    Path(dest).write_bytes(cl.fetch_image(result))


def dimensions(w,h,size):
    # Limit the diffusion workspace independently from the final delivery size.
    edge = 1080 if size else min(w,h)
    factor = min(edge/min(w,h),1920/max(w,h))
    return tuple(max(2,round(n*factor/2)*2) for n in (w,h))


def texture_graph(opts,w,h,width,height,motion=False):
    """Recover missing high frequencies without replacing the AI lighting or colour."""
    import mot_enhance
    level = opts.get("texture",3)
    if level==3:
        level = (1,2,0)[opts["style"]]
    if not level:
        return ""
    # Compare at the larger native size, up to UHD. All streams share the same
    # frame clock before output fps conversion. Do not sharpen chroma.
    factor = min(1.,3840/max(w,h),2160/min(w,h))
    x,y = (max(a,2*round(b*factor/2)) for a,b in ((width,w),(height,h)))
    scale = f"scale={x}:{y}:flags=lanczos,format=yuv420p,setsar=1,setpts=PTS-STARTPTS"
    graph = f"[0:v]{scale}[model];[1:v]{scale}[src];"
    if opts.get("protect",True) and not motion:
        graph += ("[src]split[ref][colour];[model][colour]blend=c0_opacity=0.60:"
                  "c1_opacity=0:c2_opacity=0[base];")
    else:
        graph += "[src]null[ref];[model]null[base];"
    gain,limit = (.58,12) if level==1 else (.90,20)
    if max(w,h)<max(width,height):
        # Leave room for genuinely new detail when the model is upscaling.
        gain *= max(.25,max(w,h)/max(width,height)*.65)
    # A bounded high-pass on the *difference* leaves matching texture alone.
    graph += ("[base]split[keep][compare];[ref][compare]blend=c0_mode=grainextract[diff];"
              "[diff]split[raw][low];[low]gblur=sigma=1.65:planes=1[blur];"
              "[raw][blur]blend=c0_mode=grainextract,"
              f"lutyuv=y='128+clip((val-128)*{gain},-{limit},{limit})'[band];"
              "[keep][band]blend=c0_mode=grainmerge:c1_opacity=1:c2_opacity=1,")
    return graph+mot_enhance.filters(dict(opts,motion_finished=True))+"[final]"


def preview_key(args,width,height,count,batch,context):
    src = Path(args[args.index("-i")+1])
    st = src.stat()
    return (tuple(args),st.st_size,st.st_mtime_ns,width,height,count,batch,context,DIT,VAE)


def ultra_plan(w,h,size,preset):
    # Limit per-worker latent volume. More time context for Master, fewer
    # duplicated frames for Turbo. Do not shrink full-size source detail.
    edge,batch,context = ((480,33,2),(720,25,4),(1080,17,4))[preset]
    factor = min(edge/min(w,h),round(edge*16/9)/max(w,h))
    if not size:
        factor = min(1.,factor)
    return (tuple(max(2,round(n*factor/2)*2) for n in (w,h)),batch,context)


def restore(exe, args, dest, opts, progress, stopped):
    import node_media as media
    import video_enhance as ve
    import ve_tools
    import mot_enhance
    mode = opts["mode"]
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder)
        src = str(tmp/"source.mp4")
        ff = media.run_ffmpeg
        progress("Preparing local AI restoration…")
        if len(args)==2 and args[0]=="-i" and Path(args[1]).suffix.lower()==".mp4":
            src = str(args[1])
        else:
            ff(args+["-map","0:v:0","-map","0:a:0?","-c:v","libx264","-preset","veryfast",
                       "-crf","10","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k",src],3600)
        w,h,count = ve._frames(src)
        if min(w,h,count)<1:
            raise RuntimeError("No readable frames in the selected clip.")
        fps = ve_tools.fps_of(src)
        width,height = dimensions(w,h,opts["size"])
        import enhance_gpu
        batch = 25 if mode==2 else (4 if w*h>1500000 else 12)
        context = 0
        ultra = mode==2
        if ultra:
            preset = opts.get("ultra",1)
            (width,height),batch,context = ultra_plan(w,h,opts["size"],preset)
            progress(f"Ultra V2 · {mot_enhance.ULTRA[preset]} · SeedVR2 {width}×{height}")
        motion = opts.get("protect",True) and opts["style"]==1
        dual = enhance_gpu.eligible(count)
        if dual and (mode==1 or count>=12):
            # Balance the last pair rather than leaving a single GPU with a full section.
            pairs = (count+2*batch-1)//(2*batch)
            batch = (count+2*pairs-1)//(2*pairs)
        offsets = list(range(0,count,batch))
        from threading import Lock
        import time
        completed = 0
        counter = Lock()
        def run(cl,offset,label,cancelled):
            nonlocal completed
            if cancelled():
                raise RuntimeError("Stopped.")
            start = max(0,offset-context)
            end = min(count,offset+batch+context)
            keep = min(batch,count-offset)
            piece = str(tmp/f"input{offset}.mp4")
            signal = str(tmp/f"output{offset}.mp4")
            part = tmp/f"part{offset}.mp4"
            # Downsample once before upload. Keep the native source for
            # motion and final reconstruction, including 4K/8K exports.
            resize = ultra and w*h>width*height
            if ultra and not resize and start==0 and end==count:
                piece = src
            else:
                scale = ["-vf",f"scale={width}:{height}:flags=lanczos"] if resize else []
                ff(["-ss",str(start/fps),"-i",src,"-an","-frames:v",str(end-start),*scale,
                    "-c:v","libx264","-crf","10","-preset","veryfast",piece],600)
            def update(seconds,queued=None):
                stage = "Queued · " if queued else ""
                progress(f"{label}{stage}{mot_enhance.MODES[mode]} · frames {offset+1}–{offset+keep} / {count} · {seconds}s")
            update(0)
            segment(cl,mode,piece,signal,width,height,fps,update,cancelled)
            if "_meter" in opts:
                with counter:
                    completed += keep
                    rate = completed/max(.01,time.monotonic()-opts["_meter"]["start"])
                    opts["_meter"]["speed"] = f"AI {rate:.1f} fps"
            if motion or ultra:
                return start,end,signal
            frames = ve._frames(signal)[2]
            # Pro produces independent sections. Keep the original AI output
            # when there is no temporal padding to trim.
            if mode == 1 and frames == keep:
                return "file '"+Path(signal).name+"'"
            if frames < offset-start+keep:
                raise RuntimeError("AI returned too few frames. The source is unchanged.")
            ff(["-i",signal,"-vf",f"trim=start_frame={offset-start}:end_frame={offset-start+keep},setpts=PTS-STARTPTS",
                "-an","-c:v","libx264","-crf","0","-preset","ultrafast",str(part)],900)
            return "file '"+part.name+"'"
        # Cache just one short preview's compressed SeedVR2 sections per
        # timeline. Changing the reference or finish can reuse neural work.
        cache = opts.get("_ultra_cache") if ultra else None
        key = preview_key(args,width,height,count,batch,context) if cache is not None else None
        hit = cache.get("last") if cache is not None else None
        if hit and hit[0]==key:
            progress("Reusing SeedVR2 preview from memory…")
            parts = []
            for start,end,data in hit[1]:
                path = tmp/f"cached{start}.mp4"
                path.write_bytes(data)
                parts.append((start,end,str(path)))
        else:
            with enhance_gpu.workers(mode,len(offsets),progress,stopped) as clients:
                parts = enhance_gpu.distribute(clients,offsets,run,stopped)
        if stopped():
            raise RuntimeError("Stopped.")
        if ultra:
            import fusion_reference
            progress("Ultra V2 · checking predicted texture against the source with Fusion V7…")
            fusion = dict(opts,mode=3,protect=True,fusion_temporal=True,fusion_detail="normal",
                          _seed_sections=parts,_seed_size=(width,height),_seed_count=count)
            try:
                if fusion_reference.render(exe,dict(path=src),["-i",src],dest,fusion,progress,stopped):
                    if cache is not None and not (hit and hit[0]==key):
                        try:
                            if sum(Path(f).stat().st_size for _,_,f in parts)<=64*1024*1024:
                                cache["last"] = key,[(a,b,Path(f).read_bytes()) for a,b,f in parts]
                        except OSError:
                            pass  # A cache failure cannot invalidate a completed render.
                    return str(dest)
                reason = "Unsupported video format"
            except (OSError,RuntimeError,AttributeError,ValueError,fusion_reference.cv.error) as exc:
                if stopped() or str(exc)=="Stopped.":
                    raise RuntimeError("Stopped.") from exc
                reason = str(exc)[:120]
            progress(f"{reason} · Fusion unavailable, finishing SeedVR2 with source protection")
            motion = True
        joined = str(tmp/"joined.mp4")
        # Preserve the original dimensions when a large source was reduced for inference.
        options = dict(opts,mode=0)
        if not opts["size"] and (w,h)!=(width,height):
            options["restore_size"] = (w,h)
        texture = texture_graph(options,w,h,width,height,motion)
        if motion:
            import mot_detail
            mot_detail.render(exe,src,parts,joined,(width,height),fps,count,progress,stopped)
        else:
            manifest = tmp/"parts.txt"
            manifest.write_text("\n".join(parts)+"\n",encoding="utf8")
            merge = ["-f","concat","-safe","1","-i",str(manifest),"-i",src]
            if texture:
                progress("Restoring source texture…")
                merge += ["-filter_complex",texture,"-map","[final]"]
            elif opts.get("protect",True):
                # Keep source chroma and part of the original luma. Restorers can
                # otherwise turn indistinct rooflines into invented façade detail.
                progress("Matching the original structure and colour…")
                blend = (f"[1:v]scale={width}:{height}:flags=lanczos,format=yuv420p,setpts=PTS-STARTPTS[ref];"
                         f"[0:v]scale={width}:{height}:flags=lanczos,format=yuv420p,setpts=PTS-STARTPTS[ai];"
                         "[ai][ref]blend=c0_opacity=0.60:c1_opacity=0:c2_opacity=0[video]")
                # Finish directly from the blend to avoid compressing and
                # decoding a complete intermediate copy of the video.
                graph = blend + ";[video]" + mot_enhance.filters(options) + "[final]"
                merge += ["-filter_complex",graph,"-map","[final]"]
            else:
                merge += ["-map","0:v:0","-vf",mot_enhance.filters(options)]
            merge += ["-map","1:a:0?","-c:a","aac","-b:a","192k","-movflags","+faststart"]
            mot_enhance.encode(exe,merge,Path(joined),options,progress,stopped)
            if not opts["rate"] and ve._frames(joined)[2] != count:
                raise RuntimeError("AI restoration changed the frame count.")
            Path(joined).rename(dest)
            return str(dest)
        if ve._frames(joined)[2] != count:
            raise RuntimeError("AI restoration changed the frame count.")
        if texture:
            progress("Restoring source texture…")
            args = ["-i",joined,"-i",src,"-filter_complex",texture,"-map","[final]",
                    "-map","1:a:0?","-c:a","aac","-b:a","192k","-movflags","+faststart"]
            return mot_enhance.encode(exe,args,Path(dest),options,progress,stopped)
        if motion:
            options["motion_finished"] = True
            if not opts["rate"] and ((not opts["size"] and (w,h)==(width,height)) or opts["size"]==1):
                Path(joined).rename(dest)
                return str(dest)
        return mot_enhance.process(exe,{"path":joined},dest,options,False,progress,stopped)

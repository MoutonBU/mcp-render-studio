"""The Visual Enhancer tool set for the Video Upscaler card.

Every setting here is passed to VE_CLI.exe (the user's own copy of Visual Enhancer) as real command-line options, or done by ffmpeg, so each slider has an effect:
  1. Neural Rendering   VE_CLI render       --style 0|1|2  --strength 0..2  --nr-preset a|b
  2. Upscale            VE_CLI upscale      --engine rtx|dlss|ai  --size WxH | --scale 2|4  --mode  --model  --imagination  --tile
  3. Frame generation   VE_CLI interpolate  --fps | --multiplier  --interpolator dlss|fsr3|glide
  4. Finish (ffmpeg)    exact size, sharpening (AMD CAS or unsharp), film grain (amount, size, colour, animated, seed), then the encode
Grain and sharpening are done by ffmpeg so they work with any upscaler (Smooth, RTX, Topaz) and need nothing from Visual Enhancer.
"""
import glob
import os
import subprocess
import time

ENGINES = [("RTX Super Resolution (exact size)", "rtx"), ("DLSS Super Resolution", "dlss"), ("AI: VisionNext", "visionnext"), ("AI: RazorNext", "razornext"),
           ("AI: ResolveNext (adds detail)", "resolvenext"), ("AI: PeakMagnetar", "peakmagnetar"), ("AI: OptiPulsar", "optipulsar")]
DLSS_MODES = [("Quality", "quality"), ("Balanced", "balanced"), ("DLAA (best, same size)", "dlaa"), ("Performance", "performance"), ("Ultra performance", "ultra-performance")]
NR_STYLES = [("Style 1", 0), ("Style 2", 1), ("Style 3", 2)]
INTERP = [("DLSS (RTX 40/50)", "dlss"), ("FSR 3", "fsr3"), ("Glide", "glide")]
OWN_FI = [("RIFE 4.26 (sharp, fast)", "rife"), ("FILM (large motion)", "film")]
TARGETS = [("720p", 720), ("1080p", 1080), ("1440p", 1440), ("2160p (4K)", 2160), ("Same as the source", 0)]
QUALITY = [("Best (default)", "best"), ("Maximum", "max"), ("Good (smaller file)", "good")]
SHARP = [("Off", "off"), ("AMD CAS (clean, adaptive)", "cas"), ("Unsharp mask (classic)", "unsharp")]

DEFAULTS = dict(engine="rtx", dlss_mode="quality", imagination=2, target=1080, quality="best",
                nr_on=False, nr_style=0, nr_strength=1.0, nr_preset="a",
                sharp="off", sharp_amount=50,
                grain_on=False, grain_amount=20, grain_size=1.0, grain_color=0, grain_animated=True, grain_seed=0,
                fi_on=False, fi_mode="multiplier", fi_mult=2, fi_fps=60, fi_interp="dlss",
                own_ai=100, own_fi="rife", own_piece=16, own_rtx=False)


def merged(o):
    d = dict(DEFAULTS)
    d.update({k: v for k, v in (o or {}).items() if k in DEFAULTS})
    return d


def _flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


# ---- the command lines --------------------------------------------------------------------------

def nr_args(o):
    return ["--style", str(int(o["nr_style"])), "--strength", "%.2f" % float(o["nr_strength"]), "--nr-preset", str(o["nr_preset"])]


def upscale_args(o, src_w, src_h, tgt_h):
    """Options for `VE_CLI upscale`: exact size for RTX / DLSS, a 2x or 4x factor for the AI models. The finish pass trims to the exact target."""
    eng = o["engine"]
    h = int(tgt_h) if tgt_h else int(src_h)
    w = int(round(src_w * h / float(src_h))) // 2 * 2
    if eng in ("rtx", "dlss"):
        a = ["--engine", eng, "--size", "%dx%d" % (w, h // 2 * 2)]
        if eng == "dlss":
            a += ["--mode", o["dlss_mode"]]
        return a
    a = ["--engine", "ai", "--model", eng, "--scale", "4" if h > 2.2 * src_h else "2"]
    if eng == "resolvenext":
        a += ["--imagination", str(int(o["imagination"]))]
    return a


def fi_args(o):
    a = ["--multiplier", str(int(o["fi_mult"]))] if o["fi_mode"] == "multiplier" else ["--fps", str(int(o["fi_fps"]))]
    return a + ["--interpolator", o["fi_interp"]]


def common_args(o, image=False):
    """--quality is a video option (a picture is refused with it), so a single frame gets only --json --quiet."""
    return ["--json", "--quiet"] if image else ["--quality", o["quality"], "--json", "--quiet"]


def run_ve(cli, command, src, extra, tmp, label, prog, stopped, exts=(".mp4", ".mov", ".mkv", ".webm")):
    """One Visual Enhancer command. Returns the new video file, or raises RuntimeError with the tool's own last lines."""
    od = os.path.join(tmp, "ve_%s_%d" % (command, int(time.time() * 1000)))
    os.makedirs(od, exist_ok=True)
    cmd = [cli, command, src] + list(extra) + ["-o", od]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", creationflags=_flags(), cwd=os.path.dirname(cli))
    t0 = time.time()
    tail = []
    import threading

    def pump():
        for line in p.stdout:
            line = line.strip()
            if line:
                tail.append(line)
                del tail[:-8]
    th = threading.Thread(target=pump, daemon=True)
    th.start()
    while p.poll() is None:
        if stopped():
            p.kill()
            raise RuntimeError("Stopped.")
        s = int(time.time() - t0)
        prog("%s (Visual Enhancer)...  %d:%02d" % (label, s // 60, s % 60))
        time.sleep(1)
    th.join(2)
    vids = [f for f in glob.glob(os.path.join(od, "**", "*"), recursive=True) if f.lower().endswith(tuple(exts))]
    if p.returncode != 0 or not vids:
        raise RuntimeError("Visual Enhancer %s failed: %s" % (command, " | ".join(tail[-3:])[:240]))
    return max(vids, key=os.path.getmtime)


# ---- the finish pass (ffmpeg) -------------------------------------------------------------------

def finish_filter(o, w, h, fps=24):
    """The ffmpeg filter graph for the finish: exact size, sharpening, film grain. Returns (graph, label of the output)."""
    tgt = int(o["target"]) or h
    ow = int(round(w * tgt / float(h))) // 2 * 2
    oh = tgt // 2 * 2
    chain = "scale=%d:%d:flags=lanczos" % (ow, oh)
    s = max(0.0, min(100.0, float(o["sharp_amount"]))) / 100.0
    if o["sharp"] == "cas" and s > 0:
        chain += ",cas=strength=%.3f" % s
    elif o["sharp"] == "unsharp" and s > 0:
        chain += ",unsharp=5:5:%.2f:5:5:0.0" % (s * 1.8)
    if not o["grain_on"] or float(o["grain_amount"]) <= 0:
        return "[0:v]%s,format=yuv420p[o]" % chain, ow, oh
    amt = max(0.0, min(100.0, float(o["grain_amount"]))) / 100.0
    size = max(0.5, min(4.0, float(o["grain_size"])))
    gw, gh = max(16, int(ow / size) // 2 * 2), max(16, int(oh / size) // 2 * 2)
    col = max(0.0, min(100.0, float(o["grain_color"]))) / 100.0
    flags = "t+u" if o["grain_animated"] else "u"
    strength = 60                                              # the noise itself; the blend opacity is the Amount slider
    noise = "noise=c0s=%d:c0f=%s:c1s=%d:c1f=%s:c2s=%d:c2f=%s:all_seed=%d" % (strength, flags, int(strength * col), flags, int(strength * col), flags, int(o["grain_seed"]) % 65536 + 1)
    g = ("color=c=gray:s=%dx%d:r=%s,format=yuv420p,%s,scale=%d:%d:flags=bicubic,format=yuv420p[n]" % (gw, gh, fps, noise, ow, oh))
    graph = "[0:v]%s,format=yuv420p[v];%s;[v][n]blend=all_mode=overlay:all_opacity=%.3f:shortest=1,format=yuv420p[o]" % (chain, g, min(1.0, amt * 1.5))
    return graph, ow, oh


def fps_of(path):
    import re
    import node_media
    r = subprocess.run([node_media.ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True, text=True, creationflags=_flags())
    m = re.search(r"([\d.]+) fps", r.stderr or "")
    try:
        return max(1.0, min(240.0, float(m.group(1)))) if m else 24.0
    except ValueError:
        return 24.0


def finish(src, out, o, w, h, fps, run_ffmpeg):
    """Exact size + sharpening + grain + encode. If this ffmpeg has no CAS filter the classic unsharp mask is used instead."""
    enc = ["-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p"]
    last = None
    for sharp in ([o["sharp"]] if o["sharp"] != "cas" else ["cas", "unsharp"]):
        oo = dict(o, sharp=sharp)
        graph, ow, oh = finish_filter(oo, w, h, fps)
        args = ["-i", src, "-filter_complex", graph, "-map", "[o]"]
        try:
            try:
                run_ffmpeg(args + ["-map", "0:a?", "-c:a", "copy"] + enc + [out])
            except RuntimeError:
                run_ffmpeg(args + ["-an"] + enc + [out])
            return ow, oh
        except RuntimeError as ex:
            last = ex
    raise last


def needs_cli(o):
    return bool(o["nr_on"] or o["fi_on"])

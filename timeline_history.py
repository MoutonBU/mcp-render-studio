"""Take history and small-disk projects for the Video Timeline card.

Every batch of takes (a seed hunt) is remembered with its recipes (seed, prompt, pins, sizes: everything needed to make the exact same take again), so you can come back
later, open an earlier batch, pick another take of it and carry on. Nothing big is kept: the recipe is a few hundred bytes. "Free space" turns the video files of takes you
are not using into small proxies (same file name and place); a proxy take is made again at full quality, with its own seed, when you add it to the timeline."""
import copy
import os
import subprocess
import sys
import tempfile
import time

MAX_BATCHES = 40


def hist(g):
    if not isinstance(getattr(g, "tk_batches", None), list):         # not "history": that is the card's own list of results
        g.tk_batches = []
    return g.tk_batches


def proxies(g):
    if not isinstance(getattr(g, "proxies", None), list):
        g.proxies = []
    return g.proxies


def push(g, pending, prompt=""):
    """Remembers a batch of takes (called when a seed hunt finishes)."""
    if not pending or not pending.get("takes"):
        return
    h = hist(g)
    paths = [t.get("path") for t in pending["takes"]]
    h[:] = [b for b in h if [t.get("path") for t in b["p"]["takes"]] != paths]       # the same batch is not listed twice
    h.insert(0, dict(t=time.time(), prompt=(prompt or "").strip().replace("\n", " ")[:80], p=copy.deepcopy(pending)))
    del h[MAX_BATCHES:]
    refresh_combo(g)


def _label(b):
    n = sum(1 for t in b["p"]["takes"] if os.path.exists(t.get("path", "")))
    return "%s   %s   (%d take%s)" % (time.strftime("%d %b %H:%M", time.localtime(b["t"])), b["prompt"] or "no words", n, "" if n == 1 else "s")


def refresh_combo(g):
    cb = getattr(g, "tk_hist", None)
    if cb is None:
        return
    cb.blockSignals(True)
    cb.clear()
    cb.addItem("Earlier takes...")
    for b in hist(g):
        cb.addItem(_label(b))
    cb.setVisible(len(hist(g)) > 0)
    if getattr(g, "tk_del", None) is not None:
        g.tk_del.setVisible(len(hist(g)) > 0)
    cb.blockSignals(False)


def open_batch(g, idx):
    """Brings an earlier batch back under Generate: pick a take, Add to timeline, or Dismiss, as with a fresh one."""
    h = hist(g)
    if not (0 <= idx < len(h)):
        return False
    p = copy.deepcopy(h[idx]["p"])
    p["takes"] = [t for t in p["takes"] if os.path.exists(t.get("path", ""))]
    if not p["takes"]:
        g.status.setText("The files of those takes are gone from the disk.")
        return False
    p["at"] = max(0, min(int(p.get("at", len(g.items))), len(g.items)))
    g.pending = p
    g.tk_sel = 0
    if g.prompt.toPlainText().strip() == "" and h[idx].get("prompt"):
        g.prompt.setPlainText(h[idx]["prompt"])
    g.status.setText("%d earlier takes are back under Generate. Click one to watch it, then Add to timeline." % len(p["takes"]))
    return True


def used_paths(g):
    """Files the timeline row plays: these are never turned into proxies."""
    return {it.get("path") for it in g.items if it.get("path")}


def candidates(g):
    out, seen = [], set()
    keep = used_paths(g)
    batches = [b["p"] for b in hist(g)]
    if getattr(g, "pending", None):
        batches.append(g.pending)
    for p in batches:
        for t in p.get("takes", []):
            for key in ("path", "preview"):
                f = t.get(key)
                if f and f not in seen and f not in keep and os.path.exists(f) and f not in proxies(g):
                    seen.add(f)
                    out.append(f)
    for it in g.items:
        for a in it.get("alts") or []:
            f = a.get("path")
            if f and f not in seen and f not in keep and os.path.exists(f) and f not in proxies(g):
                seen.add(f)
                out.append(f)
    return [f for f in out if os.path.getsize(f) > 1_500_000]


def _make_proxy(src, dst):
    import node_media
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    cmd = [node_media.ffmpeg_exe(), "-y", "-loglevel", "error", "-i", src, "-vf", "scale=-2:288", "-c:v", "libx264", "-preset", "veryfast", "-crf", "32", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "48k", dst]
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=flags)
    if r.returncode != 0:
        r = subprocess.run(cmd[:-8] + ["-an", dst] if False else [node_media.ffmpeg_exe(), "-y", "-loglevel", "error", "-i", src, "-vf", "scale=-2:288", "-c:v", "libx264", "-preset", "veryfast", "-crf", "32", "-pix_fmt", "yuv420p", "-an", dst], capture_output=True, text=True, creationflags=flags)
    return r.returncode == 0 and os.path.exists(dst) and os.path.getsize(dst) > 0


def free_space(g, confirm=None):
    """Replaces the video files of unused takes by small proxies. Returns (files, bytes freed)."""
    files = candidates(g)
    if not files:
        g.status.setText("Nothing to shrink: every take you are not using is already small.")
        return 0, 0
    total = sum(os.path.getsize(f) for f in files)
    msg = "Shrink %d take file%s (%.0f MB) to small proxies?\n\nThe takes stay in the list with their seed and words, so you can still pick one and add it to the timeline: it is then made again at full quality. The clips on your timeline are not touched." % (len(files), "" if len(files) == 1 else "s", total / 1e6)
    if confirm is None:
        from PySide6.QtWidgets import QMessageBox
        confirm = lambda m: QMessageBox.question(g.canvas.window(), "Free space", m) == QMessageBox.StandardButton.Yes     # noqa: E731
    if not confirm(msg):
        return 0, 0
    done, freed = 0, 0
    for f in files:
        tmp = os.path.join(tempfile.mkdtemp(), "p.mp4")
        before = os.path.getsize(f)
        try:
            if _make_proxy(f, tmp):
                os.replace(tmp, f)
                proxies(g).append(f)
                done += 1
                freed += before - os.path.getsize(f)
        except OSError:
            pass
    g.status.setText("%d take file%s shrunk, %.0f MB free." % (done, "" if done == 1 else "s", freed / 1e6))
    return done, freed


def is_proxy(g, path):
    return path in proxies(g)


def delete_batch(g, idx, ask=None):
    """Forgets an earlier batch. ask(n_files, mb) -> True to also delete its video files from the disk (only files no other batch, take or timeline clip uses), False to keep them, None to cancel."""
    h = hist(g)
    if not (0 <= idx < len(h)):
        return False
    b = h[idx]
    keep = used_paths(g)
    for j, o in enumerate(h):
        if j != idx:
            for t in o["p"].get("takes", []):
                keep |= {t.get("path"), t.get("preview")}
    for t in (getattr(g, "pending", None) or {}).get("takes", []):
        keep |= {t.get("path"), t.get("preview")}
    for it in g.items:
        for a in it.get("alts") or []:
            keep.add(a.get("path"))
    files = []
    for t in b["p"].get("takes", []):
        for f in (t.get("path"), t.get("preview")):
            if f and f not in keep and os.path.exists(f) and f not in files:
                files.append(f)
    size = sum(os.path.getsize(f) for f in files)
    kill = False
    if files and ask is not None:
        kill = ask(len(files), size / 1e6)
        if kill is None:
            return False
    del h[idx]
    n = 0
    if kill:
        for f in files:
            for x in (f, os.path.splitext(f)[0] + ".png"):
                try:
                    os.remove(x)
                    n += 1
                except OSError:
                    pass
    refresh_combo(g)
    g.status.setText("Batch forgotten." + (" %d files deleted from the disk." % n if kill else (" The video files stay on the disk." if files else "")))
    return True


def delete_take(g, path, ask=None):
    """Forgets one take everywhere (the card, the open batch, every remembered batch). ask(mb) -> True to also delete its video file from the disk, False to keep it, None to cancel.
    The file is only deleted when nothing else (the timeline row, another take) still plays it."""
    keep = used_paths(g)
    for it in g.items:
        if it.get("path") != path:
            for a in it.get("alts") or []:
                keep.add(a.get("path"))
    files = [f for f in (path,) if f and f not in keep and os.path.exists(f)]
    pv = []
    for b in hist(g):
        for t in b["p"].get("takes", []):
            if t.get("path") == path and t.get("preview"):
                pv.append(t["preview"])
    for t in (getattr(g, "pending", None) or {}).get("takes", []):
        if t.get("path") == path and t.get("preview"):
            pv.append(t["preview"])
    files += [f for f in pv if f not in keep and f not in files and os.path.exists(f)]
    kill = False
    if files and ask is not None:
        kill = ask(sum(os.path.getsize(f) for f in files) / 1e6)
        if kill is None:
            return False
    pd = getattr(g, "pending", None)
    if pd:
        pd["takes"] = [t for t in pd.get("takes", []) if t.get("path") != path]
        if not pd["takes"]:
            g.pending = None
    for b in hist(g):
        b["p"]["takes"] = [t for t in b["p"].get("takes", []) if t.get("path") != path]
    hist(g)[:] = [b for b in hist(g) if b["p"].get("takes")]
    for it in g.items:
        if it.get("alts"):
            it["alts"] = [a for a in it["alts"] if a.get("path") != path]
    n = 0
    if kill:
        for f in files:
            for x in (f, os.path.splitext(f)[0] + ".png"):
                try:
                    os.remove(x)
                    n += 1
                except OSError:
                    pass
    refresh_combo(g)
    return True

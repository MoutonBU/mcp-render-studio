"""Short-lived GPU-specific ComfyUI workers for MOT Enhance."""
import concurrent.futures
import contextlib
import atexit
import tempfile
import json
import os
from pathlib import Path
import socket
import subprocess
import threading
import time
from urllib.parse import urlsplit

_lock = threading.Lock()


def eligible(count):
    import engine
    import mot_studio_render as M
    return (count >= 2 and engine.installed() and engine.want_both_gpus()
            and not M.SETTINGS.get("use_own_comfy"))


def start(stack, gpu, root):
    import engine
    import mot_studio_render as M
    from comfy_client import ComfyClient
    base = Path(engine.folder())
    root.mkdir()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
    args = [str(base/"python_embeded"/"python.exe"),"-s","main.py","--listen","127.0.0.1",
            "--port",str(port),"--cuda-device",str(gpu),"--disable-auto-launch",
            "--disable-all-custom-nodes","--offline","--database-url","sqlite:///:memory:"]
    for kind in ("user","input","output","temp"):
        directory = root/kind
        directory.mkdir()
        args.extend(["--"+kind+"-directory",str(directory)])
    if Path(M.EXTRA_PATHS_FILE).is_file():
        args.extend(["--extra-model-paths-config",M.EXTRA_PATHS_FILE])
    log = stack.enter_context((root/"worker.log").open("wb"))
    proc = subprocess.Popen(args,cwd=base/"ComfyUI",stdout=log,stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    def close():
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    stack.callback(close)
    return proc,ComfyClient(f"http://127.0.0.1:{port}")


_pool = None
_timer = None
IDLE_SECONDS = 75


def _close():
    global _pool, _timer
    if _timer:
        _timer.cancel()
        _timer = None
    if _pool:
        stack, _ = _pool
        _pool = None
        stack.close()


def release_idle():
    # H3 can reclaim both cards immediately without touching an active restoration.
    if _lock.acquire(blocking=False):
        try:
            _close()
        finally:
            _lock.release()


atexit.register(_close)


def _expire():
    with _lock:
        if threading.current_thread() is _timer:
            _close()


def _pair(progress,stopped):
    global _pool, _timer
    if _timer:
        _timer.cancel()
        _timer = None
    if _pool:
        if all(proc.poll() is None and cl.alive() for proc,cl in _pool[1]):
            progress("Reusing both local GPU workers…")
            return _pool[1]
        _close()
    progress("Starting local enhancement on GPUs 1 and 2…")
    with contextlib.ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="mot_gpu_",ignore_cleanup_errors=True)))
        pair = [start(stack,gpu,root/f"gpu{gpu}") for gpu in range(2)]
        deadline = time.monotonic()+100
        for proc,cl in pair:
            while proc.poll() is None and not cl.alive():
                if stopped():
                    raise RuntimeError("Stopped.")
                if time.monotonic()>deadline:
                    raise OSError("GPU startup timed out")
                time.sleep(.25)
            if proc.poll() is not None:
                raise OSError("GPU worker exited")
            with cl._req("/system_stats",timeout=5) as r:
                devices = json.load(r)["devices"]
            if len(devices)!=1 or devices[0].get("type")!="cuda":
                raise OSError("Expected one CUDA device per worker")
        _pool = stack.pop_all(),pair
    return pair


@contextlib.contextmanager
def workers(mode,count,progress,stopped):
    global _timer
    import mot_ai
    import mot_studio_render as M
    from comfy_client import ComfyClient
    if not eligible(count):
        release_idle()
        yield [mot_ai.client(mode,progress,stopped)]
        return
    while not _lock.acquire(timeout=.3):
        if stopped():
            raise RuntimeError("Stopped.")
        progress("Waiting for the other MOT Enhance render…")
    try:
        primary = ComfyClient(mot_ai.local_url(M.comfy_target()[0]))
        # A closed localhost port can stall a Windows HTTP probe for two seconds.
        with socket.socket() as probe:
            probe.settimeout(.15)
            listening = probe.connect_ex(("127.0.0.1",urlsplit(primary.base).port)) == 0
        if listening and primary.alive() and primary._running():
            _close()
            progress("Local engine busy. Using its existing queue.")
            yield [mot_ai.client(mode,progress,stopped)]
            return
        try:
            pair = _pair(progress,stopped)
        except (OSError,KeyError,ValueError) as exc:
            _close()
            progress(f"Dual GPU unavailable ({exc}). Using the standard local engine.")
            yield [mot_ai.client(mode,progress,stopped)]
            return
        for _,cl in pair:
            mot_ai.check_models(cl,mode,progress,stopped)
        yield [cl for _,cl in pair]
        _timer = threading.Timer(180 if mode==2 else IDLE_SECONDS,_expire)
        _timer.daemon = True
        _timer.start()
    except BaseException:
        _close()
        raise
    finally:
        _lock.release()


def distribute(clients,jobs,run,stopped):
    """Each thread owns one client and one GPU. Reassemble by input position."""
    if len(clients)==1:
        return [run(clients[0],job,"",stopped) for job in jobs]
    results = [None]*len(jobs)
    abort = threading.Event()
    def cancelled():
        return abort.is_set() or stopped()
    def lane(index,client):
        for i in range(index,len(jobs),len(clients)):
            if cancelled():
                return
            results[i] = run(client,jobs[i],f"GPU {index+1}/2 · ",cancelled)
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(clients)) as pool:
        futures = [pool.submit(lane,i,cl) for i,cl in enumerate(clients)]
        try:
            for future in concurrent.futures.as_completed(futures):
                future.result()
        finally:
            abort.set()
    if stopped() or None in results:
        raise RuntimeError("Stopped.")
    return results

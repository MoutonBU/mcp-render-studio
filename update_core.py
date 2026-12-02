"""Version, code-update and GitHub release helpers (the same ones the MCP Practice Suite uses)."""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

from PySide6.QtCore import QThread, Signal

FROZEN = bool(getattr(sys, "frozen", False))
SETTINGS = {}


def _user_data_dir():
    new = os.path.join(os.path.expanduser("~"), "MOT_Studio_Render")
    old = os.path.join(os.path.expanduser("~"), "MCP_Render_Studio")
    if not os.path.exists(new) and os.path.isdir(old):          # first start after the rename: keep the settings, key, workflows and workspace
        import shutil
        try:
            shutil.copytree(old, new, ignore=shutil.ignore_patterns("code_update", "*.part"))
        except Exception:
            pass
    return new


def gh_repo_name():
    try:    # the repository the installer was built for
        with open(_app_data_file("app_config.json"), encoding="utf-8") as f:
            r = str(json.load(f).get("repo", "")).strip()
            if r:
                return r
    except Exception:
        pass
    return (SETTINGS.get("gh_repo") or "").strip() or "MoutonBU/mot-studio-render"


def _app_data_file(name):
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(sys.executable if FROZEN else __file__))
    return os.path.join(base, name)


def installed_version():
    """Version of the installer this program was installed from, e.g. (1, 86, 17). () when running from the .py file."""
    try:
        with open(_app_data_file("version.txt"), encoding="utf-8") as f:
            return tuple(int(x) for x in re.findall(r"\d+", f.read()))
    except Exception:
        return ()


def install_code_folder(new, live):
    """Put the unpacked quick update (folder new) in place of the code folder in use (live). Returns how it was done.
    Windows does not let a folder be deleted or renamed while the running program (or a virus scanner checking the new files) uses it, so:
    1. the whole folder is swapped when Windows allows it (the old one is renamed aside and removed later);
    2. otherwise the files are copied over the old ones one by one. Every program file is first checked to be writable, so the update is all or
       nothing; meta.json (which says which version it is) is written last. A compiled file that cannot be replaced is removed or left: Python
       sees that it no longer matches its source file and ignores it."""
    import shutil
    import time as _t
    if not os.path.isdir(live):
        os.rename(new, live)
        return "new"
    aside = "%s.old-%d" % (live, int(_t.time()))
    try:
        os.rename(live, aside)
    except OSError:
        aside = None
    if aside:
        try:
            os.rename(new, live)
            shutil.rmtree(aside, ignore_errors=True)
            return "swapped"
        except OSError:
            try:
                os.rename(aside, live)                       # put the old one back and copy instead
            except OSError:
                pass
    files = []
    for root_, dirs_, fns_ in os.walk(new):
        for fn_ in fns_:
            src_ = os.path.join(root_, fn_)
            files.append((src_, os.path.join(live, os.path.relpath(src_, new))))
    code = [(s_, d_) for s_, d_ in files if not d_.endswith(".pyc") and os.path.basename(d_) != "meta.json"]
    pyc = [(s_, d_) for s_, d_ in files if d_.endswith(".pyc")]
    meta = [(s_, d_) for s_, d_ in files if os.path.basename(d_) == "meta.json"]
    locked = []
    for _s, d_ in code + meta:                               # all or nothing: every program file must be writable before any is changed
        if os.path.exists(d_):
            for _try in range(6):
                try:
                    with open(d_, "r+b"):
                        pass
                    break
                except OSError:
                    _t.sleep(0.5)
            else:
                locked.append(os.path.basename(d_))
    if locked:
        raise PermissionError("Windows keeps %s busy (a virus scanner checking it, or a second copy of the program). Nothing was changed: "
                              "close other copies of the program, wait a minute and press Update again" % ", ".join(locked[:3]))

    def put(s_, d_, must):
        os.makedirs(os.path.dirname(d_), exist_ok=True)
        for _try in range(6):
            try:
                shutil.copy2(s_, d_)
                return True
            except OSError:
                _t.sleep(0.5)
        if must:
            raise PermissionError("Windows would not let the update replace %s" % os.path.basename(d_))
        try:
            os.remove(d_)
        except OSError:
            pass
        return False
    for s_, d_ in code:
        put(s_, d_, True)
    for s_, d_ in pyc:
        put(s_, d_, False)
    keep = {os.path.normcase(d_) for _s, d_ in files}
    for root_, dirs_, fns_ in os.walk(live):                 # program files the new version no longer has
        for fn_ in fns_:
            p_ = os.path.join(root_, fn_)
            if fn_.endswith(".py") and os.path.normcase(p_) not in keep:
                try:
                    os.remove(p_)
                except OSError:
                    pass
    for s_, d_ in meta:
        put(s_, d_, True)
    shutil.rmtree(new, ignore_errors=True)
    return "copied over the old files"


def _precompile(folder):
    """Write the compiled (.pyc) form of every program file in folder, using only Python's own import machinery (always in the installer)."""
    try:
        import importlib.machinery as _im
        old_ = sys.dont_write_bytecode
        sys.dont_write_bytecode = False
        try:
            for fn_ in os.listdir(folder):
                if fn_.endswith(".py"):
                    try:
                        _im.SourceFileLoader(fn_[:-3], os.path.join(folder, fn_)).get_code(fn_[:-3])
                    except Exception:
                        pass
        finally:
            sys.dont_write_bytecode = old_
    except Exception:
        pass


def code_update_dir():
    return os.path.join(_user_data_dir(), "code_update")


def app_version():
    """Version of this program as numbers, e.g. (1, 0, 1): the installer's, or a newer code-only update's. () when running from the .py file."""
    cv = os.environ.get("MOT_CODE_VER")
    if cv:
        return tuple(int(x) for x in re.findall(r"\d+", cv))
    try:
        with open(_app_data_file("version.txt"), encoding="utf-8") as f:
            return tuple(int(x) for x in re.findall(r"\d+", f.read()))
    except Exception:
        return ()


def vtext(v):
    return ".".join(str(x) for x in v) if v else "-"


GH_API = "https://api.github.com"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _gh_releases_web(repo, timeout=15):
    """The same list as the API gives, read from GitHub's public web pages (the release feed and the file list of each release). Returns API-shaped dicts."""
    import xml.etree.ElementTree as ET
    import html as _h
    hdr = {"User-Agent": "MOT-Studio-Render"}
    with urllib.request.urlopen(urllib.request.Request("https://github.com/%s/releases.atom" % repo, headers=hdr), timeout=timeout) as r:
        root = ET.fromstring(r.read())
    ns = "{http://www.w3.org/2005/Atom}"
    out = []
    for e in root.findall(ns + "entry")[:8]:
        lk = e.find(ns + "link")
        href = (lk.get("href") if lk is not None else "") or ""
        tag = urllib.parse.unquote(href.rsplit("/releases/tag/", 1)[-1]) if "/releases/tag/" in href else ""
        if not tag:
            continue
        body = re.sub(r"<[^>]+>", " ", _h.unescape((e.findtext(ns + "content") or "")))
        with urllib.request.urlopen(urllib.request.Request("https://github.com/%s/releases/expanded_assets/%s" % (repo, urllib.parse.quote(tag)), headers=hdr), timeout=timeout) as r:
            page = r.read().decode("utf-8", "replace")
        assets = []
        for m in re.finditer(r'href="(/[^"]+/releases/download/[^"]+/([^"/]+))"', page):
            assets.append({"name": urllib.parse.unquote(m.group(2)), "id": 0, "size": 0, "web": True, "browser_download_url": "https://github.com" + m.group(1)})
        out.append({"tag_name": tag, "draft": False, "body": body, "assets": assets})
    if not out:
        raise RuntimeError("no releases found")
    return out


def gh_latest_release(repo, token, timeout=15, base=()):
    """The newest update of a repository: {'ver', 'tag', 'name', 'asset_id', 'size', 'notes', 'kind'}. kind is 'full' (an installer) or
    'code' (a small file of program code, only for the installer version `base`). Raises RuntimeError with a plain message."""
    if not repo:
        raise RuntimeError("No update source is set.")
    req = urllib.request.Request(GH_API + "/repos/%s/releases?per_page=20" % repo,
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "MOT-Studio-Render",
                                          **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            rels = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as ex:
        if ex.code in (401, 403, 429):                # GitHub's API allows only 60 questions an hour per internet address without a key: ask the web pages instead, they have no such limit
            try:
                rels = _gh_releases_web(repo, timeout)
            except Exception as ex2:
                raise RuntimeError("The update server refused the request (%s). Try again in a few minutes." % ex2)
        elif ex.code == 404:
            raise RuntimeError("No update has been published yet.")
        else:
            raise RuntimeError("GitHub answered %s." % ex.code)
    except Exception as ex:
        raise RuntimeError("Could not reach GitHub: %s" % ex)
    try:                                          # GitHub's release list can lag behind (a new release missing for a while): also ask for the newest one directly
        have = {d.get("id") for d in rels}
        extra = []
        hdr = {"Accept": "application/vnd.github+json", "User-Agent": "MOT-Studio-Render", **({"Authorization": "Bearer " + token} if token else {})}
        urls = [GH_API + "/repos/%s/releases/latest" % repo]
        cur = [int(x) for x in re.findall(r"\d+", vtext(app_version() or base))] if (app_version() or base) else []
        if len(cur) >= 3:
            urls += [GH_API + "/repos/%s/releases/tags/v%d.%d.%d" % (repo, cur[0], cur[1], cur[2] + k) for k in range(1, 7)]
        for u in urls:
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers=hdr), timeout=timeout) as r:
                    d = json.loads(r.read().decode("utf-8"))
                if d.get("id") not in have:
                    have.add(d.get("id"))
                    extra.append(d)
            except Exception:
                pass
        rels = list(rels) + extra
    except Exception:
        pass
    best_full, codes = None, []
    for d in rels:
        if d.get("draft"):
            continue
        v = tuple(int(x) for x in re.findall(r"\d+", str(d.get("tag_name", ""))))
        if not v:
            continue
        notes = (d.get("body") or "").strip()
        for a in d.get("assets", []):
            nm = str(a.get("name", "")).lower()
            rec = {"ver": v, "tag": d.get("tag_name", ""), "name": a["name"], "asset_id": a.get("browser_download_url") if a.get("web") else a["id"], "size": a.get("size", 0), "notes": notes}
            if nm.endswith("_setup.exe") and (best_full is None or v > best_full["ver"]):
                best_full = dict(rec, kind="full")
            elif nm.endswith(".zip") and "_code_" in nm:
                mb = re.search(r"_b(\d+(?:\.\d+)+)\.zip$", nm) or re.search(r"base=([0-9.]+)", notes)        # a release can carry one quick update per installer it fits (…_b1.86.547.zip)
                rec["base"] = tuple(int(x) for x in re.findall(r"\d+", mb.group(1))) if mb else ()
                codes.append(dict(rec, kind="code"))
    mine = [c for c in codes if base and c["base"] == base and c["ver"] > base]
    best_code = max(mine, key=lambda c: c["ver"]) if mine else None
    newest = max(codes, key=lambda c: c["ver"]) if codes else None
    LAST_CHECK.clear()
    LAST_CHECK.update(installer=base, full=(best_full or {}).get("ver"), quick=(best_code or {}).get("ver"), newest_quick=(newest or {}).get("ver"), newest_quick_for=(newest or {}).get("base"))
    code_ok = bool(best_code)
    if code_ok and (not best_full or best_code["ver"] > best_full["ver"]):
        return best_code
    if best_full:
        # a full release can carry a quick variant for this installer: offer both, the full one first
        alt = best_code if code_ok and best_code["ver"] >= best_full["ver"] else None
        return dict(best_full, alt=alt) if alt else best_full
    raise RuntimeError("The latest release has no installer file.")


LAST_CHECK = {}                                   # what the last update check saw (shown in the messages and written to the update log)


def _parallel_download(url, dest, total, progress=None, workers=32, block=2 << 20, tries=4):
    """Download url into dest with several connections, in 4 MB pieces (HTTP Range). Raises when the server does not play along."""
    import threading
    pieces = [(s, min(s + block, total) - 1) for s in range(0, total, block)]
    lock = threading.Lock()
    state = {"got": 0, "err": None, "stop": False, "i": 0}
    with open(dest, "wb") as f:
        f.truncate(total)

    def work():
        with open(dest, "r+b") as f:
            while True:
                with lock:
                    if state["err"] or state["stop"] or state["i"] >= len(pieces):
                        return
                    a, b = pieces[state["i"]]
                    state["i"] += 1
                for k in range(tries):
                    try:
                        req = urllib.request.Request(url, headers={"User-Agent": "MOT-Studio-Render", "Range": "bytes=%d-%d" % (a, b)})
                        with urllib.request.urlopen(req, timeout=60) as r:
                            if r.status != 206:
                                raise RuntimeError("The server does not allow partial downloads.")
                            data = r.read()
                        if len(data) != b - a + 1:
                            raise RuntimeError("Short piece.")
                        f.seek(a)
                        f.write(data)
                        break
                    except Exception as ex:
                        if k == tries - 1:
                            with lock:
                                state["err"] = ex
                            return
                with lock:
                    state["got"] += len(data)
                    g = state["got"]
                if progress and progress(g, total) is False:
                    with lock:
                        state["stop"] = True
                    return
    ths = [threading.Thread(target=work, daemon=True) for _ in range(min(workers, len(pieces)))]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    if state["stop"]:
        raise RuntimeError("Cancelled.")
    if state["err"]:
        raise state["err"]
    if state["got"] != total:
        raise RuntimeError("The download is incomplete.")


def gh_download_asset(repo, token, asset_id, dest, progress=None, timeout=60):
    """Download a release file of a private repository. The signed link GitHub redirects to must not receive the token."""
    hdr = {"Accept": "application/octet-stream", "User-Agent": "MOT-Studio-Render", **({"Authorization": "Bearer " + token} if token else {})}
    url = GH_API + "/repos/%s/releases/assets/%s" % (repo, asset_id)
    if isinstance(asset_id, str) and asset_id.startswith("https://"):          # found through the web pages: a plain public link, no key
        url, hdr = asset_id, {"User-Agent": "MOT-Studio-Render"}
    op = urllib.request.build_opener(_NoRedirect)
    try:
        resp = op.open(urllib.request.Request(url, headers=hdr), timeout=timeout)
    except urllib.error.HTTPError as ex:
        if ex.code in (301, 302, 303, 307, 308) and ex.headers.get("Location"):
            resp = urllib.request.urlopen(urllib.request.Request(ex.headers["Location"], headers={"User-Agent": "MOT-Studio-Render"}), timeout=timeout)
        else:
            raise RuntimeError("Download refused (%s)." % ex.code)
    total = int(resp.headers.get("Content-Length") or 0)
    got = 0
    if total > (8 << 20) and "bytes" in str(resp.headers.get("Accept-Ranges", "bytes")).lower():
        try:                          # several connections at once: a single stream to GitHub is often much slower than the line allows
            url2 = resp.geturl()
            resp.close()
            _parallel_download(url2, dest, total, progress)
            return dest
        except RuntimeError as ex:
            if "Cancelled" in str(ex):
                raise
        except Exception:
            pass
        resp = urllib.request.urlopen(urllib.request.Request(url2, headers={"User-Agent": "MOT-Studio-Render"}), timeout=timeout)
    with open(dest, "wb") as f:
        while True:
            b = resp.read(1 << 20)
            if not b:
                break
            f.write(b)
            got += len(b)
            if progress:
                if progress(got, total) is False:
                    raise RuntimeError("Cancelled.")
    resp.close()
    return dest


class _GhThread(QThread):
    """Runs one GitHub call off the screen thread. kind 'check' -> result dict or error text; 'download' -> file path or error text."""
    done = Signal(object, str)
    prog = Signal(int, int)

    def __init__(self, kind, repo, token, asset_id=0, dest="", parent=None):
        super().__init__(parent)
        self.kind, self.repo, self.token, self.asset_id, self.dest = kind, repo, token, asset_id, dest
        self.stop = False

    def run(self):
        try:
            if self.kind == "check":
                self.done.emit(gh_latest_release(self.repo, self.token, base=installed_version()), "")
            else:
                gh_download_asset(self.repo, self.token, self.asset_id, self.dest,
                                  lambda g, t: (self.prog.emit(g, t), not self.stop)[1])
                self.done.emit(self.dest, "")
        except Exception as ex:
            self.done.emit(None, str(ex))

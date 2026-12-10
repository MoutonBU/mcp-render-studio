"""Projects: one named job (a client's house, a development) with its own workspace and its own credit total.

The first project, "Main project", keeps using the original workspace.json and credit_tally.json, so nothing already saved moves.
Every other project gets workspace_<id>.json and credit_tally_<id>.json beside them.
"""
import json
import os
import re
import time


class Projects:
    def __init__(self, data_dir, sfx="", kind=""):
        """kind="director": the Director's Cut's own list of project folders (its own file, its own Director files)."""
        self.dir = data_dir
        self.sfx = sfx
        self.kind = kind
        self.path = os.path.join(data_dir, "projects%s%s.json" % (("_" + kind) if kind else "", sfx))
        self.d = {"current": "main", "list": [{"id": "main", "name": "Main project", "client": "", "created": time.strftime("%Y-%m-%d")}]}
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d.get("list"), list) and d["list"]:
                self.d = d
        except Exception:
            pass
        if not any(p.get("id") == self.d.get("current") for p in self.d["list"]):
            self.d["current"] = self.d["list"][0]["id"]

    def save(self):
        try:
            os.makedirs(self.dir, exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.d, f, indent=1)
        except OSError:
            pass

    # ---- reading
    def all(self):
        return list(self.d["list"])

    def get(self, pid=None):
        pid = pid or self.d["current"]
        return next((p for p in self.d["list"] if p["id"] == pid), self.d["list"][0])

    def name(self, pid=None):
        return self.get(pid).get("name", "Project")

    def client(self, pid=None):
        return self.get(pid).get("client", "")

    def workspace(self, pid=None):
        pid = self.get(pid)["id"]
        if self.kind == "director":
            return os.path.join(self.dir, "workspace_director%s.json" % self.sfx if pid == "main" else "workspace_director_%s%s.json" % (pid, self.sfx))
        return os.path.join(self.dir, "workspace%s.json" % self.sfx if pid == "main" else "workspace_%s%s.json" % (pid, self.sfx))

    def tally_path(self, pid=None):
        pid = self.get(pid)["id"]
        return os.path.join(self.dir, "credit_tally%s.json" % ("" if pid == "main" else "_" + pid))

    def total(self, pid=None):
        try:
            with open(self.tally_path(pid), encoding="utf-8") as f:
                return float(json.load(f).get("total", 0.0))
        except Exception:
            return 0.0

    # ---- changing
    def add(self, name, client=""):
        name = (name or "").strip() or "New project"
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "project"
        pid, k = base, 2
        ids = {p["id"] for p in self.d["list"]}
        while pid in ids or pid == "main":
            pid = "%s-%d" % (base, k)
            k += 1
        self.d["list"].append({"id": pid, "name": name, "client": (client or "").strip(), "created": time.strftime("%Y-%m-%d")})
        self.save()
        return pid

    def edit(self, pid, name=None, client=None):
        p = self.get(pid)
        if name is not None and name.strip():
            p["name"] = name.strip()
        if client is not None:
            p["client"] = client.strip()
        self.save()

    def set_current(self, pid):
        if any(p["id"] == pid for p in self.d["list"]):
            self.d["current"] = pid
            self.save()

    def duplicate(self, src, name):
        """A new project that starts as a copy of src's workspace file (the credit total starts at zero). Returns the new id."""
        import shutil
        pid = self.add(name, self.client(src))
        try:
            a = self.workspace(src)
            if os.path.isfile(a):
                shutil.copyfile(a, self.workspace(pid))
        except OSError:
            pass
        return pid

    def remove(self, pid):
        """Takes a project off the list (its files stay on disk). The first one cannot be removed."""
        if pid == self.d["list"][0]["id"] or len(self.d["list"]) < 2:
            return False
        self.d["list"] = [x for x in self.d["list"] if x["id"] != pid]
        if self.d["current"] == pid:
            self.d["current"] = self.d["list"][0]["id"]
        self.save()
        return True

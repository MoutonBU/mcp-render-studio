"""Turns a ComfyUI workflow in the normal (editor) format into the API format the engine runs, using the engine's own node list (/object_info).
Used for the 3D generator: ComfyUI ships a ready TRELLIS.2 workflow with its templates; this turns it into something the program can run by itself, with switches set and
everything that is not needed (the other generator, preview nodes) left out."""
import copy
import json

WIDGET_TYPES = ("INT", "FLOAT", "STRING", "BOOLEAN", "COMBO", "COLOR", "LOAD_3D", "COMFY_DYNAMICCOMBO_V3")
SKIP = ("Note", "MarkdownNote", "Reroute", "PrimitiveNode")


def _spec_of(info, name):
    for sect in ("required", "optional"):
        d = (info.get("input") or {}).get(sect) or {}
        if name in d:
            return d[name]
    return None


def _is_widget(spec):
    if not spec:
        return False
    t = spec[0]
    return isinstance(t, list) or t in WIDGET_TYPES


def convert(ui, oi, set_bool=None, image_name=None, outputs=("Save3DAdvanced",)):
    """ui: workflow json (dict); oi: /object_info (dict). set_bool: {node title or id: bool} for Boolean switch nodes; image_name: put in every LoadImage.
    Returns the API workflow {id: {class_type, inputs}} containing only what the output nodes need."""
    nodes = {str(n["id"]): n for n in ui["nodes"]}
    links = {l[0]: l for l in ui["links"]}              # id -> [id, from_node, from_slot, to_node, to_slot, type]
    api = {}
    for nid, n in nodes.items():
        t = n["type"]
        if t in SKIP or t not in oi or n.get("mode", 0) in (2, 4):
            continue
        info = oi[t]
        order = []
        for sect in ("required", "optional"):
            order += [(k, sect) for k in (info.get("input_order") or {}).get(sect, list((info.get("input") or {}).get(sect, {}).keys()))]
        ui_in = {i["name"]: i for i in (n.get("inputs") or [])}
        wv = list(n.get("widgets_values") or []) if isinstance(n.get("widgets_values"), list) else []
        inputs = {}

        def take(name, spec, prefix=""):
            """Reads this widget's value from widgets_values (and, for a dynamic combo, the widgets of the option it picked)."""
            key = prefix + name
            val = wv.pop(0) if wv else None
            opts = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
            if opts.get("control_after_generate") and wv:
                wv.pop(0)
            li = ui_in.get(key)
            if li and li.get("link") is not None and li["link"] in links:
                lk = links[li["link"]]
                inputs[key] = [str(lk[1]), lk[2]]
            elif val is not None or not wv:
                inputs[key] = val
            if spec[0] == "COMFY_DYNAMICCOMBO_V3":
                pick = [o for o in opts.get("options", []) if o.get("key") == val]
                for sect in ("required", "optional"):
                    for sn, sp in ((pick[0].get("inputs") or {}).get(sect) or {}).items() if pick else []:
                        if _is_widget(sp):
                            take(sn, sp, key + ".")
        for name, _s in order:
            spec = _spec_of(info, name)
            if _is_widget(spec):
                take(name, spec)
            else:
                li = ui_in.get(name)
                if li and li.get("link") is not None and li["link"] in links:
                    lk = links[li["link"]]
                    inputs[name] = [str(lk[1]), lk[2]]
        for sect in ("required",):                          # inputs a newer engine added that the saved workflow does not know: their default
            for name, sp in ((info.get("input") or {}).get(sect) or {}).items():
                if name not in inputs and _is_widget(sp):
                    o = sp[1] if len(sp) > 1 and isinstance(sp[1], dict) else {}
                    if "default" in o:
                        inputs[name] = o["default"]
                    elif isinstance(sp[0], list) and sp[0]:
                        inputs[name] = sp[0][0]
        for name, li in ui_in.items():                    # inputs the node made up (the switch's on_false / on_true)
            if name not in inputs and li.get("link") is not None and li["link"] in links:
                lk = links[li["link"]]
                inputs[name] = [str(lk[1]), lk[2]]
        api[nid] = {"class_type": t, "inputs": inputs}
        if t == "LoadImage" and image_name:
            api[nid]["inputs"]["image"] = image_name
        if n.get("title"):
            api[nid]["_meta"] = {"title": n["title"]}
    # booleans the caller sets (by title) and the primitive booleans / switches that read them
    set_bool = set_bool or {}
    for nid, node in api.items():
        title = (node.get("_meta") or {}).get("title", "")
        if node["class_type"] == "PrimitiveBoolean" and (title in set_bool or nid in set_bool):
            node["inputs"]["value"] = bool(set_bool.get(title, set_bool.get(nid)))
    # fold the switches: a switch whose condition is known becomes a straight wire
    def const_bool(ref):
        if isinstance(ref, bool):
            return ref
        if isinstance(ref, list) and str(ref[0]) in api and api[str(ref[0])]["class_type"] == "PrimitiveBoolean":
            return bool(api[str(ref[0])]["inputs"].get("value"))
        return None
    changed = True
    while changed:
        changed = False
        for nid, node in list(api.items()):
            if node["class_type"] != "ComfySwitchNode":
                continue
            c = const_bool(node["inputs"].get("switch"))
            if c is None:
                continue
            pick = node["inputs"].get("on_true" if c else "on_false")
            for o in api.values():
                for k, v in list(o["inputs"].items()):
                    if isinstance(v, list) and len(v) == 2 and str(v[0]) == nid:
                        if pick is None:
                            o["inputs"].pop(k)
                        else:
                            o["inputs"][k] = list(pick)
            del api[nid]
            changed = True
    # keep only what the output nodes need
    need = set()
    stack = [nid for nid, n in api.items() if n["class_type"] in outputs]
    if not stack:
        raise RuntimeError("The workflow has no %s node." % "/".join(outputs))
    while stack:
        i = stack.pop()
        if i in need or i not in api:
            continue
        need.add(i)
        for v in api[i]["inputs"].values():
            if isinstance(v, list) and len(v) == 2 and isinstance(v[0], (str, int)):
                stack.append(str(v[0]))
    out = {i: api[i] for i in api if i in need}
    return out


def check(api, oi):
    """Plain-language problems in an API workflow: unknown nodes, dangling links, missing required inputs."""
    bad = []
    for nid, n in api.items():
        t = n["class_type"]
        if t not in oi:
            bad.append("node %s: %s is not in this engine" % (nid, t))
            continue
        req = list(((oi[t].get("input") or {}).get("required") or {}).keys())
        for k in req:
            if k not in n["inputs"]:
                bad.append("node %s %s: missing input %s" % (nid, t, k))
        for k, v in n["inputs"].items():
            if isinstance(v, list) and len(v) == 2 and str(v[0]) not in api:
                bad.append("node %s %s: input %s points at a missing node %s" % (nid, t, k, v[0]))
    return bad

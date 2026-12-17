"""Director's Cut H3 draft and final sampling policies."""
from typing import NamedTuple


class Profile(NamedTuple):
    name: str
    preview: int
    final: int
    sigmas: str

    def dimensions(self, width, height):
        # Round independently on H3's 32-pixel grid, preserving portrait orientation.
        def size(short):
            return tuple(max(32, round(v * short / min(width, height) / 32) * 32)
                         for v in (width, height))
        return size(self.preview), size(self.final)

    @property
    def description(self):
        return f"{self.preview}p → {self.final}p · Dual stage · Sharp LMS"


PROFILES = (
    Profile("Fast", 480, 720, "0.3158, 0.0000"),
    Profile("Balanced", 540, 1080, "0.6316, 0.3158, 0.0000"),
    Profile("Ultra Detail", 720, 1080, "0.6316, 0.4211, 0.2105, 0.0000"),
)


def apply(node, profile):
    node.res.setCurrentIndex(0 if profile.final == 720 else 3)
    node.draft.setCurrentIndex(3)
    node.upk.setCurrentIndex(2)
    node.h3_profile_name = profile.name


def current(node):
    if node.draft.currentIndex() != 3 or node.upk.currentIndex() != 2:
        return None
    return next((p for p in PROFILES if p.name == getattr(node, "h3_profile_name", None)
                 and node.res.currentIndex() == (0 if p.final == 720 else 3)), None)


def refine(workflow, profile, low, high):
    import video_workflows as vw
    graph = vw.h3_dual(workflow, *low, *high, up2d=2)
    # Modify only the new refinement scheduler, never the LoRA's original curve.
    added = [v for k, v in graph.items() if k not in workflow and v["class_type"] == "ManualSigmas"]
    if len(added) != 1:
        raise ValueError("This H3 workflow cannot run dual stage. Select an H3 reference workflow.")
    added[0]["inputs"]["sigmas"] = profile.sigmas
    return graph


def guided(prompt):
    direction = ("Follow the specified camera path and timing. Within each shot maintain continuous "
                 "perspective, smooth changes in speed and consistent screen direction unless directed otherwise. "
                 "Keep surface texture attached to the moving subject and surroundings. Preserve fine patterns, "
                 "natural focus and motion blur without edge halos or flickering detail.")
    if direction in prompt:
        return prompt
    for field in ("overall_soundscape:", "background_music:"):
        pos = prompt.find("\n"+field)
        if pos>=0:
            return prompt[:pos].rstrip()+"\n"+direction+"\n"+prompt[pos:]
    return prompt.rstrip()+"\n"+direction

def line_stage(workflow, low, high, manual_steps=0):
    """Spend more of the draft budget on spatial samples for ribbed materials."""
    import re
    if min(high)<960 or min(low)>=736:
        return low
    nodes = [n for n in workflow.values() if isinstance(n,dict)]
    if not any(n.get("class_type")=="MiniMaxH3ReferenceToVideo" for n in nodes):
        return low
    # Only shorten the automatic schedule for this specific four-step adapter.
    # Preserve custom schedules, manual overrides and other base models.
    adapters = [n["inputs"].get("lora_name","") for n in nodes if n.get("class_type")=="LoraLoaderModelOnly"]
    schedules = [n["inputs"] for n in nodes if n.get("class_type")=="BasicScheduler"]
    if (not manual_steps and len(schedules)==1 and len(adapters)==1 and
            re.search(r"minimax_h3_ref2v_lightx2v_turbo_4step(?:_|\.)",adapters[0],re.I)
            and schedules[0].get("steps")==8 and schedules[0].get("scheduler")=="beta"):
        schedules[0].update(steps=4,scheduler="simple")
        return tuple(round(v*2/3/32)*32 for v in high)
    return low

def line_final(workflow,low,high):
    """Condition the second pass at frame zero, never composite reference pixels."""
    import video_workflows as vw
    graph = vw.h3_dual(workflow,*low,*high,up2d=0)
    new = {k:v for k,v in graph.items() if k not in workflow}
    cond = next((k for k,n in new.items() if n["class_type"]=="MiniMaxH3ReferenceToVideo"),None)
    if cond is None:
        return graph
    inputs = graph[cond]["inputs"]
    image = inputs.get("ref_images.ref_image_0")
    guides = [n["inputs"] for n in new.values() if n["class_type"]=="BasicGuider"
              and n["inputs"].get("conditioning")==[cond,0]]
    samples = [n["inputs"] for n in new.values() if n["class_type"]=="SamplerCustomAdvanced"]
    if not image or len(guides)!=1 or len(samples)!=1 or not inputs.get("vae"):
        return graph
    sampler = samples[0]
    guide = str(1+max(int(k) for k in graph if k.isdigit()))
    graph[guide] = {"class_type":"MiniMaxH3AddGuide","inputs":dict(
        positive=[cond,0],vae=inputs["vae"],latent=sampler["latent_image"],image=image,frame_idx=0)}
    guides[0]["conditioning"] = [guide,0]
    graph[sampler["sigmas"][0]]["inputs"]["sigmas"] = "0.8000, 0.3158, 0.0000"
    return graph


V2_NODE = "MOT_H3RefinementV2"


def install_v2(folder):
    """Install only in Studio's managed engine before launching it."""
    import os
    import tempfile
    from pathlib import Path
    root = Path(folder)
    if not (root / "main.py").is_file():
        root /= "ComfyUI"
    target = root / "custom_nodes" / "mot_h3_v2.py"
    try:
        data = Path(__file__).with_name(target.name).read_bytes()
        if target.exists():
            old = target.read_bytes()
            if old == data:
                return True
            if not old.startswith(b'"""MOT Studio H3 Generation V2.'):
                return False
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
            tmp.write(data)
        try:
            os.replace(tmp.name, target)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        return True
    except OSError:
        return False


def supports_v2(client):
    import json
    try:
        with client._req("/object_info/" + V2_NODE, timeout=2) as response:
            return V2_NODE in json.load(response)
    except (OSError, ValueError, TypeError):
        return False


def adaptive(graph, original_ids, scores=None, lines=False):
    """Route only Studio's new second sampler through the latent analyser."""
    import video_workflows as vw
    added = {k:n for k,n in graph.items() if k not in original_ids}
    samplers = [n["inputs"] for n in added.values() if n["class_type"]=="SamplerCustomAdvanced"]
    if len(samplers)!=1:
        return False
    sampler = samplers[0]
    base = sampler["sigmas"]
    if added.get(base[0],{}).get("class_type")!="ManualSigmas":
        return False
    up = added.get(sampler["latent_image"][0],{})
    if up.get("class_type") not in ("MiniMaxH3LatentUpscaleWithModel",vw.UP2D_NODE):
        return False
    draft = up["inputs"].get("samples") or up["inputs"].get("latent")
    if not draft or draft[0] not in original_ids or graph[draft[0]]["class_type"]!="SamplerCustomAdvanced":
        return False
    def score(key):
        value = (scores or {}).get(key)
        return int(value) if isinstance(value,(int,float)) and 0<=value<=100 else -1
    key = str(max(int(k) for k in graph if k.isdigit())+1)
    graph[key] = {"class_type":V2_NODE,"inputs":dict(draft=draft,base=base,
                  detail=score("detail"),motion=score("motion"),lines=bool(lines))}
    sampler["sigmas"] = [key,0]
    return True

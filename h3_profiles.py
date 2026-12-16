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

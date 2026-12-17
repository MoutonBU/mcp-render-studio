"""MOT Studio H3 Generation V2. Loaded by the local ComfyUI engine."""
import logging


def choose_curve(base, movement, detail, motion, lines):
    """Bound the noise change and preserve the selected profile's step count."""
    if lines:
        # The high first sigma is important for rebuilding regular rib spacing.
        # Only temper the last correction on unstable footage.
        return [base[0],.28 if movement>.55 or 0<=motion<65 else .30,0.]
    if movement>.55 or 0<=motion<65:
        factor = .88
    elif detail>=80 and motion>=75:
        factor = .91
    elif 0<=detail<42 and motion>=80:
        factor = 1.045
    elif movement<.16:
        factor = .96
    else:
        factor = 1.
    return [min(.80,v*factor) for v in base]


class H3Refinement:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{"draft":("LATENT",),"base":("SIGMAS",),
                "detail":("INT",{"default":-1,"min":-1,"max":100}),
                "motion":("INT",{"default":-1,"min":-1,"max":100}),
                "lines":("BOOLEAN",{"default":False})}}

    RETURN_TYPES = ("SIGMAS",)
    FUNCTION = "refine"
    CATEGORY = "MOT Studio/video"

    def refine(self,draft,base,detail,motion,lines):
        import torch
        samples = draft["samples"]
        # H3 bundles video and audio. Never measure or modify audio.
        video = samples.tensors[0] if getattr(samples,"is_nested",False) else samples
        if video.ndim!=5 or video.shape[2]<3 or (lines and len(base)!=3):
            return (base,)
        # A bounded strided sample avoids decoding RGB or copying the entire clip.
        # The first temporal token is a different length. Compare interior tokens.
        sample = video[0,:,1:17,::4,::4].float()
        if not sample.numel():
            return (base,)
        with torch.no_grad():
            delta = sample.diff(dim=1).abs().mean()
            contrast = sample.std(dim=(1,2,3),unbiased=False).mean()
            movement = (delta/contrast.clamp_min(1.e-5)).item()
        if not 0<=movement<10 or contrast.item()<1.e-5:
            return (base,)
        curve = choose_curve(base.tolist(),movement,detail,motion,lines)
        logging.info("MOT H3 V2: latent change %.3f, detail %d, motion %d, lines %s, curve %s",
                     movement,detail,motion,lines,curve)
        return (base.new_tensor(curve),)


NODE_CLASS_MAPPINGS = {"MOT_H3RefinementV2":H3Refinement}
NODE_DISPLAY_NAME_MAPPINGS = {"MOT_H3RefinementV2":"MOT H3 Generation V2"}

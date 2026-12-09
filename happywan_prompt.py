"""HappyWan prompt writer: you type what should happen in plain words; this turns it into the HappyWan / Seedance 2.5 multi-shot prompt (the 'HappyWan Prompt Engine').

The writing assistant (a cloud writer reads the whole engine; a local model reads a short version) only writes the creative parts: characters, props, locations, the continuity locks and the shots.
The program builds everything strict itself: the section order, the blank lines, the fixed AUDIO block, the Style line word for word, the time stamps (they always add up to the clip length)
and the 7,500 character limit, so the format is right every time, even when a small model writes the words."""
import re

import happywan_engine

LIMIT = 7500
AUDIO = "Diegetic sound only — realistic, high-fidelity foley and natural ambience. No music, no score, no soundtrack."

STYLE = {
    "standard": "Style: Live-action feature film, photographed for real on a 35mm-format digital cinema camera with anamorphic lenses: oval bokeh, gentle horizontal flares from bright practical lights, slightly soft frame edges. Handheld camera with organic, documentary-style operating: pronounced natural shake, small late reframes and breathing movement. Real locations with tactile, lived-in surfaces, real weather and atmosphere. Natural, true-to-life skin texture and real physical motion with weight and momentum, natural motion blur. A restrained, naturalistic grade with deep but not crushed blacks, fine film grain and soft halation around highlights.",
    "large-format": "Style: Large-format epic film look. A 65mm-format camera with clean spherical lenses: vast, crisp wide shots, shallow depth of field on close-ups, very fine grain, rich natural colour and wide dynamic range. Natural skin texture and real physical motion.",
    "16mm": "Style: Gritty 16mm film look. Heavy, visible film grain, a soft image with slight gate weave, lifted blacks and a muted, earthy palette. Natural skin texture and real physical motion.",
    "noir": "Style: Neo-noir film look. Hard pools of light against deep shadow, high contrast, wet reflective surfaces, saturated accents from practical lights, crisp blacks, fine grain. Natural skin texture and real physical motion.",
    "period": "Style: Naturalistic period drama film look. Spherical lenses, soft window light with gentle falloff, fine grain, a warm, muted, low-contrast palette. Natural skin texture and real physical motion.",
    "scifi": "Style: Cool sci-fi thriller film look. A clean digital cinema image with sharp detail, a clinical steel-blue and teal grade with one warm accent, controlled highlights and symmetrical framing. Natural skin texture and real physical motion.",
    "golden": "Style: Golden-hour drama film look. Low, warm backlight with the sun flaring into the lens, soft atmospheric haze, warm highlights, rich skin tones and fine grain. Natural skin texture and real physical motion.",
    "docu": "Style: Handheld docu-drama film look. Natural available light, mild grain, mixed colour temperatures left uncorrected, operator-led framing with small late reframes and occasional rack focus. Natural skin texture and real physical motion.",
    "70s": "Style: 1970s 35mm film look. Warm, grainy film stock with soft contrast, zoom-lens softness, gentle halation, an amber and brown palette and faded blacks. Natural skin texture and real physical motion.",
    "3d": "Style: Stylised 3D feature animation with appealing, exaggerated character designs, expressive faces and large, readable eyes. Soft, believable skin and richly textured materials: {mat}. Dramatic volumetric light and rich saturated colour with strong value contrast. Snappy, weighty character animation with clear anticipation, squash and stretch and follow-through, dynamic camera moves and motion blur on fast action.",
    "plush": "Style: Stylised 3D storybook animation with chunky, rounded, appealing character designs. Every surface is soft and tactile: fuzzy felt and plush fabrics with visible fibres, knitted textures and stitched seams. Warm, gentle light, a warm earthy palette and soft shadows. Gentle, bouncy character animation with clear, readable poses.",
    "anime": "Style: 1980s Japanese anime, traditional 2D hand-drawn cel animation. Intricately hand-painted gouache backgrounds with rich environmental detail, visible brushwork, surface imperfections and tactile material textures. Depth constructed through layered 2D artwork, atmospheric perspective, tonal separation and multi-plane parallax. Foreground elements feature crisp, detailed ink work, while distant elements become progressively simpler. Hand-drawn effects animation with individually illustrated smoke, dust, fire, sparks, debris and environmental movement. Animation on twos. Authentic photographed animation cel finish, analogue 35mm film grain.",
    "clay": "Style: Claymation stop-motion animation. Characters and props are hand-sculpted plasticine with visible thumbprints, tool marks and slight wobbles in shape; miniature handmade sets of card, wood and fabric. Warm practical studio lighting with soft shadows and shallow miniature depth of field. Slightly stepped, handmade motion with tiny shifts in the clay between frames.",
    "felt": "Style: Needle-felt stop-motion animation. Every character and prop is made of soft, fuzzy felted wool with visible fibres and stray wisps; miniature handmade sets. Soft, warm studio lighting and shallow miniature depth of field. Gently stepped, handmade motion with fibres shifting slightly between frames.",
    "lowpoly": "Style: Low-poly 3D animation. Every character, prop and environment is built from clean, faceted geometric shapes with flat-shaded colour on each face and crisp edges. Simple, bold lighting and a limited, harmonious palette. Smooth, clean, slightly snappy animation.",
    "vector": "Style: Flat vector 2D animation. Clean geometric shapes, flat colour fills with no texture, simple shadow shapes and minimal detail. A bold, limited palette. Every plane completely sharp, depth shown by overlapping flat layers moving at different speeds. Smooth, bouncy, snappy motion with clear poses.",
    "chibi": "Style: Chibi animation. Tiny, cute characters about two heads tall with oversized heads, big simple eyes and small bodies; bright, cheerful colour and soft, clean shading. Exaggerated, bouncy, comedic animation with big reactions.",
    "watercolour": "Style: Hand-painted watercolour storybook animation. Soft, translucent watercolour washes that bleed at the edges, visible paper texture and loose, expressive ink lines. Gentle, airy light and a soft, muted palette. Every plane sharp, depth shown by paler, simpler washes in the distance. Gentle animation on twos.",
}
FLASHBACK = " The whole video is a hazy flashback memory: a heavy diffusion filter, overexposed, blown-out light, and strong halation that creates a soft, milky white glow around every silhouette and bright edge, a desaturated pastel colour grade with lifted, pale shadows, and a hazy white vignette fading in around all the edges of the frame."
LOOKS = "standard (default), large-format, 16mm, noir, period, scifi, golden, docu, 70s, 3d, plush, anime, clay, felt, lowpoly, vector, chibi, watercolour"

INSTRUCTIONS = """You write the creative parts of a HappyWan / Seedance 2.5 multi-shot video prompt, following the HappyWan Prompt Engine. The user types a few plain words (they may be spoken, misspelled or in Afrikaans).
Write in English; keep every line of dialogue the user supplied word for word. The program builds the fixed parts itself (section order, the AUDIO block, the Style line, the time stamps), so you write ONLY these fields,
each starting on its own line with its label, and nothing else:

LOOK: one word from this list: """ + LOOKS + """. Use standard unless the user asked for another look or style (a cartoon, anime, claymation, a 1970s film...).
FLASHBACK: yes only if the user wants a hazy flashback memory, otherwise no.
MATERIALS: only for look 3d: two key materials of the scene, like "weathered leather and wet scales". Otherwise leave it as: none
CHARACTERS: one line per person or creature that appears. Who they are, age, build, clothing and its condition, the three features that make them recognisable, their behaviour rules ("He never speaks"), and in which shots they appear.
 Name everyone once and use that name everywhere. Write: none, if nobody appears.
PROPS: one line per important prop: what it is, "There is only one X in the whole video", who holds it in which shots. Write: none, if there are no important props.
LOCATIONS: one line per location: real-looking, time of day, weather, real objects with wear, and "No logos or lettering anywhere".
LOCKS: ONE paragraph of continuity locks: time of day and the one key light (direction, colour), weather in every shot, screen direction, wardrobe by shot, props by shot, camera feel by shot number
 (which shots are handheld, which are locked off), every spoken line by shot with delivery and accent, all other sounds, "No blood, no gore" when there is violence, "No logos or lettering anywhere".
SHOTS: one shot per line, each starting with [MM:SS - MM:SS] and together filling exactly the length of the video. Each shot: shot size, angle, camera rig and move, then ONE key action. Vary the framing from shot to shot.

Rules:
- Content and look are separate: describe what is in the scene, never the film look (the program adds the Style line). Never name a film, studio, director or existing character. No polish words (8k, masterpiece, hyper-detailed, ultra-realistic, perfect, render, CGI).
- Keep every fact the user gave. Add only what the shots need to look real: the scene, people and props stay true to what the user (and any attached picture) shows. Do not invent a long story: if the user asked for one simple move or moment, write a few calm shots of it.
- Real light only: every light has a source in the scene. Show emotion by features and small actions, not adjectives ("brows drawn together, eyes narrowed, mouth flat").
- Real rigs for the camera: handheld (default), locked off for stillness and held reveals, dolly push-in and pull-out, steadicam follow, crane rise, drone only for open ground. Whenever the user asks for a camera move (move in slowly, pan, orbit) it is the main action of the shot: describe it with direction and speed and what it ends on.
- Describe actions by their visible end state, with real weight. Number complex beats (First... Then... Finally...). Everything that acts must be in frame or visibly enter from a named edge. Dialogue: one line per shot, in quotes, with who says it, how, and the accent.
- Shots last 2 to 5 seconds (slow motion 3 to 5). Quiet scenes: few long shots; action: many short ones, one slow-motion money shot. A short plain request (one camera move, one person walking in) gets only a few shots.
- Lettering magnets (signs, screens, number plates, packaging, uniforms) get banned by name unless the user wants a word on them.
- Give each character a short visual tag if two look alike, and restate it in risky shots. Background people never look into the lens.
- Violence stays off screen or below frame, with no blood. Music is never written: the program adds a no-music line.
- A line that begins "Avoid" lists what must stay out: turn each item into a ban in LOCKS."""

LOCAL_EXTRA = """

Example. User words: "Jack fills his old car at an empty petrol station at night in the rain, the lights flicker, a fox crosses." (15 seconds)
LOOK: standard
FLASHBACK: no
MATERIALS: none
CHARACTERS: Jack: a man in his mid-thirties with a long, full, plain brown beard, thin gold wire-frame glasses and a grey cap worn backwards, an open dark green waxed jacket over an off-white tee, baggy blue jeans and dark trainers. He is the only person in the video and he never speaks.
The fox: a lean, rain-soaked red fox with a white-tipped tail. It appears only in shots 3 and 5.
PROPS: The car: an old, dented, unbadged silver hatchback with no visible number plate.
The nozzle: a petrol pump nozzle on a black rubber hose. There is only one nozzle in the whole video; Jack holds it in the fuel filler with his right hand in shots 1 to 4 and hangs it back on the pump in shot 5.
LOCATIONS: The forecourt: a small, empty petrol station at night in heavy rain, a canopy lit by flat white fluorescent tubes, plain pumps, wet tarmac mirroring the lights, a dark road and hedgerow beyond the light. No signs, logos, prices or lettering anywhere.
LOCKS: Night. Heavy, steady rain falls beyond the canopy edge in every shot; under the canopy the ground is wet but no rain falls, and Jack's breath mists. The only key light is the flat white fluorescent canopy light from above. In shot 2 the canopy lights flicker off twice and return steady; they never flicker again. The fox always moves from the right of frame toward the left. Jack's cap is worn backwards in every shot. Shots 1, 2 and 5 are handheld with gentle shake; shots 3 and 4 are locked off and almost still. The only sounds are rain on the canopy roof, the hum of the pump, the buzz of the tubes and Jack's breathing. No logos or lettering anywhere.
SHOTS:
[00:00 - 00:04] Wide shot, handheld at shoulder height from the far side of the pump island. Jack stands beside the car holding the nozzle in the fuel filler with his right hand, his left hand in his jacket pocket, his breath misting.
[00:04 - 00:07] Medium close-up on Jack, slight low angle, the canopy lights above him in frame. The tubes buzz and flicker off twice, then return steady. He glances up at them, brows drawn together, then back down at the nozzle.
[00:07 - 00:10] Wide shot, locked off at ground level behind the pump island. At the edge of the light on the right of frame, the fox steps out of the hedgerow onto the forecourt and stops, ears up, looking toward Jack.
[00:10 - 00:13] Close-up on Jack, locked off. He notices the fox and goes completely still, then the corner of his mouth lifts into a small, quiet smile.
[00:13 - 00:15] Medium wide shot, handheld. The pump clicks off. Jack hangs the nozzle back on the pump; behind him the fox trots toward the left of frame and slips into the dark hedgerow."""

_LABELS = ("LOOK", "FLASHBACK", "MATERIALS", "CHARACTERS", "PROPS", "LOCATIONS", "LOCKS", "SHOTS")
_NONE = re.compile(r"^\s*(none|n/?a|no one|nothing)\.?\s*$", re.I)


def already_formatted(text):
    t = text or ""
    return "CAST & WORLD" in t and "CONTINUITY LOCKS" in t


def is_target(spec):
    """True for the models that get this format by themselves: HappyWan and HappyWan Prime (the Seedance models are left as they are)."""
    sp = spec or {}
    return sp.get("fam") == "happywan" or "happywan" in str(sp.get("id", "")).lower()


def system_for(local):
    if local:
        return INSTRUCTIONS + LOCAL_EXTRA
    return INSTRUCTIONS + "\n\n=== THE FULL HAPPYWAN PROMPT ENGINE, for reference (the program assembles the section order, AUDIO and Style lines; you write the fields above) ===\n\n" + happywan_engine.TEXT


def brief(text, secs, mode, n_pics=0, seen=0, shots_hint=None):
    """The message the writing assistant gets. mode: 'text' (no pictures), 'start' (a start / end picture) or 'ref' (reference pictures)."""
    s = int(round(secs))
    lo, hi = max(1, round(s / 5.0)), max(2, round(s / 2.5))
    lines = ["Length of the video: exactly %d seconds. The shots must fill it (a request this short needs about %d to %d shots)." % (s, lo, hi)]
    if shots_hint:
        lines.append(shots_hint)
    if mode == "ref" and n_pics:
        lines.append("%d reference picture(s) are attached to the video as @[Image 1](image_1) to @[Image %d](image_%d), in that order. In the brief, \"picture N\" means @[Image N](image_N). "
                     "Introduce each picture ONCE, in CHARACTERS, PROPS or LOCATIONS, with its tag, like: @[Image 1](image_1) is Jack: ... After that use the plain name only. Say in each entry which shots it appears in." % (n_pics, n_pics, n_pics))
    elif mode == "start":
        lines.append("A start picture is attached: shot 1 begins exactly as that picture looks. Do not re-invent what is in it. The tag format is not used; refer to it as \"the start picture\".")
    if seen:
        lines.append("The picture(s) are attached for you to LOOK AT FIRST: what they show (building, people, materials, light) is what the video is about. Describe exactly that and never invent a different subject.")
    lines.append("What the user typed:\n" + (text or "").strip())
    return "\n".join(lines)


def parse(reply):
    """-> dict of field -> text. Labels may be wrapped in ** or markdown headers."""
    out, cur = {}, None
    for raw in str(reply or "").splitlines():
        line = raw.rstrip()
        m = re.match(r"^\W*(%s)\W*\s*:\s*(.*)$" % "|".join(_LABELS), line.strip(), re.I)
        if m and m.group(1).upper() in _LABELS:
            cur = m.group(1).upper()
            out[cur] = m.group(2).strip()
        elif cur and line.strip() and not line.strip().startswith("```"):
            out[cur] = (out[cur] + "\n" + line.strip()).strip()
    return out


def _shots(text):
    """The shot lines of the SHOTS field -> [(seconds, text)]. Time stamps the writer gave are only used as proportions."""
    out = []
    for ln in str(text or "").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        m = re.match(r"^\[?\s*(\d+):(\d{2})\s*[-–— to]+\s*(\d+):(\d{2})\s*\]?\s*(.*)$", ln)
        if m:
            a, b = int(m.group(1)) * 60 + int(m.group(2)), int(m.group(3)) * 60 + int(m.group(4))
            out.append((max(1, b - a), m.group(5).strip()))
        elif out:
            out[-1] = (out[-1][0], out[-1][1] + " " + ln)               # a continuation line belongs to the shot before it
        else:
            out.append((3, ln))
    return [(d, t) for d, t in out if t]


def _stamp(shots, secs):
    """Exact time stamps: the shot lengths the writer gave, scaled to fill the video, whole seconds, every shot at least 1 s."""
    secs = max(1, int(round(secs)))
    if not shots:
        return []
    while len(shots) > secs:                                          # more shots than seconds: join the shortest into its neighbour
        i = min(range(len(shots)), key=lambda k: shots[k][0])
        j = i - 1 if i else 1
        a, b = sorted((i, j))
        shots[a] = (shots[a][0] + shots[b][0], shots[a][1] + " " + shots[b][1])
        del shots[b]
    tot = float(sum(d for d, _t in shots)) or 1.0
    ends, acc = [], 0.0
    for k, (d, _t) in enumerate(shots):
        acc += d * secs / tot
        ends.append(secs if k == len(shots) - 1 else max(k + 1, min(secs - (len(shots) - 1 - k), int(round(acc)))))
    out, start = [], 0
    for e, (_d, t) in zip(ends, shots):
        e = max(e, start + 1)
        out.append("[%02d:%02d - %02d:%02d] %s" % (start // 60, start % 60, e // 60, e % 60, t))
        start = e
    return out


def _entries(text):
    if not text or _NONE.match(text):
        return ""
    lines = [re.sub(r"^\s*[-*•]\s*", "", ln).strip() for ln in text.splitlines() if ln.strip()]
    return "\n\n".join(lines)


def build(f, secs, mode, n_pics=0, plain=""):
    """The finished prompt from the writer's fields. plain = the user's own words, used only when the writer gave no shots."""
    look = (f.get("LOOK") or "standard").strip().lower().split()[0].strip(".,") if f.get("LOOK") else "standard"
    look = {"large": "large-format", "16": "16mm", "70": "70s", "1970s": "70s", "cartoon": "3d", "pixar": "3d", "claymation": "clay", "watercolor": "watercolour"}.get(look, look)
    style = STYLE.get(look) or STYLE["standard"]
    if "{mat}" in style:
        mat = (f.get("MATERIALS") or "").strip()
        style = style.replace("{mat}", mat if mat and not _NONE.match(mat) else "soft fabric, leather and weathered wood")
    if re.match(r"^\s*y", f.get("FLASHBACK") or "", re.I):
        style += FLASHBACK
    shots = _stamp(_shots(f.get("SHOTS")), secs) or _stamp([(secs, plain or "A static wide shot of the scene.")], secs)
    parts = ["CAST & WORLD", "CHARACTERS\n\n" + (_entries(f.get("CHARACTERS")) or "No people appear in the video.")]
    pr = _entries(f.get("PROPS"))
    if pr:
        parts.append("PROPS\n\n" + pr)
    lc = _entries(f.get("LOCATIONS"))
    if lc:
        parts.append("LOCATIONS\n\n" + lc)
    if mode == "start":
        parts.append("KEY FRAME\n\nThe attached start picture is the first frame of shot 1.")
    parts += ["AUDIO\n\n" + AUDIO, style,
              "CONTINUITY LOCKS\n\n" + re.sub(r"\s*\n\s*", " ", (f.get("LOCKS") or "The light, weather and wardrobe stay the same in every shot. No logos or lettering anywhere.").strip()),
              "SHOTS\n\n" + "\n\n".join(shots)]
    return "\n\n".join(parts)


def _complete(f):
    return bool(f.get("SHOTS")) and bool(f.get("LOCKS")) and len(_shots(f.get("SHOTS"))) >= 1


def write(chat, key, text, secs, mode="text", n_pics=0, progress=None, images=None):
    """Plain words in, finished HappyWan prompt out. chat(key, system, user, max_tokens, temperature, progress, images) is local_ai.Llm.chat.
    A local writer is asked again once when its answer lacks fields; a prompt over 7,500 characters is shortened by the writer, then trimmed."""
    images = images or []
    local = not str(key).startswith("cloud:")
    system = system_for(local)
    user = brief(text, secs, mode, n_pics, len(images))
    kw = dict(max_tokens=2600, temperature=0.4 if local else 0.5, progress=progress, images=images or None)
    f = parse(chat(key, system, user, **kw))
    if not _complete(f):
        if progress:
            progress("The writer's answer was incomplete: asking once more...")
        f2 = parse(chat(key, system, user + "\n\nYour last answer did not use the required labels or had no shots. Answer again with exactly the fields LOOK, FLASHBACK, MATERIALS, CHARACTERS, PROPS, LOCATIONS, LOCKS and SHOTS, each starting on its own line with its label.",
                        **dict(kw, temperature=0.3)))
        if _complete(f2) or len(f2.get("SHOTS", "")) > len(f.get("SHOTS", "")):
            f = f2
    out = build(f, secs, mode, n_pics, plain=text)
    for _ in range(2):
        if len(out) <= LIMIT:
            break
        if progress:
            progress("The prompt is %d characters; asking the writer to shorten it..." % len(out))
        f3 = parse(chat(key, system, user + "\n\nYour answer made a prompt of %d characters; the limit is %d. Write the same fields again about 25 percent shorter: fewer adjectives, shorter entries, the same shots and every requested beat." % (len(out), LIMIT),
                        **dict(kw, temperature=0.3)))
        if _complete(f3):
            f = f3
            out = build(f, secs, mode, n_pics, plain=text)
    if len(out) > LIMIT:                                              # last resort: each cast entry keeps its first two sentences
        for k in ("CHARACTERS", "PROPS", "LOCATIONS"):
            f[k] = "\n".join(" ".join(re.split(r"(?<=[.!?])\s+", ln)[:2]) for ln in (f.get(k) or "").splitlines())
        out = build(f, secs, mode, n_pics, plain=text)
    return out[:LIMIT] if len(out) > LIMIT else out

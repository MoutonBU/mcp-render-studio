"""MiniMax H3 prompt writer: you type what should happen in plain words; this turns it into the format H3 reads (the 'MiniMax H3 prompt' skill).

The writing assistant (the local Gemma / Qwen model) only writes the creative parts: the visual style, the shot description, the sound and the music.
The program builds everything strict around them itself (header lines, labels, the reference sections, retention lines, timestamps), so the format is right every time,
even when a small model writes the words."""
import re

GUIDE = """You write the creative parts of a MiniMax H3 video prompt. The user types a few plain words (they may be misspelled, spoken, or in Afrikaans). Write in English; keep any dialogue,
lyrics and on-screen text in their original language, and keep every line of dialogue the user supplied word for word.

If pictures are attached, LOOK AT THEM FIRST. The video is about what is in those pictures: describe exactly the building, objects, people, materials, surroundings, weather and light you can see,
and never invent a different subject, room or story. Everything you write must fit what the picture shows; add only the movement and the camera the user asked for.

Answer with EXACTLY these fields, each starting on its own line with its label, and nothing else:
SUBJECTS: (only when pictures are attached) one line per picture, like: 1: a two-storey contemporary house with a pergola, a glass balcony and a green lawn, seen from the garden at sunset
STYLE: one sentence of overall visual style and light (for example: realistic cinematic architectural film, soft overcast winter light).
SHOTS: the video described chronologically, in the exact order things happen, like a visual script. Write ONE shot (plain sentences) unless the user asks for cuts. If there are cuts, write the
 first shot without a marker and start each later shot on its own line as: [Shot 2] At 00:03.500, the camera cuts to ... (times strictly increasing and inside the length). Fewer, longer shots are better.
SOUND: 1 to 4 complete sentences of the sounds of the world (ambience, footsteps, wind, rain, objects, breathing), never dialogue. N/A only if the user wants silence.
MUSIC: a score only the audience hears: name instruments, tempo and how the volume moves. N/A when there should be none. Music a character can hear belongs in SHOTS instead.

Rules for SHOTS:
- Everything that acts must already be in frame, or visibly enter from a named edge, before it acts. Never open on an empty scene and then have the subject appear.
- Write actions as processes (preparation, trigger, movement, contact, reaction, aftermath), not labels. Do less rather than more: the action must fit the length in seconds. Add small real life: blinking,
  breathing, hair and fabric moving, weight shifts, background motion.
- Camera moves use only these official names, with direction, amplitude (small / large) and speed (slow / fast), and what it ends on: Zoom In, Zoom Out, Push In, Pull Out, Pan Left, Pan Right,
  Truck Left, Truck Right, Tilt Up, Tilt Down, Pedestal Up, Pedestal Down, Arc Shot, Tracking Shot, Static Shot, Shake Slightly, Shake Strongly, POV, Roll Clockwise, Roll Counterclockwise.
  (orbit = Arc Shot, swoop or rush in = Push In at fast speed, handheld = Shake Slightly, crane = Pedestal Up / Down.)
- Words for moving toward the subject (move toward, approach, dolly in, track in, truck in, trucking in, glide toward, drift closer, slowly closer) ALWAYS mean Push In. In this format Truck Left / Truck Right is
  sideways, never forward. Words for moving away (dolly out, back off, retreat) mean Pull Out. Keep the speed the user gave ("very slowly" = slow speed with small amplitude).
- When the user asks for a camera move, it is the main action: begin SHOTS with it and carry it through the WHOLE shot, one steady continuous move at the speed asked, from the first frame to the last, as a sentence like:
  "From the first frame to the last the camera performs one continuous Push In at slow speed with small amplitude toward the house, never stopping, never changing direction, ending closer on the front door."
  The scene itself stays still and true to the picture: the building, its shape, windows, roof, materials, plants and the light do not change, morph, melt or turn into something else; only small natural
  motion (leaves, grass, clouds, light flicker) moves. Do not add other camera moves, cuts or new objects the user did not ask for.
- Every effect has a cause and a physical consequence (snow that lands and settles, dust that falls, light that flickers on wet glass). Name the key light and how it falls on surfaces.
- Show emotion by small actions, not adjectives.
- Dialogue: give every speaking person an ID (S1), (S2) kept for the whole prompt. Describe who they are, their action and voice OUTSIDE the tag, and put only the language and the exact words
  inside the tag, like: The tired young woman with a quiet voice (S1) looks toward the door and says: <d>[English] I get off at the next station.</d>
  Voiceover: write 'says in an off-screen voiceover' and say that the visible lips stay closed.
- Acting for speaking people (so the voice is never flat or robotic): before each line say HOW it is delivered, in the voice description outside the tag: the feeling underneath (nervous, tender, tired, amused, annoyed, hopeful),
  the pace (hurried, hesitant, slow and weighed), the volume (whispered, low and warm, rising), and where the voice breaks, catches, trails off or lifts. Give each person a distinct voice (age, pitch, accent, warmth).
  Add the body that carries the feeling at the same moment: eyes dropping or searching, a swallow, a breath before the line, a small smile that arrives late, hands fidgeting, a slight lean in or away, a pause with a held look.
  Let lines overlap with natural behaviour: a short pause before the answer, a quick breath, a glance away mid-sentence. Never describe the voice as monotone, even or neutral, and never write the feeling as only an adjective: show it in the delivery and the body.
  When the user supplied the words, keep them exactly and add only the delivery; when they gave none and a person must speak, keep the line short and natural, the way people really talk.
- Text that is visible in the scene goes in double quotes exactly as given.
- No ad-copy words (premium, breathtaking, epic). Do not add jokes, glow effects or swelling music the user did not ask for.
- If the brief names references (<Picture N>, <Video N>, <Audio N>), you may mention those labels where their role applies, but do not define them: the program does."""

NEED = ("integrated_multimodal_description:", "subject_definitions:")


def already_formatted(text):
    t = text or ""
    return any(k in t for k in NEED)


def mmss(sec):
    sec = max(0.0, float(sec))
    return "%02d:%06.3f" % (int(sec // 60), sec - 60 * int(sec // 60))


def brief(text, secs, mode, n_pics=0, n_vids=0, n_auds=0, camera_ref=False, seen=0):
    """The message the writing assistant gets. seen = how many of the pictures are attached for it to look at."""
    lines = ["Length of the video: %.2f seconds (every time stamp must be inside it)." % secs]
    if seen:
        lines.append("%d picture(s) are attached, in the order <Picture 1>%s. Look at them and describe what is really in them." % (seen, ", <Picture 2>" if seen > 1 else ""))
    if mode == "image":
        lines.append("The video starts from the picture <Picture 1>, which is the first frame; describe how it comes alive: what moves, how the camera moves, how it ends.")
    elif mode == "ref":
        if n_pics:
            lines.append("Reference pictures: %s." % ", ".join("<Picture %d>" % (i + 1) for i in range(n_pics)))
        if n_vids:
            lines.append("Reference videos: %s." % ", ".join("<Video %d>" % (i + 1) for i in range(n_vids)))
        if n_auds:
            lines.append("Reference audio: %s. Each is the VOICE SAMPLE of a speaking person (<Audio 1> is the voice of (S1), <Audio 2> of (S2)): any spoken line is said in that voice, so give the speaker the ID (S1) and "
                         "keep the dialogue exactly as the user wrote it." % ", ".join("<Audio %d>" % (i + 1) for i in range(n_auds)))
    if (n_pics or mode == "image") and not seen:
        lines.append("You cannot see the pictures. Do NOT invent any subject, room, person or story: write only the movement, the camera and the light the user asked for, in general terms that fit any scene.")
    if camera_ref:
        lines.append("The camera movement is taken from <Video 1> by the program (do not describe the camera path yourself; say the camera follows the movement of <Video 1> and describe only what "
                     "happens in the scene: weather, people, light, small movements).")
    lines.append("What the user wants: " + (text.strip() or "a natural, gentle movement of the scene."))
    return "\n".join(lines)


def parse(reply):
    """STYLE / SHOTS / SOUND / MUSIC out of the assistant's reply (missing ones are empty)."""
    out = {"SUBJECTS": "", "STYLE": "", "SHOTS": "", "SOUND": "", "MUSIC": ""}
    cur = None
    for line in (reply or "").splitlines():
        m = re.match(r"\s*\**\s*(SUBJECTS|STYLE|SHOTS|SOUND|MUSIC)\s*\**\s*:\s*(.*)$", line, re.I)
        if m:
            cur = m.group(1).upper()
            out[cur] = m.group(2).strip()
        elif cur:
            out[cur] = (out[cur] + "\n" + line).strip()
    if not out["SHOTS"] and (reply or "").strip() and not any(out.values()):
        out["SHOTS"] = reply.strip()
    return {k: v.strip().strip('"') for k, v in out.items()}


def _shots(shots, lead):
    """Shot text with [Shot 1] in front (no time) and `lead` right after it; later shots keep their own markers."""
    s = shots.strip()
    s = re.sub(r"^\[Shot 1\]\s*", "", s)
    return "[Shot 1] " + (lead + " " if lead else "") + s


def _subject_lines(text):
    """{picture number: description} from the SUBJECTS field."""
    d = {}
    for line in (text or "").splitlines():
        m = re.match(r"\s*(?:<?Picture\s*)?(\d+)\s*>?\s*[:.)-]\s*(.+)$", line.strip(), re.I)
        if m:
            d[int(m.group(1))] = m.group(2).strip().rstrip(".")
    return d


def build(mode, f, secs, n_pics=0, n_vids=0, n_auds=0, camera_ref=False, first_frame=True):
    """Assembles the finished prompt. mode: 'text', 'image' or 'ref'. f = parse() result."""
    style = f.get("STYLE") or "Realistic cinematic style with natural light."
    shots = f.get("SHOTS") or "The scene stays steady while small natural movements bring it to life."
    sound = f.get("SOUND") or "Soft natural ambience of the place with quiet, gentle sounds of the movement in the scene."
    music = f.get("MUSIC") or "N/A"
    tail = "\n\noverall_soundscape: %s\n\nnon_diegetic_music: %s" % (sound, music)
    if mode == "text":
        return "integrated_multimodal_description: " + _shots(shots, style) + tail
    if mode == "image":
        head = "For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.\n\n"
        what1 = _subject_lines(f.get("SUBJECTS")).get(1)
        lead = (style + (" <Picture 1> shows %s." % what1 if what1 else "") + " Begin from the exact subject, style, composition, clothing, environment, lighting, objects and spatial relationships visible in <Picture 1>, all preserved.")
        return head + "integrated_multimodal_description: " + _shots(shots, lead) + tail
    # Full Reference Mode
    defs, ret, labels = [], [], []
    seen = _subject_lines(f.get("SUBJECTS"))
    for i in range(n_pics):
        sub = i + 1
        what = seen.get(i + 1)
        if camera_ref and i == 0:
            defs.append("<Subject 1> is the scene in <Picture 1>%s, preserving its building, materials, landscape, weather, light and composition exactly, and it is the first frame of the target video." % ((" (" + what + ")") if what else ""))
            ret.append("<Subject 1> (appears in [Shot 1]): fully_preserved - The scene, its building, materials, weather and light stay exactly as in <Picture 1> from the first frame on.")
        else:
            defs.append("<Subject %d> is %s in <Picture %d>, preserving its identity, shape, colours, materials and details." % (sub, ("the subject shown" if not what else what), i + 1))
            ret.append("<Subject %d> (appears in [Shot 1]): fully_preserved - Its identity, shape, colours and details stay consistent." % sub)
        labels.append("<Subject %d>" % sub)
    for j in range(n_vids):
        v = j + 1
        if camera_ref and j == 0:
            defs.append("<Video 1> provides only the camera trajectory: its movement path, speed, framing changes and timing. Its content, season, colours, people and objects are not reused.")
            ret.append("<Video 1> (camera trajectory and timing): reference - The camera path and pacing of <Video 1> guide the target video; nothing from its picture is copied.")
        else:
            defs.append("<Video %d> provides the body movement, shot timing and camera movement to follow." % v)
            ret.append("<Video %d> (movement and camera): reference - Its movement and timing guide the target video without editing the source video." % v)
    for k in range(n_auds):
        a = k + 1
        defs.append("<Audio %d> is the voice-timbre reference for the speaker (S%d): the speaker's voice, pitch, accent and manner of speaking follow this sample." % (a, a))
        ret.append("<Audio %d>: reference - Its vocal timbre guides the voice of (S%d) without copying the original audio signal." % (a, a))
    kinds = ["reference generation"]
    if n_auds:
        kinds.append("audio reference")
    subj = labels[0] if labels else "the scene"
    cam = (" following the camera trajectory referenced from <Video 1>" if (camera_ref and n_vids) else (" following the movement referenced from <Video 1>" if n_vids else ""))
    summary = "[%s] The target video, %.2f seconds long, shows %s%s." % (" + ".join(kinds), secs, subj, cam)
    lead = (style + " ")
    if camera_ref and n_pics:
        lead += "<Subject 1> is in frame from the first instant, exactly as in <Picture 1>. The camera follows the camera trajectory and timing referenced from <Video 1>, as one continuous shot with the same subject kept in frame."
    elif n_pics:
        lead += "%s is in frame from the first instant, its details consistent with the reference." % labels[0]
    desc = _shots(shots, lead.strip())
    if n_auds:                                           # the spoken lines say whose voice they use
        def _voice(m):
            k = int(m.group(2))
            return "%s using the voice timbre referenced from <Audio %d>%s" % (m.group(1), k if k <= n_auds else 1, m.group(3))
        desc = re.sub(r"(\(S(\d)\)[^<\n]*?\bsays(?: in an off-screen voiceover)?)(:\s*<d>)", _voice, desc)
    return ("subject_definitions:\n" + "\n".join(defs) + "\n\nsummary: " + summary + "\n\nretention_analysis:\n" + "\n".join(ret) + "\n\ndetailed_description: " + desc + tail)


def mode_for(is_ref, n_pics, n_vids, n_auds, camera_ref, needs_pic):
    if camera_ref or n_vids or n_auds:
        return "ref"
    if is_ref:
        return "ref" if n_pics else "text"
    return "image" if (needs_pic and n_pics) else "text"


EXAMPLE = """Example of a correct answer (for a brief like "slow push in on the house at sunset, birds, light wind", 5 seconds, one picture):
SUBJECTS: 1: a two-storey contemporary house with a pergola, a glass balcony and a green lawn, seen from the garden at sunset
STYLE: Realistic cinematic architectural film, warm low sunset light with long soft shadows.
SHOTS: From the first frame to the last the camera performs one continuous Push In at slow speed with small amplitude toward the house, never stopping, never changing direction, ending closer on the front door. The building, its roof, windows and timber stay exactly as they are; only the grass and the leaves of the nearby tree sway gently in the light wind, and two small birds cross the sky from the left edge of the frame.
SOUND: A soft steady breeze in the grass and leaves, distant birdsong, and a faint rustle of the pergola timber.
MUSIC: N/A
Now answer the real brief below in exactly the same way."""

# camera words that mean one of MiniMax's official moves (only changed in sentences that talk about the camera)
_VERB = r"(?:dolly(?:ing)?|dollies|track(?:s|ing)?|truck(?:s|ing)?|push(?:es|ing)?|glid(?:e|es|ing)|drift(?:s|ing)?|mov(?:e|es|ing)|zoom(?:s|ing)?|approach(?:es|ing)?|creep(?:s|ing)?)"
_VERB_OUT = r"(?:dolly(?:ing)?|dollies|pull(?:s|ing)?|back(?:s|ing)?|retreat(?:s|ing)?|mov(?:e|es|ing)|drift(?:s|ing)?|glid(?:e|es|ing)|zoom(?:s|ing)?)"
_ADV = r"(?:(slowly|gently|steadily|very slowly|quickly|fast|rapidly)\s+)?"


def _speed(adv):
    a = (adv or "").lower()
    return " at slow speed" if a in ("slowly", "gently", "steadily", "very slowly") else (" at fast speed" if a in ("quickly", "fast", "rapidly") else "")


def fix_camera(text):
    """Small models write 'dolly in' or 'orbit': inside sentences about the camera these become MiniMax's own names."""
    def push(m):
        return "performs a Push In" + _speed(m.group(1) or m.group(2)) + (" toward" if (m.group(3) or "").lower().startswith("toward") else "")

    def pull(m):
        return "performs a Pull Out" + _speed(m.group(1) or m.group(2))
    out = []
    for sent in re.split(r"(?<=[.!?])\s+", text or ""):
        if re.search(r"\bcamera\b", sent, re.I) and not re.search(r"\b(?:Push In|Pull Out|Arc Shot|Zoom In|Zoom Out|Tracking Shot)\b", sent):
            sent = re.sub(r"\b" + _VERB + r"\s+" + _ADV + r"(in|closer|toward|towards)\b", lambda m: "performs a Push In" + _speed(m.group(1)) + (" toward" if m.group(2).lower().startswith("toward") else ""), sent, flags=re.I)
            sent = re.sub(r"\b" + _VERB_OUT + r"\s+" + _ADV + r"(out|back|away)\b", lambda m: "performs a Pull Out" + _speed(m.group(1)), sent, flags=re.I)
            sent = re.sub(r"\borbit(?:s|ing)?\b", "performs an Arc Shot around", sent, flags=re.I)
            sent = re.sub(r"\b(Push In|Pull Out) (slowly|gently|steadily|very slowly)\b", r"\1 at slow speed", sent)
            sent = re.sub(r"\b(Push In|Pull Out) (quickly|fast|rapidly)\b", r"\1 at fast speed", sent)
            sent = re.sub(r"\bPush In to\b", "Push In toward", sent)
        out.append(sent)
    return " ".join(out)


_MOVES = ("Arc Shot around the scene", "Pull Out at slow speed", "Pan Left at slow speed", "Push In at fast speed", "Pan Right at slow speed", "Tilt Up at slow speed")
_CAM = re.compile(r"\b(?:Push In|Pull Out|Arc Shot|Pan Left|Pan Right|Tilt Up|Tilt Down)(?: at (?:slow|fast|normal) speed)?(?: with (?:small|large|medium) amplitude)?(?: (?:toward|towards|around|away from) [^.,;\n]*)?")


def vary(prompt, k):
    """Seed hunt: take k (1, 2, ...) gets a different camera move (and, on every second take, livelier motion), so the drafts do not look alike. Take 0 is left as written.
    A reference clip keeps its subjects fixed, so a new seed alone changes very little: the move is what makes the drafts different."""
    if k <= 0 or not prompt:
        return prompt
    mv = _MOVES[(k - 1) % len(_MOVES)]
    p = prompt
    if _CAM.search(p):
        p = _CAM.sub("@@", p, count=1)
        p = _CAM.sub("", p)
        p = p.replace("@@", mv)
    else:
        add = " The camera performs a %s, one steady continuous move, while the subjects stay exactly as in the references." % mv
        i = p.find("\n\noverall_soundscape:")
        p = (p[:i] + add + p[i:]) if i > 0 else (p + add)
    if k % 2 == 0:
        add = " The natural motion is clearer than usual: leaves, water, clouds and shadows move noticeably."
        i = p.find("\n\noverall_soundscape:")
        p = (p[:i] + add + p[i:]) if i > 0 else (p + add)
    return p


def _complete(f, mode):
    """True when the answer has the fields the format needs (a local model sometimes answers in loose prose)."""
    return bool(len((f.get("SHOTS") or "").split()) >= 12 and f.get("STYLE") and f.get("SOUND"))


def write(chat, key, text, secs, mode, n_pics=0, n_vids=0, n_auds=0, camera_ref=False, progress=None, images=None):
    """Plain words in, finished MiniMax H3 prompt out. chat(key, system, user, max_tokens, temperature, progress) is local_ai.Llm.chat.
    A cloud writer gets the guide; a local one also gets a worked example, is asked again once when its answer lacks the fields, and has its camera words fixed."""
    images = images or []
    local = not str(key).startswith("cloud:")
    user = brief(text, secs, mode, n_pics, n_vids, n_auds, camera_ref, len(images))
    system = GUIDE + ("\n\n" + EXAMPLE if local else "")
    reply = chat(key, system, user, max_tokens=1100, temperature=0.4 if local else 0.5, progress=progress, images=images or None)
    f = parse(reply)
    if local and not _complete(f, mode):
        if progress:
            progress("The writer's answer was incomplete: asking once more...")
        reply = chat(key, system, user + "\n\nYour last answer did not use the required labels or was too short. Answer again with exactly the fields SUBJECTS (only if pictures are attached), STYLE, SHOTS, SOUND and MUSIC, each on its own line starting with its label.",
                     max_tokens=1100, temperature=0.3, progress=progress, images=images or None)
        f2 = parse(reply)
        if _complete(f2, mode) or len((f2.get("SHOTS") or "")) > len((f.get("SHOTS") or "")):
            f = f2
    f["SHOTS"] = fix_camera(f.get("SHOTS", ""))
    return build(mode, f, secs, n_pics, n_vids, n_auds, camera_ref)


CONTINUE = {
    0: "The video opens already in progress. The camera holds exactly the position, height and distance it already has and keeps moving as it was moving; everything in the frame carries on at exactly the same pace, the light unchanged. For the first moments nothing new enters the frame and nothing stops, turns or changes direction.",
    1: "The video opens already in progress, carrying on exactly from the clip before it: the same camera position, pace and light, with nothing new entering the frame in the first moments. It then moves toward the opening of the next clip and ends as that one begins.",
    2: "The video opens already in progress, carrying on exactly from the last clip: the same camera position, pace and light, with nothing new entering the frame in the first moments. It then moves back toward the first frame of the row and ends as that begins.",
    4: "The video moves toward the start of the clip that follows, and ends as it begins, with the same camera position, pace and light.",
}


def continue_in_progress(text, act):
    """For a clip that continues another: puts the 'already in progress' opening right after [Shot 1], so the model carries on instead of starting a new scene."""
    c = CONTINUE.get(act)
    if not c or "[Shot 1]" not in (text or ""):
        return text
    return text.replace("[Shot 1] ", "[Shot 1] " + c + " ", 1)

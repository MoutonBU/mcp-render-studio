"""Negative prompt box, big prompt editor, and the code that puts a negative prompt to work.

How a negative prompt is used (it depends on the model):
- ComfyUI models that have a real negative input (Wan, LTX, Qwen-Image, SDXL-type, ...): the text goes into that input.
- Models that run without guidance (MiniMax H3 turbo, Z-Image Turbo: cfg 1) cannot use a negative input. For MiniMax H3 the words are added to the prompt as "Avoid showing: ...";
  for cloud models (Seedream and the others) as an "Avoid: ..." sentence.
"""
import look as _palette
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

DEFAULT_H = 46
STYLE_LABEL = "color:#8a8f98;font-size:11px;"


def clean(neg):
    return re.sub(r"\s+", " ", str(neg or "")).strip(" ,.;\n")


def neg_of(g):
    ed = getattr(g, "neg", None)
    return clean(ed.toPlainText()) if ed is not None else ""


def avoid_sentence(neg, h3=False):
    n = clean(neg)
    if not n:
        return ""
    return ("Avoid showing: %s." if h3 else "Avoid: %s.") % n


def add_to_prompt(prompt, neg, h3=False):
    """Words to leave out, written into the prompt itself (for models without a negative input)."""
    s = avoid_sentence(neg, h3)
    if not s or not prompt:
        return (prompt or "") if not s else s
    if h3:
        i = prompt.find("\n\noverall_soundscape:")
        if i > 0:                                          # a finished MiniMax prompt: inside the description, before the sound fields
            return prompt[:i].rstrip() + " " + s + prompt[i:]
    return prompt.rstrip() + ("\n" if not h3 else " ") + s


_NEG_CLASSES = ("CLIPTextEncode", "TextEncodeQwenImageEditPlus", "CLIPTextEncodeSDXL", "TextEncodeHunyuanVideo_ImageToVideo")


def _text_key(node):
    ins = node.get("inputs") or {}
    for k in ("text", "prompt", "text_g"):
        if k in ins and isinstance(ins[k], str):
            return k
    return None


def apply_negative(wf, neg):
    """Puts the text into every real negative text input of a ComfyUI graph. Returns (graph, how_many). 0 means the model has no usable negative input
    (guidance 1, zeroed conditioning, or a cloud node): the caller then writes the words into the prompt."""
    n = clean(neg)
    if not n or not isinstance(wf, dict):
        return wf, 0
    found = set()

    def trace(ref, depth=0):
        if depth > 6 or not (isinstance(ref, list) and ref and ref[0] in wf):
            return
        nd = wf[ref[0]]
        if not isinstance(nd, dict):
            return
        if nd.get("class_type") in _NEG_CLASSES and _text_key(nd):
            found.add(ref[0])
            return
        if isinstance(nd.get("inputs", {}).get("negative"), list):          # passes the conditioning on (image-to-video nodes, guides, ...)
            trace(nd["inputs"]["negative"], depth + 1)
    for nd in wf.values():
        if isinstance(nd, dict) and nd.get("class_type") in ("KSampler", "KSamplerAdvanced", "CFGGuider", "SamplerCustom", "DualCFGGuider"):
            ins = nd.get("inputs") or {}
            try:
                if float(ins.get("cfg", 2.0)) <= 1.0 and nd.get("class_type") != "CFGGuider":
                    continue                                                      # guidance 1: the negative input is ignored by the sampler
            except (TypeError, ValueError):
                pass
            trace(ins.get("negative"))
    for k in found:
        nd = wf[k]
        key = _text_key(nd)
        old = str(nd["inputs"].get(key, "")).strip()
        nd["inputs"][key] = (n + (", " + old if old and old.lower() not in n.lower() else "")).strip(", ")
    return wf, len(found)


# ---- the boxes ----------------------------------------------------------------------------

def big_editor(parent, edit, title):
    """A big window with the same text, so a long prompt can be read and edited in full. The text goes back into the small box as you type."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.resize(820, 520)
    v = QVBoxLayout(dlg)
    big = QPlainTextEdit()
    big.setPlainText(edit.toPlainText())
    f = big.font()
    f.setPointSizeF(max(11.0, edit.font().pointSizeF() if edit.font().pointSizeF() > 0 else 11.0))
    big.setFont(f)
    big.textChanged.connect(lambda: edit.setPlainText(big.toPlainText()) if edit.toPlainText() != big.toPlainText() else None)
    v.addWidget(big, 1)
    row = QHBoxLayout()
    n = QLabel("")
    n.setStyleSheet(STYLE_LABEL)
    big.textChanged.connect(lambda: n.setText("%d words, %d characters" % (len(big.toPlainText().split()), len(big.toPlainText()))))
    n.setText("%d words, %d characters" % (len(big.toPlainText().split()), len(big.toPlainText())))
    row.addWidget(n, 1)
    ok = QPushButton("Done")
    ok.clicked.connect(dlg.accept)
    row.addWidget(ok)
    v.addLayout(row)
    dlg.exec()


def big_button(parent_widget, edit, title, text="Enlarge"):
    b = QPushButton("⤢ " + text)
    b.setFixedHeight(18)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setToolTip("Opens the text in a large window so you can read and edit all of it.")
    b.setStyleSheet(_palette.theme_qss("QPushButton{color:#b39a55;background:transparent;border:1px solid #4a4332;border-radius:3px;font-size:10px;padding:0 6px;}QPushButton:hover{background:#2a261c;}"))
    b.clicked.connect(lambda _=False: big_editor(parent_widget, edit, title))
    return b


def make_negative(g):
    """Builds the negative prompt box (g.neg, g.neg_box) without adding it anywhere. The caller puts g.neg_box into its layout."""
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(2)
    head = QHBoxLayout()
    head.setContentsMargins(0, 0, 0, 0)
    lab = QLabel("Negative prompt: what to keep out")
    lab.setStyleSheet(STYLE_LABEL)
    lab.setToolTip("Words for things you do NOT want (for example: people, cars, text, watermark, blur, distorted lines).\n"
                   "Models with a negative input use it directly. MiniMax H3 and the cloud models get the words added to the prompt as 'Avoid ...'.")
    head.addWidget(lab, 1)
    g.neg = QPlainTextEdit()
    g.neg.setPlaceholderText("e.g. people, cars, text, watermark, blurry, warped lines")
    g.neg.setFixedHeight(DEFAULT_H)
    g.neg.textChanged.connect(g.canvas.touch)
    head.addWidget(big_button(g.gw, g.neg, "Negative prompt"))
    v.addLayout(head)
    v.addWidget(g.neg)
    g.neg_box = box
    g.neg_h = DEFAULT_H
    return box


def neg_height():
    return DEFAULT_H + 22

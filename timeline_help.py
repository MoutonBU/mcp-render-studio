"""The how-to for sharp, upscaled clips, shown inside the program (button "How to" on the Video Timeline card)."""
import look as _palette
from PySide6.QtWidgets import QDialog, QPushButton, QTextBrowser, QVBoxLayout

HTML = """
<style>
body{color:#d8d6d0;font-size:13px;} h1{color:#b39a55;font-size:19px;} h2{color:#b39a55;font-size:15px;margin-top:16px;}
td,th{padding:4px 10px;border:1px solid #3a352b;} th{color:#b39a55;text-align:left;} b{color:#eceef0;} .n{color:#8a8f98;}
</style>
<h1>Sharp, upscaled clips: how to</h1>
<p class="n">Everything runs inside this program on your own engine. No extra node packs are needed.</p>

<h2>1. Make new footage sharp from the start (dual stage)</h2>
<ol>
<li>In step 1 choose <b>Generate</b> (or Extend, Bridge, Prepend) and write what happens in plain words. The prompt is turned into MiniMax H3 format by itself.</li>
<li>Pick the size (720p, or 1080p for the largest).</li>
<li>Under <b>Model, LoRA and quality for this clip</b> set <b>Quality</b> to <i>dual stage</i> (or <i>draft small then dual stage</i>) and <b>Upscaler</b> to <i>Sharp (LMS, best detail)</i>.</li>
<li>Switch <b>Seed hunt</b> on if you want several takes, then press <b>Make it</b>.</li>
<li>The clip is made small with all its steps, enlarged inside the model, then refined at full size. Your connected pictures are applied again at full size, which keeps faces and objects true.</li>
</ol>

<h2>2. Fix a clip that is already made (Upscale clip)</h2>
<ol>
<li>Connect your reference pictures to the card. They bring faces and details back.</li>
<li>Click the clip on the timeline.</li>
<li>Press <b>Upscale options</b> first if you want to choose: the <b>size</b> (1.2, 1.5, 2 ...), the <b>detail</b>, <b>Hold people still</b> (people stay as filmed, so they do not morph while walking), <b>Face close-ups</b> (the faces in your reference pictures are cut out and sent as extra references) and which reference pictures are used. <b>Try 2 seconds first</b> upscales only the start so you can judge it, and changes nothing in your row.</li>
<li>Press <b>Upscale clip</b> in the timeline bar.</li>
<li>The clip is enlarged 2x in the model and refined with 6 steps at full size. Its own sound is kept as it was, and the original file stays on disk.</li>
<li>The words box is optional. Empty means the clip's own prompt is reused.</li>
</ol>

<h2>3. Final polish (step 4, Finish)</h2>
<ul>
<li><b>Finish</b> enlarges to 1080p or 4K.</li>
<li><b>Flicker</b> calms flicker between frames.</li>
<li><b>Match the source detail</b> blends fine detail from the lower resolution original into the enlarged clip.</li>
</ul>

<h2>4. Choosing the upscaler</h2>
<table>
<tr><th>Choice</th><th>Use it when</th></tr>
<tr><td>Sharp (LMS, best detail)</td><td>Default. Sharpest result, same speed as 3D.</td></tr>
<tr><td>3D</td><td>The original upscaler. Softer, very faithful.</td></tr>
<tr><td>2D</td><td>Newer, any size from 1.1x to 4x. This program's own node, added to the engine the first time (the engine restarts once).</td></tr>
</table>

<h2>5. Takes, history and disk space</h2>
<ul>
<li>Every seed hunt is remembered. <b>Earlier takes</b> under Generate brings an old batch back: pick another take and press <b>Add to timeline</b>.</li>
<li><b>Free space</b> shrinks the files of takes you are not using to small proxies. The seed and words stay, so adding one to the timeline makes it again at full quality. Clips on your timeline are never touched.</li>
</ul>

<h2>6. If something looks wrong</h2>
<ul>
<li><b>A regular grid over the picture:</b> the clip was made before release 1.0.249. Make it again.</li>
<li><b>Soft faces:</b> connect clear photos of the people, then use Upscale clip. Faces only a few pixels wide cannot be recovered.</li>
<li><b>Out of memory at 1080p:</b> make it at 720p dual stage first, then use Upscale clip.</li>
<li><b>The timeline shows wrong clip lengths:</b> press <b>From the row</b>.</li>
</ul>
"""


def show(g):
    d = QDialog(g.canvas.window())
    d.setWindowTitle("How to: sharp, upscaled clips")
    d.setStyleSheet(_palette.theme_qss("QDialog{background:#121110;} QTextBrowser{background:#121110;border:1px solid #3a352b;color:#d8d6d0;}"))
    v = QVBoxLayout(d)
    t = QTextBrowser()
    t.setHtml(HTML)
    v.addWidget(t)
    b = QPushButton("Close")
    b.clicked.connect(d.accept)
    v.addWidget(b)
    d.resize(720, 640)
    d.show()
    g._help = d
    return d

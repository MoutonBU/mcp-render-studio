import Konva from 'konva';

interface WorkflowInfo { id: string; name: string; cloud: boolean; needsImage: boolean; builtin: boolean }
interface Api {
  getSettings(): Promise<{ comfyUrl: string; comfyDir: string; hasKey: boolean; canEncrypt: boolean }>;
  setSettings(p: object): Promise<boolean>;
  setKey(k: string): Promise<boolean>;
  clearKey(): Promise<boolean>;
  pickFolder(): Promise<string>;
  gpuInfo(): Promise<{ name: string; vramMB: number } | null>;
  comfyStatus(): Promise<boolean>;
  comfyStart(): Promise<string>;
  listWorkflows(): Promise<WorkflowInfo[]>;
  importWorkflow(): Promise<number>;
  openImage(): Promise<string | null>;
  saveImage(d: string, n: string): Promise<string>;
  openOutputs(): Promise<string>;
  run(job: object): Promise<string[]>;
  onProgress(cb: (m: string) => void): void;
}
const api = (window as unknown as { api: Api }).api;
const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

type Tool = 'brush' | 'pen' | 'arrow' | 'box' | 'text';
let tool: Tool = 'brush';
let stage: Konva.Stage | null = null;
let baseLayer: Konva.Layer, markupLayer: Konva.Layer, maskLayer: Konva.Layer;
let baseImg: HTMLImageElement | null = null;
let fitScale = 1;
// undo history: which layer each added node belongs to
const history: { layer: Konva.Layer; node: Konva.Node }[] = [];
let workflows: WorkflowInfo[] = [];

// ---------- presets ----------
const PRESETS: Record<string, string> = {
  'Photoreal exterior': 'Photorealistic architectural exterior render of this building. Keep the exact massing, proportions, openings and camera angle from the image. Natural daylight, realistic materials, landscaping and context, Western Cape setting.',
  'Photoreal interior': 'Photorealistic architectural interior render. Keep the exact layout, proportions, openings and camera angle from the image. Soft natural light, realistic materials and furniture.',
  'Site / massing in context': 'Realistic aerial view of this site and massing in its surroundings. Keep building footprints, heights and positions exactly as drawn. Realistic ground, vegetation, roads and neighbouring buildings.',
  'Material and colour study': 'Apply realistic materials and colours as annotated on the image. Keep all geometry, lines and proportions unchanged.',
  'Presentation sketch': 'Clean architectural presentation sketch of this view, hand-drawn marker and watercolour style. Keep geometry and proportions unchanged.',
  'Custom (empty)': '',
};
for (const k of Object.keys(PRESETS)) $<HTMLSelectElement>('preset').add(new Option(k, k));
$<HTMLTextAreaElement>('prompt').value = PRESETS['Photoreal exterior'];
$<HTMLSelectElement>('preset').onchange = () => ($<HTMLTextAreaElement>('prompt').value = PRESETS[$<HTMLSelectElement>('preset').value]);

// ---------- loading an image ----------
function loadImage(dataUrl: string) {
  const img = new Image();
  img.onload = () => {
    baseImg = img;
    history.length = 0;
    setupStage();
  };
  img.src = dataUrl;
}

function setupStage() {
  if (!baseImg) return;
  stage?.destroy();
  $('empty').style.display = 'none';
  $('viewport').style.display = 'block';
  const w = baseImg.naturalWidth, h = baseImg.naturalHeight;
  stage = new Konva.Stage({ container: 'container', width: w, height: h });
  baseLayer = new Konva.Layer({ listening: false });
  markupLayer = new Konva.Layer({ listening: false });
  maskLayer = new Konva.Layer({ listening: false, opacity: 0.5 });
  stage.add(baseLayer, maskLayer, markupLayer);
  baseLayer.add(new Konva.Image({ image: baseImg, width: w, height: h }));
  fit();
  bindDrawing();
}

function fit() {
  if (!stage || !baseImg) return;
  const wrap = $('stageWrap');
  fitScale = Math.min((wrap.clientWidth - 24) / baseImg.naturalWidth, (wrap.clientHeight - 24) / baseImg.naturalHeight, 1);
  const vp = $('viewport');
  vp.style.width = baseImg.naturalWidth * fitScale + 'px';
  vp.style.height = baseImg.naturalHeight * fitScale + 'px';
  $('container').style.transform = `scale(${fitScale})`;
}
window.addEventListener('resize', fit);

// ---------- drawing ----------
function bindDrawing() {
  if (!stage) return;
  let drawing: Konva.Shape | null = null;
  let start = { x: 0, y: 0 };
  const size = () => +$<HTMLInputElement>('size').value;
  const color = () => $<HTMLInputElement>('color').value;

  stage.on('mousedown touchstart', () => {
    const p = stage!.getPointerPosition();
    if (!p) return;
    start = p;
    const sw = Math.max(2, Math.round(size() / fitScale / 3)) ; // keep strokes readable on large screenshots
    if (tool === 'brush') {
      const l = new Konva.Line({ points: [p.x, p.y], stroke: '#ff2d55', strokeWidth: size() / fitScale, lineCap: 'round', lineJoin: 'round', tension: 0.3 });
      maskLayer.add(l); history.push({ layer: maskLayer, node: l }); drawing = l;
    } else if (tool === 'pen') {
      const l = new Konva.Line({ points: [p.x, p.y], stroke: color(), strokeWidth: sw, lineCap: 'round', lineJoin: 'round', tension: 0.3 });
      markupLayer.add(l); history.push({ layer: markupLayer, node: l }); drawing = l;
    } else if (tool === 'arrow') {
      const a = new Konva.Arrow({ points: [p.x, p.y, p.x, p.y], stroke: color(), fill: color(), strokeWidth: sw, pointerLength: sw * 4, pointerWidth: sw * 4 });
      markupLayer.add(a); history.push({ layer: markupLayer, node: a }); drawing = a;
    } else if (tool === 'box') {
      const r = new Konva.Rect({ x: p.x, y: p.y, width: 0, height: 0, stroke: color(), strokeWidth: sw });
      markupLayer.add(r); history.push({ layer: markupLayer, node: r }); drawing = r;
    } else if (tool === 'text') {
      const txt = $<HTMLInputElement>('noteText').value.trim();
      if (!txt) { $('status').textContent = 'Type the note text on the left first, then click on the image.'; return; }
      const t = new Konva.Text({ x: p.x, y: p.y, text: txt, fontSize: Math.max(16, size() * 1.2 / fitScale), fontStyle: 'bold', fill: color(), stroke: '#000', strokeWidth: 1 });
      markupLayer.add(t); history.push({ layer: markupLayer, node: t });
    }
  });
  stage.on('mousemove touchmove', () => {
    if (!drawing || !stage) return;
    const p = stage.getPointerPosition();
    if (!p) return;
    if (drawing instanceof Konva.Line && !(drawing instanceof Konva.Arrow)) {
      drawing.points(drawing.points().concat([p.x, p.y]));
    } else if (drawing instanceof Konva.Arrow) {
      drawing.points([start.x, start.y, p.x, p.y]);
    } else if (drawing instanceof Konva.Rect) {
      drawing.setAttrs({ x: Math.min(start.x, p.x), y: Math.min(start.y, p.y), width: Math.abs(p.x - start.x), height: Math.abs(p.y - start.y) });
    }
  });
  const end = () => (drawing = null);
  stage.on('mouseup touchend mouseleave', end);
}

document.querySelectorAll<HTMLButtonElement>('.tool').forEach((b) => {
  b.onclick = () => {
    tool = b.dataset.tool as Tool;
    document.querySelectorAll('.tool').forEach((x) => x.classList.toggle('active', x === b));
  };
});
$('btnUndo').onclick = () => { const h = history.pop(); if (h) h.node.destroy(); };
$('btnClearMask').onclick = () => { maskLayer?.destroyChildren(); };
$('btnClearMarkup').onclick = () => { markupLayer?.destroyChildren(); };

// ---------- exports ----------
function exportOriginal(): string {
  const c = document.createElement('canvas');
  c.width = baseImg!.naturalWidth; c.height = baseImg!.naturalHeight;
  c.getContext('2d')!.drawImage(baseImg!, 0, 0);
  return c.toDataURL('image/png');
}
function exportMarkup(): string {
  maskLayer.visible(false);
  const url = stage!.toDataURL({ pixelRatio: 1 });
  maskLayer.visible(true);
  return url;
}
function exportMask(): string | undefined {
  const lines = maskLayer.getChildren().filter((n) => n instanceof Konva.Line) as Konva.Line[];
  if (!lines.length) return undefined;
  const c = document.createElement('canvas');
  c.width = baseImg!.naturalWidth; c.height = baseImg!.naturalHeight;
  const g = c.getContext('2d')!;
  g.fillStyle = '#000'; g.fillRect(0, 0, c.width, c.height);
  g.strokeStyle = '#fff'; g.lineCap = 'round'; g.lineJoin = 'round';
  for (const l of lines) {
    const pts = l.points();
    g.lineWidth = l.strokeWidth();
    g.beginPath();
    g.moveTo(pts[0], pts[1]);
    if (pts.length === 2) g.lineTo(pts[0] + 0.01, pts[1]);
    for (let i = 2; i < pts.length; i += 2) g.lineTo(pts[i], pts[i + 1]);
    g.stroke();
  }
  return c.toDataURL('image/png');
}
function noteList(): string[] {
  return markupLayer.getChildren().filter((n) => n instanceof Konva.Text).map((n) => (n as Konva.Text).text());
}

// ---------- generate ----------
function currentWorkflow(): WorkflowInfo | undefined {
  return workflows.find((w) => w.id === $<HTMLSelectElement>('workflow').value);
}
function updateHint() {
  const w = currentWorkflow();
  $('wfHint').textContent = !w ? 'No workflows found. Import one from ComfyUI (Save > API format).' : w.cloud ? 'Cloud model: uses your Comfy API key and credits (Settings).' : 'Runs locally on your graphics card.';
}
async function refreshWorkflows(keep?: string) {
  workflows = await api.listWorkflows();
  const sel = $<HTMLSelectElement>('workflow');
  sel.innerHTML = '';
  for (const w of workflows) sel.add(new Option(`${w.cloud ? '☁ ' : ''}${w.name}`, w.id));
  if (keep) sel.value = keep;
  updateHint();
}
$<HTMLSelectElement>('workflow').onchange = updateHint;
$('btnImport').onclick = async () => {
  try { const n = await api.importWorkflow(); if (n) await refreshWorkflows(); $('status').textContent = n ? `Imported ${n} workflow(s).` : ''; }
  catch (e) { $('status').textContent = 'Import failed: ' + (e as Error).message; }
};
api.onProgress((m) => ($('status').textContent = m));

$('btnGenerate').onclick = async () => {
  const w = currentWorkflow();
  if (!w) { $('status').textContent = 'Pick a model first.'; return; }
  if (w.needsImage && !baseImg) { $('status').textContent = 'Open or paste a screenshot first.'; return; }
  const btn = $<HTMLButtonElement>('btnGenerate');
  btn.disabled = true;
  try {
    let prompt = $<HTMLTextAreaElement>('prompt').value.trim();
    if (baseImg) {
      const notes = noteList();
      if (notes.length) prompt += `\nFollow the annotations drawn on the image: ${notes.join('; ')}.`;
    }
    let seed = parseInt($<HTMLInputElement>('seed').value, 10);
    if (isNaN(seed) || seed < 0) seed = Math.floor(Math.random() * 2 ** 31);
    const job: Record<string, unknown> = {
      workflowId: w.id, prompt, seed,
      width: baseImg?.naturalWidth ?? 1024, height: baseImg?.naturalHeight ?? 1024,
    };
    if (baseImg) {
      job.image = exportOriginal();
      job.markup = exportMarkup();
      if ($<HTMLInputElement>('useMask').checked) job.mask = exportMask();
    }
    const imgs = await api.run(job);
    const box = $('results');
    for (const url of imgs.reverse()) {
      const im = document.createElement('img');
      im.src = url;
      im.onclick = () => showModal(url);
      box.prepend(im);
    }
    $('status').textContent = 'Done. Saved to Pictures > MCP Render Studio.';
  } catch (e) {
    $('status').textContent = 'Error: ' + (e as Error).message;
  } finally {
    btn.disabled = false;
  }
};

function showModal(url: string) {
  const body = $('modalBody');
  body.innerHTML = '';
  const im = document.createElement('img'); im.src = url;
  const row = document.createElement('div'); row.className = 'row'; row.style.display = 'flex'; row.style.gap = '8px';
  const mk = (label: string, fn: () => void) => { const b = document.createElement('button'); b.textContent = label; b.onclick = fn; row.append(b); };
  mk('Use as new base', () => { loadImage(url); closeModal(); });
  mk('Save as...', async () => { const p = await api.saveImage(url, 'render.png'); if (p) $('status').textContent = 'Saved ' + p; });
  mk('Close', closeModal);
  body.append(im, row);
  $('modal').classList.remove('hidden');
}
function closeModal() { $('modal').classList.add('hidden'); }
$('modal').onclick = (e) => { if (e.target === $('modal')) closeModal(); };

// ---------- open / paste / drop ----------
$('btnOpen').onclick = async () => { const d = await api.openImage(); if (d) loadImage(d); };
document.addEventListener('paste', (e) => {
  const item = Array.from(e.clipboardData?.items ?? []).find((i) => i.type.startsWith('image/'));
  if (!item) return;
  const f = item.getAsFile();
  if (f) { const r = new FileReader(); r.onload = () => loadImage(r.result as string); r.readAsDataURL(f); }
});
$('btnPaste').onclick = async () => {
  try {
    for (const it of await navigator.clipboard.read()) {
      const t = it.types.find((x) => x.startsWith('image/'));
      if (t) { const b = await it.getType(t); const r = new FileReader(); r.onload = () => loadImage(r.result as string); r.readAsDataURL(b); return; }
    }
    $('status').textContent = 'No image on the clipboard.';
  } catch { $('status').textContent = 'Press Ctrl+V to paste.'; }
};
document.addEventListener('dragover', (e) => e.preventDefault());
document.addEventListener('drop', (e) => {
  e.preventDefault();
  const f = e.dataTransfer?.files[0];
  if (f && f.type.startsWith('image/')) { const r = new FileReader(); r.onload = () => loadImage(r.result as string); r.readAsDataURL(f); }
});
$('btnOutputs').onclick = () => api.openOutputs();

// ---------- settings ----------
function recommend(vramMB: number | null): string {
  if (vramMB === null) return 'No NVIDIA graphics card detected. Use cloud models (Seedream 5.5) or small local models on CPU (slow).';
  const gb = vramMB / 1024;
  if (gb < 10) return 'About 8 GB: MOSS Image (int8), FLUX 3 Image Klein (INT8). Cloud models work on any PC.';
  if (gb < 20) return 'About 12-16 GB: FLUX.2 klein 4B, Z-Image-Turbo, MOSS Image (bf16), LongCat-Image.';
  return '24 GB or more: everything above, plus Ideogram 4.0 (nf4), Qwen-Image, ERNIE-Image, Krea 2.';
}
$('btnSettings').onclick = async () => {
  const s = await api.getSettings();
  const g = await api.gpuInfo();
  const body = $('modalBody');
  body.innerHTML = `
    <div class="dlg">
      <h3>Settings</h3>
      <label>ComfyUI address<input id="sUrl" type="text" value="${s.comfyUrl}"></label>
      <label>ComfyUI folder (so this program can start it for you)
        <div class="row"><input id="sDir" type="text" value="${s.comfyDir.replace(/"/g, '&quot;')}"><button id="sPick">Browse</button></div>
      </label>
      <label>Comfy API key (for cloud models such as Seedream 5.5) ${s.hasKey ? '<b>- saved</b>' : ''}
        <div class="row"><input id="sKey" type="password" placeholder="${s.hasKey ? 'leave empty to keep saved key' : 'paste key from platform.comfy.org'}"><button id="sClear">Remove</button></div>
      </label>
      <div class="rec"><b>${g ? g.name + ' - ' + (g.vramMB / 1024).toFixed(0) + ' GB' : 'Graphics card'}</b><br>${recommend(g ? g.vramMB : null)}</div>
      <div class="row"><button id="sStart">Start ComfyUI</button><span class="sp"></span><button id="sSave" class="primary">Save</button><button id="sClose">Close</button></div>
      <div id="sMsg" class="hint"></div>
    </div>`;
  $('modal').classList.remove('hidden');
  const msg = (t: string) => ($('sMsg').textContent = t);
  $('sPick').onclick = async () => { const p = await api.pickFolder(); if (p) $<HTMLInputElement>('sDir').value = p; };
  $('sClear').onclick = async () => { await api.clearKey(); msg('Key removed.'); };
  $('sStart').onclick = async () => { msg('Starting...'); await save(); msg(await api.comfyStart()); refreshDot(); };
  const save = async () => {
    await api.setSettings({ comfyUrl: $<HTMLInputElement>('sUrl').value, comfyDir: $<HTMLInputElement>('sDir').value });
    const k = $<HTMLInputElement>('sKey').value.trim();
    if (k) await api.setKey(k);
  };
  $('sSave').onclick = async () => { try { await save(); msg('Saved.'); refreshDot(); } catch (e) { msg((e as Error).message); } };
  $('sClose').onclick = closeModal;
};

async function refreshDot() {
  const ok = await api.comfyStatus();
  $('comfyDot').className = 'dot ' + (ok ? 'ok' : 'bad');
  $('comfyDot').title = ok ? 'ComfyUI is running' : 'ComfyUI is not running (it starts automatically on Generate if the folder is set)';
}
setInterval(refreshDot, 5000);
refreshDot();
refreshWorkflows();

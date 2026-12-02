import { app, BrowserWindow, ipcMain, dialog, safeStorage, shell } from 'electron';
import * as path from 'path';
import * as fs from 'fs';
import { spawn, execFile, ChildProcess } from 'child_process';
import { ComfyClient, fillWorkflow, isCloudWorkflow, needsImage } from './comfy';

interface Settings {
  comfyUrl: string;
  comfyDir: string;
  encKey: string; // base64 of safeStorage-encrypted Comfy API key
}

let win: BrowserWindow | null = null;
let comfyProc: ChildProcess | null = null;

const userDir = () => app.getPath('userData');
const settingsFile = () => path.join(userDir(), 'settings.json');
const userWorkflowDir = () => path.join(userDir(), 'workflows');
const outputDir = () => path.join(app.getPath('pictures'), 'MCP Render Studio');
const builtinWorkflowDir = () => (app.isPackaged ? path.join(process.resourcesPath, 'workflows') : path.join(app.getAppPath(), 'workflows'));

function loadSettings(): Settings {
  const d: Settings = { comfyUrl: 'http://127.0.0.1:8188', comfyDir: '', encKey: '' };
  try {
    return { ...d, ...JSON.parse(fs.readFileSync(settingsFile(), 'utf8')) };
  } catch {
    return d;
  }
}
function saveSettings(s: Settings) {
  fs.mkdirSync(userDir(), { recursive: true });
  fs.writeFileSync(settingsFile(), JSON.stringify(s, null, 2));
}
function getApiKey(): string {
  const s = loadSettings();
  if (!s.encKey || !safeStorage.isEncryptionAvailable()) return '';
  try {
    return safeStorage.decryptString(Buffer.from(s.encKey, 'base64'));
  } catch {
    return '';
  }
}

interface WorkflowInfo {
  id: string;
  name: string;
  cloud: boolean;
  needsImage: boolean;
  builtin: boolean;
  file: string;
}
function listWorkflows(): WorkflowInfo[] {
  const out: WorkflowInfo[] = [];
  const scan = (dir: string, builtin: boolean) => {
    if (!fs.existsSync(dir)) return;
    for (const f of fs.readdirSync(dir)) {
      if (!f.endsWith('.json')) continue;
      const file = path.join(dir, f);
      try {
        const raw = fs.readFileSync(file, 'utf8');
        const wf = JSON.parse(raw);
        out.push({
          id: (builtin ? 'b:' : 'u:') + f,
          name: f.replace(/\.json$/, '').replace(/_/g, ' '),
          cloud: isCloudWorkflow(wf),
          needsImage: needsImage(raw),
          builtin,
          file,
        });
      } catch {
        /* skip unreadable workflow */
      }
    }
  };
  scan(builtinWorkflowDir(), true);
  scan(userWorkflowDir(), false);
  return out;
}

function gpuInfo(): Promise<{ name: string; vramMB: number } | null> {
  return new Promise((resolve) => {
    execFile('nvidia-smi', ['--query-gpu=name,memory.total', '--format=csv,noheader,nounits'], { timeout: 5000 }, (err, stdout) => {
      if (err || !stdout) return resolve(null);
      const [name, mem] = stdout.split('\n')[0].split(',').map((x) => x.trim());
      const vramMB = parseInt(mem, 10);
      resolve(name && vramMB ? { name, vramMB } : null);
    });
  });
}

async function startComfy(): Promise<string> {
  const s = loadSettings();
  const client = new ComfyClient(s.comfyUrl);
  if (await client.alive()) return 'running';
  if (!s.comfyDir) return 'ComfyUI is not running and no ComfyUI folder is set (Settings).';
  const portable = path.join(s.comfyDir, '..', 'python_embeded', 'python.exe');
  const inner = path.join(s.comfyDir, 'python_embeded', 'python.exe');
  const venv = path.join(s.comfyDir, '.venv', 'Scripts', 'python.exe');
  const comfyMain = fs.existsSync(path.join(s.comfyDir, 'main.py')) ? s.comfyDir : path.join(s.comfyDir, 'ComfyUI');
  const python = [portable, inner, venv].find((p) => fs.existsSync(p)) || 'python';
  const port = new URL(s.comfyUrl).port || '8188';
  comfyProc = spawn(python, ['main.py', '--listen', '127.0.0.1', '--port', port], { cwd: comfyMain, windowsHide: true, stdio: 'ignore' });
  comfyProc.on('exit', () => (comfyProc = null));
  for (let i = 0; i < 90; i++) {
    await new Promise((r) => setTimeout(r, 1000));
    if (await client.alive()) return 'running';
  }
  return 'ComfyUI did not start within 90 seconds. Check the ComfyUI folder in Settings.';
}

const dataUrlToBuffer = (d: string) => Buffer.from(d.replace(/^data:[^,]+,/, ''), 'base64');

function createWindow() {
  win = new BrowserWindow({
    width: 1480,
    height: 920,
    backgroundColor: '#1b1c1f',
    title: 'MCP Render Studio',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false },
  });
  win.setMenuBarVisibility(false);
  win.loadFile(path.join(__dirname, 'index.html'));
}

app.whenReady().then(() => {
  createWindow();

  ipcMain.handle('settings:get', () => {
    const s = loadSettings();
    return { comfyUrl: s.comfyUrl, comfyDir: s.comfyDir, hasKey: !!s.encKey, canEncrypt: safeStorage.isEncryptionAvailable() };
  });
  ipcMain.handle('settings:set', (_e, p: Partial<Settings>) => {
    const s = loadSettings();
    if (typeof p.comfyUrl === 'string') s.comfyUrl = p.comfyUrl.trim() || s.comfyUrl;
    if (typeof p.comfyDir === 'string') s.comfyDir = p.comfyDir.trim();
    saveSettings(s);
    return true;
  });
  ipcMain.handle('key:set', (_e, key: string) => {
    if (!safeStorage.isEncryptionAvailable()) throw new Error('Secure storage is not available on this PC, so the key was not saved.');
    const s = loadSettings();
    s.encKey = safeStorage.encryptString(key.trim()).toString('base64');
    saveSettings(s);
    return true;
  });
  ipcMain.handle('key:clear', () => {
    const s = loadSettings();
    s.encKey = '';
    saveSettings(s);
    return true;
  });
  ipcMain.handle('folder:pick', async () => {
    const r = await dialog.showOpenDialog(win!, { properties: ['openDirectory'] });
    return r.canceled ? '' : r.filePaths[0];
  });
  ipcMain.handle('gpu:info', () => gpuInfo());
  ipcMain.handle('comfy:status', async () => new ComfyClient(loadSettings().comfyUrl).alive());
  ipcMain.handle('comfy:start', () => startComfy());
  ipcMain.handle('workflows:list', () => listWorkflows().map(({ file, ...rest }) => rest));
  ipcMain.handle('workflows:import', async () => {
    const r = await dialog.showOpenDialog(win!, { filters: [{ name: 'ComfyUI workflow (API format)', extensions: ['json'] }], properties: ['openFile', 'multiSelections'] });
    if (r.canceled) return 0;
    fs.mkdirSync(userWorkflowDir(), { recursive: true });
    let n = 0;
    for (const f of r.filePaths) {
      JSON.parse(fs.readFileSync(f, 'utf8')); // throws if not valid JSON
      fs.copyFileSync(f, path.join(userWorkflowDir(), path.basename(f)));
      n++;
    }
    return n;
  });
  ipcMain.handle('image:open', async () => {
    const r = await dialog.showOpenDialog(win!, { filters: [{ name: 'Images', extensions: ['png', 'jpg', 'jpeg', 'webp'] }], properties: ['openFile'] });
    if (r.canceled) return null;
    const ext = path.extname(r.filePaths[0]).slice(1).toLowerCase().replace('jpg', 'jpeg');
    return `data:image/${ext};base64,${fs.readFileSync(r.filePaths[0]).toString('base64')}`;
  });
  ipcMain.handle('image:save', async (_e, dataUrl: string, name: string) => {
    const r = await dialog.showSaveDialog(win!, { defaultPath: path.join(outputDir(), name), filters: [{ name: 'PNG', extensions: ['png'] }] });
    if (r.canceled || !r.filePath) return '';
    fs.writeFileSync(r.filePath, dataUrlToBuffer(dataUrl));
    return r.filePath;
  });
  ipcMain.handle('outputs:open', () => {
    fs.mkdirSync(outputDir(), { recursive: true });
    return shell.openPath(outputDir());
  });

  ipcMain.handle('run', async (_e, job: { workflowId: string; prompt: string; seed: number; width: number; height: number; image?: string; markup?: string; mask?: string }) => {
    const wfInfo = listWorkflows().find((w) => w.id === job.workflowId);
    if (!wfInfo) throw new Error('Workflow not found.');
    const s = loadSettings();
    const client = new ComfyClient(s.comfyUrl);
    const status = await startComfy();
    if (status !== 'running') throw new Error(status);

    const apiKey = getApiKey();
    if (wfInfo.cloud && !apiKey) throw new Error('This model runs in the cloud. Add your Comfy API key in Settings first (it also needs credits on your Comfy account).');

    const send = (m: string) => win?.webContents.send('run:progress', m);
    send('Uploading images...');
    const stamp = Date.now();
    const files: Record<string, string> = {};
    if (job.image) files.image = await client.upload(`rs_${stamp}_image.png`, dataUrlToBuffer(job.image));
    if (job.markup) files.markup = await client.upload(`rs_${stamp}_markup.png`, dataUrlToBuffer(job.markup));
    if (job.mask) files.mask = await client.upload(`rs_${stamp}_mask.png`, dataUrlToBuffer(job.mask));

    const wf = fillWorkflow(JSON.parse(fs.readFileSync(wfInfo.file, 'utf8')), { prompt: job.prompt, seed: job.seed, width: job.width, height: job.height, ...files });
    send('Queued...');
    const id = await client.queue(wf, wfInfo.cloud ? apiKey : undefined);
    const outs = await client.wait(id, (sec) => send(`Generating... ${sec}s`));

    fs.mkdirSync(outputDir(), { recursive: true });
    const results: string[] = [];
    let i = 0;
    for (const o of outs) {
      const buf = await client.fetchImage(o);
      fs.writeFileSync(path.join(outputDir(), `render_${stamp}_${i++}.png`), buf);
      results.push('data:image/png;base64,' + buf.toString('base64'));
    }
    return results;
  });
});

app.on('window-all-closed', () => {
  if (comfyProc) comfyProc.kill();
  app.quit();
});

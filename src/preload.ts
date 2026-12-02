import { contextBridge, ipcRenderer } from 'electron';

const inv = (ch: string, ...a: unknown[]) => ipcRenderer.invoke(ch, ...a);

contextBridge.exposeInMainWorld('api', {
  getSettings: () => inv('settings:get'),
  setSettings: (p: unknown) => inv('settings:set', p),
  setKey: (k: string) => inv('key:set', k),
  clearKey: () => inv('key:clear'),
  pickFolder: () => inv('folder:pick'),
  gpuInfo: () => inv('gpu:info'),
  comfyStatus: () => inv('comfy:status'),
  comfyStart: () => inv('comfy:start'),
  listWorkflows: () => inv('workflows:list'),
  importWorkflow: () => inv('workflows:import'),
  openImage: () => inv('image:open'),
  saveImage: (d: string, n: string) => inv('image:save', d, n),
  openOutputs: () => inv('outputs:open'),
  run: (job: unknown) => inv('run', job),
  onProgress: (cb: (m: string) => void) => ipcRenderer.on('run:progress', (_e, m: string) => cb(m)),
});

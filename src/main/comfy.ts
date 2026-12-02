// ComfyUI HTTP client + workflow template filling.
// Workflows are ComfyUI "API format" JSON files. Placeholders in any string value:
//   {{prompt}} {{seed}} {{width}} {{height}} {{image}} {{markup}} {{mask}}
// {{image}} = original screenshot, {{markup}} = screenshot with the drawn markup, {{mask}} = white-on-black brush mask.

export interface RunVars {
  prompt: string;
  seed: number;
  width: number;
  height: number;
  image?: string;
  markup?: string;
  mask?: string;
}

export function fillWorkflow(template: unknown, vars: RunVars): Record<string, any> {
  const numeric: Record<string, number> = { seed: vars.seed, width: vars.width, height: vars.height };
  const text: Record<string, string> = {
    prompt: vars.prompt,
    image: vars.image ?? '',
    markup: vars.markup ?? '',
    mask: vars.mask ?? '',
  };
  const walk = (v: any): any => {
    if (typeof v === 'string') {
      const whole = v.match(/^\{\{(\w+)\}\}$/);
      if (whole && whole[1] in numeric) return numeric[whole[1]];
      return v.replace(/\{\{(\w+)\}\}/g, (m, k) => (k in text ? text[k] : k in numeric ? String(numeric[k]) : m));
    }
    if (Array.isArray(v)) return v.map(walk);
    if (v && typeof v === 'object') {
      const out: Record<string, any> = {};
      for (const k of Object.keys(v)) out[k] = walk(v[k]);
      return out;
    }
    return v;
  };
  return walk(template);
}

// Workflows that call paid Comfy "Partner Nodes" need the user's Comfy account API key + credits.
const CLOUD_NODE = /ByteDance|Seedream|OpenAIDalle|OpenAIGPTImage|GeminiImage|IdeogramV|Recraft|BFL|FluxPro|FluxKontextPro|FluxKontextMax|StabilityStable|Luma|Kling|Runway|Vidu|Pika|MinimaxImage|Moonvalley|Tripo|Rodin/i;

export function isCloudWorkflow(workflow: Record<string, any>): boolean {
  return Object.values(workflow).some((n: any) => n && typeof n.class_type === 'string' && CLOUD_NODE.test(n.class_type));
}

export function needsImage(rawText: string): boolean {
  return /\{\{(image|markup|mask)\}\}/.test(rawText);
}

export interface OutputImage {
  filename: string;
  subfolder: string;
  type: string;
}

export class ComfyClient {
  private clientId = Math.random().toString(36).slice(2);
  constructor(public base: string) {
    this.base = base.replace(/\/+$/, '');
  }

  async alive(): Promise<boolean> {
    try {
      const r = await fetch(this.base + '/system_stats', { signal: AbortSignal.timeout(2500) });
      return r.ok;
    } catch {
      return false;
    }
  }

  async upload(name: string, data: Buffer): Promise<string> {
    const fd = new FormData();
    fd.append('image', new Blob([data as unknown as BlobPart], { type: 'image/png' }), name);
    fd.append('overwrite', 'true');
    const r = await fetch(this.base + '/upload/image', { method: 'POST', body: fd });
    if (!r.ok) throw new Error(`Upload failed (${r.status}): ${await r.text()}`);
    const j: any = await r.json();
    return j.subfolder ? `${j.subfolder}/${j.name}` : j.name;
  }

  // apiKey = the user's Comfy account API key; ComfyUI reads it from extra_data for Partner Nodes.
  async queue(workflow: Record<string, any>, apiKey?: string): Promise<string> {
    const body: any = { prompt: workflow, client_id: this.clientId, extra_data: {} };
    if (apiKey) body.extra_data.api_key_comfy_org = apiKey;
    const r = await fetch(this.base + '/prompt', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const t = await r.text();
    if (!r.ok) throw new Error(explainError(t, r.status));
    return JSON.parse(t).prompt_id as string;
  }

  async wait(id: string, onTick: (seconds: number) => void, timeoutMs = 15 * 60_000): Promise<OutputImage[]> {
    const start = Date.now();
    while (Date.now() - start < timeoutMs) {
      await new Promise((res) => setTimeout(res, 1000));
      onTick(Math.round((Date.now() - start) / 1000));
      const r = await fetch(`${this.base}/history/${id}`);
      if (!r.ok) continue;
      const h: any = (await r.json())[id];
      if (!h) continue;
      if (h.status?.status_str === 'error') {
        const ev = (h.status.messages || []).find((m: any) => m[0] === 'execution_error');
        throw new Error(ev ? String(ev[1].exception_message || 'ComfyUI execution error').trim() : 'ComfyUI execution error');
      }
      if (h.outputs) {
        const imgs: OutputImage[] = [];
        for (const node of Object.values<any>(h.outputs)) for (const im of node.images || []) if (im.type !== 'temp') imgs.push(im);
        if (imgs.length) return imgs;
        if (h.status?.completed) throw new Error('The workflow finished but produced no image. Check it has a SaveImage node.');
      }
    }
    throw new Error('Timed out waiting for ComfyUI.');
  }

  async fetchImage(im: OutputImage): Promise<Buffer> {
    const q = new URLSearchParams({ filename: im.filename, subfolder: im.subfolder, type: im.type });
    const r = await fetch(`${this.base}/view?${q}`);
    if (!r.ok) throw new Error(`Could not download result (${r.status})`);
    return Buffer.from(await r.arrayBuffer());
  }
}

function explainError(text: string, status: number): string {
  try {
    const j = JSON.parse(text);
    const parts: string[] = [];
    if (j.error?.message) parts.push(j.error.message);
    for (const n of Object.values<any>(j.node_errors || {}))
      for (const e of n.errors || []) parts.push(`${n.class_type}: ${e.message}${e.details ? ' - ' + e.details : ''}`);
    if (parts.length) return parts.join('\n');
  } catch {
    /* fall through */
  }
  return `ComfyUI refused the job (${status}): ${text.slice(0, 400)}`;
}

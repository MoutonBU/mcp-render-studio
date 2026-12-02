# MCP Render Studio

Separate desktop program: ArchiCAD screenshot + markup -> AI image, through ComfyUI.

- Local models (free, on your graphics card) and cloud models (Seedream 5.5 via Comfy Partner Nodes, billed to your Comfy account).
- Markup: mask brush, pen, arrow, box, text notes. Notes are added to the prompt automatically.
- Sign-in = paste your Comfy API key (platform.comfy.org). Stored encrypted with Windows secure storage.

## Workflows
Any ComfyUI workflow saved in **API format** can be imported (button in the app). Placeholders in values:
`{{prompt}} {{seed}} {{width}} {{height}} {{image}} {{markup}} {{mask}}`
Nodes with cloud (Partner) classes are detected automatically and use the Comfy key.

Bundled: Seedream 5.5 edit / text-to-image (cloud), SDXL img2img (local, needs `sd_xl_base_1.0.safetensors`).

## Build
`npm install`, `npm run dist` (Windows installer in `release/`). GitHub Actions builds it on every push to `main`.

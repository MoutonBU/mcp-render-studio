# MOT Studio Render (private)

A separate program from the MCP Practice Suite, built the same way: PySide6, PyInstaller, Inno Setup, quick (code only) and full updates.

Release a new version: edit the code, put the next version in `RELEASE_NUMBER`, add a line to `RELEASE_NOTES.md`, commit and push.
GitHub builds `MOT_Studio_Render_Setup.exe` (or a quick code update) and attaches it to the Release (Actions tab shows progress).

# Handover for a new Claude account
Tell Claude: "Read the Handover section of README.md, then continue where it leaves off."

## What it is
`mot_studio_render.py` is the window (home cards, Render page, Models, Cloud and ComfyUI, Gallery, updates).
- `look.py`, `ui_theme.py`, `app_shell.py`, `button_fx.py`: the Practice Suite's look (style sheet, logo, icons, glow), copied from it unchanged.
- `launcher.py`, `update_core.py`, `release_kind.py`, `installer.iss`, `mot_studio_render.spec`, `.github/workflows/build.yml`: the Practice Suite's start-up splash, update system and build.
- `node_media.py`: the video nodes (Video Generator via `cloud_client.video` queue mode, Combiner and Upscaler via ffmpeg from imageio-ffmpeg) and the picture nodes (Crop, Adjust with Pillow, Expand, Remove Background, Variations). Registered into `node_canvas` through `TOOLS`, `RUNNERS`, `EXTRA_ENTRIES`. Video response path (`content.video_url`, `last_frame_url`) and status strings follow the docs and are NOT yet tested with a real key.
- `node_canvas.py`: the Workspace page (nodes on an endless canvas: picture, text, list and generator nodes, wires, Space = node search, result history, @name in prompts, autosave to ~/MOT_Studio_Render/workspace.json). A generator uses its first connected picture (the one @-mentioned first); generators can feed generators.
- `markup_canvas.py`: the screenshot with mask brush, pen, arrow, box, notes. Exports original, markup and mask pictures.
- `cloud_client.py`: cloud models called directly with the Comfy API key (no ComfyUI): Seedream 5.5 (generate), freepik/ai-image-upscaler-precision-v2 (upscale), vertexai/gemini-3.5-flash (assistant). Request shapes come from the Comfy Router docs; none tested yet with a live key.
- `comfy_client.py`: talks to a local ComfyUI (local models only) (upload, queue, wait, fetch). The Comfy account key goes in `extra_data.api_key_comfy_org`.
- `workflow_templates.py`: built-in ComfyUI workflows (API format) with placeholders `{{prompt}} {{seed}} {{width}} {{height}} {{image}} {{markup}} {{mask}}`, the style presets and the model guide.
- `secrets_store.py`: the Comfy API key encrypted with Windows DPAPI.

## Working rules the owner expects
- Same look and feel as the MCP Practice Suite; never change the look away from it.
- He writes terse, typo-heavy shorthand: interpret intent, do not ask first. Short, structured answers.
- No test runs on every change: push straight to the build.
- Each release: bump `RELEASE_NUMBER`, add a note. Small = quick code update, large or non-.py change = full installer (`release_kind.py`).

## Known open items
- Cloud models go straight to the Comfy Router (`cloud_client.py`: POST api.comfy.org/v2/models/<id>, header X-API-Key, up to 10 reference pictures, size as WxH, response b64_json). Only Seedream 5.5 (byteplus/seedream-5-5-261028) is listed; add more ids to `cloud_client.MODELS` (check each model's request fields in the Comfy Router docs). Not yet tested against the live service with a real key.
- No FLUX.2 klein / MOSS Image templates yet (they need an export from the user's ComfyUI).
- Updates read the releases of the repo in `app_config.json`. While that repo is private the program needs a token; the Practice Suite solves this with a public releases repo plus a RELEASES_TOKEN secret (`mot-studio-render-releases`).
- The Appearance dialog (24 colour presets) of the Practice Suite is not wired in yet (`ui_theme.py` is already here).

# MOT Studio Render - handover for a new Claude session

State: 1.1.064, 1 January 2027. Update this file when something below changes; the history is in RELEASE_NOTES.md.

Owner: Mouton Burger, MCP Architecture & Interiors (Western Cape, architect, ArchiCAD). Messages are short and voice-typed: interpret the intent, keep replies short and structured, be fast. **Commit locally freely, push only when he says "push"**, then wait for the build and report.

## The project
PySide6 desktop program: ArchiCAD views -> AI images and video. Repo github.com/MoutonBU/mcp-render-studio, branch main. Installers go to the public repo mot-studio-render-releases when the RELEASES_TOKEN secret is set.
- `mot_studio_render.py` main window, `node_canvas.py` + `node_*.py` Workspace cards, `film_studio.py`, `director.py`, `pano_*.py`, `timeline_*.py`, `scene_*.py`.
- Cloud models through the user's own OpenRouter and Comfy keys. Local models through a built-in portable ComfyUI (port 8189, `engine.py`, `model_kits.py`).
- MOT Forge: `forge_window.py` (Qt) and `forge_engine.py`, which runs a hidden Blender with `mot_fusion/engine_server.py`.
- **MOT Flora is a separate program since 1.1.061** (repo MoutonBU/mot-flora, Electron). The last version with Flora inside is tag v1.1.060. `flora_link.py` is the link: a shared folder `~/MOT_Studio_Render/flora_link`, described at the top of that file and in `desktop/host/scene_link.py` of mot-flora. Change both sides together.
- User data is in `~/MOT_Studio_Render`.

## Release process
1. Set RELEASE_NUMBER (no line break needed) and add a `## X.Y.Z` section on top of RELEASE_NOTES.md.
2. Tests: `QT_QPA_PLATFORM=offscreen python -m pytest test_*.py`. A failing test stops the release.
3. Push to main. CI runs only when RELEASE_NUMBER changes. Look at it with `gh run list -R MoutonBU/mcp-render-studio -L 1`.
- `release_kind.py` decides: a **quick update** (only .py and notes changed, fewer than 12 program files and 2500 lines since the last installer, no new imports) or a **full installer** (everything else, or `[full]` in the commit message). `[quick]` skips the size rule.
- A quick update only fits the installer it was measured against. The last installer is 1.1.061.
- Quick updates load from `~/MOT_Studio_Render/code_update`, `mot_fusion` included.
- Commit with the author of the previous commit and the trailer `Co-Authored-By: Claude <noreply@anthropic.com>`. `gh` GraphQL may be blocked; `gh api repos/...` works.

## Models and prices
- `cloud_catalog.py` reads Comfy's model list and schemas and builds the options of every card (wan_limits, LENGTHS, BFL_SIZES, profile). Raise PROFILE_VERSION when the reading changes. `cloud_models.py` holds the fixed models, RENAMED/current_name and the sizes.
- `openrouter.py`: OpenRouter is used first. ROUTE (pictures), VROUTE and VROUTE_ID (video) map Comfy models to it; `video_route` goes to Comfy when OpenRouter does not take the size or the loose references.
- `render_pricing.py`: image_rate and video_rate work out the price shown before a run. `comfy_prices.py`: prices on Comfy; the newer partner nodes cost 1.43 times the maker's price. `openrouter_costs.json` remembers what a run really cost.
- `brands.py`: the tidy model lists (group_combo, ModelCombo). The text of an item is its key and is saved in cards, so never change it; the short name is only drawn. OLDER folds models away, LABELS gives names the rules cannot make.
- To check a change: import `mot_studio_render` first (it applies the catalogue), then build request bodies and compare them with the Comfy schemas. No paid runs without asking.
- Kling 4.5 Preview: 1-9 reference pictures, or start / end frame, not both. Reference clips need Kling 4.0.

## Account system
Supabase project mcp-accounts (erfgsisfvttercpytsnq, eu-west-2, free plan, same accounts as the Practice Suite). Table rs_access (user_id, email, name, status, token, requested_at, notified_at, decided_at, last_seen, note, expires_at); rs_access_status() returns pending/approved/denied/expired/none. Edge functions: rs-access (JWT, emails the admin), rs-decide (token links), rs-admin (JWT, admin only: list/approve/deny/note/expire). Secrets are set by the user in the Supabase dashboard: ADMIN_EMAIL, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS. In the program: `account.py` (login, gate, Administrator panel, Sign out). Second copy with another login: `--profile test`.
Manual SQL: `select rs_approve('email')`, `select rs_deny('email')`.

## Open
1. Real Windows checks that cannot be done from a cloud session: the model lists on his screen, the link with MOT Flora, local models on his cards.
2. Subscription / API points: blocked on Comfy's written answer on reselling (Comfy ToS 3(i) bars sublicensing).
3. Offered, not asked for yet: a "test my models" button, ArchiCAD screenshot folder watch, material library, full project cost in dollars and rand, a report-a-problem button.

## Technical rules learned
- Never QTimer.singleShot from a worker thread: use a Signal.
- Hover effects inside QGraphicsProxyWidget cards must be style-sheet only.
- Supabase serves edge-function HTML as text/plain, so the admin UI lives in the program.
- Comfy API workflow placeholders: {{prompt}} {{seed}} {{width}} {{height}} {{image}} {{markup}} {{mask}}.
- Native ComfyUI needs a build newer than v0.41.3 for MOSS (CLIPLoader type moss_image, ModelSamplingAuraFlow shift 1, EmptyFlux2LatentImage).
- H3 video prompts: plants never pop in or grow; everything stays frozen unless he asks for wind.

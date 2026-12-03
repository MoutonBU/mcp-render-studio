# MOT Studio Render - handover for a new Claude session

Owner: Mouton Burger, MCP Architecture & Interiors (Western Cape, architect, ArchiCAD). Messages are short and voice-typed: interpret the intent, keep replies short and structured, be fast.

## The project
PySide6 desktop app "MOT Studio Render": ArchiCAD screenshots -> AI images/video. Cloud models via the user's Comfy API key; local models via a built-in portable ComfyUI engine (port 8189).
Repo: github.com/MoutonBU/mcp-render-studio (user should rename to mot-studio-render by hand). Branch main. Local clone was /home/claude/render-studio (re-clone with gh).

## Release process
- Bump RELEASE_NUMBER and add a "## X.Y.Z" section plus "Current version: X.Y.Z" at the top of RELEASE_NOTES.md. CI builds the installer only when RELEASE_NUMBER changes.
- Check the build: `gh run list -R MoutonBU/mcp-render-studio --limit 1` (the gh release list gives 403).
- Before releasing run the tests (test_media, test_undo, localopts were kept in /tmp/t, not in the repo; they simulate the canvas with fake threads, offscreen Qt).
- Commit trailers: Co-Authored-By: Claude <noreply@anthropic.com>

## Account system (done)
Supabase project mcp-accounts (erfgsisfvttercpytsnq, eu-west-2, free plan, same accounts as the Practice Suite). Table rs_access (user_id, email, name, status, token, requested_at, notified_at, decided_at, last_seen, note, expires_at); rs_access_status() returns pending/approved/denied/expired/none. Edge functions: rs-access (JWT, emails the admin), rs-decide (token links), rs-admin (JWT, admin only: list/approve/deny/note/expire). Secrets set by the user in the Supabase dashboard: ADMIN_EMAIL, SMTP_HOST mail.motstudio.co, SMTP_PORT 465, SMTP_USER m@motstudio.co, SMTP_PASS. Admin = m@motstudio.co. In the app: account.py (login, gate, Administrator panel, Sign out). Second copy with another login: `--profile test`.
Manual SQL: `select rs_approve('email')`, `select rs_deny('email')`.

## Released this stretch (1.0.77 - 1.0.88)
Hover spotlight on cards, login + admin approval, Sign out, admin panel (notes, expiry, search), lighter workspace with glow/grid/shadows, GPU detection (Models page shows the card; cards under 10 GB start the engine with --lowvram), MOSS Image model kits (int8, bf16), search of all drives for existing text encoders/VAEs before downloading (model_kits.find_existing/adopt), ratio list + 0.5K-4K size + Seed box for local image models (node_canvas.local_size, GenNode.local_opts).

## Version 1.0.89 (written, tested offscreen, committed in this handover commit)
- Prompt box is resizable (PromptGrip drag handle; GenNode.set_prompt_h; saved as prompt_h).
- "Write prompt for model" tick: local_ai.write_prompt_for + STYLES (MOSS, FLUX, Qwen, Z-Image, SDXL/SD3.5) rewrite the brief through the local writing assistant (Gemma/Qwen via llama) before generating; implemented in Canvas._write_then_start. Not tested with the real assistant or on a real Windows machine.

## Still to do
1. Local image model kits for FLUX (klein 4B/9B), Qwen-Image, Z-Image: add to model_kits.KITS with image=True, build=<workflow function like moss_wf>, files from the Comfy-Org repos (read exact file names via huggingface.co/api/models/<repo>/tree/main/<folder>); the kit dialog and finish() already support image kits (wf_name). Use {{prompt}} {{seed}} {{width}} {{height}} placeholders so the new ratio/size/seed controls work.
2. Subscription / API points system (blocked on Comfy's written answer on reselling; Comfy ToS 3(i) bars sublicensing; the user must send the Comfy Contact Sales form incl. the MiniMax H3 commercial licence question). Plan: points + plans, server proxy holding the Comfy key, payments via Paystack/PayFast/Paddle.
3. Real Windows/hardware testing of H3, MOSS, drive search, --lowvram. The user's slow render (10 s 1080p on H3) still lacks his GPU model (the Models page now shows it).
4. User-side housekeeping: rename the repo, delete stray v1.0.33/v1.0.34 releases, test the two-copy approval flow.
5. Ideas offered (not started): material swap by brush, before/after slider, client presentation PDF sheet, ArchiCAD screenshot folder watch, style memory/reference picture, floor plan colouring, first-run tour, per-user usage in the Admin panel.

## Technical rules learned
- Never QTimer.singleShot from a worker thread: use a Signal.
- Hover effects inside QGraphicsProxyWidget cards must be style-sheet only.
- Supabase serves edge-function HTML as text/plain, so admin UI lives in the app.
- Comfy API workflow placeholders: {{prompt}} {{seed}} {{width}} {{height}} {{image}} {{markup}} {{mask}}.
- Native ComfyUI needs a build newer than v0.41.3 for MOSS (CLIPLoader type moss_image, ModelSamplingAuraFlow shift 1, EmptyFlux2LatentImage).

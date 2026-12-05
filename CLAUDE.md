# Solo Production Hub — Governance (non-negotiable)

## Token saver
- Respond concisely in English. Output code/actions directly. No fluff, no repeating the prompt.

## Ask first
STOP and ask (1–2 short bullets) before:
- Any major refactor.
- Installing system tools/libraries (e.g. `ffmpeg`, `faster-whisper`, Homebrew packages).
- Modifying more than 2 files at once.
- Expanding scope beyond the request.
- Committing/pushing is only done when the user asks.

## Zero-mess architecture
| Path | Purpose |
|---|---|
| `/app` | Flask backend (`python -m app`), `app/requirements.txt` |
| `/app/templates`, `/app/static/{css,js}` | Frontend — small single-purpose files |
| `/data` | JSON DB (`projects`, `presets`, `notebook`, `prompts`, `settings`) + bibles |
| `/scripts/youtube` | Markdown scripts (Gemini Pro research/scripts land here) |
| `/references` | Dropped/pasted images & files |
| `/assets/sfx` | SFX for Shorts |
| `/exports/long`, `/exports/shorts` | Rendered output |
| `/backups` | Timestamped backups (`/backups/capcut`, `/backups/scripts`) |
Keep root clean: only `CLAUDE.md`, `USER_MANUAL.md` (creator guide, served at `/api/manual`), `.gitignore`, `Launch_Dashboard.command`.

## Modularity
- One feature per CSS/JS file; one blueprint per backend area. Edit the smallest section possible.

## CapCut safety
- Drafts: `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/`
- ALWAYS copy the entire draft folder to `/backups/capcut/<draft>__<YYYYMMDD-HHMMSS>` before any modification, overwrite or restore.
- Reference drafts are READ-ONLY: never edit them; new work goes into a new draft.

## Changelog rule
- Every feature upgrade MUST prepend a short dated entry (`## vX.Y — YYYY-MM-DD`, newest first) to `/data/CHANGELOG.md` and bump the version. The top-bar "What's New" badge reads it.
- At the end of every major feature upgrade, Claude also adds a concise entry to the top of `/data/session_recall.json` (fields: `id`, `title`, `tag` = `Claude Code`, `date`, `summary`, `decisions`, `next_steps`, `prompt`, `created`, `updated`) so the chat can be resumed from Second Brain → Chat & Session Recall.

## Workspaces
- **YouTube only:** `YouTube: Long` (8–15 min), `YouTube: Shorts` (≤59s), `YouTube: Affiliate` (Coming Soon). Pure Zaimi content.
- `(Roblox Malaysia)` goes on gaming titles only (Long + Shorts), never on Affiliate/product titles (use `#SetupGaming`).
- **PRISM+ is retired** (contract ended 2026-12). Its preset, cards, prompts and notes are archived in `/data/prism_archive.json`; `prism_bible.md` and `/scripts/prism` stay on disk but are hidden from the UI. Never re-add PRISM+ content or targets unless the user asks.

## Active modules (`/app`)
| File | Role |
|---|---|
| `longform.py` | Raw folder → CapCut 16:9 draft. Mode A merges folder into 1 episode; Mode B = 1 draft/file. Audio split per stream (`Mic`,`Game`,`Discord`) to `.wav`; voice cut uses **Track 0 (mic) only**: silences >1.5s removed, 0.25s padding; optional intro trim (default 20s, 15–30). Video + all audio tracks share identical timestamps. |
| `capcut_template.py` | 📐 Template Draft Builder (Long-Form card → Template): copies one of Zaimi's CapCut drafts (READ-ONLY) to a NEW draft, swaps the main video for the raw cut on the voice WAVEFORM (`tracks.voice_segments`: flat = voice p95 − 28 dB → cut; modes `MODES` Basic / Performative + punch-in zoom 125% via `voice_peaks`; options UI `editopts.js` (one ⚙️ dropdown: Cut / Look / Sound + summary); files named `… p1`/`… p2` are joined losslessly by `combine()` into one draft, grouped by `longform.group_parts`), `tighten()` keeps best ~30-60s blocks to Target (min), loops BGM, repeats Subscribe stickers, registers in `root_meta_info.json` (backed up). Never exports. |
| `profanity.py` | 🤬 Bahasa kasar finder: Whisper transcript (cached, `fix_slang`) → words from `/data/profanity.json` (✏️ Words, `/api/lab/profanity`). Template/AIO option `kasar` = list / bleep (mic muted + Bleep track) / mute / cut; `capcut_template._remarks()` adds a red **Remarks** text track (proto `/data/capcut_text_proto.json`) for Zaimi to check + delete. |
| `sfx.py` | 🔊 Auto SFX: Zaimi's SFX folder (default `~/Content Stuff/bahan edit/SFX`, READ-ONLY, linked in place; `/data/sfx_library.json` = folder + cached lengths) sorted by filename into kejut/lawak/gagal/menang, offensive names blocked, ≤5s; `pick()` = `voice_peaks` + Whisper words ±2.5s → mood. Template/AIO option `sfx` off/sikit/sedang/banyak → **SFX** track. |
| `framing.py` | 🖼 Fill frame: `content_box()` = area that moves across sampled frames, minus median-dark rows/cols (black bars + Roblox title bar); `fill()` = CapCut clip scale + transform (half-canvas, y up) covering 16:9. Option `fill` (default on). |
| `hype.py` | 🎬 Cold open + 💬 Pop-up text: `teaser()` = loudest ~6s of voice (after 20s, not the last 90s = outro) → first in the draft + 0.8s TV-static glitch (`~/Content Stuff/bahan edit/Video`), all tracks shifted; `popups()` = shouted keywords (`POP`, cached Whisper words) → yellow outlined text via `capcut_template._texts()` (all Hub text = **Poppins** from `~/Poppins`, copied to the draft's `Resources/hub_fonts`). Options `coldopen` / `popups` (on in Performative). |
| `synth.py` | 🎛 Hub Synth SFX: 12 copyright-free sounds generated with numpy/scipy (boom, impact, whoosh, swoosh, riser, ding, pop, blip, glitch, heartbeat, ticktock, fail) → `assets/sfx/hub_synth/` (subfolder: Shorts picker ignores it). `capcut_template._hub_sfx()` = pop on pop-ups, whoosh on the cold-open glitch. |
| `retakes.py` | 🔁 Ulang cakap: repeated 3–6 word phrases within 12s (cached Whisper words); retake = mic waveform flat ≥0.4s between them and span ≤6s (else emphasis). Option `retake` off / mark (Remarks) / cut (first attempt removed, rest marked). `intro_outro()` (option `introoutro`, default on): `countdown_end()` cuts the opening 3,2,1,START; `intro_stumbles()` cuts restarted intro lines (first 30s, ≥2 real words); `outro_stumbles()` cuts first tries of lines repeated within 15s after his sign-off (`SIGNOFF`). |
| `aio_inbox.py` | 📥 AIO Inbox watcher (thread from `create_app`, 30s poll, `/data/aio_inbox.json`): new videos in the chosen folder (stable 60s) → one at a time, Lab idle → `capcut_template.build` with the **AIO Draft** template. Existing files only on 🔨. Panel `aio.js` in the Long-Form card; API `/api/lab/aio`. |
| `tracks.py` | Reads every OBS audio stream's FULL waveform → Mic / Mix / Game / Discord / Empty / duplicate (loudness, Silero VAD, level between words, same-waveform check) and extracts each real one to a 48 kHz WAV (`exports/long/<draft>/audio/`) for its own CapCut track (video audio muted); `speech_segments()` = VAD dialogue cut that works on a mix. |
| `capcutdraft.py` | Client for local VectCutAPI (`tools/capcut-mcp-server`, :9001, auto-started). `text()` helper defaults to safe-zone `y=-0.25`, width 0.80. Builds 1920x1080 drafts with `Video` + one audio track per stream. Backs up an existing draft to `/backups/capcut` before overwrite. Never exports. |
| `tracker.py` | Advance Clip camera (OpenCV + FFmpeg): `analyze()` = global-motion-compensated action centroid at 10 Hz → avatar-locked pan (centre anchor, ≤25% width and ≤ half-window − avatar margin, 2-stage EMA) + punch-in zoom envelope (audio+visual peaks, 385–410%, 1.5–3s hold, base ≥ cover zoom). `render()` = per-frame sub-pixel warp → 1080x1920 H.264; `keyframes()` = CapCut `uniform_scale` + `position_x/y` (half-canvas units, y up). Slicer `camera` opt: `center` / `track` / `capcut` (`capcutdraft.short_draft`). |
| `highlights.py` | Smart Highlight Detector with 5 vibes (Mix, Panic, Funny, Epic via scene-change, Story via dialogue density): RMS spikes + Malay keywords → top-N non-overlapping windows (25–58s), starting 3s before the hook. Reason strings start with the `[VIBE TAG]`. |
| `shortmeta.py` | Offline `_meta.md` generator: vibe-aware ALL-CAPS title, 2-sentence Malay description, socials footer, pinned `Nama Map`. |
| `llm_titler.py` | Local AI Titler (offline, child process, loads once per batch): `mlx-vlm` **Gemma 4 12B** (`mlx-community/gemma-4-12B-it-4bit`) → **Qwen3.5 9B** (`mlx-community/Qwen3.5-9B-MLX-4bit`), both see 3 frames/clip; Qwen2.5 (`mlx-lm`) only if still on disk; never downloads mid-batch (`_cached`). `villain()` maps video name → transcript → OCR to the villain used instead of NPC: people roles → Malay word (atuk, nenek, cikgu…), any other villain in the video name keeps that exact word (LOCUST, never BELALANG); `video_villain()` = the video-name word he says most (≥3x) in the full transcript, set once per batch as every clip's villain; typo map = `/data/malay_slang_map.json` (`fix_typos`) on titles, descs and titler input; strict BM prompt + `INDO` filter; titles end `(Roblox Malaysia) #shorts #robloxmalaysia`. Gallery `POST /api/gallery/regen` rewrites `_meta.md` + renames clip files, no re-render. |
| `media.py` | ffmpeg/ffprobe/whisper helpers, rough-cut, Shorts slicer. Full Zoom 9:16 = CapCut scale math (`scale=-2:round(608*zoom/100)` → crop → pad to 1080x1920, default 315%) or blurred fit. `-14 LUFS` loudnorm (`LOUDNORM`, Shorts toggle + `youtube_loudnorm` setting). `grab_frames()` = 5 sharp frames. FFmpeg 9: use `-/filter_complex` and `-fps_mode` (old `-filter_complex_script`/`-vsync` removed). Subtitles: ASS in the YouTube Shorts safe zone (`Alignment=2`, `MarginL=60`, `MarginR=150`, `MarginV=480`, auto-wrap); `.srt` always saved. Whisper gets ffmpeg-decoded audio (avoids PyAV `metadata_errors` bug). Slicer Whisper: model from the card (`large-v3-turbo` default / `base`), language `auto` (None) or `ms`, `vad_filter=True`, `ZAIMI_PROMPT` + context; words pass `fix_slang()` (`/data/malay_slang_map.json`, edited in Studio → Bibles) before highlights, `.srt`/`.ass` and `_meta.md`. Subtitles default to off; the transcript still drives highlights and snapping. |
| `archive.py` | Archive Batch Queue: status only (`pending` / `rough_cut` / `shorts`) in `/data/archive_tracker.json`. "Move Exports to Mac Trash": matches a source's exports by Lab naming, gathers them into `exports/Removed by Claude - <date time>/`, moves that folder into `~/.Trash` (no Finder AppleScript: on iCloud Documents it hangs or offers permanent delete), logs to `/data/trash_log.json`. Never permanent delete; never touches source files. |
| `routes/lab.py`, `routes/system.py` | Lab jobs + archive endpoints; health (`/api/health`) and changelog (`/api/changelog`). |
| `title_memory.py` | 🧠 Learn From My Edits: Gallery Copy of a Short's Title/Description (`POST /api/gallery/learn`) saves Zaimi's final version to `_meta.md` + `/data/title_learnings.json` (edited vs approved); `prompt_block()` feeds his newest titles, AI→Zaimi corrections and descs into the titler system prompt. Titler collab: Gemma 4 all clips → unload → Qwen3.5 rescues failed/flawed ones. |
| `routes/brain.py` | Second Brain (`/api/brain`): daily check-ins, weekly targets (YouTube workspaces only), learnings → `/data/second_brain.json`; learnings also exported to `/data/learnings.md`. |
| `routes/gallery.py` | Live Export Gallery (`/api/gallery`): lists `exports/shorts/*/*.mp4` + `exports/long/*.mp4` with parsed `_meta.md`/`.srt`, streams previews (Range, `/exports` only), grabs frames (`media.grab_frames` → `exports/thumbnails/`), trashes a clip + companions via `archive.trash_into_folder`. |
| `toolbox/` + `routes/toolbox.py` | Daily Toolbox server tools: `@tool(id, cat, …)` registry in `toolbox/__init__.py`; `images.py`, `pdf.py`, `av.py`, `business.py`. `POST /api/toolbox/run/<id>` (multipart → file/ZIP or JSON), temp work dir auto-cleaned after 3h. Usage personalization (`counts`, `recent`, `last_params`, `by_type`, `hours`, `modes`, `pinned`) → `/data/toolbox_prefs.json`. |
| `routes/recall.py` | Chat & Session Recall (`/api/recall`): sessions in `/data/session_recall.json`; `/resume/<id>` prompt, `/context?id=&download=1` = CLAUDE.md + learnings + latest changelog + session. |
| `routes/arsenal.py` | `/api/arsenal`: live status of MCP servers (`~/.claude.json`, `.mcp.json`) + codebase-memory index stats, FFmpeg, Faster-Whisper, Local AI Titler (active model), Local AI Models on disk (size, ⏳ incomplete), slang map, skills, tabs + trigger prompts. |

## Dashboard (v4.0, 2 modes)
- Header mode switch (`toolbox.js`, `body[data-mode]`, localStorage `mode`): **🎬 Creator Studio** (7 tabs) / **🧰 Daily Toolbox** (`#toolboxView`).
- Daily Toolbox: server tools + client tools (`toolbox-tools.js`, QR encoder `qr.js`), dropzone/⌘V, ⌘K tool search, runner dialog `#toolModal`, ⚡ Quick Actions strip (`#quickBar`, both modes, scored by count/recency/hour). Styles `toolbox.css`.
- Tabs: Pipeline, Automation Lab, Script & Bible Studio, Moodboard, CapCut Vault, Prompt Vault, Second Brain (`brain.js`, `brain.css`; Chat & Session Recall panel = `recall.js`, `recall.css`).
- Automation Lab = 4 cards: Long-Form Draft Builder, Smart Shorts Slicer, Archive Batch Queue, Live Export Gallery & Publish Kit (`static/js/lab.js`, `archive.js`, `gallery.js`).
- Top bar: mode switch, health badges (`health.js`), What's New + version badge (`changelog.js`), 💬 Recall, 🧰 Arsenal modal (`arsenal.js`). Both modals have **📘 User Manual** (`manual.js`, `#manualModal`).

## Resilience (v4.0)
- Slicer: each clip renders in `media._render_clip()`; a failure is logged (⚠️ skipped) and the batch continues; titler errors fall back to `malay_titler.analyze()` titles. Long-Form skips unreadable / audio-less files.
- RAM: `start_job` `finally` → `media.free_ram()` (Whisper + EasyOCR + gc); the local AI titler is a child process (unload + `gc.collect()` + `mx.clear_cache()`, then exit); 🛑 Stop also calls `llm_titler.kill()`.
- ⚡ Lite Mode (`lite_mode` setting, default 1): titler `mx.set_memory_limit` 9 GB, Gemma rescues itself (no 2nd model), 2 frames @512px, `taskpolicy -c utility`; Hub `os.nice(5)`; job threads utility QoS (`lab._utility_qos`).
- Titles: Malaysian Malay only (`INDO` swap map in `llm_titler.py`), no Shopee tags on gaming content, full title ≤ 100 chars (`fit()`).

## Memory & skills
- Start of session: read `/data/learnings.md` (channel rules from Second Brain) instead of re-reading the bible.
- Local skills in `/.claude/skills/`: `cut-video` (Long 8–15 min tight cuts), `roblox-reels` (Shorts pacing/captions/meta), `thumbnail-grabber`, `audio-master-lufs` (-14 LUFS), `archive-housekeeper` (safe Trash-only cleanup). Self-written, offline.
- **`codebase-memory` MCP** (`/tools/local_code_memory.py`, stdlib only, registered in `~/.claude.json`): use its `overview`, `list_routes`, `find_symbol`, `file_outline`, `search` tools to map the repo before reading whole files. Index auto-refreshes on file changes.
- Third-party installers are only run by the user, never by Claude. `file-organizer` was dropped (not needed).

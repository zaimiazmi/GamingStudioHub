# Solo Production Hub — Governance (non-negotiable)

## Token saver
- Respond concisely in English. Output code/actions directly. No fluff, no repeating the prompt.

## Ask first
STOP and ask (1–2 short bullets) before:
- Any major refactor.
- Installing system tools/libraries (e.g. `ffmpeg`, `faster-whisper`, Homebrew packages).
- Modifying more than 2 files at once.
- Expanding scope beyond the request.

## Zero-mess architecture
| Path | Purpose |
|---|---|
| `/app` | Flask backend (`python -m app`), `app/requirements.txt` |
| `/app/templates`, `/app/static/{css,js}` | Frontend — small single-purpose files |
| `/data` | JSON DB (`projects`, `presets`, `notebook`, `prompts`, `settings`) + bibles |
| `/scripts/youtube`, `/scripts/prism` | Markdown scripts (Gemini Pro research/scripts land here) |
| `/references` | Dropped/pasted images & files |
| `/assets/sfx` | SFX for Shorts |
| `/exports/long`, `/exports/shorts` | Rendered output |
| `/backups` | Timestamped backups (`/backups/capcut`, `/backups/scripts`) |
Keep root clean: only `CLAUDE.md`, `.gitignore`, `Launch_Dashboard.command`.

## Modularity
- One feature per CSS/JS file; one blueprint per backend area. Edit the smallest section possible.

## CapCut safety
- Drafts: `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/`
- ALWAYS copy the entire draft folder to `/backups/capcut/<draft>__<YYYYMMDD-HHMMSS>` before any modification or restore.

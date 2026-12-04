# Changelog

## v2.2 — 2026-12-04
- **🗑 Move Exports to Mac Trash** on Archive Queue rows marked Rough-Cut Done or Shorts Done. It finds that file's Lab exports (`exports/long/<name>_roughcut_*.mp4`, `exports/shorts/<name>_*/`), shows the exact list to confirm, gathers them into a `Removed by Claude - <date time>` folder and moves that folder to the macOS Trash (Finder, or `~/.Trash` when iCloud blocks Finder). Never deletes permanently; the source video is never touched.
- **Trash log** under the Archive Queue (`data/trash_log.json`): time, source, folder name, items, and where it went.

## v2.1 — 2026-12-04
- **Codebase Memory MCP** (`tools/local_code_memory.py`): tiny offline MCP server, Python stdlib + `ast` only, no installs. Indexes every file, Python function/class, Flask route and frontend `/api` call. Tools: `overview`, `list_routes`, `find_symbol`, `file_outline`, `search`. Registered as `codebase-memory` in `~/.claude.json`; shows green in 🧰 Arsenal.

## v2.0 — 2026-12-04
- **Tab 7: Second Brain** (`data/second_brain.json`): daily check-in & wins (recorded, edited, wins, blockers, brain dump), weekly targets for YouTube Long uploads, Shorts batches and Affiliate milestones, and channel learnings that auto-export to `data/learnings.md` for new Claude sessions.
- **🧰 Arsenal** button in the top bar: live status of MCP servers, FFmpeg, Faster-Whisper, skills and all 7 tabs, with green `100% Offline` badges and 1-click **Copy Trigger Prompt**.
- **Local skills** `cut-video` and `roblox-reels` in `.claude/skills/` (written from the YouTube bible, no downloads).
- Smart Shorts Slicer (vibes, sentence snapping, subtitle toggle, character vocabulary, safe zone, `_meta.md`) confirmed complete from v1.7–v1.9.

## v1.10 — 2026-12-04
- **YouTube-only hub:** PRISM+ workspace retired. Its preset, 8 cards, 3 prompts and 2 notes are archived to `data/prism_archive.json` and hidden from the Kanban filter, Studio, card drawer and Notebook.
- **Long target is now 8–15 min** (preset, QC, bible). **Affiliate titles drop `(Roblox Malaysia)`** and use `#SetupGaming` tags.

## v1.9 — 2026-12-04
- **Speech-safe clip boundaries:** clip start snaps to the start of a complete Whisper segment (−0.3s breath); end snaps to the last complete segment within 58.5s (+0.4s, ≤59.0s). Clips never begin or end mid-sentence; snapped clips are re-checked for overlap.

## v1.7 — 2026-12-04
- **Highlight Vibe** dropdown (offline): All-Rounder Mix (default), Panic & Jump-Scares, Funny & Instant Regret, Epic & Clutch (scene-change action), Story & Chaos Hooks (dialogue density). Windows stay 25–58s, non-overlapping.
- `_meta.md` titles/descriptions are tailored per vibe tag (`[PANIC]`, `[FUNNY FAIL]`, `[EPIC CLUTCH]`, `[STORY HOOK]`).

## v1.6 — 2026-12-04
- **YouTube Shorts Safe Zone (1080x1920):** burned-in subtitles now `Alignment=2`, `MarginL=60`, `MarginR=150`, `MarginV=480` with auto-wrap (replaces dead-center). CapCut text helper defaults to `y=-0.25`, width `0.80`. Rules documented in the YouTube bible.
- Dropdown renamed `With Safe-Zone Subtitles` / `No Subtitles` (v1.5 features: `.srt` export, Context/Character vocabulary, auto `_meta.md`).

## v1.5 — 2026-12-04
- **Shorts subtitles:** `With Centered Subtitles` vs `No Subtitles` (no burn-in, for CapCut Auto Captions); `.srt` is always saved next to each clip.
- **Context / Character Names** field → Whisper `initial_prompt` (+ filename), `language="ms"`.
- **Auto `_meta.md`:** ALL-CAPS Zaimi title `(Roblox Malaysia) #shorts`, 2-sentence Malay description + TikTok/Instagram footer, pinned `Nama Map` comment.

## v1.4 — 2026-12-04
- **What's New** modal with version badge and "new" dot; changelog rule added to CLAUDE.md.
- **System Health** badges in the top bar (FFmpeg, Faster-Whisper, CapCut path, GitHub sync).
- **Automation Lab** consolidated into 3 cards; **Archive Batch Queue** tracks Pending / Rough-Cut Done / Shorts Done.
- Shorts slicer: Smart Highlight toggle, Keep Original Audio vs Inject SFX.

## v1.3 — 2026-12-04
- **Long-Form Raw → CapCut Draft Builder**: Mode A merge / Mode B per file, Mic·Game·Discord track split, mic-only voice cut (>1.5s silence, 0.25s padding), optional intro trim, 1920x1080 multi-track draft via VectCutAPI.

## v1.2 — 2026-12-04
- **Smart Highlight Shorts Slicer**: audio peaks + Malay keyword scoring, top-N clips, reason saved in `_meta.md`.
- Full Zoom 9:16 at **315% CapCut scale** math; centered subtitles (`Alignment=5`); fixed Whisper `metadata_errors` crash.

## v1.1 — earlier
- **YouTube Studio Analytics rules** in the YouTube bible; **Reference Notebook** (Moodboard) for images, stickies and links.

## v1.0 — earlier
- **Kanban Pipeline** across YouTube Long / Shorts / Affiliate and PRISM+, script studio, CapCut Vault with Time-Machine backups, prompt vault.

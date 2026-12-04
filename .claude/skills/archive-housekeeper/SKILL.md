---
name: archive-housekeeper
description: Safe cleanup of GamingStudioHub exports and archive files. Moves finished exports to the macOS Trash in a "Removed by Claude - <date time>" folder, never deletes permanently, never touches source videos or CapCut reference drafts. Use when asked to clean up, free space, or tidy exports.
---

# archive-housekeeper (local, offline)

## Golden rules
1. **Never permanently delete.** No `rm`, no emptying Trash. Only move to the macOS Trash.
2. **Never touch sources:** `/raw/**`, archive source videos, `/references`, `/assets`, and CapCut drafts (reference drafts are read-only; back up any draft to `/backups/capcut/<draft>__<YYYYMMDD-HHMMSS>` before changes).
3. Only paths inside `/exports` may be moved, and always as a group in `exports/Removed by Claude - <YYYY-MM-DD HH.MM.SS>/` that keeps `long/`, `shorts/`, `thumbnails/` structure.
4. Every move is logged to `data/trash_log.json` (shown as **🗑 Trash log** in the Archive Queue card).
5. Show the user the exact list and get a yes before moving anything.

## Tools that already do this
- Archive Queue row → **🗑 Move Exports to Mac Trash** (Rough-Cut Done / Shorts Done): `app/archive.py::trash_exports`.
- Export Gallery card → **🗑 Move to Mac Trash** (clip + `_meta.md` + `.srt` + frames): `app/routes/gallery.py::trash`.
- Shared helper: `app/archive.py::trash_into_folder(paths, source)`. Moves straight into `~/.Trash` (restore by dragging out). Finder AppleScript delete is not used: on iCloud Documents it hangs or offers a permanent "delete immediately" dialog.

## Before cleaning
- Check disk space (top bar), list candidates oldest-first, confirm they're uploaded (card in Pipeline at **Published**).

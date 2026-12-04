---
name: thumbnail-grabber
description: Pull the 5 sharpest, high-action frames from a Zaimi export for Rule-of-3 YouTube thumbnails, offline with FFmpeg. Use when asked for thumbnail frames, stills or screenshots from a clip.
---

# thumbnail-grabber (local, offline)

## How
- Dashboard: Automation Lab → **🎬 4 · Live Export Gallery** → **🖼 Grab 5 Sharp Frames** on a card.
- Code: `app/media.py::grab_frames(src, outdir, n=5)` → `exports/thumbnails/<kind>__<folder>__<clip>/frame_NN_<t>s.jpg`.
- Method: ~80 candidates (scene changes > 0.25 + even spacing) → Laplacian-variance sharpness, dark frames penalised → best 5, spaced apart → full-res JPG (`-q:v 2`). Re-running replaces the old frames.

## Pick for Rule of 3 (from `data/youtube_bible.md`)
1. Zaimi's avatar with an extreme face (shock/panic).
2. One big threat (ikan paus, nenek/cikgu seram, monster).
3. Room for 2–3 bold yellow/red words with a thick black stroke.
- Prefer frames where the threat is large and in focus; skip busy frames with many small characters.

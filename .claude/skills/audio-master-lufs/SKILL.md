---
name: audio-master-lufs
description: Master Zaimi exports to YouTube loudness (-14 LUFS integrated, -1.0 dBTP, LRA 11) with FFmpeg loudnorm, offline. Use when audio is too quiet/loud, when checking loudness, or before upload.
---

# audio-master-lufs (local, offline)

## Where it runs
- **Shorts:** Smart Shorts Slicer toggle **-14 LUFS YouTube Loudnorm** (default on) → `opts["loudnorm"]` in `app/media.py::slice_shorts`. Applied after the SFX mix, so the final clip hits the target.
- **Rough-Cut:** `youtube_loudnorm` in Studio Settings (`1` on, `0` off) → `app/media.py::rough_cut`.
- Filter: `loudnorm=I=-14:TP=-1.0:LRA=11` (`media.LOUDNORM`), output resampled to 48 kHz AAC 192k.

## Check a file
```bash
ffmpeg -hide_banner -nostats -i clip.mp4 -af ebur128=framelog=quiet -f null - 2>&1 | grep " I:"
```
Target: `I: -14.0 LUFS` (±0.5 is fine for single-pass loudnorm).

## Rules
- Voice must stay clear over game audio and SFX; screams must not clip (TP -1.0 protects this).
- Never re-normalise an already mastered file twice in a chain.

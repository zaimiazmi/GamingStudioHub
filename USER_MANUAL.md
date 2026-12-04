# Production Hub — Creator Quick-Start & Troubleshooting

Everything runs **100% offline on your Mac**. Nothing is uploaded anywhere.

---

## 1. Start the Hub

- Double-click **`Launch_Dashboard.command`** (in the GamingStudioHub folder).
- It opens **http://127.0.0.1:5050** in your browser. Keep the Terminal window open while you work. Close it to stop the Hub.
- Top bar check: the four badges (**CapCut Drafts Path · FFmpeg · Faster-Whisper · GitHub Sync**) should be green.

Two modes, switched at the top left:

| Mode | Use it for |
|---|---|
| 🎬 **Creator Studio** | YouTube work: Pipeline, Automation Lab, Scripts, Moodboard, CapCut Vault, Prompts, Second Brain |
| 🧰 **Daily Toolbox** | Everyday file jobs: images, PDFs, audio/video conversions, QR codes, calculators |

---

## 2. Daily Shorts (Smart Shorts Slicer)

**Creator Studio → Automation Lab → card 2 · Smart Shorts Slicer**

1. **Browse…** and pick your recorded video.
2. **Game**: the map name. It goes into the pinned comment (`Nama Map: …`).
3. **Max clips**: `0` = Auto (every good moment). Type a number to cap it.
4. Leave the rest on default unless you need it:
   - **Framing:** Full Zoom 9:16
   - **Clip Camera Mode:** *Standard Center Lock* (fast). *Advance Clip* follows your avatar with punch-in zooms, but is slower.
   - **Language:** Auto-Detect. **Whisper Model:** large-v3-turbo.
   - **Highlight Vibe:** All-Rounder Viral Mix
   - **Subtitles:** No Subtitles (use CapCut Auto Captions). **-14 LUFS:** on.
5. Click **Slice Shorts** and watch the log. The 4 stages:
   1. Transcribe (the first run of a video takes a few minutes; re-runs are instant from the cache)
   2. Find moments
   3. Read the screen
   4. **Gemma 4 12B** (local AI, offline; Qwen3.5 9B as backup) looks at 3 frames per clip, finds the villain (atuk, nenek, hantu…) and writes the file names, titles and descriptions, then renders the clips
6. Results land in `exports/shorts/<video>_<date-time>/`. Each clip has 3 files:
   - `NN_ZAIMI_<EVENT>_MMmSSs.mp4`: the Short
   - `…_meta.md`: title, description, pinned comment, transcript
   - `….srt`: captions for CapCut

**Title rules (automatic):**
- ALL-CAPS hook in Malaysian Malay / Manglish, ending `(Roblox Malaysia) #shorts #robloxmalaysia`. The full title is always ≤ 100 characters.
- Description: 2 sentences, your socials, then `#roblox #robloxmalaysia #zaimi #shorts`.
- No Indonesian words and no Shopee tags.

## 3. Publish from the Live Export Gallery

**Automation Lab → card 4 · Live Export Gallery & Publish Kit**

- Each clip card shows: a `<video>` preview + **Copy Title / Copy Description / Copy Pinned Comment / Copy Full Captions**.
- **✨ Fix / Regenerate Metadata**: rewrites the title, description and file name for that one clip, offline, with no re-render.
- **✨ Whole batch**: the same, for every clip in that folder.
- **🖼 Grab 5 Sharp Frames**: thumbnail stills go to `exports/thumbnails/`.
- **🗑 Move to Mac Trash**: removes the clip and its files (see §6).
- Always give titles a quick read before uploading. The AI can still mix up a detail.

---

## 4. Long-Form → CapCut Draft (8–15 min videos)

**Automation Lab → card 1 · Long-Form Raw → CapCut Draft**

1. **Browse…** to the folder with your raw recordings (`.mp4` / `.mkv`).
2. Choose a mode:
   - **Mode A**: all files merged into 1 episode.
   - **Mode B**: 1 draft per file.
3. **Trim slow intro**: cuts the first 20 s (adjust 15–30).
4. Click **Leave as CapCut Draft**.
   - Audio is split into **Mic · Game · Discord** tracks.
   - Silences > 1.5 s in your mic are cut out, the same on every track.
   - A file without audio is skipped (with a ⚠️ in the log) instead of stopping the whole run.
5. Open **CapCut**. The new draft is in your drafts list. Nothing is exported: you finish it in CapCut.

Your existing CapCut drafts are **never edited**. A backup goes to `backups/capcut/` before anything is overwritten.

---

## 5. Daily Toolbox

Switch to **🧰 Daily Toolbox** (top left).

- **Drop files** anywhere, or paste with **⌘V**. The Toolbox suggests matching tools.
- **⌘K**: search all tools by name.
- Common jobs: HEIC → JPG, compress/merge/split PDF, remove image background, resize, video → MP3/GIF, QR code.
- ⭐ **Pin** the tools you use most. **⚡ Quick Actions** (top strip) learns what you use at each time of day.
- Results download straight to your browser's Downloads folder. Temp files clean themselves up after 3 hours.

---

## 6. Safe Cleanup

- **Gallery → 🗑 Move to Mac Trash** (one clip), or **Archive Batch Queue → Move Exports to Mac Trash** (one source video's exports).
- Files go to the **macOS Trash** inside a folder named `Removed by Claude - <date time>`. Restore them any time from the Trash.
- Every move is logged (**🗑 Trash log** in the Archive card).
- Nothing is ever permanently deleted, and your **source recordings are never touched**.

---

## 7. Other handy buttons

| Button | What it does |
|---|---|
| 🛑 **Stop & Free RAM** | Stops every running job (FFmpeg, Whisper, the AI titler), unloads models, and gives memory back to the Mac |
| **What's New** | Changelog of every Hub version + latest commits |
| 💬 **Recall** | Saved AI chat summaries: copy a Resume Prompt to pick up where you left off |
| 🧰 **Arsenal** | What's installed (engines, skills, MCP servers) + a ready prompt for each |
| ⇪ **Sync to GitHub** | Backs up your Hub code and data to GitHub |
| **📘 User Manual** | This guide (inside What's New and Arsenal) |

---

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| Page won't open | Double-click `Launch_Dashboard.command` again. If it still fails, restart the Mac and retry. |
| A badge is red | **FFmpeg / Faster-Whisper:** setup is incomplete, so ask Claude to check the `.venv`. **CapCut Drafts Path:** open CapCut once. **GitHub Sync:** the repo has no remote. |
| Mac feels slow / fan loud | Press **🛑 Stop & Free RAM**. Only one Slice or Long-Form job at a time. |
| "No highlight moments found" | The video is too quiet or too short. Set **Max clips** to a number, or turn off the Smart Highlight Detector. |
| A clip shows "⚠️ skipped" in the log | That one clip had a bad frame or audio; the rest of the batch still finished. Re-slice later if you need it. |
| Titles have a wrong word or detail | Click **✨ Fix / Regenerate Metadata**, or edit the text box in the Gallery before copying. |
| Titler says "using transcript fallback" | The AI model couldn't load (low memory). Close other apps and use **✨ Whole batch** afterwards. |
| First slice is slow | One-time downloads: the Whisper model (~1.6 GB) and the 7B titler (~4.3 GB). Later runs are fast. |
| Wrong language in subtitles | Set **Language → Malay (ms)** in the slicer. |
| Need an old title back | Earlier `_meta.md` versions are in `backups/shorts_meta/`. |

**Folders at a glance:**
- `exports/shorts`: Shorts
- `exports/long`: rough-cuts
- `exports/thumbnails`: frames
- `backups/`: safety copies
- `data/`: the Hub's memory (projects, notes, prompts, changelog)

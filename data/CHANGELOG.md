# Changelog

## v4.23 — 2026-12-05 · Intro repeats, black-bar fix, tidy Edit options
- **✂️ Intro clean** now also cuts an intro line you restart in the first 30 s after START ("Jom teman aku berenang… / Jom teman aku berenang…"): first try out, last try kept, Remark `ULANG INTRO/OUTRO`. Needs ≥ 2 real words, so "ni guys lah" is never cut.
- **🖼 Fill frame**: black bars are now found by brightness too (not just motion), so a menu/loading frame can't hide them. Swim For Eggs: zoom 103% → 109%, bars gone.
- **🎬 Cold open** never picks from the last 90 s (your goodbye): Steal KPOP Eggs went from "bye-bye" at 37:06 to the "Jangan kejar saya!" chase at 27:58.
- **⚙️ Edit options dropdown** (AIO + Template): all ticks/selects folded into one dropdown, grouped ✂️ Cut / 🎬 Look / 🔊 Sound, with a one-line summary of what's on.

## v4.22 — 2026-12-05 · ✂️ Intro countdown + outro clean
- New **✂️ Intro countdown + outro clean** in Edit Options (on by default, Template + AIO): your opening **3, 2, 1, START** sync countdown is cut, so the video starts right after it (a short stray line like "guys, jom" before a pause goes too). Only when it's the very first words, so a later "kita start…" is safe.
- **Outro**: from your sign-off ("so macam tu lah guys", "selamat menikmati", "jumpa lagi"…) a line said again within 15 s loses its first try (last one kept) and gets a Remark `OUTRO: ulang dah potong`. Gameplay repeats before the sign-off are never touched.
- Test (Don't Wake Grandma!): video now starts at 0:18; outro had no stumbles, nothing cut.

## v4.21 — 2026-12-05 · 🔁 Ulang cakap (retake finder)
- New **🔁 Ulang cakap** in Edit Options: finds phrases you say twice within 12 s (Whisper transcript). A real pause in your mic wave before the 2nd time (≥ 0.4 s, within 6 s) = **retake** (stumble); said straight through = **emphasis** ("Nenek masih kejar, nenek masih kejar!").
- **📝 Mark**: every repeat gets a Remark (`ULANG: … (retake? semak / sengaja? semak)`). **✂️ Cut**: retakes lose their first attempt (`dah potong`), the rest are marked.
- All Remarks (bahasa kasar + ulang cakap) now share one **Remarks** track. Test (Sneak Out!): 12 repeats → 2 retakes cut, 10 kept and marked.

## v4.20 — 2026-12-05 · 🎛 Hub Synth SFX (copyright-free)
- 12 sound effects generated from scratch by the Hub (no samples, 100% copyright-free) in `assets/sfx/hub_synth/`: boom, impact, whoosh, swoosh, riser, ding, pop, blip, glitch, heartbeat, ticktock, fail.
- Wired in: a **pop** under every 💬 pop-up text, and a **whoosh** into the 🎬 cold-open glitch (new *Hub SFX* audio track; files copied into the draft).
- Kept in a subfolder so the Shorts SFX picker is unchanged.

## v4.19 — 2026-12-05 · 🔤 Poppins everywhere
- Every text the Hub adds to a CapCut draft now uses **Poppins** (your house font): pop-ups = Poppins ExtraBold, remarks = Poppins Bold. The font files are copied into the draft (`Resources/hub_fonts`) so CapCut always finds them.
- Removed the old brand-font link that the text template carried.

## v4.18 — 2026-12-05 · 🎬 Cold open + 💬 Pop-up text
- **🎬 Cold open teaser**: your loudest ~6 s (biggest reaction, after the first 20 s) plays first, then a 0.8 s TV-static glitch from `bahan edit/Video`, then the template intro as usual. Everything else shifts back to make room.
- **💬 Pop-up text**: when you *shout* "alamak", "lari", "weh", "tolong", "jangan", "gila"… a big yellow word with a black outline pops up for 1.2 s (Pop-up track; at most one every 8 s). Uses the cached Whisper transcript.
- Both are on in 🔥 Performative and off in 🟢 Basic; tick them in Edit Options for any build.

## v4.17 — 2026-12-05 · 🔊 Auto SFX + 🖼 Fill frame
- **🔊 Auto SFX** (Edit Options: Off / Sikit / Sedang / Banyak): a sound effect on your biggest reactions, picked from your own `bahan edit/SFX` folder (linked, never copied or edited) on a new **SFX** track (volume 50%). The mood follows what you say around it: *alamak / lari / weh* → kejut, *haha* → lawak, *mati / kalah* → gagal, *dapat / menang* → menang. Only short SFX (≤ 5s); offensive file names are never picked. Performative = Sedang by default.
- **🖼 Fill frame** (on by default): finds the moving game area (skips black bars and the Roblox window title bar) and zooms/shifts the video so the game fills 16:9 (Mac recordings ~116%, 1080p ~108%). Punch-in zooms stack on top.

## v4.16 — 2026-12-05 · 🤬 Bahasa Kasar finder + 📝 Remarks
- New **🤬 Bahasa kasar** option in Edit Options (Template + AIO): Whisper (offline, large-v3-turbo) listens to your dialogue for words on your list → **📋 List times only**, **📢 Bleep** (mic muted + beep track), **🔇 Mute**, or **✂️ Cut out**. Adds ~2-4 min per video the first time (transcript cached after).
- **📝 Remarks track** in the draft: a red note on top of the video at each word (e.g. `KASAR: bodoh (semak)`), so you can check it in CapCut and delete the note when done.
- **✏️ Words** button edits the list (`/data/profanity.json`; phrases like "kepala bapak" work; "bodoh" also catches "bodohlah").

## v4.15 — 2026-12-05 · 🔗 Auto-join p1 + p2
- Videos named **"… p1", "… p2"** (also `part2`, `(p3)`) are ONE episode: the Template builder and AIO Inbox join them in order (lossless, no re-encode, all tracks kept) and build **one** draft, e.g. `Brainrots 3 (p1+p2) - edit …`.
- AIO: waits until every part has finished copying; a lone p1 waits 10 min for its p2; 🔨 on any part builds all parts together.
- The joined video lives inside the draft folder (`Resources/hub_video`), so deleting the draft frees the space. Parts with different recording settings are refused.

## v4.14 — 2026-12-05 · ✂️ Edit Options: Basic / Performative
- **Cut follows YOUR VOICE waveform**, not speech detection: where your mic wave is flat (28 dB under your talking level, clicks ignored) for longer than *Flat > (s)*, it's cut. Laughs, screams, reactions stay. Game/BGM never decides the cut.
- **🟢 Basic** (default): flat > 1.5s cut, 0.5s padding, Target 0 = keep everything you say. **🔥 Performative**: flat > 0.7s, 0.2s padding, best moments to Target 12 min, **🔍 punch-in zoom (125%)** on your loudest reactions.
- New **Edit Options** in the Template builder and AIO Inbox: mode, Target, Flat > (s), Padding, Voice boost, ☑ Zoom, ☑ Loop BGM, ☑ Subscribe stickers.
- Test (Sneak Out!, 11.5 min): Performative → 9m39s, 118 clips, 14 zooms, all tracks in sync.

## v4.13 — 2026-12-05 · 🧹 Storage & Cache
- **Click the disk badge** (top bar, "X free of Y") → 🧹 Storage & Cache: CapCut draft backups, script backups, Whisper transcript cache, thumbnail frames and Toolbox temp files, each with its size.
- Tick items → **🗑 Move selected to Trash**, or **🧹 Clear all**. Everything goes to the macOS Trash in one `Removed by Claude - <time>` folder (restore from there; empty the Trash to free the space). Videos, exports, CapCut drafts and `/data` are never touched. Logged in `/data/trash_log.json`.
- **New Template drafts are ~5.8 GB smaller:** CapCut's own `audioAlg`/`videoAlg` cache is no longer copied from the template (CapCut rebuilds it when needed).

## v4.12 — 2026-12-04 · 📥 AIO Inbox
- **📥 AIO Inbox** (Long-Form card): pick a folder (Desktop or external drive) + ☑ Auto-build. Every NEW video dropped there becomes a CapCut draft from your **AIO Draft** template (track ID, dialogue cut, Target min, Voice +9 dB, intro, BGM, stickers).
- Videos already in the folder are left alone (🔨 Build now / Rebuild per video). New files wait until copying finished; one build at a time, only while the Lab is idle; drive unplugged → it just waits. Source videos never touched. State in `/data/aio_inbox.json`.

## v4.11 — 2026-12-04 · 📐 Template Draft Builder (Long-Form)
- **📐 Template** on the Long-Form card: pick one of your own CapCut drafts (intro logo, BGM, Subscribe stickers). Its folder is copied to a NEW draft and the copy is rebuilt for the new video. The template is never edited; CapCut's draft list is backed up to `/backups/capcut` first. Nothing is exported.
- **Every audio track extracted + identified from its full waveform** (`app/tracks.py`): Mic / Mix (voice + game) / Game / Discord / Empty / copy of another track. No more "Track 0 = mic" guess.
- **Separate audio tracks in the draft:** the video's built-in audio is muted; Mic, Game, Discord (or Mix) each get their own CapCut audio track (WAVs in `exports/long/<draft>/audio/`), cut at the same timestamps. With only a Mix, the Game track starts muted (the mix already has it).
- **Dialogue cut** with voice detection on the Mic (or Mix) track, so it works even when game audio never goes quiet. Pause length is set on the card.
- **Target (min)**: keeps only the best moments (highlight scoring + Whisper keywords) until the video is ~that long. The opening and ending always stay.
- **Voice boost** (default **+9 dB**) on your Mic / Mix track.
- BGM is looped over the new length at the template's volume; Subscribe stickers repeat at the template's rhythm.

## v4.10 — 2026-12-04 · 🎯 Titles follow THIS clip
- The villain goes in a title only when the clip itself mentions it (or shows it). A clip about coins, a ladder or spinning gets a title about that, not "LOCUST KEJAR AKU".
- New guard: villain written into a clip that never names it, or a flipped negation ("tak jadi" said → "SAMPAI JADI" written) = flaw → the titler retries.
- Prompt: write the main thing done in THIS clip, keep negations, check WHO is fast / stuck / dead.

## v4.9 — 2026-12-04 · 🎮 Game name in every title
- Every Shorts title now names the game: `PENAT GILA SPIN DALAM LOCUST PRISON RUN (Roblox Malaysia) #shorts #robloxmalaysia`. After a `!`/`?` hook it's ` — LOCUST PRISON RUN`.
- Game = the Slicer card's Game box, else the video name without THE / (Obby) / ! / dates. Too long for 100 chars → the game name is cropped (never the hook); no room → title unchanged; already named → untouched.

## v4.8 — 2026-12-04 · 🎯 Faster, truer Shorts titler
- **AI Titler picker** on the Smart Shorts Slicer: Auto (Gemma → Qwen backup) / Gemma 4 12B (best BM) / Qwen3.5 9B (faster, lighter). A picked model is used alone.
- **Far fewer rescues:** the "made-up word" check now knows real Malay (`data/malay_words.txt` + affix stripping: mengejar → kejar) and English words, so normal words (syok, tempat, serang…) no longer fail a title. Real typos (kelakanya, paipe) are still caught. Lite / picked model: rescue only clips with no title at all.
- **Situations ignore the game HUD:** words on screen in most clips (Shop, Items, Kill All…) no longer count, and words match whole (`kena` ≠ `kenapa`). No more EXPENSIVE_PURCHASE on every clip.
- **Reason timestamps stay inside the clip:** a clip extends to include its "… at 06:59" moment (≤59s), or the timestamp is dropped.
- **Villain from the video name stays as written:** LOCUST PRISON RUN → titles say LOCUST, never BELALANG (Malay translations are swapped back). People roles still use the Malaysian word (GRANDPA → atuk).
- **Villain from your dialogue:** the video-name word you say most in the whole video (≥3x) becomes every clip's villain, e.g. LOCUST said 35x, SKIBIDI even though it's on no list. Logged as "Villain of this video".
- **⏱ Timing line** at the end of each Slicer job: transcribe · scan · AI titler · render · total.

## v4.7 — 2026-12-04 · ⚡ Lite Mode (Mac-safe)
- **⚡ Lite Mode** (Studio Settings → `lite_mode`, on by default) after the macOS GPU panic:
  - **GPU cap 9 GB** for the AI titler (M3 Pro 18 GB, GPU max 12.9 GB).
  - **No second model:** Gemma 4 retries its own weak clips instead of loading Qwen3.5 (no 6 GB unload/reload churn).
  - **Lighter vision:** 2 frames per clip at 512px (was 3 at 768px).
  - **Low priority:** titler at utility QoS, Hub + ffmpeg niced, job threads (Whisper, OCR, tracker) at utility QoS, so macOS and Safari stay smooth. Batches are a bit slower.
- Tested: 3-clip batch → peak ~9 GB, Mac never under 34% free, titles OK.

## v4.6 — 2026-12-04 · Lighter Safari + Slicer Progress
- **Gallery uses far less Safari RAM:** only clips near the screen load their video (was all 60+ at once, ~1.3 GB in Safari "Graphics and Media"). Scroll and they load; off-screen ones are freed.
- **Slicer frees Whisper (~1.5 GB) before Gemma loads**, so the titler has more room.
- **Slicer progress bar moves the whole way:** transcribe → scan 40–45% → AI titles 45–65% → render 65–100% (tray + Lab).

## v4.5 — 2026-12-04 · RAM-Safe AI Titler + ⚙️ Live Job Tray
- **No more Mac crash from 2 batches:** only **one AI titler runs at a time**. Press ✨ Whole batch on a second folder and it waits in a queue ("⏳ Queued…") instead of loading a second 8 GB model.
- **Low RAM guard:** before Gemma 4 / Qwen3.5 load, the Hub checks free RAM (same number as Activity Monitor). Not enough → it uses the smaller model, then transcript titles, and logs why. MLX no longer keeps old GPU buffers between clips.
- **⚙️ Job tray in the top bar:** shows every running job with progress %, time left, last step, RAM free and 🛑 Stop. Toast when a job finishes, even on another tab. Turns orange when RAM is low.
- **Gallery progress bar:** ✨ Fix / Whole batch now shows a real per-clip progress bar with time left.
- **Tested:** 2 batches at once → 1 model in RAM, free RAM never under 33%, back to ~80% after. Fixed: after 🛑 Stop a queued batch could keep the titler locked, so the next batch waited forever.

## v4.4 — 2026-12-04 · 🧠 Learn From My Edits + Gemma/Qwen Collab
- **The titler learns from you:** in the Live Export Gallery, edit a Short's Title or Description and press **Copy**. Your version is saved to its `_meta.md` and to `data/title_learnings.json` (copying unchanged = approved). Every next batch shows Gemma 4 / Qwen3.5 your newest titles, your AI→you corrections and your descriptions as style examples. The toast says "🧠 AI learned your edit".
- **Collab:** Gemma 4 titles every clip, then unloads; **Qwen3.5 redoes only the clips Gemma failed or left flawed** (one model in RAM at a time). Lab log: "Collab: Qwen3.5 rescues N clip(s)".
- Old Qwen2.5-7B/3B and the partial Gemma 3 download (7.8 GB) moved to the Mac Trash. Arsenal shows real model sizes and a **🧠 Learn From My Edits** counter. "Atok" spelling now also counts as the atuk villain.

## v4.3 — 2026-12-04 · Gemma 4 Vision Titler + Arsenal Live Status
- **🧠 New local AI:** titles are written by **Google Gemma 4 12B** (Apr 2026) that *looks at 3 frames of every clip* plus the transcript and on-screen text. **Qwen3.5 9B** (also vision) is the backup. Old Qwen2.5 is only used if still on disk, and a model is never downloaded in the middle of a batch.
- **"cucun" by context:** Whisper's *cucun* becomes **susun** when repeated (cucun cucun → susun-susun) or when no family word is near, and **cucu** when atuk / nenek / tok / opah is in the clip. Applied to subtitles, titles and descriptions.
- **🧰 Arsenal shows everything live:** Codebase Memory (files, functions, API routes, last code change), **Local AI Titler** (which model a batch will use right now), **Local AI Models on this Mac** (each model's size, ✅ ready / ⏳ downloading, total GB) and the **Whisper Typo Fix & Slang Map**.

## v4.2 — 2026-12-04 · Villain-Aware Titles + Typo Fixes
- **Villain detection:** the titler reads the video name, Zaimi's own words and on-screen text to find who he runs from or fights — **atuk, nenek, hantu, cikgu, ayah, mak, polis, badut, zombi, pembunuh, pengawal penjara…** — and uses that word ("LARI! ATUK NI KEJAR AKU"). A generic NPC/musuh in a villain video is swapped for it. NPC is now only for shop/quest characters.
- **Bug fixed:** "Atuk" said in the clip was treated as a misspelled character name and turned into NPC. Role words are now protected.
- **Typo fixes:** Whisper typos (sabatlah → sabarlah, botang → butang, jasuh → jatuh, nompat → lompat, skrup → skru, Zami → Zaimi, cucun → cucu…) added to the slang map (Studio → Bibles); the same map now also cleans titles, descriptions and the transcript the titler reads. Formal words → santai (bagaimana → macam mana, sahaja → je, hendak → nak).

## v4.1 — 2026-12-04 · Human Shorts Titles
- **Santai BM + 3-second hook:** new titler prompt writes titles like Zaimi texting his geng (≤45 chars, emotion/result first, mood-matched: *baloi* = win, *rugi* = loss) and 2 casual sentences that make people watch till the end. Openers never repeat within a batch.
- **Character names generalized:** brainrot/pet/NPC names (Tung Tung Sahur, Bombardiro, Bambini…) become **brainrot**, **musuh** or **NPC** by game context, so titles never drift from the original spelling. Also applied to transcript-fallback titles.
- **Follows the video:** a second editor pass re-checks each draft against the transcript; made-up words, garbled OCR words, money abbreviations (QD, QN, SX, OC…) and long numbers are removed; invented events (musuh, kejar, curi…) the clip never mentions are rejected; "kita" → "aku"; drafts copying the prompt examples are rejected.
- Names Whisper spells its own way (capitalised mid-sentence, not a normal word, e.g. "Smufo Gato") are generalized too; "2.9 TRILLION" → "BERJUTA"; a repeated filler opener (HAH NI!, ALRIGHT. LET'S GO!) is dropped.

## v4.0 — 2026-12-04 · Production Ready
- **📘 USER_MANUAL.md** (Creator Quick-Start & Troubleshooting): daily Shorts, Gallery publishing, Long-Form CapCut drafts, Daily Toolbox, safe cleanup, troubleshooting table. Open it from **What's New** or **🧰 Arsenal → 📘 User Manual**.
- **Batches never crash mid-run:** a clip that fails to render (bad frame, odd audio) is skipped with a ⚠️ line and the rest finish. A titler error falls back to transcript titles. Long-Form skips unreadable or audio-less files (and in Mode B, bad drafts) instead of stopping. Empty/too-short audio no longer crashes highlight scoring.
- **Memory:** 🛑 Stop & Free RAM now also kills a running Qwen titler process. Whisper + EasyOCR are unloaded after every job (`finally`). The titler child process unloads, runs `gc.collect()` + `mx.clear_cache()` and exits.
- **Titler accuracy:** never copies the video file name into slug/title/desc. Clips with no speech and no screen text use the transcript fallback instead of guessing. More Indonesian words are auto-replaced (`coba→cuba`, `kayak→macam`, `emang→memang`, `liat→tengok`…). Titles are trimmed at a word boundary so the full title (with `(Roblox Malaysia) #shorts #robloxmalaysia`) stays ≤ 100 characters.
- `data/transcript_cache/` is git-ignored. Removed a duplicate `plain_name()` in `store.py`. Full pyflakes/compile pass and UI audit (7 tabs, both modes, modals, Gallery, no console errors, all `/api` calls routed).

## v3.3 — 2026-12-04
- **🧠 Local titler upgraded to Qwen2.5-7B-Instruct-4bit** (`mlx-lm`, 100% offline). 3B stays only as emergency fallback if 7B can't load. Still loads once per batch in a child process, then unloads (`del` + `gc.collect()` + `mx.clear_cache()`) and exits → near-zero idle RAM.
- **Strict Malaysian Malay (BM) rules:** system prompt demands BM Malaysia / Manglish (`aku`, `korang`, `geng`, `padu`, `mantap`) and bans Indonesian; post-filter swaps `bisa→boleh`, `banget→gila`, `nggak/gak→tak`, `kalo→kalau`, `gue→aku`, `udah→dah`, `mau→nak`… and fixes known broken words (`upgrafan`, `dropik`, `sikan`). Up to 3 retries until the description has 2 full sentences.
- **Roblox Shorts title pillars** in the prompt: stealing & rare unboxings (`AKU CURI…`, `DAPAT LUCKY BLOCK SECRET/DIVINE/GODLY…`), 1v1 rivalries (`AKU VS…`, `SIAPA AKAN…`), panic & chase (`LARI JANGAN KENA…`, `SERAM… KEJAR AKU…`). Bare `(Roblox Malaysia)` placeholder titles are rejected.
- **Gaming Shorts titles now end `(Roblox Malaysia) #shorts #robloxmalaysia`**; description hashtags `#roblox #robloxmalaysia #zaimi #shorts`.
- **Zero Shopee tags:** `#shopeemalaysia` / `#shopeemy` removed from the vocab bank, presets (Affiliate keeps `#SetupGaming`), Prompt Vault and `youtube_bible.md`. Bible §8 + `roblox-reels` skill updated with the pillars, suffix and BM rules.
- Crunch Butter (10 Shorts) metadata regenerated with 7B (old `_meta.md` backed up in `backups/shorts_meta/`).

## v3.2 — 2026-12-04
- **🧠 Qwen2.5-3B Local Titler (MLX, 100% offline)** — fixes mismatched clip names/titles/descriptions. New `app/llm_titler.py` runs `mlx-community/Qwen2.5-3B-Instruct-4bit` on Apple Silicon with each clip's full Whisper transcript, on-screen OCR text, video/game name and the Zaimi persona rules (aku/korang/geng, Manglish). Per clip it writes a 3-word `ZAIMI_` file slug (e.g. `01_ZAIMI_KENA_SCAM_KEDAI_00m18s.mp4`), an ALL-CAPS hook + `(Roblox Malaysia) #shorts`, and a 2-sentence Malay description + socials footer + `#roblox #robloxmalaysia #zaimi #shorts`.
- Loads **once per slice** (after the screen scan, before rendering so file names match), in a child process that exits afterwards → zero RAM held when idle. Without MLX it falls back to the best spoken sentence. `_meta.md` now also stores the on-screen OCR text.
- **✨ Fix / Regenerate Metadata** + **✨ Whole batch** (Live Export Gallery, Shorts): rewrites Title + Description in `_meta.md` and renames the clip, `.srt`, `_meta.md` and grabbed frames to the new slug — no re-render.
- 🧰 Arsenal lists **Qwen2.5-3B Local Titler (MLX)** (100% Offline). `mlx-lm` added to `app/requirements.txt` (Apple Silicon only).

## v3.1 — 2026-12-04
- **Natural Yield** (Smart Shorts Slicer): `Max clips` is now optional — `0` / empty = **Auto, all quality moments**. The whole video (after the 8 s intro card) is scanned and every complete moment with a real excitement signal (≥3σ loudness spike, keyword, or repetitive tension) is extracted: no filler clips, no overlaps, ≥4 s apart so one scene is never split. Each clip is 25.0–59.0 s, snapped to full Whisper sentences (-0.3 s / +0.4 s). Set a number to cap it (best-scoring first). Safety cap 60 clips.
- **Zaimi Persona Blueprint** added to `/data/youtube_bible.md` (§8): Manglish aku/korang/geng voice, zero-fluff 00:00 Shorts hooks (skip the yellow-bull intro card), Long pacing, and the `#shopeemalaysia` hands-on POV demo format. Drafted from your brief — edit it in Script & Bible Studio.
- **YouTube: Affiliate** preset + Prompt Vault template rewritten for the POV gadget demo (`Hari ni aku nak tunjuk kat korang...`, fast unboxing/test cuts, `#SetupGaming #shopeemalaysia`). Workspace stays "Coming Soon".
- **Repetitive Tension Detector** (`highlights.py`): ≥3 repeated words in a row (`lari lari lari`, `sabar sabar sabar`) add a bonus highlight score; the first 8 s (animated intro card) is never picked.
- Vocab bank panel, `ZAIMI_` filenames, 25–59 s clips and Whisper prompt terms are as in v3.0. 🧰 Arsenal entry renamed **Zaimi Vocab & Persona Bank (500 Corpus)**.

## v3.0 — 2026-12-04
- **📚 Zaimi Vocab & Title Bank** (Script & Bible Studio, 100% offline): `/data/malay_vocab_bank.json` seeded with your YouTube Studio vocabulary in 6 categories (404 unique words from the lists provided) + 27 Zaimi ALL-CAPS title templates (`AKU…`, `JANGAN…`, `SIAPAKAH…`, `24 JAM…`, `ALAMAK…`, `PERSOALANNYA…`). Browse and search by category, add/remove words, add templates, **🎲 Generate Zaimi Title Idea**, **➕ Send to Kanban Idea** (YouTube: Shorts). API: `/api/vocab`.
- **Whisper recognition boost:** key terms from the bank (Zaimi, Ikan Paus, Tung tung sahur, Bambini, Cavalo, Sukuna, Alparizi, Mr Giggle, Light Head, SCP, korang, tebuk, korek, brainrot, godly, cosmic, divine, falling tiles, shift lock; editable under `whisper_terms`) are appended to `faster-whisper`'s `initial_prompt`.
- **Clips are now 25.0 s – 59.0 s**, sized from complete Whisper sentences (start at sentence start -0.3 s, end at the first natural pause after the payoff, never mid-dialogue).
- **`app/malay_titler.py`:** chronological `ZAIMI_` file slugs from your spoken verbs / nouns / characters + on-screen text (e.g. `01_ZAIMI_TEBUK_DINDING_BASE_00m18s.mp4`), with matching ALL-CAPS titles and descriptions in `_meta.md`.
- 🧰 Arsenal lists **Zaimi Vocab & Title Bank (500 Corpus)**.

## v2.9 — 2026-12-04
- **4-stage Smart Shorts pipeline** (`Transcribe → Identify → Visual Scan → Dynamic Slice`, 100% offline), each stage logged live:
  - **Stage 1:** full Whisper transcript is cached in `/data/transcript_cache/` (key = filename + size + mtime + model + language + slang map), so re-renders skip Whisper.
  - **Stage 2:** no fixed target length. Each clip starts at the setup sentence (-0.3 s) before the hook and grows sentence by sentence to the first natural pause after the payoff: min 15 s, hard max 58.8 s, never cut mid-sentence. The manual **Clip length (s)** field is removed; the sequential (smart-off) mode uses a fixed 58 s.
  - **Stage 3:** all moments are screen-scanned (3 frames each, EasyOCR + motion) before any rendering; the OCR model is unloaded before Stage 4.
  - **Stage 4:** each clip renders at its natural duration.
- 🧰 Arsenal also lists the self-written `skill-creator` skill (`/.claude/skills/skill-creator/SKILL.md`).
- **🔎 Situational Screen Analyzer** (`app/situation.py`, 100% offline, `easyocr` in `.venv`): for each picked clip it grabs 3 frames, reads on-screen Roblox text (prices, "You Died", Glass, Stage…), checks simple visual cues (motion, darkness, red damage flash) and fuses that with your Whisper transcript.
- Clips are now named by what actually happens: `01_INTRO_SETUP_00m15s`, `02_EXPENSIVE_PURCHASE_04m20s`, `03_FALLING_GLASS_09m50s` (also `TRAP_SURVIVAL`, `RARE_UNLOCK`, `CHASE_ESCAPE`, `HUGE_MISTAKE`, `SUDDEN_DEATH`, `VICTORY_MOMENT`, or a `<ONSCREEN-WORD>_MOMENT` fallback). First/last 90 s become `INTRO_SETUP` / `CLIMAX_ENDING` unless a strong situation is detected. `.srt` / `_meta.md` match.
- `_meta.md` ALL-CAPS titles are generated from the detected situation + your spoken quote. If OCR/screen reading fails, the slicer falls back to the vibe-based name and title.
- Analyzer runs on the picked story windows (not every candidate). `mlx-vlm` was not added. 🧰 Arsenal lists the new engine; OCR model is unloaded by Stop & Free RAM.

## v2.8 — 2026-12-04
- **Chronological smart clip names** (Smart Shorts Slicer): picked moments are sorted by source time, and files are named `01_INTRO_HOOK_00m18s.mp4`, `02_PANIC_SCARE_04m12s.mp4`, … with matching `_meta.md` / `.srt`. Clips starting in the first 90 s = `INTRO_HOOK`, in the last 90 s = `CLIMAX_ENDING`, else by vibe (`PANIC_SCARE`, `FUNNY_FAIL`, `EPIC_CLUTCH`, `STORY_CHAOS`).
- **Live job progress** in the Smart Shorts Slicer: transcription now rewrites one live log line every 2 s (`Transcribing: 45% (08:30 / 18:45) · 34s elapsed`) instead of going silent.
- **🛑 Stop & Free RAM** (red button in the top bar and beside every running job): cancels active jobs, kills ffmpeg/ffprobe children, unloads cached Whisper models, runs `gc.collect()` + malloc pressure relief, and reports RAM before → after. The Whisper model is also unloaded automatically when the last job finishes.
- Every Lab job shows a status badge with a ticking `mm:ss` clock (synced to the server's elapsed time), so nothing looks frozen.

## v2.7 — 2026-12-04
- **🎥 Advance Clip camera** for the Smart Shorts Slicer (`app/tracker.py`, OpenCV + FFmpeg, 100% offline). New **Clip Camera Mode** dropdown:
  - `Standard Center Lock (Fast)`: the existing fixed centre crop at your Scale %.
  - `Advance Clip: Roblox X/Y Follow + Punch Zoom (MP4)`: the camera glides toward on-screen action (Roblox camera turns are cancelled out; top bar, chat and hotbar ignored). Pan is capped at ±25% of the frame width and tightened so your avatar is never cropped out. Two-stage EMA smoothing removes jitter.
  - **Punch-in zoom:** on peaks (audio energy + visual action) the scale eases from base to 385–410% for 1.5–3 s, then back.
  - `Advance Clip: CapCut Draft with X/Y & Zoom Keyframes`: a 9:16 CapCut draft per clip with `position_x`, `position_y` and `scale` keyframes every 0.5 s plus each punch-in, ready to tweak. `.srt` and `_meta.md` are still written.
- Base zoom is lifted to the no-border minimum (316% for 16:9) in Advance modes, so there are zero black borders.
- Installed `opencv-python-headless` into `.venv`; 🧰 Arsenal lists **OpenCV Roblox Action Tracker** (100% Offline).

## v2.6 — 2026-12-04
- **Smarter Malay / Manglish transcription** in the Smart Shorts Slicer:
  - **Language:** `Auto-Detect (BM/EN)` (default) or `Malay (ms)`.
  - **Whisper model:** `large-v3-turbo` (default, much more accurate; downloads ~1.6 GB once on the first slice) or `base` for quick tests.
  - Uses `vad_filter=True` and a Zaimi gaming prompt (aku, korang, alamak, lari, habis, menyesal, Ikan Paus, gbz…).
- One transcript powers highlight scoring, sentence-safe cut points, `.srt` and the `_meta.md` title/description — even with **No Subtitles**, which is now the default (no text burned into the video).
- **Malay slang auto-correct** (`data/malay_slang_map.json`, editable in Script & Bible Studio → Bibles): fixes Whisper spellings like `ku rang` → `korang`, `a ku` → `aku`, `zaimi` → `Zaimi` before keywords, subtitles and titles. Invalid JSON is refused on save.

## v2.5 — 2026-12-04
- **💬 Chat & Session Recall** (Second Brain, `data/session_recall.json`): save AI chat summaries (title, tag: Claude Code / Gemini Pro / Editing / Strategy, summary, decisions, next steps, prompt) as a searchable, tag-filtered timeline.
- Per session: **📋 Copy Resume Prompt**, **📦 Copy Full Studio Context (.md)** (CLAUDE.md + `learnings.md` + latest changelog + the session) and **⬇ Download Context .md**. Edit and delete (with confirm).
- **💬 Recall** button in the top bar jumps straight to it. Listed in 🧰 Arsenal as 100% Offline.
- New rule in CLAUDE.md: Claude adds a summary entry to `session_recall.json` after every major feature upgrade.

## v2.4 — 2026-12-04
- **Dual-Mode Workspace:** `🎬 Creator Studio` (the 7 tabs) / `🧰 Daily Toolbox` switch in the header; remembered between visits.
- **🧰 Daily Toolbox — 83 offline tools** in 6 groups: Images & iPhone (HEIC convert, AI background remover, compress, resize, crop, EXIF strip…), PDF Studio (merge, split, compress, reorder, page numbers, PDF ⇄ images…), Media & Audio (convert, compress to 8–100 MB, GIF, trim, -14 LUFS, vertical 9:16…), Social & YouTube Kit (thumbnail maker, title checker, description builder with the Zaimi footer, chapters, hashtags…), Text, Data & Dev (25 instant tools: JSON, CSV, diff, regex, hash, SRT tools…), Utilities & Creator Business (QR / Wi-Fi QR, passwords, color palette, RPM earnings, focus timer, sponsorship invoice PDF…).
- **Universal Dropzone:** drop or ⌘V-paste any file or text; the matching tool opens with other options for that file shown. **⌘K** searches tools in Toolbox mode.
- **⚡ Quick Actions & personalization:** one strip in both modes ranked by how often, how recently and what time of day you use each tool or Studio action (Slice Shorts, Gallery, Check-In…). The dropzone learns your favourite tool per file type, and every tool remembers your last options. Pin ★ any tool. Saved in `data/toolbox_prefs.json`.
- **Gallery:** Title field shows a live **0/100** counter (amber >70, red >100).
- Python packages added to `.venv`: Pillow, pillow-heif, pypdf, PyMuPDF, rembg. The background-remover AI model (~170 MB) downloads once on first use.

## v2.3 — 2026-12-04
- **🎬 Live Export Gallery & Publish Kit** (Automation Lab card 4): every clip in `exports/shorts` and `exports/long` as a card with a seekable 9:16 / 16:9 `<video>` preview. Title, Description, Pinned Comment and Full Captions are parsed from `_meta.md` + `.srt` into editable fields with 1-click **Copy** buttons. Refreshes automatically when a Lab job finishes.
- **🗑 Move to Mac Trash** per card: clip + `_meta.md` + `.srt` + its frames → `Removed by Claude - <date time>` → Trash, logged in the Trash log.
- **🖼 Grab 5 Sharp Frames** (`thumbnail-grabber`): scene-change + sharpness scoring → 5 full-res JPGs in `exports/thumbnails/`, shown on the card.
- **-14 LUFS YouTube Loudnorm** (`audio-master-lufs`): toggle in the Shorts Slicer (default on) and `youtube_loudnorm` in Studio Settings for Rough-Cut. Measured: −30 → −14.0 LUFS.
- **Fix:** Rough-Cut works again on FFmpeg 9 (`-filter_complex_script` was removed; now `-/filter_complex`).
- **Safer Trash:** all Trash moves now go straight into `~/.Trash`. Finder's AppleScript delete hung on iCloud-synced Documents and can offer a permanent "delete immediately" dialog, so it is no longer used.
- New local skills: `thumbnail-grabber`, `audio-master-lufs`, `archive-housekeeper`; all listed in 🧰 Arsenal with live checks.

## v2.2 — 2026-12-04
- **🗑 Move Exports to Mac Trash** on Archive Queue rows marked Rough-Cut Done or Shorts Done. It finds that file's Lab exports (`exports/long/<name>_roughcut_*.mp4`, `exports/shorts/<name>_*/`), shows the exact list to confirm, gathers them into a `Removed by Claude - <date time>` folder and moves that folder into the macOS Trash (`~/.Trash`). Never deletes permanently; the source video is never touched.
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

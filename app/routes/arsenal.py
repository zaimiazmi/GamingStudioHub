"""Arsenal & Active Stack: live, offline status of MCP servers, engines, skills and dashboard tabs."""
import importlib.util
import json
import re
import subprocess
from pathlib import Path

from flask import Blueprint, jsonify

from .. import media
from ..config import DATA, ROOT

bp = Blueprint("arsenal", __name__, url_prefix="/api")
HOME = Path.home()


HF_HUB = HOME / ".cache" / "huggingface" / "hub"
MODEL_ROLES = {"gemma-4-12B-it-4bit": "Titler #1 (vision)", "Qwen3.5-9B-MLX-4bit": "Titler #2 (vision)",
               "Qwen2.5-7B-Instruct-4bit": "Titler legacy", "Qwen2.5-3B-Instruct-4bit": "Titler legacy", "gemma-3-12b-it-4bit": "old, not used",
               "faster-whisper-large-v3-turbo": "Whisper (default)", "faster-whisper-base": "Whisper (fast option)",
               "faster-whisper-small": "Whisper (spare)", "faster-whisper-tiny": "Whisper (spare)"}


def code_memory_stats():
    """Live numbers from the codebase-memory index (same code the MCP runs) → 'N files · S symbols · R routes · updated …'."""
    try:
        import importlib.util as iu
        spec = iu.spec_from_file_location("local_code_memory", ROOT / "tools" / "local_code_memory.py")
        mod = iu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        idx = mod.index()
        newest = max((p.stat().st_mtime for p, _ in mod.files()), default=0)
        from datetime import datetime
        return " Live: {} files · {} functions · {} API routes · last code change {}.".format(
            len(idx["files"]), len(idx["symbols"]), len(idx["routes"]), datetime.fromtimestamp(newest).strftime("%d %b %H:%M") if newest else "-")
    except Exception as e:  # never break the Arsenal
        return " (index unavailable: {})".format(str(e)[:80])


def local_models():
    """[(repo short name, GB on disk, complete?)] for every model in the Hugging Face cache."""
    from .. import llm_titler
    out = []
    for d in sorted(HF_HUB.glob("models--*")):  # each model counted once, shared blobs resolved
        repo = d.name[len("models--"):].replace("--", "/")
        real = {f.resolve() for f in d.rglob("*") if f.is_file()}  # newer hf CLI keeps blobs in a shared store behind symlinks
        size = sum(f.stat().st_size for f in real if f.exists())
        if size < 50 * 1024 * 1024:  # empty stubs (e.g. whisper tiny refs)
            continue
        llm = repo in llm_titler.VISION_MODELS + llm_titler.MODELS or "gemma" in repo.lower() or "qwen" in repo.lower()
        out.append((repo.split("/")[-1], size / 1e9, llm_titler._cached(repo) if llm else True))  # Whisper repos skip optional files
    return out


def models_detail():
    ms = local_models()
    if not ms:
        return "No local AI models downloaded yet."
    rows = ["{} {} — {:.1f} GB · {}".format("✅" if ok else "⏳ downloading/incomplete,", n, gb, MODEL_ROLES.get(n, "other"))
            for n, gb, ok in ms]
    return "100% Offline, in ~/.cache/huggingface. " + " | ".join(rows) + " | Total {:.1f} GB.".format(sum(gb for _, gb, _ in ms))


def learn_detail():
    from .. import title_memory
    st = title_memory.stats()
    return ("data/title_learnings.json: {total} Shorts learned ({edited} you edited, {approved} you approved as-is). Every Title / Description you copy in the "
            "Live Export Gallery is saved as your final version; the next batch shows the newest ones to Gemma 4 / Qwen3.5 as style examples.").format(**st)


def titler_status():
    """(ok, detail) for the Local AI Titler: which model a batch will load right now."""
    from .. import llm_titler
    vlm = importlib.util.find_spec("mlx_vlm") is not None
    chain = [(m, vlm and llm_titler._cached(m)) for m in llm_titler.VISION_MODELS] + [(m, llm_titler._cached(m)) for m in llm_titler.MODELS]
    active = next((m.split("/")[-1] for m, ok in chain if ok), None)
    order = " → ".join("{}{}".format(m.split("/")[-1], "" if ok else " (not on disk)") for m, ok in chain)
    return bool(active), ("100% Offline. Now using: {}. Order: {}. Looks at 3 frames per clip (vision models), reads the Whisper transcript + on-screen OCR, "
                          "finds the villain (atuk, nenek, hantu, cikgu…) instead of NPC, fixes Whisper typos from the slang map, and writes the ZAIMI_ slug, "
                          "ALL-CAPS title and 2-sentence Malay description. Loads once per batch in a child process, exits after → zero idle RAM. "
                          "Gallery: ✨ Fix / Regenerate Metadata.").format(active or "none — falls back to transcript titles", order)


def mcp_servers():
    try:
        d = json.loads((HOME / ".claude.json").read_text("utf-8"))
    except (OSError, ValueError):
        return set()
    names = set(d.get("mcpServers") or {})
    names |= set(((d.get("projects") or {}).get(str(ROOT)) or {}).get("mcpServers") or {})
    try:
        names |= set(json.loads((ROOT / ".mcp.json").read_text("utf-8")).get("mcpServers") or {})
    except (OSError, ValueError):
        pass
    return names


def ffmpeg_version():
    ff = media.which("ffmpeg")
    if not ff:
        return None
    out = subprocess.run([ff, "-version"], capture_output=True, text=True, timeout=10).stdout
    m = re.search(r"ffmpeg version (\S+)", out)
    return m.group(1) if m else "installed"


def ffmpeg_filters():
    ff = media.which("ffmpeg")
    out = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=10).stdout if ff else ""
    return {f: (" " + f + " ") in out for f in ("loudnorm", "ebur128", "showinfo")}


def toolbox_status():
    """(server tool count, missing Python libs) for the Daily Toolbox."""
    import importlib.util
    from ..toolbox import TOOLS
    missing = [m for m in ("PIL", "pillow_heif", "pypdf", "pymupdf", "rembg") if importlib.util.find_spec(m) is None]
    return len(TOOLS), missing


CLIENT_TOOLS = 43  # browser-side tools in static/js/toolbox-tools.js


def skill(name):
    return any((p / name / "SKILL.md").is_file() for p in (ROOT / ".claude" / "skills", HOME / ".claude" / "skills"))


@bp.get("/arsenal")
def arsenal():
    mcp, t, ffv = mcp_servers(), media.tools(), ffmpeg_version()
    filters = ffmpeg_filters()
    n_srv, missing = toolbox_status()
    item = lambda name, kind, ok, detail, prompt: {"name": name, "kind": kind, "ok": bool(ok), "detail": detail, "prompt": prompt}
    return jsonify([
        item("CapCut / VectCutAPI", "MCP server", "capcut" in mcp and (ROOT / "tools" / "capcut-mcp-server").is_dir(),
             "Local VectCutAPI on :9001. Builds CapCut drafts, never exports.",
             "Use the capcut MCP to build a new CapCut draft from my latest Long-Form rough cut. Back up any existing draft first."),
        item("Codebase Memory MCP", "MCP server", "codebase-memory" in mcp and (ROOT / "tools" / "local_code_memory.py").is_file(),
             "tools/local_code_memory.py (stdlib + ast): files, functions, Flask routes, /api calls. Claude maps the code here first instead of re-reading files (saves tokens)." + code_memory_stats(),
             "Use the codebase-memory MCP (overview, list_routes, find_symbol, file_outline) to map GamingStudioHub before answering."),
        item("FFmpeg" + (" " + ffv if ffv and ffv != "installed" else ""), "Engine", t["ffmpeg"] and t["ffprobe"],
             "Cuts, 9:16 reframing, burned-in safe-zone subtitles" + (" (libass ✓)" if t["libass"] else ""),
             "Run the Smart Shorts Slicer on my newest file in /raw/youtube with the All-Rounder Viral Mix vibe."),
        item("Faster-Whisper", "Engine", t["whisper"], "Malay (ms) transcription with character vocabulary as initial_prompt.",
             "Transcribe this clip in Malay with the Zaimi character vocabulary and save the .srt."),
        item("cut-video", "Skill", skill("cut-video"), "Tight cuts that keep every laugh and reaction.",
             "Use the cut-video skill to plan tight cuts for this Long video (8–15 min), keeping every laugh."),
        item("roblox-reels", "Skill", skill("roblox-reels"), "Roblox 9:16 Shorts pacing: 2s hook, pop captions, loop ending.",
             "Use the roblox-reels skill to check this Short's pacing, captions and loop ending."),
        item("thumbnail-grabber", "Skill", skill("thumbnail-grabber") and t["ffmpeg"], "Top 5 sharp, high-action frames → exports/thumbnails (Gallery: Grab 5 Sharp Frames).",
             "Use the thumbnail-grabber skill to grab 5 sharp frames from my newest Short and pick the best Rule-of-3 thumbnail."),
        item("audio-master-lufs", "Skill", skill("audio-master-lufs") and filters.get("loudnorm"), "-14 LUFS YouTube loudnorm (TP -1.0, LRA 11) on Shorts + Rough-Cut.",
             "Use the audio-master-lufs skill to check my latest export hits -14 LUFS."),
        item("archive-housekeeper", "Skill", skill("archive-housekeeper"), "Safe cleanup: Removed by Claude folder → macOS Trash, logged, never permanent.",
             "Use the archive-housekeeper skill to list old exports I can move to Trash. Show me the list first."),
        item("OpenCV Roblox Action Tracker", "Engine", importlib.util.find_spec("cv2") is not None and t["ffmpeg"],
             "100% Offline. app/tracker.py: avatar-locked X/Y follow (±25% max, avatar never cropped, 2-stage EMA) + punch-in zoom to 385–410% on audio/visual peaks. MP4 or CapCut keyframes.",
             "Slice Shorts from my newest video with Clip Camera Mode = Advance Clip: Roblox X/Y Follow + Punch Zoom (MP4)."),
        item("Situational Screen Analyzer", "Engine", importlib.util.find_spec("easyocr") is not None and importlib.util.find_spec("cv2") is not None,
             "100% Offline. app/situation.py: EasyOCR reads on-screen Roblox text (prices, \"You Died\", Glass, Stage…) from 2 frames per clip, fused with your Whisper transcript → situation slugs like EXPENSIVE_PURCHASE or FALLING_GLASS for file names and _meta.md titles.",
             "Slice Shorts from my newest video with Smart Highlights on, then show me the situation names it picked."),
        item("Local AI Titler (Gemma 4 → Qwen3.5, MLX)", "Engine", *titler_status(),
             "In the Live Export Gallery, click ✨ Whole batch on my latest Shorts folder to regenerate titles, descriptions and file names offline."),
        item("Local AI Models on this Mac", "Engine", any(ok for _, _, ok in local_models()), models_detail(),
             "List my local AI models in ~/.cache/huggingface with sizes, and move any old unused ones to the Mac Trash (show me the list first)."),
        item("🧠 Learn From My Edits", "Workspace", True, learn_detail(),
             "Show me what the titler learned from my Gallery edits in data/title_learnings.json, and which corrections it repeats most."),
        item("Whisper Typo Fix & Slang Map", "Workspace", (DATA / "malay_slang_map.json").is_file(),
             "data/malay_slang_map.json ({} fixes, e.g. sabatlah → sabarlah, botang → butang). Cleans subtitles, titles, descriptions and the transcript the titler reads. Edit in Script & Bible Studio → Bibles.".format(
                 max(0, len(json.loads((DATA / "malay_slang_map.json").read_text("utf-8"))) - 1) if (DATA / "malay_slang_map.json").is_file() else 0),
             "Add these Whisper typos to my slang map, then regenerate the latest Shorts metadata: "),
        item("Zaimi Vocab & Persona Bank (500 Corpus)", "Workspace", (DATA / "malay_vocab_bank.json").is_file(),
             "100% Offline. data/malay_vocab_bank.json: your YouTube Studio vocabulary in 6 categories + 27 ALL-CAPS title templates + the Zaimi Persona Blueprint (youtube_bible.md §8). Feeds Whisper's initial_prompt, ZAIMI_ file slugs and _meta.md titles. Browse/add/generate in Script & Bible Studio.",
             "Open Script & Bible Studio → Zaimi Vocab & Title Bank and generate 5 title ideas for a Roblox Malaysia Short."),
        item("skill-creator", "Skill", skill("skill-creator"), "Create and improve your own local skills (SKILL.md in /.claude/skills/skill-creator).",
             "Use the skill-creator skill to turn my Shorts editing routine into a new local skill."),
        item("Daily Toolbox ({} Tools)".format(n_srv + CLIENT_TOOLS), "Workspace", not missing and t["ffmpeg"],
             "{} offline file tools (Pillow, pillow-heif, pypdf, PyMuPDF, rembg, FFmpeg) + {} instant browser tools. Universal dropzone, ⌘K, pins, usage-based Quick Actions.{}".format(
                 n_srv, CLIENT_TOOLS, " Missing: " + ", ".join(missing) if missing else ""),
             "Switch the Hub to 🧰 Daily Toolbox, then convert my iPhone HEIC photos to JPG and compress this PDF."),
        item("Chat & Session Recall", "Workspace", True,
             "100% Offline. data/session_recall.json: AI chat summaries with tags, 1-click Resume Prompt and Full Studio Context (.md).",
             "Read the latest entry in data/session_recall.json and pick up where we left off."),
    ] + [item(n, "Dashboard tab", True, d, p) for n, d, p in (
        ("Pipeline", "Kanban: Idea → Published with a 5-step QC gate.", "Show my Pipeline cards that are stuck before QC Gate."),
        ("Automation Lab", "Long-Form Draft Builder, Smart Shorts Slicer, Archive Batch Queue, Live Export Gallery & Publish Kit.", "Open the Automation Lab and slice Shorts from my latest Long video."),
        ("Script & Bible Studio", "Markdown scripts + YouTube bible with version recall.", "Polish my latest script against youtube_bible.md."),
        ("Moodboard", "Notes, links, images for YouTube ideas.", "Add a Moodboard note with this thumbnail idea."),
        ("CapCut Vault", "Browse and back up CapCut drafts.", "Back up my newest CapCut draft to /backups/capcut."),
        ("Prompt Vault", "Gemini Pro + Claude prompt templates.", "Give me the Long script prompt from the Prompt Vault filled in for this title."),
        ("Second Brain", "Daily check-in, weekly YouTube targets, channel learnings, Chat & Session Recall.", "Read /data/learnings.md and my Second Brain targets, then plan this week."),
    )])

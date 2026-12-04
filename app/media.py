"""FFmpeg / Whisper helpers. Optional deps are detected, never installed here."""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from . import highlights, malay_titler, situation
from .config import AUDIO_EXT, DATA, SFX

EXTRA = ["/opt/homebrew/bin", "/usr/local/bin"] + [str(p) for p in Path(sys.prefix).glob("lib/python*/site-packages/static_ffmpeg/bin/*")]


def which(name):
    return shutil.which(name, path=os.pathsep.join([os.environ.get("PATH", "")] + EXTRA))


def tools():
    ff = which("ffmpeg")
    libass = False
    if ff:
        out = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        libass = " subtitles " in out
    sfx = [p.name for p in sorted(SFX.iterdir()) if p.suffix.lower() in AUDIO_EXT] if SFX.exists() else []
    return {"ffmpeg": bool(ff), "ffprobe": bool(which("ffprobe")), "libass": libass,
            "whisper": importlib.util.find_spec("faster_whisper") is not None, "sfx": sfx}


def run(cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[-600:])
    return r


def probe(src):
    r = run([which("ffprobe"), "-v", "error", "-show_entries", "format=duration:stream=codec_type",
             "-of", "json", str(src)])
    info = json.loads(r.stdout)
    return {"duration": float(info["format"]["duration"]),
            "audio": any(s.get("codec_type") == "audio" for s in info.get("streams", []))}


LOUDNORM = "loudnorm=I=-14:TP=-1.0:LRA=11"  # YouTube's loudness target


# ---------- Thumbnail grabber: top-N sharp, high-action frames ----------
def grab_frames(src, outdir, n=5, log=print):
    """Sample ~80 candidate frames (scene changes + even spacing), score sharpness (Laplacian variance, dark frames
    penalised), keep the best n at least a few seconds apart, export full-res JPGs. Returns file names."""
    import numpy as np
    dur = probe(src)["duration"]
    step = max(dur / 80.0, 0.5)
    vf = "select='gt(scene\\,0.25)+gte(t-prev_selected_t\\,{:.2f})+isnan(prev_selected_t)',scale=256:256,format=gray,showinfo".format(step)
    log("Scanning frames for sharp, high-action moments…")
    r = subprocess.run([which("ffmpeg"), "-hide_banner", "-i", str(src), "-an", "-vf", vf, "-fps_mode", "vfr",
                        "-f", "rawvideo", "-"], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip()[-400:])
    times = [float(t) for t in re.findall(r"pts_time:([\d.]+)", r.stderr.decode("utf-8", "replace"))]
    frames = np.frombuffer(r.stdout, np.uint8)
    count = min(len(times), frames.size // (256 * 256))
    if not count:
        raise RuntimeError("No frames could be read from this video.")
    frames = frames[:count * 256 * 256].reshape(count, 256, 256).astype(np.float32)
    scored = []
    for t, f in zip(times, frames):
        lap = 4 * f[1:-1, 1:-1] - f[:-2, 1:-1] - f[2:, 1:-1] - f[1:-1, :-2] - f[1:-1, 2:]
        score = float(lap.var()) * (0.2 if f.mean() < 25 else 1.0)
        scored.append((score, t))
    gap = max(min(dur / (n * 2.0), 10.0), 1.0)
    picked = []
    for score, t in sorted(scored, reverse=True):
        if all(abs(t - u) >= gap for _, u in picked):
            picked.append((score, t))
        if len(picked) == n:
            break
    outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob("frame_*.jpg"):
        old.unlink()
    names = []
    for i, (_, t) in enumerate(sorted(picked, key=lambda x: x[1]), 1):
        name = "frame_{:02d}_{:.1f}s.jpg".format(i, t)
        run([which("ffmpeg"), "-y", "-hide_banner", "-ss", "{:.3f}".format(t), "-i", str(src), "-frames:v", "1", "-q:v", "2",
             str(outdir / name)])
        names.append(name)
        log("Saved {}".format(name))
    return names


# ---------- Long: silence rough-cut ----------
def audio_streams(src):
    """Audio streams in order: [{'index': n, 'title': str}] (Track 0 = first)."""
    r = run([which("ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries",
             "stream=index:stream_tags=title", "-of", "json", str(src)])
    return [{"index": i, "title": (s.get("tags") or {}).get("title", "")}
            for i, s in enumerate(json.loads(r.stdout).get("streams", []))]


def detect_silence(src, db, min_s, track=None):
    """track: audio-stream number to analyse (e.g. 0 = mic); None = ffmpeg default."""
    r = subprocess.run([which("ffmpeg"), "-hide_banner", "-nostats", "-i", str(src), "-vn"]
                       + (["-map", "0:a:{}".format(track)] if track is not None else []) + ["-af", "silencedetect=noise={}dB:d={}".format(db, min_s), "-f", "null", "-"],
                       capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(starts, ends + [None] * (len(starts) - len(ends))))


def keep_segments(duration, silences, pad):
    keep, cur = [], 0.0
    for s, e in silences:
        end = min(duration, s + pad)
        if end - cur > 0.05:
            keep.append((round(cur, 3), round(end, 3)))
        cur = duration if e is None else max(cur, e - pad)
    if duration - cur > 0.05:
        keep.append((round(cur, 3), round(duration, 3)))
    return keep


def rough_cut(src, out, cfg, log):
    info = probe(src)
    if not info["audio"]:
        raise RuntimeError("Source has no audio track — nothing to detect silence on.")
    log("Detecting silence ({} dB, ≥{}s)…".format(cfg["silence_threshold_db"], cfg["silence_min_seconds"]))
    sil = detect_silence(src, cfg["silence_threshold_db"], cfg["silence_min_seconds"])
    segs = keep_segments(info["duration"], sil, cfg["silence_padding_seconds"])
    kept = sum(e - s for s, e in segs)
    log("{} gaps found → keeping {:.0f}s of {:.0f}s in {} segments".format(len(sil), kept, info["duration"], len(segs)))
    if not segs:
        raise RuntimeError("Everything was detected as silence — lower the threshold in Studio Settings.")
    expr = "+".join("between(t,{},{})".format(s, e) for s, e in segs)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("[0:v]select='{0}',setpts=N/FRAME_RATE/TB[v];[0:a]aselect='{0}',asetpts=N/SR/TB{1}[a]".format(
            expr, "," + LOUDNORM if int(cfg.get("youtube_loudnorm", 1)) else ""))
        script = f.name
    if int(cfg.get("youtube_loudnorm", 1)):
        log("Audio master: -14 LUFS YouTube loudnorm (TP -1.0, LRA 11)")
    log("Rendering rough-cut (this can take a while)…")
    try:
        run([which("ffmpeg"), "-y", "-hide_banner", "-i", str(src), "-/filter_complex", script,
             "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", str(cfg.get("video_crf", 20)), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(out)])
    finally:
        os.unlink(script)
    edl = out.with_suffix(".cuts.md")
    edl.write_text("# Rough-cut: {}\n\nKept {:.1f}s of {:.1f}s ({} segments)\n\n| # | Start | End |\n|---|---|---|\n".format(
        Path(src).name, kept, info["duration"], len(segs)) +
        "\n".join("| {} | {:.2f} | {:.2f} |".format(i + 1, s, e) for i, (s, e) in enumerate(segs)), "utf-8")
    return [out.name, edl.name]


# ---------- Shorts: batch slicer ----------
_models = {}
CANCEL = threading.Event()  # set by "Stop & Free RAM"; long loops raise Cancelled


class Cancelled(Exception):
    pass


def rss_mb():
    """RSS (MB) of this process + all descendants (ffmpeg etc.)."""
    try:
        rows = subprocess.run(["ps", "-axo", "pid=,ppid=,rss="], capture_output=True, text=True).stdout.split("\n")
        kids, rss = {}, {}
        for r in rows:
            f = r.split()
            if len(f) == 3:
                kids.setdefault(int(f[1]), []).append(int(f[0]))
                rss[int(f[0])] = int(f[2])
        todo, tot = [os.getpid()], 0
        while todo:
            p = todo.pop()
            tot += rss.get(p, 0)
            todo += kids.get(p, [])
        return tot / 1024.0
    except Exception:
        return 0.0


def free_ram():
    """Unload cached Whisper models, gc, and ask macOS malloc to hand pages back."""
    import gc
    n = len(_models)
    _models.clear()
    situation.unload()
    gc.collect()
    try:
        import ctypes
        ctypes.CDLL("libSystem.dylib").malloc_zone_pressure_relief(None, 0)
    except Exception:
        pass
    return n


def kill_children():
    """SIGKILL every ffmpeg/ffprobe descendant of this process; returns count."""
    import signal
    rows = subprocess.run(["ps", "-axo", "pid=,ppid=,comm="], capture_output=True, text=True).stdout.split("\n")
    kids, name = {}, {}
    for r in rows:
        f = r.split(None, 2)
        if len(f) == 3:
            kids.setdefault(int(f[1]), []).append(int(f[0]))
            name[int(f[0])] = os.path.basename(f[2])
    from . import llm_titler
    todo, n = [os.getpid()], llm_titler.kill()  # Qwen titler child first (frees its model RAM at once)
    while todo:
        for c in kids.get(todo.pop(), []):
            todo.append(c)
            if name.get(c) in ("ffmpeg", "ffprobe"):
                try:
                    os.kill(c, signal.SIGKILL)
                    n += 1
                except OSError:
                    pass
    return n
WHISPER_MODELS = ("large-v3-turbo", "base")
# Malaysian gaming vocabulary primes Whisper toward Zaimi's slang and names (BM + Roblox English).
ZAIMI_PROMPT = ("Zaimi, gbz, korang, aku, alamak, lari, habis, menyesal, weh, takde, Ikan Paus, "
                "Roblox Malaysia, Brainrot, Lucky Block, SCP, jumpscare, noob, pro, GG.")
SLANG_MAP = DATA / "malay_slang_map.json"


def slang_map():
    """data/malay_slang_map.json -> [(token tuple, replacement)], longest phrases first. Edited in Script & Bible Studio."""
    try:
        d = json.loads(SLANG_MAP.read_text("utf-8"))
    except (OSError, ValueError):
        return []
    pairs = [(tuple(k.lower().split()), str(v)) for k, v in d.items() if not k.startswith("_") and k.strip() and isinstance(v, str)]
    return sorted(pairs, key=lambda x: -len(x[0]))


def _norm(w):
    return re.sub(r"[^\w]", "", w.lower())


def fix_slang(words, pairs=None):
    """Merge/replace Whisper word tokens using the slang map (multi-word keys span tokens; timing and punctuation kept)."""
    pairs = slang_map() if pairs is None else pairs
    if not pairs or not words:
        return words
    out, i = [], 0
    while i < len(words):
        for key, rep in pairs:
            n = len(key)
            if tuple(_norm(w.word) for w in words[i:i + n]) == key:
                first, last = words[i].word, words[i + n - 1].word
                lead = first[:len(first) - len(first.lstrip())]
                tail = re.search(r"[^\w]*$", last.strip()).group(0)
                out.append(SimpleNamespace(word=lead + rep + tail, start=words[i].start, end=words[i + n - 1].end,
                                           probability=getattr(words[i], "probability", 1.0)))
                i += n
                break
        else:
            out.append(words[i])
            i += 1
    return fix_context_words(out)


FAMILY = {"atuk", "atok", "tok", "nenek", "opah", "wan", "datuk", "grandpa", "granny", "grandma", "cucu"}


def fix_context_words(words, window=40):
    """Whisper's 'cucun' by context: repeated (cucun cucun) → susun; atuk/nenek… within ±40 words → cucu; else susun."""
    norm = [_norm(w.word) for w in words]
    for i, n in enumerate(norm):
        if n != "cucun":
            continue
        rep = (i and norm[i - 1] in ("cucun", "susun")) or (i + 1 < len(norm) and norm[i + 1] == "cucun")
        fam = any(x in FAMILY for x in norm[max(0, i - window):i + window])
        new = "susun" if rep or not fam else "cucu"
        w = words[i].word
        words[i] = SimpleNamespace(word=re.sub(r"(?i)cucun", new.upper() if w.strip().isupper() else new.capitalize() if w.strip()[:1].isupper() else new, w),
                                   start=words[i].start, end=words[i].end, probability=getattr(words[i], "probability", 1.0))
    return words


def _mmss(t):
    t = int(max(t, 0))
    return "{:02d}:{:02d}".format(t // 60, t % 60)


def transcribe(audio, model_name, prompt=None, language=None, log=None):
    """audio: float32 16k mono array (decoded by ffmpeg — faster-whisper's own PyAV open() breaks on newer av).
    language: "ms" locks Bahasa Melayu; None = auto-detect (BM/EN mixed). Words pass through the slang map."""
    from faster_whisper import WhisperModel
    if model_name not in _models:
        _models[model_name] = WhisperModel(model_name, compute_type="int8")
    segments, info = _models[model_name].transcribe(audio, word_timestamps=True, language=language or None, vad_filter=True,
                                                     initial_prompt=" ".join(x for x in (ZAIMI_PROMPT, prompt, malay_titler.whisper_terms()) if x))
    words, segs = [], []
    total = max(len(audio) / 16000.0, 0.001)
    t0, reached, stop = time.time(), [0.0], threading.Event()

    def report():  # live line, rewritten in place every 2s (also between segments, so it never looks frozen)
        if log:
            log("Transcribing: {}% ({} / {}) · {}s elapsed".format(min(int(reached[0] / total * 100), 99), _mmss(reached[0]), _mmss(total), int(time.time() - t0)), "transcribe")

    def ticker():
        while not stop.wait(2):
            report()
    report()
    threading.Thread(target=ticker, daemon=True).start()
    try:
        for seg in segments:
            segs.append((seg.start, seg.end))
            words.extend(seg.words or [])
            reached[0] = seg.end
            if CANCEL.is_set():
                raise Cancelled("Stopped by user")
    finally:
        stop.set()
    if log:
        log("Transcribing: 100% ({0} / {0}) · {1}s elapsed".format(_mmss(total), int(time.time() - t0)), "transcribe")
    return fix_slang(words), segs, getattr(info, "language", language)


CACHE = DATA / "transcript_cache"


def _cache_key(src, model, lang, prompt):
    st = Path(src).stat()
    slang = DATA / "malay_slang_map.json"
    raw = "|".join(map(str, (Path(src).name, st.st_size, int(st.st_mtime), model, lang, prompt, slang.stat().st_mtime if slang.exists() else 0)))
    return hashlib.sha1(raw.encode()).hexdigest()[:20]


def transcribe_cached(src, audio, model, prompt, lang, log):
    """Stage 1: full transcript with word/sentence boundaries, cached to /data/transcript_cache/<key>.json."""
    f = CACHE / (_cache_key(src, model, lang, prompt) + ".json")
    if f.exists():
        try:
            d = json.loads(f.read_text("utf-8"))
            log("Stage 1/4 · Transcript cache hit — skipped Whisper ({} words)".format(len(d["words"])))
            return [SimpleNamespace(**w) for w in d["words"]], [tuple(x) for x in d["segs"]], d["language"]
        except Exception:
            pass
    words, segs, detected = transcribe(audio, model, prompt, lang, log)
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"language": detected, "segs": segs, "words": [
            {"word": w.word, "start": w.start, "end": w.end, "probability": getattr(w, "probability", 1.0)} for w in words]}), "utf-8")
    except Exception:
        pass
    return words, segs, detected


def srt_time(t):
    ms = int(round(max(t, 0) * 1000))
    return "{:02d}:{:02d}:{:02d},{:03d}".format(ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def write_srt(words, path, per_line=3):
    out = []
    for n, i in enumerate(range(0, len(words), per_line), 1):
        c = words[i:i + per_line]
        out.append("{}\n{} --> {}\n{}\n".format(n, srt_time(c[0].start), srt_time(c[-1].end), " ".join(w.word.strip() for w in c)))
    Path(path).write_text("\n".join(out), "utf-8")


def ass_time(t):
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return "{}:{:02d}:{:05.2f}".format(int(h), int(m), s)


def write_ass(words, path, per_line=3):
    """YouTube Shorts safe zone (1080x1920): L60/R150 clears the like/comment/share rail, MarginV 480 keeps text above
    the 420px title bar; WrapStyle 0 auto-wraps inside the margins."""
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
            "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
            "MarginR, MarginV, Encoding\n"
            "Style: Pop,Arial Black,80,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,7,3,2,60,150,480,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    lines = []
    for i in range(0, len(words), per_line):
        c = words[i:i + per_line]
        text = " ".join(w.word.strip() for w in c).upper().replace("{", "").replace("}", "")
        lines.append("Dialogue: 0,{},{},Pop,,0,0,0,,{{\\fscx115\\fscy115\\t(0,120,\\fscx100\\fscy100)}}{}".format(
            ass_time(c[0].start), ass_time(c[-1].end), text))
    Path(path).write_text(head + "\n".join(lines), "utf-8")
    return " ".join(w.word.strip() for w in words)


def vertical(mode, zoom=315):
    """'crop' = Full Zoom 9:16 at CapCut scale % (100% = width fits 1080 -> 608px tall); else blurred-background fit."""
    if mode == "crop":
        h = round(608 * max(float(zoom or 315), 1) / 100)
        return ("[0:v]scale=-2:{h},crop=min(iw\\,1080):min(ih\\,1920):(iw-min(iw\\,1080))/2:(ih-min(ih\\,1920))/2,"
                "pad=1080:1920:(1080-iw)/2:(1920-ih)/2:black,setsar=1[v0]").format(h=h)
    return ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
            "boxblur=20:5[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v0]")


def slice_shorts(src, outdir, opts, cfg, meta_fn, log, progress):
    t = tools()
    info = probe(src)
    clip_len = max(25.0, min(float(opts.get("clip_seconds") or 58), float(cfg.get("shorts_max_seconds", 59)), 58.0))
    count = int(opts.get("count") or 0)  # 0 = Auto: all quality moments (Natural Yield)
    subs = bool(opts.get("subtitles")) and t["whisper"] and t["libass"] and info["audio"]  # burn-in only when "With Safe-Zone Subtitles"
    prompt = ", ".join(x for x in (opts.get("context"), Path(src).stem.replace("_", " ")) if x)
    framing = opts.get("framing") or "crop"
    camera = opts.get("camera") if opts.get("camera") in ("track", "capcut") else "center"
    if camera != "center":  # Advance Clip: Roblox avatar-locked X/Y follow + punch-in zoom (tracker.py)
        from . import tracker
        vw, vh, vfps = tracker.video_info(which("ffprobe"), src)
        log("Advance Clip camera: {} ({}x{} @ {:.0f} fps)".format(
            "X/Y follow + punch zoom → MP4" if camera == "track" else "CapCut draft with X/Y + zoom keyframes", vw, vh, vfps))
    sfx = opts.get("sfx") or "auto"
    pool = [] if sfx == "none" else [SFX / sfx] if sfx != "auto" else [SFX / n for n in t["sfx"]]
    lufs = "," + LOUDNORM if opts.get("loudnorm", True) else ""
    if lufs:
        log("Audio master: -14 LUFS YouTube loudnorm (TP -1.0, LRA 11)")
    words, segs = [], []
    smart = bool(opts.get("smart", True)) and info["audio"]
    if info["audio"]:
        log("Decoding audio…")
        audio = highlights.load_audio(src, which("ffmpeg"))
    T, t_start = {}, time.time()  # ⏱ per-stage timing, logged at the end
    if info["audio"] and t["whisper"]:  # transcript feeds highlight scoring, sentence snapping, .srt and _meta.md (even with No Subtitles)
        model = opts.get("whisper_model") if opts.get("whisper_model") in WHISPER_MODELS else "large-v3-turbo"
        lang = "ms" if opts.get("language") == "ms" else None
        log("Stage 1/4 · Transcribing full video ({}, {})…{}".format(model, "Malay (ms)" if lang else "Auto-Detect BM/EN",
                                                        " First use downloads the model (~1.6 GB) once." if model == "large-v3-turbo" and model not in _models else ""))
        words, segs, detected = transcribe_cached(src, audio, model, prompt, lang, log)
        log("Transcript: {} words, {} sentences{}".format(len(words), len(segs), "" if lang else " (detected: {})".format(detected)))
    if smart:
        vibe = opts.get("vibe") or "mix"
        scenes = None
        if vibe in ("mix", "epic"):
            log("Scanning screen action (scene changes)…")
            scenes = highlights.scene_times(src, which("ffmpeg"))
        moments = highlights.pick_moments(highlights.energy_db(audio), words, info["duration"], count, clip_len, vibe, scenes, segs)
    else:
        log("Sequential slicing (smart detector off or no audio).")
        moments = [(i * clip_len, min(clip_len, info["duration"] - i * clip_len), 0, "sequential")
                   for i in range(count or 5) if info["duration"] - i * clip_len >= 3]
    if not moments:
        raise RuntimeError("No highlight moments found — try a video with more audio dynamics.")
    moments = sorted(moments, key=lambda m: m[0])  # chronological: clips follow the video's real timeline
    log("Stage 2/4 · Identified {} story moments (timeline order): {}".format(
        len(moments), ", ".join("{:02d}m{:02d}s +{:.1f}s".format(int(m[0]) // 60, int(m[0]) % 60, m[1]) for m in moments)))
    progress(0.40)
    T["transcribe + pick"] = time.time() - t_start
    sits, t0 = [], time.time()  # Stage 3: scan screens for ALL moments before any rendering starts
    for i, (ss, dur, score, reason) in enumerate(moments):
        cwt = " ".join(w.word.strip() for w in words if ss <= w.start < ss + dur)
        try:
            sits.append(situation.analyze(which("ffmpeg"), src, ss, dur, cwt, reason, info["duration"]))
        except Exception as e:
            sits.append(None)
            log("  Screen analyzer skipped: {}".format(e))
        log("Stage 3/4 · Visual scan: {}/{} clips · {}s elapsed".format(i + 1, len(moments), int(time.time() - t0)), "scan")
        progress(0.40 + 0.05 * (i + 1) / len(moments))  # bar: transcribe ≈ 0–40%, scan 40–45%, titler 45–65%, render 65–100%
    sits, hud = situation.drop_hud(sits)  # words on screen in most clips (Shop, Items…) are the HUD, not the event
    if hud:
        log("  HUD ignored for situations: {}".format(", ".join(sorted(hud)[:12])))
    T["screen scan"] = time.time() - t0
    situation.unload()  # free the OCR model before the render stage
    _models.clear()  # words are done → drop Whisper (~1.5 GB) before Gemma loads
    __import__("gc").collect()
    tis, clips = [], []
    from .llm_titler import video_villain
    vname = " ".join(filter(None, (opts.get("game"), Path(src).stem.replace("_", " "))))
    boss = video_villain(vname, " ".join(w.word for w in words))  # the name Zaimi keeps saying (LOCUST 35x) = every clip's villain
    if boss:
        log("  Villain of this video: {} (from the video name + your dialogue)".format(boss.upper()))
    for i, (ss, dur, score, reason) in enumerate(moments):
        cwt = " ".join(w.word.strip() for w in words if ss <= w.start < ss + dur)
        tis.append(malay_titler.analyze(cwt, sits[i], reason, ss, dur))
        clips.append({"transcript": cwt, "ocr": (sits[i] or {}).get("ocr", []), "reason": reason,
                      "source": Path(src).stem.replace("_", " "), "game": opts.get("game", ""),
                      "video": str(src), "start": ss, "dur": dur, "villain": boss})  # frames for the Gemma vision titler
    t0 = time.time()
    try:
        malay_titler.refine(tis, clips, log, lambda v: progress(0.45 + 0.2 * v), opts.get("titler_model") or "auto")  # Gemma 4 / Qwen3.5 (MLX) loads once for all clips, then exits → zero idle RAM
    except Cancelled:
        raise
    except Exception as e:  # titles are never worth losing the batch over
        log("  Titler skipped ({}), using transcript titles".format(e))
    T["AI titler"] = time.time() - t0
    t0 = time.time()
    log("Stage 4/4 · Dynamic slice: rendering {} clips at their natural length".format(len(moments)))
    outputs, failed = [], []
    for i, (ss, dur, score, reason) in enumerate(moments):
        try:
            outputs += _render_clip(i, ss, dur, reason, sits[i], tis[i], len(moments), src, outdir, opts, cfg, meta_fn, log, words, info,
                                    camera, framing, subs, pool, lufs, (vw, vh, vfps) if camera != "center" else None, audio if info["audio"] else None)
        except Cancelled:
            raise
        except Exception as e:  # one broken clip (corrupt frames, odd audio) never stops the batch
            failed.append(i + 1)
            log("  ⚠️ Clip {:02d} skipped: {}".format(i + 1, str(e).strip().splitlines()[-1][:200] if str(e).strip() else type(e).__name__))
        progress(0.65 + 0.35 * (i + 1) / len(moments))
    if failed:
        log("Done with {} skipped clip(s): {}".format(len(failed), ", ".join("{:02d}".format(n) for n in failed)))
    T["render"] = time.time() - t0
    T["total"] = time.time() - t_start
    log("⏱ Timing: " + " · ".join("{} {}m{:02d}s".format(k, int(v) // 60, int(v) % 60) for k, v in T.items()))
    if not outputs:
        raise RuntimeError("Every clip failed to render — see the log above.")
    return outputs


def _render_clip(i, ss, dur, reason, sit, ti, total, src, outdir, opts, cfg, meta_fn, log, words, info, camera, framing, subs, pool, lufs, vinfo, audio):
    """Render one Short (+ _meta.md / .srt) → list of output names."""
    from . import capcutdraft, tracker
    if vinfo:
        vw, vh, vfps = vinfo
    outputs = []
    if True:
        if not sit and ti["slug"] == "ZAIMI_MOMEN":
            ti["slug"] = "ZAIMI_" + highlights.moment_name(i + 1, ss, dur, reason, info["duration"]).split("_", 1)[1].rsplit("_", 1)[0]
        sit = dict(sit or {}, ti=ti)
        name = "{:02d}_{}_{:02d}m{:02d}s".format(i + 1, ti["slug"], int(ss) // 60, int(ss) % 60)
        if sit.get("slug"):
            log("  Situation: {} ← screen: {} · evidence: {}".format(sit["slug"], ", ".join(sit["ocr"][:5]) or ("(no text read)" if sit["ocr_ok"] else "(OCR unavailable)"),
                                                              ", ".join(sit["evidence"]) or "—"))
        log("[{}/{}] {} @ {:.0f}s ({:.0f}s) — {}".format(i + 1, total, name, ss, dur, reason))
        track = None
        if camera != "center":
            track = tracker.analyze(which("ffmpeg"), src, ss, dur, vw, vh, opts.get("zoom"), audio)
            log("  Tracking: {} punch-in(s){} · base {:.0f}% · pan ±{:.0f}%".format(
                len(track["peaks"]), " at " + ", ".join("{:.1f}s".format(t) for t, _ in track["peaks"]) if track["peaks"] else "",
                track["base"], max(abs(track["cx"] - 0.5).max(), 0) * 100))
        with tempfile.TemporaryDirectory() as tmp:
            fc, vout, transcript = vertical(framing, opts.get("zoom")), "[v0]", ""
            cw = [w for w in words if ss <= w.start < ss + dur]
            if cw:
                shifted = [SimpleNamespace(word=w.word, start=w.start - ss, end=min(w.end, ss + dur) - ss) for w in cw]
                transcript = " ".join(w.word.strip() for w in shifted)
                write_srt(shifted, outdir / (name + ".srt"))  # always saved, for CapCut import
                if subs:  # "With Centered Subtitles"
                    write_ass(shifted, Path(tmp) / "subs.ass")
                    fc += ";[v0]subtitles=subs.ass[v1]"
                    vout = "[v1]"
            if camera == "capcut":  # no MP4: a 9:16 CapCut draft with keyframes you can tweak by hand
                dname = "{}_{}".format(Path(src).stem, name)
                capcutdraft.short_draft(dname, src, ss, dur, tracker.keyframes(track, vw, vh), log)
                log("  CapCut draft saved: " + dname)
                md = outdir / (name + "_meta.md")
                md.write_text(meta_fn(i + 1, ss, dur, transcript, reason, sit), "utf-8")
                return ["CapCut: " + dname, md.name] + ([name + ".srt"] if cw else [])
            tv = None
            if camera == "track":
                tv = Path(tmp) / "track.mp4"
                tracker.render(which("ffmpeg"), src, ss, dur, vw, vh, vfps, track, tv, cfg.get("video_crf", 20) - 4)
                fc = "[TV:v]setsar=1[v0]" + fc[fc.index("[v0]") + 4:]
            cmd = [which("ffmpeg"), "-y", "-hide_banner", "-ss", str(ss), "-t", str(dur), "-i", str(src)]
            fx = pool[i % len(pool)] if pool else None
            amap = "0:a?" if info["audio"] else None
            if fx and fx.exists():
                cmd += ["-i", str(fx)]
                vol = cfg.get("shorts_sfx_volume", 0.35)
                fc += (";[1:a]volume={}[s];[0:a][s]amix=inputs=2:duration=first:normalize=0{}[aout]".format(vol, lufs)
                       if info["audio"] else ";[1:a]volume={},apad{}[aout]".format(vol, lufs))
                amap = "[aout]"
            elif info["audio"] and lufs:
                fc += ";[0:a]" + LOUDNORM + "[aout]"
                amap = "[aout]"
            if tv:
                fc = fc.replace("[TV:v]", "[{}:v]".format(cmd.count("-i")))
                cmd += ["-i", str(tv)]
            cmd += ["-filter_complex", fc, "-map", vout]
            if amap:
                cmd += ["-map", amap, "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
            out = outdir / (name + ".mp4")
            cmd += ["-t", str(dur), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", str(cfg.get("video_crf", 20)), "-movflags", "+faststart", str(out)]
            run(cmd, cwd=tmp)
        md = outdir / (name + "_meta.md")
        md.write_text(meta_fn(i + 1, ss, dur, transcript, reason, sit), "utf-8")
        outputs += [out.name, md.name] + ([name + ".srt"] if cw else [])
    return outputs

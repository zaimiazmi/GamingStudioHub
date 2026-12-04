"""Qwen2.5-3B Local Titler (MLX, 100% offline): context-grounded ZAIMI_ slug + ALL-CAPS title + 2-sentence Malay description per clip.

Runs in a child process (`python -m app.llm_titler in.json out.json`): the model loads once for the whole batch and
all of its RAM is returned to macOS when the process exits. `run()` returns None when MLX is unavailable → caller falls back.
"""
import gc
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MODEL = "mlx-community/Qwen2.5-3B-Instruct-4bit"
SUFFIX = " (Roblox Malaysia) #shorts"
PERSONA = """You write YouTube Shorts metadata for ZAIMI, a Malaysian Roblox YouTuber (channel "Roblox Malaysia").
Voice: casual Manglish (Malay + English gaming words), FIRST PERSON: Zaimi says "aku", calls viewers "korang" / "geng". Hype, funny, zero fluff.
Rules:
- The Whisper transcript is the truth. Pick the main thing that happens or that Zaimi reacts to in it, and use the exact items, places and names he says.
- Never invent anything that is not in the transcript or on-screen text.
- "slug": exactly 3 UPPERCASE words joined by "_" naming that event, taken from words in the transcript.
- "title": ONE ALL-CAPS hook sentence with spaces (no underscores), max 60 characters, first person (AKU...), about that event. No hashtags.
- "desc": exactly 2 short Malay sentences in first person ("Aku ...", "korang ..."), what happened in this clip.
Reply with ONE JSON object only: {"slug": "...", "title": "...", "desc": "..."}"""
# one worked example (deliberately unrelated to any real clip) so the 3B model copies the format, not the content
SHOT = ("Video: Obby Tower\nGame/Map: Tower of Hell\nOn-screen text (OCR): Stage 12\n"
        "What Zaimi says in this clip (Whisper):\n\"\"\"Okay geng stage dua belas. Lompat sini... eh eh EH! Jatuh! Weh aku dah dekat gila dengan top!\"\"\"",
        '{"slug": "JATUH_STAGE_12", "title": "AKU JATUH DEKAT STAGE 12, DAH NAK SAMPAI TOP!", '
        '"desc": "Aku dah nak sampai top Tower of Hell tapi terlepas lompat kat stage 12. Korang rasa aku patut try lagi tak?"}')


def available():
    return sys.platform == "darwin" and importlib.util.find_spec("mlx_lm") is not None


def _user(c):
    return ("Video: {source}\nGame/Map: {game}\nOn-screen text (OCR): {ocr}\nWhat Zaimi says in this clip (Whisper):\n\"\"\"{tr}\"\"\"").format(
        source=c.get("source") or "-", game=c.get("game") or "-", 
        ocr=", ".join(c.get("ocr") or []) or "-", tr=(c.get("transcript") or "(no speech)")[:2400])


def _words(s, n=None):
    w = [x for x in re.sub(r"[^A-Z0-9]+", " ", (s or "").upper()).split() if x != "ZAIMI"]
    return w[:n] if n else w


def clean(raw):
    """Parse + sanitise one model reply → {slug, title, desc} or None."""
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    slug = _words(d.get("slug"), 3) or _words(d.get("title"), 3)
    title = re.sub(r"\s*\(ROBLOX MALAYSIA\).*$|#\w+", "", str(d.get("title") or "").upper().replace("_", " "), flags=re.I).strip(" -—")
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", str(d.get("desc") or "").strip()) if s.strip()]
    if len(slug) < 2 or not title or not sents:
        return None
    return {"slug": "ZAIMI_" + "_".join(slug), "title": title[:80] + SUFFIX, "desc": " ".join(sents[:2]), "llm": True, "full_desc": True}


def _worker(inp, outp):
    """Child process: load once → generate every clip → write JSON → exit (RAM freed)."""
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler
    clips = json.loads(Path(inp).read_text("utf-8"))
    model, tok = load(MODEL)
    sampler = make_sampler(temp=0.3)
    out = []
    for i, c in enumerate(clips):
        msgs = [{"role": "system", "content": PERSONA}, {"role": "user", "content": SHOT[0]}, {"role": "assistant", "content": SHOT[1]},
                {"role": "user", "content": _user(c)}]
        prompt = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False)
        res = None
        for _ in range(2):  # one retry if the reply isn't valid JSON
            res = clean(generate(model, tok, prompt=prompt, max_tokens=220, sampler=sampler, verbose=False))
            if res:
                break
        out.append(res)
        print("LLM {}/{}".format(i + 1, len(clips)), file=sys.stderr, flush=True)
    del model, tok
    gc.collect()
    Path(outp).write_text(json.dumps(out, ensure_ascii=False), "utf-8")


def run(clips, log=lambda *a, **k: None, timeout=1800):
    """clips: [{transcript, ocr, source, game, reason}] → [dict|None] aligned with clips, or None if MLX is unavailable/failed."""
    if not clips or not available():
        return None
    root = Path(__file__).resolve().parent.parent
    with tempfile.TemporaryDirectory() as tmp:
        inp, outp = Path(tmp) / "in.json", Path(tmp) / "out.json"
        inp.write_text(json.dumps(clips, ensure_ascii=False), "utf-8")
        p = subprocess.Popen([sys.executable, "-m", "app.llm_titler", str(inp), str(outp)], cwd=root,
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        tail = []
        try:
            for line in p.stderr:
                line = line.strip()
                if line.startswith("LLM "):
                    log("Qwen2.5-3B titler (MLX, offline): {} clips".format(line[4:]), "llm")
                elif line:
                    tail = (tail + [line])[-5:]
            p.wait(timeout=timeout)
        except BaseException:
            p.kill()
            raise
        finally:
            gc.collect()
        if p.returncode or not outp.exists():
            log("  Local LLM titler failed ({}), using transcript fallback.".format(tail[-1] if tail else "exit {}".format(p.returncode)))
            return None
        return json.loads(outp.read_text("utf-8"))


if __name__ == "__main__":
    _worker(sys.argv[1], sys.argv[2])

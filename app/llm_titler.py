"""Qwen2.5-7B Local Titler (MLX, 100% offline; 3B = emergency fallback): context-grounded ZAIMI_ slug + ALL-CAPS title + 2-sentence Malay description per clip.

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

MODELS = ["mlx-community/Qwen2.5-7B-Instruct-4bit", "mlx-community/Qwen2.5-3B-Instruct-4bit"]  # 7B default, 3B only if 7B fails to load
SUFFIX = " (Roblox Malaysia) #shorts #robloxmalaysia"
PERSONA = """You write YouTube Shorts metadata for ZAIMI, a Malaysian Roblox YouTuber (channel "Roblox Malaysia").
Voice: casual Malaysian Manglish (Bahasa Melayu Malaysia + English gaming words), FIRST PERSON: Zaimi says "aku", calls viewers "korang" / "geng". Hype, funny, zero fluff.
Language (strict):
- Write ONLY Bahasa Melayu Malaysia as spoken by Malaysian gamers: aku, korang, geng, tak, nak, dah, boleh, gila, padu, mantap, best, rupanya, macam mana, kat, je, lah.
- NEVER use Indonesian words: bisa, banget, nggak, gak, kalo, gue, gua, kamu, aja, udah, mau, pengen, ternyata, gimana, keren, seru, bikin, uang, mobil, temen.
- Every word must be a real, correctly spelled Malay or English word. Never make up or misspell words; if unsure, use a simple common word.
Rules:
- The Whisper transcript is the truth. Pick the main thing that happens or that Zaimi reacts to in it, and use the exact items, places and names he says.
- Never invent anything that is not in the transcript or on-screen text.
- "slug": exactly 3 UPPERCASE words joined by "_" naming that event, taken from words in the transcript.
- "title": ONE punchy ALL-CAPS Malay/Manglish hook sentence with spaces (no underscores), max 60 characters, about that event. No hashtags, never empty.
  Frame it with the pillar that fits the transcript (never force one that doesn't):
  * Stealing & rare unboxing: "AKU CURI ...", "AKU DAPAT LUCKY BLOCK SECRET/DIVINE/GODLY ...", "AKU BELI ... PALING MAHAL!"
  * 1v1 rivalry & challenge: "AKU VS ...", "SIAPA AKAN ...?"
  * Panic survival & chase: "LARI! JANGAN KENA ...", "SERAM! ... KEJAR AKU ..."
  * Otherwise a first-person "AKU ..." hook about the real moment (money, upgrade, fail, win).
- "desc": exactly 2 complete Malay sentences in first person ("Aku ...", "korang ..."): sentence 1 = what happened in this clip, sentence 2 = Zaimi's reaction or a question to korang.
Reply with ONE JSON object only: {"slug": "...", "title": "...", "desc": "..."}"""
# one worked example (deliberately unrelated to any real clip) so the model copies the format, not the content
SHOT = ("Video: Obby Tower\nGame/Map: Tower of Hell\nOn-screen text (OCR): Stage 12\n"
        "What Zaimi says in this clip (Whisper):\n\"\"\"Okay geng stage dua belas. Lompat sini... eh eh EH! Jatuh! Weh aku dah dekat gila dengan top!\"\"\"",
        '{"slug": "JATUH_STAGE_12", "title": "AKU JATUH DEKAT STAGE 12, DAH NAK SAMPAI TOP!", '
        '"desc": "Aku dah nak sampai top Tower of Hell tapi terlepas lompat kat stage 12. Korang rasa aku patut try lagi tak?"}')


# post-filter: Indonesian → Malaysian Malay + known broken words (whole words, case-insensitive)
INDO = {"bisa": "boleh", "banget": "gila", "nggak": "tak", "ngga": "tak", "enggak": "tak", "gak": "tak", "kalo": "kalau", "gue": "aku",
        "gua": "aku", "kamu": "korang", "aja": "je", "udah": "dah", "mau": "nak", "pengen": "nak", "ternyata": "rupanya", "gimana": "macam mana",
        "keren": "padu", "seru": "best", "bikin": "buat", "uang": "duit", "mobil": "kereta", "temen": "kawan", "beneran": "betul-betul", "sih": "", "dong": "lah",
        # broken words seen from the small model
        "upgrafan": "upgrade", "upgrad": "upgrade", "dropik": "drop", "sikan": "", "yakni": "yakin", "asinkan": "simpan", "lavi": "speed"}
_INDO_RE = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, INDO), key=len, reverse=True)) + r")(?![\w-])", re.I)


def malaysian(text):
    """Swap Indonesian vocabulary for Malaysian Malay, keeping ALL-CAPS / Capitalised style."""
    def sub(m):
        w, r = m.group(0), INDO[m.group(0).lower()]
        return r.upper() if w.isupper() and len(w) > 1 else r.capitalize() if w[0].isupper() else r
    return re.sub(r"\s{2,}", " ", _INDO_RE.sub(sub, text or "")).strip()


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
    slug = _words(malaysian(" ".join(slug)), 3)
    title = malaysian(re.sub(r"\s*\(ROBLOX MALAYSIA\).*$|#\w+", "", str(d.get("title") or "").upper().replace("_", " "), flags=re.I)).strip(" -—")
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", malaysian(str(d.get("desc") or ""))) if s.strip()]
    if len(slug) < 2 or len(title.split()) < 3 or not sents:  # never a bare "(Roblox Malaysia)" placeholder
        return None
    return {"slug": "ZAIMI_" + "_".join(slug), "title": title[:80] + SUFFIX, "desc": " ".join(sents[:2]), "llm": True, "full_desc": True,
            "complete": len(sents) >= 2}


def _worker(inp, outp):
    """Child process: load once → generate every clip → write JSON → exit (RAM freed)."""
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler
    clips = json.loads(Path(inp).read_text("utf-8"))
    import mlx.core as mx
    for name in MODELS:
        try:
            model, tok = load(name)
            break
        except Exception as e:  # 7B missing / not enough RAM → emergency 3B
            print("WARN {} failed: {}".format(name, e), file=sys.stderr, flush=True)
    else:
        raise SystemExit("no local model could be loaded")
    print("MODEL " + name.split("/")[-1], file=sys.stderr, flush=True)
    sampler = make_sampler(temp=0.2)
    out = []
    for i, c in enumerate(clips):
        msgs = [{"role": "system", "content": PERSONA}, {"role": "user", "content": SHOT[0]}, {"role": "assistant", "content": SHOT[1]},
                {"role": "user", "content": _user(c)}]
        prompt = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False)
        res = None
        for _ in range(3):  # retry until valid JSON with a full 2-sentence description
            r = clean(generate(model, tok, prompt=prompt, max_tokens=240, sampler=sampler, verbose=False))
            res = r or res
            if r and r["complete"]:
                break
        out.append(res)
        print("LLM {}/{}".format(i + 1, len(clips)), file=sys.stderr, flush=True)
    del model, tok  # unload right after the batch
    gc.collect()
    mx.clear_cache()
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
        tail, model = [], "Qwen2.5"
        try:
            for line in p.stderr:
                line = line.strip()
                if line.startswith("MODEL "):
                    model = line[6:]
                    log("  Loaded {} (MLX, offline)".format(model))
                elif line.startswith("WARN "):
                    log("  " + line[5:300] + " → falling back to 3B")
                elif line.startswith("LLM "):
                    log("{} titler (MLX, offline): {} clips".format(model.split("-Instruct")[0], line[4:]), "llm")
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

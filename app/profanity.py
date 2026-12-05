"""🤬 Bahasa kasar finder (offline): Whisper transcript of the dialogue → every word from Zaimi's list (/data/profanity.json,
editable in Edit Options → ✏️ Words) with its time, so the Template builder can list, bleep, mute or cut it.

Matching: case/punctuation ignored; multi-word phrases span tokens; words of 4+ letters also match with a suffix
("bodohlah", "sialan"). Whisper can mishear a word, so the list mode is the safe first check.
"""
from . import highlights, media
from .store import load, save

FILE = "profanity.json"
DEFAULT = ["bodoh", "babi", "sial", "celaka", "bangang", "bongok", "bangsat", "bangsai", "jahanam", "haram jadah",
           "kepala bapak", "kimak", "pukimak", "puki", "pantat", "lancau", "butoh", "cibai", "keparat", "setan betul",
           "fuck", "shit", "bitch"]


def words():
    return load(FILE, {}).get("words") or DEFAULT


def set_words(lst):
    clean = sorted({" ".join(media._norm(t) for t in str(w).split() if media._norm(t)) for w in lst} - {""})
    save(FILE, {"words": clean})
    return clean


def _hit(tok, w):
    return tok == w or (len(w) >= 4 and tok.startswith(w))


def find(src, log=lambda *a, **k: None, model="large-v3-turbo"):
    """→ [(start, end, word said)] in source seconds."""
    phrases = sorted(([t for t in p.split()] for p in words()), key=len, reverse=True)
    log("🤬 Listening for bahasa kasar ({} words on your list)…".format(len(phrases)))
    audio = highlights.load_audio(src, media.which("ffmpeg"))
    ws, _, _ = media.transcribe_cached(src, audio, model, media.ZAIMI_PROMPT, None, log)
    del audio
    ws = media.fix_slang(ws)
    toks = [media._norm(w.word) for w in ws]
    out, i = [], 0
    while i < len(ws):
        p = next((p for p in phrases if len(p) <= len(ws) - i
                  and all(_hit(toks[i + k], p[k]) if k == len(p) - 1 else toks[i + k] == p[k] for k in range(len(p)))), None)
        if p:
            out.append((ws[i].start, ws[i + len(p) - 1].end, " ".join(w.word.strip() for w in ws[i:i + len(p)])))
            i += len(p)
        else:
            i += 1
    media.free_ram()
    return out

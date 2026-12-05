"""🎬 Cold open + 💬 pop-up text for the Long-Form draft (offline).

- teaser(): the loudest ~6 s of Zaimi's voice inside the kept video (his biggest reaction), used as a cold open before the
  template intro, followed by a short TV-static glitch from his bahan edit/Video folder.
- popups(): words he shouts ("alamak", "lari", "weh"…) from the Whisper transcript (cached) → big text on screen,
  at most one every 8 s and only where he is loud.
"""
import re
from pathlib import Path

import numpy as np

from . import highlights, media, tracks

GLITCH_DIR = Path.home() / "Content Stuff" / "bahan edit" / "Video"
GLITCH_LEN = 0.8
POP = {  # transcript word (start) → on-screen text
    r"^alamak": "ALAMAK!", r"^lari": "LARI!!", r"^weh$|^weyh": "WEH!", r"^woi|^oi$": "WOI!", r"^tolong": "TOLONG!!",
    r"^mati$": "MATI!!", r"^kalah": "KALAH...", r"^menang": "MENANG!!", r"^dapat": "DAPAT!!", r"^aduh": "ADUH!",
    r"^cepat": "CEPAT!!", r"^jangan": "JANGAN!!", r"^gila": "GILA!!", r"^seram": "SERAM!!", r"^hantu": "HANTU!!",
    r"^yes$|^yess": "YESSS!", r"^takut": "TAKUT!!", r"^kejar": "KEJAR!!",
}


OUTRO_SKIP = 90.0  # the last 90 s of talk = his outro/goodbye, never a teaser


def teaser(env, segs, length=6.0, skip=20.0, tail=OUTRO_SKIP):
    """→ (start, end) source seconds of the loudest `length` s of voice inside one kept segment (not the first `skip` s,
    not the last `tail` s — "bye-bye" is loud but it's no hook)."""
    hop = tracks.HOP
    lin = 10 ** (env / 20)
    n = int(length / hop)
    best, at = -1.0, None
    until = segs[-1][1] - tail if segs and segs[-1][1] - tail > skip + length else float("inf")
    for s, e in segs:
        if e - s < length or e < skip:
            continue
        e = min(e, until)
        a, b = int(max(s, skip) / hop), int(e / hop) - n
        if b <= a:
            continue
        c = np.convolve(lin[a:b + n], np.ones(n), mode="valid")
        i = int(np.argmax(c))
        if c[i] > best:
            best, at = float(c[i]), (a + i) * hop
    return (at, at + length) if at is not None else None


def glitch():
    """His TV-static clip (first file in bahan edit/Video with 'glitch' or 'static' in its name), or None."""
    if not GLITCH_DIR.is_dir():
        return None
    return next((f for f in sorted(GLITCH_DIR.iterdir()) if f.suffix.lower() in (".mp4", ".mov") and re.search(r"glitch|static", f.name, re.I)), None)


def popups(src, env, segs, spacing=8.0, log=lambda *a, **k: None):
    """→ [(source second, text)] for shouted keywords inside the kept segments."""
    audio = highlights.load_audio(src, media.which("ffmpeg"))
    words, _, _ = media.transcribe_cached(src, audio, "large-v3-turbo", media.ZAIMI_PROMPT, None, log)
    del audio
    words = media.fix_slang(words)
    live = env[env > -110]
    loud = float(np.percentile(live, 75)) if live.size else -30.0
    out = []
    for w in words:
        tok = media._norm(w.word)
        text = next((v for p, v in POP.items() if re.match(p, tok)), None)
        if not text or not any(s <= w.start < e for s, e in segs):
            continue
        i0, i1 = int(w.start / tracks.HOP), int(w.end / tracks.HOP) + 1
        if i1 <= i0 or env[i0:i1].max() < loud:  # only when he actually shouts it
            continue
        if out and w.start - out[-1][0] < spacing:
            continue
        out.append((w.start, text))
    media.free_ram()
    return out

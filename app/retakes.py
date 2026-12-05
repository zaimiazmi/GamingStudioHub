"""🔁 Retake finder (offline): phrases Zaimi says twice within a few seconds (Whisper transcript, cached).

Two kinds, told apart by a real PAUSE in his mic waveform between the two (Whisper's word times stretch over pauses):
- retake (stumble / restart): "So sekarang ni… (pause) So sekarang ni, kita…" → the first attempt can be cut;
- emphasis: "Nenek masih kejar, nenek masih kejar!" said straight through → keep.
Every hit can be marked as a Remark for Zaimi to check; only pause-backed retakes are cut, and never more than MAX_CUT s.
"""
import numpy as np

from . import highlights, media, tracks

WINDOW = 12.0   # second time must start within this many seconds
PAUSE = 0.4     # silent stretch (mic flat) between the two that marks a retake
MAX_CUT = 6.0   # never cut more than this for one retake (longer = a topic said again, not a stumble)
FILLER = {"eh", "ah", "em", "erm", "um", "uh", "haa", "ha", "oh", "ok", "okay"}


def _quiet(env, thr, a, b):
    """Longest flat stretch (s) in the mic waveform between source seconds a and b."""
    q = np.concatenate([[False], env[int(a / tracks.HOP):int(b / tracks.HOP)] < thr, [False]])
    e = np.flatnonzero(q[1:] != q[:-1])
    return float(((e[1::2] - e[::2]) * tracks.HOP).max()) if len(e) else 0.0


def find(src, env, log=lambda *a, **k: None):
    """→ [{"start", "end", "again", "text", "retake"}] — start/end = the first attempt up to where the second begins."""
    audio = highlights.load_audio(src, media.which("ffmpeg"))
    ws, _, _ = media.transcribe_cached(src, audio, "large-v3-turbo", media.ZAIMI_PROMPT, None, log)
    del audio
    ws = media.fix_slang(ws)
    W = [(media._norm(w.word), w.start, w.end, w.word.strip()) for w in ws]
    W = [w for w in W if w[0]]
    toks = [w[0] for w in W]
    thr = tracks.flat_threshold(env)
    out, i = [], 0
    while i < len(W):
        hit = None
        for n in (6, 5, 4, 3):  # longest repeated phrase first
            a = tuple(toks[i:i + n])
            if len(a) < n or len(set(a) - FILLER) < 2:
                continue
            for j in range(i + n, len(W) - n + 1):
                if W[j][1] - W[i + n - 1][2] > WINDOW:
                    break
                if tuple(toks[j:j + n]) == a:
                    hit = (n, j)
                    break
            if hit:
                break
        if not hit:
            i += 1
            continue
        n, j = hit
        pause = _quiet(env, thr, W[i][1], W[j][1])
        out.append({"start": W[i][1], "end": W[j][1], "again": W[j][1], "text": " ".join(w[3] for w in W[i:i + n]),
                    "pause": pause, "retake": pause >= PAUSE and W[j][1] - W[i][1] <= MAX_CUT})
        i = j  # the second attempt may itself be repeated again
    media.free_ram()
    return out


# ── Intro countdown + outro stumbles ───────────────────────────────────────────────────────────────────────────────
COUNT = {"start", "3", "2", "1", "tiga", "dua", "satu", "three", "two", "one"}
OUTRO_ZONE = 90.0   # the sign-off is looked for in the last seconds of talk
OUTRO_SPAN = 15.0   # an outro line said again within this many seconds = a stumble
SIGNOFF = [("so", "macam"), ("jadi", "macam"), ("macam", "tu", "lah", "guys"), ("macam", "itulah"), ("macam", "tulah"),
           ("itu", "sahaja"), ("sampai", "jumpa"), ("jumpa", "lagi"), ("terima", "kasih"), ("jangan", "lupa"),
           ("selamat",), ("bye",)]
BYE = {"selamat", "terima", "jumpa", "bye", "jangan", "sampai"}  # a 2-word repeat only counts if it's a goodbye line


def _words(src, log):
    audio = highlights.load_audio(src, media.which("ffmpeg"))
    ws, _, _ = media.transcribe_cached(src, audio, "large-v3-turbo", media.ZAIMI_PROMPT, None, log)
    del audio
    return [(media._norm(w.word), w.start, w.end, w.word.strip()) for w in media.fix_slang(ws) if media._norm(w.word)]


def countdown_end(W, head=60.0):
    """Zaimi opens with "3, 2, 1, start" (audio/video sync) — the video really starts after it. → source second to cut up
    to, or None. The countdown must be the very FIRST words (within `head` s), so a later "kita start dengan tutorial"
    is safe. A short stray line right after it ("guys, jom") followed by a ≥ 3 s pause goes too."""
    k = -1
    while k + 1 < len(W) and W[k + 1][1] < head and (W[k + 1][0] in COUNT or (k >= 0 and W[k + 1][0] in FILLER)):
        k += 1
    while k >= 0 and W[k][0] not in COUNT:  # don't end on a filler
        k -= 1
    if k < 0:
        return None
    t = W[k][2] + 0.15
    i = k + 1
    for _ in range(2):  # skip short stray lines ("guys, jom") that sit alone between pauses before the real intro
        if i >= len(W) or W[i][1] - t > 25:
            break
        j = i
        while j + 1 < len(W) and W[j + 1][1] - W[j][2] < 2.5:
            j += 1
        if W[j][2] - W[i][1] < 2.5 and j + 1 < len(W) and W[j + 1][1] - W[j][2] >= 2.5:
            t, i = W[j + 1][1] - 0.2, j + 1
        else:
            break
    return t


SMALL = FILLER | {"guys", "lah", "ni", "tu", "je", "so", "kita", "aku", "nak", "dah", "pun", "kan", "eh"}


def _repeats(W, i, stop, sizes, span, content=1):
    """Phrases (n words, longest first) said again within `span` s, from word i up to word `stop` → first tries."""
    toks = [w[0] for w in W]
    out = []
    while i < stop:
        hit = None
        for n in sizes:
            a = tuple(toks[i:i + n])
            if len(a) < n or len(set(a) - SMALL) < content or (n == 2 and a[0] not in BYE):
                continue
            j = next((j for j in range(i + n, len(W) - n + 1) if tuple(toks[j:j + n]) == a), None)
            if j is not None and W[j][1] - W[i][1] <= span:
                hit = (n, j)
                break
        if hit:
            n, j = hit
            out.append({"start": W[i][1], "again": W[j][1], "text": " ".join(w[3] for w in W[i:i + n])})
            i = j
        else:
            i += 1
    return out


INTRO_ZONE = 30.0   # intro lines said again in the first seconds after the countdown = restarts


def intro_stumbles(W, start):
    """"Jom teman aku berenang… (restart) Jom teman aku berenang…" in the first INTRO_ZONE s → first tries (≥ 3 words)."""
    i = next((k for k in range(len(W)) if W[k][1] >= (start or 0)), len(W))
    stop = next((k for k in range(i, len(W)) if W[k][1] > (start or 0) + INTRO_ZONE), len(W))
    return _repeats(W, i, stop, (6, 5, 4, 3), WINDOW, content=2)


def outro_stumbles(W):
    """Outro lines said again within OUTRO_SPAN s after his sign-off begins ("selamat menikmati, selamat
    menikmati") → [{start, again, text}]: the first try is cut, the last one kept."""
    if not W:
        return []
    z = W[-1][2] - OUTRO_ZONE
    toks = [w[0] for w in W]
    # the outro starts at his first sign-off line ("so macam tu lah guys", "sampai jumpa"…), not at a fixed time
    first = next((k for k in range(len(W)) if W[k][1] >= z and any(tuple(toks[k:k + len(p)]) == p for p in SIGNOFF)), None)
    if first is None:
        return []
    return _repeats(W, max(0, first - 2), len(W), (5, 4, 3, 2), OUTRO_SPAN)


def intro_outro(src, log=lambda *a, **k: None):
    """→ (countdown cut-to second or None, [intro + outro stumbles])"""
    W = _words(src, log)
    media.free_ram()
    cd = countdown_end(W)
    return cd, intro_stumbles(W, cd) + outro_stumbles(W)

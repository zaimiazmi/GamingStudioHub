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

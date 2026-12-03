"""Smart Highlight Detector: audio-energy peaks + Malay gaming keywords -> top viral windows."""
import subprocess

import numpy as np

SR = 16000
HOP = 0.5          # seconds per energy bin
LEAD_IN = 3.0      # clip starts this long before the hook
MIN_LEN, MAX_LEN = 25.0, 58.0
KEYWORDS = {
    "lari": 3, "alamak": 4, "tolong": 3, "seram": 3, "gila": 3, "menyesal": 3, "apa ni": 3,
    "habis": 3, "mati": 3, "hantu": 3, "jangan": 2, "tak nak": 2, "weh": 2, "celaka": 3,
    "sial": 3, "mak": 2, "ya allah": 3, "tipu": 2, "betul ke": 2, "kenapa": 1, "dia datang": 3,
    "lari lari": 4, "bunuh": 2, "tengok tu": 2, "cepat": 1, "aduh": 2, "scary": 2, "oh my god": 2,
}


def load_audio(src, ffmpeg):
    """Decode the whole track to mono 16k float32 (also bypasses faster-whisper's PyAV decoder)."""
    r = subprocess.run([ffmpeg, "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="ignore")[-400:])
    return np.frombuffer(r.stdout, dtype=np.float32)


def energy_db(audio):
    n = int(SR * HOP)
    bins = len(audio) // n
    if bins == 0:
        return np.zeros(1)
    x = audio[:bins * n].reshape(bins, n)
    return 20 * np.log10(np.sqrt((x ** 2).mean(axis=1)) + 1e-6)


def event_scores(db, words):
    """Per-bin score: loudness spike above the video's own baseline + keyword hits. Returns (scores, notes)."""
    base, spread = np.median(db), max(np.std(db), 1.0)
    z = np.clip((db - base) / spread, 0, 4)
    sc = np.where(z > 1.0, z, 0.0)  # only real spikes count
    notes = {}
    for i in np.nonzero(sc)[0]:
        notes[int(i)] = "peak reaction ({:+.0f} dB over baseline)".format(db[i] - base)
    text = [(w.word.strip().lower().strip(".,!?"), w.start) for w in words]
    for i in range(len(text)):
        for span in (1, 2):
            phrase = " ".join(t for t, _ in text[i:i + span])
            if phrase in KEYWORDS and len(text[i:i + span]) == span:
                b = min(int(text[i][1] / HOP), len(sc) - 1)
                loud = b in notes
                sc[b] += KEYWORDS[phrase] * 1.5
                notes[b] = ("peak reaction + keyword: '{}'" if loud else "keyword: '{}'").format(phrase)
    return sc, notes


def pick_moments(db, words, duration, count, length):
    """Rank non-overlapping windows; each starts LEAD_IN s before its hook. Returns [(start, dur, score, reason)]."""
    length = max(MIN_LEN, min(float(length or MAX_LEN), MAX_LEN))
    length = min(length, duration)
    sc, notes = event_scores(db, words)
    cands = []
    for b in np.nonzero(sc)[0]:
        hook = b * HOP
        start = max(0.0, min(hook - LEAD_IN, duration - length))
        lo, hi = int(start / HOP), int((start + length) / HOP)
        seg = sc[lo:hi]
        if seg.size == 0:
            continue
        top = lo + int(seg.argmax())
        score = float(seg.sum() + 2 * seg.max())
        reason = "{} at {}".format(notes.get(top, "peak"), "{:02d}:{:02d}".format(*divmod(int(top * HOP), 60)))
        cands.append((score, start, reason))
    cands.sort(reverse=True)
    chosen = []
    for score, start, reason in cands:
        if all(start >= s + length or start + length <= s for _, s, _, _ in chosen):
            chosen.append((score, start, length, reason))
        if count and len(chosen) >= count:
            break
    return [(s, d, sc_, r) for sc_, s, d, r in sorted(chosen, reverse=True)]

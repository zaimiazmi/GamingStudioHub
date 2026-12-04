"""Smart Highlight Detector: audio-energy peaks + Malay gaming keywords -> top viral windows."""
import re
import subprocess

import numpy as np

SR = 16000
HOP = 0.5          # seconds per energy bin
LEAD_IN = 3.0      # clip starts this long before the hook
MIN_LEN, MAX_LEN = 25.0, 58.0
VIBES = {  # tag, keyword weights
    "panic": ("PANIC", {"lari": 3, "alamak": 4, "tolong": 3, "seram": 3, "mati": 3, "hantu": 3, "dia datang": 3, "lari lari": 4,
                        "jangan": 2, "tak nak": 2, "celaka": 3, "sial": 3, "ya allah": 3, "bunuh": 2, "aduh": 2, "scary": 2}),
    "funny": ("FUNNY FAIL", {"menyesal": 4, "kelakar": 3, "jatuh": 3, "habis": 3, "apa benda": 4, "apa ni": 3, "gila": 3,
                             "tipu": 2, "betul ke": 2, "weh": 2, "mak": 2, "oh my god": 2}),
    "epic": ("EPIC CLUTCH", {"menang": 4, "dapat": 3, "rare": 4, "akhirnya": 4, "berjaya": 4, "selamat": 3, "gila": 2,
                             "legend": 3, "lucky": 3}),
    "story": ("STORY HOOK", {"kenapa": 3, "macam mana": 3, "rupanya": 4, "rahsia": 4, "betul ke": 2, "tengok tu": 2, "cepat": 1}),
}
KEYWORDS = {k: w for _, kw in VIBES.values() for k, w in kw.items()}  # union (used by shortmeta)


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


def scene_times(src, ffmpeg, thresh=0.25):
    """Scene-change timestamps (visual action). Keyframes only + 160px downscale keeps it fast."""
    r = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-skip_frame", "nokey", "-i", str(src), "-an", "-vf",
                        "scale=160:-2,select='gt(scene\\,{})',showinfo".format(thresh), "-f", "null", "-"],
                       capture_output=True, text=True)
    return [float(x) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def _spikes(db):
    base, spread = np.median(db), max(np.std(db), 1.0)
    z = np.clip((db - base) / spread, 0, 4)
    return np.where(z > 1.0, z, 0.0), base, spread


def _keywords(words, n, weights, sc, notes):
    text = [(w.word.strip().lower().strip(".,!?"), w.start) for w in words]
    for i in range(len(text)):
        for span in (1, 2):
            phrase = " ".join(t for t, _ in text[i:i + span])
            if phrase in weights and len(text[i:i + span]) == span:
                b = min(int(text[i][1] / HOP), n - 1)
                sc[b] += weights[phrase] * 1.5
                notes[b] = "{} + keyword: '{}'".format(notes[b].split(" +")[0], phrase) if b in notes else "keyword: '{}'".format(phrase)


INTRO_SKIP = 8.0  # seconds of opening animated intro card to ignore (Shorts jump straight into mid-action)


def _repetition(words, n, sc, notes):
    """Repetitive-tension bonus: the same word >=3x in a row within ~1.2s gaps ('lari lari lari', 'sabar sabar sabar')."""
    toks = [(w.word.strip().lower().strip(".,!?\"'"), w.start) for w in words]
    i = 0
    while i < len(toks):
        j = i + 1
        while j < len(toks) and toks[j][0] == toks[i][0] and len(toks[i][0]) >= 3 and toks[j][1] - toks[j - 1][1] <= 1.2:
            j += 1
        if j - i >= 3:
            b = min(int(toks[i][1] / HOP), n - 1)
            sc[b] += 5.0 + (j - i - 3)
            notes[b] = "repetitive tension: '{}' x{}".format(toks[i][0], j - i)
        i = max(j, i + 1)


def vibe_scores(vibe, db, words, scenes):
    """Per-bin score for one vibe. Returns (scores, notes)."""
    n = len(db)
    _, kw = VIBES[vibe]
    spikes, base, spread = _spikes(db)
    sc, notes = np.zeros(n), {}
    if vibe == "panic":
        sc += spikes
        for i in np.nonzero(spikes)[0]:
            notes[int(i)] = "sudden volume spike ({:+.0f} dB)".format(db[i] - base)
    elif vibe == "funny":  # loud burst followed by sudden silence/cutoff
        for i in np.nonzero(spikes)[0]:
            after = db[i + 2:i + 5]
            drop = db[i] - (after.mean() if after.size else db[i])
            if drop > spread:
                sc[i] += spikes[i] * 1.5 + drop / spread
                notes[int(i)] = "laugh burst then sudden silence"
    elif vibe == "epic":  # screen action density
        for t in scenes or []:
            lo, hi = max(int((t - 2) / HOP), 0), min(int((t + 2) / HOP) + 1, n)
            sc[lo:hi] += 0.5
        for i in np.nonzero(sc)[0]:
            notes[int(i)] = "high screen action (scene changes)"
        sc += spikes * 0.5
    elif vibe == "story":  # dialogue density: words per second over a ~8s window
        wb = np.zeros(n)
        for w in words:
            wb[min(int(w.start / HOP), n - 1)] += 1
        dens = np.convolve(wb, np.ones(16) / 8.0, mode="same")  # words/sec
        sc += np.clip(dens - 1.5, 0, None)
        for i in np.nonzero(sc)[0]:
            notes[int(i)] = "dense fast dialogue ({:.1f} words/s)".format(dens[i])
    _keywords(words, n, kw, sc, notes)
    _repetition(words, n, sc, notes)
    sc[:int(INTRO_SKIP / HOP)] = 0  # skip the animated logo/bull intro card: never pick moments from it
    return sc, notes


QUALITY_MIN, REL_MIN, AUTO_MAX, AUTO_GAP = 4.0, 0.40, 60, 3.0  # Natural Yield: min peak score, min share of best, safety cap, min gap between clips


def _candidates(vibe, sc, notes, duration, length, min_peak=0.0, loud=None):
    out = []
    for b in np.nonzero(sc)[0]:
        start = max(0.0, min(b * HOP - LEAD_IN, duration - length))
        lo, hi = int(start / HOP), int((start + length) / HOP)
        seg = sc[lo:hi]
        if seg.size == 0 or seg.max() < min_peak:
            continue
        if loud is not None:  # Natural Yield: needs a real excitement signal (loud spike >=3 sigma, keyword or repetition), not just noise
            sig = loud[lo:hi].max() >= 3.0 if loud[lo:hi].size else False
            sig = sig or any(("keyword" in notes.get(k, "") or "repetitive" in notes.get(k, "")) for k in range(lo, hi))
            if not sig:
                continue
        top = lo + int(seg.argmax())
        reason = "[{}] {} at {:02d}:{:02d}".format(VIBES[vibe][0], notes.get(top, "peak"), *divmod(int(top * HOP), 60))
        out.append((float(seg.sum() + 2 * seg.max()), start, reason))
    out.sort(reverse=True)
    return out


BREATH, TAIL, MAX_CLIP, HARD_MAX, MIN_SNAP = 0.3, 0.4, 58.6, 59.0, 25.0
PAUSE, SETUP_GAP = 0.9, 6.0   # a gap >= PAUSE between sentences = the beat has resolved; setup sentence must be within SETUP_GAP


def arc(hook, segs, words, duration):
    """Story-driven window: start at the sentence beginning before the hook (setup, -0.3s), then grow sentence by
    sentence until the joke/action resolves at a natural pause. 25s min, 59.0s hard max, never ends mid-sentence.
    Returns (start, duration) or None when there is no speech around the hook."""
    if not segs:
        return None
    k = next((i for i, s in enumerate(segs) if s[0] <= hook < s[1]), None)
    if k is None:  # hook in a gap: take the next sentence if it is close, else the previous one
        k = next((i for i, s in enumerate(segs) if s[0] >= hook), None)
        if k is None or segs[k][0] - hook > 8.0:
            k = max((i for i, s in enumerate(segs) if s[1] <= hook), default=None)
            if k is None or hook - segs[k][1] > 8.0:
                return None
    first = k
    if first > 0 and segs[first][0] - segs[first - 1][1] <= SETUP_GAP:
        first -= 1  # include the setup sentence that leads into the hook
    st = max(0.0, segs[first][0] - BREATH)
    limit = st + MAX_CLIP
    need = max(st + MIN_SNAP, min(hook + 1.5, limit))  # must at least reach the hook's payoff
    end, j = None, first
    while j < len(segs) and segs[j][1] <= limit:
        end = segs[j][1]
        gap = segs[j + 1][0] - segs[j][1] if j + 1 < len(segs) else 99.0
        if end >= need and gap >= PAUSE:
            break  # natural pause after the punchline
        j += 1
    if end is None:  # first sentence alone exceeds the cap: end on the last word inside the limit
        w = [x.end for x in words if x.start >= segs[first][0] and x.end <= limit]
        end = max(w) if w else None
    if end is None:
        return None
    end = min(end + TAIL, st + HARD_MAX, duration)
    if end - st < MIN_SNAP:  # too short: pad with trailing action, still capped
        end = min(st + MIN_SNAP, duration)
        if end - st < MIN_SNAP:  # near the end of the video: start earlier instead
            st = max(0.0, end - MIN_SNAP)
    return st, end - st


def cover(st, ln, reason, segs, duration):
    """The reason's evidence time ('… at 06:59') must be inside the clip: extend to the end of that sentence when it fits
    under 59s, else drop the timestamp from the reason. Returns (ln, reason)."""
    m = list(re.finditer(r" at (\d+):(\d{2})", reason or ""))
    if not m:
        return ln, reason
    t = int(m[-1].group(1)) * 60 + int(m[-1].group(2))
    if st <= t <= st + ln:
        return ln, reason
    end = next((e for s_, e, *_ in (segs or []) if s_ <= t + 0.5 < e + 0.5), t + 1.5) + TAIL
    end = min(max(end, t + 1.5), duration)
    if t > st and end - st <= HARD_MAX:
        return end - st, reason
    return ln, reason[:m[-1].start()] + reason[m[-1].end():]


def pick_moments(db, words, duration, count, length, vibe="mix", scenes=None, segs=None):
    """Top non-overlapping windows; each starts LEAD_IN s before its hook. 'mix' rotates across all vibes.
    Returns [(start, dur, score, reason)] where reason starts with the [VIBE TAG]."""
    if db is None or len(db) < 16 or duration < 5:  # no / too-short audio: nothing to score (caller falls back cleanly)
        return []
    length = min(MAX_LEN, duration)  # probe window for scoring only: the real clip length comes from the story arc
    vibes = list(VIBES) if vibe not in VIBES else [vibe]
    auto = not count  # Natural Yield: every complete quality moment, no fixed clip count
    pools = []
    for v in vibes:
        sc, notes = vibe_scores(v, db, words, scenes)
        top = sc.max() if sc.size and sc.max() > 0 else 1.0
        cand = _candidates(v, sc, notes, duration, length, QUALITY_MIN if auto else 0.0, _spikes(db)[0] if auto else None)
        if auto and cand:
            cand = [c for c in cand if c[0] >= REL_MIN * cand[0][0]]
        pools.append([(s / top if len(vibes) > 1 else s, st, r) for s, st, r in cand])
    chosen, idx, limit = [], [0] * len(pools), (AUTO_MAX if auto else count)
    gap = AUTO_GAP if auto else 0.0
    while len(chosen) < limit and any(i < len(p) for i, p in zip(idx, pools)):
        for k, pool in enumerate(pools):  # round-robin = diverse mix
            while idx[k] < len(pool):
                score, start, reason = pool[idx[k]]
                idx[k] += 1
                a = arc(start + LEAD_IN, segs, words, duration)
                st, ln = a if a else (max(0.0, min(start, duration - MIN_SNAP)), min(MIN_SNAP, duration))  # no speech: short action window
                ln, reason = cover(st, ln, reason, segs, duration)
                if all(st >= s + l + gap or st + ln + gap <= s for _, s, l, _ in chosen):
                    chosen.append((score, st, ln, reason))
                    break
            if len(chosen) >= limit:
                break
    if not chosen and vibe in VIBES:  # nothing matched this vibe -> fall back to the all-rounder mix
        return pick_moments(db, words, duration, count, length, "mix", scenes, segs) if vibe != "mix" else []
    return [(s, d, sc_, r) for sc_, s, d, r in sorted(chosen, reverse=True)]


TAG_NAMES = {"PANIC": "PANIC_SCARE", "FUNNY FAIL": "FUNNY_FAIL", "EPIC CLUTCH": "EPIC_CLUTCH", "STORY HOOK": "STORY_CHAOS"}


def moment_name(n, start, dur, reason, duration):
    """01_INTRO_HOOK_00m18s: sequence + story tag + source timestamp. First 90s = INTRO_HOOK, last 90s = CLIMAX_ENDING,
    otherwise the vibe the moment scored highest in."""
    if start < 90:
        tag = "INTRO_HOOK"
    elif start >= duration - 90:
        tag = "CLIMAX_ENDING"
    else:
        raw = reason[1:reason.index("]")] if reason.startswith("[") and "]" in reason else ""
        tag = TAG_NAMES.get(raw, "STORY_CHAOS" if raw else "MOMENT")
    return "{:02d}_{}_{:02d}m{:02d}s".format(n, tag, int(start) // 60, int(start) % 60)

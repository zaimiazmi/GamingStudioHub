"""Situational Screen Analyzer (100% offline): 2 frames per clip → EasyOCR on-screen text + simple visual cues,
fused with the spoken transcript → a specific 2–3 word situation slug (EXPENSIVE_PURCHASE, FALLING_GLASS, …)."""
import re
import subprocess

import numpy as np

_reader = None

# slug -> (on-screen words, spoken words, title phrase). Scores are summed, so the real clip decides — not a fixed vibe label.
SITUATIONS = {
    "EXPENSIVE_PURCHASE": (["purchase", "buy", "robux", "price", "bought", "$", "shop", "owned", "cost"], ["mahal", "beli", "harga", "duit", "bayar", "ribu"],
                           "AKU BELI BENDA PALING MAHAL INI!"),
    "FALLING_GLASS": (["glass", "bridge", "fell", "falling"], ["kaca", "jatuh", "pecah", "titi", "terjatuh"], "KACA PECAH, AKU TERJATUH!"),
    "TRAP_SURVIVAL": (["trap", "survive", "trapped", "lava", "spike"], ["perangkap", "terperangkap", "selamat", "survive", "keluar"], "AKU TERPERANGKAP... BOLEH SELAMAT KE?!"),
    "RARE_UNLOCK": (["unlock", "unlocked", "rare", "legendary", "mythic", "epic", "secret", "new item", "badge", "obtained"],
                    ["rare", "dapat", "akhirnya", "legend", "lucky", "unlock"], "AKHIRNYA DAPAT ITEM RARE!"),
    "CHASE_ESCAPE": (["run", "escape", "chase", "monster", "danger", "caught"], ["lari", "kejar", "tolong", "dia datang", "hantu", "seram", "alamak"],
                     "AKU DIKEJAR, TAK BOLEH LARI!"),
    "HUGE_MISTAKE": (["oops", "mistake", "wrong", "failed", "fail"], ["menyesal", "silap", "salah", "bodoh", "apa benda", "apa ni", "habis"],
                     "KESILAPAN PALING BESAR AKU!"),
    "SUDDEN_DEATH": (["you died", "died", "wasted", "game over", "eliminated", "knocked", "respawn"], ["mati", "kena", "bunuh", "habis dah"], "AKU MATI TERUS... TAK SANGKA!"),
    "VICTORY_MOMENT": (["victory", "winner", "you won", "complete", "completed", "congratulations", "survived", "win"], ["menang", "berjaya", "dah siap", "tamat"],
                       "AKU MENANG JUGA AKHIRNYA!"),
}
VIBE_PRIOR = {"PANIC": "CHASE_ESCAPE", "FUNNY FAIL": "HUGE_MISTAKE", "EPIC CLUTCH": "RARE_UNLOCK", "STORY HOOK": "STORY_TWIST"}
EXTRA_PHRASE = {"STORY_TWIST": "RUPANYA RAHSIA DIA TERBONGKAR!", "INTRO_SETUP": "BERMULA PERJALANAN GILA INI!", "CLIMAX_ENDING": "PENAMAT PALING MENDEBARKAN!",
                "MOMENT": "MOMEN PALING GILA!"}
STOP = {"roblox", "player", "players", "score", "time", "game", "the", "and", "you", "your", "with", "this", "that"}


def reader():
    global _reader
    if _reader is None:
        import easyocr
        _reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _reader


def unload():
    global _reader
    _reader = None


def _frame(ffmpeg, src, t):
    import cv2
    r = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", "{:.2f}".format(max(t, 0)), "-i", str(src), "-frames:v", "1",
                        "-vf", "scale=960:-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"], capture_output=True)
    return cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None


def read_screen(ffmpeg, src, ss, dur):
    """→ (ocr_texts, visual) from 3 frames across the story window (15/50/85%)."""
    frames = [f for f in (_frame(ffmpeg, src, ss + dur * p) for p in (0.15, 0.50, 0.85)) if f is not None]
    texts, ocr_ok = [], True
    try:
        rd = reader()
        for f in frames:
            for _, txt, conf in rd.readtext(f, detail=1, paragraph=False):
                if conf >= 0.4 and len(txt.strip()) > 1:
                    texts.append(txt.strip())
    except Exception:
        ocr_ok = False
    vis = {"motion": 0.0, "dark": 0.0, "red": 0.0}
    if frames:
        g = [f.mean(axis=2) for f in frames]
        vis["motion"] = max((float(np.abs(a - b).mean()) / 255 for a, b in zip(g, g[1:])), default=0.0)  # peak change between samples
        vis["dark"] = float(1 - g[0].mean() / 255)
        b, gr, r = frames[0][..., 0].astype(float), frames[0][..., 1].astype(float), frames[0][..., 2].astype(float)
        vis["red"] = float(((r > 150) & (r > gr * 1.6) & (r > b * 1.6)).mean())
    return texts, vis, ocr_ok


def analyze(ffmpeg, src, ss, dur, speech, reason, total):
    """Fuse screen text + visuals + speech + vibe prior → {slug, phrase, ocr, evidence}."""
    texts, vis, ocr_ok = read_screen(ffmpeg, src, ss, dur)
    r = classify(texts, vis, speech, reason, ss, total)
    r.update(ocr_ok=ocr_ok, _raw=(texts, vis, speech, reason, ss, total))
    return r


def _has(word, text, malay=False):
    """Whole-word match ('kena' ≠ 'kenapa'); Malay speech may carry a particle (kenalah, matilah)."""
    return re.search(r"(?<![a-z])" + re.escape(word) + (r"(?:lah|kah|nya)?" if malay else "") + r"(?![a-z])", text) is not None


def hud_words(sits, share=0.5):
    """On-screen words seen in at least half the clips of a batch (Shop, Items, Kill All…) = the game's HUD, not an event."""
    seen = [{w for t in s["_raw"][0] for w in re.findall(r"[a-z]+", t.lower())} for s in sits if s and s.get("_raw")]
    if len(seen) < 4:
        return set()
    from collections import Counter
    cnt = Counter(w for ws in seen for w in ws)
    return {w for w, n in cnt.items() if n >= share * len(seen)}


def drop_hud(sits):
    """Re-score every clip with the batch's HUD words ignored → [sit] (same order). Returns (sits, hud)."""
    hud = hud_words(sits)
    if not hud:
        return sits, hud
    out = []
    for s in sits:
        if s and s.get("_raw"):
            r = classify(*s["_raw"], hud=hud)
            r.update(ocr_ok=s["ocr_ok"], _raw=s["_raw"])
            s = r
        out.append(s)
    return out, hud


def classify(texts, vis, speech, reason, ss, total, hud=frozenset()):
    """Score each situation from screen text (HUD words ignored), speech and visuals."""
    ocr = " ".join(w for t in texts for w in re.findall(r"[a-z$]+|\S", t.lower()) if w not in hud)
    sp = (speech or "").lower()
    vibe = re.match(r"\[([A-Z ]+)\]", reason or "")
    vibe = vibe.group(1) if vibe else ""
    score, why = {}, {}
    for slug, (on, say, _) in SITUATIONS.items():
        o = [w for w in on if (w in ocr if w == "$" else _has(w, ocr))]
        s = [w for w in say if _has(w, sp, True)]
        if re.search(r"[\$R]\s?\d[\d,.]*\s?[kKmM]?\b", " ".join(texts)) and slug == "EXPENSIVE_PURCHASE":
            o.append("price")
        sc = 3 * len(o) + 2 * len(s)
        if sc:
            score[slug], why[slug] = sc, o + s
    if VIBE_PRIOR.get(vibe) in SITUATIONS:
        p = VIBE_PRIOR[vibe]
        score[p] = score.get(p, 0) + 1
    if vis["red"] > 0.02:
        score["SUDDEN_DEATH"] = score.get("SUDDEN_DEATH", 0) + 1.5
    if vis["motion"] > 0.12 and vibe == "PANIC":
        score["CHASE_ESCAPE"] = score.get("CHASE_ESCAPE", 0) + 1
    best = max(score, key=score.get) if score else None
    strong = bool(best) and score[best] >= 3
    if ss < 90 and not strong:
        slug = "INTRO_SETUP"
    elif ss >= total - 90 and not strong:
        slug = "CLIMAX_ENDING"
    elif best:
        slug = best
    else:  # nothing matched: build a slug from the most salient on-screen word
        words = [w for t in texts for w in re.findall(r"[A-Za-z]{4,}", t) if w.lower() not in STOP and w.lower() not in hud]
        slug = (words[0].upper() + "_MOMENT") if words else "MOMENT"
    phrase = SITUATIONS[slug][2] if slug in SITUATIONS else EXTRA_PHRASE.get(slug, "{} — MOMEN GILA!".format(slug.replace("_", " ")))
    return {"slug": slug, "phrase": phrase, "ocr": texts[:8], "evidence": why.get(slug, [])}

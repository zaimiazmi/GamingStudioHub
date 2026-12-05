"""🔊 Auto SFX (offline): a sound effect on Zaimi's big reactions in the Long-Form draft.

Library = his own SFX folder (READ-ONLY, default ~/Content Stuff/bahan edit/SFX, set in /data/sfx_library.json). Files are
sorted into moods by their names; offensive names are never picked; only short ones (≤ 5 s) are used.
Moments = his loudest voice peaks (tracks.voice_peaks, like the punch-in zoom). The mood of each moment comes from what he
says around it (Whisper transcript, cached): "alamak / lari / weh" → kejut, "haha" → lawak, "mati / kalah" → gagal,
"dapat / menang" → menang; a scream with no clear word → kejut. The chosen files are copied into the draft (CapCut is
sandboxed), never moved or edited.
"""
import hashlib
import json
import re
from pathlib import Path

from . import highlights, media, tracks
from .store import load, save

FILE = "sfx_library.json"
DEFAULT_FOLDER = str(Path.home() / "Content Stuff" / "bahan edit" / "SFX")
EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg"}
MAX_LEN = 5.0
BLOCK = re.compile(r"nigg|retard|\bgay\b|horny|fag", re.I)  # never auto-picked
MOODS = {
    "kejut": r"boom|alert|heartbeat|scream|wilhelm|jumpscare|horror|suspense|thunder|dun dun|vine|flashbang|metal gear|spotted|bass boost|hadouken",
    "lawak": r"laugh|bruh|fart|huh|wtf|funny|clown|sitcom|honk|cartoon|bonk|boing|bamboo|peanut|ayo|what|munch|eat|slurp|punch|splat",
    "gagal": r"wasted|death|oof|dying|fail|sad|violin|wah wah|game over|damage|here we go again|busted|bruh moment|sad trombone",
    "menang": r"ding|coin|yessir|\byes\b|win|level up|success|victory|chest|mlg|airhorn|wow|winning|thank you|mario here we go",
}
WORDS = {  # what he says (±2.5 s around the peak) → mood; checked in this order
    "gagal": r"^(mati|kalah|habis|gagal|aduh|menyesal|rugi|potong|kantoi|tertangkap|dead|died|rip)",
    "menang": r"^(dapat|menang|yes|yeay|yey|berjaya|lepas|selamat|nice|padu|best|power|mantap|steady|win|ez)",
    "lawak": r"^(ha(ha)+|he(he)+|wk(wk)+|lol|kelakar|lawak|bodoh|bangang|bongok|apa benda|bruh|sengal|gila)",
    "kejut": r"^(alamak|lari|weh|woi|oi|tolong|mak|eh|apa|seram|takut|kejar|hantu|jumpscare|ya allah|astaghfirullah|run)",
}
DENSITY = {"off": None, "sikit": 90.0, "sedang": 45.0, "banyak": 25.0}  # one SFX per N seconds of video, at most


def settings():
    s = load(FILE, {})
    s.setdefault("folder", DEFAULT_FOLDER)
    s.setdefault("lengths", {})
    return s


def library(log=lambda *a, **k: None):
    """{mood: [Path]} of usable short SFX (lengths cached in /data/sfx_library.json)."""
    s = settings()
    folder = Path(s["folder"]).expanduser()
    if not folder.is_dir():
        log("  🔊 SFX folder not found: {}".format(folder))
        return {}
    lens, changed, out = s["lengths"], False, {m: [] for m in MOODS}
    for f in sorted(folder.rglob("*")):
        if f.suffix.lower() not in EXT or f.name.startswith(".") or BLOCK.search(f.stem):
            continue
        moods = [m for m, p in MOODS.items() if re.search(p, f.stem, re.I)]
        if not moods:
            continue
        key = "{}|{}".format(f.name, f.stat().st_size)
        if key not in lens:
            try:
                lens[key] = media.probe(f)["duration"]
            except Exception:
                lens[key] = 999
            changed = True
        if 0.2 <= lens[key] <= MAX_LEN:
            for m in moods:
                out[m].append(f)
    if changed:
        save(FILE, s)
    return out


def length(f):
    return settings()["lengths"].get("{}|{}".format(Path(f).name, Path(f).stat().st_size)) or media.probe(f)["duration"]


def _mood(words, t):
    near = [media._norm(w.word) for w in words if t - 2.5 <= w.start <= t + 2.5]
    for mood, p in WORDS.items():
        if any(re.match(p, w) for w in near):
            return mood
    return "kejut"


def pick(src, env, segs, density="sedang", log=lambda *a, **k: None):
    """→ [(source second, mood, sfx Path)] for the kept segments."""
    every = DENSITY.get(density)
    if not every:
        return []
    lib = library(log)
    if not any(lib.values()):
        log("  🔊 no usable SFX in the library — skipped")
        return []
    peaks = tracks.voice_peaks(env, segs, every=every, spacing=min(20.0, every * 0.6))
    if not peaks:
        return []
    audio = highlights.load_audio(src, media.which("ffmpeg"))
    words, _, _ = media.transcribe_cached(src, audio, "large-v3-turbo", media.ZAIMI_PROMPT, None, log)
    del audio
    words = media.fix_slang(words)
    used, out = set(), []
    for t in peaks:
        mood = _mood(words, t)
        pool = [f for f in lib.get(mood) or lib["kejut"] if f not in used] or (lib.get(mood) or lib["kejut"])
        f = pool[int(hashlib.md5("{}{:.1f}".format(Path(src).name, t).encode()).hexdigest(), 16) % len(pool)]  # same video → same picks
        used.add(f)
        out.append((t, mood, f))
    media.free_ram()
    return out

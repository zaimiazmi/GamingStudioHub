"""Zaimi vocab bank (/data/malay_vocab_bank.json): Whisper prompt terms, ZAIMI_ file slugs and ALL-CAPS titles (100% offline)."""
import hashlib
import json
import random
import re

from .config import DATA

BANK = DATA / "malay_vocab_bank.json"
PRONOUNS = {"aku", "kau", "korang", "kita", "kami", "dia", "diorang", "mereka", "zaimi", "geng", "sis", "bang", "akak", "member", "player", "bos", "awek"}
WEAK_VERBS = {"buat", "main", "try", "datang", "masuk", "keluar", "naik", "turun", "tengok", "lihat", "nampak", "ambil", "guna", "pakai", "cari", "jumpa",
              "balik", "pulang", "letak", "bawa", "join", "pick", "kena", "tekan", "buka", "tutup"}
EXTRA_VERBS = ["dapat", "menang", "kalah", "mati", "jatuh", "selamat"]
GENERIC_NOUNS = {"roblox", "roblox malaysia", "jangan", "gameplay", "24 jam", "round", "room", "server", "map", "kawasan", "timer", "delay", "progress",
                 "power", "speed", "strength", "skill", "item", "event", "common", "epic", "secret", "ratus", "ribu", "juta", "saat", "minit", "jam", "double"}
RARITY = ["COMMON", "EPIC", "LEGENDARY", "MYTHIC", "GODLY", "COSMIC", "DIVINE", "SECRET"]
STOP = {"roblox", "player", "players", "score", "time", "game", "the", "and", "you", "your", "with", "this", "that"}


def load():
    try:
        return json.loads(BANK.read_text("utf-8"))
    except (OSError, ValueError):
        return {"categories": {}, "templates": [], "suffix": " (Roblox Malaysia) #shorts #robloxmalaysia", "whisper_terms": []}


def save(bank):
    BANK.write_text(json.dumps(bank, indent=1, ensure_ascii=False), "utf-8")


def whisper_terms():
    """Key character names + unique Malay terms fed to faster-whisper's initial_prompt."""
    return ", ".join(load().get("whisper_terms", []))


def words(bank, cat):
    return bank.get("categories", {}).get(cat, {}).get("words", [])


def _find(text, terms):
    """[(position, term)] of whole-word/phrase hits in lowercase text."""
    hits = []
    for t in terms:
        m = re.search(r"(?<!\w)" + re.escape(t.lower()) + r"(?!\w)", text)
        if m:
            hits.append((m.start(), t))
    return sorted(hits)


def _clean(s):
    return re.sub(r"[^A-Z0-9]+", "_", s.upper()).strip("_")


def _slots(bank):
    verbs = [v for v in words(bank, "verbs") if re.fullmatch(r"[A-Za-z]+", v)]
    nouns = [w for w in words(bank, "roblox") + words(bank, "objects") if re.fullmatch(r"[A-Za-z ]+", w) and w.lower() not in GENERIC_NOUNS]
    chars = [w for w in words(bank, "people") if w.lower() not in PRONOUNS]
    return verbs, nouns, chars


def generate(rng=None, bank=None):
    """🎲 Random Zaimi title idea from the bank templates + words."""
    bank = bank or load()
    rng = rng or random
    verbs, nouns, chars = _slots(bank)
    if not (bank.get("templates") and verbs and nouns and chars):
        return ""
    t = rng.choice(bank["templates"])
    fill = {"verb": rng.choice(verbs), "noun": rng.choice(nouns), "noun2": rng.choice(nouns), "char": rng.choice(chars),
            "rarity": rng.choice(RARITY), "n": str(rng.randint(3, 30))}
    return t.format(**{k: v.upper() for k, v in fill.items()}) + bank.get("suffix", "")


def analyze(transcript, sit, reason, start, duration):
    """Spoken verbs/nouns/characters + on-screen text → {slug, title, desc, verb, nouns, char}."""
    bank = load()
    low = (transcript or "").lower()
    ocr = " ".join((sit or {}).get("ocr", [])).lower()
    verbs = [v for v in words(bank, "verbs") + EXTRA_VERBS]
    vh = _find(low, verbs)
    strong = [h for h in vh if h[1].lower() not in WEAK_VERBS]
    verb = (strong or vh or [(0, "")])[0][1]
    _, nouns, chars = _slots(bank)
    ch = _find(low, chars)
    nh = [h for h in _find(low, nouns) if h[1].lower() != verb.lower()] + [(10 ** 6 + i, h[1]) for i, h in enumerate(_find(ocr, nouns))]
    seen, nlist = set(), []
    for _, n in sorted(nh):
        if n.lower() not in seen and n.lower() not in {c[1].lower() for c in ch}:
            seen.add(n.lower()); nlist.append(n)
    char = ch[0][1] if ch else ""
    parts = ([verb] if verb else []) + nlist[:2] + ([char] if char and len(nlist) < 2 and not verb else [])
    if not parts and char:
        parts = [char]
    slug_parts = [_clean(p) for p in parts][:4]
    if not slug_parts:
        slug_parts = [(sit or {}).get("slug") or _clean(re.sub(r"[\[\]]", "", (reason or "").split("]")[0]) or "MOMEN")]
    slug = "ZAIMI_" + "_".join(x for x in slug_parts if x)
    # title: template filled from what was actually said/seen; otherwise the detected situation phrase
    rar = next((r for r in RARITY if r.lower() in low or r.lower() in ocr), None)
    have = {"verb": bool(verb), "noun": bool(nlist), "noun2": bool(nlist), "char": bool(char), "rarity": True, "n": True}
    cands = [t for t in bank.get("templates", []) if all(have[k] for k in re.findall(r"{(\w+)}", t))]
    quote = " ".join(re.sub(r"[.!?,]+$", "", (transcript or "").strip()).upper().split()[:6])
    if cands and (verb or nlist):
        t = cands[int(hashlib.md5("{}{}".format(start, slug).encode()).hexdigest(), 16) % len(cands)]
        fill = {"verb": verb, "noun": nlist[0] if nlist else "", "noun2": nlist[-1] if nlist else "", "char": char,
                "rarity": rar or "GODLY", "n": str(max(1, int(duration // 60)) if duration >= 60 else 5)}
        title = t.format(**{k: v.upper() for k, v in fill.items()}) + bank.get("suffix", "")
    elif sit and sit.get("phrase"):
        title = "{} {}(Roblox Malaysia) #shorts #robloxmalaysia".format(sit["phrase"], "“{}” ".format(quote) if quote else "")
    else:
        title = "MOMEN PALING GILA! {}(Roblox Malaysia) #shorts #robloxmalaysia".format("“{}” ".format(quote) if quote else "")
    what = " ".join(x for x in [verb.lower(), " dan ".join(n.lower() for n in nlist[:2])] if x) or ((sit or {}).get("slug", "momen ini")).lower().replace("_", " ")
    s1 = "Tengok macam mana Zaimi {}{} — memang tak sangka jadi macam ni!".format(what, " bersama {}".format(char) if char else "")
    return {"slug": slug, "title": title, "desc": s1, "verb": verb, "nouns": nlist[:2], "char": char}


def _best_sentence(transcript):
    """Fallback: the most telling spoken sentence (keywords / exclamations, then length)."""
    from .highlights import KEYWORDS
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", (transcript or "").strip()) if len(s.split()) >= 3]
    return max(sents, key=lambda s: (sum(k in s.lower() for k in KEYWORDS) + s.count("!"), min(len(s.split()), 14)), default="")


def refine(tis, clips, log=lambda *a, **k: None, prog=None, model="auto"):
    """Upgrade each analyze() result with the Qwen2.5-3B local LLM (MLX); without MLX, ground it in the best spoken sentence."""
    from . import llm_titler
    if llm_titler.available():
        log("Loading Local Titler ({}, MLX, 100% offline) for {} clips…".format(
            {"gemma": "Gemma 4 12B only", "qwen": "Qwen3.5 9B only"}.get(model, "Auto: Gemma 4 vision → Qwen3.5 fallback"), len(clips)))
    res = llm_titler.run(clips, log, prog=prog, model=model) or [None] * len(clips)
    used = set()
    for ti, c, r in zip(tis, clips, res):
        if r:
            slug = r["slug"]
            while slug in used:  # two clips with the same event: keep file names distinct
                slug += "_2"
            ti.update(r, slug=slug)
        else:
            best = _best_sentence(c.get("transcript"))
            q = " ".join(best.upper().rstrip(".!?, ").split()[:8])
            if q and not ti.get("verb") and not ti.get("nouns"):
                ti["title"] = "“{}”!{}".format(q, llm_titler.SUFFIX)
            if best:  # 2nd sentence = what Zaimi actually said in this clip
                ti.update(desc="{} Dengar sendiri reaksi Zaimi: “{}”.".format(ti["desc"], " ".join(best.rstrip(".!?, ").split()[:14])), full_desc=True)
            noun = llm_titler.noun_for(c)  # character names → brainrot / musuh / NPC (they get misspelled)
            ti.update(title=llm_titler.generalize(ti["title"], noun)[0], desc=llm_titler.generalize(ti["desc"], noun)[0])
        ti["title"] = llm_titler.with_game(ti["title"], llm_titler.game_name(c))  # every title names the game (cropped if long)
        used.add(ti["slug"])
    if any(res):
        log("Local LLM titles ready: {}/{} clips · model unloaded, RAM freed".format(sum(1 for r in res if r), len(clips)))
    return tis

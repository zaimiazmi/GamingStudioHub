"""Local Titler (MLX, 100% offline): Gemma 4 12B with clip frames (vision) → Qwen3.5 9B (vision) → Qwen2.5 (text, legacy) fallback: context-grounded ZAIMI_ slug + ALL-CAPS title + 2-sentence Malay description per clip.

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
import threading
import time
from pathlib import Path

_LOCK = threading.Lock()  # one titler (one big model in RAM) at a time; other batches queue
HEADROOM_GB = 1.5         # keep this much RAM for macOS + Safari when a model loads
_SIZES = {}
LITE = False
GPU_CAP_GB = 9            # Lite Mode: MLX may not hold more than this (M3 Pro 18 GB → GPU max ~12.9 GB)


def lite():
    """⚡ Lite Mode (Studio Settings → lite_mode, default on): GPU cap, no 2nd model, 2 frames @512px, low priority."""
    try:
        from .config import settings
        return str(settings().get("lite_mode", 1)).strip().lower() not in ("0", "false", "off", "no", "")
    except Exception:
        return True

# vision models (mlx-vlm), tried in order; a model that isn't fully downloaded is skipped (never downloads mid-batch)
VISION_MODELS = ["mlx-community/gemma-4-12B-it-4bit",   # Google Gemma 4 12B (Apr 2026): best Malay + sees the clip's frames
                 "mlx-community/Qwen3.5-9B-MLX-4bit"]   # Qwen3.5 9B (2026): vision backup
VISION_MODEL = VISION_MODELS[0]
MODELS = ["mlx-community/Qwen2.5-7B-Instruct-4bit", "mlx-community/Qwen2.5-3B-Instruct-4bit"]  # legacy text-only fallback (only if still on disk)
SUFFIX = " (Roblox Malaysia) #shorts #robloxmalaysia"
PERSONA = """You write YouTube Shorts metadata for ZAIMI, a Malaysian Roblox YouTuber (channel "Roblox Malaysia").
Sound like Zaimi texting his geng right after the moment happened, NOT like a translation or a news report: short, natural, emotional, funny.
Language (strict):
- ONLY Bahasa Melayu Malaysia as Malaysian gamers really talk (Manglish ok): aku, korang, geng, weh, tak, nak, dah, gila, padu, rugi, habis, rupanya, kat, je, lah, terus, punya.
- NEVER Indonesian: bisa, banget, nggak, gak, kalo, gue, kamu, aja, udah, mau, ternyata, gimana, keren, seru, bikin.
- Every word must be a real, correctly spelled Malay or English word. If you are not sure of a word, use a simpler one.
Grounding:
- The Whisper transcript is the truth about WHAT happened. Find the one moment Zaimi reacts to (loss, steal, rare drop, upgrade, chase, fail, win) and write about that.
- On-screen text (OCR) is noisy machine reading full of typos: use it only to understand (e.g. Rebirth, Upgrade, Sell buttons), NEVER copy odd OCR words.
- Never write character, pet, unit or NPC names (they get misspelled). Call them by the word given in "Call characters".
- When "Call characters" is a real role (atuk, nenek, hantu, cikgu, ayah, mak, polis, badut, zombi, pembunuh…), that is the villain Zaimi runs from or fights: ALWAYS call him/her by that word ("ATUK NI KEJAR AKU", "LARI DARI NENEK"), never "NPC" or "musuh". "NPC" is only for shopkeepers/quest givers in tycoon/simulator games.
- Never write money/number abbreviations (QD, QN, SX, SP, K, M) or long numbers: say "duit", "berjuta", "mahal gila", "semua duit".
- Never write the game or video name; say "game ni" if needed.
- Every event in title and desc must be something Zaimi actually says/does in THIS transcript. Never add enemies, steals, chases or wins he does not mention.
- Write about the main thing he does in THIS clip (collect coins, find a ladder, spin, close pipes…), not the video's general story. The villain only appears when this clip is about it.
- Negations matter: "tak jadi" = it failed, "tak mati" = he did not die, "tak serang" = it did not attack. Never flip them.
- "Dia laju" / "aku laju" — check WHO he means before writing who is fast, stuck or dead.
- Zaimi always says "aku" (never "kita", "saya"). Do not reuse wording from the examples; describe THIS clip.
Output:
- "slug": exactly 3 UPPERCASE plain words joined by "_" naming the event (e.g. KENA_CURI_BRAINROT).
- "title": ONE ALL-CAPS hook in santai Malaysian Malay, max 45 characters, no hashtags. The first 3 words must grab a scroller in 3 seconds (put the emotion or the result first, in Zaimi's own words from the clip). Never use an opening listed under "Already used openings".
- Match Zaimi's real mood: "baloi / best / nice / padu / let's go" = win or happy; "rugi / habis / sedih / gone" = loss. Never call a win a loss.
  Pillars when they fit: stealing & rare drops ("AKU CURI...", "DAPAT BRAINROT SECRET..."), rivalry ("AKU VS...", "SIAPA AKAN..."), panic ("LARI! ... KEJAR AKU"), money/upgrade pain ("RUGI GILA...", "HABIS SEMUA DUIT...").
- "desc": exactly 2 short, santai first-person Malay sentences that make people want to watch till the end. Sentence 1 = what happened, told casually ("Aku baru je...", "Tengah syok..."). Sentence 2 = Zaimi's honest reaction OR a light question/ajakan to korang (vary it, not always "Korang rasa...").
Reply with ONE JSON object only: {"slug": "...", "title": "...", "desc": "..."}"""
# worked examples (deliberately unrelated to any real clip) so the model copies the tone + format, not the content
SHOTS = [
    ("Game/Map: Steal a Pet Simulator\nCall characters: brainrot\nOn-screen text (OCR): Sell, Rebirth, Upgrade, Gcd1y Bonbardilo\n"
     "What Zaimi says in this clip (Whisper):\n\"\"\"Weh weh weh dia ambil Bombardiro aku! Woi tu aku punya! Aku baru beli tadi dua ratus QD... habis lah\"\"\"",
     '{"slug": "KENA_CURI_BRAINROT", "title": "WEH! BRAINROT MAHAL AKU KENA CURI DEPAN MATA!", '
     '"desc": "Brainrot paling mahal yang aku beli tadi kena curi depan mata aku sendiri. Sakit hati gila geng, korang pernah kena macam ni?"}'),
    ("Game/Map: Night Hunt\nCall characters: musuh\nOn-screen text (OCR): Hlde, Stamlna 20\n"
     "What Zaimi says in this clip (Whisper):\n\"\"\"Diam diam... dia dekat dah. Eh dia nampak aku! Lari lari lari! Pintu mana pintu!\"\"\"",
     '{"slug": "LARI_KENA_KEJAR", "title": "LARI! MUSUH NI KEJAR AKU SAMPAI TAK JUMPA PINTU", '
     '"desc": "Aku tengah menyorok elok-elok, last-last musuh tu nampak aku dan terus kejar. Jantung aku nak tercabut, tengok sampai habis geng!"}'),
]
POLISH = """You are the editor of a Malaysian Roblox YouTube channel (Zaimi). Fix this Shorts draft so it sounds like a real Malaysian gamer wrote it.
- Keep only what really happens in the transcript; remove or change anything not supported by it.
- Natural Bahasa Melayu Malaysia / Manglish, first person "aku", correct spelling, no broken or Indonesian words (deh, harus, tidak, kita, dihabisi).
- Title: ONE clear ALL-CAPS santai hook, max 45 characters, first 3 words grab attention in 3 seconds, must make sense on its own and match Zaimi's real mood (win vs loss). Desc: exactly 2 short, natural sentences.
- Characters stay as the word given in "Call characters" (atuk / nenek / hantu / brainrot / musuh…); a real role word is never changed to NPC. No names, no money abbreviations, no long numbers, no game name.
Reply with ONE JSON object only: {"slug": "...", "title": "...", "desc": "..."}"""
# general word for characters, by game context (keyword in game/video name or transcript → word)
CONTEXT = [("brainrot", "brainrot"), (r"granny|piggy|doors|slender|scp|horror|seram|hantu|backrooms|night|escape|killer|survive|hunt", "musuh"),
           (r"tycoon|simulator|shop|kedai|restaurant|cafe|obby|tower|story|quest", "NPC")]
# names that must never reach a title (they get misspelled): extend freely
NAMES = ["tung tung sahur", "tung tung", "tralalero tralala", "tralalero", "bombardiro crocodilo", "bombardiro", "crocodilo", "lirili larila",
         "brr brr patapim", "patapim", "cappuccino assassino", "ballerina cappuccina", "chimpanzini bananini", "bananini", "bambini", "cavalo",
         "trippi troppi", "la vaca", "garamararam", "sukuna", "alparizi", "mr giggle", "light head", "slenderman", "sigma boy", "ikan paus", "granny"]
_NAME_RE = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, NAMES), key=len, reverse=True)) + r"|\w+(?:ini|ino|ina|ilo|ello|ella|ala|ara)\s+\w+(?:ini|ino|ina|ilo|ello|ella|ala|ara))(?![\w-])", re.I)
UNITS = r"QD|QN|SX|SP|OC|DC|UD|DD|TD|QT|K|M|B|T"  # idle-game money suffixes
SAFE_SHORT = {"VS", "GG", "XP", "OP", "NPC", "PVP", "MVP", "HP", "PC", "TV", "NPCS"}
_ABBR_RE = re.compile(r"(?<![\w-])(?:\d[\d.,]*\s*)?([B-DF-HJ-NP-TV-XZ]{1,3})(?![\w-])", re.I)
_UNIT_RE = re.compile(r"(?<![\w-])\d[\d.,]*\s*(?:" + UNITS + r")(?![\w-])|(?<![\w-])\d{3,}[\d.,]*(?![\w-])|(?<![\w-])(?:" + UNITS.replace("|K|M|B|T", "") + r")(?![\w-])")


# who Zaimi runs from / fights, read from the video name, his own words and on-screen text → plain Malay role word
VILLAINS = [(r"grand ?pa|grandfather|granddad|grandad|atuk|atok|tok wan|datuk", "atuk"), (r"granny|grandma|grandmother|nenek|opah", "nenek"),
            (r"pontianak", "pontianak"), (r"pocong", "pocong"), (r"toyol", "toyol"), (r"ghost|hantu|spirit|phantom", "hantu"),
            (r"zombie|zombi", "zombi"), (r"clown|badut", "badut"), (r"killer|murderer|psycho|pembunuh", "pembunuh"),
            (r"teacher|cikgu|baldi|principal", "cikgu"), (r"police|cop\b|polis", "polis"), (r"locust|belalang", "belalang"), (r"guard|warden|prison|penjara|jail", "pengawal penjara"),
            (r"\bdad\b|daddy|papa|father|ayah|abah", "ayah"), (r"\bmom\b|mommy|mama|mother|\bmak\b|ibu", "mak"), (r"baby|bayi", "baby"),
            (r"doctor|doktor|nurse", "doktor"), (r"monster|raksasa|beast", "raksasa"), (r"robot|\bbot\b|mech", "robot"),
            (r"alien", "alien"), (r"shark|jerung", "jerung"), (r"dinosaur|dino\b|t-rex", "dinosaur"), (r"witch|ahli sihir|bomoh", "ahli sihir"),
            (r"vampire", "vampire"), (r"bully|samseng|gangster", "samseng"), (r"boss\b", "boss")]
ROLE_WORDS = {w for _, v in VILLAINS for w in v.split()} | {"musuh", "npc", "brainrot"}
# people roles always use the Malaysian word (GRANDPA → atuk); any other villain keeps the video's own name (LOCUST stays LOCUST)
PEOPLE = {"atuk", "nenek", "cikgu", "polis", "pengawal penjara", "ayah", "mak", "baby", "doktor", "samseng", "pembunuh"}


def villain(*texts):
    """Main character Zaimi is up against: video/game name wins, then his own words, then on-screen text. '' if none.
    From the video name, a non-person villain is returned exactly as the name spells it (locust, not belalang)."""
    for k, t in enumerate(texts):
        low = (t or "").lower()
        hits = [(len(re.findall(r"\b(?:" + pat + r")", low)), w, pat) for pat, w in VILLAINS]
        best = max(hits, key=lambda h: h[0])
        if best[0]:
            if k == 0 and best[1] not in PEOPLE:
                m = re.search(r"\b(?:" + best[2] + r")[a-z]*", low)
                return m.group(0) if m else best[1]
            return best[1]
    return ""


GENERIC = set("""the and for with from into vs run obby escape tycoon simulator steal grow survive survival story hide seek tower game map mode
new update roblox brainrot brainrots part episode ep full gameplay but can you this that our my his your all get got make build race parkour
challenge world island city house school hospital prison jail mall""".split())


def video_villain(name, speech):
    """Villain of the whole video: the video-name word Zaimi says most (≥3x, 'locustnya' counts), e.g. LOCUST said 35x.
    People roles → Malaysian word (grandpa → atuk). Falls back to villain(name, speech). '' if none."""
    low = (speech or "").lower()
    best = max(((len(re.findall(r"\b" + re.escape(w) + r"(?:nya|lah|kah)?\b", low)), w)
                for w in set(re.findall(r"[a-z]{3,}", (name or "").lower())) - GENERIC), default=(0, ""))
    if best[0] >= 3:
        v = villain(best[1])
        return v if v in PEOPLE else best[1]
    return villain(name, speech)


def _alias_re(noun):
    """Other words for the same villain (belalang for locust) → swapped back to the video's word."""
    pat = next((p for p, w in VILLAINS if re.fullmatch(r"(?:" + p + r")[a-z]*", noun)), None)
    if not pat:
        return None
    alts = {w for p, w in VILLAINS if p == pat} | {a for a in re.findall(r"[a-z]{3,}", pat)}
    alts.discard(noun)
    return re.compile(r"(?<![\w-])(" + "|".join(sorted(alts, key=len, reverse=True)) + r")(?![\w-])", re.I) if alts else None


def context_noun(*texts):
    low = " ".join(t or "" for t in texts).lower()
    return next((w for pat, w in CONTEXT if re.search(pat, low)), "musuh")


def generalize(text, noun, ocr_only=()):
    """Swap character names / OCR-only words for the context noun and drop money abbreviations → (text, n_fixes)."""
    n = [0]

    def rep(m):
        n[0] += 1
        w = m.group(0)
        caps = (text or "").upper() == (text or "")  # ALL-CAPS title vs normal sentence ("NPC" is caps either way)
        return noun.upper() if caps else noun.capitalize() if w[0].isupper() and (len(w) > 3 or noun in ("NPC",)) else noun

    t = _NAME_RE.sub(rep, text or "")
    for w in ocr_only:  # garbled OCR words copied into the text
        t, k = re.subn(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", lambda m: rep(m), t, flags=re.I)
    def abbr(m):
        if m.group(1).upper() in SAFE_SHORT or (m.group(1).islower() and m.group(0) == m.group(1)):  # keep VS/NPC and normal lowercase words
            return m.group(0)
        n[0] += 1
        return ""
    t = _ABBR_RE.sub(abbr, t)
    t, k = _UNIT_RE.subn("", t)  # "30 OC", "4 QN", "300" → gone; "1 KALI" stays (say duit / berjuta instead)
    n[0] += k
    if noun not in ("brainrot", "musuh", "NPC"):  # villain video: the model's generic NPC / MUSUH is really the atuk / nenek / hantu
        t = re.sub(r"(?<![\w-])(?:npc|musuh)(?![\w-])", rep, t, flags=re.I)
        al = _alias_re(noun)
        if al:  # the model translated the video's villain (LOCUST → BELALANG): use the video's word
            k = n[0]
            t = al.sub(rep, t)
            n[0] = k  # a plain word swap, not a flaw (no retry)
    t = re.sub(r"(?i)\b(" + re.escape(noun) + r")(\s+" + re.escape(noun) + r")+\b", r"\1", t)  # "BRAINROT BRAINROT" → one
    t = re.sub(r"\s+([,.!?])", r"\1", re.sub(r"\s{2,}", " ", t)).strip(" ,-—")
    return t, n[0]


# post-filter: Indonesian → Malaysian Malay + known broken words (whole words, case-insensitive)
INDO = {"bisa": "boleh", "banget": "gila", "nggak": "tak", "ngga": "tak", "enggak": "tak", "gak": "tak", "kalo": "kalau", "gue": "aku",
        "gua": "aku", "kamu": "korang", "aja": "je", "udah": "dah", "mau": "nak", "pengen": "nak", "ternyata": "rupanya", "gimana": "macam mana",
        "keren": "padu", "seru": "best", "bikin": "buat", "uang": "duit", "mobil": "kereta", "temen": "kawan", "beneran": "betul-betul", "sih": "", "dong": "lah",
        # broken words seen from the small model
        "upgrafan": "upgrade", "upgrad": "upgrade", "dropik": "drop", "sikan": "", "yakni": "yakin", "asinkan": "simpan", "lavi": "speed", "takaidaknya": "tak sangka", "sekurangnya": "cukup duit", "coba": "cuba", "sajah": "je", "kasih": "bagi", "gede": "besar",
        "dapet": "dapat", "liat": "tengok", "lihatin": "tengok", "ngapain": "buat apa", "pake": "pakai", "emang": "memang", "kayak": "macam", "deh": "", "harus": "kena", "dihabisi": "habis", "sanga": "sangka", "mencari": "cari", "tidak": "tak", "saya": "aku",
        "bagaimana": "macam mana", "mengapa": "kenapa", "sedikit": "sikit", "sahaja": "je", "hendak": "nak", "sudah": "dah", "belum pernah": "tak pernah"}
_INDO_RE = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, INDO), key=len, reverse=True)) + r")(?![\w-])", re.I)


def _typos():
    """Whisper typo fixes from data/malay_slang_map.json (sabatlah → sabarlah, botang → butang…), same map as the subtitles."""
    try:
        d = json.loads((Path(__file__).resolve().parent.parent / "data" / "malay_slang_map.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return {k.lower(): v for k, v in d.items() if not k.startswith("_") and isinstance(v, str) and k.lower() != v.lower()}


FAMILY_RE = r"(?i)\b(atuk|atok|tok|nenek|opah|wan|datuk|grandpa|granny|grandma)\b"


def fix_cucun(text, context=None):
    """'cucun' by context: repeated (cucun cucun / cucu-cucun) → susun-susun; atuk/nenek… in the clip → cucu; else susun."""
    case = lambda src, w: w.upper() if src.isupper() else w.capitalize() if src[:1].isupper() else w
    t = re.sub(r"(?i)\b(?:cucun|cucu|susun)(?:[\s-]+cucun)+\b|\bcucun(?:[\s-]+(?:cucun|cucu))+\b", lambda x: case(x.group(0), "susun-susun"), text)
    w = "cucu" if re.search(FAMILY_RE, context if context is not None else text) else "susun"
    return re.sub(r"(?i)\bcucun\b", lambda x: case(x.group(0), w), t)


def fix_typos(text, m=None, context=None):
    text = fix_cucun(text or "", context)
    m = _typos() if m is None else m
    if not m or not text:
        return text or ""
    rx = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, m), key=len, reverse=True)) + r")(?![\w-])", re.I)
    return rx.sub(lambda x: m[x.group(0).lower()].upper() if x.group(0).isupper() else m[x.group(0).lower()], text)


def malaysian(text):
    """Swap Indonesian vocabulary for Malaysian Malay, keeping ALL-CAPS / Capitalised style."""
    def sub(m):
        w, r = m.group(0), INDO[m.group(0).lower()]
        return r.upper() if w.isupper() and len(w) > 1 else r.capitalize() if w[0].isupper() else r
    return re.sub(r"\s{2,}", " ", _INDO_RE.sub(sub, fix_typos(text or ""))).strip()


# words a hook may use even when Zaimi doesn't say them; anything else must come from the transcript or the vocab bank
COMMON = set("""aku korang geng weh wey woi tak nak dah dapat gila padu mantap best rugi habis semua duit mahal murah sangka tak sangka siapa lari kejar
kena curi beli jual upgrade rebirth menang kalah mati selamat rare paling baru je lah kan ni tu ini itu yang dan tapi untuk dengan dari sampai sekali
lagi terus last last-last terlalu sangat betul memang rupanya macam mana apa kenapa boleh kat dekat atas bawah depan belakang mata aku punya sakit hati
seronok happy sedih panik takut seram jantung baloi berbaloi berjuta banyak sikit kaya miskin bos musuh npc brainrot hantu orang pemain player afk
claim collect drop spawn event secret divine godly mythic legendary epic cosmic immortal omnipotent jom tengok sampai hujung pernah nasib baik power
bukan masa minit saat jam lama cepat lambat laju perlahan tinggi rendah besar kecil penuh kosong buat jadi ada takde tiada cuba try first kali vs
rasa tahu nampak dengar cakap kata fikir percaya harap suka benci mahu perlu kena masih belum sudah pernah selalu kadang tengah sedang akan baru tadi
nanti esok semalam hari ni sini sana situ mana-mana semua setiap satu dua tiga beberapa ramai sorang sendiri kawan member game map kawasan rumah
balik pulang masuk keluar naik turun jalan pergi datang tunggu cari jumpa ambil letak guna pakai tekan main mula start stop dapatkan hilang jatuh
pecah ketuk tangkap simpan tukar ganti hasil untung modal harga mahal-mahal tapi sebab kalau bila lepas sebelum selepas sambil supaya jadi akhirnya
pun juga je jer kot kut eh haa hah ha wah wow fuh adoi aduh alamak hmm okay ok nice yes ye ya tidak bukan betul salah susah senang mudah jauh dekat
upgrade level max maximum boost speed damage luck tukar worth it so fail win lucky noob pro sus legend gg korang pun dia diorang kau hang kami komen like subscribe share tengok sampai habis kali ni""".split())
_proc = None  # running child process (killed by Stop & Free RAM)


def game_name(c):
    """Game for the title: Slicer card's Game box, else the video name without THE / (Obby) / ! / dates. '' if nothing usable."""
    g = (c.get("game") or "").strip() or (c.get("source") or "")
    g = re.sub(r"[\(\[].*?[\)\]]|[!?#|]|\b\d[\d\-_.:]*\b", " ", g.replace("_", " "))
    g = re.sub(r"^\s*the\s+", "", g, flags=re.I)
    g = " ".join(g.split()).upper().strip(" -—,.")
    return g if len(re.sub(r"[^A-Z]", "", g)) >= 3 else ""


def with_game(title, game, limit=100):
    """Every title names the game: 'PENAT GILA SPIN DALAM LOCUST PRISON RUN (Roblox Malaysia)…'.
    After a ! or ? hook it's ' — GAME'. Too long → the game name is cropped at a word; no room → title unchanged."""
    if not game or not title:
        return title
    i = title.upper().find(" (ROBLOX MALAYSIA)")
    hook, tail = (title[:i], title[i:]) if i >= 0 else (title, SUFFIX)
    hook = hook.rstrip()
    if game.upper() in hook.upper():
        return title
    join = " — " if hook.endswith(("!", "?", "”", '"')) else " DALAM "
    words, room = game.split(), limit - len(hook) - len(join) - len(tail)
    while words and len(" ".join(words)) > room:
        words.pop()  # crop the game name, never the hook
    if not words:
        return title
    return hook + join + " ".join(words) + tail


def fit(hook, limit=100):
    """Trim the hook at a word boundary so hook + SUFFIX stays within YouTube's 100-character title limit."""
    room = limit - len(SUFFIX)
    if len(hook) <= room:
        return hook
    cut = hook[:room].rsplit(" ", 1)[0].rstrip(" ,-—")
    return cut + ("!" if not cut.endswith(("!", "?")) else "")


def available():
    return sys.platform == "darwin" and importlib.util.find_spec("mlx_lm") is not None


def noun_for(c):
    """Villain role word (atuk, nenek, hantu…) when the video has one, else brainrot / musuh / NPC by game type."""
    return c.get("villain") or villain(" ".join(filter(None, (c.get("game"), c.get("source")))), c.get("transcript"), " ".join(c.get("ocr") or [])) \
        or context_noun(c.get("game"), c.get("source"), c.get("transcript"))


def _mentions(noun, c):
    """True when this clip's speech or screen names the villain (or a translation of it: belalang for locust)."""
    txt = " ".join([c.get("transcript") or ""] + list(c.get("ocr") or []))
    al = _alias_re(noun)
    return bool(re.search(r"(?i)\b" + re.escape(noun), txt) or (al and al.search(txt)))


def _noun_hint(c):
    n = noun_for(c)
    if n in ("brainrot", "musuh", "NPC"):
        return n
    if _mentions(n, c):
        return n + " (the villain Zaimi runs from / fights in this clip — always say {}, never NPC)".format(n)
    return n + " (the video's villain, but NOT in this clip: do not put {} in the title or desc; write what Zaimi actually does here)".format(n)


def _user(c):
    return ("Game/Map: {game}\nCall characters: {noun}\nOn-screen text (OCR): {ocr}\nWhat Zaimi says in this clip (Whisper):\n\"\"\"{tr}\"\"\"").format(
        game=c.get("game") or c.get("source") or "-", noun=_noun_hint(c),
        ocr=", ".join(c.get("ocr") or []) or "-", tr=fix_typos(c.get("transcript") or "(no speech)")[:2400])


def _words(s, n=None):
    w = [x for x in re.sub(r"[^A-Z0-9]+", " ", (s or "").upper()).split() if x != "ZAIMI"]
    return w[:n] if n else w


_VOCAB = None


def _vocab():
    """Real words: data/malay_words.txt (Malay roots) + macOS English dictionary + the vocab bank. Loaded once."""
    global _VOCAB
    if _VOCAB is None:
        v = set()
        for f in (Path(__file__).resolve().parent.parent / "data" / "malay_words.txt", Path("/usr/share/dict/words")):
            try:
                v |= {w.lower() for line in f.read_text("utf-8", "ignore").splitlines() if not line.startswith("#") for w in line.split()}
            except OSError:
                pass
        try:
            from .malay_titler import load
            v |= {w.lower() for cat in load().get("categories", {}).values() for x in cat.get("words", []) for w in re.findall(r"[a-z]+", x.lower())}
        except Exception:
            pass
        _VOCAB = v
    return _VOCAB


_PARTICLE = re.compile(r"(lah|kah|nya|pun|tah)$")
_SUFFIX = re.compile(r"(kan|an|i)$")
_PREFIX = (("meng", ("", "k")), ("meny", ("s",)), ("mem", ("", "p")), ("men", ("", "t")), ("me", ("",)), ("pen", ("", "t")), ("pem", ("", "p")),
           ("peng", ("", "k")), ("per", ("",)), ("pe", ("",)), ("ber", ("",)), ("be", ("",)), ("ter", ("",)), ("di", ("",)), ("ke", ("",)), ("se", ("",)))


def _roots(w):
    """Malay affix stripping: mengejar → kejar, tersangkut → sangkut, habislah → habis, kalahkan → kalah."""
    out = {w}
    for x in list(out):
        out.add(_PARTICLE.sub("", x))
    for x in list(out):
        out.add(_SUFFIX.sub("", x))
    for x in list(out):
        for pre, adds in _PREFIX:
            if x.startswith(pre) and len(x) - len(pre) >= 3:
                out |= {a + x[len(pre):] for a in adds}
    for x in list(out):
        out.add(_SUFFIX.sub("", x))
    return {x for x in out if len(x) >= 3}


def odd_words(text, c):
    """Words that are not real Malay/English words (after affix stripping) and not spoken in the clip → probably made up / misspelled."""
    known = COMMON | ROLE_WORDS | _vocab()
    said = set(re.findall(r"[a-z]+", fix_typos(c.get("transcript") or "").lower()))
    said |= {r for w in said for r in _roots(w)}
    return [w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in said and not (_roots(w) & (known | said))]


EVENTS = {"musuh": "musuh|enemy|bunuh|kill|kejar|lari", "kejar": "kejar|chase|lari|run", "curi": "curi|steal|ambil", "hacker": "hacker|hack",
          "lari": "lari|run|jom|cepat", "mati": "mati|die|dead|bunuh", "menang": "menang|win|let's go|yes", "kalah": "kalah|lose|lost"}


def invented(text, c):
    """Story words (musuh, kejar, curi…) the clip never mentions → the model made the event up."""
    said = (c.get("transcript") or "").lower()
    low = text.lower()
    out = [w for w, pat in EVENTS.items() if re.search(r"\b" + w + r"\b", low) and not re.search(pat, said)]
    n = noun_for(c) if c.get("source") or c.get("villain") else ""
    if n and n not in ("brainrot", "musuh", "NPC") and _mentions(n, {"transcript": text}) and not _mentions(n, c):
        out.append(n)  # villain written into a clip that never mentions it
    for w in ("jadi", "mati", "serang", "dapat", "menang", "boleh", "kena"):  # "tak jadi" said, title says "SAMPAI JADI" → meaning flipped
        neg = r"\b(?:tak|tidak|x|takde|belum)\s+" + w + r"\b"
        if re.search(r"(?<!tak )(?<!tidak )\b" + w + r"\b", low) and not re.search(neg, low) \
                and re.search(neg, said) and not re.search(r"(?<!tak )(?<!tidak )(?<!x )\b" + w + r"\b", said):
            out.append("tak " + w)
    return out


def spoken_names(c):
    """Capitalised words mid-sentence in the transcript that aren't normal words → character names (Whisper spells them its own way)."""
    tr, out = c.get("transcript") or "", set()
    for m in re.finditer(r"(?<=[a-z,]\s)([A-Z][a-z]{3,})", tr):
        w = m.group(1).lower()
        if w not in RARE_OK and w not in ROLE_WORDS and odd_words(w, {}):  # not a common word nor in the vocab bank
            out.add(m.group(1))
    return out


RARE_OK = {"divine", "immortal", "omnipotent", "secret", "godly", "mythic", "legendary", "cosmic", "supreme", "galaxy", "diamond", "event", "infinite",
           "elite", "rebirth", "upgrade", "roblox", "brainrot", "brainrots"}
FILLER = {"HAH", "HAA", "HA", "NI", "WEH", "WEY", "OKAY", "OK", "ALRIGHT", "LET", "LETS", "GO", "EH", "WOW", "BOOM"}
BIGNUM = r"(?i)\b\d[\d.,]*\s*(trillion|trilliun|triliun|billion|million|juta|ribu|ratus)\b|\b(trillion|trilliun|triliun|billion|million)\b"


def strip_opener(title):
    """Drop leading filler words (HAH NI!, ALRIGHT. LET'S GO!) when the rest still makes a hook."""
    w = title.split()
    i = 0
    while i < len(w) and re.sub(r"[^A-Z]", "", w[i]) in FILLER:
        i += 1
    return " ".join(w[i:]) if len(w) - i >= 3 else title


def opener(title):
    return " ".join(re.sub(r"[^A-Z ]", " ", title.replace(SUFFIX, "")).split()[:2])


def _copies_example(title):
    tw = set(re.findall(r"\w+", title.lower()))
    return any(len(tw & set(re.findall(r"\w+", (d["title"] + " " + d["desc"]).lower()))) >= max(5, len(tw) * 0.6)
               for d in (json.loads(a) for _, a in SHOTS))


def clean(raw, source="", c=None):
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
    src = set(_words(source))
    if src and set(slug) <= src:  # slug just repeats the video name → take the event words from the title instead
        slug = [w for w in _words(malaysian(str(d.get("title") or ""))) if w not in src and w not in ("AKU", "DAN", "TAPI", "DAH", "NAK", "TAK")][:3] or slug
    c = c or {}
    noun, tr = noun_for(c), (c.get("transcript") or "").lower()
    ocr_only = {w for x in c.get("ocr") or [] for w in re.findall(r"[A-Za-z]{4,}", x) if w.lower() not in tr and w.lower() not in ROLE_WORDS and not villain(w)} | spoken_names(c)
    title = malaysian(re.sub(r"\s*\(ROBLOX MALAYSIA\).*$|#\w+", "", fix_cucun(str(d.get("title") or ""), c.get("transcript") or "").upper().replace("_", " "), flags=re.I)).strip(" -—")
    title, f1 = generalize(re.sub(BIGNUM, "BERJUTA", re.sub(r"\bKITA\b", "AKU", title)), noun, ocr_only)
    odd = odd_words(title, c)
    title = " ".join(w for w in title.split() if not any(o == re.sub(r"[^a-z]", "", w.lower()) for o in odd))  # drop made-up words
    f1 += len(odd) + 3 * _copies_example(title) + len(invented(title, c))
    desc, f2 = generalize(re.sub(r"\b([Kk])ita\b", lambda m: "Aku" if m.group(1) == "K" else "aku", malaysian(fix_cucun(str(d.get("desc") or ""), (c or {}).get("transcript") or ""))), noun, ocr_only)
    slug = _words(generalize(" ".join(slug), noun, ocr_only)[0], 3) or slug
    desc = re.sub(BIGNUM, "berjuta", desc)
    f2 += len(invented(desc, c))
    sents = [s.strip()[0].upper() + s.strip()[1:] for s in re.split(r"(?<=[.!?])\s+", desc) if s.strip()]
    f2 += max(0, len(odd_words(desc, c)) - 1) + len(_UNIT_RE.findall(desc))  # allow one unknown word in a casual sentence
    if len(slug) < 2 or len(title.split()) < 3 or not sents or _copies_example(title) or _copies_example(sents[0]):  # never a bare "(Roblox Malaysia)" placeholder
        return None
    return {"slug": "ZAIMI_" + "_".join(slug), "title": fit(title) + SUFFIX, "desc": " ".join(sents[:2]), "llm": True, "full_desc": True,
            "complete": len(sents) >= 2 and not (f1 + f2)}  # a guard fix → retry once more for a cleaner reply


def _cached(repo):
    """True when the model is fully on disk (never download in the middle of a batch)."""
    try:
        from huggingface_hub import snapshot_download
        snapshot_download(repo, local_files_only=True)
        return True
    except Exception:
        return False


def free_gb():
    """RAM macOS can hand out right now, in GB: its own "memory free %" (= Activity Monitor's pressure gauge), else vm_stat."""
    try:
        pct = int(subprocess.run(["sysctl", "-n", "kern.memorystatus_level"], capture_output=True, text=True, timeout=5).stdout)
        if 0 < pct <= 100:
            return total_gb() * pct / 100
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5).stdout
        page = int(re.search(r"page size of (\d+)", out).group(1))
        n = sum(int(re.search(r"Pages {}:\s+(\d+)".format(k), out).group(1)) for k in ("free", "inactive", "speculative", "purgeable"))
        return n * page / 1e9
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return 99.0  # unknown → don't block


def total_gb():
    try:
        return int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=5).stdout) / 1e9
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0.0


def need_gb(repo):
    """RAM a model needs once loaded ≈ weights on disk × 1.15 + 1 GB working memory + headroom."""
    if repo not in _SIZES:
        try:
            from huggingface_hub import snapshot_download
            d = Path(snapshot_download(repo, local_files_only=True))
            _SIZES[repo] = sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) / 1e9
        except Exception:
            _SIZES[repo] = 0.0
    return _SIZES[repo] * 1.15 + 1 + HEADROOM_GB


def _fits(repo):
    need, free = need_gb(repo), free_gb()
    if free >= need:
        return True
    print("WARN {} needs ~{:.1f} GB RAM, only {:.1f} GB free (low RAM guard)".format(repo.split("/")[-1], need, free), file=sys.stderr, flush=True)
    return False


def _ff(name):
    import shutil
    return shutil.which(name) or next((p for p in ("/opt/homebrew/bin/" + name, "/usr/local/bin/" + name) if Path(p).exists()), None)


def _frames(c, tmp, i, n=3, px=768):
    """n stills from the clip (20/50/80%) for the vision model → [jpg paths]; [] if no video / ffmpeg."""
    video, ff = c.get("video"), _ff("ffmpeg")
    if not video or not ff or not Path(video).exists():
        return []
    start, dur = float(c.get("start") or 0), c.get("dur")
    if not dur:
        try:
            dur = float(subprocess.run([_ff("ffprobe") or "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                                       capture_output=True, text=True, timeout=30).stdout.strip())
        except (ValueError, OSError, subprocess.SubprocessError):
            return []
    out = []
    for k, f in enumerate((0.2, 0.5, 0.8)[:n]):
        jpg = Path(tmp) / "c{}_{}.jpg".format(i, k)
        subprocess.run([ff, "-v", "error", "-y", "-ss", "{:.2f}".format(start + dur * f), "-i", video, "-frames:v", "1",
                        "-vf", "scale='min({},iw)':-2".format(px), "-q:v", "3", str(jpg)], capture_output=True, timeout=60)
        if jpg.exists():
            out.append(str(jpg))
    return out


VISION_NOTE = ("\nAttached: {n} screenshots from this clip. Look at them to see WHO chases or fights Zaimi and what is happening "
               "(an old man = atuk, old woman = nenek, ghost = hantu, teacher = cikgu, police = polis, clown = badut, zombie = zombi). "
               "If \"Call characters\" is musuh/NPC but the screenshots clearly show one of those, use that Malay word instead. "
               "The transcript is still the truth about what happened; never describe something you cannot see or hear.")


CHOICES = {"gemma": VISION_MODELS[0], "qwen": VISION_MODELS[1]}  # Slicer card → AI Titler; "auto" = Gemma → Qwen fallback


def _choice():
    """Model picked on the Slicer card (env from run()), or None for auto."""
    import os
    return CHOICES.get(os.environ.get("ZAIMI_TITLER_MODEL", "auto"))


def _backend(skip=()):
    """Load the best local model not in skip: Gemma 4 12B → Qwen3.5 9B (vision, mlx-vlm) → Qwen2.5 legacy (mlx-lm, if on disk).
    Returns (name, gen(msgs, images) → str), or (None, None) when nothing else can be loaded."""
    pick = _choice()
    order = [pick] + [m for m in VISION_MODELS if m != pick] if pick else VISION_MODELS
    for vname in (order if importlib.util.find_spec("mlx_vlm") else []):
        if vname in skip or not _cached(vname) or not _fits(vname):
            continue
        try:
            from mlx_vlm import generate as vgen, load as vload
            model, proc = vload(vname)

            def gen(msgs, images=(), model=model, proc=proc):
                ms = [{"role": m["role"], "content": ([{"type": "image"} for _ in images] if j == len(msgs) - 1 else [])
                       + [{"type": "text", "text": m["content"]}]} for j, m in enumerate(msgs)]
                try:  # Qwen3.5 thinks out loud by default → off (titles need no reasoning, and it is 3x faster)
                    prompt = proc.apply_chat_template(ms, add_generation_prompt=True, tokenize=False, enable_thinking=False)
                except TypeError:
                    prompt = proc.apply_chat_template(ms, add_generation_prompt=True, tokenize=False)
                r = vgen(model, proc, prompt, image=list(images) or None, max_tokens=240, temperature=0.3, verbose=False)
                return re.sub(r"(?s)<think>.*?</think>", "", getattr(r, "text", r))
            return vname, gen
        except Exception as e:  # not enough RAM / bad download → next model
            print("WARN {} failed: {}".format(vname, e), file=sys.stderr, flush=True)
    for name in MODELS:
        if name in skip or not _cached(name) or not _fits(name):  # removed from disk → never re-download mid-batch
            continue
        try:
            from mlx_lm import generate, load
            from mlx_lm.sample_utils import make_sampler
            model, tok = load(name)
            sampler = make_sampler(temp=0.3)

            def gen(msgs, images=(), model=model, tok=tok):
                return generate(model, tok, prompt=tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False),
                                max_tokens=240, sampler=sampler, verbose=False)
            return name, gen
        except Exception as e:  # not enough RAM → next one
            print("WARN {} failed: {}".format(name, e), file=sys.stderr, flush=True)
    return None, None


def _title_clip(gen, c, i, used, vision, tmp):
    """One clip → cleaned {slug, title, desc, complete} or None (3 tries + editor pass)."""
    imgs = (_frames(c, tmp, i, 2, 512) if LITE else _frames(c, tmp, i)) if vision else []
    msgs = [{"role": "system", "content": PERSONA + LEARNED}] + [m for u, a in SHOTS for m in ({"role": "user", "content": u}, {"role": "assistant", "content": a})]
    msgs.append({"role": "user", "content": _user(c) + (VISION_NOTE.format(n=len(imgs)) if imgs else "")
                 + ("\nAlready used openings: " + ", ".join(used[-8:]) if used else "")})
    res = None
    for _ in range(3):  # retry until valid JSON with a full 2-sentence description
        r = clean(gen(msgs, imgs), c.get("source", ""), c)
        if r and opener(r["title"]) in used:
            r["complete"] = False
        res = r if r and (not res or r["complete"] or not res["complete"]) else res
        if r and r["complete"]:
            break
    if res:  # editor pass: re-check against the transcript, fix awkward / broken Malay
        ed = [{"role": "system", "content": POLISH}, {"role": "user", "content": "Call characters: {}\nTranscript:\n\"\"\"{}\"\"\"\nDraft:\n{}".format(
            _noun_hint(c), fix_typos(c.get("transcript") or "")[:2400], json.dumps({k: res[k] for k in ("slug", "title", "desc")}, ensure_ascii=False))}]
        fixed = clean(gen(ed), c.get("source", ""), c)
        if fixed and fixed["complete"] and opener(fixed["title"]) not in used:
            res = fixed
    return res


def _grounded(c):
    return len((c.get("transcript") or "").split()) >= 4 or bool(c.get("ocr"))


LEARNED = ""  # Zaimi's own final titles/descs (title_memory), set once per batch in the child process


def _worker(inp, outp):
    """Child process: main model titles every clip → unload → rescue model redoes only failed/flawed clips → write JSON → exit (RAM freed)."""
    clips = json.loads(Path(inp).read_text("utf-8"))
    import mlx.core as mx
    import shutil
    for f in (getattr(mx, "set_cache_limit", None), getattr(getattr(mx, "metal", None), "set_cache_limit", None)):
        if f:  # don't hoard freed GPU buffers between clips (RAM stays flat)
            f(512 * 2 ** 20)
            break
    global LEARNED, LITE
    LITE = lite()
    if LITE and hasattr(mx, "set_memory_limit"):  # hard-ish GPU ceiling: MLX waits/frees instead of pushing macOS into the red
        mx.set_memory_limit(int(GPU_CAP_GB * 1e9))
        print("LITE", file=sys.stderr, flush=True)
    try:
        from .title_memory import prompt_block
        LEARNED = prompt_block()
    except Exception:
        LEARNED = ""
    if LEARNED:
        print("LEARNED", file=sys.stderr, flush=True)
    name, gen = _backend()
    if not name:
        raise SystemExit("no local model could be loaded")
    print("MODEL " + name.split("/")[-1], file=sys.stderr, flush=True)
    out, used = [None] * len(clips), []
    tmp = tempfile.mkdtemp(prefix="titler_frames_")
    for i, c in enumerate(clips):
        if _grounded(c):  # nothing to ground a title in → caller's fallback
            out[i] = _title_clip(gen, c, i, used, name in VISION_MODELS, tmp)
            if out[i]:
                if opener(out[i]["title"]) in used:  # all retries reused an opening → drop the filler words
                    out[i]["title"] = fit(strip_opener(out[i]["title"].replace(SUFFIX, ""))) + SUFFIX
                used.append(opener(out[i]["title"]))
        print("LLM {}/{}".format(i + 1, len(clips)), file=sys.stderr, flush=True)
    # collab: the backup model rescues clips the main model failed or left flawed (one model in RAM at a time)
    todo = [i for i, c in enumerate(clips) if _grounded(c) and not (out[i] and out[i]["complete"])]
    if todo and (LITE or _choice()):  # Lite / a picked model: no 2nd model load (GPU churn panicked macOS; a pick means "only this one")
        name2 = name
        todo = [i for i in todo if not out[i]]  # same model already retried 3x → only clips with no title at all
    elif todo:
        del gen
        gc.collect()
        mx.clear_cache()
        name2, gen = _backend(skip={name})
    if todo:
        if name2:
            print("RESCUE_MODEL {} {}".format(name2.split("/")[-1], len(todo)), file=sys.stderr, flush=True)
            for k, i in enumerate(todo):
                prev = out[i]
                others = [opener(o["title"]) for j, o in enumerate(out) if o and j != i]
                r = _title_clip(gen, clips[i], i, others, name2 in VISION_MODELS, tmp)
                if r and (not prev or r["complete"]):
                    r["rescued_by"] = name2.split("/")[-1]
                    out[i] = r
                print("RESCUE {}/{}".format(k + 1, len(todo)), file=sys.stderr, flush=True)
    Path(outp).write_text(json.dumps(out, ensure_ascii=False), "utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    del gen  # unload right after the batch (the process also exits → all RAM back to macOS)
    gc.collect()
    mx.clear_cache()


def run(clips, log=lambda *a, **k: None, timeout=3600, prog=None, model="auto"):
    """clips: [{transcript, ocr, source, game, reason}] → [dict|None] aligned with clips, or None if MLX is unavailable/failed.
    Only one titler runs at a time (a 2nd batch waits in the queue); prog(0..1) gets per-clip progress."""
    if not clips or not available():
        return None
    queued = not _LOCK.acquire(blocking=False)
    if queued:
        t0 = time.time()
        while not _LOCK.acquire(timeout=2):  # log() raises if the job is stopped while waiting (lock not held → nothing to release)
            log("  ⏳ Queued: another batch is using the AI titler, waiting ({}s)…".format(int(time.time() - t0)), "queue")
    try:  # lock held from here: any exit (🛑 Stop included) releases it
        if queued:
            log("  ▶ AI titler is free, starting this batch", "queue")
        return _run(clips, log, timeout, prog or (lambda v: None), model)
    finally:
        _LOCK.release()


def _run(clips, log, timeout, prog, model="auto"):
    root =Path(__file__).resolve().parent.parent
    with tempfile.TemporaryDirectory() as tmp:
        inp, outp = Path(tmp) / "in.json", Path(tmp) / "out.json"
        inp.write_text(json.dumps(clips, ensure_ascii=False), "utf-8")
        global _proc
        tp = "/usr/sbin/taskpolicy"  # Lite: utility QoS → macOS, WindowServer and Safari get the GPU/CPU first
        pre = [tp, "-c", "utility"] if lite() and Path(tp).exists() else []
        import os
        env = dict(os.environ, ZAIMI_TITLER_MODEL=model if model in CHOICES else "auto")
        p = _proc = subprocess.Popen(pre + [sys.executable, "-m", "app.llm_titler", str(inp), str(outp)], cwd=root, env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        tail, model = [], "Qwen2.5"
        try:
            for line in p.stderr:
                line = line.strip()
                if line.startswith("MODEL "):
                    model = line[6:]
                    log("  Loaded {} (MLX, offline)".format(model))
                elif line.startswith("WARN "):
                    log("  " + line[5:300] + " → falling back to the next model")
                elif line == "LITE":
                    log("  ⚡ Lite Mode: GPU capped at {} GB, low priority, 2 frames/clip".format(GPU_CAP_GB))
                elif line == "LEARNED":
                    log("  🧠 Using what it learned from your Gallery edits")
                elif line.startswith("RESCUE_MODEL "):
                    _, m2, n = line.split()
                    log("  Collab: {} rescues {} clip(s) the main model missed".format(re.sub(r"-(Instruct|it|MLX)-.*$", "", m2), n))
                elif line.startswith("RESCUE "):
                    log("Rescue titler: {} clips".format(line[7:]), "llm")
                    k, n = map(int, line[7:].split("/"))
                    prog(0.8 + 0.2 * k / n)
                elif line.startswith("LLM "):
                    log("{} titler (MLX, offline): {} clips".format(re.sub(r"-(Instruct|it)-.*$", "", model), line[4:]), "llm")
                    k, n = map(int, line[4:].split("/"))
                    prog(0.8 * k / n)
                elif line:
                    tail = (tail + [line])[-5:]
            p.wait(timeout=timeout)
        except BaseException:
            p.kill()
            raise
        finally:
            _proc = None
            gc.collect()
        try:
            if p.returncode or not outp.exists():
                raise RuntimeError(tail[-1] if tail else "exit {}".format(p.returncode))
            res = json.loads(outp.read_text("utf-8"))
            if len(res) != len(clips):
                raise RuntimeError("got {} results for {} clips".format(len(res), len(clips)))
            return res
        except Exception as e:  # never break the batch: caller falls back to transcript titles
            log("  Local LLM titler failed ({}), using transcript fallback.".format(str(e)[:200]))
            return None


def kill():
    """🛑 Stop & Free RAM: terminate a running titler child (frees the model's RAM at once)."""
    p = _proc
    if p and p.poll() is None:
        p.kill()
        return 1
    return 0


if __name__ == "__main__":
    _worker(sys.argv[1], sys.argv[2])

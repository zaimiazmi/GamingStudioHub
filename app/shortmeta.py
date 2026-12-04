"""Auto title / description / pinned comment for each Short (offline templates, Zaimi style)."""
import re

from .highlights import KEYWORDS

GENERIC = {"zaimi", "aku", "korang", "roblox malaysia", "roblox"}
EXCLAIM = {"alamak": "ALAMAK", "tolong": "TOLONG", "lari": "LARI", "gila": "GILA", "seram": "SERAM", "mati": "MATI",
           "habis": "HABIS", "menyesal": "MENYESAL", "apa ni": "APA NI", "ya allah": "YA ALLAH", "celaka": "WEH"}
FOOTER = "📱 TikTok: @muhdzaimi143\n📸 Instagram: @gbzaimi"
TAGS = "#roblox #robloxmalaysia #zaimi #shorts"


def characters(context, text, source):
    hay = (text + " " + source).lower()
    names = [c.strip() for c in (context or "").split(",") if c.strip()]
    return [c for c in names if c.lower() not in GENERIC and c.lower() in hay]


def best_quote(text):
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()] or [text.strip()]
    hit = next((s for s in sents if any(k in s.lower() for k in KEYWORDS)), sents[0] if sents else "")
    return " ".join(hit.split()[:14])


def vibe_of(reason):
    m = re.match(r"\[([A-Z ]+)\]", reason or "")
    return m.group(1) if m else ""


def situation_title(sit, text):
    """Title straight from the detected on-screen situation + the spoken quote, so it matches what viewers see."""
    q = " ".join(best_quote(text).upper().rstrip(".!?, ").split()[:6])
    return "{} {}(Roblox Malaysia) #shorts #robloxmalaysia".format(sit["phrase"], "“{}” ".format(q) if q else "")


def title(text, chars, vibe=""):
    low = text.lower()
    who = chars[0].upper() if chars else ""
    q = " ".join(best_quote(text).upper().rstrip(".!?, ").split()[:7])
    exc = next((v for k, v in EXCLAIM.items() if k in low), "WEH")
    if vibe == "EPIC CLUTCH":
        q = re.sub(r"^AKHIRNYA\s*", "", q)
        body = "AKHIRNYA! AKU BERJAYA — {}!".format(q) if q else "AKHIRNYA! AKU BERJAYA MENANG!"
        return "{} (Roblox Malaysia) #shorts #robloxmalaysia".format(body)
    if vibe == "FUNNY FAIL":
        body = "{} — AKU MENYESAL SANGAT!".format(q) if q else "AKU MENYESAL SANGAT, KELAKAR GILA!"
        return "{}! {} (Roblox Malaysia) #shorts #robloxmalaysia".format("HABIS" if "habis" in low else "APA BENDA", body)
    if vibe == "STORY HOOK":
        body = "RUPANYA {}...".format(who or "INI") + " RAHSIA DIA TERBONGKAR!"
        return "{} (Roblox Malaysia) #shorts #robloxmalaysia".format(body)
    if who and ("lari" in low or "tolong" in low):
        body = "{} KEJAR AKU SAMPAI AKU TAK BOLEH LARI!".format(who)
    elif who:
        body = "{} MUNCUL TIBA-TIBA, AKU TERKEJUT!".format(who)
    else:
        body = (q + "!") if q else "MOMEN PALING GILA!"
    return "{}! {} (Roblox Malaysia) #shorts #robloxmalaysia".format(exc, body)


SUMMARY = {
    "EPIC CLUTCH": "Tengok macam mana {who} berjaya buat benda yang hampir mustahil — rare gila!",
    "FUNNY FAIL": "Momen paling kelakar bila {who} terus menyesal sekelip mata!",
    "STORY HOOK": "Ada rahsia di sebalik semua ni — {who} sendiri tak sangka rupanya macam ni!",
    "PANIC": "Tengok apa jadi bila {who} kena kejar — memang tak sangka langsung!",
}


def build_meta(n, start, dur, transcript, reason, game="", context="", source="", tags="", sit=None):
    chars = characters(context, transcript, source)
    quote = best_quote(transcript)
    vibe = vibe_of(reason)
    who = chars[0] if chars else "Zaimi"
    s1 = sit["ti"]["desc"] if sit and sit.get("ti") else SUMMARY.get(vibe, SUMMARY["PANIC"]).format(who=who)
    s2 = "" if sit and (sit.get("ti") or {}).get("full_desc") else "Dengar sendiri reaksi Zaimi: “{}”.".format(quote) if quote else "Tonton sampai habis, jangan terlepas!"
    ocr = ", ".join((sit or {}).get("ocr") or [])
    return ("# Clip {n:02d} — {src} {tag}\n\n- **Source start:** {s:.0f}s · **Length:** {d:.0f}s (≤59s)\n- **Why picked:** {why}\n{ocr}\n"
            "## Title\n{title}\n\n## Description\n{desc}\n\n"
            "## Pinned Comment\nNama Map: {game}\n\n## Transcript\n{tr}\n").format(
        n=n, src=source, tag="`[{}]`".format(vibe) if vibe else "", s=start, d=dur, why=(reason or "n/a") + (" · situation: {}".format(sit["slug"]) if sit and sit.get("slug") else ""),
        title=sit["ti"]["title"] if sit and sit.get("ti") else situation_title(sit, transcript) if sit else title(transcript, chars, vibe),
        desc=description(s1, s2), ocr="- **On-screen:** {}\n".format(ocr) if ocr else "",
        game=game or "[Game/Map Name]", tr=transcript or "_(no speech detected)_")


def description(s1, s2=""):
    """Description body: summary sentences + channel line + Zaimi socials + hashtags."""
    return "{}\n\nFull video on the channel 👆\n\n{}\n\n{}".format(" ".join(x for x in (s1, s2) if x), FOOTER, TAGS)


def rewrite(md, ti):
    """Swap only the ## Title and ## Description sections of an existing _meta.md (✨ Fix / Regenerate Metadata)."""
    md = re.sub(r"(^## Title\s*\n).*?(?=^## )", lambda m: m.group(1) + ti["title"] + "\n\n", md, count=1, flags=re.M | re.S)
    return re.sub(r"(^## Description\s*\n).*?(?=^## )", lambda m: m.group(1) + description(ti["desc"]) + "\n\n", md, count=1, flags=re.M | re.S)


def make(game, context, source):
    return lambda n, start, dur, transcript, reason, sit=None: build_meta(n, start, dur, transcript, reason, game, context, source, sit=sit)

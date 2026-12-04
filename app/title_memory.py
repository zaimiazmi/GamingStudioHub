"""Learn from Zaimi's edits: every Shorts title/description he copies from the Gallery is stored as his final version
(edited = the AI got it wrong, unchanged = approved). The titler shows the newest ones to the model as style examples.
100% offline, /data/title_learnings.json."""
import json
import re
import time

from .config import DATA

FILE = DATA / "title_learnings.json"
MAX = 500
SUFFIX_RE = re.compile(r"\s*\(Roblox Malaysia\).*$", re.I)


def load():
    try:
        return json.loads(FILE.read_text("utf-8"))
    except (OSError, ValueError):
        return []


def first_par(text):
    """Description without the socials footer: the 2 sentences before the first blank line."""
    return (text or "").strip().split("\n\n")[0].strip()


def hook(title):
    return SUFFIX_RE.sub("", (title or "").strip()).strip()


def record(clip, field, ai, mine, source="", transcript=""):
    """Store Zaimi's final title/desc for one clip (one row per clip, updated in place). → the row."""
    ai, mine = (hook(ai), hook(mine)) if field == "title" else (first_par(ai), first_par(mine))
    if not mine:
        return None
    rows = load()
    row = next((r for r in rows if r.get("clip") == clip), None)
    if not row:
        row = {"clip": clip, "source": source, "transcript": (transcript or "")[:400], "created": time.strftime("%Y-%m-%d %H:%M")}
        rows.insert(0, row)
    row.update({"ai_" + field: row.get("ai_" + field) or ai, field: mine, "updated": time.strftime("%Y-%m-%d %H:%M")})
    row["edited"] = any(row.get(f) and row.get("ai_" + f) and row[f] != row["ai_" + f] for f in ("title", "desc"))
    rows.sort(key=lambda r: r.get("updated", ""), reverse=True)
    FILE.write_text(json.dumps(rows[:MAX], indent=1, ensure_ascii=False), "utf-8")
    return row


def stats():
    rows = load()
    return {"total": len(rows), "edited": sum(1 for r in rows if r.get("edited")), "approved": sum(1 for r in rows if not r.get("edited"))}


def prompt_block(n_titles=12, n_fixes=5, n_desc=3):
    """Text added to the titler's system prompt: Zaimi's own final titles + AI→Zaimi corrections. '' when nothing learned yet."""
    rows = load()
    if not rows:
        return ""
    fixes = [r for r in rows if r.get("edited") and r.get("title") and r.get("ai_title") and r["title"] != r["ai_title"]][:n_fixes]
    titles = [r["title"] for r in rows if r.get("title")][:n_titles]
    descs = [r["desc"] for r in rows if r.get("desc")][:n_desc]
    out = ["\nLearned from Zaimi (his own final versions — copy this STYLE, tone and length, never the content):"]
    if titles:
        out.append("His titles: " + " | ".join(titles))
    if fixes:
        out.append("He corrected the AI like this:\n" + "\n".join("- AI: {} → Zaimi: {}".format(r["ai_title"], r["title"]) for r in fixes))
    if descs:
        out.append("His descriptions: " + " | ".join(descs))
    return "\n".join(out)

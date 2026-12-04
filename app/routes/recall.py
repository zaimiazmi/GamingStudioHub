"""Chat & Session Recall: offline vault of AI-conversation summaries + 1-click resume prompts (data/session_recall.json)."""
import re
from datetime import date

from flask import Blueprint, Response, jsonify, request

from ..config import DATA, ROOT
from ..store import err, load, new_id, now, save

bp = Blueprint("recall", __name__, url_prefix="/api/recall")
FILE = "session_recall.json"
TAGS = ["Claude Code", "Gemini Pro", "Editing", "Strategy"]
FIELDS = ("title", "tag", "date", "summary", "decisions", "next_steps", "prompt")


def items():
    d = load(FILE, [])
    return d if isinstance(d, list) else []


def clean(d, old=None):
    e = dict(old or {})
    for k in FIELDS:
        if k in d:
            e[k] = str(d[k] or "").strip()[:20000]
    e["tag"] = e.get("tag") if e.get("tag") in TAGS else "Claude Code"
    e["date"] = (e.get("date") or date.today().isoformat())[:10]
    if not e.get("title"):
        raise ValueError("Give the session a title")
    return e


def resume_prompt(e):
    parts = ["I'm continuing an earlier {} session about “{}” ({}). Please pick up exactly where we left off.".format(e["tag"], e["title"], e["date"]),
             "", "## Summary", e.get("summary") or "_(none)_"]
    if e.get("decisions"):
        parts += ["", "## Decisions already made (don't re-litigate)", e["decisions"]]
    if e.get("next_steps"):
        parts += ["", "## Next steps", e["next_steps"]]
    if e.get("prompt"):
        parts += ["", "## Prompt / notes to reuse", e["prompt"]]
    parts += ["", "Project: GamingStudioHub (Zaimi's YouTube production hub, 100% offline, Flask on 127.0.0.1:5050).",
              "First reply: confirm what you understood in 3 bullets, then ask what to do next."]
    return "\n".join(parts)


def latest_changelog():
    try:
        text = (DATA / "CHANGELOG.md").read_text("utf-8")
    except OSError:
        return "_(no changelog)_"
    blocks = re.split(r"(?m)^(?=## v)", text)
    return next((b.strip() for b in blocks if b.startswith("## v")), "_(no entries)_")


def context_md(e=None):
    read = lambda p: p.read_text("utf-8").strip() if p.is_file() else "_(missing)_"
    out = ["# GamingStudioHub — Full Studio Context", "",
           "_Exported {} from the Hub (Second Brain → Chat & Session Recall). Paste into a new Claude or Gemini chat to continue._".format(now()), "",
           "---", "", "## 1. Project rules (CLAUDE.md)", "", read(ROOT / "CLAUDE.md"), "",
           "---", "", "## 2. Channel learnings (data/learnings.md)", "", read(DATA / "learnings.md"), "",
           "---", "", "## 3. Latest release (data/CHANGELOG.md)", "", latest_changelog()]
    if e:
        out += ["", "---", "", "## 4. Session to resume: {} ({} · {})".format(e["title"], e["tag"], e["date"]), "", resume_prompt(e)]
    return "\n".join(out) + "\n"


@bp.get("")
def list_sessions():
    q, tag = (request.args.get("q") or "").lower().strip(), request.args.get("tag") or ""
    rows = [e for e in items() if (not tag or e.get("tag") == tag) and
            (not q or q in " ".join(str(e.get(k, "")) for k in FIELDS).lower())]
    rows.sort(key=lambda e: (e.get("date", ""), e.get("created", "")), reverse=True)
    return jsonify({"items": rows, "tags": TAGS, "total": len(items())})


@bp.post("")
def create():
    try:
        e = clean(request.get_json(force=True) or {})
    except ValueError as x:
        return err(str(x))
    e.update(id=new_id(), created=now(), updated=now())
    save(FILE, [e] + items())
    return jsonify(e)


@bp.put("/<sid>")
def update(sid):
    rows = items()
    old = next((x for x in rows if x["id"] == sid), None)
    if not old:
        return err("Not found", 404)
    try:
        e = clean(request.get_json(force=True) or {}, old)
    except ValueError as x:
        return err(str(x))
    e["updated"] = now()
    save(FILE, [e if x["id"] == sid else x for x in rows])
    return jsonify(e)


@bp.delete("/<sid>")
def delete(sid):
    save(FILE, [x for x in items() if x["id"] != sid])
    return jsonify({"ok": True})


@bp.get("/resume/<sid>")
def resume(sid):
    e = next((x for x in items() if x["id"] == sid), None)
    return jsonify({"text": resume_prompt(e)}) if e else err("Not found", 404)


@bp.get("/context")
def context():
    sid = request.args.get("id")
    e = next((x for x in items() if x["id"] == sid), None) if sid else None
    md = context_md(e)
    if request.args.get("download"):
        name = "zaimi-studio-context_{}{}.md".format(date.today().isoformat(), "_" + re.sub(r"[^\w\-]+", "-", e["title"].lower())[:40] if e else "")
        return Response(md, mimetype="text/markdown; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="{}"'.format(name)})
    return jsonify({"text": md})

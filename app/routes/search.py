"""Cmd+K global search & recall."""
from flask import Blueprint, jsonify, request

from ..config import BIBLES, SCRIPT_AREAS
from ..store import load

bp = Blueprint("search", __name__, url_prefix="/api")


def snippet(text, q, width=80):
    i = text.lower().find(q)
    s = max(0, i - 25) if i >= 0 else 0
    return ("…" if s else "") + text[s:s + width].replace("\n", " ")


@bp.get("/search")
def search():
    q = (request.args.get("q") or "").strip().lower()
    if len(q) < 2:
        return jsonify([])
    hits = []
    for p in load("projects.json"):
        blob = " ".join(str(p.get(k, "")) for k in ("title", "subject", "description", "notes", "tags"))
        if q in blob.lower():
            hits.append({"type": "project", "id": p["id"], "title": p["title"],
                         "sub": p["workspace"] + " · " + p["stage"], "snip": snippet(blob, q)})
    files = [("bible/" + n, path) for n, path in BIBLES.items()]
    for area, folder in SCRIPT_AREAS.items():
        files += [(area + "/" + f.name, f) for f in folder.glob("*.md")]
    for key, path in files:
        try:
            text = path.read_text("utf-8")
        except OSError:
            continue
        if q in key.lower() or q in text.lower():
            hits.append({"type": "script", "id": key, "title": key, "sub": "Script / Bible", "snip": snippet(text, q)})
    for c in load("notebook.json"):
        blob = " ".join(str(c.get(k, "")) for k in ("title", "text", "url", "tag"))
        if q in blob.lower():
            hits.append({"type": "note", "id": c["id"], "title": c.get("title") or c["type"],
                         "sub": "Notebook · " + c.get("tag", ""), "snip": snippet(blob, q)})
    for p in load("prompts.json"):
        if q in (p["title"] + " " + p["text"]).lower():
            hits.append({"type": "prompt", "id": p["id"], "title": p["title"],
                         "sub": "Prompt · " + p.get("category", ""), "snip": snippet(p["text"], q)})
    return jsonify(hits[:40])

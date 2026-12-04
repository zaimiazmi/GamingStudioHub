"""Tab 7: Second Brain. Daily check-ins, weekly YouTube targets, channel learnings (data/second_brain.json)."""
from datetime import date

from flask import Blueprint, jsonify, request

from ..config import DATA
from ..store import err, load, new_id, now, save

bp = Blueprint("brain", __name__, url_prefix="/api/brain")
FILE = "second_brain.json"
TARGETS = {"yt-long": ("YouTube: Long uploads", 2), "yt-shorts": ("YouTube: Shorts batches", 3),
           "yt-affiliate": ("YouTube: Affiliate milestones", 1)}
SEED = ["Cold open on the climax (4–5s): raw reaction + bass-drop, no music, no 'Hai semua' intro.",
        "Long target 8–15 min: cut walking/loading, keep every laugh and banter line.",
        "Shorts: hook in 2s, end on a cut scream or punchline so it loops.",
        "Thumbnail Rule of 3: Zaimi's extreme face + one big threat + 2–3 yellow/red words.",
        "(Roblox Malaysia) on gaming titles only, never on Affiliate/product titles."]


def week_key(d=None):
    y, w, _ = (d or date.today()).isocalendar()
    return "{}-W{:02d}".format(y, w)


def get():
    b = load(FILE, None) or {}
    b.setdefault("daily", [])
    b.setdefault("weeks", {})
    if "learnings" not in b:
        b["learnings"] = [{"id": new_id(), "text": t, "created": now()} for t in SEED]
    wk = b["weeks"].setdefault(week_key(), {})
    for wid, (_, default) in TARGETS.items():
        wk.setdefault(wid, {"target": default, "done": 0})
    for k in [k for k in wk if k not in TARGETS]:  # strictly YouTube workspaces
        wk.pop(k)
    return b


def put(b):
    save(FILE, b)
    lines = ["# Channel Learnings (Second Brain)", "", "_Auto-written by the dashboard. Read this before editing or scripting._", ""]
    (DATA / "learnings.md").write_text("\n".join(lines + ["- " + x["text"] for x in b["learnings"]]) + "\n", "utf-8")
    return jsonify(view(b))


def view(b):
    wk = week_key()
    return {"today": date.today().isoformat(), "week": wk, "labels": {k: v[0] for k, v in TARGETS.items()},
            "targets": b["weeks"][wk], "daily": sorted(b["daily"], key=lambda d: d["date"], reverse=True)[:14],
            "learnings": b["learnings"]}


@bp.get("")
def show():
    b = get()
    return put(b) if load(FILE, None) is None else jsonify(view(b))


@bp.put("/daily")
def daily():
    d = request.get_json(force=True) or {}
    day = (d.get("date") or date.today().isoformat())[:10]
    b = get()
    entry = next((x for x in b["daily"] if x["date"] == day), None)
    if entry is None:
        entry = {"date": day}
        b["daily"].append(entry)
    for k in ("recorded", "edited", "wins", "blockers", "notes"):
        entry[k] = str(d.get(k, entry.get(k, "")))[:4000]
    entry["updated"] = now()
    return put(b)


@bp.put("/targets/<wid>")
def targets(wid):
    if wid not in TARGETS:
        return err("Unknown YouTube workspace")
    d = request.get_json(force=True) or {}
    b = get()
    t = b["weeks"][week_key()][wid]
    try:
        for k in ("target", "done"):
            if k in d:
                t[k] = max(0, int(d[k]))
    except (TypeError, ValueError):
        return err("Numbers only")
    return put(b)


@bp.post("/learnings")
def add_learning():
    text = ((request.get_json(force=True) or {}).get("text") or "").strip()
    if not text:
        return err("Write the learning first")
    b = get()
    b["learnings"].append({"id": new_id(), "text": text[:500], "created": now()})
    return put(b)


@bp.delete("/learnings/<lid>")
def del_learning(lid):
    b = get()
    b["learnings"] = [x for x in b["learnings"] if x["id"] != lid]
    return put(b)

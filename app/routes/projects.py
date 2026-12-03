"""Pipeline (Kanban) projects + presets."""
import re
from datetime import date

from flask import Blueprint, jsonify, request

from ..config import BIBLES, SCRIPTS
from ..store import err, load, new_id, now, save

bp = Blueprint("projects", __name__, url_prefix="/api")
FIELDS = ("workspace", "title", "subject", "date", "script", "draft", "description", "tags", "notes", "qc")


def presets():
    return load("presets.json", {})


def workspace(wid):
    return next((w for w in presets().get("workspaces", []) if w["id"] == wid), None)


def find(pid):
    return next((x for x in load("projects.json") if x["id"] == pid), None)


def fill(template, p):
    subject, tags = p.get("subject", ""), p.get("tags") or []
    vals = {"title": p.get("title", ""), "subject": subject, "hook": p.get("title", ""),
            "subject_tag": re.sub(r"\W", "", subject.lower()), "year": date.today().year,
            "chapters": "", "affiliate_link": "", "product_link": "",
            "hashtags": " ".join("#" + re.sub(r"\W", "", t) for t in tags)}
    return re.sub(r"\{(\w+)\}", lambda m: str(vals.get(m.group(1), m.group(0))), template or "")


@bp.get("/presets")
def get_presets():
    return jsonify(presets())


@bp.get("/projects")
def list_projects():
    return jsonify(load("projects.json"))


@bp.post("/projects")
def create_project():
    d = request.get_json(force=True) or {}
    ws = workspace(d.get("workspace"))
    if not ws:
        return err("Pick a workspace")
    if not (d.get("title") or "").strip():
        return err("Title required")
    p = {k: d.get(k, "") for k in FIELDS}
    p.update(id=new_id(), stage="Idea", title=p["title"].strip(), qc=[False] * len(ws["qc"]),
             tags=d.get("tags") or list(ws.get("default_tags", [])), created=now(), updated=now())
    items = load("projects.json")
    items.append(p)
    save("projects.json", items)
    return jsonify(p)


@bp.put("/projects/<pid>")
def update_project(pid):
    d = request.get_json(force=True) or {}
    items = load("projects.json")
    p = next((x for x in items if x["id"] == pid), None)
    if not p:
        return err("Not found", 404)
    for k in FIELDS:
        if k in d:
            p[k] = d[k]
    stages = presets().get("stages", [])
    if "stage" in d:
        if d["stage"] not in stages:
            return err("Unknown stage")
        if d["stage"] == stages[-1] and not all(p.get("qc") or [False]):
            return err("QC Gate locked: complete all 5 checks before Published.")
        p["stage"] = d["stage"]
    if p["stage"] == stages[-1] and not all(p.get("qc") or [False]):
        p["stage"] = stages[-2]  # unticking QC drops it back to QC Gate
    p["updated"] = now()
    save("projects.json", items)
    return jsonify(p)


@bp.delete("/projects/<pid>")
def delete_project(pid):
    save("projects.json", [x for x in load("projects.json") if x["id"] != pid])
    return jsonify({"ok": True})


@bp.post("/projects/<pid>/generate")
def generate_meta(pid):
    p = find(pid)
    if not p:
        return err("Not found", 404)
    ws = workspace(p["workspace"]) or {}
    return jsonify({"title": fill(ws.get("title_template"), p),
                    "description": fill(ws.get("description_template"), p),
                    "tags": p.get("tags") or ws.get("default_tags", [])})


@bp.get("/projects/<pid>/context")
def full_context(pid):
    p = find(pid)
    if not p:
        return err("Not found", 404)
    ws = workspace(p["workspace"]) or {}
    qc, ticks = ws.get("qc", []), p.get("qc") or []
    lines = ["# Production Context: " + p["title"], "",
             "- **Workspace:** " + ws.get("label", p["workspace"]),
             "- **{}:** {}".format(ws.get("subject_label", "Subject"), p.get("subject", "")),
             "- **Stage:** " + p.get("stage", ""), "- **Target publish:** " + (p.get("date") or "—"),
             "- **Pipeline:** " + ws.get("pipeline_notes", ""), "",
             "## Title", p.get("title", ""), "",
             "## Description", p.get("description") or "_(empty)_", "",
             "## Tags", ", ".join(p.get("tags") or []), "",
             "## Notes", p.get("notes") or "_(none)_", "", "## QC Checklist"]
    lines += ["- [{}] {}".format("x" if i < len(ticks) and ticks[i] else " ", q) for i, q in enumerate(qc)]
    if p.get("script"):
        f = (SCRIPTS / p["script"]).resolve()
        if f.is_relative_to(SCRIPTS.resolve()) and f.exists():
            lines += ["", "## Script (" + p["script"] + ")", f.read_text("utf-8")]
    bible = BIBLES["prism_bible.md" if ws.get("group") == "PRISM+" else "youtube_bible.md"]
    if bible.exists():
        lines += ["", "## Brand Bible", bible.read_text("utf-8")]
    return jsonify({"text": "\n".join(lines)})

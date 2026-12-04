"""Header bar, settings, prompt vault, GitHub sync, native file picker."""
import re
import shutil
import subprocess
from datetime import datetime

from flask import Blueprint, jsonify, request

from ..config import DATA, ROOT, capcut_path, settings
from .. import media
from ..store import err, load, new_id, save

bp = Blueprint("system", __name__, url_prefix="/api")


@bp.get("/storage")
def storage():
    total, used, free = shutil.disk_usage("/")
    return jsonify({"free": free, "total": total, "used": used})


@bp.get("/settings")
def get_settings():
    return jsonify(settings())


@bp.put("/settings")
def put_settings():
    s = settings()
    for k, v in (request.get_json(force=True) or {}).items():
        if k in s:
            try:
                s[k] = type(s[k])(v) if isinstance(s[k], (int, float)) else v
            except ValueError:
                return err("Bad value for " + k)
    save("settings.json", s)
    return jsonify(s)


@bp.get("/prompts")
def list_prompts():
    return jsonify(load("prompts.json"))


@bp.post("/prompts")
def upsert_prompt():
    d = request.get_json(force=True) or {}
    if not d.get("title") or not d.get("text"):
        return err("Title and prompt text required")
    items = load("prompts.json")
    item = next((x for x in items if x["id"] == d.get("id")), None)
    if item is None:
        item = {"id": new_id()}
        items.append(item)
    item.update(title=d["title"], text=d["text"], category=d.get("category") or "Gemini Pro",
                workspace=d.get("workspace", ""))
    save("prompts.json", items)
    return jsonify(item)


@bp.delete("/prompts/<pid>")
def delete_prompt(pid):
    save("prompts.json", [x for x in load("prompts.json") if x["id"] != pid])
    return jsonify({"ok": True})


@bp.post("/pick-file")
def pick_file():
    kind = (request.get_json(force=True) or {}).get("kind", "video")
    t = '{"public.movie"}' if kind == "video" else '{"public.audio"}'
    raw = ROOT / "raw"
    raw.mkdir(exist_ok=True)
    loc = ' default location (POSIX file "{}")'.format(str(raw).replace('"', '\\"'))
    r = subprocess.run(["osascript", "-e", 'POSIX path of (choose file with prompt "Select a file" of type ' + t + loc + ")"],
                       capture_output=True, text=True, timeout=600)
    return jsonify({"path": r.stdout.strip() if r.returncode == 0 else None})


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=180)
    return r.returncode, (r.stdout + r.stderr).strip()


@bp.post("/sync")
def sync():
    try:
        git("--version")
    except OSError:
        return err("git not found")
    if git("--version")[0] != 0:
        return err("git unavailable — run: xcode-select --install")
    if not (ROOT / ".git").exists():
        git("init", "-b", "main")
    remote = settings().get("github_remote", "").strip()
    if remote and not git("remote")[1]:
        git("remote", "add", "origin", remote)
    git("add", "-A")
    code, out = git("commit", "-m", "Hub sync " + datetime.now().strftime("%Y-%m-%d %H:%M"))
    if code != 0 and "nothing to commit" not in out:
        return err("Commit failed: " + out[-300:])
    if not git("remote")[1]:
        return jsonify({"message": "Committed locally. Add your GitHub repo URL in Studio Settings to push."})
    code, out = git("push", "-u", "origin", "HEAD")
    return err("Push failed: " + out[-300:]) if code else jsonify({"message": "Synced to GitHub ✓"})


@bp.get("/health")
def health():
    t = media.tools()
    remote = git("remote", "get-url", "origin")
    return jsonify({"FFmpeg": t["ffmpeg"], "Faster-Whisper": t["whisper"],
                    "CapCut Drafts Path": capcut_path().is_dir(), "GitHub Sync": remote[0] == 0})


@bp.get("/changelog")
def changelog():
    try:
        text = (DATA / "CHANGELOG.md").read_text("utf-8")
    except OSError:
        text = "# Changelog\n\n_No entries yet._"
    m = re.search(r"^## (v[\d.]+)", text, re.M)
    code, log = git("log", "-5", "--pretty=format:%h\x1f%ad\x1f%s", "--date=short")
    commits = [dict(zip(("hash", "date", "subject"), l.split("\x1f"))) for l in log.splitlines()] if code == 0 else []
    return jsonify({"version": m.group(1) if m else "v1.0", "markdown": text, "commits": commits})


@bp.get("/manual")
def manual():
    """USER_MANUAL.md (repo root) for the 📘 User Manual modal."""
    try:
        return jsonify({"markdown": (ROOT / "USER_MANUAL.md").read_text("utf-8")})
    except OSError:
        return jsonify({"markdown": "# User Manual\n\n_USER_MANUAL.md not found in the GamingStudioHub folder._"})

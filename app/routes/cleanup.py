"""🧹 Storage & Cache (/api/cleanup): what the Hub keeps on disk (CapCut draft backups, Whisper transcript cache, thumbnails,
toolbox temp) with sizes; selected items or everything go to the macOS Trash in one 'Removed by Claude - <time>' folder.
Never a permanent delete; never touches source videos, exports, CapCut drafts or /data JSON."""
import shutil
import time
from pathlib import Path

from flask import Blueprint, jsonify, request

from ..archive import _to_trash, trash_log
from ..config import ROOT
from ..store import err, save

bp = Blueprint("cleanup", __name__, url_prefix="/api/cleanup")


def _groups():
    from .toolbox import WORK
    return [
        ("backups_capcut", "CapCut draft backups", ROOT / "backups" / "capcut", "Copies made before the Hub changed a draft. Safe to remove once the draft is OK."),
        ("backups_scripts", "Script backups", ROOT / "backups" / "scripts", "Old versions of your scripts."),
        ("transcripts", "Whisper transcript cache", ROOT / "data" / "transcript_cache", "Saves re-transcribing a video. Removing = next slice/draft of that video runs Whisper again."),
        ("thumbnails", "Thumbnail frames", ROOT / "exports" / "thumbnails", "Frames grabbed in the Gallery."),
        ("toolbox", "Toolbox temp files", Path(WORK), "Leftovers from Daily Toolbox runs."),
    ]


def _size(p):
    try:
        return p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    except OSError:
        return 0


@bp.get("")
def listing():
    out = []
    for gid, label, folder, note in _groups():
        items = []
        if folder.is_dir():
            for p in sorted(folder.iterdir(), key=lambda p: -p.stat().st_mtime):
                if not p.name.startswith("."):
                    items.append({"path": str(p), "name": p.name, "size": _size(p), "mtime": p.stat().st_mtime})
        out.append({"id": gid, "label": label, "note": note, "size": sum(i["size"] for i in items), "items": items})
    return jsonify({"groups": out, "total": sum(g["size"] for g in out)})


@bp.post("/trash")
def trash():
    d = request.get_json(force=True) or {}
    groups = {g[0]: g[2] for g in _groups()}
    if d.get("all"):
        paths = [p for f in groups.values() if f.is_dir() for p in f.iterdir() if not p.name.startswith(".")]
    else:
        paths = [Path(p) for p in d.get("paths") or []]
    allowed = [f.resolve() for f in groups.values()]
    paths = [p for p in paths if p.exists()]
    for p in paths:  # only items directly inside a known cache folder
        if p.resolve().parent not in allowed:
            return err("Refusing to touch {}".format(p))
    if not paths:
        return err("Nothing selected")
    when = time.strftime("%Y-%m-%d %H.%M.%S")
    box = ROOT / "exports" / "Removed by Claude - {}".format(when)
    entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "source": "🧹 Storage & Cache", "folder": box.name,
             "items": [p.name for p in paths], "status": "ok", "via": ""}
    freed = sum(_size(p) for p in paths)
    try:
        for p in paths:
            dest = box / p.resolve().parent.name
            dest.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(dest / p.name))
        entry["via"] = _to_trash(box)
    except Exception as e:
        entry.update(status="error", error="{} (items kept in {})".format(e, box.name))
        save("trash_log.json", ([entry] + trash_log())[:200])
        return err(entry["error"], 500)
    save("trash_log.json", ([entry] + trash_log())[:200])
    return jsonify({"ok": True, "moved": len(paths), "freed": freed, "folder": box.name})

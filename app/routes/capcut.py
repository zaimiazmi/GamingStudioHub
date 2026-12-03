"""CapCut drafts scanner + Time-Machine backups/restore.
RULE: the live draft is ALWAYS copied to /backups/capcut before any restore."""
import os
import shutil
import subprocess

from flask import Blueprint, jsonify, request

from ..config import BACKUPS_CAPCUT, ROOT, capcut_path
from ..store import err, plain_name, stamp

bp = Blueprint("capcut", __name__, url_prefix="/api/capcut")


def dir_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def draft_dir(name):
    name = plain_name(name)
    p = capcut_path() / name if name else None
    return p if p and p.is_dir() else None


def backup(src):
    BACKUPS_CAPCUT.mkdir(parents=True, exist_ok=True)
    dest = BACKUPS_CAPCUT / "{}__{}".format(src.name, stamp())
    shutil.copytree(src, dest, symlinks=True)
    return dest


@bp.get("/drafts")
def drafts():
    root = capcut_path()
    if not root.exists():
        return jsonify({"path": str(root), "exists": False, "drafts": []})
    out = [{"name": p.name, "mtime": p.stat().st_mtime, "size": dir_size(p),
            "backups": len(list(BACKUPS_CAPCUT.glob(p.name + "__*")))}
           for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")]
    out.sort(key=lambda d: d["mtime"], reverse=True)
    return jsonify({"path": str(root), "exists": True, "drafts": out})


@bp.post("/backup")
def backup_draft():
    src = draft_dir((request.get_json(force=True) or {}).get("name"))
    if not src:
        return err("Draft not found", 404)
    return jsonify({"ok": True, "backup": backup(src).name})


@bp.get("/backups")
def list_backups():
    out = []
    for b in sorted(BACKUPS_CAPCUT.glob("*__*"), reverse=True):
        if b.is_dir():
            draft, _, ts = b.name.rpartition("__")
            out.append({"id": b.name, "draft": draft, "stamp": ts})
    return jsonify(out)


@bp.post("/restore")
def restore():
    bid = plain_name((request.get_json(force=True) or {}).get("id"))
    src = BACKUPS_CAPCUT / bid if bid else None
    if not src or not src.is_dir() or "__" not in bid:
        return err("Backup not found", 404)
    root = capcut_path()
    if not root.exists():
        return err("CapCut drafts folder not found")
    target, safety = root / bid.rpartition("__")[0], None
    if target.exists():
        safety = backup(target).name  # safety copy of current state first
        shutil.rmtree(target)
    shutil.copytree(src, target, symlinks=True)
    return jsonify({"ok": True, "restored": target.name, "safety_backup": safety})


@bp.post("/open")
def open_folder():
    d = request.get_json(force=True) or {}
    named = {"capcut": capcut_path(), "backups": BACKUPS_CAPCUT, "exports": ROOT / "exports",
             "references": ROOT / "references", "sfx": ROOT / "assets" / "sfx"}
    p = draft_dir(d.get("draft")) if d.get("draft") else named.get(d.get("target"))
    if not p and d.get("draft"):
        p = capcut_path()  # draft not linked/found → open the drafts folder
    if not p or not p.exists():
        return err("Folder not found")
    subprocess.Popen(["open", str(p)])
    return jsonify({"ok": True})

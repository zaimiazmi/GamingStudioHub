"""Video Automation Lab: long rough-cut + batch Shorts slicer (background jobs)."""
import re
import threading
from pathlib import Path

from flask import Blueprint, jsonify, request

from .. import archive, longform, media
from ..config import EXPORTS_LONG, EXPORTS_SHORTS, VIDEO_EXT, settings
from ..store import err, new_id, stamp

bp = Blueprint("lab", __name__, url_prefix="/api/lab")
JOBS = {}


def valid_source(raw):
    p = Path((raw or "").strip()).expanduser()
    return p if p.is_file() and p.suffix.lower() in VIDEO_EXT else None


def start_job(kind, fn):
    jid = new_id()
    job = {"id": jid, "kind": kind, "status": "running", "log": [], "progress": 0, "outputs": [], "error": None}
    JOBS[jid] = job

    def target():
        try:
            job["outputs"] = fn(lambda m: job["log"].append(m), lambda v: job.update(progress=v))
            job["status"], job["progress"] = "done", 1
        except Exception as e:  # surfaced to the UI
            job["status"], job["error"] = "error", str(e)
    threading.Thread(target=target, daemon=True).start()
    return jid


def done(src, status, outputs):
    archive.mark(src, status)
    return outputs


@bp.get("/tools")
def get_tools():
    return jsonify(media.tools())


@bp.get("/job/<jid>")
def job(jid):
    return jsonify(JOBS.get(jid) or {"status": "error", "error": "Unknown job"})


@bp.post("/rough-cut")
def rough_cut():
    d = request.get_json(force=True) or {}
    src = valid_source(d.get("source"))
    t = media.tools()
    if not src:
        return err("Pick a valid .mp4/.mov/.m4v/.mkv file")
    if not (t["ffmpeg"] and t["ffprobe"]):
        return err("FFmpeg is not installed yet.")
    out = EXPORTS_LONG / "{}_roughcut_{}.mp4".format(re.sub(r"[^\w\-]", "_", src.stem)[:50], stamp())
    cfg = settings()
    return jsonify({"job": start_job("rough-cut", lambda log, prog: done(src, "rough_cut", media.rough_cut(src, out, cfg, log)))})


def meta_for(workspace_tags, title, game):
    tags = " ".join("#" + re.sub(r"\W", "", t) for t in workspace_tags)

    def build(n, start, dur, transcript, reason=""):
        hook = (transcript.strip().split(".")[0][:50] if transcript else "{} moment".format(game or "Gaming")).strip()
        return ("# Clip {n:02d} — {title}\n\n- **Source start:** {s:.0f}s · **Length:** {d:.0f}s (≤59s)\n- **Why picked:** {why}\n\n"
                "## Title\n{hook} 😳 #shorts\n\n## Description\n{hook}\n\nFull video on the channel 👆\n\n"
                "## Hashtags\n{tags} #shorts\n\n## Transcript\n{tr}\n").format(
            n=n, title=title, s=start, d=dur, hook=hook or "Watch this", tags=tags, why=reason or "n/a", tr=transcript or "_(subtitles off)_")
    return build


@bp.post("/shorts")
def shorts():
    d = request.get_json(force=True) or {}
    src = valid_source(d.get("source"))
    t = media.tools()
    if not src:
        return err("Pick a valid video file")
    if not (t["ffmpeg"] and t["ffprobe"]):
        return err("FFmpeg is not installed yet.")
    outdir = EXPORTS_SHORTS / "{}_{}".format(re.sub(r"[^\w\-]", "_", src.stem)[:40], stamp())
    outdir.mkdir(parents=True, exist_ok=True)
    cfg = settings()
    meta = meta_for(d.get("tags") or ["shorts", "gaming", "fyp"], src.stem, d.get("game", ""))
    return jsonify({"job": start_job("shorts", lambda log, prog: done(src, "shorts", media.slice_shorts(src, outdir, d, cfg, meta, log, prog))),
                    "folder": outdir.name})


@bp.post("/longform")
def longform_draft():
    d = request.get_json(force=True) or {}
    folder = Path((d.get("folder") or "").strip()).expanduser()
    t = media.tools()
    if not folder.is_dir():
        return err("Pick a valid raw folder")
    if not (t["ffmpeg"] and t["ffprobe"]):
        return err("FFmpeg is not installed yet.")
    cfg = settings()
    return jsonify({"job": start_job("longform", lambda log, prog: longform.run(folder, d, cfg, log, prog))})


@bp.get("/archive")
def archive_list():
    return jsonify(archive.items())


@bp.post("/archive/scan")
def archive_scan():
    folder = Path(((request.get_json(force=True) or {}).get("folder") or "").strip()).expanduser()
    if not folder.is_dir():
        return err("Pick a valid archive folder")
    archive.scan(folder)
    return jsonify(archive.items())


@bp.post("/archive/status")
def archive_status():
    d = request.get_json(force=True) or {}
    if d.get("remove"):
        archive.remove(d.get("path"))
    elif d.get("status") in archive.STATUSES:
        archive.mark(d.get("path"), d["status"])
    else:
        return err("Unknown status")
    return jsonify(archive.items())

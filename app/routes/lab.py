"""Video Automation Lab: long rough-cut + batch Shorts slicer (background jobs)."""
import re
import subprocess
import threading
import time
from pathlib import Path

from flask import Blueprint, jsonify, request

from .. import archive, longform, media, shortmeta
from ..config import EXPORTS_LONG, EXPORTS_SHORTS, VIDEO_EXT, settings
from ..store import err, new_id, stamp

bp = Blueprint("lab", __name__, url_prefix="/api/lab")
JOBS = {}


def valid_source(raw):
    p = Path((raw or "").strip()).expanduser()
    return p if p.is_file() and p.suffix.lower() in VIDEO_EXT else None


def _utility_qos():
    """⚡ Lite Mode: run this job thread (Whisper, OCR, tracker + the ffmpeg it spawns) at utility QoS + nice,
    so macOS, WindowServer and Safari stay smooth while a batch runs."""
    from ..llm_titler import lite
    if not lite():
        return
    try:
        import ctypes
        ctypes.CDLL("/usr/lib/libSystem.dylib").pthread_set_qos_class_self_np(0x11, 0)  # QOS_CLASS_UTILITY
    except Exception:
        pass


def start_job(kind, fn):
    jid = new_id()
    if not any(j["status"] == "running" for j in JOBS.values()):
        media.CANCEL.clear()
    job = {"id": jid, "kind": kind, "status": "running", "log": [], "progress": 0, "outputs": [], "error": None, "started": time.time(), "ended": None}
    JOBS[jid] = job
    live = {}

    def log(m, key=None):
        if job.get("cancel"):
            raise media.Cancelled("Stopped by user")  # key = rewrite that line in place (live progress) instead of appending
        if key in live:
            job["log"][live[key]] = m
        else:
            if key:
                live[key] = len(job["log"])
            job["log"].append(m)

    def target():
        _utility_qos()
        try:
            job["outputs"] = fn(log, lambda v: (job.get("cancel") and (_ for _ in ()).throw(media.Cancelled("Stopped by user")), job.update(progress=v)))
            job["status"], job["progress"] = "done", 1
        except Exception as e:  # surfaced to the UI
            job["status"], job["error"] = ("cancelled" if job.get("cancel") else "error"), str(e)
        finally:
            job["ended"] = time.time()
            if not any(j["status"] == "running" and j is not job for j in JOBS.values()):
                media.free_ram()  # idle → drop cached Whisper model + gc
    threading.Thread(target=target, daemon=True).start()
    return jid


@bp.post("/stop")
def stop_all():
    before = media.rss_mb()
    media.CANCEL.set()
    cancelled = 0
    for j in JOBS.values():
        if j["status"] == "running":
            j["cancel"] = True
            cancelled += 1
    killed = media.kill_children()
    time.sleep(1.5)  # let worker threads unwind
    models = media.free_ram()
    if not any(j["status"] == "running" for j in JOBS.values()):
        media.CANCEL.clear()
    after = media.rss_mb()
    return jsonify({"jobs": cancelled, "ffmpeg": killed, "models": models, "before_mb": round(before), "after_mb": round(after),
                    "freed_mb": max(0, round(before - after))})


def done(src, status, outputs):
    archive.mark(src, status)
    return outputs


@bp.get("/tools")
def get_tools():
    return jsonify(media.tools())


@bp.get("/jobs")
def jobs():
    """Top-bar job tray: running jobs + ones that ended in the last 3 min, with live RAM."""
    from .. import llm_titler
    now, rows = time.time(), []
    for j in JOBS.values():
        if j["status"] == "running" or now - (j["ended"] or now) < 180:
            line = next((m for m in reversed(j["log"]) if m.strip()), "")
            rows.append({"id": j["id"], "kind": j["kind"], "status": j["status"], "progress": j["progress"], "error": j["error"],
                         "elapsed": (j["ended"] or now) - j["started"], "line": line[:160], "queued": "⏳ Queued" in line})
    rows.sort(key=lambda r: (r["status"] != "running", -r["elapsed"]))
    return jsonify({"jobs": rows, "ram": {"free_gb": round(llm_titler.free_gb(), 1), "total_gb": round(llm_titler.total_gb(), 1),
                                          "hub_mb": round(media.rss_mb())}})


@bp.get("/job/<jid>")
def job(jid):
    j = JOBS.get(jid)
    if not j:
        return jsonify({"status": "error", "error": "Unknown job"})
    return jsonify(dict(j, elapsed=(j["ended"] or time.time()) - j["started"]))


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
    meta = shortmeta.make(d.get("game", ""), d.get("context", ""), src.stem)
    return jsonify({"job": start_job("shorts", lambda log, prog: done(src, "shorts", media.slice_shorts(src, outdir, d, cfg, meta, log, prog))),
                    "folder": outdir.name})


@bp.post("/longform")
def longform_draft():
    d = request.get_json(force=True) or {}
    folder = Path((d.get("folder") or "").strip()).expanduser()
    t = media.tools()
    if not (folder.is_dir() or (d.get("template") and folder.is_file())):
        return err("Pick a valid raw folder")
    if not (t["ffmpeg"] and t["ffprobe"]):
        return err("FFmpeg is not installed yet.")
    cfg = settings()
    if d.get("template"):  # 📐 Template mode: one new draft per raw file, built from Zaimi's own CapCut draft
        return jsonify({"job": start_job("longform", lambda log, prog: _template_run(folder, d, log, prog))})
    return jsonify({"job": start_job("longform", lambda log, prog: longform.run(folder, d, cfg, log, prog))})


def _template_run(path, d, log, prog):
    from .. import capcut_template
    groups = longform.group_parts(longform.list_raws(path.parent if path.is_file() else path))
    if path.is_file():  # one video picked: it and its other parts (p1 + p2…), if any
        groups = [g for g in groups if path in g] or [[path]]
    if not groups:
        raise RuntimeError("No .mp4/.mkv files there")
    out = []
    for i, g in enumerate(groups):
        log("━ {}/{} · {}".format(i + 1, len(groups), " + ".join(f.name for f in g)))
        out.append(capcut_template.build(d["template"], g if len(g) > 1 else g[0], log, **capcut_template.opts(d)))
        prog((i + 1) / len(groups))
    return out


@bp.route("/profanity", methods=["GET", "POST"])
def profanity_words():
    from .. import profanity
    if request.method == "POST":
        return jsonify({"words": profanity.set_words((request.get_json(force=True) or {}).get("words") or [])})
    return jsonify({"words": profanity.words()})


@bp.get("/aio")
def aio_get():
    from .. import aio_inbox
    from ..capcut_template import templates
    s = aio_inbox.state()
    items = sorted(({"path": k, **v} for k, v in s["items"].items()), key=lambda x: -x.get("at", 0))
    return jsonify(dict(s, items=items, templates=templates(), active=aio_inbox._template(s)))


@bp.post("/aio")
def aio_set():
    from .. import aio_inbox, capcut_template
    d = request.get_json(force=True) or {}
    if d.get("folder") and not Path(d["folder"]).expanduser().is_dir():
        return err("Folder not found (external drive plugged in?)")
    aio_inbox.configure(**{k: d.get(k) for k in ("folder", "enabled", "template") + capcut_template.OPTS if k in d})
    return aio_get()


@bp.post("/aio/build")
def aio_build():
    from .. import aio_inbox
    return jsonify({"ok": aio_inbox.build_now((request.get_json(force=True) or {}).get("path", ""))})


@bp.get("/templates")
def capcut_templates():
    from .. import capcut_template
    return jsonify({"templates": capcut_template.templates()})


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


@bp.get("/archive/exports")
def archive_exports():
    path = request.args.get("path", "")
    return jsonify([{"name": x.name, "folder": x.parent.name, "dir": x.is_dir()} for x in archive.exports(path)])


@bp.post("/archive/trash")
def archive_trash():
    path = (request.get_json(force=True) or {}).get("path", "")
    try:
        entry = archive.trash_exports(path)
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        return err("Move to Trash failed: {}".format(e))
    return jsonify({"entry": entry, "items": archive.items(), "log": archive.trash_log()[:20]})


@bp.get("/archive/trash-log")
def archive_trash_log():
    return jsonify(archive.trash_log()[:20])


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

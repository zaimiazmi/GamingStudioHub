"""Live Export Gallery & Publish Kit: list /exports clips with _meta.md + .srt, stream previews, grab frames, Trash."""
import re
from pathlib import Path

from flask import Blueprint, abort, jsonify, request, send_file

from .. import archive, media
from ..config import EXPORTS_LONG, EXPORTS_SHORTS
from ..store import err
from .lab import start_job

bp = Blueprint("gallery", __name__, url_prefix="/api/gallery")
EXPORTS = EXPORTS_LONG.parent
THUMBS = EXPORTS / "thumbnails"
SECTIONS = {"Title": "title", "Description": "description", "Pinned Comment": "pinned", "Transcript": "transcript"}


def safe(rel):
    """Resolve a repo-relative export path; refuse anything outside /exports."""
    p = (EXPORTS / (rel or "")).resolve()
    if not p.is_relative_to(EXPORTS.resolve()) or p == EXPORTS.resolve():
        abort(404)
    return p


def thumb_dir(rel):
    return THUMBS / re.sub(r"[^\w\-]", "_", str(Path(rel).with_suffix("")).replace("/", "__"))


def parse_meta(md):
    out = {v: "" for v in SECTIONS.values()}
    if md.is_file():
        parts = re.split(r"^## (Title|Description|Pinned Comment|Transcript)\s*$", md.read_text("utf-8"), flags=re.M)
        for head, body in zip(parts[1::2], parts[2::2]):
            out[SECTIONS[head]] = body.strip()
    return out


def srt_text(srt):
    if not srt.is_file():
        return ""
    lines = [l.strip() for l in srt.read_text("utf-8").splitlines()]
    return "\n".join(l for l in lines if l and not l.isdigit() and "-->" not in l)


def companions(video):
    """Files that belong to one clip: video + _meta.md + .srt (+ .cuts.md for rough-cuts)."""
    stem = video.with_suffix("")
    return [p for p in (video, Path(str(stem) + "_meta.md"), stem.with_suffix(".srt"), stem.with_suffix(".cuts.md")) if p.is_file()]


def card(video, kind):
    rel = video.relative_to(EXPORTS).as_posix()
    stem = video.with_suffix("")
    meta = parse_meta(Path(str(stem) + "_meta.md"))
    captions = srt_text(stem.with_suffix(".srt")) or meta["transcript"].replace("_(no speech detected)_", "")
    td = thumb_dir(rel)
    st = video.stat()
    return {"id": rel, "kind": kind, "name": video.name, "folder": video.parent.name, "size": st.st_size, "mtime": st.st_mtime,
            "meta": meta, "captions": captions,
            "thumbs": [p.relative_to(EXPORTS).as_posix() for p in sorted(td.glob("frame_*.jpg"))] if td.is_dir() else []}


@bp.get("")
def gallery():
    cards = []
    if EXPORTS_SHORTS.is_dir():
        cards += [card(v, "short") for v in EXPORTS_SHORTS.glob("*/*.mp4")]
    if EXPORTS_LONG.is_dir():
        cards += [card(v, "long") for v in EXPORTS_LONG.glob("*.mp4")]
    cards.sort(key=lambda c: c["mtime"], reverse=True)
    return jsonify(cards[:80])


@bp.get("/file/<path:rel>")
def file(rel):
    p = safe(rel)
    if not p.is_file() or p.suffix.lower() not in (".mp4", ".jpg"):
        abort(404)
    return send_file(p, conditional=True, max_age=0)  # Range requests -> seekable <video>


@bp.post("/frames")
def frames():
    rel = (request.get_json(force=True) or {}).get("id", "")
    video = safe(rel)
    if not video.is_file() or video.suffix.lower() != ".mp4":
        return err("Clip not found")
    if not media.tools()["ffmpeg"]:
        return err("FFmpeg is not installed yet.")
    return jsonify({"job": start_job("frames", lambda log, prog: media.grab_frames(video, thumb_dir(rel), 5, log))})


@bp.post("/trash")
def trash():
    rel = (request.get_json(force=True) or {}).get("id", "")
    video = safe(rel)
    if not video.is_file():
        return err("Clip not found")
    paths = companions(video) + ([thumb_dir(rel)] if thumb_dir(rel).is_dir() else [])
    try:
        entry = archive.trash_into_folder(paths, rel)
    except (ValueError, OSError) as e:
        return err("Move to Trash failed: {}".format(e))
    folder = video.parent
    if folder.parent == EXPORTS_SHORTS and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()  # empty batch folder left behind
    return jsonify({"entry": entry})

"""Live Export Gallery & Publish Kit: list /exports clips with _meta.md + .srt, stream previews, grab frames, Trash."""
import re
from pathlib import Path

from flask import Blueprint, abort, jsonify, request, send_file

from .. import archive, malay_titler, media, shortmeta, title_memory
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


NAME = re.compile(r"^(\d{2})_(.+)_(\d{2}m\d{2}s)$")


def clip_context(video):
    """Rebuild the titler input of an exported Short from its _meta.md (+ .srt)."""
    stem = video.with_suffix("")
    md = Path(str(stem) + "_meta.md")
    text = md.read_text("utf-8") if md.is_file() else ""
    meta = parse_meta(md)
    head = re.search(r"^# Clip \d+ — (.*?)(?: `\[.*\]`)?\s*$", text, re.M)
    why = re.search(r"\*\*Why picked:\*\* (.*)$", text, re.M)
    ocr = re.search(r"\*\*On-screen:\*\* (.*)$", text, re.M)
    game = re.sub(r"^Nama Map:\s*|\[Game/Map Name\]", "", meta["pinned"]).strip()
    tr = meta["transcript"].replace("_(no speech detected)_", "") or srt_text(stem.with_suffix(".srt")).replace("\n", " ")
    return md, text, {"transcript": tr, "ocr": [x.strip() for x in ocr.group(1).split(",")] if ocr else [],
                      "reason": why.group(1) if why else "", "source": head.group(1) if head else video.parent.name, "game": game,
                      "video": str(video)}


def regen(videos, log, prog):
    """✨ Fix / Regenerate Metadata: new title, description and ZAIMI_ slug for already-rendered Shorts (no re-render)."""
    ctx = [clip_context(v) for v in videos]
    tis = [malay_titler.analyze(c["transcript"], {"ocr": c["ocr"]}, c["reason"], 0, 30) for _, _, c in ctx]
    malay_titler.refine(tis, [c for _, _, c in ctx], log, lambda v: prog(0.9 * v))  # titler = 0–90%, renames = 90–100%
    out = []
    for i, (v, (md, text, _), ti) in enumerate(zip(videos, ctx, tis)):
        if md.is_file():
            md.write_text(shortmeta.rewrite(text, ti), "utf-8")
        m = NAME.match(v.stem)
        new = "{}_{}_{}".format(m.group(1), ti["slug"], m.group(3)) if m else v.stem
        if new != v.stem and not (v.parent / (new + ".mp4")).exists():
            old_rel = v.relative_to(EXPORTS).as_posix()
            for p in companions(v):
                p.rename(p.parent / (new + p.name[len(v.stem):]))
            td = thumb_dir(old_rel)
            if td.is_dir():
                td.rename(thumb_dir((v.parent / (new + ".mp4")).relative_to(EXPORTS).as_posix()))
            log("{} → {}".format(v.stem, new))
        else:
            log("{} · title updated".format(v.stem))
        log("  {}".format(ti["title"]))
        out.append(new + ".mp4")
        prog(0.9 + 0.1 * (i + 1) / len(videos))
    return out


@bp.post("/regen")
def regen_meta():
    d = request.get_json(force=True) or {}
    video = safe(d.get("id", ""))
    if not video.is_file() or video.parent.parent != EXPORTS_SHORTS:
        return err("Only Shorts have _meta.md to regenerate")
    videos = sorted(video.parent.glob("*.mp4")) if d.get("batch") else [video]
    return jsonify({"job": start_job("regen", lambda log, prog: regen(videos, log, prog))})


@bp.post("/learn")
def learn():
    """🧠 Learn from my edits: a copied Short title/description = Zaimi's final version → saved to _meta.md + title_learnings.json."""
    d = request.get_json(force=True) or {}
    video = safe(d.get("id", ""))
    field = {"title": "title", "description": "desc"}.get(d.get("field"))
    text = (d.get("text") or "").strip()
    if not video.is_file() or video.parent.parent != EXPORTS_SHORTS or not field or not text:
        return jsonify({"learned": False})
    md = Path(str(video.with_suffix("")) + "_meta.md")
    meta = parse_meta(md)
    ai = meta["title" if field == "title" else "description"]
    if md.is_file() and text != ai:  # keep his edit on disk so the Gallery shows it next time
        head = "Title" if field == "title" else "Description"
        body = md.read_text("utf-8")
        body = re.sub(r"(^## " + head + r"\s*\n)(.*?)(?=^## |\Z)", lambda m: m.group(1) + text + "\n\n", body, count=1, flags=re.S | re.M)
        md.write_text(body, "utf-8")
    ctx = clip_context(video)[2]
    row = title_memory.record(video.parent.name + "/" + re.sub(r"^\d{2}_|_\d{2}m\d{2}s$", "", video.stem), field, ai, text, ctx["source"], ctx["transcript"])
    return jsonify({"learned": bool(row), "edited": bool(row and row.get("edited")), "stats": title_memory.stats()})


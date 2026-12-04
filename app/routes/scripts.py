"""Script & Bible Studio with timestamped version snapshots.
Keys: "youtube/<n>.md", "prism/<n>.md", "bible/<youtube|prism>_bible.md"."""
from flask import Blueprint, jsonify, request

from ..config import BACKUPS_SCRIPTS, BIBLES, SCRIPT_AREAS
from ..store import err, plain_name, safe_name, stamp

bp = Blueprint("scripts", __name__, url_prefix="/api/scripts")


def resolve(key):
    area, _, name = (key or "").partition("/")
    if area == "bible":
        return BIBLES.get(name)
    name = safe_name(name, ".md")
    if area not in SCRIPT_AREAS or not name:
        return None
    return SCRIPT_AREAS[area] / name


def prefix(key):
    return key.replace("/", "__").replace(".md", "") + "__"


def snapshot(key, content):
    BACKUPS_SCRIPTS.mkdir(parents=True, exist_ok=True)
    (BACKUPS_SCRIPTS / (prefix(key) + stamp() + ".md")).write_text(content, "utf-8")


@bp.get("")
def list_all():
    out = {"bible": [{"key": "bible/" + n, "name": n} for n in BIBLES]}
    for area, folder in SCRIPT_AREAS.items():
        files = sorted(folder.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        out[area] = [{"key": area + "/" + f.name, "name": f.name} for f in files]
    return jsonify(out)


@bp.get("/file")
def read_file():
    key = request.args.get("key", "")
    p = resolve(key)
    if not p or not p.exists():
        return err("Not found", 404)
    return jsonify({"key": key, "content": p.read_text("utf-8")})


@bp.put("/file")
def write_file():
    d = request.get_json(force=True) or {}
    key, p = d.get("key", ""), resolve(d.get("key", ""))
    if not p:
        return err("Invalid file name")
    if d.get("create") and p.exists():
        return err("File already exists")
    if p.suffix == ".json":
        try:
            import json
            if not isinstance(json.loads(d.get("content", "")), dict):
                raise ValueError("must be a { \"key\": \"value\" } object")
        except ValueError as e:
            return err("Not saved — invalid JSON: {}".format(e))
    p.write_text(d.get("content", ""), "utf-8")
    snapshot(key, d.get("content", ""))
    return jsonify({"ok": True, "key": "{}/{}".format(key.split("/")[0], p.name)})


@bp.delete("/file")
def delete_file():
    key = request.args.get("key", "")
    p = resolve(key)
    if not p or key.startswith("bible/") or not p.exists():
        return err("Cannot delete")
    snapshot(key, p.read_text("utf-8"))  # recall copy kept
    p.unlink()
    return jsonify({"ok": True})


@bp.get("/versions")
def versions():
    key = request.args.get("key", "")
    if not resolve(key):
        return err("Invalid file")
    snaps = sorted(BACKUPS_SCRIPTS.glob(prefix(key) + "*.md"), reverse=True)[:100]
    return jsonify([{"id": s.name, "stamp": s.stem.rsplit("__", 1)[-1], "size": s.stat().st_size} for s in snaps])


@bp.get("/version")
def read_version():
    vid = plain_name(request.args.get("id", ""))
    p = BACKUPS_SCRIPTS / vid if vid else None
    if not p or not p.exists():
        return err("Not found", 404)
    return jsonify({"content": p.read_text("utf-8")})

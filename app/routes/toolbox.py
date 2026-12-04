"""Daily Toolbox API: run offline file tools, prefs (pinned) and usage-based personalization (data/toolbox_prefs.json)."""
import json
import shutil
import tempfile
import time
import uuid
import zipfile
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file
from werkzeug.utils import secure_filename

from ..store import err, load, now, save
from ..toolbox import TOOLS, kind_of

bp = Blueprint("toolbox", __name__, url_prefix="/api/toolbox")
WORK = Path(tempfile.gettempdir()) / "zaimi-toolbox"
PREFS = "toolbox_prefs.json"


def prefs():
    d = load(PREFS, None) or {}
    for k, v in (("pinned", []), ("recent", []), ("counts", {}), ("last_params", {}), ("by_type", {}), ("last_used", {}), ("hours", {}), ("modes", {})):
        d.setdefault(k, v)
    return d


def cleanup():
    WORK.mkdir(parents=True, exist_ok=True)
    for d in WORK.iterdir():
        if d.is_dir() and time.time() - d.stat().st_mtime > 3 * 3600:
            shutil.rmtree(d, ignore_errors=True)


@bp.get("/tools")
def tools():
    return jsonify([{k: v for k, v in t.items() if k != "fn"} for t in TOOLS.values()])


@bp.get("/prefs")
def get_prefs():
    return jsonify(prefs())


@bp.put("/pin/<tid>")
def pin(tid):
    d = prefs()
    d["pinned"] = [x for x in d["pinned"] if x != tid] if tid in d["pinned"] else d["pinned"] + [tid]
    save(PREFS, d)
    return jsonify(d)


@bp.post("/usage")
def usage():
    """Record a run (client or server tool): counts, recency, last options, and which tool you use per file type."""
    b = request.get_json(force=True) or {}
    tid = str(b.get("tool") or "")[:60]
    if not tid:
        return err("tool required")
    d = prefs()
    d["counts"][tid] = d["counts"].get(tid, 0) + 1
    d["last_used"][tid] = now()
    d["recent"] = ([tid] + [x for x in d["recent"] if x != tid])[:12]
    h = str(time.localtime().tm_hour)
    d["hours"].setdefault(tid, {})
    d["hours"][tid][h] = d["hours"][tid].get(h, 0) + 1
    if b.get("mode") in ("studio", "toolbox"):
        d["modes"][b["mode"]] = d["modes"].get(b["mode"], 0) + 1
    if isinstance(b.get("params"), dict):
        d["last_params"][tid] = {k: v for k, v in b["params"].items() if isinstance(v, (str, int, float, bool)) and len(str(v)) <= 2000}
    ftype = b.get("ftype")
    if ftype:
        d["by_type"].setdefault(ftype, {})
        d["by_type"][ftype][tid] = d["by_type"][ftype].get(tid, 0) + 1
    save(PREFS, d)
    return jsonify(d)


@bp.post("/run/<tid>")
def run(tid):
    t = TOOLS.get(tid)
    if not t:
        return err("Unknown tool", 404)
    try:
        params = json.loads(request.form.get("params") or "{}")
    except ValueError:
        return err("Bad options")
    uploads = request.files.getlist("files")
    if len(uploads) < t["min_files"]:
        return err("Add a file first")
    cleanup()
    job = WORK / uuid.uuid4().hex[:10]
    (job / "in").mkdir(parents=True)
    out = job / "out"
    out.mkdir()
    files = []
    for i, u in enumerate(uploads):
        name = secure_filename(u.filename or "") or "file_{}".format(i)
        dest = job / "in" / name
        if dest.exists():
            dest = dest.with_name("{}_{}{}".format(dest.stem, i, dest.suffix))
        u.save(dest)
        files.append(dest)
    if not t["multi"]:
        files = files[:1]
    t0 = time.time()
    try:
        result = t["fn"](files, params, out)
    except Exception as e:  # tool errors are shown to the user
        return err("{}: {}".format(t["name"], str(e)[-400:]))
    secs = round(time.time() - t0, 1)
    if isinstance(result, dict):
        return jsonify({"json": result, "seconds": secs})
    result = [Path(r) for r in result if Path(r).is_file()]
    if not result:
        return err("No output was produced")
    if len(result) == 1 and not t["force_zip"]:
        f = result[0]
    else:
        f = job / "{}_{}.zip".format(tid, len(result))
        with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
            for r in result:
                z.write(r, r.relative_to(out).as_posix())
    in_size = sum(x.stat().st_size for x in files)
    resp = send_file(f, as_attachment=True, download_name=f.name, max_age=0)
    resp.headers["X-Tool-Info"] = json.dumps({"seconds": secs, "files": len(result), "in_bytes": in_size, "out_bytes": f.stat().st_size,
                                              "kind": kind_of(f)})
    return resp

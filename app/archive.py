"""100+ archive batch queue: status tracking only (data/archive_tracker.json)."""
import re
import shutil
import subprocess
import time
from pathlib import Path

from .config import EXPORTS_LONG, EXPORTS_SHORTS, VIDEO_EXT
from .store import load, save

FILE = "archive_tracker.json"
STATUSES = ("pending", "rough_cut", "shorts")


def _load():
    d = load(FILE, default={})
    return d if isinstance(d, dict) else {}


def scan(folder):
    """Add every video under folder as Pending (existing entries keep their status)."""
    d = _load()
    for p in sorted(Path(folder).rglob("*")):
        if p.suffix.lower() in VIDEO_EXT and not p.name.startswith("."):
            d.setdefault(str(p), "pending")
    save(FILE, d)
    return d


def items():
    d = _load()
    return [{"path": k, "name": Path(k).name, "status": v, "exists": Path(k).is_file()} for k, v in sorted(d.items())]


def mark(path, status):
    """Set status for a tracked file (no-op if it isn't in the queue)."""
    d = _load()
    if str(path) in d and status in STATUSES:
        d[str(path)] = status
        save(FILE, d)


def remove(path):
    d = _load()
    d.pop(str(path), None)
    save(FILE, d)


STAMP = r"\d{8}-\d{6}"


def exports(path):
    """Export files/folders the Lab made from this source (same naming as routes/lab.py). Only paths inside /exports."""
    stem = re.sub(r"[^\w\-]", "_", Path(path).stem)
    long_re = re.compile(r"^{}_roughcut_{}\.mp4$".format(re.escape(stem[:50]), STAMP))
    short_re = re.compile(r"^{}_{}$".format(re.escape(stem[:40]), STAMP))
    found = [p for p in EXPORTS_LONG.glob("*.mp4") if long_re.match(p.name)] if EXPORTS_LONG.is_dir() else []
    found += [p for p in EXPORTS_SHORTS.iterdir() if p.is_dir() and short_re.match(p.name)] if EXPORTS_SHORTS.is_dir() else []
    src = Path(path).resolve()
    roots = (EXPORTS_LONG.resolve(), EXPORTS_SHORTS.resolve())
    return sorted(p for p in found if p.resolve() != src and any(p.resolve().is_relative_to(r) for r in roots))


def _to_trash(p):
    """Finder delete (keeps 'Put Back'); fall back to moving into ~/.Trash. Never deletes permanently."""
    script = 'tell application "Finder" to delete (POSIX file "{}" as alias)'.format(str(p).replace("\\", "\\\\").replace('"', '\\"'))
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=60)
    if r.returncode == 0 and not p.exists():
        return "Finder"
    trash = Path.home() / ".Trash"
    dest = trash / p.name
    if dest.exists():
        dest = trash / "{} {}{}".format(p.stem, time.strftime("%H.%M.%S"), p.suffix)
    shutil.move(str(p), str(dest))
    return "~/.Trash"


LOG = "trash_log.json"


def trash_log():
    d = load(LOG, default=[])
    return d if isinstance(d, list) else []


def trash_exports(path):
    """Gather this source's exports into 'Removed by Claude - <date time>' (inside /exports), then move that one folder
    to the macOS Trash and log it. The source file itself is never touched."""
    if str(path) not in _load():
        raise ValueError("Not in the archive queue")
    found = exports(path)
    if not found:
        raise ValueError("No exports found for this file")
    when = time.strftime("%Y-%m-%d %H.%M.%S")
    box = EXPORTS_LONG.parent / "Removed by Claude - {}".format(when)
    entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "source": Path(path).name, "folder": box.name,
             "items": ["{}/{}".format(p.parent.name, p.name) for p in found], "status": "ok", "via": ""}
    try:
        for p in found:
            (box / p.parent.name).mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(box / p.parent.name / p.name))
        entry["via"] = _to_trash(box)
    except Exception as e:
        entry.update(status="error", via="", error="{} (items kept in exports/{})".format(e, box.name))
        raise
    finally:
        save(LOG, ([entry] + trash_log())[:200])
    return entry

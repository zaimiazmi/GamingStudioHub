"""100+ archive batch queue: status tracking only (data/archive_tracker.json)."""
import re
import shutil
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
    """Move into the user's macOS Trash (~/.Trash), never a permanent delete. Finder's AppleScript delete is not used:
    on iCloud-synced Documents it can hang or offer an immediate (permanent) delete dialog."""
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


def trash_into_folder(paths, source):
    """Gather paths (all inside /exports) into 'Removed by Claude - <date time>', move that one folder to the macOS
    Trash, and log it. Sub-paths keep their place relative to /exports. Never deletes permanently."""
    root = EXPORTS_LONG.parent.resolve()
    paths = [Path(p) for p in paths if Path(p).exists()]
    if not paths:
        raise ValueError("Nothing to move")
    for p in paths:
        if not p.resolve().is_relative_to(root) or p.resolve() == root:
            raise ValueError("Refusing to touch a path outside /exports: {}".format(p))
    when = time.strftime("%Y-%m-%d %H.%M.%S")
    box = root / "Removed by Claude - {}".format(when)
    rels = [p.resolve().relative_to(root) for p in paths]
    entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "source": source, "folder": box.name,
             "items": [r.as_posix() for r in rels], "status": "ok", "via": ""}
    try:
        for p, rel in zip(paths, rels):
            (box / rel.parent).mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(box / rel))
        entry["via"] = _to_trash(box)
    except Exception as e:
        entry.update(status="error", via="", error="{} (items kept in exports/{})".format(e, box.name))
        raise
    finally:
        save(LOG, ([entry] + trash_log())[:200])
    return entry


def trash_exports(path):
    """Archive Queue: move this source's Lab exports to Trash. The source file itself is never touched."""
    if str(path) not in _load():
        raise ValueError("Not in the archive queue")
    found = exports(path)
    if not found:
        raise ValueError("No exports found for this file")
    return trash_into_folder(found, Path(path).name)

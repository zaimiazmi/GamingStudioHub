"""100+ archive batch queue: status tracking only (data/archive_tracker.json)."""
from pathlib import Path

from .config import VIDEO_EXT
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

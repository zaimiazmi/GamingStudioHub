"""Tiny JSON store + helpers."""
import json
import re
import threading
import uuid
from datetime import datetime

from flask import jsonify

from .config import DATA

_lock = threading.Lock()


def load(name, default=None):
    try:
        return json.loads((DATA / name).read_text("utf-8"))
    except (OSError, ValueError):
        return [] if default is None else default


def save(name, data):
    with _lock:
        tmp = DATA / (name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), "utf-8")
        tmp.replace(DATA / name)


def new_id():
    return uuid.uuid4().hex[:8]


def now():
    return datetime.now().isoformat(timespec="seconds")


def stamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def safe_name(name, ext=None):
    """Strip paths; allow letters, digits, space, - _ . only."""
    name = re.sub(r"[^\w\- .]", "", (name or "").split("/")[-1]).strip()
    if not name or name.startswith("."):
        return None
    if ext and not name.lower().endswith(ext):
        name += ext
    return name


def err(msg, code=400):
    return jsonify({"error": msg}), code


def plain_name(name):
    """Basename only, no hidden files — keeps original characters (for CapCut names)."""
    name = (name or "").replace("\\", "/").split("/")[-1]
    return name if name and not name.startswith(".") else None


def plain_name(name):
    """Basename only, no hidden files (keeps original characters, for CapCut names)."""
    name = (name or "").replace("\\", "/").split("/")[-1]
    return name if name and not name.startswith(".") else None

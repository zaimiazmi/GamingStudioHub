"""Daily Toolbox: offline file tools (images, PDF, media, business). Each tool = registry entry + fn(files, params, out).

fn returns a list of output Paths (1 file -> download, several -> ZIP) or a dict (shown as JSON).
"""
import re

TOOLS = {}
EXT = {"image": {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".gif", ".bmp", ".tif", ".tiff"},
       "pdf": {".pdf"}, "video": {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"},
       "audio": {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac", ".opus"}}


def tool(id, cat, name, desc, accept=(), params=(), multi=False, min_files=1, force_zip=False):
    def deco(fn):
        TOOLS[id] = {"id": id, "cat": cat, "name": name, "desc": desc, "accept": list(accept), "params": list(params),
                     "multi": multi, "min_files": min_files, "force_zip": force_zip, "fn": fn, "server": True}
        return fn
    return deco


def P(name, label, type="text", default="", options=None, help=""):
    return {"name": name, "label": label, "type": type, "default": default, "options": options or [], "help": help}


def num(p, k, default, lo=None, hi=None, cast=float):
    try:
        v = cast(p.get(k, default))
    except (TypeError, ValueError):
        v = cast(default)
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


def pages(spec, total):
    """'1-3,5,8-' -> [0,1,2,4,7..] (0-based, in order, validated)."""
    out = []
    for part in re.split(r"[,\s]+", (spec or "").strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d*)-(\d*)", part)
        a, b = (int(m.group(1) or 1), int(m.group(2) or total)) if m else (int(part), int(part))
        if not (1 <= a <= total and 1 <= b <= total):
            raise ValueError("Page {} is outside 1–{}".format(part, total))
        out += list(range(a - 1, b)) if a <= b else list(range(a - 1, b - 2, -1))
    if not out:
        raise ValueError("Enter pages, e.g. 1-3,5")
    return out


def kind_of(path):
    s = str(path).lower()
    return next((k for k, exts in EXT.items() if any(s.endswith(e) for e in exts)), "other")


from . import images, pdf, av, business  # noqa: E402,F401  (register tools)

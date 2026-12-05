"""📥 AIO Inbox: Zaimi drops raw videos into one folder (Desktop or an external drive); the Hub turns each NEW video into a
CapCut draft built from his "AIO Draft" template (capcut_template.build), one at a time, while the Hub is running.

- Files already in the folder when it is set are marked "existing" (never auto-built; 🔨 Build now does it on request).
- A new file is built only once its size stopped changing for a minute (still copying from OBS / the drive → wait).
- Waits while any other Lab job runs (RAM). Source videos are never touched. State → /data/aio_inbox.json.
"""
import threading
import time
from pathlib import Path

from . import longform
from .store import load, save

FILE = "aio_inbox.json"
POLL = 30          # seconds between folder checks
SETTLE = 60        # a file must be unchanged this long before it is built
DEFAULTS = {"folder": "", "enabled": False, "template": "AIO Draft", "mode": "basic", "target_min": 0, "gap": 1.5, "pad": 0.5,
            "mic_db": 9, "zoom": False, "bgm": True, "stickers": True, "kasar": "off", "sfx": "off", "fill": True, "coldopen": False, "popups": False, "retake": "off", "introoutro": True, "items": {}}
KEYS = ("folder", "enabled", "template", "mode", "target_min", "gap", "pad", "mic_db", "zoom", "bgm", "stickers", "kasar", "sfx", "fill", "coldopen", "popups", "retake", "introoutro")
_lock = threading.Lock()
_started = False


def state():
    s = dict(DEFAULTS, **load(FILE, {}))
    s["items"] = s.get("items") or {}
    return s


def _save(s):
    save(FILE, s)


def configure(**kw):
    """Update settings. A new folder: every video already in it is marked 'existing' (only new arrivals are auto-built)."""
    with _lock:
        s = state()
        new_folder = "folder" in kw and str(Path(kw["folder"]).expanduser()) != s["folder"]
        for k in KEYS:
            if k in kw and kw[k] is not None:
                s[k] = str(Path(kw[k]).expanduser()) if k == "folder" and kw[k] else kw[k]
        if new_folder:
            s["items"] = {}
            f = Path(s["folder"])
            if f.is_dir():
                for p in longform.list_raws(f):
                    s["items"][str(p)] = {"name": p.name, "status": "existing", "size": p.stat().st_size, "at": time.time()}
        _save(s)
        return s


PART_WAIT = 600    # a lone "p1" waits 10 min for its "p2" before it is built on its own


def _group(items, path):
    """Paths of every part of the same video ("X p1" + "X p2"…), in part order; a normal video → [path]."""
    folder = str(Path(path).parent)
    return next((list(map(str, g)) for g in longform.group_parts([Path(k) for k in items if str(Path(k).parent) == folder])
                 if path in map(str, g)), [path])


def build_now(path):
    """🔨 Queue one video (an 'existing' one, or retry after an error)."""
    with _lock:
        s = state()
        it = s["items"].get(path)
        if not it:
            return False
        for k in _group(s["items"], path):  # 🔨 on p2 builds p1 + p2 together
            s["items"][k].update(status="queued", error=None)
        _save(s)
        return True


def _template(s):
    from .capcut_template import templates
    names = templates()
    want = s.get("template") or "AIO Draft"
    return want if want in names else next((n for n in names if "aio" in n.lower()), None)


def tick():
    """One watcher pass: discover / settle files, then start the next build when the Lab is idle."""
    from .routes import lab
    with _lock:
        s = state()
        items = s["items"]
        job = s.get("job")
        if job:  # running build finished?
            j = lab.JOBS.get(job["id"])
            if not j or j["status"] != "running":
                ok = bool(j and j["status"] == "done")
                for k in job.get("group") or [job["path"]]:
                    it = items.get(k)
                    if it:
                        it.update(status="done" if ok else "error", draft=(j or {}).get("outputs") if ok else None,
                                  error=None if ok else ((j or {}).get("error") or "Hub restarted during the build"), at=time.time())
                s["job"] = None
        folder = Path(s["folder"]) if s["folder"] else None
        if s["enabled"] and folder and folder.is_dir():  # external drive unplugged → just wait
            for p in longform.list_raws(folder):
                k, size = str(p), p.stat().st_size
                it = items.get(k)
                if not it:
                    items[k] = {"name": p.name, "status": "copying", "size": size, "at": time.time()}
                elif it["status"] == "copying":
                    if size != it["size"]:
                        it.update(size=size, at=time.time())
                    elif time.time() - it["at"] >= SETTLE and time.time() - p.stat().st_mtime >= SETTLE:
                        it["status"] = "queued"
        busy = s.get("job") or any(j["status"] == "running" for j in lab.JOBS.values())
        nxt, grp = None, []
        for k in ([] if busy else sorted((k for k, v in items.items() if v["status"] == "queued" and Path(k).is_file()), key=lambda k: items[k]["at"])):
            g = [x for x in _group(items, k) if Path(x).is_file()]
            if any(items[x]["status"] == "copying" for x in g):
                continue  # another part is still copying → wait for it
            if len(g) == 1 and longform.part_of(k)[1] and time.time() - items[k]["at"] < PART_WAIT:
                continue  # lone "p1": give "p2" time to arrive
            nxt, grp = k, g
            break
        if nxt:
            tpl = _template(s)
            if not tpl:
                for k in grp:
                    items[k].update(status="error", error="No 'AIO Draft' in CapCut — duplicate your template and name it AIO Draft")
            else:
                from . import capcut_template
                o = capcut_template.opts(s)
                src = [Path(k) for k in grp] if len(grp) > 1 else Path(nxt)
                jid = lab.start_job("aio", lambda log, prog, p=src, t=tpl: [capcut_template.build(t, p, log, **o)])
                for k in grp:
                    items[k].update(status="working", template=tpl, error=None, at=time.time())
                s["job"] = {"id": jid, "path": nxt, "group": grp}
        _save(s)


def _loop():
    while True:
        try:
            tick()
        except Exception as e:  # never kill the watcher
            print("AIO inbox:", e)
        time.sleep(POLL)


def start():
    global _started
    if not _started:
        _started = True
        s = state()
        if s.get("job"):  # Hub restarted mid-build: that build is gone → retry it
            for k in s["job"].get("group") or [s["job"]["path"]]:
                if k in s["items"]:
                    s["items"][k]["status"] = "queued"
            s["job"] = None
            _save(s)
        threading.Thread(target=_loop, daemon=True, name="aio-inbox").start()

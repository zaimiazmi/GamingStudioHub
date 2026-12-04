"""Thin client for the local VectCutAPI server (tools/capcut-mcp-server) -> CapCut Desktop drafts."""
import subprocess
import time

import requests

from .config import ROOT, capcut_path
from .routes.capcut import backup

BASE = "http://127.0.0.1:9001"
TOOL = ROOT / "tools" / "capcut-mcp-server"
_proc = None


def ensure_server(log):
    global _proc
    try:
        requests.get(BASE + "/get_mask_types", timeout=2)
        return
    except requests.RequestException:
        pass
    py = TOOL / ".venv" / "bin" / "python"
    if not py.exists():
        raise RuntimeError("VectCutAPI venv missing at tools/capcut-mcp-server/.venv")
    log("Starting VectCutAPI on :9001…")
    _proc = subprocess.Popen([str(py), "capcut_server.py"], cwd=TOOL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        time.sleep(0.5)
        try:
            requests.get(BASE + "/get_mask_types", timeout=2)
            return
        except requests.RequestException:
            continue
    raise RuntimeError("VectCutAPI did not start on :9001")


def call(path, **body):
    r = requests.post(BASE + path, json=body, timeout=300).json()
    if not r.get("success"):
        raise RuntimeError("{}: {}".format(path, r.get("error") or r))
    return r["output"]


# YouTube Shorts safe zone for 9:16 (1080x1920) drafts: ~480px above bottom, 80% max width
SAFE_TEXT_Y = -0.25
SAFE_TEXT_WIDTH = 0.80


class Draft:
    def __init__(self, name, width=1920, height=1080):
        self.name, self.w, self.h = name, width, height
        self.id = call("/create_draft", width=width, height=height)["draft_id"]

    def video(self, path, start, end, at):
        call("/add_video", draft_id=self.id, video_url=str(path), start=start, end=end, target_start=at,
             width=self.w, height=self.h, track_name="Video", volume=0.0)  # audio comes from the split tracks

    def audio(self, path, start, end, at, track):
        call("/add_audio", draft_id=self.id, audio_url=str(path), start=start, end=end, target_start=at,
             track_name=track, width=self.w, height=self.h)

    def text(self, text, start, end, y=SAFE_TEXT_Y, width=SAFE_TEXT_WIDTH, track="Subtitles"):
        """Subtitle/text clip placed in the Shorts safe zone (use on 9:16 drafts)."""
        call("/add_text", draft_id=self.id, text=text, start=start, end=end, transform_y=y, fixed_width=width,
             track_name=track, width=self.w, height=self.h, font_color="#FFFFFF", font_size=10.0, bold=True)

    def keyframes(self, kfs, track="Video", batch=300):
        """kfs: [(property_type, timeline_seconds, value_str)] e.g. position_x / position_y / uniform_scale."""
        for i in range(0, len(kfs), batch):
            c = kfs[i:i + batch]
            call("/add_video_keyframe", draft_id=self.id, track_name=track, property_types=[k[0] for k in c],
                 times=[k[1] for k in c], values=[k[2] for k in c])

    def save(self):
        existing = capcut_path() / self.name
        if existing.is_dir():
            backup(existing)  # CLAUDE.md rule: copy to /backups/capcut before overwriting
        return call("/save_draft", draft_id=self.id, draft_folder=str(capcut_path()), project_name=self.name)


def short_draft(name, src, start, dur, kfs, log):
    """9:16 (1080x1920) CapCut draft for one Short: source clip with its own audio + Advance Clip keyframes. Never exports."""
    ensure_server(log)
    d = Draft(name, 1080, 1920)
    call("/add_video", draft_id=d.id, video_url=str(src), start=start, end=start + dur, target_start=0,
         width=1080, height=1920, track_name="Video", volume=1.0)
    d.keyframes(kfs)
    d.save()
    return name

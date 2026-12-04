"""Paths and settings."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SCRIPTS = ROOT / "scripts"
SCRIPT_AREAS = {"youtube": SCRIPTS / "youtube", "prism": SCRIPTS / "prism"}
BIBLES = {"youtube_bible.md": DATA / "youtube_bible.md", "prism_bible.md": DATA / "prism_bible.md",
          "malay_slang_map.json": DATA / "malay_slang_map.json"}  # Whisper slang auto-correct (media.fix_slang)
REFERENCES = ROOT / "references"
SFX = ROOT / "assets" / "sfx"
EXPORTS_LONG = ROOT / "exports" / "long"
EXPORTS_SHORTS = ROOT / "exports" / "shorts"
BACKUPS = ROOT / "backups"
BACKUPS_CAPCUT = BACKUPS / "capcut"
BACKUPS_SCRIPTS = BACKUPS / "scripts"
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg"}


def settings():
    try:
        return json.loads((DATA / "settings.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def capcut_path():
    return Path(settings().get("capcut_path") or
                "~/Movies/CapCut/User Data/Projects/com.lveditor.draft").expanduser()


def ensure_dirs():
    for d in (DATA, REFERENCES, SFX, EXPORTS_LONG, EXPORTS_SHORTS,
              BACKUPS_CAPCUT, BACKUPS_SCRIPTS, *SCRIPT_AREAS.values()):
        d.mkdir(parents=True, exist_ok=True)

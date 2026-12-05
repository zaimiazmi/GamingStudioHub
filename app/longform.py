"""Long-Form Raw-to-CapCut Draft Builder: multi-track split, mic-only voice cut, synced draft."""
import re
from pathlib import Path

from . import capcutdraft, media
from .config import EXPORTS_LONG
from .store import stamp

RAW_EXT = {".mp4", ".mkv"}
TRACK_NAMES = ["Mic", "Game", "Discord"]


def list_raws(folder):
    return sorted((p for p in Path(folder).iterdir() if p.suffix.lower() in RAW_EXT and not p.name.startswith(".")),
                  key=lambda p: (p.name.lower(), p.stat().st_mtime))


PART = re.compile(r"^(.*\S)[\s_\-]+\(?p(?:art)?\s*(\d+)\)?$", re.I)  # "Video p1", "Video_part2", "Video (p3)"


def part_of(p):
    """'Brainrots 3 p2.mp4' → ('Brainrots 3', 2); not a part → (None, None)."""
    m = PART.match(Path(p).stem)
    return (m.group(1).strip(), int(m.group(2))) if m else (None, None)


def group_parts(files):
    """Recordings split into p1, p2, … belong to ONE video: [[p1, p2], [other], …] (parts in number order)."""
    groups, order = {}, []
    for f in files:
        base, n = part_of(f)
        key = (str(Path(f).parent), base.lower()) if base else str(f)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append((n or 0, Path(f)))
    return [[f for _, f in sorted(groups[k], key=lambda x: x[0])] for k in order]


def track_name(i):
    return TRACK_NAMES[i] if i < len(TRACK_NAMES) else "Audio{}".format(i + 1)


def split_audio(src, streams, outdir):
    """Each audio stream -> its own full-length .wav. Returns {track_name: path}."""
    out = {}
    for s in streams:
        name = track_name(s["index"])
        wav = outdir / "{}_{}.wav".format(re.sub(r"[^\w\-]", "_", src.stem), name)
        media.run([media.which("ffmpeg"), "-y", "-hide_banner", "-i", str(src), "-vn", "-map", "0:a:{}".format(s["index"]),
                   "-c:a", "pcm_s16le", str(wav)])
        out[name] = wav
    return out


def voice_segments(src, duration, cfg, trim_start):
    """Speech segments from Track 0 (mic) only; silences >1.5s cut with 0.25s padding; optional intro trim."""
    sil = media.detect_silence(src, cfg.get("silence_threshold_db", -35), 1.5, track=0)
    segs = media.keep_segments(duration, sil, 0.25)
    if trim_start:
        segs = [(max(s, trim_start), e) for s, e in segs if e > trim_start + 0.05]
    return segs


def build_group(name, files, opts, cfg, log):
    """One CapCut draft from `files` laid end to end. Returns draft name."""
    ep = EXPORTS_LONG / "{}_{}".format(re.sub(r"[^\w\-]", "_", name)[:50], stamp())
    (ep / "audio").mkdir(parents=True, exist_ok=True)
    clips, t, intro = [], 0.0, float(opts.get("intro_seconds") or 20)
    for n, src in enumerate(files):
        try:
            info = media.probe(src)
            streams = media.audio_streams(src)
        except Exception as e:  # corrupt / unreadable file: skip it, keep the episode going
            log("  ⚠️ {} skipped (can't read it: {})".format(src.name, str(e).strip()[-160:]))
            continue
        if not streams:
            log("  ⚠️ {} skipped (no audio tracks)".format(src.name))
            continue
        log("{} — {} audio track(s): {}".format(src.name, len(streams), ", ".join(track_name(s["index"]) for s in streams)))
        wavs = split_audio(src, streams, ep / "audio")
        trim = intro if opts.get("trim_intro") and n == 0 else 0
        segs = voice_segments(src, info["duration"], cfg, trim)
        kept = sum(e - s for s, e in segs)
        log("  voice cut: keeping {:.0f}s of {:.0f}s in {} segments".format(kept, info["duration"], len(segs)))
        for s, e in segs:  # identical timestamps for video and every audio track
            clips.append((src, wavs, s, e, t))
            t += e - s
    if not clips:
        raise RuntimeError("Nothing left after voice cut — lower the threshold in Studio Settings.")
    draft = capcutdraft.Draft("{}_{}".format(re.sub(r"[^\w\-]", "_", name)[:40], stamp()))
    log("Building CapCut draft '{}' ({} clips, 1920x1080)…".format(draft.name, len(clips)))
    for src, wavs, s, e, at in clips:
        draft.video(src, s, e, at)
        for track, wav in wavs.items():
            draft.audio(wav, s, e, at, track)
    draft.save()
    (ep / "draft.md").write_text("# {}\n\nTotal {:.1f}s · {} clips\n\n| # | Source | Start | End | At |\n|---|---|---|---|---|\n".format(
        draft.name, t, len(clips)) + "\n".join("| {} | {} | {:.2f} | {:.2f} | {:.2f} |".format(i + 1, c[0].name, c[2], c[3], c[4])
                                              for i, c in enumerate(clips)), "utf-8")
    return draft.name


def run(folder, opts, cfg, log, progress):
    files = list_raws(folder)
    if not files:
        raise RuntimeError("No .mp4/.mkv files in that folder")
    capcutdraft.ensure_server(log)
    groups = [(Path(folder).name, files)] if opts.get("mode") != "per_file" else [(f.stem, [f]) for f in files]
    log("{} raw file(s) → {} draft(s)".format(len(files), len(groups)))
    drafts = []
    for i, (name, fs) in enumerate(groups):
        try:
            drafts.append(build_group(name, fs, opts, cfg, log))
        except media.Cancelled:
            raise
        except Exception as e:  # Mode B: one bad file never stops the other drafts
            if len(groups) == 1:
                raise
            log("⚠️ Draft '{}' skipped: {}".format(name, str(e).strip()[-200:]))
        progress((i + 1) / len(groups))
    if not drafts:
        raise RuntimeError("No draft could be built — see the log above.")
    return drafts

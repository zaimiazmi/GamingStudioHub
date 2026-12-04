"""Media & Audio tools (FFmpeg)."""
import json
import subprocess
from pathlib import Path

from .. import media
from . import P, num, tool

VID, AUD = ["video"], ["audio"]
AFMT = {"mp3": ["-c:a", "libmp3lame", "-q:a", "2"], "m4a": ["-c:a", "aac", "-b:a", "192k"], "wav": ["-c:a", "pcm_s16le"]}


def ff(*args):
    return media.run([media.which("ffmpeg"), "-y", "-hide_banner", *map(str, args)])


def dur(f):
    return media.probe(f)["duration"]


def x264(crf=20):
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart"]


@tool("vid-convert", "media", "Video Converter → MP4", "MOV, MKV, WEBM, AVI → H.264 MP4 that plays everywhere.", VID,
      [P("crf", "Quality CRF (18 best – 28 small)", "number", 20)], multi=True)
def convert(files, p, out):
    res = []
    for f in files:
        o = Path(out) / (f.stem + ".mp4")
        ff("-i", f, *x264(num(p, "crf", 20, 14, 35, int)), "-c:a", "aac", "-b:a", "192k", o)
        res.append(o)
    return res


@tool("audio-extract", "media", "Audio Extractor", "Pull the audio track out of a video.", VID,
      [P("format", "Format", "select", "mp3", list(AFMT))], multi=True)
def extract(files, p, out):
    fmt = p.get("format", "mp3")
    res = []
    for f in files:
        o = Path(out) / "{}.{}".format(f.stem, fmt)
        ff("-i", f, "-vn", *AFMT[fmt], o)
        res.append(o)
    return res


@tool("audio-convert", "media", "Audio Converter", "WAV, MP3, M4A, OGG, FLAC… → WAV / MP3 / M4A.", AUD,
      [P("format", "Format", "select", "mp3", list(AFMT))], multi=True)
def aconvert(files, p, out):
    return extract(files, p, out)  # same encoder path; -vn is harmless on audio-only input


@tool("audio-trim", "media", "Audio Trimmer · Volume · Fade", "Cut a section, change volume, fade in/out.", AUD + VID,
      [P("start", "Start (s)", "number", 0), P("end", "End (s, 0 = end)", "number", 0), P("volume", "Volume change (dB)", "number", 0),
       P("fade_in", "Fade in (s)", "number", 0), P("fade_out", "Fade out (s)", "number", 0), P("format", "Format", "select", "mp3", list(AFMT))])
def trim(files, p, out):
    f = files[0]
    s, e = num(p, "start", 0, 0), num(p, "end", 0, 0)
    e = e or dur(f)
    if e <= s:
        raise ValueError("End must be after start")
    length, fo = e - s, num(p, "fade_out", 0, 0)
    af = ["volume={}dB".format(num(p, "volume", 0))]
    if num(p, "fade_in", 0, 0):
        af.append("afade=t=in:d={}".format(num(p, "fade_in", 0, 0)))
    if fo:
        af.append("afade=t=out:st={}:d={}".format(max(length - fo, 0), fo))
    fmt = p.get("format", "mp3")
    o = Path(out) / "{}_trim.{}".format(f.stem, fmt)
    ff("-ss", s, "-t", length, "-i", f, "-vn", "-af", ",".join(af), *AFMT[fmt], o)
    return [o]


@tool("lufs-normalize", "media", "-14 LUFS Normalizer", "YouTube loudness (loudnorm I=-14, TP -1, LRA 11). Video keeps its picture.", AUD + VID, multi=True)
def lufs(files, p, out):
    res = []
    for f in files:
        is_vid = f.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi")
        o = Path(out) / ("{}_-14LUFS{}".format(f.stem, ".mp4" if is_vid else (".m4a" if f.suffix.lower() == ".m4a" else ".wav")))
        codec = (["-c:v", "copy", "-c:a", "aac", "-b:a", "192k"] if is_vid and f.suffix.lower() in (".mp4", ".mov", ".m4v")
                 else x264() + ["-c:a", "aac", "-b:a", "192k"] if is_vid else ["-c:a", "aac", "-b:a", "192k"] if o.suffix == ".m4a" else ["-c:a", "pcm_s16le"])
        ff("-i", f, "-af", media.LOUDNORM, "-ar", "48000", *codec, o)
        res.append(o)
    return res


@tool("vid-gif", "media", "Video → GIF", "Short, sharp GIF with an optimized palette.", VID,
      [P("start", "Start (s)", "number", 0), P("duration", "Length (s)", "number", 4), P("fps", "FPS", "number", 12), P("width", "Width px", "number", 480)])
def gif(files, p, out):
    f = files[0]
    o = Path(out) / (f.stem + ".gif")
    vf = "fps={},scale={}:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4".format(
        num(p, "fps", 12, 2, 30, int), num(p, "width", 480, 120, 1280, int))
    ff("-ss", num(p, "start", 0, 0), "-t", num(p, "duration", 4, 0.5, 30), "-i", f, "-filter_complex", vf, o)
    return [o]


@tool("vid-frames", "media", "Grab 5 Sharp Frames", "Top 5 sharp, high-action stills (thumbnail-grabber).", VID, force_zip=True)
def frames(files, p, out):
    d = Path(out) / files[0].stem
    return [d / n for n in media.grab_frames(files[0], d, 5, lambda m: None)]


@tool("vid-compress", "media", "Discord / WhatsApp Compressor", "Two-pass encode to fit a size limit (e.g. Discord 10 MB, WhatsApp/Discord Nitro-free 25 MB).", VID,
      [P("target", "Target size", "select", "10", ["8", "10", "25", "50", "100"], "MB")])
def compress(files, p, out):
    f = files[0]
    d = dur(f)
    target_mb = float(p.get("target", 10))
    abr = 96
    vbr = int(target_mb * 8192 * 0.94 / d) - abr  # kbit/s
    if vbr < 120:
        raise ValueError("Too long for {} MB ({:.0f}s). Trim it first.".format(target_mb, d))
    height = 1080 if vbr > 2500 else 720 if vbr > 900 else 480
    vf = "scale='if(gt(iw,ih),-2,{h})':'if(gt(iw,ih),{h},-2)'".format(h=height)
    o = Path(out) / "{}_{}MB.mp4".format(f.stem, int(target_mb))
    log = Path(out) / "pass"
    common = ["-i", f, "-vf", vf, "-c:v", "libx264", "-preset", "medium", "-b:v", "{}k".format(vbr), "-pix_fmt", "yuv420p", "-passlogfile", log]
    ff(*common, "-pass", "1", "-an", "-f", "mp4", "/dev/null")
    ff(*common, "-pass", "2", "-c:a", "aac", "-b:a", "{}k".format(abr), "-movflags", "+faststart", o)
    for x in Path(out).glob("pass*"):
        x.unlink()
    return [o]


@tool("vid-trim", "media", "Video Trimmer", "Cut a clip between two times (frame-accurate).", VID,
      [P("start", "Start (s)", "number", 0), P("end", "End (s, 0 = end)", "number", 10)])
def vtrim(files, p, out):
    f = files[0]
    s, e = num(p, "start", 0, 0), num(p, "end", 0, 0) or dur(f)
    if e <= s:
        raise ValueError("End must be after start")
    o = Path(out) / "{}_{:.0f}-{:.0f}s.mp4".format(f.stem, s, e)
    ff("-ss", s, "-t", e - s, "-i", f, *x264(), "-c:a", "aac", "-b:a", "192k", o)
    return [o]


@tool("vid-mute", "media", "Mute Video", "Remove all audio (picture is copied, instant).", VID, multi=True)
def mute(files, p, out):
    res = []
    for f in files:
        o = Path(out) / "{}_muted{}".format(f.stem, f.suffix.lower())
        ff("-i", f, "-c:v", "copy", "-an", o)
        res.append(o)
    return res


@tool("vid-vertical", "media", "Video → 9:16 Vertical", "1080×1920 for Shorts/TikTok/Reels: blurred fit or full zoom.", VID,
      [P("mode", "Framing", "select", "blur", ["blur", "crop"]), P("zoom", "Zoom % (crop mode)", "number", 315)])
def vertical(files, p, out):
    f = files[0]
    o = Path(out) / (f.stem + "_9x16.mp4")
    ff("-i", f, "-filter_complex", media.vertical(p.get("mode", "blur"), num(p, "zoom", 315, 100, 600)), "-map", "[v0]", "-map", "0:a?",
       *x264(), "-c:a", "aac", "-b:a", "192k", o)
    return [o]


@tool("vid-speed", "media", "Speed Up / Slow Down", "0.25×–4× with pitch-correct audio.", VID, [P("speed", "Speed ×", "number", 1.5)])
def speed(files, p, out):
    f, k = files[0], num(p, "speed", 1.5, 0.25, 4)
    at, r = [], k
    while r > 2:
        at.append("atempo=2.0"); r /= 2
    while r < 0.5:
        at.append("atempo=0.5"); r /= 0.5
    at.append("atempo={:.4f}".format(r))
    o = Path(out) / "{}_{}x.mp4".format(f.stem, k)
    has_a = media.probe(f)["audio"]
    ff("-i", f, "-filter_complex", "[0:v]setpts=PTS/{}[v]".format(k) + (";[0:a]{}[a]".format(",".join(at)) if has_a else ""),
       "-map", "[v]", *(["-map", "[a]", "-c:a", "aac", "-b:a", "192k"] if has_a else []), *x264(), o)
    return [o]


@tool("media-info", "media", "Media Info", "Duration, codecs, resolution, fps, bitrate (ffprobe).", VID + AUD)
def info(files, p, out):
    r = subprocess.run([media.which("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json", str(files[0])],
                       capture_output=True, text=True, timeout=60)
    d = json.loads(r.stdout or "{}")
    fmt = d.get("format", {})
    return {"file": files[0].name, "duration_s": round(float(fmt.get("duration", 0)), 2), "size_mb": round(int(fmt.get("size", 0)) / 1048576, 2),
            "bitrate_kbps": round(int(fmt.get("bit_rate", 0)) / 1000),
            "streams": [{k: s.get(k) for k in ("codec_type", "codec_name", "width", "height", "r_frame_rate", "sample_rate", "channels", "bit_rate") if s.get(k)}
                        for s in d.get("streams", [])]}

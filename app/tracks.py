"""Audio track identifier for raw OBS recordings (offline): which stream is Mic / Mix / Game / Discord / Empty / Duplicate.

OBS layouts differ per video (4 tracks, 2 tracks, copies of the same mix…), so nothing assumes Track 0 = mic.
Each stream is sampled in 6 short windows → loudness, Silero VAD speech share, loudness *between* speech (a clean mic
goes quiet when Zaimi stops talking; a mix keeps the game underneath) and a fingerprint to spot duplicated streams.
"""
import hashlib
import re
import subprocess

import numpy as np

from . import media

SR = 16000
WIN = 20.0  # seconds per sample window


def _grab(src, i, ss, dur=WIN):
    r = subprocess.run([media.which("ffmpeg"), "-v", "error", "-ss", "{:.2f}".format(ss), "-t", str(dur), "-i", str(src),
                        "-map", "0:a:{}".format(i), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def _db(x, hop=800):
    n = len(x) // hop * hop
    return 20 * np.log10(np.sqrt((x[:n].reshape(-1, hop) ** 2).mean(1)) + 1e-9) if n else np.array([-120.0])


def _speech_mask(x, n_frames, hop=800):
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    mask = np.zeros(n_frames, bool)
    for s in get_speech_timestamps(x, VadOptions(min_silence_duration_ms=400)):
        mask[s["start"] // hop:s["end"] // hop + 1] = True
    return mask


def _full(src, i):
    """Whole stream i → mono 16 kHz float32 (the full waveform, not samples)."""
    r = subprocess.run([media.which("ffmpeg"), "-v", "error", "-i", str(src), "-map", "0:a:{}".format(i), "-ac", "1",
                        "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32)


def extract(src, i, outdir, role):
    """Stream i → its own full-quality WAV (48 kHz stereo 16-bit) for CapCut. Returns the path."""
    from pathlib import Path
    out = Path(outdir) / "{}_Track{}_{}.wav".format(re.sub(r"[^\w\-]", "_", Path(src).stem)[:50], i + 1, role.capitalize())
    out.parent.mkdir(parents=True, exist_ok=True)
    media.run([media.which("ffmpeg"), "-y", "-v", "error", "-i", str(src), "-vn", "-map", "0:a:{}".format(i),
               "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out)])
    return out


def analyze(src, duration, log=lambda *a, **k: None, outdir=None):
    """Every audio stream read in FULL → [{index, role, label, speech, loud, gap_db, dup_of, wav}] and the stream to cut on.
    Empty = its waveform never rises above -50 dB for more than 2% of the video; duplicate = same waveform as an earlier track.
    With outdir, each real (non-empty, non-copy) track is extracted to its own WAV for the draft."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    out, envs = [], {}
    for st in media.audio_streams(src):
        i = st["index"]
        x = _full(src, i)
        env = _db(x, int(SR * 0.5))  # 0.5 s loudness bins over the whole video (the "audio wave")
        row = {"index": i, "dup_of": None, "wav": None}
        for j, e in envs.items():
            n = min(len(e), len(env))
            if n and np.abs(e[:n] - env[:n]).mean() < 0.3:
                row["dup_of"] = j
                break
        if row["dup_of"] is not None:
            out.append(dict(row, role="duplicate", label="Copy of Track {}".format(row["dup_of"] + 1)))
            continue
        envs[i] = env
        active = env > -50
        loud = float(active.mean())
        if loud < 0.02:
            out.append(dict(row, role="empty", label="Empty / silent", loud=round(loud, 2), speech=0.0, gap_db=-120.0))
            continue
        mask = np.zeros(len(env), bool)
        for t in get_speech_timestamps(x, VadOptions(min_silence_duration_ms=400)):
            mask[t["start"] // (SR // 2):t["end"] // (SR // 2) + 1] = True
        mask = mask[:len(env)]
        speech = float(mask[active].mean()) if active.any() else 0.0
        gap = env[~mask & (env > -110)]
        row.update(loud=round(loud, 2), speech=round(speech, 2), gap_db=round(float(np.median(gap)) if gap.size else -120.0, 1))
        out.append(row)
        del x
    for r in out:
        if "role" in r:
            continue
        if r["speech"] >= 0.45 and r["gap_db"] < -50:
            r.update(role="mic", label="Mic (your voice only)")
        elif r["speech"] >= 0.45:
            r.update(role="mix", label="Mix (voice + game)")
        elif r["speech"] >= 0.15:
            r.update(role="discord", label="Discord / friends")
        else:
            r.update(role="game", label="Game / BGM")
    mics = [r for r in out if r["role"] == "mic"]
    if len(mics) > 1:  # two voice tracks: the busier one is Zaimi, the other his friends on Discord
        mics.sort(key=lambda r: -r["speech"] * r["loud"])
        for r in mics[1:]:
            r.update(role="discord", label="Discord / friends")
    cut = next((r for r in out if r["role"] == "mic"), None) or next((r for r in out if r["role"] == "mix"), None)
    for r in out:
        if outdir and r["role"] not in ("duplicate", "empty"):
            r["wav"] = str(extract(src, r["index"], outdir, r["role"]))
        log("  Track {}: {}{}".format(r["index"] + 1, r["label"], "" if r["role"] in ("duplicate", "empty") else
            " · speech {:.0%} · active {:.0%} · between words {:.0f} dB{}".format(
                r["speech"], r["loud"], r["gap_db"], " → extracted" if r.get("wav") else "")))
    return out, cut


def speech_segments(src, i, duration, gap=1.5, pad=0.25, log=lambda *a, **k: None):
    """Dialogue to keep from stream i with Silero VAD (works on a mix: the game never goes silent).
    Pauses > gap seconds are cut, pad seconds kept around speech. → [(start, end)]."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    r = subprocess.run([media.which("ffmpeg"), "-v", "error", "-i", str(src), "-map", "0:a:{}".format(i), "-ac", "1",
                        "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32)
    ts = get_speech_timestamps(x, VadOptions(min_silence_duration_ms=int(gap * 1000), speech_pad_ms=int(pad * 1000)))
    segs = []
    for t in ts:
        s, e = max(0.0, t["start"] / SR), min(duration, t["end"] / SR)
        if segs and s - segs[-1][1] <= gap:
            segs[-1] = (segs[-1][0], e)
        else:
            segs.append((s, e))
    return [(s, e) for s, e in segs if e - s >= 0.3]

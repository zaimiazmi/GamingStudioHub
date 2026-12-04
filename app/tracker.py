"""Advance Clip: Roblox avatar-locked X/Y follow + peak punch-in zoom for 9:16 Shorts (OpenCV + FFmpeg, 100% offline).

Coordinates: (cx, cy) = centre of the 9:16 window in source-normalised units (0..1), zoom = CapCut Scale % where
100% = source width fits 1080 px (same maths as media.vertical()).
"""
import json
import math
import subprocess

import numpy as np

SAMPLE_FPS = 10            # analysis rate
AVATAR = (0.5, 0.5)        # Roblox third-person avatar sits at screen centre
AVATAR_MARGIN = (0.05, 0.12)  # half-size kept visible around the avatar (x, y)
MAX_PAN_X = 0.25           # never pan further than 25% of frame width
PAN_GAIN = 0.65            # how far toward the action the camera leans
PAN_TAU = 0.6              # per-stage EMA time constant (s); 2 stages = eased, jitter-free glide
PUNCH_MIN, PUNCH_MAX = 385.0, 410.0
HUD_TOP, HUD_BOTTOM = 0.10, 0.10  # Roblox top bar / chat and hotbar ignored for motion


def video_info(ffprobe, src):
    r = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                        "-of", "json", str(src)], capture_output=True, text=True, check=True)
    s = json.loads(r.stdout)["streams"][0]
    num, den = (s.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    return int(s["width"]), int(s["height"]), fps if 1 <= fps <= 120 else 30.0


def cover_zoom(w, h):
    """Smallest scale % with zero black borders in a 1080x1920 window."""
    return 100.0 * (1920.0 / h) / (1080.0 / w)


def half_window(zoom, w, h):
    """Half the 9:16 window size in source-normalised units at this zoom."""
    s = 1080.0 / w * zoom / 100.0
    return 540.0 / s / w, 960.0 / s / h


def _gray_frames(ffmpeg, src, ss, dur, w, h):
    gw = 192
    gh = max(2, int(round(gw * h / w / 2)) * 2)
    r = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", str(ss), "-t", str(dur), "-i", str(src), "-an",
                        "-vf", "fps={},scale={}:{},format=gray".format(SAMPLE_FPS, gw, gh), "-f", "rawvideo", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, gh, gw)


def _z(x):
    x = np.asarray(x, float)
    sd = x.std()
    return (x - np.median(x)) / sd if sd > 1e-6 else np.zeros_like(x)


def _ease(u):  # smoothstep 0..1
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def analyze(ffmpeg, src, ss, dur, w, h, base_zoom=315, audio=None, sr=16000):
    """Returns dict(times, cx, cy, zoom, peaks, base) sampled at SAMPLE_FPS."""
    import cv2
    frames = _gray_frames(ffmpeg, src, ss, dur, w, h)
    n = len(frames)
    if n < 2:
        raise RuntimeError("Clip too short to track")
    gh, gw = frames.shape[1:]
    top, bot = int(gh * HUD_TOP), int(gh * (1 - HUD_BOTTOM))
    ys, xs = np.mgrid[0:gh, 0:gw]
    mx, my, act, glob = [AVATAR[0]], [AVATAR[1]], [0.0], [0.0]
    for i in range(1, n):
        a, b = frames[i - 1].astype(np.float32), frames[i].astype(np.float32)
        (dx, dy), _ = cv2.phaseCorrelate(a, b)  # Roblox camera turn = global shift; remove it
        m = np.float32([[1, 0, dx], [0, 1, dy]])
        a2 = cv2.warpAffine(a, m, (gw, gh), borderMode=cv2.BORDER_REPLICATE)
        diff = np.abs(b - a2)
        diff[:top] = 0
        diff[bot:] = 0
        mask = diff > 22
        frac = mask.mean()
        glob.append(min(1.0, math.hypot(dx, dy) / (gw * 0.05)) + float(np.abs(b - a).mean()) / 255.0)
        act.append(frac)
        if frac > 0.002:
            wgt = diff * mask
            tot = wgt.sum()
            mx.append(float((wgt * xs).sum() / tot) / gw)
            my.append(float((wgt * ys).sum() / tot) / gh)
        else:
            mx.append(AVATAR[0])
            my.append(AVATAR[1])
    times = np.arange(n) / SAMPLE_FPS

    # ---- peak moments: audio energy (screams, laughs, jump-scares) + visual action spikes ----
    if audio is not None and len(audio):
        a0 = int(ss * sr)
        seg = audio[a0:a0 + int(dur * sr)]
        hop = sr // SAMPLE_FPS
        rms = [float(np.sqrt(np.mean(seg[k * hop:(k + 1) * hop] ** 2) + 1e-10)) for k in range(n)]
        adb = 20 * np.log10(np.maximum(rms, 1e-5))
    else:
        adb = np.zeros(n)
    score = 0.6 * _z(adb) + 0.4 * _z(np.array(act) * 3 + np.array(glob))
    score = np.convolve(score, np.ones(3) / 3, mode="same")
    base = max(float(base_zoom or 315), cover_zoom(w, h))
    peaks, gap = [], 5.0
    limit = max(1, int(dur // 12) + 1)
    for i in np.argsort(-score):
        if score[i] < 1.6 or len(peaks) >= limit:
            break
        t = times[i]
        if t < 0.4 or t > dur - 1.2 or any(abs(t - p[0]) < gap for p in peaks):
            continue
        peaks.append((float(t), float(score[i])))
    peaks.sort()

    # ---- zoom envelope: punch in fast, hold 1.5–3s, ease back to base ----
    zoom, env = np.full(n, base), []
    for t, k in peaks:
        zp = max(base + 40, min(PUNCH_MAX, PUNCH_MIN + (k - 1.6) * 12))
        hold = min(3.0, max(1.5, 1.2 + k * 0.4))
        t0, t1, t2, t3 = t - 0.3, t + 0.05, t + 0.05 + hold, t + 0.75 + hold
        env += [t0, t1, t2, t3]
        for j, tt in enumerate(times):
            if t0 <= tt <= t3:
                u = _ease((tt - t0) / (t1 - t0)) if tt < t1 else 1.0 if tt <= t2 else 1 - _ease((tt - t2) / (t3 - t2))
                zoom[j] = max(zoom[j], base + (zp - base) * u)

    # ---- avatar-locked X/Y follow with EMA smoothing ----
    alpha = 1 - math.exp(-1.0 / (SAMPLE_FPS * PAN_TAU))
    cx, cy = np.empty(n), np.empty(n)
    ex, ey = AVATAR      # stage 1 EMA
    sx, sy = AVATAR      # stage 2 EMA (eases the start of every move, no sudden velocity jumps)
    for j in range(n):
        tx = AVATAR[0] + (mx[j] - AVATAR[0]) * PAN_GAIN
        ty = AVATAR[1] + (my[j] - AVATAR[1]) * PAN_GAIN * 0.6
        if abs(tx - ex) < 0.01:  # dead-zone: ignore tiny wiggles
            tx = ex
        if abs(ty - ey) < 0.01:
            ty = ey
        ex += alpha * (tx - ex)
        ey += alpha * (ty - ey)
        sx += alpha * (ex - sx)
        sy += alpha * (ey - sy)
        hx, hy = half_window(zoom[j], w, h)
        px = max(0.0, min(MAX_PAN_X, hx - AVATAR_MARGIN[0]))   # keep the avatar inside the 9:16 window
        py = max(0.0, hy - AVATAR_MARGIN[1])
        x = min(max(sx, AVATAR[0] - px), AVATAR[0] + px)
        y = min(max(sy, AVATAR[1] - py), AVATAR[1] + py)
        cx[j] = min(max(x, hx), 1 - hx)                          # zero black borders
        cy[j] = min(max(y, hy), 1 - hy)
    return {"times": times, "cx": cx, "cy": cy, "zoom": zoom, "peaks": peaks, "env": env, "base": base}


def at(track, t):
    ts = track["times"]
    return tuple(float(np.interp(t, ts, track[k])) for k in ("cx", "cy", "zoom"))


def render(ffmpeg, src, ss, dur, w, h, fps, track, out, crf=16):
    """Decode the clip at full res, apply the per-frame 9:16 window (sub-pixel warp), encode a silent H.264."""
    import cv2
    dec = subprocess.Popen([ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", str(ss), "-t", str(dur), "-i", str(src), "-an",
                            "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                            "-s", "1080x1920", "-r", "{:.5f}".format(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                            "-crf", str(crf), "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    size, i = w * h * 3, 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            cx, cy, z = at(track, i / fps)
            s = 1080.0 / w * z / 100.0
            m = np.float32([[s, 0, 540 - cx * w * s], [0, s, 960 - cy * h * s]])
            enc.stdin.write(cv2.warpAffine(frame, m, (1080, 1920), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).tobytes())
            i += 1
    finally:
        enc.stdin.close()
        dec.stdout.close()
        dec.wait()
        enc.wait()
    if enc.returncode or not i:
        raise RuntimeError("Advance Clip render failed")
    return i


def keyframes(track, w, h, step=0.5):
    """CapCut 9:16 keyframes: uniform_scale = zoom/100, position_x/y in half-canvas units (y up = positive).
    Samples every `step`s plus every punch-in ramp point."""
    end = float(track["times"][-1])
    ts = list(np.arange(0, end + 1e-6, step)) + list(track["env"])
    out = []
    for t in sorted({round(min(max(0.0, float(t)), end), 2) for t in ts}):
        cx, cy, z = at(track, t)
        k = z / 100.0
        out += [("uniform_scale", t, "{:.4f}".format(k)),
                ("position_x", t, "{:.4f}".format(-(cx - 0.5) * 2 * k)),
                ("position_y", t, "{:.4f}".format((cy - 0.5) * (1080.0 * h / w) * k / 960.0))]
    return out

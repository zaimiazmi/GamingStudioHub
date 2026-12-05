"""🖼 Fill frame: find the game inside the raw recording (no black bars, no Roblox window title bar) and the CapCut
zoom + offset that makes it fill the 16:9 canvas.

The game area = rows/columns where the picture CHANGES across the video (sampled frames): black bars and the window's
title bar never move, so they fall outside. HUD rows still count because the world behind them moves.
"""
import json
import subprocess

import numpy as np

from . import media

W = 480  # analysis width


def _frame(src, t, w, h):
    r = subprocess.run([media.which("ffmpeg"), "-v", "error", "-ss", "{:.2f}".format(t), "-i", str(src), "-frames:v", "1",
                        "-vf", "scale={}:{},format=gray".format(w, h), "-f", "rawvideo", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(h, w).astype(np.float32) if len(r.stdout) == w * h else None


def _run(mask):
    """Longest run of True → (start, end)."""
    best, cur = (0, 0), None
    for i, v in enumerate(list(mask) + [False]):
        if v and cur is None:
            cur = i
        elif not v and cur is not None:
            if i - cur > best[1] - best[0]:
                best = (cur, i)
            cur = None
    return best


def size(src):
    r = media.run([media.which("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                   "-of", "json", str(src)])
    s = json.loads(r.stdout)["streams"][0]
    return int(s["width"]), int(s["height"])


def content_box(src, duration, n=16):
    """→ (x, y, w, h, W, H) of the moving game area in source pixels."""
    vw, vh = size(src)
    h = int(round(W * vh / vw / 2)) * 2
    fr = [f for f in (_frame(src, duration * (i + 0.5) / n, W, h) for i in range(n)) if f is not None]
    if len(fr) < 4:
        return 0, 0, vw, vh, vw, vh
    st = np.stack(fr)
    active = st.std(0) > 8
    r0, r1 = _run(active.mean(1) > 0.03)
    c0, c1 = _run(active.mean(0) > 0.03)
    # black bars: rows/cols that are dark in most frames (median → a stray menu or loading frame can't hide them)
    med = np.median(st, 0)
    lit_r, lit_c = _run(med.max(1) > 28), _run(med.max(0) > 28)
    r0, r1 = max(r0, lit_r[0] + 1), min(r1, lit_r[1] - 1)  # +1 px margin past the blurred bar edge
    c0, c1 = max(c0, lit_c[0] + 1), min(c1, lit_c[1] - 1)
    if r1 - r0 < h * 0.5 or c1 - c0 < W * 0.5:  # too little motion to trust → leave as is
        return 0, 0, vw, vh, vw, vh
    sx = vw / W
    return int(c0 * sx), int(r0 * sx), int((c1 - c0) * sx), int((r1 - r0) * sx), vw, vh


def fill(box, cw=1920, ch=1080, max_zoom=1.6):
    """CapCut clip scale + transform (half-canvas units, y up) so the box covers the canvas. None if already full."""
    x, y, w, h, vw, vh = box
    s0 = min(cw / vw, ch / vh)  # CapCut's own fit
    k = max(cw / (w * s0), ch / (h * s0))
    if k <= 1.01:
        return None
    k = min(k, max_zoom)
    dx, dy = (x + w / 2 - vw / 2) * s0 * k, (y + h / 2 - vh / 2) * s0 * k
    return {"scale": k, "x": -dx / (cw / 2), "y": dy / (ch / 2)}

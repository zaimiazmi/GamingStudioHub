"""🎛 Hub Synth SFX: copyright-free sound effects generated from scratch (numpy + scipy, offline) → assets/sfx/hub_synth/.

Built once on first use (or `python -m app.synth` to rebuild). 48 kHz stereo 16-bit WAV, peak -1 dBFS. The subfolder keeps
them out of the Shorts SFX picker (which only reads assets/sfx/*). Used by the Long-Form builder: pop on pop-up text,
whoosh on the cold-open glitch.
"""
import wave

import numpy as np
from scipy import signal

from .config import SFX

DIR = SFX / "hub_synth"
SR = 48000
rng = np.random.default_rng(7)  # same sounds every rebuild


def _t(d):
    return np.arange(int(SR * d)) / SR


def _env(n, a=0.005, r=None, curve=4.0):
    """Fast attack, exponential release."""
    e = np.ones(n)
    k = max(1, int(SR * a))
    e[:k] = np.linspace(0, 1, k)
    rel = np.linspace(0, 1, n - k)
    e[k:] = np.exp(-curve * rel)
    return e


def _sweep(f0, f1, d, kind="exp"):
    t = _t(d)
    f = f0 * (f1 / f0) ** (t / d) if kind == "exp" else np.linspace(f0, f1, len(t))
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def _bp(x, lo, hi):
    return signal.sosfilt(signal.butter(2, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def _lp(x, f):
    return signal.sosfilt(signal.butter(4, f, "lowpass", fs=SR, output="sos"), x)


def _noise(d):
    return rng.standard_normal(int(SR * d))


def boom():
    d = 1.4
    x = _sweep(110, 38, d) * _env(int(SR * d), curve=3.5)
    click = _lp(_noise(0.03), 3000) * np.linspace(1, 0, int(SR * 0.03))
    x[:len(click)] += 0.6 * click
    return np.tanh(2.2 * x)


def impact():
    d = 0.7
    n = int(SR * d)
    return np.tanh(1.8 * (0.8 * _sweep(90, 45, d) + 0.7 * _lp(_noise(d), 1200)) * _env(n, curve=7))


def whoosh(d=0.7, f0=300, f1=4000):
    n = int(SR * d)
    x = _noise(d)
    out = np.zeros(n)
    hop = 512
    centres = f0 * (f1 / f0) ** np.sin(np.linspace(0, np.pi, n // hop + 1))  # up then down
    for i in range(0, n, hop):  # time-varying band-pass
        c = centres[i // hop]
        seg = _bp(x[max(0, i - 2048):i + hop], max(60, c * 0.6), min(SR / 2 - 100, c * 1.6))[-hop:]
        out[i:i + len(seg)] = seg[:n - i]
    return out * np.sin(np.linspace(0, np.pi, n)) ** 1.5


def riser():
    d = 2.0
    n = int(SR * d)
    sw = _sweep(180, 1800, d) + 0.5 * _sweep(360, 3600, d)
    x = 0.6 * sw + 0.5 * whoosh(d, 400, 6000)
    return x * np.linspace(0, 1, n) ** 2.5


def ding():
    d = 1.2
    t = _t(d)
    x = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1320, 1), (2640, 0.35), (3960, 0.18), (1980, 0.12)))
    return x * _env(len(t), a=0.002, curve=5)


def pop():
    d = 0.09
    return _sweep(500, 1400, d) * _env(int(SR * d), a=0.001, curve=6)


def blip():
    d = 0.12
    return signal.square(2 * np.pi * 880 * _t(d)) * 0.5 * _env(int(SR * d), a=0.001, curve=3)


def glitch():
    d = 0.6
    n = int(SR * d)
    x = np.zeros(n)
    i = 0
    while i < n:
        L = int(SR * rng.uniform(0.015, 0.07))
        kind = rng.integers(3)
        seg = _noise(L / SR) if kind == 0 else signal.square(2 * np.pi * rng.uniform(80, 1200) * _t(L / SR)) if kind == 1 else np.zeros(L)
        x[i:i + L] = (np.round(seg[:n - i] * 4) / 4) * rng.uniform(0.3, 1)  # bit-crushed
        i += L
    return x


def heartbeat():
    out = []
    for _ in range(2):
        for gap in (0.18, 0.55):
            th = np.sin(2 * np.pi * 55 * _t(0.14)) * _env(int(SR * 0.14), a=0.004, curve=6)
            out += [th, np.zeros(int(SR * gap))]
    return np.tanh(2.5 * np.concatenate(out))


def ticktock():
    out = []
    for i in range(4):
        f = 2600 if i % 2 == 0 else 1900
        c = _bp(_noise(0.02), f * 0.7, f * 1.3) * _env(int(SR * 0.02), a=0.0005, curve=8)
        out += [c, np.zeros(int(SR * 0.48))]
    return np.concatenate(out)


def fail():
    d = 0.9
    t = _t(d)
    f = 520 * (150 / 520) ** (t / d) * (1 + 0.04 * np.sin(2 * np.pi * 6 * t))  # sad wobble down
    x = signal.sawtooth(2 * np.pi * np.cumsum(f) / SR)
    return _lp(x, 2200) * _env(len(t), a=0.01, curve=1.5)


SOUNDS = {"boom": boom, "impact": impact, "whoosh": whoosh, "swoosh": lambda: whoosh(0.32, 600, 7000), "riser": riser,
          "ding": ding, "pop": pop, "blip": blip, "glitch": glitch, "heartbeat": heartbeat, "ticktock": ticktock, "fail": fail}


def _write(x, path, peak_db=-1.0):
    x = np.nan_to_num(x)
    x = x / (np.abs(x).max() or 1) * 10 ** (peak_db / 20)
    fade = min(len(x), int(SR * 0.004))
    x[-fade:] *= np.linspace(1, 0, fade)  # no click at the end
    pcm = (np.repeat(x[:, None], 2, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def path(name):
    """WAV of one synth sound (built on first use)."""
    f = DIR / "hub_{}.wav".format(name)
    if not f.is_file():
        DIR.mkdir(parents=True, exist_ok=True)
        _write(SOUNDS[name](), f)
    return f


def build_all(force=False):
    out = []
    for n in SOUNDS:
        f = DIR / "hub_{}.wav".format(n)
        if force and f.exists():
            f.unlink()
        out.append(path(n))
    return out


if __name__ == "__main__":
    for f in build_all(force=True):
        print(f)

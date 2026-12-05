"""📐 Template Draft Builder: Zaimi's own CapCut draft (intro, BGM, Subscribe stickers…) as a template for a new raw video.

The template draft is READ-ONLY: its folder is copied to a NEW draft, then the copy's timeline is rewritten:
- main video track → the raw video cut where the Mic/Mix WAVEFORM is flat (tracks.voice_segments), Basic or Performative,
- BGM track → the template's song looped to the new length (same volume),
- sticker tracks → the template's stickers repeated at the template's rhythm (every ~3.5 min),
- intro tracks (logo, intro sound) → untouched.
Never exports; Zaimi reviews the draft in CapCut.
"""
import copy
import json
import re
import shutil
import time
import uuid
from pathlib import Path

from . import media, tracks
from .capcutdraft import backup
from .config import EXPORTS_LONG, capcut_path
from .store import stamp

US = 1_000_000
ZOOM = 1.25  # punch-in scale on loud voice moments (Performative)

# Edit modes: Basic = only cut where the mic waveform is flat (Zaimi's own "cut here" marks), keep every sound he makes.
# Performative = tighter pauses, best moments to Target, punch-in zooms on his loudest reactions. Both cut on HIS VOICE only.
MODES = {
    "basic": dict(target_min=0, gap=1.5, pad=0.5, zoom=False, sfx="off", coldopen=False, popups=False),
    "performative": dict(target_min=12, gap=0.7, pad=0.2, zoom=True, sfx="sedang", coldopen=True, popups=True),
}
OPTS = ("mode", "target_min", "gap", "pad", "mic_db", "zoom", "bgm", "stickers", "kasar", "sfx", "fill", "coldopen", "popups", "retake", "introoutro")
SFX_VOL = 0.5  # SFX under the boosted voice; adjust per clip in CapCut
KASAR = ("off", "list", "bleep", "mute", "cut")  # 🤬 what to do with bahasa kasar


def opts(d):
    """Request/settings dict → build() keyword options (mode preset first, then whatever the user set)."""
    mode = d.get("mode") if d.get("mode") in MODES else "basic"
    o = dict(MODES[mode], mode=mode, mic_db=9.0, bgm=True, stickers=True, fill=True, introoutro=True)
    for k in ("target_min", "gap", "pad", "mic_db"):
        if d.get(k) not in (None, ""):
            o[k] = float(d[k])
    for k in ("zoom", "bgm", "stickers", "fill", "coldopen", "popups", "introoutro"):
        if d.get(k) is not None:
            o[k] = d[k] in (True, 1, "1", "true", "on")
    o["gap"] = o["gap"] or 1.5
    o["kasar"] = d.get("kasar") if d.get("kasar") in KASAR else "off"
    o["retake"] = d.get("retake") if d.get("retake") in ("off", "mark", "cut") else "off"
    if d.get("sfx") in ("off", "sikit", "sedang", "banyak"):
        o["sfx"] = d["sfx"]
    return o


def _uid():
    return str(uuid.uuid4()).upper()


def templates():
    """CapCut drafts that can serve as a template: 16:9, with a long video segment."""
    out = []
    root = capcut_path()
    for d in sorted(root.iterdir(), key=lambda p: -p.stat().st_mtime) if root.is_dir() else []:
        f = d / "draft_info.json"
        if d.is_dir() and f.is_file() and not re.search(r" - edit \d{8}-\d{6}$", d.name):  # skip drafts the Hub made
            try:
                j = json.loads(f.read_text("utf-8"))
            except (ValueError, OSError):
                continue  # encrypted / broken draft
            if (j.get("canvas_config") or {}).get("ratio") == "16:9" and j.get("tracks"):
                out.append(d.name)
    return out


def _index(mats):
    return {m["id"]: (k, m) for k, lst in mats.items() if isinstance(lst, list) for m in lst if isinstance(m, dict) and "id" in m}


def _clone(seg, mats, idx, own_material=False):
    """Copy a segment with fresh ids for itself and its extra materials (speed, canvas…) so CapCut sees separate clips."""
    s = copy.deepcopy(seg)
    s["id"] = _uid()
    refs = []
    for r in s.get("extra_material_refs", []):
        if r in idx:
            kind, m = idx[r]
            m2 = copy.deepcopy(m)
            m2["id"] = _uid()
            mats[kind].append(m2)
            refs.append(m2["id"])
        else:
            refs.append(r)
    s["extra_material_refs"] = refs
    if own_material and s.get("material_id") in idx:
        kind, m = idx[s["material_id"]]
        m2 = copy.deepcopy(m)
        m2["id"] = _uid()
        mats[kind].append(m2)
        s["material_id"] = m2["id"]
    return s


def _split(segs, wins):
    """Split kept segments at time windows → [(start, end, inside_a_window)], timing unchanged."""
    out = []
    for s, e in segs:
        t = s
        for a, b in sorted(wins):
            a, b = max(a, t), min(b, e)
            if b - a < 0.05:
                continue
            if a > t:
                out.append((t, a, False))
            out.append((a, b, True))
            t = b
        if e > t:
            out.append((t, e, False))
    return out


def _timeline(segs, start):
    """Source second → draft second, for the kept segments (None if that moment was cut)."""
    def f(x):
        pos = start
        for s, e in segs:
            if s <= x < e:
                return pos + x - s
            pos += e - s
        return None
    return f


FONT_DIR = Path.home() / "Poppins"  # Zaimi's house font: every text the Hub adds is Poppins
FONTS = {"bold": "Poppins-Bold.ttf", "extrabold": "Poppins-ExtraBold.ttf"}
_fonts_used = set()


def _font(weight, fdir):
    """Poppins file (copied into the draft at the end of build) → its path inside the draft, or None if not on this Mac."""
    f = FONT_DIR / FONTS[weight]
    if not f.is_file():
        return None
    _fonts_used.add(f)
    return str(Path(fdir) / f.name)


def _texts(d, mats, notes, name, color, y, size=None, dur=3.0, stroke=False, font=None):
    """Add a text track: (draft second, text) notes on the video, built from /data/capcut_text_proto.json (a text clip
    copied read-only from one of Zaimi's drafts). Returns how many were placed."""
    from .config import ROOT
    f = ROOT / "data" / "capcut_text_proto.json"
    if not notes or not f.is_file():
        return 0
    proto = json.loads(f.read_text("utf-8"))
    tr = copy.deepcopy(proto["track"])
    tr.update(id=_uid(), name=name, is_default_name=False, segments=[])
    notes = sorted(notes)
    for i, (x, text) in enumerate(notes):
        dt = min(dur, (notes[i + 1][0] - x) if i + 1 < len(notes) else dur)
        if dt < 0.3:
            continue
        m = copy.deepcopy(proto["material"])
        c = json.loads(m["content"])
        st = c["styles"][0]
        st["range"] = [0, len(text)]
        st["fill"]["content"]["solid"]["color"] = color
        if size:
            st["size"] = size
        if stroke:
            st["strokes"] = [{"content": {"render_type": "solid", "solid": {"color": [0, 0, 0]}}, "width": 0.12}]
            m.update(border_color="#000000", border_width=0.12, border_alpha=1.0)
        if font:
            st["font"] = {"path": font, "id": ""}
            m.update(font_path=font, font_title="Poppins", font_name="Poppins", font_id="", font_resource_id="")
        m["fonts"] = []  # no brand-font link (the proto's came from a retired workspace)
        c.update(text=text, styles=[st])
        m.update(id=_uid(), content=json.dumps(c, ensure_ascii=False), base_content="", recognize_text="")
        mats.setdefault("texts", []).append(m)
        refs = []
        for e in proto["extras"]:
            em = copy.deepcopy(e["material"])
            em["id"] = _uid()
            mats.setdefault(e["kind"], []).append(em)
            refs.append(em["id"])
        s = copy.deepcopy(proto["segment"])
        s.update(id=_uid(), material_id=m["id"], extra_material_refs=refs, target_timerange=_tr(x, dt))
        s["clip"]["transform"] = {"x": 0.0, "y": y}
        tr["segments"].append(s)
    d["tracks"].append(tr)
    return len(tr["segments"])


def _hub_sfx(d, mats, idx, proto, adir, items):
    """Add Hub synth SFX [(sound name, draft second, volume)] to the 'Hub SFX' audio track (made if missing). The WAVs are
    copied next to the extracted tracks so localize_audio() moves them into the draft (CapCut is sandboxed)."""
    from . import synth
    ptrack, pseg, pmat = proto
    tr = next((x for x in d["tracks"] if x.get("name") == "Hub SFX"), None)
    if tr is None:
        tr = copy.deepcopy(ptrack)
        tr.update(id=_uid(), name="Hub SFX", is_default_name=False, segments=[])
        d["tracks"].append(tr)
    made = {}
    for name, at_, vol in items:
        if name not in made:
            src = synth.path(name)
            dst = Path(adir) / src.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            dur = media.probe(dst)["duration"]
            m = copy.deepcopy(pmat)
            m.update(id=_uid(), local_material_id=str(uuid.uuid4()), unique_id="", music_id=str(uuid.uuid4()), path=str(dst),
                     name=dst.name, duration=int(dur * US), type="extract_music", category_name="local")
            mats["audios"].append(m)
            made[name] = (m, dur)
        m, dur = made[name]
        c = _clone(pseg, mats, idx)
        c.update(material_id=m["id"], volume=vol)
        c["source_timerange"], c["target_timerange"] = _tr(0, dur), _tr(max(0.0, at_), dur)
        tr["segments"].append(c)
    tr["segments"].sort(key=lambda s: s["target_timerange"]["start"])
    return tr


def _remarks(d, mats, notes, log=lambda *a, **k: None, font=None):
    """Red notes at the top of the frame for Zaimi to check, then delete in CapCut."""
    n = _texts(d, mats, notes, "Remarks", [1.0, 0.25, 0.25], 0.78, font=font)
    if n:
        log("📝 Remarks track: {} notes (delete each once checked)".format(n))


def _zoom_pieces(segs, zooms, before=0.2, hold=2.2):
    """Split kept segments at the zoom windows → [(start, end, zoomed)]; tiny slivers (< 0.4 s) are not split off."""
    out = []
    for s, e in segs:
        cuts = [(max(s, p - before), min(e, p + hold)) for p in zooms if s < p < e]
        t = s
        for a, b in cuts:
            if b - a < 0.8:
                continue
            if a - t < 0.4:
                a = t
            if e - b < 0.4:
                b = e
            if a > t:
                out.append((t, a, False))
            out.append((a, b, True))
            t = b
        if e > t:
            out.append((t, e, False))
    return out


def _tr(start, dur):
    return {"start": int(round(start * US)), "duration": int(round(dur * US))}


def tighten(src, segs, target, log=lambda *a, **k: None):
    """Keep only the best moments until the video is ~target seconds: dialogue is grouped into ~30-60s blocks, each block
    scored like the Shorts highlight detector (panic / funny / epic / story keywords, loud spikes, fast talk), then the top
    blocks are kept in timeline order. First and last block (opening + ending) always stay."""
    import numpy as np
    from . import highlights
    total = sum(e - s for s, e in segs)
    if not target or total <= target * 1.05:
        return segs
    log("Tight cut: {:.0f} min → ~{:.0f} min, picking the best moments…".format(total / 60, target / 60))
    audio = highlights.load_audio(src, media.which("ffmpeg"))
    db = highlights.energy_db(audio)
    words, _, _ = media.transcribe_cached(src, audio, "large-v3-turbo", media.ZAIMI_PROMPT, None, log)
    del audio
    sc = np.zeros(len(db))
    for v in highlights.VIBES:
        x = highlights.vibe_scores(v, db, words, None)[0]
        sc += x / (x.max() or 1.0)
    blocks, cur = [], []
    for s, e in segs:  # ~30-60s blocks, never splitting a dialogue segment
        cur.append((s, e))
        if sum(b - a for a, b in cur) >= 30 or (len(segs) and (s, e) == segs[-1]):
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)

    def score(b):
        lo, hi = int(b[0][0] / highlights.HOP), int(b[-1][1] / highlights.HOP) + 1
        n = sum(1 for w in words if b[0][0] <= w.start < b[-1][1])
        return float(sc[lo:hi].mean() if hi > lo else 0) + 0.1 * n / max(b[-1][1] - b[0][0], 1)

    keep = {0, len(blocks) - 1}
    for i in sorted(range(len(blocks)), key=lambda i: -score(blocks[i])):
        if sum(sum(e - s for s, e in blocks[k]) for k in keep) >= target:
            break
        keep.add(i)
    out = [x for i in sorted(keep) for x in blocks[i]]
    log("  kept {} of {} blocks → {:.1f} min".format(len(keep), len(blocks), sum(e - s for s, e in out) / 60))
    media.free_ram()
    return out


def combine(parts, out, log=lambda *a, **k: None):
    """p1 + p2 + … → one video (stream copy, no re-encode: every track and the quality stay as recorded)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    def layout(f):
        r = media.run([media.which("ffprobe"), "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,sample_rate,channels",
                       "-of", "json", str(f)])
        return [tuple(sorted(s.items())) for s in json.loads(r.stdout).get("streams", [])]
    lay = [layout(p) for p in parts]
    if any(x != lay[0] for x in lay[1:]):
        raise RuntimeError("Parts were recorded with different settings (tracks/codecs differ) — can't join them losslessly.")
    lst = out.with_suffix(".txt")
    lst.write_text("".join("file '{}'\n".format(str(p).replace("'", "'\\''")) for p in parts), "utf-8")
    log("🔗 Joining {} parts → one video: {}".format(len(parts), " + ".join(Path(p).name for p in parts)))
    media.run([media.which("ffmpeg"), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-map", "0",
               "-c", "copy", "-movflags", "+faststart", str(out)])
    lst.unlink()
    return out


def build(template, src, log=lambda *a, **k: None, name=None, sticker_every=210.0, target_min=0, gap=1.5, pad=0.5, mic_db=9.0,
          mode="basic", zoom=False, bgm=True, stickers=True, kasar="off", sfx="off", fill=True, coldopen=False, popups=False, retake="off", introoutro=True):
    """New CapCut draft from `template` (draft folder name) with `src` cut to its dialogue, then to ~target_min minutes
    of best moments (0 = keep all dialogue). Returns the new draft name."""
    root = capcut_path()
    tdir = root / template
    tj = json.loads((tdir / "draft_info.json").read_text("utf-8"))
    parts = [Path(x) for x in src] if isinstance(src, (list, tuple)) else [Path(src)]
    joined = None
    if len(parts) > 1:  # "Video p1" + "Video p2" → one episode
        from .longform import part_of
        base = part_of(parts[0])[0] or parts[0].stem
        label = "{} (p{})".format(base, "+p".join(str(part_of(p)[1]) for p in parts))
        name = name or "{} - edit {}".format(re.sub(r"[^\w\- !()+]", "", label)[:60].strip(), stamp())
        joined = combine(parts, EXPORTS_LONG / re.sub(r"[^\w\-]", "_", name) / (re.sub(r"[^\w\- ()+]", "", label) + parts[0].suffix), log)
        src = joined
    src = Path(src) if joined else parts[0]
    info = media.probe(src)
    name = name or "{} - edit {}".format(re.sub(r"[^\w\- !()]", "", src.stem)[:50].strip(), stamp())
    adir = EXPORTS_LONG / re.sub(r"[^\w\-]", "_", name) / "audio"  # extracted tracks live here (CapCut links to them)
    fdir = root / name / "Resources" / "hub_fonts"  # Poppins is copied here (CapCut is sandboxed)
    _fonts_used.clear()
    log("Analysing every audio track of {} (full waveform)…".format(src.name))
    rows, cut = tracks.analyze(src, info["duration"], log, outdir=adir)
    if not cut:
        raise RuntimeError("No dialogue track found (no Mic or Mix stream) — can't cut this video by speech.")
    log("✂️ {} edit · cutting on YOUR VOICE: Track {} ({}) · flat > {}s removed · {}s padding".format(
        mode.capitalize(), cut["index"] + 1, cut["label"], gap, pad))
    env = tracks.voice_wave(src, cut["index"])  # the waveform itself says where Zaimi is silent (flat)
    segs, thr = tracks.voice_segments(env, info["duration"], gap=gap, pad=pad)
    log("  wave is 'flat' below {:.0f} dB{}".format(thr, "" if cut["role"] == "mic" else " (voice+game mix: quiet game counts as flat)"))
    kept = sum(e - s for s, e in segs)
    log("  keeping {:.0f}s of {:.0f}s ({:.0%}) in {} clips".format(kept, info["duration"], kept / max(info["duration"], 1), len(segs)))
    if not segs:
        raise RuntimeError("Nothing left after the dialogue cut.")
    hits = []
    if kasar != "off":
        from . import profanity
        hits = profanity.find(src, log)
        log("  🤬 {} bahasa kasar found{}".format(len(hits), "" if hits else " — clean 👍"))
        if kasar == "cut" and hits:
            segs = [(s, e) for s, e, bad in _split(segs, [(a - 0.15, b + 0.15) for a, b, _ in hits]) if not bad and e - s >= 0.1]
    rts = []
    if retake != "off":  # 🔁 phrases said twice: a pause before the 2nd time = a stumble (cut), none = emphasis (keep)
        from . import retakes
        rts = retakes.find(src, env, log)
        log("  🔁 {} repeated phrases · {} look like retakes".format(len(rts), sum(r["retake"] for r in rts)))
        if retake == "cut":
            bad = [(r["start"] - 0.05, r["again"] - 0.05) for r in rts if r["retake"]]
            segs = [(s, e) for s, e, b in _split(segs, bad) if not b and e - s >= 0.1]
    outs = []
    if introoutro:  # ✂️ "3, 2, 1, start" sync countdown + outro stumbles ("selamat menikmati, selamat menikmati")
        from . import retakes as rtk
        cd, outs = rtk.intro_outro(src, log)
        if cd:
            segs = [(max(s, cd), e) for s, e in segs if e > cd + 0.1]
            log("  ✂️ Intro countdown cut: video starts at {}:{:02d}".format(int(cd) // 60, int(cd) % 60))
        if outs:
            segs = [(s, e) for s, e, b in _split(segs, [(r["start"] - 0.05, r["again"] - 0.05) for r in outs]) if not b and e - s >= 0.1]
            log("  ✂️ Intro/outro: {} repeat(s) cut, last try kept — {}".format(len(outs), ", ".join("“{}”".format(r["text"]) for r in outs)))
    segs = tighten(src, segs, (target_min or 0) * 60, log)

    d = copy.deepcopy(tj)
    mats = d["materials"]
    idx = _index(mats)
    vids = [t for t in d["tracks"] if t["type"] == "video" and t["segments"]]
    main = max(vids, key=lambda t: max(s["target_timerange"]["duration"] for s in t["segments"]))  # the raw gameplay track
    seg0 = max(main["segments"], key=lambda s: s["target_timerange"]["duration"])
    vm = idx[seg0["material_id"]][1]
    vm.update(path=str(src), material_name=src.name, duration=int(info["duration"] * US),
              width=info.get("width") or vm.get("width"), height=info.get("height") or vm.get("height"))
    at = seg0["target_timerange"]["start"] / US  # keep the template's intro gap
    zooms = tracks.voice_peaks(env, segs) if zoom else []
    fr = None
    if fill:  # 🖼 no black bars / window title bar: zoom + shift so the game fills the 16:9 canvas
        from . import framing
        cv = d.get("canvas_config") or {}
        box = framing.content_box(src, info["duration"])
        fr = framing.fill(box, cv.get("width") or 1920, cv.get("height") or 1080)
        log("🖼 Fill frame: game area {}x{} of {}x{} → {}".format(box[2], box[3], box[4], box[5],
            "zoom {:.0%}".format(fr["scale"]) if fr else "already full"))
    base = fr or {"scale": 1.0, "x": 0.0, "y": 0.0}
    new = []
    for s, e, z in _zoom_pieces(segs, zooms):
        c = _clone(seg0, mats, idx)
        c["source_timerange"], c["target_timerange"] = _tr(s, e - s), _tr(at, e - s)
        k = base["scale"] * (ZOOM if z else 1.0)  # punch-in zooms on top of the fill (toward the centre)
        clip = c.setdefault("clip", {})
        clip["scale"] = {"x": k, "y": k}
        clip["transform"] = {"x": base["x"] * (ZOOM if z else 1.0), "y": base["y"] * (ZOOM if z else 1.0)}
        new.append(c)
        at += e - s
    if zooms:
        log("🔍 Punch-in zoom ({:.0%}) on {} loud reactions".format(ZOOM, len(zooms)))
    main["segments"] = new
    for c in new:
        c["volume"] = 0.0  # the video's built-in audio is muted: every track has its own audio track below

    # one CapCut audio track per real stream (Mic / Game / Discord / Mix), cut at the same timestamps as the video
    stream_tracks = set()
    auds0 = [t for t in d["tracks"] if t["type"] == "audio" and t["segments"]]
    if auds0:
        proto_track = max(auds0, key=lambda t: len(t["segments"]))
        proto_seg = proto_track["segments"][0]
        proto_mat = idx[proto_seg["material_id"]][1]
        has_mic = any(r["role"] == "mic" for r in rows)
        order = {"mic": 0, "mix": 1, "discord": 2, "game": 3}
        for r in sorted((r for r in rows if r.get("wav")), key=lambda r: order.get(r["role"], 9)):
            if r["role"] == "mix" and has_mic:
                continue  # a clean mic exists: the mix would double the voice
            vol = 0.0 if r["role"] == "game" and not has_mic else 1.0  # mix already carries the game: game track starts muted
            if r["role"] in ("mic", "mix"):
                vol = 10 ** (float(mic_db or 0) / 20)  # Zaimi's voice boost (+9 dB = x2.82, CapCut's volume is linear)
            m = copy.deepcopy(proto_mat)
            m.update(id=_uid(), local_material_id=str(uuid.uuid4()), unique_id="", music_id=str(uuid.uuid4()), path=r["wav"],
                     name=Path(r["wav"]).name, duration=int(info["duration"] * US), type="extract_music", category_name="local")
            mats["audios"].append(m)
            idx[m["id"]] = ("audios", m)
            tr = copy.deepcopy(proto_track)
            tr.update(id=_uid(), name=r["role"].capitalize(), is_default_name=False, segments=[])
            pos = seg0["target_timerange"]["start"] / US
            hush = r["role"] in ("mic", "mix") and kasar in ("bleep", "mute")
            for s_, e_, bad in _split(segs, [(a - 0.05, b + 0.05) for a, b, _ in hits] if hush else []):
                c = _clone(proto_seg, mats, idx)
                c.update(material_id=m["id"], volume=0.0 if bad else vol)
                c["source_timerange"], c["target_timerange"] = _tr(s_, e_ - s_), _tr(pos, e_ - s_)
                tr["segments"].append(c)
                pos += e_ - s_
            d["tracks"].append(tr)
            stream_tracks.add(tr["id"])
            log("Audio track '{}': Track {} ({}){}".format(tr["name"], r["index"] + 1, r["label"], " · muted (inside the mix)" if vol == 0 else " · {:+.0f} dB".format(mic_db) if r["role"] in ("mic", "mix") and mic_db else ""))
    end = at
    notes = []  # 📝 Remarks for Zaimi to check + delete
    if outs:
        tl = _timeline(segs, seg0["target_timerange"]["start"] / US)
        notes += [(max(0.0, tl(r["again"]) - 0.3), "ULANG INTRO/OUTRO: dah potong ({})".format(r["text"].strip(" .,!?").lower()[:40]))
                  for r in outs if tl(r["again"]) is not None]
    if rts:
        tl = _timeline(segs, seg0["target_timerange"]["start"] / US)
        for r in rts:
            cut_ = retake == "cut" and r["retake"]
            x = tl(r["again"] if cut_ else r["start"])
            if x is not None:
                notes.append((max(0.0, x - 0.3), "ULANG: {} ({})".format(r["text"].strip(" .,!?").lower()[:40],
                              "dah potong" if cut_ else "retake? semak" if r["retake"] else "sengaja? semak")))
    if hits:
        tl = _timeline(segs, seg0["target_timerange"]["start"] / US)
        shown = [(tl(a), b - a, w) for a, b, w in hits if tl(a) is not None]
        log("🤬 Bahasa kasar ({}): {}".format({"list": "check these in CapCut", "bleep": "bleeped", "mute": "muted", "cut": "cut out"}[kasar],
            ", ".join("{}:{:02d} “{}”".format(int(x) // 60, int(x) % 60, w) for x, _, w in shown) if kasar != "cut" else len(hits)))
        if kasar == "bleep" and shown and auds0:
            beep = Path(adir) / "bleep.wav"
            media.run([media.which("ffmpeg"), "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=1000:duration=3",
                       "-af", "volume=0.25", "-ar", "48000", "-ac", "2", str(beep)])
            m = copy.deepcopy(proto_mat)
            m.update(id=_uid(), local_material_id=str(uuid.uuid4()), unique_id="", music_id=str(uuid.uuid4()), path=str(beep),
                     name="bleep.wav", duration=3 * US, type="extract_music", category_name="local")
            mats["audios"].append(m)
            tr = copy.deepcopy(proto_track)
            tr.update(id=_uid(), name="Bleep", is_default_name=False, segments=[])
            for x, dur, _ in shown:
                c = _clone(proto_seg, mats, idx)
                c.update(material_id=m["id"], volume=1.0)
                dur = min(max(dur + 0.1, 0.3), 3.0)
                c["source_timerange"], c["target_timerange"] = _tr(0, dur), _tr(max(0.0, x - 0.05), dur)
                tr["segments"].append(c)
            d["tracks"].append(tr)
            stream_tracks.add(tr["id"])
        if kasar != "cut":
            notes += [(max(0.0, x - 0.3), "KASAR: {} ({})".format(w.strip(" .,!?").lower(), {"list": "semak", "bleep": "dah bleep",
                       "mute": "dah mute"}[kasar])) for x, _, w in shown]
    if notes:
        _remarks(d, mats, notes, log, font=_font("bold", fdir))
    if sfx != "off" and auds0:  # 🔊 Auto SFX on his big reactions, linked from his own SFX folder (read-only)
        from . import sfx as sfxlib
        picks = sfxlib.pick(src, env, segs, sfx, log)
        tl = _timeline(segs, seg0["target_timerange"]["start"] / US)
        tr = copy.deepcopy(proto_track)
        tr.update(id=_uid(), name="SFX", is_default_name=False, segments=[])
        mats_by_path, placed, last = {}, [], -9.0
        for x, mood, f in picks:
            at_ = tl(x)
            if at_ is None or at_ < last + 0.5:
                continue
            dur = min(sfxlib.length(f), sfxlib.MAX_LEN, end - at_)
            if dur < 0.2:
                continue
            if f not in mats_by_path:
                m = copy.deepcopy(proto_mat)
                m.update(id=_uid(), local_material_id=str(uuid.uuid4()), unique_id="", music_id=str(uuid.uuid4()), path=str(f),
                         name=f.name, duration=int(sfxlib.length(f) * US), type="extract_music", category_name="local")
                mats["audios"].append(m)
                mats_by_path[f] = m
            c = _clone(proto_seg, mats, idx)
            c.update(material_id=mats_by_path[f]["id"], volume=SFX_VOL)
            c["source_timerange"], c["target_timerange"] = _tr(0, dur), _tr(at_, dur)
            tr["segments"].append(c)
            placed.append("{}:{:02d} {} ({})".format(int(at_) // 60, int(at_) % 60, f.stem[:24], mood))
            last = at_ + dur
        if tr["segments"]:
            d["tracks"].append(tr)
            stream_tracks.add(tr["id"])
        log("🔊 Auto SFX ({}): {} — {}".format(sfx, len(placed), ", ".join(placed) or "no big reactions found"))
    if popups:  # 💬 big yellow words when he shouts "alamak", "lari", "weh"…
        from . import hype
        tl = _timeline(segs, seg0["target_timerange"]["start"] / US)
        pops = [(tl(x), w) for x, w in hype.popups(src, env, segs, log=log) if tl(x) is not None]
        n = _texts(d, mats, pops, "Pop-up", [1.0, 0.85, 0.1], 0.35, size=16, dur=1.2, stroke=True, font=_font("extrabold", fdir))
        if pops and auds0:
            stream_tracks.add(_hub_sfx(d, mats, idx, (proto_track, proto_seg, proto_mat), adir, [("pop", x, 0.6) for x, _ in pops])["id"])
        log("💬 Pop-up text: {} — {}".format(n, ", ".join("{}:{:02d} {}".format(int(x) // 60, int(x) % 60, w) for x, w in pops[:12]) or "no shouted keywords"))
    log("Main video: {} clips, {:.0f}s ({}m{:02d}s)".format(len(new), end, int(end) // 60, int(end) % 60))

    # BGM: the audio track with the most segments (template's looped song) → loop over the new length
    auds = [t for t in d["tracks"] if t["type"] == "audio" and t["segments"] and t["id"] not in stream_tracks]
    bgm_on, bgm = bgm, max(auds, key=lambda t: (len(t["segments"]), sum(s["target_timerange"]["duration"] for s in t["segments"])), default=None)
    if bgm and not bgm_on:
        d["tracks"].remove(bgm)
        log("BGM: off (removed)")
    elif bgm and len(bgm["segments"]) > 1:
        b0 = bgm["segments"][0]
        song = idx[b0["material_id"]][1]
        length = song.get("duration", 0) / US or b0["source_timerange"]["duration"] / US
        t, out = b0["target_timerange"]["start"] / US, []
        while t < end - 0.5:
            dur = min(length, end - t)
            c = _clone(b0, mats, idx)
            c["source_timerange"], c["target_timerange"] = _tr(0, dur), _tr(t, dur)
            out.append(c)
            t += dur
        bgm["segments"] = out
        log("BGM: {} looped {}x (volume {:.0%})".format(song.get("name", "song"), len(out), b0.get("volume", 1)))

    # stickers: the busiest sticker track repeats every ~3.5 min; other sticker tracks keep what still fits
    stk = [t for t in d["tracks"] if t["type"] == "sticker" and t["segments"]]
    if stk and not stickers:
        for tr in stk:
            tr["segments"] = []
        log("Subscribe stickers: off")
    elif stk:
        rep = max(stk, key=lambda t: len(t["segments"]))
        s0 = rep["segments"][0]
        starts = sorted(s["target_timerange"]["start"] / US for s in rep["segments"])
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        every = sum(gaps) / len(gaps) if gaps else sticker_every
        t, out = starts[0], []
        while t + s0["target_timerange"]["duration"] / US < end - 5:
            c = _clone(s0, mats, idx, own_material=True)
            c["target_timerange"] = _tr(t, s0["target_timerange"]["duration"] / US)
            out.append(c)
            t += every
        rep["segments"] = out
        taken = [c["target_timerange"]["start"] / US for c in out]
        for tr in stk:
            if tr is not rep:  # keep what still fits and isn't within 60s of a repeated sticker (no double Subscribe)
                tr["segments"] = [s for s in tr["segments"] if (s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / US < end
                                  and all(abs(s["target_timerange"]["start"] / US - x) > 60 for x in taken)]
        log("Subscribe stickers: {} (every {:.0f}s)".format(len(out), every))

    if coldopen:  # 🎬 his loudest ~6 s first, a TV-static glitch, then the template intro as usual
        from . import hype
        tz = hype.teaser(env, segs)
        g = hype.glitch()
        if tz:
            ts, te = tz
            gl = min(hype.GLITCH_LEN, media.probe(g)["duration"]) if g else 0.0
            shift = (te - ts) + gl
            for tr_ in d["tracks"]:
                for s_ in tr_["segments"]:
                    s_["target_timerange"]["start"] += int(round(shift * US))
            c = _clone(seg0, mats, idx)
            c["source_timerange"], c["target_timerange"] = _tr(ts, te - ts), _tr(0, te - ts)
            clip = c.setdefault("clip", {})  # fill-frame look, no punch-in
            clip["scale"], clip["transform"] = {"x": base["scale"], "y": base["scale"]}, {"x": base["x"], "y": base["y"]}
            c["volume"] = 0.0
            main["segments"].insert(0, c)
            for tr_ in d["tracks"]:  # same moment on every voice/game audio track
                if tr_["type"] == "audio" and tr_.get("name") in ("Mic", "Mix", "Game", "Discord") and tr_["segments"]:
                    a = _clone(tr_["segments"][0], mats, idx)
                    a["volume"] = max(s_.get("volume", 1.0) for s_ in tr_["segments"])
                    a["source_timerange"], a["target_timerange"] = _tr(ts, te - ts), _tr(0, te - ts)
                    tr_["segments"].insert(0, a)
            if g:
                gm = copy.deepcopy(vm)
                from . import framing
                gi = framing.size(g)
                gm.update(id=_uid(), path=str(g), material_name=g.name, duration=int(media.probe(g)["duration"] * US),
                          width=gi[0], height=gi[1])
                mats["videos"].append(gm)
                c = _clone(seg0, mats, idx)
                c.update(material_id=gm["id"], volume=1.0)
                c["source_timerange"], c["target_timerange"] = _tr(0, gl), _tr(te - ts, gl)
                c["clip"]["scale"], c["clip"]["transform"] = {"x": 1.0, "y": 1.0}, {"x": 0.0, "y": 0.0}
                main["segments"].insert(1, c)
                if auds0:  # whoosh across the cut into the glitch
                    _hub_sfx(d, mats, idx, (proto_track, proto_seg, proto_mat), adir, [("whoosh", te - ts - 0.35, 0.8)])
            end += shift
            log("🎬 Cold open: {}:{:02d}–{}:{:02d} of the raw ({:.0f}s){} before the intro".format(
                int(ts) // 60, int(ts) % 60, int(te) // 60, int(te) % 60, te - ts, " + glitch" if g else ""))
    d["duration"] = int(end * US)
    d["tracks"] = [t for t in d["tracks"] if t["segments"] or t is main]

    ndir = root / name
    if ndir.exists():
        backup(ndir)  # CLAUDE.md: back up before overwriting
        shutil.rmtree(ndir)
    shutil.copytree(tdir, ndir, ignore=shutil.ignore_patterns("*.bak", "*.tmp", "patch", "template*.tmp", "audioAlg", "videoAlg"))
    localize_audio(d, ndir, adir)
    for f in _fonts_used:
        fdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, fdir / f.name)
    if joined:  # CapCut is sandboxed: the joined video lives inside the draft folder (deleted with the draft)
        vdst = ndir / "Resources" / "hub_video" / joined.name
        vdst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(joined), vdst)
        vm["path"] = str(vdst)
        try:
            joined.parent.rmdir()
        except OSError:
            pass
    text = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    for f in [ndir / "draft_info.json"] + list((ndir / "Timelines").glob("*/draft_info.json")):
        f.write_text(text, "utf-8")
    now = int(time.time() * US)
    meta_f = ndir / "draft_meta_info.json"
    meta = json.loads(meta_f.read_text("utf-8"))
    meta.update(draft_id=_uid(), draft_name=name, draft_fold_path=str(ndir), draft_root_path=str(root),
                tm_draft_create=now, tm_draft_modified=now, tm_duration=int(end * US))
    meta_f.write_text(json.dumps(meta, ensure_ascii=False), "utf-8")
    _register(root, ndir, meta, end)
    log("✓ New CapCut draft: '{}' (template '{}' untouched). Reopen CapCut to see it.".format(name, template))
    return name


def localize_audio(d, ndir, adir):
    """CapCut is a sandboxed app: it can't open files in ~/Documents. Move the extracted track WAVs into the draft's own
    folder (Resources/hub_audio) and point the draft at them."""
    dest = Path(ndir) / "Resources" / "hub_audio"
    for m in d["materials"].get("audios", []):
        p = Path(m.get("path") or "")
        if adir and str(p).startswith(str(adir)) or "/exports/long/" in str(p):
            dest.mkdir(parents=True, exist_ok=True)
            if p.is_file():
                shutil.move(str(p), dest / p.name)
            if (dest / p.name).is_file():
                m["path"] = str(dest / p.name)
    if adir and Path(adir).is_dir() and not any(Path(adir).iterdir()):
        Path(adir).rmdir()
        try:
            Path(adir).parent.rmdir()
        except OSError:
            pass


def _register(root, ndir, meta, end):
    """Add the new draft to CapCut's home list (root_meta_info.json), backed up first."""
    f = root / "root_meta_info.json"
    if not f.is_file():
        return
    from .config import ROOT
    bk = ROOT / "backups" / "capcut" / "root_meta_info__{}.json".format(stamp())
    bk.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(f, bk)
    j = json.loads(f.read_text("utf-8"))
    store = j.setdefault("all_draft_store", [])
    base = copy.deepcopy(next((x for x in store if x.get("draft_fold_path")), {}))
    base.update(draft_id=meta["draft_id"], draft_name=meta["draft_name"], draft_fold_path=str(ndir), draft_root_path=str(root),
                draft_json_file=str(ndir / "draft_info.json"), draft_cover=str(ndir / "draft_cover.jpg"),
                tm_draft_create=meta["tm_draft_create"], tm_draft_modified=meta["tm_draft_modified"], tm_duration=int(end * US),
                tm_draft_removed=0)
    store.insert(0, base)
    j["draft_ids"] = j.get("draft_ids", len(store)) + 1
    f.write_text(json.dumps(j, ensure_ascii=False), "utf-8")

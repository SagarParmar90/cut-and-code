"""Procedural SFX that land on motion events (original code, no samples, no network).

events: [{t, kind, gain}] kinds: whoosh, whoosh-big, pop, thump, tick, swish, riser, impact
Auto-derived from motion.json elements + camera punches by `events_from(motion, edit)`.
Quality note: these are clean synthetic stand-ins. Drop real CC0 hits into assets/sfx/ and map them in
references/motion/sfx-map.json to replace any kind.
"""
import numpy as np
from motion.textutil import norm
from scipy import signal as sg
from scipy.io import wavfile

FS = 48000

def _env(n, a=0.004, d=0.2):
    t = np.arange(n) / FS
    return np.minimum(1, t / a) * np.exp(-t / d)

def _noise(n, rng, lo, hi):
    x = sg.sosfilt(sg.butter(2, [lo, hi], btype="bandpass", fs=FS, output="sos"), rng.normal(size=n))
    return x / (np.std(x) + 1e-9)

def synth(kind, rng):
    if kind in ("whoosh", "whoosh-big", "swish"):
        dur = {"whoosh": .34, "whoosh-big": .6, "swish": .22}[kind]; n = int(FS * dur)
        t = np.arange(n) / FS; x = np.zeros(n)
        # swept band-pass noise: centre frequency rises then falls, amplitude peaks mid
        seg = 24; out = np.zeros(n)
        for i in range(seg):
            a, b = i * n // seg, (i + 1) * n // seg; u = (i + .5) / seg
            f = 500 + 3800 * np.sin(np.pi * u) ** 1.2 * (1.0 if kind != "whoosh-big" else .8)
            out[a:b] = _noise(b - a, rng, max(200, f * .6), min(FS / 2 - 100, f * 1.5)) * (np.sin(np.pi * u) ** 1.6)
        return out * (0.5 if kind != "whoosh-big" else 0.7)
    if kind == "pop":
        n = int(FS * .16); t = np.arange(n) / FS; f = 520 * np.exp(-t * 18) + 180
        return np.sin(2 * np.pi * np.cumsum(f) / FS) * _env(n, .002, .05) * 0.9
    if kind == "tick":
        n = int(FS * .05); return _noise(n, rng, 2500, 9000) * _env(n, .0008, .008) * .45
    if kind in ("thump", "impact"):
        n = int(FS * (.4 if kind == "thump" else .7)); t = np.arange(n) / FS; f = 90 * np.exp(-t * 9) + 38
        body = np.sin(2 * np.pi * np.cumsum(f) / FS) * _env(n, .002, .14 if kind == "thump" else .25)
        click = _noise(n, rng, 800, 6000) * _env(n, .0005, .012) * .5
        return (body + click) * (.9 if kind == "thump" else 1.0)
    if kind == "riser":
        n = int(FS * .9); t = np.arange(n) / FS; x = _noise(n, rng, 800, 9000) * (t / t[-1]) ** 2.2
        return x * .4
    return np.zeros(100)

def events_from(motion, edit=None, fps=24):
    ev = []
    ins = {"title": "whoosh", "stat": "pop", "bars": "tick", "grid": "tick", "underline": "swish", "circle": "swish",
           "arrow": "swish", "burst": "pop", "ring": "thump", "wipe": "whoosh-big", "lower": "whoosh", "text": "whoosh", "glow": None, "box": "whoosh", "image": "pop", "clip": "whoosh", "prompt": "whoosh", "steps": "whoosh", "filecard": "whoosh"}
    for el in motion.get("elements", []):
        if el.get("sfx") is False: continue
        k = el.get("sfx") or ins.get(el["type"])
        if k: ev.append({"t": el["t"][0], "kind": k, "gain": el.get("sfxGain", 1.0)})
        if el["type"] == "prompt":  # key clicks while the prompt types (spaces skipped)
            for ln in el.get("lines", []):
                cps = ln.get("cps", 14)
                for i, ch in enumerate(ln["text"]):
                    if ch != " ": ev.append({"t": ln["at"] + i / cps, "kind": "tick", "gain": .5})
            if el.get("send"): ev.append({"t": el["send"], "kind": "pop", "gain": .9})
        if el["type"] == "steps":
            for it in el.get("items", []):
                if it.get("done") is not None: ev.append({"t": it["done"], "kind": "pop", "gain": .7})
        if el["type"] == "filecard" and el.get("bar"): ev.append({"t": el["bar"][1], "kind": "pop", "gain": .9})
    # hero caption words get a soft tick
    cap = motion.get("captions")
    if cap:
        hero = {h.lower() for h in cap.get("hero", [])}
        for w in cap["words"]:
            if norm(w["w"]) in hero and not any(a <= w["s"] < b for a, b in cap.get("skip", [])):
                ev.append({"t": w["s"], "kind": "pop", "gain": .6})
    if edit:  # camera punches
        t = 0.0
        for s in edit["shots"]:
            a, b = s["frames"]; dur = (b - a) / fps
            mv = s.get("move"); mv = [mv] if isinstance(mv, dict) else (mv or [])
            for m in mv:
                if m.get("type") in ("punch-in", "settle"): ev.append({"t": t + float(m.get("at", 0)), "kind": "thump", "gain": .55})
            t += dur
    return sorted(ev, key=lambda e: e["t"])

def render(events, seconds, path, seed=11):
    rng = np.random.default_rng(seed); n = int((seconds + 1) * FS); mix = np.zeros((n, 2))
    for e in events:
        x = synth(e["kind"], rng) * e.get("gain", 1.0) * .55; i = int(e["t"] * FS)
        if i < 0 or i >= n: continue
        x = x[: n - i]; pan = rng.uniform(-.25, .25)
        mix[i:i + len(x), 0] += x * (1 - max(0, pan)); mix[i:i + len(x), 1] += x * (1 + min(0, pan))
    mix = np.tanh(mix * 1.1)
    wavfile.write(path, FS, (mix[: int(seconds * FS)] * 32767).astype(np.int16))
    return path

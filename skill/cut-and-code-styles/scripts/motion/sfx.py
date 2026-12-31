"""Sounds that land on the motion.

events: [{t, kind, gain, land}]. `land` is how long after `t` the sound's loudest moment should fall, so a whoosh peaks
as the word arrives and a riser peaks as the burst opens. Derived from motion.json by `events_from(motion, edit)`.
The sounds come from the pack in assets/sfx (see sfxpack.py). Copies of the skill without a pack stay silent in the
Cut & Code look; other styles fall back to plain generated stand-ins.
"""
import json
from pathlib import Path
import numpy as np
from motion import sfxpack
from motion.textutil import norm
from scipy import signal as sg
from scipy.io import wavfile

FS = 48000
PEAK = -22.0  # THE sound-effect level: how loud the loudest effect is in the finished reel, in dBFS. `sfxPeak` in motion.json overrides it per reel

def _env(n, a=0.004, d=0.2):
    t = np.arange(n) / FS
    return np.minimum(1, t / a) * np.exp(-t / d)

def _noise(n, rng, lo, hi):
    x = sg.sosfilt(sg.butter(2, [lo, hi], btype="bandpass", fs=FS, output="sos"), rng.normal(size=n))
    return x / (np.std(x) + 1e-9)

def synth(kind, rng):
    if kind in ("whoosh", "whoosh-big", "swish", "whip"):
        dur = {"whoosh": .34, "whoosh-big": .6, "swish": .22, "whip": .34}[kind]; n = int(FS * dur)
        t = np.arange(n) / FS; x = np.zeros(n)
        # swept band-pass noise: centre frequency rises then falls, amplitude peaks mid
        seg = 24; out = np.zeros(n)
        for i in range(seg):
            a, b = i * n // seg, (i + 1) * n // seg; u = (i + .5) / seg
            f = 500 + 3800 * np.sin(np.pi * u) ** 1.2 * (1.0 if kind != "whoosh-big" else .8)
            out[a:b] = _noise(b - a, rng, max(200, f * .6), min(FS / 2 - 100, f * 1.5)) * (np.sin(np.pi * u) ** 1.6)
        return out * (0.5 if kind != "whoosh-big" else 0.7)
    if kind in ("pop", "click", "success"):
        n = int(FS * .16); t = np.arange(n) / FS; f = 520 * np.exp(-t * 18) + 180
        return np.sin(2 * np.pi * np.cumsum(f) / FS) * _env(n, .002, .05) * 0.9
    if kind == "tick":
        n = int(FS * .05); return _noise(n, rng, 2500, 9000) * _env(n, .0008, .008) * .45
    if kind in ("thump", "impact", "glitch", "error"):
        n = int(FS * (.4 if kind == "thump" else .7)); t = np.arange(n) / FS; f = 90 * np.exp(-t * 9) + 38
        body = np.sin(2 * np.pi * np.cumsum(f) / FS) * _env(n, .002, .14 if kind == "thump" else .25)
        click = _noise(n, rng, 800, 6000) * _env(n, .0005, .012) * .5
        return (body + click) * (.9 if kind == "thump" else 1.0)
    if kind == "riser":
        n = int(FS * .9); t = np.arange(n) / FS; x = _noise(n, rng, 800, 9000) * (t / t[-1]) ** 2.2
        return x * .4
    return np.zeros(100)

LAND = {"whoosh": .1, "swish": .08, "whoosh-big": .2, "whip": .15, "riser": .4, "glitch": .03}
KINDS = {"title": "whoosh", "stat": "pop", "bars": "tick", "grid": "tick", "underline": "swish", "circle": "swish", "arrow": "swish",
         "burst": "pop", "ring": "thump", "wipe": "whoosh-big", "lower": "whoosh", "text": "whoosh", "box": "whoosh", "image": "pop",
         "clip": "whoosh", "prompt": "whoosh", "steps": "whoosh", "filecard": "whoosh", "giant": "thump", "field": "whoosh-big",
         "streak": "riser", "cutzoom": "whoosh-big", "tag": "click", "endcard": "impact", "logo": "impact", "halo": "swish", "icon": "pop", "rank": "whoosh", "bell": "swish", "crowd": "whoosh", "absorb": "riser", "equal": "whoosh", "sheet": "whoosh"}
RANK = ["impact", "whoosh-big", "whip", "riser", "glitch", "success", "thump", "whoosh", "swish", "pop", "click", "tick"]  # who wins a pile-up


def events_from(motion, edit=None, fps=24):
    ev = []
    def add(t, kind, gain=1.0, land=None): ev.append({"t": float(t), "kind": kind, "gain": gain, "land": LAND.get(kind, 0) if land is None else land})
    for el in motion.get("elements", []):
        if el.get("sfx") is False: continue
        ty, t0, t1 = el["type"], el["t"][0], el["t"][1]
        k = el.get("sfx") or KINDS.get(ty); gain = el.get("sfxGain", 1.0)
        if ty == "cutzoom":  # the peak sits on the cut inside the move
            add(t0, el.get("sfx") or ("whip" if el.get("kind") == "whip" else "whoosh-big"), gain, el.get("at", (t0 + t1) / 2) - t0); continue
        if ty == "streak":  # rise into the burst, then the burst itself
            burst = el.get("run", .5) * .8; add(t0, k, gain, burst); add(t0 + burst, "thump", gain * .8); continue
        if k: add(t0, k, gain)
        if ty == "giant": add(t0, "whoosh", gain * .7, .16)
        if ty == "prompt":  # key clicks while the prompt types (spaces skipped)
            for ln in el.get("lines", []):
                cps = ln.get("cps", 14)
                for i, ch in enumerate(ln["text"]):
                    if ch != " ": add(ln["at"] + i / cps, "tick", .8)
            if el.get("send"): add(el["send"], "click", .9)
        if ty == "look" and el.get("kind") in ("silhouette", "invert"): add(t0, "glitch", .9)
        if ty == "pills":
            for it in el.get("items", []): add(it["at"], "click", .9)
        if ty == "steps":
            for it in el.get("items", []):
                if it.get("done") is not None: add(it["done"], "click", .8)
        if ty == "rank":
            for it in el.get("items", []):
                add(it["at"], "click", .7)
                if it.get("strike") is not None: add(it["strike"], "swish", .9)
                if it.get("lit") is not None: add(it["lit"], "thump")
        for key, hit in (("mean", "thump"), ("same", "pop"), ("stampAt", "impact"), ("mark", "swish")):
            if ty in ("bell", "crowd", "sheet") and el.get(key) is not None: add(el[key], hit)
        if ty == "equal":
            for at in el.get("at", []): add(at, "thump", .8)
        if ty == "filecard" and el.get("bar"): add(el["bar"][1], "success", .9)
    # hero caption words get a soft pop
    cap = motion.get("captions")
    if cap:
        hero = {h.lower() for h in cap.get("hero", [])}
        for w in cap["words"]:
            if norm(w["w"]) in hero and not any(a <= w["s"] < b for a, b in cap.get("skip", [])): add(w["s"], "pop", .6)
    if edit:  # camera punches
        t = 0.0
        for s in edit["shots"]:
            a, b = s["frames"]
            mv = s.get("move"); mv = [mv] if isinstance(mv, dict) else (mv or [])
            for m in mv:
                if m.get("type") in ("punch-in", "settle"): add(t + float(m.get("at", 0)), "thump", .55)
            t += (b - a) / fps
    return thin(ev)


def thin(ev, gap=.07, repeat=.22):
    """Two sounds peaking together turn to mud. Of the same family keep one; a low hit under a whoosh may stay."""
    low = ("thump", "impact"); keep = []  # the same big sound twice within `repeat` seconds reads as a mistake
    for e in sorted(ev, key=lambda e: (RANK.index(e["kind"]) if e["kind"] in RANK else 99, e["t"])):
        at = e["t"] + e["land"]
        if e["kind"] != "tick" and any(k["kind"] != "tick" and (abs(k["t"] + k["land"] - at) < gap and ((k["kind"] in low) == (e["kind"] in low)) or k["kind"] == e["kind"] and e["kind"] not in ("pop", "click") and abs(k["t"] + k["land"] - at) < repeat) for k in keep): continue
        keep.append(e)
    return sorted(keep, key=lambda e: e["t"])


def render(events, seconds, path, seed=11, stand_ins=True):
    """Write the sound track. Returns which sounds were used: 'pack', 'generated' or 'none'."""
    pack = sfxpack.load(); rng = np.random.default_rng(seed); n = int((seconds + 1) * FS); mix = np.zeros((n, 2)); turn = {}
    for e in events:
        got, land = sfxpack.pick(pack, e["kind"], turn) if pack else None, e.get("land", 0)
        if got: x, peak = got; x = x * e.get("gain", 1.0)
        elif pack or not stand_ins: continue
        else:
            m = synth(e["kind"], rng); pan = rng.uniform(-.25, .25); peak = min(land, len(m) / FS / 2)
            x = m[:, None] * e.get("gain", 1.0) * .55 * np.array([1 - max(0, pan), 1 + min(0, pan)])
        x = x / max(1e-3, np.abs(x).max()) ** .5 * (.4 if e["kind"] == "tick" else 1)  # halve the spread between big and small sounds, so a low ceiling keeps the clicks
        i = int((e["t"] + land - peak) * FS)
        if i < 0: x, i = x[-i:], 0
        if i >= n or not len(x): continue
        x = x[: n - i]; mix[i:i + len(x)] += x
    mix = np.tanh(mix * .6)  # the finished level is set in render.level
    wavfile.write(path, FS, (mix[: int(seconds * FS)] * 32767).astype(np.int16))
    return "pack" if pack else "generated" if stand_ins and events else "none"


def track(project_dir, motion, seconds, path, full_scale=False):
    """The effects track of a project. `full_scale` writes it with its loudest moment at 0 dBFS, for the preview."""
    from styles import DEFAULT, expand
    ep = Path(project_dir) / "recipe.json"; edit = expand(json.loads(ep.read_text(encoding="utf-8")))[0] if ep.is_file() else None
    # the Cut & Code look only ever uses the owner's own sounds, never generated ones
    used = render(events_from(motion, edit), seconds, path, stand_ins=motion.get("style") != DEFAULT)
    if full_scale:
        x = wavfile.read(path)[1].astype(np.float64); top = np.abs(x).max()
        if top: wavfile.write(path, FS, (x / top * 32767).astype(np.int16))
    return used

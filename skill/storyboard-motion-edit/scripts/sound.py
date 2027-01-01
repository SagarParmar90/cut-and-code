"""Voice cuts, sound effects and optional music -> build/mix.wav. Effects come from files first, built-in draft sounds second."""
import json, re, subprocess as sp
from pathlib import Path
import numpy as np, scipy.signal as g, scipy.io.wavfile as wf
fs = 48000; R = np.random.default_rng(3); SFX_MAX = -12.1
T = lambda d: np.arange(int(d * fs)) / fs
def bp(x, a, b): return g.sosfilt(g.butter(2, [a, b], "band", fs=fs, output="sos"), x)
def nz(d): return R.normal(size=int(d * fs))
def whoosh(d=.42, k=1.): t = T(d); return sum(bp(nz(d), c * k, c * k * 1.8) * np.exp(-((t / d - p) / .2) ** 2) for c, p in ((350, .35), (900, .5), (2200, .62)))
def pop(k=1.): t = T(.13); return np.sin(2 * np.pi * np.cumsum(420 * k * (1 + 1.3 * np.exp(-t * 60))) / fs) * np.exp(-t * 34)
def key(k=1.): t = T(.07); return bp(nz(.07), 1800 * k, 5200 * k) * np.exp(-t * 110) + .8 * np.sin(2 * np.pi * 210 * k * t) * np.exp(-t * 70)
def ding(k=1.): t = T(1.1); return sum(a * np.sin(2 * np.pi * 1320 * k * m * t) * np.exp(-t * d) for m, a, d in ((1, 1, 4.5), (2.76, .45, 8), (5.4, .2, 14))) * np.minimum(1, t / .002)
def thud(k=1.): t = T(.4); return np.sin(2 * np.pi * np.cumsum((52 + 90 * np.exp(-t * 38)) * k) / fs) * np.exp(-t * 11) + .25 * bp(nz(.4), 500, 2500) * np.exp(-t * 50)
def paper(k=1.): d = 1.25; t = T(d); return bp(nz(d), 1500, 6500) * (.55 + .45 * np.sin(2 * np.pi * 13 * k * t)) * np.minimum(1, np.minimum(t / .05, (d - t) / .08))
def riser(k=1.): d = .5; t = T(d); return bp(nz(d), 500 * k, 3500 * k) * (t / d) ** 3
def crackle(k=1.):
    o = np.zeros(int(1.4 * fs))
    for _ in range(38):
        i = int(R.uniform(0, .9) ** 1.4 * len(o)); h = key(R.uniform(.6, 1.4) * k) * R.uniform(.2, 1); o[i:i + len(h)] += h[:len(o) - i]
    return o
MADE = dict(whoosh=lambda k: whoosh(.42, k), pop=pop, key=key, ding=ding, thud=thud, paper=paper, riser=riser, crackle=crackle)
BASE = dict(whoosh=-18, pop=-19, key=-22, ding=-21, thud=-15, paper=-24, riser=-22, crackle=-20)
clean = lambda s: re.sub(r"[^\w]", "", s.lower())


def load(p): x = np.frombuffer(sp.check_output(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "2", "-ar", str(fs), "-"]), np.float32).reshape(-1, 2).astype(float); return x
def lufs(x):
    o = sp.run(["ffmpeg", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(fs), "-ac", str(x.shape[1]), "-i", "-", "-af", "ebur128=framelog=quiet", "-f", "null", "-"], input=x.astype(np.float32).tobytes(), capture_output=True).stderr.decode(errors="ignore")
    return float(re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", o)[-1])


def when(c, W, P, f, i):
    """A cue names a time ('at'), or a spoken word ('panel' + 'word', 'nth' from 1), or only a panel (its first frame). 'shift' moves it."""
    if "at" in c: t = c["at"]
    else:
        p = c["panel"] - 1
        if "word" in c:
            h = [x["s"] for x in W if x["p"] == p and clean(x["w"]) == clean(str(c["word"]))]; n = c.get("nth", 1)
            if len(h) < n: raise SystemExit(f"STOP: cues.json item {i+1}: the word '{c['word']}' is not spoken {n}x in panel {p+1}.")
            t = h[n - 1]
        else: t = P[p] / f
    return max(0, t + c.get("shift", 0))


def mix(proj, E, f):
    W = json.loads((proj / "build/cap.json").read_text(encoding="utf-8")); D = json.loads((proj / "cues.json").read_text(encoding="utf-8")); N = int(E["panels"][-1] / f * fs); rep = []
    s, src = wf.read(proj / "build/voice.wav"); src = src.astype(float) / 32768; v = np.zeros(N + fs); k = int(.012 * fs); cuts = E["cuts"]
    for i, (n, A, B) in enumerate(cuts):
        a = src[int(A / f * fs):int(B / f * fs)].copy()
        if not (i and cuts[i - 1][2] == A): a[:k] *= np.linspace(0, 1, k)[:len(a)]
        if not (i + 1 < len(cuts) and cuts[i + 1][1] == B): a[-k:] *= np.linspace(1, 0, k)[-len(a):]
        v[int(n / f * fs):][:len(a)] += a
    v = np.repeat(v[:N, None], 2, 1); v *= 10 ** ((D.get("voice_lufs", -15) - lufs(v)) / 20); pv = np.abs(v).max()
    if pv > .79:  # smooth limiter so a loud syllable never clips
        w = int(.004 * fs); e = np.abs(v).max(1); from_ = g.fftconvolve; gn = np.minimum(1, .79 / np.maximum(1e-9, np.array(sliding_max(e, w)))); gn = np.minimum(gn, from_(np.pad(gn, w, mode="edge"), np.hanning(2 * w + 1) / np.hanning(2 * w + 1).sum(), "valid")); v *= gn[:, None]
    m = np.zeros((N + 12 * fs, 2)); made = 0; cues = D.get("cues", []); files = {}
    for i, c in enumerate(cues):
        t = when(c, W, E["panels"], f, i); name = str(c["sound"]); db = c.get("db", BASE.get(name, -18))
        if name in MADE: x = MADE[name](c.get("pitch", 1 + .12 * np.sin(i * 1.7))); made += 1; pan = .5 + .18 * np.sin(i * 2.1); x = np.stack([x * np.sqrt(1 - pan), x * np.sqrt(pan)], 1)
        else:
            q = Path(name).expanduser(); q = q if q.is_absolute() else proj / q
            if not q.exists(): raise SystemExit(f"STOP: cues.json item {i+1}: no sound file {q}. Built-in draft sounds: {', '.join(MADE)}")
            if name not in files: files[name] = load(q)
            x = files[name][int(c.get("from", 0) * fs):int((c.get("from", 0) + c.get("len", 6)) * fs)].copy(); z = min(len(x), int(.03 * fs)); x[-z:] *= np.linspace(1, 0, z)[:, None]
        x = x / max(1e-9, np.abs(x).max()) * 10 ** (min(db, SFX_MAX) / 20); j = int(t * fs); x = x[:max(0, len(m) - j)]; m[j:j + len(x)] += x
    m = m[:N]; pk = 20 * np.log10(np.abs(m).max() + 1e-9)
    if pk > SFX_MAX: m *= 10 ** ((SFX_MAX - pk) / 20); pk = SFX_MAX
    rep.append((pk <= -12, f"sound effects: {len(cues)} cues, peak {pk:.1f} dB (limit -12)" + (f", {made} are built-in draft sounds" if made else "")))
    o = v + m; mu = D.get("music")
    if mu:
        if not mu.get("licence"): raise SystemExit("STOP: music in cues.json has no 'licence' note. Write where it came from and why it may be used.")
        q = Path(mu["file"]).expanduser(); x = load(q if q.is_absolute() else proj / q); x = np.tile(x, (N // len(x) + 1, 1))[:N]; x *= 10 ** ((mu.get("lufs", -32) - lufs(x)) / 20); z = min(N, fs); x[-z:] *= np.linspace(1, 0, z)[:, None]
        sp_ = np.abs(v).max(1); env = g.sosfiltfilt(g.butter(1, 3, fs=fs, output="sos"), (sp_ > .03).astype(float)); x *= (1.35 - .6 * np.clip(env, 0, 1))[:, None]; o = o + x; rep.append((True, "music: " + mu["licence"]))
    else: rep.append((None, "no music"))
    p = np.abs(o).max(); o *= min(1, .84 / p); wf.write(proj / "build/mix.wav", fs, o.astype(np.float32)); return cues, rep


def sliding_max(e, w):
    from scipy.ndimage import maximum_filter1d
    return maximum_filter1d(e, 2 * w + 1)

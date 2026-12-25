"""Step 1 of every edit: hear the video, time every word from its sound, then cut the pauses out.

  cc.py motion prep --video RAW --words SRT --out prep/ [--gap 0.3]

An .srt from an editing app is often seconds away from the voice. It is used for the spelling only: the times always
come from the audio. Writes, in this order:
  words-raw.json   every word at the time it is heard in RAW
  clean.mp4        the video without pauses, fillers and false starts. Everything after this step edits THIS file
  words.json       the same words on clean.mp4's clock
  joins.json       where clean.mp4 was joined (seconds), so an edit can hide each jump
  cuts.md, sync.json   what was removed, and how far the supplied times were off

  cc.py motion sync PROJECT   listens to the built reel again and fails when captions and voice disagree
"""
import difflib, importlib.util, json, os, re, subprocess as sp, sys
from pathlib import Path

import numpy as np

from motion.textutil import norm

FPS, SR = 24, 16000


def audio(path, rate=SR, ch=1):
    raw = sp.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", str(ch), "-ar", str(rate), "-f", "f32le", "pipe:1"], capture_output=True)
    if raw.returncode: raise ValueError("This video has no readable sound, so its words cannot be timed.")
    x = np.frombuffer(raw.stdout, "<f4")
    return x.reshape(-1, ch) if ch > 1 else x


def loudness(x):
    """dB every 10 ms, with the quiet and the loud level of this recording."""
    hop = SR // 100; n = max(1, (len(x) - 2 * hop) // hop)
    db = np.array([20 * np.log10(np.sqrt(np.mean(x[i * hop:(i + 2) * hop] ** 2)) + 1e-6) for i in range(n)])
    return db, np.percentile(db, 8), np.percentile(db, 90)


def speech(x):
    """[[start, end]] where somebody is heard. None when the voice does not stand out (music bed, loud room)."""
    db, low, high = loudness(x)
    if high - low < 18: return None
    on = db > low + .35 * (high - low); runs = []
    for i in np.flatnonzero(on):
        if runs and i - runs[-1][1] <= 12: runs[-1][1] = i + 1
        else: runs.append([i, i + 1])
    return [[a / 100, (b + 1) / 100] for a, b in runs if b - a >= 9]


ROMAN_PROMPT = "Aaj hum baat karenge ki kaise ek reel edit karte hain. Yeh bahut easy hai, bas ek tool chahiye."


def hear(x, language=None, script="roman", found=None):
    """Words with times from the sound itself (Whisper, on this computer, no subtitle file needed).

    language: None/"auto" lets the model detect it ("en", "hi", "gu" ... forces it).
    script:   "roman" (default) asks for Hindi / Hinglish in Latin letters, the way it is usually typed on a reel;
              "native" keeps Devanagari for Hindi.
    found:    a dict that receives the language that was heard.
    """
    if not importlib.util.find_spec("faster_whisper"):
        print("Cut & Code setup: adding the word timer (once)", file=sys.stderr, flush=True)
        r = sp.call([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--only-binary=:all:", "faster-whisper>=1.1,<2"], stdout=sys.stderr)
        if r:  # an old environment can be missing pip
            sp.call([sys.executable, "-m", "ensurepip", "--upgrade"], stdout=sys.stderr)
            sp.check_call([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--only-binary=:all:", "faster-whisper>=1.1,<2"], stdout=sys.stderr)
        importlib.invalidate_caches()
    from faster_whisper import WhisperModel
    name = os.environ.get("CUT_AND_CODE_ASR_MODEL", "small")
    language = language or os.environ.get("CUT_AND_CODE_LANGUAGE") or None
    if language in ("auto", ""): language = None
    print(f"Listening to the voice (model {name}, language {language or 'detected'}, downloaded once)", file=sys.stderr, flush=True)
    model = WhisperModel(name, device="cpu", compute_type="int8"); audio16 = np.ascontiguousarray(x)
    opts = dict(word_timestamps=True, condition_on_previous_text=False)
    if language: opts["language"] = language
    if script == "roman" and language in (None, "hi", "ur"):
        # Hindi and Hinglish: a Latin-letter prompt makes the model write Latin letters. Detect first, so English is untouched.
        if language is None:
            lang = model.detect_language(audio16[: SR * 30])[0]
        else: lang = language
        if lang in ("hi", "ur"): opts.update(language="hi", initial_prompt=ROMAN_PROMPT)
        elif language is None: opts["language"] = lang
    segs, info = model.transcribe(audio16, **opts)
    words = [{"w": w.word.strip(), "s": float(w.start), "e": float(w.end)} for s in segs for w in s.words if norm(w.word)]
    if found is not None: found["language"] = info.language
    print(f"Heard {len(words)} words, language {info.language}", file=sys.stderr, flush=True)
    return words


def settle(words, runs, x):
    """Whisper stretches a word across the pause before it, and starts the first word after a pause late.
    Put each word on the stretch of speech it covers most, then move a first word back to where the voice comes in."""
    if not runs: return words
    out, last = [], 0.0
    for w in words:
        hits = [(min(w["e"], b) - max(w["s"], a), max(w["s"], a), min(w["e"], b)) for a, b in runs]
        best = max(hits)
        s, e = (best[1], best[2]) if best[0] > .02 else (w["s"], w["e"])
        s = max(s, last); e = max(e, s + .06); last = s + .04
        out.append({"w": w["w"], "s": round(s, 3), "e": round(e, 3)})
    db, low, high = loudness(x); loud = db > low + .6 * (high - low)
    for i, w in enumerate(out):
        floor = out[i - 1]["e"] if i else 0; k = first = min(len(loud) - 1, int(w["s"] * 100)); dip = 0
        while k > max(0, floor * 100, first - 75) and dip < 9:
            k -= 1
            if loud[k]: first, dip = k, 0
            else: dip += 1
        if dip >= 9 and w["s"] - first / 100 >= .1: w["s"] = round(first / 100, 3)  # quiet before it, so this is the onset
    for a, b in zip(out, out[1:]): a["e"] = round(max(a["s"] + .04, min(a["e"], b["s"])), 3)
    return out


def marry(script, heard):
    """Spelling from the transcript, times from the voice."""
    a, b = [norm(w["w"]) for w in script], [norm(w["w"]) for w in heard]; out, notes, same, off = [], [], 0, []
    for op, i0, i1, j0, j1 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        S, H = script[i0:i1], heard[j0:j1]
        if op == "delete": notes.append("in the transcript, not heard: " + " ".join(w["w"] for w in S)); continue
        if op == "insert": notes.append(f"heard at {H[0]['s']:.2f}s, missing from the transcript, added: " + " ".join(w["w"] for w in H)); out += H; continue
        if len(S) == len(H):
            out += [{**h, "w": s["w"]} for s, h in zip(S, H)]
            if op == "equal": same += len(S); off += [s["s"] - h["s"] for s, h in zip(S, H)]
            continue
        size = [max(1, len(w["w"])) for w in S]; t, k = H[0]["s"], (H[-1]["e"] - H[0]["s"]) / sum(size)  # different words: share the time they take
        for w, n in zip(S, size): out.append({"w": w["w"], "s": round(t, 3), "e": round(t + n * k, 3)}); t += n * k
        notes.append(f"{H[0]['s']:.2f}s: transcript says \"{' '.join(w['w'] for w in S)}\", heard \"{' '.join(w['w'] for w in H)}\"")
    return out, notes, same / max(1, len(script)), off


def drift(off):
    v = np.abs(off) if len(off) else np.array([0.0])
    return {"median": round(float(np.median(v)), 3), "worst": round(float(v.max()), 3), "within_0.15s": round(float((v <= .15).mean()), 3)}


def pieces(words, runs, dropped, gap, length):
    """Frame pairs of RAW to keep. Edges sit in the silence, never on a word."""
    spans = [list(r) for r in (runs or [[w["s"], w["e"]] for w in words])]
    if runs: spans = [r for r in spans if r[1] - r[0] >= .25 or any(w["s"] < r[1] and w["e"] > r[0] for w in words)]
    for a, b in dropped:
        spans = [p for s, e in spans for p in ([[s, e]] if e <= a or s >= b else [[s, a], [b, e]]) if p[1] - p[0] > .04]
    joined = []
    for s, e in spans:
        if joined and s - joined[-1][1] < gap and not any(a >= joined[-1][1] - .01 and b <= s + .01 for a, b in dropped): joined[-1][1] = e
        else: joined.append([s, e])
    out = []
    for i, (s, e) in enumerate(joined):
        lead = min(.06, (s - joined[i - 1][1]) / 2 if i else .06); tail = min(.1, (joined[i + 1][0] - e) / 2 if i + 1 < len(joined) else .1)
        a = max(out[-1][1] if out else 0, round((s - max(0, lead)) * FPS)); b = min(int(length * FPS), round((e + max(0, tail)) * FPS))
        if b - a >= 2: out.append([a, b])
    return out


def write_clean(src, keep, dest):
    """One file, joined on whole frames, with 8 ms ramps so no join clicks. Sound and picture are the same length."""
    x = audio(src, 48000, 2); step = 48000 // FPS; ramp = 384; parts = []
    for a, b in keep:
        p = np.zeros(((b - a) * step, 2), np.float32); got = x[a * step:b * step]; p[:len(got)] = got
        r = np.linspace(0, 1, ramp, dtype=np.float32)[:, None]; p[:ramp] *= r; p[-ramp:] *= r[::-1]; parts.append(p)
    from scipy.io import wavfile
    wav = dest.with_suffix(".wav"); wavfile.write(wav, 48000, np.concatenate(parts))
    pick = "+".join(f"between(n,{a},{b - 1})" for a, b in keep); n = sum(b - a for a, b in keep)
    graph = dest.with_suffix(".txt"); graph.write_text(f"[0:v]fps={FPS},select='{pick}',setpts=N/{FPS}/TB,tpad=stop_mode=clone:stop=2,format=yuv420p[v]")
    try:
        sp.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-i", str(wav), "-/filter_complex" if modern() else "-filter_complex_script", str(graph), "-map", "[v]", "-map", "1:a", "-r", str(FPS), "-frames:v", str(n),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(dest)], check=True)
    finally:
        wav.unlink(); graph.unlink()


def camera_cuts(video, th=.3):
    """Hard cuts that were already in the footage (another angle, another person)."""
    log = sp.run(["ffmpeg", "-hide_banner", "-i", str(video), "-an", "-vf", f"scale=320:-2,select='gt(scene,{th})',showinfo", "-f", "null", "-"], capture_output=True, text=True).stderr
    return [round(float(t), 3) for t in re.findall(r"pts_time:([\d.]+)", log)]


def modern():
    m = re.search(r"version n?(\d+)", sp.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout)
    return not m or int(m.group(1)) >= 7


def on_clock(words, keep):
    out, t = [], 0.0
    for a, b in keep:
        for w in words:
            if a / FPS - .03 <= w["s"] < b / FPS - .01:
                s = max(0, w["s"] - a / FPS); out.append({"w": w["w"], "s": round(t + s, 3), "e": round(t + max(s + .05, min(w["e"], b / FPS) - a / FPS), 3)})
        t += (b - a) / FPS
    return out


def prepare(video, script, out, gap=.3, language=None, roman=True):
    from motion import roughcut
    out = Path(out); out.mkdir(parents=True, exist_ok=True); x = audio(video); runs = speech(x); length = len(x) / SR
    heard = settle(hear(x, language, "roman" if roman else "native"), runs, x)
    if not heard: raise ValueError("No speech was heard in this video.")
    words, notes, match, off = marry(script, heard) if script else (heard, [], 1.0, [])
    keep, log = roughcut.drops(words)
    gone = [[w["s"], next((q["s"] for q in words[i + 1:]), w["e"])] for i, (w, k) in enumerate(zip(words, keep)) if not k]
    gone = [[a, min(b, words[[w["s"] for w in words].index(a)]["e"] + .15)] for a, b in gone]
    said = [w for w, k in zip(words, keep) if k]; cut = pieces(said, runs, gone, gap, length)
    if not cut: raise ValueError("Cutting the pauses removed everything. Check the sound of this video.")
    write_clean(video, cut, out / "clean.mp4"); timed = on_clock(said, cut)
    joins, t = [], 0.0
    for a, b in cut[:-1]: t += (b - a) / FPS; joins.append(round(t, 3))
    size = sp.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(out / "clean.mp4")], capture_output=True, text=True).stdout.strip().strip(",").split(",")
    if int(size[0]) > int(size[1]):  # wide footage: crop to 9:16 on the face, not on the middle of the picture
        tall = out / "clean-vertical.mp4"
        sp.run([sys.executable, str(Path(__file__).with_name("reframe.py")), str(out / "clean.mp4"), str(tall)], check=True, stdout=sys.stderr); tall.replace(out / "clean.mp4")
    joins = sorted({round(round(j * FPS) / FPS, 3) for j in joins + camera_cuts(out / "clean.mp4")})
    last = 0
    for a, b in cut:
        if a - last > 2: log.append(f"pause {last / FPS:.2f} to {a / FPS:.2f}s ({(a - last) / FPS:.2f}s)")
        last = b
    report = {"supplied_times": {**drift(off), "words_matched": round(match, 2)} if script else None, "raw_seconds": round(length, 2), "clean_seconds": round(sum(b - a for a, b in cut) / FPS, 2), "pauses_cut": len(cut) - 1,
              "check_by_ear": ["fewer than half of the transcript's words were recognised, so word times are estimates"] if match < .5 else [], "notes": notes}
    dump = lambda name, data: (out / name).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    dump("words-raw.json", words); dump("words.json", timed); dump("joins.json", joins); dump("sync.json", report)
    (out / "cuts.md").write_text("# Removed before editing\n\n" + "\n".join("- " + l for l in log) + "\n\n# Transcript against the voice\n\n" + ("\n".join("- " + n for n in notes) or "- They agree.") + "\n", encoding="utf-8")
    return report


def check(project, language=None):
    """Listen to the finished reel and compare it with the caption times."""
    m = json.loads((project / "motion.json").read_text(encoding="utf-8")); caps = (m.get("captions") or {}).get("words") or []
    if not caps: raise ValueError("This reel has no captions to check.")
    x = audio(project / "source.mp4"); runs = speech(x); found = {}; heard = settle(hear(x, language, found=found), runs, x); _, _, match, off = marry(caps, heard)
    quiet = [w for w in caps if runs and not any(a - .08 <= w["s"] < b for a, b in runs)]
    r = {**drift(off), "words_matched": round(match, 2), "captions_over_silence": [f"{w['w']} {w['s']:.2f}s" for w in quiet]}
    r["language"] = found.get("language")
    r["ok"] = r["median"] <= .08 and r["within_0.15s"] >= .9 and len(quiet) <= len(caps) * .03
    return r

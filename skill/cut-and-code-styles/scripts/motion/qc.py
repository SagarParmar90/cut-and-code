"""The last gate: one finished file, eight checks, one report.

  cc.py motion qc PROJECT [--video FINAL.mp4] [--preview] [--language hi]

PASS, FAIL or NOT CHECKED. A check that could not run is never a pass. Exit code 0: all passed, 1: something failed,
2: nothing failed but something was not checked. Changes nothing in the reel; writes work/PROJECT/qc.md and qc.json.
"""
import hashlib, json, re, subprocess as sp, sys
from pathlib import Path

PASS, FAIL, OPEN = "PASS", "FAIL", "NOT CHECKED"
MAX_S = 180
LOUD, LOUD_BAND, PEAK = -14.0, 1.0, -1.0   # LUFS, plus or minus, dBTP
SHORT = .35                                 # s the sound may end before the picture
HEARD = .6                                  # share of caption words the speech model must recognise
FACE = .12                                  # share of the face that may be hidden. Finished reels reach 0 to 6%, a caption across a face 43%


def ffmpeg(*args):
    return sp.run(["ffmpeg", "-hide_banner", "-nostats", *map(str, args)], capture_output=True, text=True).stderr


def info(video):
    raw = sp.run(["ffprobe", "-v", "error", "-count_packets", "-show_streams", "-of", "json", str(video)], capture_output=True, text=True).stdout
    streams = json.loads(raw or "{}").get("streams", [])
    return next((s for s in streams if s["codec_type"] == "video"), None), next((s for s in streams if s["codec_type"] == "audio"), None)


def rate(v):
    a, b = (v.get("avg_frame_rate") or "0/1").split("/"); return float(a) / float(b or 1) if float(b or 1) else 0.0


def duration(v, a, fps, project_s):
    n = int(v.get("nb_read_packets") or 0); picture = n / (rate(v) or fps); bad = []
    if picture > MAX_S + .5 / fps: bad.append(f"{picture:.1f} s is over the {MAX_S} s limit")
    if abs(picture - project_s) > 1 / fps + 1e-3: bad.append(f"the project is {project_s:.2f} s long, this file is {picture:.2f} s")
    if a:
        end = float(a.get("start_time") or 0) + float(a["duration"]); late = end - float(v.get("start_time") or 0) - picture
        if late > .5 / fps + 1e-3: bad.append(f"the sound runs {late:.2f} s past the picture")  # half a frame: AAC pads its last block
        if late < -SHORT: bad.append(f"the sound stops {-late:.2f} s before the picture")
    else: bad.append("there is no sound to compare with")
    return (FAIL, "; ".join(bad)) if bad else (PASS, f"{picture:.2f} s, picture and sound end together")


def fileformat(v, a, fps, preview):
    bad, size = [], (v["width"], v["height"])
    if not preview and size != (1080, 1920): bad.append(f"size is {size[0]}x{size[1]}, not 1080x1920")
    if preview and size[0] * 16 != size[1] * 9: bad.append(f"{size[0]}x{size[1]} is not 9:16")
    if abs(rate(v) - fps) > .01: bad.append(f"{rate(v):g} fps, the project is {fps:g}")
    if v["codec_name"] != "h264" or v.get("pix_fmt") != "yuv420p": bad.append(f"picture is {v['codec_name']} {v.get('pix_fmt')}, not h264 yuv420p")
    if not a: bad.append("no sound track")
    elif a["codec_name"] != "aac" or a["sample_rate"] != "48000" or a["channels"] != 2: bad.append(f"sound is {a['codec_name']} {a['sample_rate']} Hz, {a['channels']} channel(s), not aac 48000 Hz stereo")
    return (FAIL, "; ".join(bad)) if bad else (PASS, f"{size[0]}x{size[1]}{' (preview size, not checked)' if preview else ''}, {fps:g} fps, H.264, AAC 48 kHz stereo")


def black(video, fps):
    log = ffmpeg("-i", video, "-an", "-vf", f"blackdetect=d={1.5 / fps:.4f}:pic_th=0.99:pix_th=0.02", "-f", "null", "-")
    runs = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)
    return (FAIL, "black from " + ", ".join(f"{float(a):.2f} to {float(b):.2f} s" for a, b in runs)) if runs else (PASS, "none")


def loudness(video):
    log = ffmpeg("-i", video, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"); tail = log[log.rfind("Summary:"):]
    i, p = re.search(r"I:\s+(-?[\d.]+) LUFS", tail), re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", tail)
    if not i or not p: return OPEN, "the loudness could not be measured"
    i, p = float(i.group(1)), float(p.group(1)); ok = abs(i - LOUD) <= LOUD_BAND + 1e-6 and p <= PEAK + 1e-6
    return (PASS if ok else FAIL), f"{i:.1f} LUFS (needs {LOUD - LOUD_BAND:g} to {LOUD + LOUD_BAND:g}), true peak {p:.1f} dBTP (needs {PEAK:g} or lower)"


def sync(project, language):
    from motion import prep
    try: r = prep.check(project, language)
    except Exception as e: return OPEN, f"could not listen to the reel: {str(e).splitlines()[0][:140] if str(e) else type(e).__name__}"
    said = f"median {r['median']:.2f} s, {r['within_0.15s'] * 100:.0f}% within 0.15 s, {r['words_matched'] * 100:.0f}% of words recognised"
    if r["words_matched"] < HEARD:
        if r["language"] == "en": return FAIL, said + f" (needs {HEARD * 100:.0f}%)"
        return OPEN, said + f". Too few to judge in this language ({r['language']}): compare captions and voice by ear"
    return (PASS if r["ok"] else FAIL), said + (f"; captions while nobody speaks: {', '.join(r['captions_over_silence'][:4])}" if r["captions_over_silence"] and not r["ok"] else "")


def offset(source, video, fps):
    """Where the voice sits in the final file compared with source.mp4, near the start, the middle and the end."""
    import numpy as np
    from motion import prep
    a, b, sr = prep.audio(source), prep.audio(video), prep.SR; n = min(len(a), len(b)); win, reach = min(n, 4 * sr), sr // 2; got = []
    if n < sr: return OPEN, "too little sound to compare"
    for part in range(3):  # the loudest 4 s of each third
        lo = min(max(n * part // 3, reach), max(0, n - win - reach)); hi = max(lo + 1, min(n * (part + 1) // 3 - win, n - win - reach))  # room to slide both ways
        at = max(range(lo, hi, sr // 4), key=lambda s: float(np.abs(a[s:s + win]).sum())); x = a[at:at + win]; s0 = max(0, at - reach); y = b[s0:at + win + reach]
        size = 1 << (len(x) + len(y)).bit_length(); cc = np.fft.irfft(np.fft.rfft(y, size) * np.conj(np.fft.rfft(x, size)), size)[:max(1, len(y) - len(x) + 1)]
        k = int(np.argmax(cc)); seg = y[k:k + len(x)]; match = float(cc[k] / (np.linalg.norm(x) * np.linalg.norm(seg) + 1e-9))
        if match >= .3: got.append((s0 + k - at) / sr)
    if len(got) < 3 and not (got and max(map(abs, got)) > 1 / fps): return OPEN, "the voice could not be matched in " + ("any part" if not got else "every part") + " of the reel"
    worst = max(got, key=abs); say = f"at most {abs(worst) * fps:.1f} frames ({abs(worst) * 1000:.0f} ms), measured in {len(got)} places"
    return (PASS if abs(worst) <= 1 / fps else FAIL), say


def pictures(project, motion, seconds, scenes):
    """Safe zones and face cover share one browser page."""
    from motion import zones
    try:
        with zones.stage(motion, project) as tab:
            out = zones.safe(tab, motion); zone = (FAIL, "; ".join(out)) if out else (PASS, "all words inside y 220 to 1520 and 40 px from the sides")
            rows = zones.faces(tab, motion, project / "source.mp4", seconds, scenes)
    except Exception as e:
        why = f"the graphics could not be drawn: {str(e).splitlines()[0][:140] if str(e) else type(e).__name__}"; return (OPEN, why), (OPEN, why)
    if not rows: return zone, (OPEN, "no face found in any sampled frame")
    t, worst = max(rows, key=lambda r: r[1]); say = f"at most {worst * 100:.0f}% of the face hidden, at {t:.1f} s ({len(rows)} faces sampled)"
    return zone, ((PASS, say) if worst <= FACE else (FAIL, say + f" (limit {FACE * 100:.0f}%)"))


def newest(project, preview):
    files = sorted((project / ("previews" if preview else "exports")).glob("motion-*/reel.mp4"))
    if not files: raise ValueError(f"No {'preview' if preview else 'final export'} found. Render one first, or name the file with --video")
    return files[-1]


def run(project, video=None, preview=False, language=None):
    from motion import render as R
    project = Path(project); proj = json.loads((project / "project.json").read_text(encoding="utf-8")); motion = json.loads((project / "motion.json").read_text(encoding="utf-8"))
    video = Path(video) if video else newest(project, preview)
    if not video.is_file(): raise ValueError(f"Video not found: {video}")
    rev = R.revision(proj, motion); made = re.fullmatch(r"motion-\d{8}-\d{6}-([0-9a-f]{12})", video.resolve().parent.name)
    if made and made.group(1) != rev: raise ValueError(f"This file was rendered from revision {made.group(1)}, the project is now {rev}. Render it again, then run the check")
    fps = float(motion.get("fps") or 24); v, a = info(video)
    if not v: raise ValueError(f"No picture in {video}")
    t, scenes = 0.0, []
    for s in proj["scenes"]: scenes.append((t, t + s["duration"], s.get("name", ""), s.get("shade", 0))); t += s["duration"]
    zone, face = pictures(project, motion, proj["duration"], scenes)
    rows = [("Duration", *duration(v, a, fps, proj["duration"])), ("Format", *fileformat(v, a, fps, preview)), ("Black frames", *black(video, fps)),
            ("Loudness", *(loudness(video) if a else (FAIL, "no sound track"))), ("Caption sync", *sync(project, language)),
            ("Sound offset", *(offset(project / "source.mp4", video, fps) if a else (FAIL, "no sound track"))), ("Safe zones", *zone), ("Face coverage", *face)]
    states = [r[1] for r in rows]; verdict = FAIL if FAIL in states else OPEN if OPEN in states else PASS
    report = {"verdict": verdict, "file": str(video), "sha256": hashlib.sha256(video.read_bytes()).hexdigest(), "revision": rev, "preview": preview,
              "checks": [{"check": n, "result": r, "detail": d} for n, r, d in rows], "by_ear": ["first and last syllable", "effects level", "hook"]}
    text = "\n".join([f"QC  {project.name}  {video.name}  revision {rev}{'  (preview)' if preview else ''}: {verdict}", *(f"{r:<12} {n:<14} {d}" for n, r, d in rows), "Listen and decide: first and last syllable, effects level, hook"])
    (project / "qc.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    (project / "qc.md").write_text(f"# QC: {verdict}\n\n```\n{text}\n```\n\nsha256 {report['sha256']}\n", encoding="utf-8")
    print(text); return {PASS: 0, FAIL: 1, OPEN: 2}[verdict]

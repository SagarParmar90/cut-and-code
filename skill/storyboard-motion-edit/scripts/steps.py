"""The steps behind run.py. Every step reads and writes plain files in the project folder."""
import argparse, hashlib, json, os, re, shutil, subprocess as sp, sys, time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from pathlib import Path
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
import numpy as np

HERE = Path(__file__).resolve().parent; SKILL = HERE.parent; HOME = Path(os.environ["SME_HOME"])
SHAPES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}
MODES = ("full", "card", "pip", "none")
J = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
def W(p, d, **k): Path(p).write_text(json.dumps(d, ensure_ascii=False, **k), encoding="utf-8")
def die(m): sys.exit("STOP: " + m)
def sh(*a): sp.check_call([str(x) for x in a])
def need(p, hint):
    if not Path(p).exists(): die(f"{Path(p).name} is missing. {hint}")


def node(script, *a):
    r = sp.run([shutil.which("node"), str(HERE / script), *map(str, a)]).returncode
    if r: sys.exit(r)


# ---------- start ----------
def new(P, a):
    src = Path(a.source).expanduser().resolve()
    if not src.exists(): die(f"cannot find {src}")
    if (P / "project.json").exists(): die("this project exists already. Use another folder name.")
    info = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(src)]))
    v = next((s for s in info["streams"] if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if not any(s["codec_type"] == "audio" for s in info["streams"]): die("the file has no sound. This process needs a voice.")
    (P / "build").mkdir(parents=True, exist_ok=True)
    fps = 30; sw = sh_ = 0
    if v:
        n, d = map(int, v["avg_frame_rate"].split("/")); r = n / d if d else 30
        fps = min((24, 25, 30), key=lambda f: min(abs(r - f), abs(r - 2 * f)))
        vf = f"fps={fps},scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1"
        if v.get("color_transfer") in ("arib-std-b67", "smpte2084"):
            if " zscale " in sp.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout:
                vf += ",zscale=t=linear:npl=100,tonemap=hable,zscale=t=bt709:m=bt709:p=bt709:r=tv"
            else: print("WARNING: HDR video, and this ffmpeg has no zscale filter. Colours may look washed out; check them.")
        sh("ffmpeg", "-v", "error", "-y", "-i", src, "-an", "-vf", vf + ",format=yuv420p", "-c:v", "libx264", "-crf", 13, "-preset", "veryfast", P / "build/src.mp4")
        s = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(P / "build/src.mp4")]))["streams"][0]
        sw, sh_ = s["width"], s["height"]
    sh("ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ac", 1, "-ar", 48000, P / "build/voice.wav")
    w, h = SHAPES[a.shape]
    W(P / "project.json", dict(title=a.title or src.stem, source=str(src), fps=fps, W=w, H=h, SW=sw, SH=sh_, video=bool(v), lang=a.lang), indent=1)
    if a.script: shutil.copy(Path(a.script).expanduser(), P / "script.txt")
    for f in ("brand.json", "scenes.js", "sketches.js", "cues.json"): shutil.copy(SKILL / "assets/starter" / f, P / f)
    (P / "media").mkdir(exist_ok=True)
    print(f"Project ready: {P}\nsource {'video' if v else 'voice only'}, {fps} fps, output {w}x{h}. The original file was only read.")


def transcribe_file(path, lang, prompt=None, model="large-v3-turbo"):
    from faster_whisper import WhisperModel
    m = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=min(8, os.cpu_count() or 4))
    seg, inf = m.transcribe(str(path), language=lang, word_timestamps=True, initial_prompt=prompt)
    return [dict(w=x.word.strip(), s=round(float(x.start), 2), e=round(float(x.end), 2)) for g in seg for x in g.words if x.word.strip()], inf.language


def transcribe(P, a):
    if (P / "words.json").exists() and not a.force: die("words.json exists. Add --force to replace it (spelling fixes are lost).")
    pr = J(P / "project.json"); txt = (P / "script.txt").read_text(encoding="utf-8") if (P / "script.txt").exists() else None
    w, l = transcribe_file(P / "build/voice.wav", pr["lang"], txt and " ".join(txt.split()[:120]), a.model)
    if not w: die("no speech was found.")
    save_words(P, w); print(f"{len(w)} words, language {l}:\n" + " ".join(x["w"] for x in w))
    print("\nFix spelling in words.json (never the times). Mark a word \"hide\":true to keep it out of the captions.")


def save_words(P, w): (P / "words.json").write_text("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in w) + "\n]\n", encoding="utf-8")


def loud(P):
    import scipy.io.wavfile as wf
    fs, x = wf.read(P / "build/voice.wav"); x = x.astype(np.float32) / 32768; k = fs // 100; n = len(x) // k
    return 20 * np.log10(np.sqrt((x[:n * k].reshape(n, k) ** 2).mean(1)) + 1e-6)


def draft(P, a):
    """Sentences become panels; pauses inside and between them are trimmed by listening to the level, not only word times."""
    if (P / "plan.json").exists() and not a.force: die("plan.json exists. Add --force to start the plan again.")
    need(P / "words.json", "Run transcribe first."); ws = J(P / "words.json"); db = loud(P)
    lo, hi = np.percentile(db, 10), np.percentile(db, 95); th = lo + .35 * (hi - lo); dur = len(db) / 100
    def edge(t, step, stop):  # walk outwards while the voice is still sounding
        i = int(t * 100); quiet = 0
        while 0 < i < len(db) - 1 and (i / 100 - stop) * step < 0 and quiet < 5:
            quiet = quiet + 1 if db[i] < th else 0; i += step
        return i / 100
    groups, g = [], []
    for i, w in enumerate(ws):
        g.append(w); nx = ws[i + 1] if i + 1 < len(ws) else None; L = w["e"] - g[0]["s"]
        end = re.search(r"[.?!।]$", w["w"]); gap = nx["s"] - w["e"] if nx else 9
        if not nx or (L >= 1.6 and (end or gap > .7)) or (L > 4.5 and (gap > .3 or w["w"][-1:] in ",;:")) or L > 6.5: groups.append(g); g = []
    if len(groups) > 1 and groups[-1][-1]["e"] - groups[-1][0]["s"] < 1: groups[-2] += groups.pop()
    flat = [w for g in groups for w in g]; pos = {id(w): i for i, w in enumerate(flat)}; panels = []
    for g in groups:
        cuts = []
        for w in g:
            i = pos[id(w)]; p = (flat[i - 1]["e"] + w["s"]) / 2 if i else 0; n = (w["e"] + flat[i + 1]["s"]) / 2 if i + 1 < len(flat) else dur
            s = max(p, edge(w["s"], -1, max(p, w["s"] - .3)) - .04, 0); e = min(n, edge(w["e"], 1, min(n, w["e"] + .35)) + .08, dur)
            if cuts and s - cuts[-1][1] < .28: cuts[-1][1] = round(e, 2)
            else: cuts.append([round(s, 2), round(e, 2)])
        panels.append(dict(line=" ".join(w["w"] for w in g), cuts=cuts, presenter="full" if J(P / "project.json")["video"] else "none",
                           matte=False, onscreen="", first="", then=""))
    W(P / "plan.json", dict(title=J(P / "project.json")["title"], keywords=[], panels=panels), indent=1)
    t = sum(b - a for p in panels for a, b in p["cuts"]); print(f"{len(panels)} panels, {t:.1f} s from {dur:.1f} s")
    for i, p in enumerate(panels): print(f"{i+1:2} {sum(b-a for a,b in p['cuts']):4.1f}s  {p['line']}")


# ---------- plan and approval ----------
def plan(P):
    need(P / "plan.json", "Run draft first."); d = J(P / "plan.json"); last = -1; bad = []
    for i, p in enumerate(d["panels"], 1):
        if p.get("presenter", "none") not in MODES: bad.append(f"panel {i}: presenter must be one of {', '.join(MODES)}")
        for s, e in p["cuts"]:
            if e <= s: bad.append(f"panel {i}: cut {s}-{e} is empty")
            if s < last - .001: bad.append(f"panel {i}: cut {s} starts before the previous cut ends ({last})")
            last = e
        if not p["cuts"]: bad.append(f"panel {i} has no cuts")
    if bad: die("plan.json needs fixing:\n" + "\n".join(bad))
    return d


def digest(P):
    d = plan(P); keep = [{k: p.get(k) for k in ("line", "presenter", "onscreen", "first", "then")} for p in d["panels"]]
    return hashlib.sha256(json.dumps(keep, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def board(P, a):
    d = plan(P); miss = [i for i, p in enumerate(d["panels"], 1) if not (p.get("first") and p.get("then"))]
    if miss: die(f"panels {miss} have no 'first' and 'then'. Say what moves in every panel before drawing the board.")
    node("board.js", P, SKILL); print("Show the pictures in storyboard/ to the user and wait for their answer.")


def approve(P, a):
    if not (P / "storyboard/board-1.png").exists(): die("there is no storyboard yet. Run board and show it first.")
    if len(a.words.strip()) < 2: die("give the user's own approval words.")
    W(P / "approval.json", dict(plan=digest(P), words=a.words, at=time.strftime("%Y-%m-%d %H:%M")), indent=1); print("Approval saved. Rendering is unlocked for this plan.")


def gate(P):
    need(P / "approval.json", "The user has not approved the storyboard. Show it, wait for a yes, then run approve.")
    if J(P / "approval.json")["plan"] != digest(P):
        die("the plan changed after the approval. If the user asked for this change, run approve again with their words. If not, show the new board.")


# ---------- build ----------
def timeline(P):
    d = plan(P); pr = J(P / "project.json"); f = pr["fps"]; fr, cuts, ps, n = [], [], [], 0
    for p in d["panels"]:
        ps.append(n)
        for s, e in p["cuts"]:
            A, B = round(s * f), round(e * f); cuts.append([n, A, B]); fr += range(A, B); n += B - A
    E = dict(fps=f, frames=fr, cuts=cuts, panels=ps + [n]); W(P / "build/edl.json", E); cap, lost = [], []
    for i, w in enumerate(J(P / "words.json")):
        best = max(cuts, key=lambda c: min(w["e"] * f, c[2]) - max(w["s"] * f, c[1])); m, A, B = best
        if min(w["e"] * f, B) - max(w["s"] * f, A) <= 0: lost.append(w["w"]); continue
        s = (m + max(0, w["s"] * f - A)) / f; e = (m + min(B - A, w["e"] * f - A)) / f
        cap.append(dict(w=w["w"], s=round(s, 2), e=round(max(e, s + .08), 2), p=max(k for k, x in enumerate(ps) if x / f <= s + .02), **{k: w[k] for k in ("hide", "show") if k in w}))
    W(P / "build/cap.json", cap)
    if lost: print("Words cut out of the edit:", " ".join(lost))
    return d, pr, E


def build(P, a):
    gate(P); import cv2
    d, pr, E = timeline(P); B = P / "build"; N = E["panels"][-1]; print(f"{N} frames, {N/pr['fps']:.1f} s")
    if not pr["video"]: W(B / "faces.json", []); print("Voice only: no frames to cut."); return
    need_f = set(E["frames"]); mat = {x for i, p in enumerate(d["panels"]) if p.get("matte") for x in E["frames"][E["panels"][i]:E["panels"][i + 1]]}
    (B / "f").mkdir(exist_ok=True); (B / "m").mkdir(exist_ok=True); net = None
    todo = {i for i in need_f if not (B / f"f/{i}.jpg").exists()} | {i for i in mat if not (B / f"m/{i}.webp").exists()}
    if mat and any(not (B / f"m/{i}.webp").exists() for i in mat):
        import onnxruntime as o; m = HOME / "models/modnet.onnx"; need(m, "Run setup."); net = o.InferenceSession(str(m)); nm = net.get_inputs()[0].name
    X = ThreadPoolExecutor(4); c = cv2.VideoCapture(str(B / "src.mp4")); i = 0; prev = None; last = -9; k = 512 / min(pr["SW"], pr["SH"])
    dim = tuple(max(32, round(x * k / 32) * 32) for x in (pr["SW"], pr["SH"])); got = set()
    while todo and i <= max(todo):
        ok = c.grab()
        if not ok: break
        if i in todo:
            im = c.retrieve()[1]; got.add(i); X.submit(cv2.imwrite, str(B / f"f/{i}.jpg"), im, [1, 94])
            if i in mat:
                x = cv2.resize(im, dim)[:, :, ::-1].astype(np.float32) / 127.5 - 1; m = net.run(None, {nm: x.transpose(2, 0, 1)[None]})[0][0, 0]
                if prev is not None and last == i - 1: m = .75 * m + .25 * prev
                prev, last = m, i; al = np.clip(cv2.resize(np.clip((m - .08) / .86, 0, 1), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC), 0, 1)
                X.submit(cv2.imwrite, str(B / f"m/{i}.webp"), np.dstack([im, (al * 255).astype(np.uint8)]), [cv2.IMWRITE_WEBP_QUALITY, 92])
        i += 1
    X.shutdown()
    if todo - got: die(f"{len(todo-got)} frames are past the end of the video. Check the last cuts in plan.json.")
    faces = []
    for p in range(len(d["panels"])):
        r = [face(cv2.imread(str(B / f"f/{n}.jpg"))) for n in E["frames"][E["panels"][p]:E["panels"][p + 1]][::6]]; r = [x for x in r if x]
        if r: q = np.array(r); faces.append(dict(cx=float(np.median(q[:, 0])), top=float(q[:, 1].min()), chin=float(q[:, 2].max()), h=float(np.median(q[:, 2] - q[:, 1])), cy=float(np.median((q[:, 1] + q[:, 2]) / 2))))
        else: faces.append(None)
    known = [x for x in faces if x]; miss = [i + 1 for i, x in enumerate(faces) if not x and d["panels"][i].get("presenter") != "none"]
    if miss: print("No face found in panels", miss, "- check their framing by eye.")
    fb = known[0] if known else dict(cx=pr["SW"] / 2, top=pr["SH"] * .2, chin=pr["SH"] * .45, h=pr["SH"] * .25, cy=pr["SH"] * .33)
    W(B / "faces.json", [x or fb for x in faces]); print(f"Ready: {len(need_f)} frames, {len(mat)} cut-outs.")


_d = {}
def face(im, minh=.05):
    import cv2; s = 640 / max(im.shape[:2]); im = cv2.resize(im, None, fx=s, fy=s); k = im.shape[1::-1]
    if k not in _d: _d[k] = cv2.FaceDetectorYN.create(str(SKILL / "assets/yunet.onnx"), "", k, .7)
    r = _d[k].detect(im)[1]
    if r is None: return None
    b = max(r, key=lambda x: x[2] * x[3]); return None if b[3] < minh * k[1] else ((b[0] + b[2] / 2) / s, b[1] / s, (b[1] + b[3]) / s, b[0] / s, (b[0] + b[2]) / s)


def sheet(files, out, cols=None):
    import cv2; ims = [cv2.imread(str(f)) for f in files]; h = 520; ims = [cv2.resize(x, (round(x.shape[1] * h / x.shape[0]), h), interpolation=cv2.INTER_AREA) for x in ims]
    cols = cols or (6 if ims[0].shape[1] < h else 3)
    for x, f in zip(ims, files): cv2.putText(x, Path(f).stem.lstrip("0") or "0", (8, 24), 0, .7, (0, 0, 0), 4); cv2.putText(x, Path(f).stem.lstrip("0") or "0", (8, 24), 0, .7, (255, 255, 255), 2)
    while len(ims) % cols: ims.append(np.zeros_like(ims[0]))
    cv2.imwrite(str(out), np.vstack([np.hstack(ims[i:i + cols]) for i in range(0, len(ims), cols)]), [1, 88])


def spots(E, panels=None, per=3):
    q = E["panels"]; return [int(q[p] + (q[p + 1] - q[p] - 1) * k) for p in (panels if panels is not None else range(len(q) - 1)) for k in ([.12, .5, .96] if per == 3 else [.04, .2, .36, .52, .68, .96])]


def look(P, a):
    gate(P); _, _, E = timeline(P); need(P / "build/faces.json", "Run build first.")
    fr = [int(x) for x in a.frames] or (spots(E, [a.panel - 1], 6) if a.panel else spots(E)); shutil.rmtree(P / "build/look", ignore_errors=True)
    node("shoot.js", P, SKILL, "look", ",".join(map(str, fr))); fs = [P / f"build/look/{n:05d}.jpg" for n in sorted(set(fr))]
    for k in range(0, len(fs), 18): sheet(fs[k:k + 18], P / f"build/look-{k//18+1}.jpg"); print("Open and check:", P / f"build/look-{k//18+1}.jpg")


def render(P, a):
    gate(P); _, _, E = timeline(P); need(P / "build/faces.json", "Run build first."); q = E["panels"]
    pick = [int(x) - 1 for x in a.panels.split(",")] if a.panels else range(len(q) - 1); fr = [n for p in pick for n in range(q[p], q[p + 1])]
    W(P / "build/todo.json", fr); node("shoot.js", P, SKILL, "out", "@")
    for f in (P / "build/out").glob("*.jpg"):
        if int(f.stem) >= q[-1]: f.unlink()


# ---------- finish ----------
def finish(P, a):
    gate(P); d, pr, E = timeline(P); N = E["panels"][-1]; out = P / "build/out"; miss = [n for n in range(N) if not (out / f"{n:05d}.jpg").exists()]
    if miss: die(f"{len(miss)} frames are not rendered yet, first {miss[0]}. Run render.")
    import sound; cues, report = sound.mix(P, E, pr["fps"]); (P / "final").mkdir(exist_ok=True)
    k = 1 + max([int(m.group(1)) for f in (P / "final").glob("*-v*.mp4") if (m := re.search(r"-v(\d+)\.mp4$", f.name))], default=0)
    name = re.sub(r"[^\w-]+", "-", d["title"]).strip("-").lower() or "edit"; f = P / f"final/{name}-v{k}.mp4"
    sh("ffmpeg", "-v", "error", "-y", "-framerate", pr["fps"], "-i", out / "%05d.jpg", "-i", P / "build/mix.wav", "-c:v", "libx264", "-preset", "medium", "-crf", 19, "-maxrate", "12M", "-bufsize", "24M",
       "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "192k", "-frames:v", N, "-t", N / pr["fps"], "-movflags", "+faststart", f)
    qa(P, a, f, report)


def _chk(a):
    import cv2; cv2.setNumThreads(1); p, n, cap, pip = a; im = cv2.imread(p); r = face(im); bad = False
    if r and cap: bad = min(r[4], cap[2]) - max(r[3], cap[0]) > 4 and min(r[2], cap[3]) - max(r[1], cap[1]) > 4
    return n, bad, float(im.mean())


def qa(P, a, f=None, report=None):
    from difflib import SequenceMatcher
    d, pr, E = timeline(P); N = E["panels"][-1]; fs = pr["fps"]; f = f or max((P / "final").glob("*.mp4"), key=os.path.getmtime); R = []; caps = J(P / "build/caps.json")
    with ProcessPoolExecutor(min(4, os.cpu_count() or 2)) as x: r = list(x.map(_chk, [(str(P / f"build/out/{n:05d}.jpg"), n, caps.get(str(n)), 0) for n in range(0, N, 3)], chunksize=16))
    hit = [n for n, b, _ in r if b]; dark = [n for n, _, m in r if m < 8]
    R.append((not hit, f"captions over a face: {len(hit)} of {len(r)} frames checked" + (f", frames {hit[:8]}" if hit else "")))
    R.append((not dark, f"black frames: {len(dark)}" + (f" {dark[:8]}" if dark else "")))
    L = float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)])); R.append((abs(L - N / fs) < .15, f"length {L:.2f} s, planned {N/fs:.2f} s"))
    o = sp.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"], capture_output=True, text=True).stderr
    I = float(re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", o)[-1]); pk = float(re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", o)[-1])
    R.append((-17 <= I <= -13 and pk <= -.9, f"loudness {I} LUFS (goal -15), highest peak {pk} dB (limit -1)"))
    if report: R += report
    if not a.fast:
        norm = lambda s: re.findall(r"[^\W_]+", s.lower().replace("'", "").replace("’", "")); want = [x for w in J(P / "build/cap.json") for x in norm(w["w"])]
        got = [x for w in transcribe_file(f, pr["lang"])[0] for x in norm(w["w"])]; sm = SequenceMatcher(None, want, got, False); lost = [" ".join(want[i:j]) + (f" (heard: {' '.join(got[k:l])})" if l > k else "") for t, i, j, k, l in sm.get_opcodes() if t in ("delete", "replace")]
        R.append((sm.ratio() > .9, f"voice check: {sm.ratio()*100:.0f}% of the words heard again" + (f"; listen to: {'; '.join(lost[:8])}" if lost else "")))
    else: R.append((None, "voice check skipped (--fast)"))
    sheet([P / f"build/out/{n:05d}.jpg" for n in spots(E)][:36], P / "build/final-sheet.jpg")
    txt = "\n".join({True: "PASS  ", False: "FIX   ", None: "SKIP  "}[ok] + m for ok, m in R); (P / "final/report.txt").write_text(f"{f.name}\n{txt}\n", encoding="utf-8")
    print(f"\n{txt}\n\nVideo: {f}\nNow open build/final-sheet.jpg and look at every picture. The checks cannot judge taste or hear the mix."); sys.exit(0 if all(x[0] is not False for x in R) else 1)


if __name__ == "__main__":
    p = argparse.ArgumentParser(); s = p.add_subparsers(dest="cmd", required=True); F = dict(new=new, transcribe=transcribe, draft=draft, board=board, approve=approve, build=build, look=look, render=render, finish=finish, qa=qa)
    for n in F:
        q = s.add_parser(n); q.add_argument("project")
        if n == "new": q.add_argument("--source", required=True); q.add_argument("--script"); q.add_argument("--title"); q.add_argument("--shape", default="9:16", choices=SHAPES); q.add_argument("--lang")
        if n == "transcribe": q.add_argument("--model", default="large-v3-turbo")
        if n in ("transcribe", "draft"): q.add_argument("--force", action="store_true")
        if n == "approve": q.add_argument("--words", required=True)
        if n == "look": q.add_argument("frames", nargs="*"); q.add_argument("--panel", type=int)
        if n == "render": q.add_argument("--panels")
        if n in ("finish", "qa"): q.add_argument("--fast", action="store_true", help="skip listening to the final file again")
    a = p.parse_args(); P = Path(a.project).expanduser().resolve()
    if a.cmd != "new": need(P / "project.json", f"{P} is not a project. Run new first.")
    F[a.cmd](P, a)

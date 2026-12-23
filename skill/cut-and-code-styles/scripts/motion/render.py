"""Motion pass renderer: transparent canvas overlay (captions + motion graphics) over the built reel.

  cc.py motion render PROJECT --motion motion.json [--width 540|1080] [--approved-revision HASH]

Without --approved-revision it writes a PREVIEW (work/PROJECT/previews/). Final export needs the revision hash
printed by `motion lint`. Overlay frames are rendered by stepping a deterministic clock in headless Chrome.
"""
import base64, hashlib, json, re, subprocess as sp, sys, time
import numpy as np
from pathlib import Path

HERE = Path(__file__).parent


def fonts_css():
    css = (HERE.parent / "web" / "theme.css").read_text(encoding="utf-8")
    bf = HERE / "web" / "brandfonts.css"
    return "".join(re.findall(r"@font-face\{.*?\}", css, flags=re.S)) + (bf.read_text(encoding="utf-8") if bf.exists() else "")


def with_assets(motion, root):
    """inline image assets as data URIs (keeps the page self-contained and file-access free)"""
    import mimetypes
    assets = {}
    for e in motion.get("elements", []):
        if e.get("type") == "image" and e.get("src") and not e["src"].startswith("data:"):
            f = Path(e["src"]) if Path(e["src"]).is_absolute() else Path(root) / e["src"]
            mt = mimetypes.guess_type(str(f))[0] or "image/png"
            assets[e["src"]] = f"data:{mt};base64," + base64.b64encode(f.read_bytes()).decode()
    clips = {e["src"]: clip_frames(e, root) for e in motion.get("elements", []) if e.get("type") == "clip" and e.get("src")}
    return {**motion, **({"_assets": assets} if assets else {}), **({"_clips": clips} if clips else {})}


def has_alpha(f):
    d = json.loads(sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=pix_fmt,codec_name:stream_tags=alpha_mode,ALPHA_MODE", "-of", "json", str(f)]))["streams"][0]
    tag = {k.lower(): v for k, v in d.get("tags", {}).items()}.get("alpha_mode") == "1"
    return tag or bool(re.match(r"(yuva|rgba|bgra|argb|abgr|gbrap)", d.get("pix_fmt", ""))), d["codec_name"]


_CLIPS = {}  # decoded clips, so the Studio does not decode them again on every live edit


def clip_frames(e, root):
    """B-roll as 24 fps data URIs from `from` seconds, sized to its card. Clips with transparency keep it (rendered
    motion graphics from Remotion, After Effects and similar)."""
    import tempfile
    f = Path(e["src"]) if Path(e["src"]).is_absolute() else Path(root) / e["src"]
    if not f.is_file(): raise ValueError(f"B-roll clip not found: {f}")
    dur = min(8.0, e["t"][1] - e["t"][0]); w = int(min(1080, e.get("w", 900)) // 2 * 2)
    alpha, codec = has_alpha(f); ext, mt = ("png", "image/png") if alpha else ("jpg", "image/jpeg")
    if alpha: e["alpha"] = True
    key = (str(f), f.stat().st_mtime_ns, e.get("from", 0), dur, w)
    if key in _CLIPS: return _CLIPS[key]
    dec = ["-c:v", "libvpx-vp9" if codec == "vp9" else "libvpx"] if alpha and codec in ("vp8", "vp9") else []
    with tempfile.TemporaryDirectory() as td:
        sp.run(["ffmpeg", "-v", "error", *dec, "-ss", str(e.get("from", 0)), "-t", str(dur + .1), "-i", str(f), "-an", "-vf", f"fps=24,scale={w}:-2", *(["-pix_fmt", "rgba"] if alpha else ["-q:v", "4"]), f"{td}/%04d.{ext}"], check=True)
        frames = [f"data:{mt};base64," + base64.b64encode(p.read_bytes()).decode() for p in sorted(Path(td).glob("*." + ext))]
    if len(_CLIPS) > 12: _CLIPS.clear()
    _CLIPS[key] = frames
    return frames


def level(path, target=-14.0, sfx=None, sfx_peak=None):
    """Bring the voice to the social delivery level, then lay the sound effects under it.

    The effects are added after the voice is levelled, so `sfx_peak` (dBFS) is exactly how loud the loudest one is in
    the finished file. Returns the voice loudness before and the gain given to the effects."""
    log = sp.run(["ffmpeg", "-hide_banner", "-i", str(path), "-map", "0:a:0", "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r'"input_i"\s*:\s*"(-?[\d.]+)"', log); quiet = not m or float(m.group(1)) < -45
    if quiet and not sfx: return None
    voice = f"[0:a]aformat=channel_layouts=stereo,volume={0 if quiet else target - float(m.group(1)):.2f}dB,alimiter=limit=0.84:level=false"
    tmp = path.with_name("level.mp4"); inputs, graph = ["-i", str(path)], voice + "[a]"
    if sfx:
        from scipy.io import wavfile
        loudest = float(np.abs(wavfile.read(sfx)[1].astype(np.float64)).max()) / 32768
        if loudest > 1e-4:
            inputs += ["-i", str(sfx)]
            graph = voice + f"[v];[1:a]volume={sfx_peak - 20 * np.log10(loudest):.2f}dB[s];[v][s]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89:level=false[a]"
    sp.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "0:v:0", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-movflags", "+faststart", str(tmp)], check=True)
    tmp.replace(path)
    return None if quiet else round(float(m.group(1)), 1)


def picture_key(proj, motion, width, base):
    """Same key, same picture: everything that is drawn, without the sound settings."""
    def bare(o):
        if isinstance(o, dict): return {k: bare(v) for k, v in o.items() if k not in ("sfx", "sfxGain", "sfxPeak", "_scenes")}
        return [bare(v) for v in o] if isinstance(o, list) else o
    files = [(f.name, f.stat().st_mtime_ns) for f in [base, *([Path(motion["_dir"]) / motion["matte"]] if motion.get("matte") else []), *(Path(motion["_dir"]) / e["src"] for e in motion.get("elements", []) if e.get("src"))] if f.is_file()]
    return hashlib.sha256(json.dumps([proj, bare({k: v for k, v in motion.items() if k != "_dir"}), width, files, hashlib.sha256((engine_js() + Path(__file__).read_text(encoding="utf-8")).encode()).hexdigest()], sort_keys=True, default=str).encode()).hexdigest()


def engine_js():
    return "\n".join((HERE / "web" / f).read_text(encoding="utf-8") for f in ("motion.js", "look.js", "scenes.js"))


def page_html(motion):
    h = (HERE / "web" / "motion.html").read_text(encoding="utf-8")
    return (h.replace("/*FONTS*/", fonts_css()).replace("/*MOTION*/null", json.dumps(motion)).replace("/*JS*/", engine_js()))


def revision(project, motion):
    return hashlib.sha256((json.dumps(project, sort_keys=True) + json.dumps(motion, sort_keys=True)).encode()).hexdigest()[:12]


class Stage:
    """The motion page in headless Chrome, stacked onto the video one frame at a time."""

    def __init__(self, motion, tmp):
        from playwright.sync_api import sync_playwright
        from proof import chrome
        html = Path(tmp) / "motion.html"
        html.write_text(page_html(motion), encoding="utf-8")
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(executable_path=chrome(), args=["--disable-gpu", "--allow-file-access-from-files"])
        self.tab = self.browser.new_page(viewport={"width": 1080, "height": 1920})
        self.tab.on("pageerror", lambda e: print("Browser:", e, flush=True))
        self.tab.goto(html.resolve().as_uri())
        self.tab.wait_for_function("window.ccReady===true", timeout=30000)
        self.tab.evaluate("async()=>{await Promise.all([...[...document.fonts].map(f=>f.family)].map(f=>document.fonts.load('80px '+f,f==='Deva'?'\u0905':f==='Gujr'?'\u0a85':'A')));await document.fonts.ready;await window.ccAssets}")

    def __enter__(self): return self

    def __exit__(self, *a): self.browser.close(); self.pw.stop()

    def _draw(self, t, layer, video=None, person=None):
        import cv2
        raw = self.tab.evaluate("([t,l,v,p])=>window.ccFrame(t,l,v,p)", [t, layer, video, person])
        return cv2.imdecode(np.frombuffer(base64.b64decode(raw), np.uint8), cv2.IMREAD_UNCHANGED)

    @staticmethod
    def _over(base, top, keep=None):
        """top (BGRA) over base. keep (gray) hides it where the speaker is."""
        import cv2
        x, y, w, h = cv2.boundingRect(top[:, :, 3])
        if not w: return base
        cut = (slice(y, y + h), slice(x, x + w)); al = top[cut][:, :, 3]
        if keep is not None: al = cv2.multiply(al, 255 - keep[cut], scale=1 / 255)
        al = cv2.merge([al] * 3)
        base[cut] = cv2.add(cv2.multiply(base[cut], 255 - al, scale=1 / 255), cv2.multiply(top[cut][:, :, :3].copy(), al, scale=1 / 255))
        return base

    def compose(self, t, base, matte=None):
        import cv2
        need = self.tab.evaluate("t=>window.ccNeeds(t)", t)
        if need["full"]:
            uri = lambda ext, img, *o: f"data:image/{ext};base64," + base64.b64encode(cv2.imencode("." + ext, img, *o)[1].tobytes()).decode()
            person = None
            if matte is not None:
                small = cv2.resize(matte, (540, 960), interpolation=cv2.INTER_AREA)
                person = uri("png", cv2.merge([np.zeros_like(small)] * 3 + [small]), [cv2.IMWRITE_PNG_COMPRESSION, 1])
            return self._draw(t, "full", uri("jpeg", base, [cv2.IMWRITE_JPEG_QUALITY, 95]), person)
        base = base.copy()
        if need["rear"]: base = self._over(base, self._draw(t, "rear"), matte)
        if need["front"]: base = self._over(base, self._draw(t, "front"))
        return base


def color_matrix(path):
    """Untagged HD video is BT.709 by convention. Saying so keeps brand colours exact through the round trip."""
    c = sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_space", "-of", "csv=p=0", str(path)]).decode().strip().strip(",")
    return "bt601" if c in ("smpte170m", "bt470bg") else "bt709"


def raw_frames(path, gray=False, n=None):
    ch, vf = (1, "scale=1080:1920,format=gray") if gray else (3, f"scale=1080:1920:in_color_matrix={color_matrix(path)},format=bgr24")
    p = sp.Popen(["ffmpeg", "-v", "error", "-i", str(path), "-an", "-vf", vf, *(["-frames:v", str(n)] if n else []), "-f", "rawvideo", "pipe:1"], stdout=sp.PIPE, bufsize=1080 * 1920 * ch)
    size, last = 1080 * 1920 * ch, None
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size: break
            last = np.frombuffer(buf, np.uint8).reshape((1920, 1080) if gray else (1920, 1080, 3)); yield last
        while last is not None: yield last  # a matte or video one frame short holds its last picture
    finally:
        p.stdout.close(); p.kill(); p.wait()


def finish_filter(fin):
    parts = []
    if fin.get("vignette", 0): parts.append(f"vignette=angle=PI/{fin.get('vignette_angle', 5.5)}")
    if fin.get("grain", 0): parts.append(f"noise=alls={int(fin['grain'])}:allf=t")
    return ",".join(parts)


def render(project_dir, motion_path, width=540, approved=None):
    import studio as st
    project_dir = Path(project_dir)
    motion = json.loads(Path(motion_path).read_text(encoding="utf-8"))
    proj = json.loads((project_dir / "project.json").read_text(encoding="utf-8"))
    rev = revision(proj, motion)
    motion = with_assets(motion, Path(motion_path).parent)
    # card backgrounds: the engine paints scene bg/shade in its canvas; the motion pass does it when the engine pass is skipped
    t0, scs = 0.0, []
    for sc in proj["scenes"]:
        scs.append([t0, t0 + sc["duration"], sc.get("bg", "#000000"), sc.get("shade", 0)]); t0 += sc["duration"]
    if approved is not None and approved != rev:
        sys.exit("Approval must match the current revision " + rev)
    n = round(proj["duration"] * 24)
    out_dir = project_dir / ("exports" if approved else "previews") / ("motion-" + time.strftime("%Y%m%d-%H%M%S") + "-" + rev)
    out_dir.mkdir(parents=True)
    base = engine_base(project_dir, proj, approved)
    has_layers = base.name != "source.mp4"  # engine layers are drawn first, at full width
    if not has_layers: motion = {**motion, "_scenes": scs}
    mp = matte_path(motion, motion_path)
    vf = ",".join(x for x in (finish_filter(motion.get("finish", {})), f"scale={width}:-2:flags=lanczos:out_color_matrix=bt709:out_range=tv", "format=yuv420p") if x) + "[v]"
    sounds, track, peak = "off", None, None
    if motion.get("sfx", True):
        from motion import sfx as S
        track = out_dir / "motion-sfx.wav"; peak = float(motion.get("sfxPeak", S.PEAK))
        sounds = S.track(project_dir, motion, n / 24, track)
        if sounds == "none": print("No sound effects: this copy of the skill has no sound pack in assets/sfx (see references/motion/sounds.md).", file=sys.stderr, flush=True)
    key = picture_key(proj, {**motion, "_dir": str(Path(motion_path).parent)}, width, base); out = out_dir / "reel.mp4"
    # only the sound changed since an earlier render: keep its picture, redo the sound in seconds
    same = next((k.parent / "reel.mp4" for k in sorted(out_dir.parent.glob("*/picture.key"), reverse=True) if k.read_text() == key and (k.parent / "reel.mp4").is_file()), None)
    if same:
        print("Same picture as an earlier render, only redoing the sound", flush=True)
        sp.run(["ffmpeg", "-v", "error", "-y", "-i", str(same), "-i", str(base), "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-t", str(n / 24), str(out)], check=True)
    else:
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1080x1920", "-framerate", "24", "-i", "pipe:0", "-i", str(base),
               "-filter_complex", "[0:v]" + vf, "-map", "[v]", "-map", "1:a:0", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-c:a", "copy", "-t", str(n / 24), "-movflags", "+faststart", str(out)]
        import tempfile
        p = sp.Popen(cmd, stdin=sp.PIPE); video = raw_frames(base); mattes = raw_frames(mp, gray=True) if mp else None
        with tempfile.TemporaryDirectory() as td, Stage(motion, td) as stage:
            for i in range(n):
                p.stdin.write(stage.compose(i / 24, next(video), next(mattes) if mattes else None).tobytes())
                if i % 48 == 0: print(f"motion frame {i}/{n}", flush=True)
        video.close()
        if mattes: mattes.close()
        p.stdin.close()
        if p.wait(): sys.exit("ffmpeg failed")
    was = level(out, sfx=track, sfx_peak=peak)
    (out_dir / "picture.key").write_text(key)
    (out_dir / "motion.json").write_text(json.dumps({k: v for k, v in motion.items() if not k.startswith("_")}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"revision": rev, "file": str(out_dir / "reel.mp4"), "frames": n, "sounds": sounds, "sfx_peak_db": peak, "loudness_before": was, "loudness_target": -14, "final": bool(approved)}))
    return out_dir / "reel.mp4"


def engine_base(project_dir, proj, approved=None):
    """The built reel with the engine's own layers (cards, images, shapes) drawn. Cached until the project changes."""
    if not any(not l.get("hidden") for s in proj["scenes"] for l in s["layers"]): return project_dir / "source.mp4"
    import proof, shutil, studio as st
    out = project_dir / "cache" / f"engine-{st.digest(proj)[:16]}{'-final' if approved else ''}.mp4"
    if not out.is_file():
        st.base = project_dir
        made = proof.render(1080, st.digest(proj) if approved else None)
        out.parent.mkdir(exist_ok=True); shutil.copyfile(made, out)
    return out


def behind(motion):
    """What needs the speaker's cut-out: layers behind them, captions behind them, and looks on the speaker or room."""
    return [e for e in motion.get("elements", []) if e.get("behind") or (e["type"] == "look" and e.get("on", "all") != "all")], bool((motion.get("captions") or {}).get("behind"))


def matte_path(motion, motion_path):
    if not any(behind(motion)): return None
    if not motion.get("matte"): raise ValueError("Layers or captions with behind, and looks on the speaker or room, need a top-level \"matte\" video (cc.py motion matte)")
    f = Path(motion["matte"]) if Path(motion["matte"]).is_absolute() else Path(motion_path).parent / motion["matte"]
    if not f.is_file(): raise ValueError(f"Matte video not found: {f}")
    return f


def board(project_dir, motion_path, out, times=None, tile=270):
    """Storyboard: stills of the base video + overlay at key times (element midpoints and hero words), for review
    before the full render (idea from matt-j-penny/storyboard; original code)."""
    import cv2, numpy as np, tempfile
    project_dir = Path(project_dir); motion = with_assets(json.loads(Path(motion_path).read_text(encoding="utf-8")), Path(motion_path).parent)
    proj = json.loads((project_dir / "project.json").read_text(encoding="utf-8"))
    t0, scs = 0.0, []
    for sc in proj["scenes"]:
        scs.append([t0, t0 + sc["duration"], sc.get("bg", "#000000"), sc.get("shade", 0)]); t0 += sc["duration"]
    base = engine_base(project_dir, proj); mp = matte_path(motion, motion_path)
    if base.name == "source.mp4": motion = {**motion, "_scenes": scs}
    def grab(src, k, gray=False):
        vf, ch = ("scale=1080:1920,format=gray", 1) if gray else (f"scale=1080:1920:in_color_matrix={color_matrix(src)},format=bgr24", 3)
        raw = sp.run(["ffmpeg", "-v", "error", "-ss", str(k / 24), "-i", str(src), "-frames:v", "1", "-vf", vf, "-f", "rawvideo", "pipe:1"], capture_output=True).stdout
        return np.frombuffer(raw, np.uint8).reshape((1920, 1080) if gray else (1920, 1080, 3))
    if times is None:
        times = sorted({round((e["t"][0] + min(e["t"][1], e["t"][0] + 1.2)) / 2, 2) for e in motion.get("elements", []) if e["type"] not in ("wipe",)})
        times = (times + [round(t0 * f, 2) for f in (.05, .5, .95)])
        times = sorted(set(times))[:12]
    n = round(proj["duration"] * 24); tiles = []
    with tempfile.TemporaryDirectory() as td, Stage(motion, td) as stage:
        for k in sorted({min(n - 1, round(t * 24)) for t in times}):
            img = stage.compose(k / 24, grab(base, k), grab(mp, k, True) if mp else None)
            img = cv2.resize(img, (tile, tile * 16 // 9), interpolation=cv2.INTER_AREA)
            cv2.putText(img, f"{k / 24:.2f}s", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 2)
            tiles.append(img)
    while len(tiles) % 6: tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(json.dumps({"board": str(out), "times": times}))

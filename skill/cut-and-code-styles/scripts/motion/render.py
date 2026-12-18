"""Motion pass renderer: transparent canvas overlay (captions + motion graphics) over the built reel.

  cc.py motion render PROJECT --motion motion.json [--width 540|1080] [--approved-revision HASH]

Without --approved-revision it writes a PREVIEW (work/PROJECT/previews/). Final export needs the revision hash
printed by `motion lint`. Overlay frames are rendered by stepping a deterministic clock in headless Chrome.
"""
import base64, hashlib, json, re, subprocess as sp, sys, time
from pathlib import Path

HERE = Path(__file__).parent


def fonts_css():
    css = (HERE.parent / "web" / "theme.css").read_text()
    bf = HERE / "web" / "brandfonts.css"
    return "".join(re.findall(r"@font-face\{.*?\}", css, flags=re.S)) + (bf.read_text() if bf.exists() else "")


def with_assets(motion, root):
    """inline image assets as data URIs (keeps the page self-contained and file-access free)"""
    import mimetypes
    assets = {}
    for e in motion.get("elements", []):
        if e.get("type") == "image" and e.get("src") and not e["src"].startswith("data:"):
            f = Path(e["src"]) if Path(e["src"]).is_absolute() else Path(root) / e["src"]
            mt = mimetypes.guess_type(str(f))[0] or "image/png"
            assets[e["src"]] = f"data:{mt};base64," + base64.b64encode(f.read_bytes()).decode()
    return {**motion, "_assets": assets} if assets else motion


def page_html(motion):
    h = (HERE / "web" / "motion.html").read_text()
    js = (HERE / "web" / "motion.js").read_text()
    return (h.replace("/*FONTS*/", fonts_css()).replace("/*MOTION*/null", json.dumps(motion)).replace("/*JS*/", js))


def revision(project, motion):
    return hashlib.sha256((json.dumps(project, sort_keys=True) + json.dumps(motion, sort_keys=True)).encode()).hexdigest()[:12]


def overlay_frames(motion, n, tmp, only=None):
    from playwright.sync_api import sync_playwright
    from proof import chrome
    html = tmp / "motion.html"
    html.write_text(page_html(motion))
    with sync_playwright() as w:
        b = w.chromium.launch(executable_path=chrome(), args=["--disable-gpu", "--allow-file-access-from-files"])
        tab = b.new_page(viewport={"width": 1080, "height": 1920})
        tab.on("pageerror", lambda e: print("Browser:", e, flush=True))
        tab.goto("file://" + str(html))
        tab.wait_for_function("window.ccReady===true", timeout=30000)
        tab.evaluate("async()=>{await Promise.all(['Strong','Poster','Book','Italic','Syne','Grotesk'].map(f=>document.fonts.load('80px '+f)));await document.fonts.ready;await window.ccAssets}")
        for k in range(n):
            if only is not None and not only(k / 24):
                yield None; continue
            png = tab.evaluate("t=>{renderAt(t);return document.getElementById('c').toDataURL('image/png').split(',')[1]}", k / 24)
            yield base64.b64decode(png)
        b.close()


def finish_filter(fin):
    parts = []
    if fin.get("vignette", 0): parts.append(f"vignette=angle=PI/{fin.get('vignette_angle', 5.5)}")
    if fin.get("grain", 0): parts.append(f"noise=alls={int(fin['grain'])}:allf=t")
    return ",".join(parts)


def render(project_dir, motion_path, width=540, approved=None):
    import studio as st
    project_dir = Path(project_dir)
    motion = json.loads(Path(motion_path).read_text())
    proj = json.loads((project_dir / "project.json").read_text())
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
    base = project_dir / "source.mp4"
    has_layers = any(not l.get("hidden") for s in proj["scenes"] for l in s["layers"])
    if has_layers:  # engine layers (cards, images, shapes) rendered first, at full width
        import proof
        st.base = project_dir
        base = proof.render(1080, None) if approved is None else proof.render(1080, st.digest(proj))
    if not has_layers: motion = {**motion, "_scenes": scs}
    rear = [e for e in motion.get("elements", []) if e.get("behind")]
    matte = motion.get("matte")
    if rear and not matte: sys.exit("Elements with behind:true need a top-level \"matte\" video (cc.py motion matte)")
    fin = finish_filter(motion.get("finish", {}))
    scale = f",scale={width}:-2:flags=lanczos" if width != 1080 else ""
    rear_in = []
    if rear:
        import tempfile as _tf
        rdir = Path(_tf.mkdtemp(prefix="ccrear"))
        rm = {**motion, "captions": None, "_scenes": [], "elements": rear}
        blank = None
        for i, png in enumerate(overlay_frames(rm, n, rdir, only=lambda t: any(e["t"][0] - .05 <= t <= e["t"][1] + .05 for e in rear))):
            if png is None:
                if blank is None:
                    import cv2, numpy as _np
                    ok, enc = cv2.imencode(".png", _np.zeros((1920, 1080, 4), _np.uint8)); blank = enc.tobytes()
                png = blank
            (rdir / f"{i:05d}.png").write_bytes(png)
        mp = Path(matte) if Path(matte).is_absolute() else Path(motion_path).parent / matte
        rear_in = ["-framerate", "24", "-i", str(rdir / "%05d.png"), "-i", str(mp)]
    front = {**motion, "elements": [e for e in motion.get("elements", []) if not e.get("behind")]}
    # inputs: 0 base video, 1 front overlay pipe, 2 sfx wav (optional), then rear frames + matte (optional)
    sfx_in, amap, acodec = [], ["-map", "0:a:0"], ["-c:a", "copy"]
    if motion.get("sfx", True):
        from motion import sfx as S
        edit = None
        ep = project_dir / "recipe.json"
        if ep.exists():
            from styles import expand
            edit = expand(json.loads(ep.read_text()))[0]
        S.render(S.events_from(motion, edit), n / 24, out_dir / "motion-sfx.wav")
        sfx_in = ["-i", str(out_dir / "motion-sfx.wav")]
        amap, acodec = ["-map", "[a]"], ["-c:a", "aac", "-b:a", "192k"]
    k = 2 + len(sfx_in) // 2
    if rear:
        vf = (f"[{k + 1}:v]scale=1080:1920,format=gray,negate[mi];[{k}:v]format=rgba,split[r1][r2];[r1]alphaextract[ra];[ra][mi]blend=all_mode=multiply[na];"
              f"[r2][na]alphamerge[rr];[0:v][rr]overlay=0:0:format=auto[b0];[1:v]format=rgba[o];[b0][o]overlay=0:0:format=auto:shortest=1")
    else:
        vf = "[1:v]format=rgba[o];[0:v][o]overlay=0:0:format=auto:shortest=1"
    vf += (("," + fin) if fin else "") + scale + ",format=yuv420p[v]"
    if sfx_in:
        vf += f";[0:a][2:a]amix=inputs=2:duration=first:normalize=0:weights='1 {motion.get('sfxGain', 0.8)}',alimiter=limit=0.89:level=false[a]"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(base), "-f", "image2pipe", "-framerate", "24", "-c:v", "png", "-i", "pipe:0"] + sfx_in + rear_in + [
           "-filter_complex", vf, "-map", "[v]"] + amap + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17"] + acodec + [
           "-t", str(n / 24), "-movflags", "+faststart", str(out_dir / "reel.mp4")]
    p = sp.Popen(cmd, stdin=sp.PIPE)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        for i, png in enumerate(overlay_frames(front, n, Path(td))):
            p.stdin.write(png)
            if i % 48 == 0: print(f"motion frame {i}/{n}", flush=True)
    p.stdin.close()
    if p.wait(): sys.exit("ffmpeg failed")
    (out_dir / "motion.json").write_text(json.dumps(motion, indent=1))
    print(json.dumps({"revision": rev, "file": str(out_dir / "reel.mp4"), "frames": n, "final": bool(approved)}))
    return out_dir / "reel.mp4"


def board(project_dir, motion_path, out, times=None):
    """Storyboard: stills of the base video + overlay at key times (element midpoints and hero words), for review
    before the full render (idea from matt-j-penny/storyboard; original code)."""
    import cv2, numpy as np, tempfile
    project_dir = Path(project_dir); motion = with_assets(json.loads(Path(motion_path).read_text()), Path(motion_path).parent)
    proj = json.loads((project_dir / "project.json").read_text())
    t0, scs = 0.0, []
    for sc in proj["scenes"]:
        scs.append([t0, t0 + sc["duration"], sc.get("bg", "#000000"), sc.get("shade", 0)]); t0 += sc["duration"]
    motion = {**motion, "_scenes": scs}
    if times is None:
        times = sorted({round((e["t"][0] + min(e["t"][1], e["t"][0] + 1.2)) / 2, 2) for e in motion.get("elements", []) if e["type"] not in ("wipe",)})
        times = (times + [round(t0 * f, 2) for f in (.05, .5, .95)])
        times = sorted(set(times))[:12]
    n = round(proj["duration"] * 24); want = {round(t * 24) for t in times}
    tiles = []
    with tempfile.TemporaryDirectory() as td:
        for k, png in enumerate(overlay_frames({**motion, "elements": [e for e in motion.get("elements", []) if not e.get("behind")]}, n, Path(td), only=lambda t: round(t * 24) in want)):
            if png is None: continue
            base = sp.run(["ffmpeg", "-v", "error", "-ss", str(k / 24), "-i", str(project_dir / "source.mp4"), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"], capture_output=True).stdout
            b = np.frombuffer(base, np.uint8).reshape(1920, 1080, 3).astype(np.float32)
            o = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED).astype(np.float32)
            al = o[:, :, 3:] / 255; img = (b * (1 - al) + o[:, :, :3] * al).astype(np.uint8)
            img = cv2.resize(img, (270, 480), interpolation=cv2.INTER_AREA)
            cv2.putText(img, f"{k / 24:.2f}s", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 2)
            tiles.append(img)
    while len(tiles) % 6: tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(json.dumps({"board": str(out), "times": times}))

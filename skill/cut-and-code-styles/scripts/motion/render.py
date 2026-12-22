"""Motion pass renderer: transparent canvas overlay (captions + motion graphics) over the built reel.

  cc.py motion render PROJECT --motion motion.json [--width 540|1080] [--approved-revision HASH]

Without --approved-revision it writes a PREVIEW (work/PROJECT/previews/). Final export needs the revision hash
printed by `motion lint`. Overlay frames are rendered by stepping a deterministic clock in headless Chrome.
"""
import base64, hashlib, json, re, subprocess as sp, sys, time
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


def clip_frames(e, root):
    """B-roll as 24 fps JPEG data URIs from `from` seconds, sized to its card."""
    import tempfile
    f = Path(e["src"]) if Path(e["src"]).is_absolute() else Path(root) / e["src"]
    if not f.is_file(): raise ValueError(f"B-roll clip not found: {f}")
    dur = min(8.0, e["t"][1] - e["t"][0]); w = int(min(1080, e.get("w", 900)) // 2 * 2)
    with tempfile.TemporaryDirectory() as td:
        sp.run(["ffmpeg", "-v", "error", "-ss", str(e.get("from", 0)), "-t", str(dur + .1), "-i", str(f), "-an", "-vf", f"fps=24,scale={w}:-2", "-q:v", "4", f"{td}/%04d.jpg"], check=True)
        return ["data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode() for p in sorted(Path(td).glob("*.jpg"))]


def level(path, target=-14.0):
    """Bring the finished mix to the social delivery level. The engine's own mix lands 1 to 2 LU too hot."""
    log = sp.run(["ffmpeg", "-hide_banner", "-i", str(path), "-map", "0:a:0", "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r'"input_i"\s*:\s*"(-?[\d.]+)"', log)
    if not m or float(m.group(1)) < -45: return None
    gain = target - float(m.group(1)); tmp = path.with_name("level.mp4")
    sp.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-c:v", "copy", "-af", f"volume={gain:.2f}dB,alimiter=limit=0.84:level=false", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-movflags", "+faststart", str(tmp)], check=True)
    tmp.replace(path)
    return round(float(m.group(1)), 1)


def page_html(motion):
    h = (HERE / "web" / "motion.html").read_text(encoding="utf-8")
    js = (HERE / "web" / "motion.js").read_text(encoding="utf-8")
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
        tab.evaluate("async()=>{await Promise.all([...[...document.fonts].map(f=>f.family)].map(f=>document.fonts.load('80px '+f,f==='Deva'?'\u0905':f==='Gujr'?'\u0a85':'A')));await document.fonts.ready;await window.ccAssets}")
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
    rear, rear_caps = behind(motion)
    mp = matte_path(motion, motion_path)
    fin = finish_filter(motion.get("finish", {}))
    scale = f",scale={width}:-2:flags=lanczos" if width != 1080 else ""
    rear_in = []
    if rear or rear_caps:
        import tempfile as _tf
        rdir = Path(_tf.mkdtemp(prefix="ccrear"))
        rm = {**motion, "captions": motion["captions"] if rear_caps else None, "_capPass": "rear", "_scenes": [], "elements": rear}
        blank = None
        for i, png in enumerate(overlay_frames(rm, n, rdir, only=lambda t: rear_caps or any(e["t"][0] - .05 <= t <= e["t"][1] + .05 for e in rear))):
            if png is None:
                if blank is None:
                    import cv2, numpy as _np
                    ok, enc = cv2.imencode(".png", _np.zeros((1920, 1080, 4), _np.uint8)); blank = enc.tobytes()
                png = blank
            (rdir / f"{i:05d}.png").write_bytes(png)
        rear_in = ["-framerate", "24", "-i", str(rdir / "%05d.png"), "-i", str(mp)]
    front = {**motion, "_capPass": "front", "elements": [e for e in motion.get("elements", []) if not e.get("behind")]}
    # inputs: 0 base video, 1 front overlay pipe, 2 sfx wav (optional), then rear frames + matte (optional)
    sfx_in, amap, acodec = [], ["-map", "0:a:0"], ["-c:a", "copy"]
    if motion.get("sfx", True):
        from motion import sfx as S
        edit = None
        ep = project_dir / "recipe.json"
        if ep.exists():
            from styles import expand
            edit = expand(json.loads(ep.read_text(encoding="utf-8")))[0]
        S.render(S.events_from(motion, edit), n / 24, out_dir / "motion-sfx.wav")
        sfx_in = ["-i", str(out_dir / "motion-sfx.wav")]
        amap, acodec = ["-map", "[a]"], ["-c:a", "aac", "-b:a", "192k"]
    k = 2 + len(sfx_in) // 2
    if rear or rear_caps:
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
    was = level(out_dir / "reel.mp4")
    (out_dir / "motion.json").write_text(json.dumps({k: v for k, v in motion.items() if not k.startswith("_")}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"revision": rev, "file": str(out_dir / "reel.mp4"), "frames": n, "loudness_before": was, "loudness_target": -14, "final": bool(approved)}))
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
    return [e for e in motion.get("elements", []) if e.get("behind")], bool((motion.get("captions") or {}).get("behind"))


def matte_path(motion, motion_path):
    if not any(behind(motion)): return None
    if not motion.get("matte"): raise ValueError("Elements or captions with behind need a top-level \"matte\" video (cc.py motion matte)")
    f = Path(motion["matte"]) if Path(motion["matte"]).is_absolute() else Path(motion_path).parent / motion["matte"]
    if not f.is_file(): raise ValueError(f"Matte video not found: {f}")
    return f


def board(project_dir, motion_path, out, times=None):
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
    grab = lambda src, k, fmt, ch: np.frombuffer(sp.run(["ffmpeg", "-v", "error", "-ss", str(k / 24), "-i", str(src), "-frames:v", "1", "-vf", "scale=1080:1920", "-f", "rawvideo", "-pix_fmt", fmt, "pipe:1"], capture_output=True).stdout, np.uint8).reshape(1920, 1080, ch).astype(np.float32)
    def over(b, png, keep=1.0):
        o = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED).astype(np.float32); al = o[:, :, 3:] / 255 * keep
        return b * (1 - al) + o[:, :, :3] * al
    if times is None:
        times = sorted({round((e["t"][0] + min(e["t"][1], e["t"][0] + 1.2)) / 2, 2) for e in motion.get("elements", []) if e["type"] not in ("wipe",)})
        times = (times + [round(t0 * f, 2) for f in (.05, .5, .95)])
        times = sorted(set(times))[:12]
    n = round(proj["duration"] * 24); want = {round(t * 24) for t in times}
    tiles = []
    pick = lambda t: round(t * 24) in want
    els = motion.get("elements", []); rear, rear_caps = behind(motion); under = {}
    with tempfile.TemporaryDirectory() as td:
        if rear or rear_caps:
            under = {k: png for k, png in enumerate(overlay_frames({**motion, "captions": motion["captions"] if rear_caps else None, "_capPass": "rear", "_scenes": [], "elements": rear}, n, Path(td), only=pick)) if png}
        for k, png in enumerate(overlay_frames({**motion, "_capPass": "front", "elements": [e for e in els if not e.get("behind")]}, n, Path(td), only=pick)):
            if png is None: continue
            img = grab(base, k, "bgr24", 3)
            if k in under: img = over(img, under[k], 1 - grab(mp, k, "gray", 1) / 255)
            img = over(img, png).astype(np.uint8)
            img = cv2.resize(img, (270, 480), interpolation=cv2.INTER_AREA)
            cv2.putText(img, f"{k / 24:.2f}s", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 2)
            tiles.append(img)
    while len(tiles) % 6: tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(json.dumps({"board": str(out), "times": times}))

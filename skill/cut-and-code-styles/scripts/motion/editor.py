"""Cut & Code Studio: the local timeline app for one reel.

  cc.py motion editor PROJECT --motion path/to/motion.json [--port 0] [--no-open]

Serves on 127.0.0.1 only, with a random token in the URL. The stage runs the SAME motion.js the renderer uses, so
what you see is what renders. It stays in step with coding agents: when an agent rewrites motion.json on disk, the
open Studio carries out the changes one by one with that agent's cursor (web/live.js) and logs them. `motion note PROJECT "text" --by NAME` adds a line to that log.
Saves keep the previous version in history/. "Export final" renders 1080p only after the approval box is ticked.
"""
import json, mimetypes, os, re, secrets, shutil, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

HERE = Path(__file__).parent


def note(project_dir, by, text, at=None, el=None):
    row = {**({"el": el} if el else {}), "ts": round(time.time(), 2), "by": str(by)[:40], "text": str(text)[:300], **({"at": round(at, 2)} if at is not None else {})}
    with open(Path(project_dir) / "activity.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")


def edit_layers(motion_path, change):
    """Read, change and save a plan as one step, so agents working at the same time never lose each other's layers."""
    lock = motion_path.with_suffix(".lock")
    for _ in range(200):
        try: os.close(os.open(lock, os.O_CREAT | os.O_EXCL)); break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 10: lock.unlink()  # left behind by a program that died
            except FileNotFoundError: pass
            time.sleep(.05)
    else: raise SystemExit("Another program is holding the plan file. Try again.")
    try:
        m = json.loads(motion_path.read_text(encoding="utf-8")); out = change(m)
        tmp = motion_path.with_suffix(".tmp"); tmp.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8"); os.replace(tmp, motion_path)
        return out
    finally: lock.unlink(missing_ok=True)


def activity(project_dir, last=200):
    f = Path(project_dir) / "activity.jsonl"; out = []
    if f.is_file():
        for line in f.read_text(encoding="utf-8").splitlines()[-last:]:
            try: out.append(json.loads(line))
            except ValueError: continue  # a half-written line from an agent
    return out


def peaks(video, per_second=30):
    """Voice waveform for the timeline: one 0..1 peak per slice."""
    import numpy as np, subprocess as sp
    raw = sp.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:a:0?", "-ac", "1", "-ar", "6000", "-f", "s16le", "pipe:1"], capture_output=True).stdout
    x = np.abs(np.frombuffer(raw, "<i2").astype(np.float32)); k = 6000 // per_second
    if len(x) < k: return []
    p = x[: len(x) // k * k].reshape(-1, k).max(1)
    return [round(float(v), 2) for v in (p / max(1.0, p.max())) ** .7]


def serve(project_dir, motion_path, port=0, open_browser=True):
    from motion import render as R
    from motion.sfx import PEAK
    token = secrets.token_urlsafe(12)
    state = {"job": None, "log": "", "last": None, "base": project_dir / "source.mp4", "peaks": None}; lock = threading.Lock()
    assets_dir = motion_path.parent / "assets"

    def page():
        h = (HERE / "web" / "editor.html").read_text(encoding="utf-8")
        return (h.replace("/*TOKENS*/", (HERE / "web" / "studio-tokens.css").read_text(encoding="utf-8")).replace("/*FONTS*/", R.fonts_css()).replace("/*MOTIONJS*/", R.engine_js())
                 .replace("/*EDITORJS*/", (HERE / "web" / "editor.js").read_text(encoding="utf-8").replace("/*LIVEJS*/", (HERE / "web" / "live.js").read_text(encoding="utf-8"))))

    def scenes():
        proj = json.loads((project_dir / "project.json").read_text(encoding="utf-8")); t0, out = 0.0, []
        for sc in proj["scenes"]:
            out.append([t0, t0 + sc["duration"], sc.get("bg", "#000000"), sc.get("shade", 0), sc.get("name", "")]); t0 += sc["duration"]
        return out, proj["duration"]

    def run_render(final):
        try:
            state["log"] = "rendering…"; note(project_dir, "Studio", "rendering the final export" if final else "rendering a preview")
            proj = json.loads((project_dir / "project.json").read_text(encoding="utf-8")); m = json.loads(motion_path.read_text(encoding="utf-8"))
            rev = R.revision(proj, m)
            out = R.render(project_dir, motion_path, 1080 if final else 540, rev if final else None)
            state["last"] = str(out); state["log"] = ("final export: " if final else "preview: ") + str(out)
            note(project_dir, "Studio", ("final export ready: " if final else "preview ready: ") + str(out))
        except BaseException as e:
            state["log"] = "render failed: " + str(e); note(project_dir, "Studio", state["log"])
        finally:
            state["job"] = None

    def draft():  # a first draft is shown being built, once
        f = project_dir / ".first-draft"
        if not f.is_file(): return False
        f.unlink(); return True

    def stamp(): return str(motion_path.stat().st_mtime_ns)

    def check():
        from types import SimpleNamespace
        from motion import cli
        ep = project_dir / "recipe.json"; tmp = None
        if ep.is_file():  # a style-based recipe keeps defaults elsewhere: lint the expanded one
            from styles import expand
            tmp = project_dir / ".check.json"; tmp.write_text(json.dumps(expand(json.loads(ep.read_text(encoding="utf-8")))[0]))
        try: issues, warn = cli.lint_issues(SimpleNamespace(motion=str(motion_path), edit=str(tmp) if tmp else None, video=str(project_dir / "source.mp4")))
        finally:
            if tmp: tmp.unlink()
        return {"issues": issues, "warnings": warn}

    def sounds():
        from motion import sfx as S
        from styles import expand
        ep = project_dir / "recipe.json"
        return S.events_from(json.loads(motion_path.read_text(encoding="utf-8")), expand(json.loads(ep.read_text(encoding="utf-8")))[0] if ep.is_file() else None)

    def effects():  # the reel's effects track for the stage, cut fresh when the plan changes
        from motion import sfx as S
        f = project_dir / "cache" / "studio-sfx.wav"; f.parent.mkdir(exist_ok=True)
        with lock:
            if state.get("sfx") != stamp():
                state["sfx"] = stamp(); S.track(project_dir, json.loads(motion_path.read_text(encoding="utf-8")), scenes()[1], f, full_scale=True)
        return f

    def draw_engine():  # reels with engine cards: show them on the stage too, once they are drawn
        try:
            base = R.engine_base(project_dir, json.loads((project_dir / "project.json").read_text(encoding="utf-8")))
            if base != state["base"]: state["base"] = base; note(project_dir, "Studio", "cards drawn, stage updated")
        except BaseException as e: note(project_dir, "Studio", f"could not draw the engine cards on the stage: {e}")

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def ok(self, body, typ="application/json", code=200, extra=None):
            if isinstance(body, (dict, list)): body = json.dumps(body).encode()
            elif isinstance(body, str): body = body.encode()
            self.send_response(code); self.send_header("Content-Type", typ); self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items(): self.send_header(k, v)
            self.end_headers(); self.wfile.write(body)

        def authed(self):
            q = parse_qs(urlparse(self.path).query)
            return q.get("k", [""])[0] == token or self.headers.get("X-CC-Token") == token

        def file(self, f):
            size = f.stat().st_size; rng = self.headers.get("Range"); typ = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
            start, end = 0, size - 1
            if rng:
                m = re.match(r"bytes=(\d*)-(\d*)", rng)
                if m:
                    if m.group(1): start = int(m.group(1))
                    if m.group(2): end = min(size - 1, int(m.group(2)))
            self.send_response(206 if rng else 200); self.send_header("Content-Type", typ); self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if rng: self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            with open(f, "rb") as fh:
                fh.seek(start); left = end - start + 1
                while left > 0:
                    chunk = fh.read(min(1 << 20, left))
                    if not chunk: break
                    try: self.wfile.write(chunk)
                    except (BrokenPipeError, ConnectionResetError): return
                    left -= len(chunk)

        def do_GET(self):
            if not self.authed(): return self.ok({"error": "forbidden"}, code=403)
            u = urlparse(self.path)
            if u.path == "/": return self.ok(page(), "text/html; charset=utf-8")
            if u.path == "/video": return self.file(state["base"])
            if u.path == "/motion":
                sc, dur = scenes(); m = json.loads(motion_path.read_text(encoding="utf-8"))
                m = R.with_assets(m, motion_path.parent)
                return self.ok({"motion": m, "scenes": sc, "duration": dur, "project": project_dir.name, "stamp": stamp(), "matte": bool(m.get("matte")),
                                "path": motion_path.name, "sfxPeak": PEAK, "draft": draft()})
            if u.path == "/matte":
                m = json.loads(motion_path.read_text(encoding="utf-8")); f = motion_path.parent / m["matte"] if m.get("matte") else None
                return self.file(f) if f and f.is_file() else self.ok({"error": "no matte"}, code=404)
            if u.path == "/peaks":
                if state["peaks"] is None: state["peaks"] = peaks(project_dir / "source.mp4")
                return self.ok(state["peaks"])
            if u.path == "/sfx": return self.file(effects())
            if u.path == "/sounds": return self.ok(sounds())
            if u.path == "/check":
                try: return self.ok(check())
                except Exception as e: return self.ok({"issues": [f"the check itself failed: {e}"], "warnings": []})
            if u.path == "/pulse": return self.ok({"stamp": stamp(), "video": state["base"].name, "busy": bool(state["job"]), "log": activity(project_dir)})
            if u.path == "/status": return self.ok({"busy": bool(state["job"]), "log": state["log"], "last": bool(state["last"])})
            if u.path == "/last" and state["last"]: return self.file(Path(state["last"]))
            return self.ok({"error": "not found"}, code=404)

        def do_POST(self):
            if not self.authed(): return self.ok({"error": "forbidden"}, code=403)
            u = urlparse(self.path); n = int(self.headers.get("Content-Length", 0))
            if n > 40_000_000: return self.ok({"error": "too large"}, code=413)
            data = self.rfile.read(n) if n else b""
            if u.path == "/motion":
                if self.headers.get("X-CC-Stamp") not in (None, stamp()): return self.ok({"error": "An agent changed this file since you opened it", "conflict": True}, code=409)
                try: m = json.loads(data)
                except ValueError as e: return self.ok({"error": f"not valid JSON: {e}"}, code=400)
                if not isinstance(m, dict): return self.ok({"error": "expected a motion object"}, code=400)
                for k in ("_assets", "_scenes", "_clips"): m.pop(k, None)
                for e in m.get("elements", []): e.pop("_fit", None)
                hist = project_dir / "history"; hist.mkdir(exist_ok=True)
                shutil.copyfile(motion_path, hist / f"motion-{time.strftime('%Y%m%d-%H%M%S')}.json")
                tmp = motion_path.with_suffix(".tmp"); tmp.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8"); os.replace(tmp, motion_path)
                proj = json.loads((project_dir / "project.json").read_text(encoding="utf-8"))
                return self.ok({"saved": str(motion_path), "revision": R.revision(proj, m), "stamp": stamp()})
            if u.path == "/upload":
                name = re.sub(r"[^A-Za-z0-9._-]", "_", parse_qs(u.query).get("name", ["asset.png"])[0])[-60:]
                if not data.startswith((b"\x89PNG", b"\xff\xd8\xff", b"<svg", b"<?xml", b"RIFF")): return self.ok({"error": "PNG, JPEG, WebP or SVG only"}, code=400)
                assets_dir.mkdir(exist_ok=True); (assets_dir / name).write_bytes(data)
                return self.ok({"src": "assets/" + name})
            if u.path in ("/render", "/export"):
                if state["job"]: return self.ok({"error": "a render is already running"}, code=409)
                final = u.path == "/export"
                if final and json.loads(data or b"{}").get("approved") is not True: return self.ok({"error": "tick the approval box first"}, code=400)
                state["job"] = threading.Thread(target=run_render, args=(final,), daemon=True); state["job"].start()
                return self.ok({"started": True, "final": final})
            return self.ok({"error": "not found"}, code=404)

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    url = f"http://127.0.0.1:{srv.server_port}/?k={token}"
    print(json.dumps({"editor": url, "project": str(project_dir), "motion": str(motion_path)}), flush=True)
    note(project_dir, "Studio", "opened")
    threading.Thread(target=draw_engine, daemon=True).start()
    if open_browser:
        try: webbrowser.open(url)
        except Exception: pass
    try: srv.serve_forever()
    except KeyboardInterrupt: pass

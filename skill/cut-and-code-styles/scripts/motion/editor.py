"""Local Figma-style timeline editor for one reel.

  cc.py motion editor PROJECT --motion path/to/motion.json [--port 0] [--no-open]

Serves on 127.0.0.1 only, with a random token in the URL. The preview canvas runs the SAME motion.js the
renderer uses, so what you see is what renders. Edits (captions, colours, fonts, timing, logo/brand assets)
save back to motion.json (previous version kept as motion.json.bak-<time>). "Render preview" writes a 540p
preview; "Export final" renders 1080p and only runs after you tick the approval box.
"""
import json, mimetypes, os, re, secrets, shutil, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

HERE = Path(__file__).parent


def serve(project_dir, motion_path, port=0, open_browser=True):
    from motion import render as R
    token = secrets.token_urlsafe(12)
    state = {"job": None, "log": "", "last": None}
    assets_dir = motion_path.parent / "assets"

    def page():
        h = (HERE / "web" / "editor.html").read_text()
        return (h.replace("/*FONTS*/", R.fonts_css()).replace("/*MOTIONJS*/", (HERE / "web" / "motion.js").read_text())
                 .replace("/*EDITORJS*/", (HERE / "web" / "editor.js").read_text()))

    def scenes():
        proj = json.loads((project_dir / "project.json").read_text()); t0, out = 0.0, []
        for sc in proj["scenes"]:
            out.append([t0, t0 + sc["duration"], sc.get("bg", "#000000"), sc.get("shade", 0), sc.get("name", "")]); t0 += sc["duration"]
        return out, proj["duration"]

    def run_render(final):
        try:
            state["log"] = "rendering…"
            proj = json.loads((project_dir / "project.json").read_text()); m = json.loads(motion_path.read_text())
            rev = R.revision(proj, m)
            out = R.render(project_dir, motion_path, 1080 if final else 540, rev if final else None)
            state["last"] = str(out); state["log"] = ("final export: " if final else "preview: ") + str(out)
        except BaseException as e:
            state["log"] = "render failed: " + str(e)
        finally:
            state["job"] = None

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
            if u.path == "/video": return self.file(project_dir / "source.mp4")
            if u.path == "/motion":
                sc, dur = scenes(); m = json.loads(motion_path.read_text())
                m = R.with_assets(m, motion_path.parent)
                return self.ok({"motion": m, "scenes": sc, "duration": dur, "project": project_dir.name})
            if u.path == "/status": return self.ok({"busy": bool(state["job"]), "log": state["log"], "last": bool(state["last"])})
            if u.path == "/last" and state["last"]: return self.file(Path(state["last"]))
            return self.ok({"error": "not found"}, code=404)

        def do_POST(self):
            if not self.authed(): return self.ok({"error": "forbidden"}, code=403)
            u = urlparse(self.path); n = int(self.headers.get("Content-Length", 0)); data = self.rfile.read(n) if n else b""
            if n > 40_000_000: return self.ok({"error": "too large"}, code=413)
            if u.path == "/motion":
                m = json.loads(data); m.pop("_assets", None); m.pop("_scenes", None)
                for e in m.get("elements", []): e.pop("_fit", None)
                bak = motion_path.with_name(motion_path.name + ".bak-" + time.strftime("%H%M%S")); shutil.copyfile(motion_path, bak)
                motion_path.write_text(json.dumps(m, indent=1))
                proj = json.loads((project_dir / "project.json").read_text())
                return self.ok({"saved": str(motion_path), "revision": R.revision(proj, m)})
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
    if open_browser:
        try: webbrowser.open(url)
        except Exception: pass
    try: srv.serve_forever()
    except KeyboardInterrupt: pass

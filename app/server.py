#!/usr/bin/env python3
"""Local server for the Cut & Code app.  python3 app/server.py [port]

Serves the UI and three local APIs. Nothing leaves your machine except what your
own `claude` CLI login sends to Anthropic.
  POST /api/capabilities  what is available here
  POST /api/transcribe    audio/video bytes -> text + word times (needs faster-whisper)
  POST /api/agent         run one sub-agent step through your `claude` CLI, returns JSON
  POST /api/handoff       save the approved spec and start the render agent (Opus 5.6)
  GET  /api/job/<id>      job status and log tail
"""
import http.server, json, os, shutil, subprocess, sys, tempfile, threading, time, uuid, re

ROOT = os.path.dirname(os.path.abspath(__file__))
JOBS = os.path.join(ROOT, "jobs")
CLAUDE = os.environ.get("CC_AGENT_CMD") or shutil.which("claude")  # override for tests
MODELS = {"plan": os.environ.get("CC_PLAN_MODEL", "sonnet"), "render": os.environ.get("CC_RENDER_MODEL", "claude-opus-5-6")}

def has_whisper():
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False

def run_claude(prompt, model, cwd=None, timeout=180):
    cmd = [CLAUDE, "-p", prompt, "--model", model]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout)[-400:])
    return r.stdout

def extract_json(text):
    m = re.search(r"\{.*\}|\[.*\]", text, re.S)
    if not m:
        raise ValueError("agent did not return JSON")
    return json.loads(m.group(0))

AGENT_PROMPTS = {
    "segmenter": "You are the Segmenter for a video editing tool. Split this transcript into beats of about 1-4 seconds. Return ONLY JSON: {\"segments\":[{\"line\":str,\"start\":sec,\"dur\":sec,\"layout\":one of title|head+graphic|ui|stat|list|quote|end,\"onscreen\":short on-screen text,\"motion\":one-line motion idea,\"talkingHead\":bool}]}. Use the given word times when present.\n\nTRANSCRIPT:\n",
    "reviewer": "You are the Storyboard Reviewer. Read this storyboard JSON and return ONLY JSON: {\"issues\":[str],\"suggestions\":[str]} about pacing (something should change every 3-5 s), clarity, and missing talking-head moments.\n\nSTORYBOARD:\n",
}

def transcribe(path):
    from faster_whisper import WhisperModel
    model = WhisperModel(os.environ.get("CUT_AND_CODE_ASR_MODEL", "small"), device="cpu", compute_type="int8")
    segs, info = model.transcribe(path, word_timestamps=True)
    words, text = [], []
    for s in segs:
        text.append(s.text.strip())
        for w in s.words or []:
            words.append({"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)})
    return {"language": info.language, "text": " ".join(text), "words": words}

def start_job(spec):
    jid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    d = os.path.join(JOBS, jid); os.makedirs(d)
    json.dump(spec, open(os.path.join(d, "spec.json"), "w"), indent=2)
    brief = (
        "You are the Motion Builder. The user approved the storyboard in spec.json (this folder).\n"
        "Build the full motion graphic video it describes, segment by segment, using the brand fonts and colours in spec.brand, "
        "the audio/grade/text/captions settings, and the format in spec.format. Keep talking-head segments on screen. "
        "Write the result to output/final.mp4 and print DONE when finished. Do not change the approved segments.\n"
        "Use the Cut & Code skill in this repository if available (skill/cut-and-code-styles/SKILL.md).\n")
    open(os.path.join(d, "BRIEF.md"), "w").write(brief)
    status = {"id": jid, "state": "queued", "note": ""}
    def write(**k):
        status.update(k); json.dump(status, open(os.path.join(d, "status.json"), "w"))
    write()
    if not CLAUDE:
        write(state="needs-agent", note="No `claude` CLI found. Open this folder in your coding agent and say: follow BRIEF.md.")
        return status
    def work():
        write(state="running")
        try:
            os.makedirs(os.path.join(d, "output"), exist_ok=True)
            with open(os.path.join(d, "log.txt"), "w") as log:
                p = subprocess.run([CLAUDE, "-p", brief, "--model", MODELS["render"]], cwd=d, stdout=log, stderr=subprocess.STDOUT, timeout=3600)
            out = os.path.exists(os.path.join(d, "output", "final.mp4"))
            write(state="done" if p.returncode == 0 and out else "failed", note="" if out else "Agent finished but output/final.mp4 was not created.")
        except Exception as e:
            write(state="failed", note=str(e)[:300])
    threading.Thread(target=work, daemon=True).start()
    return status

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def send_json(self, obj, code=200):
        b = json.dumps(obj).encode(); self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def body(self):
        return self.rfile.read(int(self.headers.get("Content-Length", 0)))
    def do_GET(self):
        m = re.fullmatch(r"/api/job/([\w-]+)", self.path)
        if m:
            d = os.path.join(JOBS, m.group(1))
            if not os.path.isdir(d): return self.send_json({"error": "no such job"}, 404)
            st = json.load(open(os.path.join(d, "status.json")))
            lp = os.path.join(d, "log.txt"); st["log"] = open(lp).read()[-1500:] if os.path.exists(lp) else ""
            return self.send_json(st)
        super().do_GET()
    def local_only(self):
        # Block other websites (cross-origin posts, DNS rebinding) from starting agents.
        port = self.server.server_address[1]
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (origin is None or origin in {"http://" + h for h in hosts})
    def do_POST(self):
        if not self.local_only(): return self.send_json({"error": "forbidden"}, 403)
        try:
            if self.path == "/api/capabilities":
                return self.send_json({"transcribe": has_whisper(), "agent": bool(CLAUDE), "models": MODELS})
            if self.path == "/api/transcribe":
                if not has_whisper(): return self.send_json({"error": "faster-whisper is not installed. Run: pip install -r app/requirements.txt"}, 501)
                ext = os.path.splitext(self.headers.get("X-Filename", "a.wav"))[1] or ".wav"
                with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as f: f.write(self.body())
                try: return self.send_json(transcribe(f.name))
                finally: os.unlink(f.name)
            if self.path == "/api/agent":
                req = json.loads(self.body()); role = req.get("role")
                if role not in AGENT_PROMPTS: return self.send_json({"error": "unknown role"}, 400)
                if not CLAUDE: return self.send_json({"error": "`claude` CLI not found"}, 501)
                out = run_claude(AGENT_PROMPTS[role] + req.get("input", ""), MODELS["plan"])
                return self.send_json(extract_json(out))
            if self.path == "/api/handoff":
                return self.send_json(start_job(json.loads(self.body())))
            self.send_json({"error": "not found"}, 404)
        except Exception as e:
            self.send_json({"error": str(e)[:400]}, 500)

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5173
    os.makedirs(JOBS, exist_ok=True)
    print(f"Cut & Code app on http://localhost:{port}  (agent: {'yes' if CLAUDE else 'no'}, transcription: {'yes' if has_whisper() else 'no'})")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()

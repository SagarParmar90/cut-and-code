#!/usr/bin/env python3
"""One entry point for every step. Plain Python 3.10+, no packages needed to start it.

  run.py setup                        install what the skill needs into its own cache folder (first time only)
  run.py doctor                       check that everything is there
  run.py new PROJECT --source VIDEO_OR_AUDIO [--script FILE] [--shape 9:16|16:9|1:1|4:5] [--lang en|hi|gu]
  run.py transcribe PROJECT           voice -> words.json
  run.py draft PROJECT                words.json -> plan.json (segments with pauses trimmed)
  run.py board PROJECT                plan.json + sketches.js -> storyboard/ (pictures + comment board)
  run.py approve PROJECT --words "..."   record the user's own approval words; rendering is locked until then
  run.py build PROJECT                frames, person cut-outs, caption timings
  run.py look PROJECT [FRAME ...|--panel 3]   quick contact sheet, no full render
  run.py render PROJECT [--panels 3,4]   all frames, or only some panels
  run.py finish PROJECT               sound mix, encode, quality check -> final/
"""
import json, os, shutil, subprocess as sp, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("SME_HOME") or Path.home() / ".cache" / "storyboard-motion-edit")
WIN = os.name == "nt"
VPY = HOME / "venv" / ("Scripts/python.exe" if WIN else "bin/python")
MODNET = HOME / "models" / "modnet.onnx"
MODNET_URL = "https://huggingface.co/Xenova/modnet/resolve/main/onnx/model.onnx"


def have(c): return shutil.which(c) is not None


def node(*a, **k): return sp.run([shutil.which("node") or "node", *a], **k)


def checks():
    r = [("ffmpeg", have("ffmpeg") and have("ffprobe"), "install ffmpeg (Mac: brew install ffmpeg)"),
         ("node", have("node") and have("npm"), "install Node 20 or newer (Mac: brew install node)")]
    ok = VPY.exists() and sp.run([str(VPY), "-c", "import faster_whisper,cv2,onnxruntime,scipy"], capture_output=True).returncode == 0
    r.append(("python packages", ok, "run: run.py setup"))
    r.append(("three.js", (HOME / "node_modules" / "three" / "build" / "three.module.js").exists(), "run: run.py setup"))
    p = node(str(HERE / "shoot.js"), "--check", env={**os.environ, "SME_HOME": str(HOME)}, capture_output=True, text=True) if have("node") else None
    r.append(("browser for rendering", bool(p and p.returncode == 0), ((p.stderr if p else "").strip().splitlines() or ["run: run.py setup"])[-1][:300]))
    r.append(("person cut-out model", MODNET.exists(), "run: run.py setup (only needed for text behind the speaker)"))
    return r


def doctor():
    bad = 0
    for n, ok, fix in checks():
        print(("OK    " if ok else "FIX   ") + n + ("" if ok else "  ->  " + fix)); bad += not ok
    print("cache folder:", HOME)
    return bad


def setup():
    if sys.version_info < (3, 10): sys.exit("Python 3.10 or newer is needed.")
    missing = [f for n, ok, f in checks()[:2] if not ok]
    if missing: sys.exit("First: " + "; ".join(missing))
    HOME.mkdir(parents=True, exist_ok=True)
    if not VPY.exists(): sp.check_call([sys.executable, "-m", "venv", str(HOME / "venv")])
    sp.check_call([str(VPY), "-m", "pip", "install", "-q", "-r", str(HERE / "requirements.txt")])
    npm = shutil.which("npm")
    if not (HOME / "package.json").exists(): (HOME / "package.json").write_text('{"private":true}')
    if not (HOME / "node_modules" / "three").exists():
        sp.check_call([npm, "install", "--silent", "--no-audit", "--no-fund", "--prefix", str(HOME), "three@0.180.0"])
    env = {**os.environ, "SME_HOME": str(HOME)}
    if node(str(HERE / "shoot.js"), "--check", env=env, capture_output=True).returncode:
        sp.check_call([npm, "install", "--silent", "--no-audit", "--no-fund", "--prefix", str(HOME), "playwright"])
        if node(str(HERE / "shoot.js"), "--check", env=env, capture_output=True).returncode:
            sp.check_call([shutil.which("node"), str(HOME / "node_modules" / "playwright" / "cli.js"), "install", "chromium"])
    if not MODNET.exists():
        MODNET.parent.mkdir(exist_ok=True); tmp = MODNET.with_suffix(".part")
        if have("curl"): sp.check_call(["curl", "-fsSL", "--retry", "3", "-o", str(tmp), MODNET_URL])
        else:
            import urllib.request; urllib.request.urlretrieve(MODNET_URL, tmp)
        tmp.replace(MODNET)
    sys.exit(1 if doctor() else 0)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help", "help"): print(__doc__); sys.exit(0)
    if a[0] == "setup": setup()
    if a[0] == "doctor": sys.exit(1 if doctor() else 0)
    if not VPY.exists(): sys.exit("Run this first: python3 " + str(HERE / "run.py") + " setup")
    sys.exit(sp.run([str(VPY), str(HERE / "steps.py"), *a], env={**os.environ, "SME_HOME": str(HOME)}).returncode)

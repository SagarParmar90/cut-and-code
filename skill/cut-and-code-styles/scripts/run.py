"""One entry point for every coding agent and every OS. Needs only Python 3.10+.

  python3 run.py <any cc.py command>     e.g. doctor, studio, motion render reel --motion ...

The first run makes a private environment, installs the Python packages, and fetches ffmpeg or a browser only when
the computer has none. Later runs start straight away. Set CC_ENV to keep that environment somewhere else.
"""
import hashlib, os, shutil, subprocess as sp, sys, venv
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True


def home():
    if os.environ.get("CC_ENV"):
        return Path(os.environ["CC_ENV"]).expanduser().resolve()
    base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else os.environ.get("XDG_DATA_HOME", "~/.local/share")
    return Path(base or "~").expanduser() / "cut-and-code-styles"


def say(text):
    print("Cut & Code setup: " + text, file=sys.stderr, flush=True)


def python(env):
    return env / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def ensure():
    env = home()
    py = python(env)
    reqs = HERE / "requirements.txt"
    want = hashlib.sha256(reqs.read_bytes()).hexdigest()[:16]
    mark = env / "ready.txt"
    if not py.exists() or not mark.exists() or mark.read_text().strip() != want:
        say("first run, installing Python packages (1 to 3 minutes)")
        env.mkdir(parents=True, exist_ok=True)
        if not py.exists():
            venv.create(env / "venv", with_pip=True)
        sp.check_call([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(reqs)], stdout=sys.stderr)
        mark.write_text(want)
    extra = env / "ffmpeg"
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        if not extra.exists():
            say("no ffmpeg found, fetching a private copy")
            try:
                sp.check_call([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check", "static-ffmpeg"], stdout=sys.stderr)
                got = sp.check_output([str(py), "-c", "from static_ffmpeg import run; print(run.get_or_fetch_platform_executables_else_raise()[0])"], text=True, stderr=sp.DEVNULL).strip().splitlines()[-1]
            except sp.CalledProcessError:
                sys.exit("Cut & Code could not download ffmpeg. Install it once, then run the same command again.\n  Mac: brew install ffmpeg\n  Windows: winget install Gyan.FFmpeg\n  Linux: sudo apt install ffmpeg")
            shutil.copytree(Path(got).parent, extra)
        os.environ["PATH"] = str(extra) + os.pathsep + os.environ.get("PATH", "")
    probe = "import sys; sys.path.insert(0, sys.argv[1])\nfrom proof import chrome\nif chrome(): sys.exit(0)\nfrom playwright.sync_api import sync_playwright\nimport os\nwith sync_playwright() as p: sys.exit(0 if os.path.exists(p.chromium.executable_path) else 3)"
    seen = env / "browser.txt"
    if not seen.exists():
        if sp.call([str(py), "-c", probe, str(HERE)]) != 0:
            say("no Chrome found, fetching Chromium")
            sp.check_call([str(py), "-m", "playwright", "install", "chromium"], stdout=sys.stderr)
        seen.write_text("ok")
    return py


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        sys.exit("Cut & Code needs Python 3.10 or newer. This is " + sys.version.split()[0])
    try:
        interpreter = ensure()
    except (OSError, sp.CalledProcessError) as e:
        sys.exit(f"Cut & Code setup failed: {e}\nCheck the internet connection, then run the same command again.")
    try:
        sys.exit(sp.call([str(interpreter), "-X", "utf8", str(HERE / "cc.py"), *sys.argv[1:]]))
    except KeyboardInterrupt:
        sys.exit(130)

"""Resolve a built-in style once and expand its shot layouts into editable layers."""
import os
import shutil
import subprocess as sp
import tempfile
from pathlib import Path
import studio as st

ROOT = st.HOME.parent
LIB = ROOT / "references" / "styles"
DEFAULT = "cut-and-code"  # the house look. The other styles stay one flag away


def catalog():
    return st.read(LIB / "index.json")


def resolve(choice):
    key = str(choice).strip().casefold()
    slug = key.replace(" ", "-")
    for item in catalog():
        legacy = [str(x).casefold() for x in item.get("legacy_ids", [])]
        if key in (str(item["number"]), str(item["number"]).zfill(2),
                   item["id"], item["name"].casefold(), *legacy) or slug in (item["id"], *legacy) or key in item.get("tags", []):
            return st.read(LIB / (item["id"] + ".json"))
    raise ValueError("Unknown style. Run styles and choose a listed number or name.")


def menu():
    return "\n".join(f'{i["number"]}. {i["name"]} — {i["summary"]}\n    tags: {", ".join(i.get("tags", []))}' for i in catalog())


def speech_tools():
    # Whisper.cpp only uses an existing local model. Never fetch weights implicitly.
    config = Path.home() / ".content-creator-os" / "config.json"
    model = os.getenv("CUT_AND_CODE_WHISPER_MODEL")
    if not model and config.is_file():
        model = st.read(config).get("model")
    exe = os.getenv("CUT_AND_CODE_WHISPER") or shutil.which("whisper-cli")
    return exe, model if model and Path(model).is_file() else None


def transcript(src, out):
    exe, model = speech_tools()
    if not exe or not model:
        return "Use local listening or agent transcription. No local Whisper.cpp model configured."
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / "speech.wav"
        st.run(["ffmpeg", "-v", "error", "-i", str(src), "-vn", "-ar", "16000",
                "-ac", "1", "-c:a", "pcm_s16le", str(audio)])
        st.run([exe, "-m", str(model), "-f", str(audio), "-l", "auto", "-osrt",
                "-of", str(out / "speech"), "-np"])
    st.check((out / "speech.srt").is_file(), "No transcript produced")
    return "Check speech.srt against the recording before quoting."


def start(src, out, choice, listen):
    from analyze import analyze
    profile = resolve(choice)
    st.check(src.is_file(), "Choose a local raw video.")
    st.check((ROOT / "assets" / "originals") not in src.parents,
             "Choose your raw video, not a bundled example.")
    data = analyze(src, out)
    note = "No audio stream. Direct the edit from the picture."
    if data["audio"]:
        note = "Listen with the agent's local tools."
        if listen:
            try:
                note = transcript(src, out)
            except (OSError, sp.CalledProcessError, ValueError, AttributeError) as e:
                note = f"Transcription unavailable ({e}). Listen locally before writing copy."
    st.write(out / "direction.json", profile)
    dna = ROOT / "references" / "dna"
    for ext, dest in ((".md", "dna.md"), (".json", "dna.json")):
        if (dna / (profile["id"] + ext)).is_file():
            shutil.copy(dna / (profile["id"] + ext), out / dest)
    st.write(out / "edit.json", dict(title=src.stem[:100], style=profile["id"], shots=[]))
    print(st.dump(dict(style=profile["name"], audio=note, folder=str(out),
         next="Read dna.md (the editing DNA). Get word timings (SRT or words.json), run: cc.py dna plan --style ID --words WORDS --out review, refine edit.json, lint, build.")))


def expand(plan):
    """Keep ordinary recipes valid. Resolved style travels in the project and its history."""
    if "style" not in plan:
        return plan, None
    profile = resolve(plan["style"])
    result = st.copy.deepcopy(plan)
    result["style"] = profile["id"]
    for k, v in profile["sound_defaults"].items():
        result.setdefault(k, v)
    for shot in result["shots"]:
        role = shot.get("layout", "clean")
        st.check(role in profile["layouts"], f"Unknown layout {role}. Use hook, beat, card or clean.")
        layout = profile["layouts"][role]
        for k in ("shade", "bg", "zoom"):
            if k in layout:
                shot.setdefault(k, layout[k])
        fields = ("headline", "support")
        if role == "clean":
            st.check(not any(k in shot for k in fields), "Set layout to hook, beat or card for automatic type.")
            continue
        st.check(isinstance(shot.get("headline"), str) and shot["headline"].strip(),
                 "Write a spoken or visually supported headline for each styled shot.")
        overrides = shot.get("adjust", {})
        st.check(isinstance(overrides, dict) and set(overrides) <= set(fields), "Adjust headline or support.")
        layers = []
        for item in layout["layers"]:
            layer = dict(item)
            slot = layer.pop("slot", None)
            if slot:
                if not shot.get(slot):
                    continue
                text = shot[slot]
                st.check(isinstance(text, str), "Use text for headline and support.")
                layer["text"] = text
                layer.update(overrides.get(slot, {}))
                # Preserve joined scripts, combining marks and emoji as complete strings.
                if not text.isascii():
                    layer.update(arc=0, reveal=0, track=0, chop=False)
                    if layer.get("font") == "Poster":
                        layer["font"] = "Strong"
            layers.append(layer)
        shot["layers"] = layers + shot.get("layers", [])
    return result, profile


def choose(open_page=True):
    """One local selection. Never serve the raw file, studio, or project API."""
    import time
    import webbrowser
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    gallery = ROOT / "Styles.html"
    st.check(gallery.is_file(), "Use start --style NUMBER in a portable handoff.\n" + menu())
    options = {item["id"] for item in catalog()}
    paths = {f"/assets/originals/{slug}.mp4": ROOT / "assets" / "originals" / (slug + ".mp4")
             for slug in options}

    class Picker(BaseHTTPRequestHandler):
        log_message = st.API.log_message
        media = st.API.media
        send = st.API.send
        auth = st.API.auth

        def do_GET(self):
            if not self.auth():
                return self.send_error(403)
            if self.path == "/":
                return self.send(gallery.read_bytes(), "text/html; charset=utf-8")
            if self.path in paths:
                try:
                    return self.media(paths[self.path], "video/mp4")
                except (BrokenPipeError, ConnectionResetError):
                    return
            self.send_error(404)

        def do_POST(self):
            if self.headers.get("Origin") != "http://" + self.server.host or not self.auth():
                return self.send_error(403)
            if self.path not in {"/choose/" + key for key in options}:
                return self.send_error(400)
            self.send({"ok": True})
            self.server.choice = self.path.split("/")[-1]

    with ThreadingHTTPServer(("127.0.0.1", 0), Picker) as server:
        server.host = "127.0.0.1:" + str(server.server_port)
        server.choice = None
        server.timeout = .3
        url = "http://" + server.host + "/"
        print(url, flush=True)
        if open_page:
            webbrowser.open(url)
        end = time.monotonic() + 600
        while not server.choice and time.monotonic() < end:
            server.handle_request()
        st.check(server.choice, "Picker expired. Run start again with --style NUMBER.")
        return server.choice

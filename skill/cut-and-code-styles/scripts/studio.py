"""Cut & Code. Local project tools and studio. Requires Python 3.9+ and FFmpeg."""

import argparse, contextlib, copy, hashlib, json, math, os, re, secrets, shutil
import subprocess as sp, sys, tempfile, threading, time, webbrowser, wave, struct
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

HOME = Path(__file__).resolve().parent
WORK = Path(os.environ.get("CC_WORK", str(Path.cwd() / "work"))).resolve()
base = WORK / "demo"


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def write(path, obj):
    tmp = path.with_suffix("." + secrets.token_hex(6) + ".tmp")
    tmp.write_text(dump(obj) + "\n", encoding="utf8")
    os.replace(tmp, path)


def digest(p):
    return hashlib.sha256(dump(p).encode()).hexdigest()[:16]


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def num(x, a, b):
    return type(x) in (int, float) and a <= x <= b


def validate(p):
    color = lambda s: isinstance(s, str) and re.fullmatch("#[0-9a-fA-F]{6}", s)
    check(
        p["format"] == 1 and isinstance(p["title"], str) and 0 < len(p["title"]) <= 100,
        "Invalid title or format",
    )
    check(p["media"] in ("demo.wav", "source.mp4"), "Invalid media")
    check(num(p["duration"], 0.1, 7200), "Invalid duration")
    check(1 <= len(p["scenes"]) <= 500, "Expected 1 to 500 scenes")
    end = 0
    for i, s in enumerate(p["scenes"]):
        check(
            isinstance(s["name"], str)
            and isinstance(s["note"], str)
            and color(s["bg"]),
            "Invalid scene",
        )
        check(
            num(s["duration"], 0.03, 7200) and num(s["shade"], 0, 1),
            "Bad duration or shade",
        )
        end += s["duration"]
        check(len(s["layers"]) <= 100, "Too many layers")
        for l in s["layers"]:
            check(
                l["kind"]
                in [
                    "text",
                    "box",
                    "circle",
                    "wave",
                    "splice",
                    "orbit",
                    "chevron",
                    "image",
                ],
                "Unknown layer",
            )
            check(
                color(l["color"])
                and isinstance(l["text"], str)
                and len(l["text"]) <= 1000,
                "Bad text or color",
            )
            check(
                l["font"]
                in ["Sans", "Serif", "Mono", "Strong", "Poster", "Book", "Italic"]
                and l["align"] in ["left", "center", "right"],
                "Bad typography",
            )
            check(
                l["motion"]
                in ["Still", "Rise", "Pop", "Slide", "Fade", "Spin", "Wipe", "Move"]
                and l["ease"] in ["Smooth", "Linear", "Spring"],
                "Bad motion",
            )
            for k, a, b in [
                ("x", -4000, 5000),
                ("y", -4000, 6000),
                ("w", 8, 4500),
                ("h", 8, 4500),
                ("rotation", -360, 360),
                ("size", 8, 900),
                ("opacity", 0, 1),
                ("delay", 0, s["duration"] - 0.01),
                ("speed", 0.01, 120),
                ("radius", 0, 2200),
            ]:
                check(num(l[k], a, b), f"Scene {i+1}: {k} outside {a} to {b}")
            if l.get("behind"):
                check(
                    (base / "masks" / "0000.png").is_file(),
                    "Behind presenter requires a matte",
                )
            for attr, low, high in [
                ("arc", 0, 180),
                ("reveal", 0, 120),
                ("track", -40, 120),
            ]:
                if attr in l:
                    check(num(l[attr], low, high), "Invalid " + attr)
            if l["kind"] == "image":
                check(
                    re.fullmatch("[a-f0-9]{64}", l["asset"])
                    and (base / "assets" / l["asset"]).is_file(),
                    "Missing image in project assets",
                )
            if l["motion"] == "Move":
                check(
                    num(l["fromX"], -4000, 5000) and num(l["fromY"], -4000, 6000),
                    "Move needs fromX and fromY",
                )
            for k in ["hidden", "locked", "bold"]:
                check(type(l[k]) is bool, "Missing layer flags")
    check(
        abs(end - p["duration"]) < 0.001,
        "Scene durations must add up to media duration",
    )
    return p


@contextlib.contextmanager
def lock():
    with (base / ".lock").open("a+b") as f:
        if os.name == "nt":
            import msvcrt

            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX)
        yield


def save(p, revision):
    validate(p)
    with lock():
        old = read(base / "project.json")
        check(
            digest(old) == revision,
            "Newer changes on disk. Download your edits, then reload.",
        )
        check(
            old["media"] == p["media"] and old["duration"] == p["duration"],
            "Media length is fixed",
        )
        check(old.get("style") == p.get("style"), "Keep the saved style. Use a fresh build to restyle.")
        if old != p:
            folder = base / "history"
            folder.mkdir(exist_ok=True)
            write(folder / (revision + ".json"), old)
            write(base / "project.json", p)
        else:
            return digest(old)
    return digest(p)


INK = "#101113"
LIME = "#d3fa43"
MILK = "#f5f3ec"
PURPLE = "#8860ff"


def layer(kind, text, x, y, w, h, color=MILK, size=68, motion="Rise", delay=0, **opts):
    return dict(
        dict(
            kind=kind,
            text=text,
            x=x,
            y=y,
            w=w,
            h=h,
            color=color,
            size=size,
            motion=motion,
            delay=delay,
            speed=0.48,
            ease="Smooth",
            rotation=0,
            opacity=1,
            radius=24,
            font="Sans",
            bold=True,
            align="left",
            locked=False,
            hidden=False,
        ),
        **opts,
    )


def scene(name, duration, bg, layers, note="", shade=1):
    return dict(
        name=name, duration=duration, bg=bg, layers=layers, note=note, shade=shade
    )


def project(title, duration, scenes, media="source.mp4"):
    return validate(
        dict(format=1, title=title, media=media, duration=duration, scenes=scenes)
    )


def demo():
    scenes = []
    for i, (name, bg, fg, accent, heading, sub, art) in enumerate(
        [
            (
                "The raw take",
                INK,
                MILK,
                LIME,
                "RAW\nTAKE.",
                "01    /    RECORD",
                "wave",
            ),
            (
                "Find the rhythm",
                MILK,
                INK,
                PURPLE,
                "CUT THE\nGAPS.",
                "02    /    EDIT",
                "splice",
            ),
            (
                "Kinetic type",
                LIME,
                INK,
                INK,
                "MOVE\nTYPE.",
                "03    /    ANIMATE",
                "orbit",
            ),
            (
                "Sign off",
                INK,
                MILK,
                LIME,
                "CUT &\nCODE.",
                "04    /    EXPORT",
                "chevron",
            ),
        ]
    ):
        layers = [
            layer("text", sub, 74, 102, 850, 70, fg, 37, "Fade", font="Mono"),
            layer("box", "", 78, 212, 924, 9, fg, motion="Wipe"),
            layer("text", heading, 62, 316, 956, 572, fg, 283, "Rise", 0.06),
            layer(
                art,
                "",
                72,
                931,
                936,
                575,
                accent,
                motion=["Wipe", "Slide", "Spin", "Pop"][i],
                delay=0.18,
                speed=0.66,
            ),
            layer(
                "text",
                [
                    "Unedited audio",
                    "Keep the good stuff.",
                    "Give every word a beat.",
                    "@cut.and.code",
                ][i],
                76,
                1648,
                918,
                92,
                fg,
                64,
                "Slide",
                0.23,
            ),
            layer(
                "text",
                "CUT & CODE    /    MOTION LAB",
                78,
                1786,
                880,
                52,
                fg,
                32,
                "Fade",
                0.27,
                font="Mono",
            ),
        ]
        scenes.append(scene(name, 2.5, bg, layers))
    return project("The rhythm of a reel", 10, scenes, "demo.wav")


def score(path):
    import random

    rng = random.Random(11)
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        for beat in range(32):
            buf = bytearray()
            for j in range(7500):
                t = j / 24000
                hz = [110, 164.81, 220, 146.83, 130.81, 196, 246.94, 164.81][beat % 8]
                a = 0.14 * math.sin(math.tau * hz * t) * math.exp(-10 * t)
                a += 0.09 * math.sin(math.tau * hz * 4 * t) * math.exp(-18 * t)
                if beat % 2 == 0:
                    a += (
                        0.38
                        * math.sin(math.tau * (51 * t - 1.7 * math.exp(-40 * t)))
                        * math.exp(-15 * t)
                    )
                a += (
                    rng.uniform(-1, 1)
                    * (0.23 if beat % 4 == 2 else 0.06)
                    * math.exp(-55 * t)
                )
                buf.extend(
                    struct.pack("<h", int(a * 32767 * min(1, j / 50, (7500 - j) / 150)))
                )
            f.writeframes(buf)


def probe(src):
    return json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-print_format",
                "json",
                "-show_streams",
                "-show_format",
                str(src),
            ]
        )
    )


def run(cmd):
    sp.run(cmd, check=True)


def preprocess(src, dest, trim):
    data = probe(src)
    audio = any(s["codec_type"] == "audio" for s in data["streams"])
    d = float(data["format"]["duration"])
    check(0.1 <= d <= 7200, "Use a video up to two hours")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(src)]
    if not audio:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", str(d)]
    keep = [(0, d)]
    if trim and audio:
        log = sp.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-i",
                str(src),
                "-af",
                "silencedetect=n=-38dB:d=0.55",
                "-vn",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stderr
        gaps = re.findall(r"silence_start: ([\d.]+).*?silence_end: ([\d.]+)", log, re.S)
        a = 0
        cuts = []
        for start, end in gaps:
            if float(start) - a > 0.08:
                cuts.append((a, float(start) + 0.12))
            a = float(end) - 0.12
        if d - a > 0.16:
            cuts.append((a, d))
        if cuts:
            keep = cuts
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=24"
    if keep != [(0, d)]:
        parts = []
        pins = ""
        for i, (a, b) in enumerate(keep):
            parts += [
                f"[0:v:0]trim=start={a}:end={b},setpts=PTS-STARTPTS[v{i}]",
                f"[0:a:0]atrim=start={a}:end={b},asetpts=PTS-STARTPTS[a{i}]",
            ]
            pins += f"[v{i}][a{i}]"
        parts += [pins + f"concat=n={len(keep)}:v=1:a=1[v][outa]", f"[v]{vf}[outv]"]
        cmd += ["-filter_complex", ";".join(parts), "-map", "[outv]", "-map", "[outa]"]
    else:
        cmd += ["-vf", vf, "-map", "0:v:0", "-map", "0:a:0" if audio else "1:a:0"]
    run(
        cmd
        + [
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(dest),
        ]
    )
    write(dest.parent / "source-cuts.json", keep)
    return (
        int(
            next(s for s in probe(dest)["streams"] if s["codec_type"] == "video")[
                "nb_frames"
            ]
        )
        / 24
    )


def draft(d, title, script=None):
    cues = []
    if script:
        raw = script.read_text(encoding="utf-8-sig").strip()
        if "-->" in raw:
            check(script.suffix.lower() == ".srt", "Supply an SRT subtitle file")
            for block in re.split(r"\n\s*\n", raw):
                m = re.search(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->.*\n([\s\S]+)", block)
                if m:
                    h, minute, s, ms, words = m.groups()
                    cues.append(
                        (
                            3600 * int(h)
                            + 60 * int(minute)
                            + int(s)
                            + float("0." + ms),
                            " ".join(words.split()),
                        )
                    )
        else:
            lines = [x.strip() for x in raw.splitlines() if x.strip()]
            weights = [max(1, len(x.split())) for x in lines]
            cues = [
                (d * sum(weights[:i]) / sum(weights), x) for i, x in enumerate(lines)
            ]
        check(cues, "No readable lines in script")
    else:
        n = min(500, max(1, math.ceil(d / 4)))
        cues = [(i * d / n, "") for i in range(n)]
    cues[0] = (0, cues[0][1])
    scenes = []
    for i, (start, t) in enumerate(cues):
        length = (cues[i + 1][0] if i < len(cues) - 1 else d) - start
        check(length >= 0.03, "Check cue timings against the processed footage")
        layers = []
        if t:
            layers = [
                layer("box", "", 72, 1270, 936, 300, INK, opacity=0.78, motion="Fade"),
                layer(
                    "text",
                    t,
                    108,
                    1280,
                    864,
                    278,
                    LIME if i == 0 else MILK,
                    90,
                    align="center",
                    speed=0.24,
                ),
            ]
        scenes.append(scene(t[:26] or f"Shot {i+1}", length, INK, layers, t, 0))
    return project(title, d, scenes)


def new(args):
    check(not base.exists(), "Choose a new project name. Existing project kept.")
    base.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base.parent) as folder:
        temp = Path(folder)
        if args.video:
            check(
                not (
                    args.trim and args.script and args.script.suffix.lower() == ".srt"
                ),
                "SRT must match source. Omit --trim or transcribe after trimming.",
            )
            d = preprocess(args.video.resolve(), temp / "source.mp4", args.trim)
            script = args.script
            if args.transcribe:
                run(
                    [
                        "whisper",
                        str(temp / "source.mp4"),
                        "--model",
                        args.transcribe,
                        "--output_format",
                        "srt",
                        "--output_dir",
                        str(temp),
                    ]
                    + (["--language", args.language] if args.language else [])
                )
                script = temp / "source.srt"
            p = draft(d, args.video.stem[:100], script)
        else:
            p = demo()
            score(temp / "demo.wav")
        write(temp / "project.json", p)
        temp.rename(base)
    print("Ready:", base)


def html():
    return (
        (HOME / "web/index.html")
        .read_text(encoding="utf8")
        .replace("/*STYLE*/", (HOME / "web/theme.css").read_text())
        .replace("/*APP*/", (HOME / "web/app.js").read_text())
        .replace("/*DEMO*/", dump(demo()))
    )


class Render:
    def __init__(self, p, width, preview=False):
        self.token = secrets.token_hex(12)
        self.n = round(p["duration"] * 24)
        self.index = 0
        self.width = width
        key = time.strftime("%Y%m%d-%H%M%S") + "-" + digest(p) + "-" + self.token[:4]
        self.folder = base / ("previews" if preview else "exports") / key
        self.folder.mkdir(parents=True)
        write(self.folder / ("draft.json" if preview else "approved.json"), p)
        self.output = self.folder / "reel.mp4"
        self.log = (self.folder / "render.log").open("w")
        cmd = [
            "ffmpeg",
            "-loglevel",
            "error",
            "-f",
            "image2pipe",
            "-framerate",
            "24",
            "-vcodec",
            "png",
            "-i",
            "pipe:0",
            "-i",
            str(base / p["media"]),
        ]
        if p["media"] == "source.mp4":
            cmd += [
                "-filter_complex",
                f"[1:v]scale={width}:-2,setsar=1[bg];[bg][0:v]overlay=0:0:shortest=1:format=yuv420,format=yuv420p[v]",
                "-map",
                "[v]",
            ]
        else:
            cmd += ["-map", "0:v:0"]
        self.proc = sp.Popen(
            cmd
            + [
                "-map",
                "1:a:0",
                "-af",
                "apad",
                "-t",
                str(self.n / 24),
                "-c:v",
                "libx264",
                "-threads",
                "4",
                "-preset",
                "veryfast",
                "-crf",
                "16",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                str(self.folder / "partial.mp4"),
            ],
            stdin=sp.PIPE,
            stderr=self.log,
        )

    def push(self, idx, data):
        check(idx == self.index and idx < self.n, "Unexpected frame")
        check(
            data[:8] == b"\x89PNG\r\n\x1a\n"
            and struct.unpack(">II", data[16:24]) == (self.width, self.width * 16 // 9),
            "Bad frame",
        )
        self.proc.stdin.write(data)
        self.index += 1

    def finish(self):
        check(self.index == self.n, "Missing frames")
        self.proc.stdin.close()
        check(self.proc.wait(timeout=120) == 0, "FFmpeg failed. See render.log")
        self.log.close()
        tmp = self.folder / "partial.mp4"
        count = int(
            next(s for s in probe(tmp)["streams"] if s["codec_type"] == "video")[
                "nb_frames"
            ]
        )
        check(count == self.n, f"Expected {self.n} frames, got {count}")
        tmp.rename(self.output)

    def cancel(self):
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()
        self.log.close()
        (self.folder / "partial.mp4").unlink(missing_ok=True)


job = None
mutex = threading.Lock()


class API(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, data, typ="application/json", status=200, extra=None):
        if not isinstance(data, bytes):
            data = dump(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def auth(self):
        return (
            self.headers.get("Host") == self.server.host
            and self.headers.get("Origin", "http://" + self.server.host)
            == "http://" + self.server.host
        )

    def media(self, path, typ):
        size = path.stat().st_size
        match = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        a, b = (
            (int(match[1]), min(int(match[2] or size - 1), size - 1))
            if match
            else (0, size - 1)
        )
        if a > b:
            return self.send_error(416)
        self.send_response(206 if match else 200)
        self.send_header("Content-Type", typ)
        self.send_header("Accept-Ranges", "bytes")
        if match:
            self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.send_header("Content-Length", str(b - a + 1))
        self.end_headers()
        with path.open("rb") as f:
            f.seek(a)
            while a <= b:
                chunk = f.read(min(b - a + 1, 256 * 1024))
                if not chunk:
                    break
                self.wfile.write(chunk)
                a += len(chunk)

    def do_GET(self):
        if not self.auth():
            return self.send_error(403)
        route = urlsplit(self.path).path
        try:
            if route == "/":
                return self.send(html().encode(), "text/html; charset=utf-8")
            if route == "/revision":
                return self.send({"revision": digest(read(base / "project.json"))})
            if route == "/project":
                p = validate(read(base / "project.json"))
                return self.send(
                    dict(
                        project=p,
                        revision=digest(p),
                        hasMasks=(base / "masks" / "0000.png").is_file(),
                    )
                )
            if re.fullmatch(r"/assets/[a-f0-9]{64}", route):
                asset = base / route[1:]
                with asset.open("rb") as f:
                    typ = "image/png" if f.read(4) == b"\x89PNG" else "image/jpeg"
                return self.media(asset, typ)
            if re.fullmatch(r"/masks/[0-9]{4,6}\.png", route):
                return self.send((base / route[1:]).read_bytes(), "image/png")
            if route == "/media":
                name = read(base / "project.json")["media"]
                check(name in ("source.mp4", "demo.wav"), "Unknown media")
                return self.media(
                    base / name, "audio/wav" if name.endswith("wav") else "video/mp4"
                )
            if re.fullmatch(r"/exports/[a-z0-9-]+/reel.mp4", route):
                return self.media(base / route[1:], "video/mp4")
            self.send_error(404)
        except (ConnectionResetError, BrokenPipeError):
            pass
        except Exception as e:
            self.send(dict(error=str(e)), status=400)

    def do_POST(self):
        if not self.auth() or self.headers.get("X-Cut") != "studio":
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            check(0 < size <= 16000000, "Unexpected payload size")
            data = self.rfile.read(size)
            with mutex:
                result = self.handle_post(data)
            self.send(result)
        except Exception as e:
            self.send(dict(error=str(e)), status=400)

    def handle_post(self, data):
        global job
        if self.path.startswith("/frame/"):
            _, _, key, index = self.path.split("/")
            check(job and key == job.token, "Export expired")
            job.push(int(index), data)
            return {}
        if self.path == "/asset":
            check(
                data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")),
                "Use a PNG or JPG",
            )
            key = hashlib.sha256(data).hexdigest()
            (base / "assets").mkdir(exist_ok=True)
            path = base / "assets" / key
            if not path.exists():
                path.write_bytes(data)
            return {"key": key}
        body = json.loads(data)
        if self.path == "/save":
            return {"revision": save(body["project"], body["revision"])}
        if self.path == "/approve":
            check(body["width"] in (540, 1080), "Invalid size")
            p = validate(read(base / "project.json"))
            check(
                body["revision"] == digest(p) and body["project"] == p,
                "Review the latest saved version first",
            )
            if job:
                job.cancel()
            job = Render(p, body["width"])
            return {"id": job.token, "count": job.n}
        check(job and body.get("id") == job.token, "No matching export")
        if self.path == "/finish":
            job.finish()
            url = "/" + job.output.relative_to(base).as_posix()
            job = None
            return {"url": url}
        if self.path == "/cancel":
            job.cancel()
            job = None
            return {}
        raise ValueError("Unknown route")


def brief(p):
    rows = []
    t = 0
    for i, s in enumerate(p["scenes"]):
        rows.append(
            dict(
                scene=i + 1,
                at=round(t, 3),
                duration=round(s["duration"], 3),
                name=s["name"],
                note=s["note"],
                layers=[
                    f"{j+1}. {l['kind']} {l['text']}" for j, l in enumerate(s["layers"])
                ],
            )
        )
        t += s["duration"]
    return dict(revision=digest(p), style=p.get("style"), title=p["title"], scenes=rows)


EXTRAS = {
    "fromX",
    "fromY",
    "asset",
    "behind",
    "arc",
    "track",
    "reveal",
    "chop",
    "flat",
    "paper",
}


def direct(p, plan):
    """Keep unaffected layers intact. All indices are 1-based."""
    check(
        plan["revision"] == digest(p),
        "Stale plan. Read the latest brief before editing.",
    )
    q = copy.deepcopy(p)
    for entry in plan["edits"]:
        i = entry["scene"] - 1
        check(0 <= i < len(q["scenes"]), "Bad scene number")
        s = q["scenes"][i]
        if "add" in entry:
            data = entry["add"]
            new_layer = layer("text", "", 90, 740, 900, 390, LIME, 115, align="center")
            check(
                set(data) <= set(new_layer) | EXTRAS,
                "Unknown layer field",
            )
            new_layer.update(data)
            s["layers"].append(new_layer)
        elif "layer" in entry:
            j = entry["layer"] - 1
            check(0 <= j < len(s["layers"]), "Bad layer number")
            obj = s["layers"][j]
            check(
                not obj["locked"], "Unlock the layer in the studio before changing it"
            )
            check(
                set(entry["set"]) <= set(obj) | EXTRAS,
                "Unknown layer field",
            )
            obj.update(entry["set"])
        else:
            check(
                set(entry["set"]) <= {"name", "note", "bg", "shade"},
                "Only name, note, bg and shade can change here",
            )
            s.update(entry["set"])
    return save(q, plan["revision"])


def main():
    global base
    cli = argparse.ArgumentParser()
    cli.add_argument(
        "action",
        choices=[
            "new",
            "serve",
            "inspect",
            "apply",
            "standalone",
            "doctor",
            "direct",
            "brief",
        ],
        nargs="?",
        default="serve",
    )
    cli.add_argument("project", nargs="?", default="demo")
    cli.add_argument("--video", type=Path)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--script", type=Path)
    group.add_argument("--transcribe", metavar="MODEL")
    cli.add_argument("--language")
    cli.add_argument("--trim", action="store_true")
    cli.add_argument("--file", type=Path)
    cli.add_argument("--revision")
    cli.add_argument("--port", type=int, default=0)
    cli.add_argument("--no-open", action="store_true")
    args = cli.parse_args()
    check(
        re.fullmatch("[a-zA-Z0-9_-]+", args.project),
        "Project names use letters, numbers, _ or -",
    )
    base = WORK / args.project
    if args.action == "standalone":
        (args.file or HOME / "Canvas.html").write_text(html(), encoding="utf8")
        return
    if args.action == "doctor":
        for name in ["ffmpeg", "ffprobe", "whisper"]:
            print(
                name,
                shutil.which(name) or ("optional" if name == "whisper" else "MISSING"),
            )
        return
    if args.action == "new":
        return new(args)
    if not base.exists() and args.project == "demo" and args.action == "serve":
        new(args)
    p = validate(read(base / "project.json"))
    if args.action == "brief":
        print(dump(brief(p)))
        return
    if args.action == "direct":
        check(args.file, "Supply --file with a director plan")
        print("Saved revision", direct(p, read(args.file)))
        return
    if args.action == "inspect":
        print(dump({"revision": digest(p), "project": p}))
        return
    if args.action == "apply":
        check(args.file and args.revision, "Supply --file and --revision")
        print("Saved revision", save(read(args.file), args.revision))
        return
    server = ThreadingHTTPServer(("127.0.0.1", args.port), API)
    server.host = "127.0.0.1:" + str(server.server_port)
    url = "http://" + server.host + "/"
    print("Studio:", url, flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if job:
            job.cancel()
        server.server_close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, FileNotFoundError, KeyError, sp.CalledProcessError) as e:
        sys.exit("Studio: " + str(e))

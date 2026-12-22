"""Compile an agent's 24 fps edit decisions into a portable studio project."""

import math, tempfile, shutil, subprocess as sp, hashlib
from pathlib import Path
import studio as st
from studio import check


def build(name, src, file):
    import numpy as np
    from mixer import compose
    from composite import composite

    final = st.WORK / name
    check(not final.exists(), "Choose a new project name. Existing project kept.")
    st.WORK.mkdir(parents=True, exist_ok=True)
    file = file.resolve()
    root = file.parent
    from styles import expand
    original = st.read(file)
    cfg, profile = expand(original)
    shots = cfg["shots"]
    check(0 < len(shots) <= 500, "Use 1 to 500 shots")
    depth = bool(cfg.get("matte")) or "key" in cfg or any("key" in s for s in shots)
    aend = 0
    decisions = []
    tail = cfg.get("tail", 0)
    check(type(tail) == int and 0 <= tail <= 120, "Tail is 0 to 120 frames")
    n = tail
    with tempfile.TemporaryDirectory(dir=st.WORK) as temp:
        folder = st.base = Path(temp)
        for s in shots:
            a, b = s["frames"]
            check(
                type(a) == type(b) == int and aend <= a < b,
                "Use ascending non-overlapping [in,out) frame pairs",
            )
            check(b <= 24 * 7200, "Use a source within two hours")
            aend = b
            n += b - a
            check(
                all(st.num(z, 1, 4) for z in s.get("zoom", [1, 1])),
                "Zoom must be 1 to 4",
            )
            if depth and not cfg.get("matte"):
                check(
                    st.num(s.get("key", cfg.get("key")), 1, 254),
                    "Supply a gray key per shot or globally",
                )
            check(
                depth or not s.get("plate"),
                "Background replacement requires a matte or key",
            )
            from motion import camera as _cam
            check(_cam.validate(s), "Bad camera move: type push-in|punch-in|pull-out|drift|hold|settle, amount 0-1.5, known ease. A layout card must fit inside 1080x1920")
            check(not (s.get("layout") and depth), "layout does not work with a matte or key. Put type behind the speaker in the motion pass instead")
            layers = []
            for obj in s.get("layers", []):
                l = st.layer(
                    "text",
                    "",
                    90,
                    130,
                    900,
                    110,
                    "#fffdf9",
                    78,
                    font="Strong",
                    align="center",
                    speed=0.21,
                    behind=False,
                )
                l.update(obj)
                check(
                    depth or not l["behind"], "Behind presenter requires a matte or key"
                )
                if "image" in l:
                    data = (root / l.pop("image")).read_bytes()
                    check(
                        data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff"))
                        and len(data) <= 16000000,
                        "Use PNG or JPEG under 16MB",
                    )
                    l.update(kind="image", asset=hashlib.sha256(data).hexdigest())
                    (folder / "assets").mkdir(exist_ok=True)
                    (folder / "assets" / l["asset"]).write_bytes(data)
                layers.append(l)
            decisions.append(
                (
                    a,
                    b,
                    st.scene(
                        s.get("name", "Shot " + str(len(decisions) + 1)),
                        (b - a) / 24,
                        s.get("bg", "#101113"),
                        layers,
                        s.get("note", ""),
                        s.get("shade", 0),
                    ),
                )
            )
        decisions[-1][2]["duration"] += tail / 24
        check(3 <= n <= 24 * 180, "Use an edit between 3 frames and 180 seconds")
        # Check the scene schema before decoding media.
        preview = st.copy.deepcopy([item[2] for item in decisions])
        for sc in preview:
            for l in sc["layers"]:
                l["behind"] = False
        title = cfg.get("title", name)
        st.project(title, n / 24, preview)
        clip = st.probe(src)["format"].get("duration")
        check(
            clip is None or aend <= float(clip) * 24 + 12,
            f"The last shot ends at {aend / 24:.2f}s but the video is {float(clip or 0):.2f}s long. Shorten it.",
        )
        check(composite(src, cfg, root, folder, depth) == n, "Frame count mismatch")
        audio = folder / "audio"
        audio.mkdir()
        data = st.probe(src)
        x = np.zeros(aend * 2000)
        if any(t["codec_type"] == "audio" for t in data["streams"]):
            raw = sp.check_output(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-i",
                    str(src),
                    "-map",
                    "0:a:0",
                    "-t",
                    str(aend / 24),
                    "-ac",
                    "1",
                    "-ar",
                    "48000",
                    "-f",
                    "f32le",
                    "pipe:1",
                ]
            )
            samples = np.frombuffer(raw, dtype="<f4")[: len(x)]
            x[: len(samples)] = samples
        tempo = profile["measurements"].get("tempo_bpm") if profile else None
        compose(
            x, decisions, n, audio, cfg.get("music", False), cfg.get("effects", False),
            bpm=tempo or 120,
        )
        st.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(folder / "base.mp4"),
                "-i",
                str(audio / "mix.wav"),
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                str(folder / "source.mp4"),
            ]
        )
        (folder / "base.mp4").unlink()
        project = st.project(title, n / 24, [d[2] for d in decisions])
        if profile:
            project["style"] = profile["id"]
            st.write(folder / "style.json", profile)
        st.write(folder / "project.json", project)
        st.write(folder / "recipe.json", original)
        st.write(
            folder / "source-cuts.json", [[a / 24, b / 24] for a, b, _ in decisions]
        )
        folder.rename(final)
        print("Ready", final, "revision", st.digest(project))

"""Cut & Code. Launch from the user's project folder, never from inside the installation."""

import argparse, importlib.util, sys, os, shutil, subprocess as sp
from pathlib import Path

if os.name == "nt" and not sys.flags.utf8_mode:  # Windows defaults to a legacy code page, which breaks captions
    sys.exit(sp.call([sys.executable, "-X", "utf8", *sys.argv]))

sys.dont_write_bytecode = True
import studio as st


def launchers(dest, command):
    """Double-click openers for Mac, Windows and Linux. run.py installs what is missing on first use."""
    unix = '#!/bin/bash\nset -e\ncd "$(dirname "$0")"\nexport PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"\nexport CC_WORK="$PWD/work"\nexec python3 scripts/run.py ' + command + "\n"
    for name in ("Open-Studio.command", "open-studio.sh"):
        (dest / name).write_text(unix, newline="\n")
        (dest / name).chmod(0o755)
    (dest / "Open-Studio.bat").write_text(
        '@echo off\r\ncd /d "%~dp0"\r\nset "CC_WORK=%~dp0work"\r\nwhere py >nul 2>nul && (py -3 scripts\\run.py ' + command + ") || (python scripts\\run.py " + command + ")\r\npause\r\n", newline="")


def prepared(video, words, name, language=None, roman=True):
    """Step 1, always: words and times from the voice, pauses out. Everything after this edits prep/clean.mp4.
    A subtitle file is optional. Without one the words are written by the speech model from the sound."""
    from motion import cli, prep
    folder = st.WORK / f"{name}-prep"
    if not (folder / "sync.json").is_file():
        r = prep.prepare(video.resolve(), cli.load_words(words) if words else None, folder, language=language, roman=roman)
        off = r["supplied_times"]
        if off: print(f"Pauses removed: {r['raw_seconds']}s is now {r['clean_seconds']}s. The supplied word times were {off['median']}s off (worst {off['worst']}s) and were replaced by the voice's own.", file=sys.stderr)
        else: print(f"No subtitle file given, so the words were written from the voice. Pauses removed: {r['raw_seconds']}s is now {r['clean_seconds']}s. Check the spelling of names in {folder / 'words.json'}.", file=sys.stderr)
    return folder


def house_draft(name, folder):
    """No plan: storyboard first, then let the house look direct a first draft of it."""
    import json
    run = lambda *a: sp.run([sys.executable, str(Path(__file__).resolve()), "motion", *map(str, a)], check=True, capture_output=True, text=True)
    try:
        run("storyboard", "--words", folder / "words.json", "--joins", folder / "joins.json", "--out", folder)
        run("plan", "--words", folder / "words.json", "--edit", folder / "edit.json", "--storyboard", folder / "storyboard.json", "--out", folder / "motion.json", "--camera")
    except sp.CalledProcessError as e:
        raise ValueError("Could not draft from these words: " + (e.stderr or "").strip()[-300:])
    return [json.loads((folder / f).read_text(encoding="utf-8")) for f in ("edit.json", "motion.json")]


def studio(video, words, plan, name, open_browser, language=None, roman=True):
    """Raw video (plus an optional plan from any chat assistant) to an open Studio, in one step."""
    import json
    from recipe import build
    from motion import cli, editor
    if video is None:
        video = Path(input("Drag your video here and press Enter: ").strip().strip("'\"").replace("\\ ", " "))
    st.check(video.is_file(), f"Video not found: {video}")
    name = name or st.re.sub(r"[^a-zA-Z0-9_-]+", "-", video.stem).strip("-")[:40] or "reel"
    st.base = st.WORK / name
    if not st.base.exists():
        data = json.loads(plan.read_text(encoding="utf-8-sig")) if plan else {}
        st.check(isinstance(data, dict), "The plan must be one JSON object with edit and motion")
        n = int(float(st.probe(video)["format"]["duration"]) * 24)
        if not data:
            folder = prepared(video, words, name, language, roman); video = folder / "clean.mp4"
            edit, motion = house_draft(name, folder)
        else:
            edit = data.get("edit") or {"title": name, "effects": False, "shots": [{"frames": [0, min(n, 24 * 180)], "name": "Take", "move": {"type": "drift", "amount": 0.04}}]}
            motion = data.get("motion") or {"elements": []}
            timed = cli.load_words(prepared(video, words, name, language, roman) / "words-raw.json") if words or not data.get("words") else data.get("words")  # a plan cuts the raw video, so it needs raw times, heard not typed
            if timed:
                look = json.loads((cli.REF / "profiles.json").read_text(encoding="utf-8"))["cut-and-code"]["captions"]
                motion["captions"] = {**look, "hero": [], **(motion.get("captions") or {}), "words": cli.to_output_times(timed, edit)}
        motion.setdefault("theme", {"accent": "#D4F542", "ink": "#F0EDE6", "card": "#0D0D0D"})
        for key, val in dict(fps=24, sfx=True, finish={}, elements=[]).items():
            motion.setdefault(key, val)
        st.WORK.mkdir(parents=True, exist_ok=True)
        recipe = st.WORK / f".{name}-edit.json"
        recipe.write_text(json.dumps(edit), encoding="utf-8")
        try:
            build(name, video.resolve(), recipe)
        finally:
            recipe.unlink()
        st.base = st.WORK / name  # build works in a temporary folder and leaves st.base there
        from motion import render
        if any(render.behind(motion)):
            cli.main(["matte", str(st.base / "source.mp4"), str(st.base / "matte.mp4")], leave=False)
            motion["matte"] = "matte.mp4"
        (st.base / "motion.json").write_text(json.dumps(motion, indent=1, ensure_ascii=False), encoding="utf-8")
        (st.base / ".first-draft").touch()  # the Studio shows this draft being built, once
    else:
        print(f"Opening the existing project {name}. Use --name for a new one.", file=sys.stderr)
    editor.serve(st.base, st.base / "motion.json", 0, open_browser)


def portable(dest, project):
    # Package an editor workspace for other coding assistants in a fresh folder.
    dest = dest.resolve()
    st.check(not dest.exists(), "Choose an unused handoff directory")
    src = st.HOME.parent
    if project:
        p = st.validate(st.read(st.base / "project.json"))
        st.check(
            not dest.is_relative_to(st.base), "Choose a destination outside the project"
        )
    st.check(
        not dest.is_relative_to(src / "scripts"), "Choose a destination outside scripts"
    )
    dest.mkdir(parents=True)
    for d in ["scripts", "references", "assets/models", "assets/boards", "assets/dna-evidence", "assets/sfx"]:
        if not (src / d).is_dir():
            continue
        shutil.copytree(
            src / d, dest / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
        )
    for filename in ["AGENTS.md", "CLAUDE.md", "GEMINI.md"]:
        shutil.copyfile(
            src / ("SKILL.md" if (src / "SKILL.md").exists() else "AGENTS.md"),
            dest / filename,
        )
    if project:
        target = dest / "work" / project
        target.mkdir(parents=True)
        for fname in [
            "project.json",
            p["media"],
            "style.json",
            "source-cuts.json",
            "recipe.json",
            "audio",
            "masks",
            "assets",
            "motion.json",
            "matte.mp4",
            "words.json",
        ]:
            f = st.base / fname
            if f.is_dir():
                shutil.copytree(f, target / fname)
            elif f.is_file():
                shutil.copy2(f, target / fname)
        has_motion = (st.base / "motion.json").is_file()
        launchers(dest, f'motion editor {project} --motion work/{project}/motion.json' if has_motion else f"serve {project}")
    print(dest)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "motion":
        from motion import cli
        return cli.main(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "dna":
        import dnaplan
        sys.argv = ["dnaplan"] + sys.argv[2:]
        return dnaplan.main()
    commands = {"studio", "styles", "start", "analyze", "build", "preview", "render", "handoff", "doctor", "verify"}
    if len(sys.argv) > 1 and sys.argv[1] in [
        "serve",
        "new",
        "brief",
        "inspect",
        "apply",
        "direct",
    ]:
        return st.main()
    p = argparse.ArgumentParser(
        description="Cut & Code. Also supports new, serve, brief, inspect, direct and apply. Run any action with --help."
    )
    sub = p.add_subparsers(dest="action", required=True)
    for key in sorted(commands):
        parser = sub.add_parser(key)
        if key == "styles":
            parser.add_argument("choice", nargs="?")
        if key == "start":
            parser.add_argument("--style", help="Number, name or ID from styles. Default: the Cut & Code house look")
            parser.add_argument("--pick", action="store_true", help="Choose from the style gallery in a browser")
            parser.add_argument("--no-open", action="store_true", help="Print picker URL without launching a browser")
            parser.add_argument("--skip-transcript", action="store_true")
        if key in ["analyze", "build", "start"]:
            parser.add_argument("--video", type=Path, required=True)
        if key == "studio":
            parser.add_argument("--video", type=Path, help="Raw video. Asks when left out")
            parser.add_argument("--words", type=Path, help="optional: words.json or .srt for the spelling. Left out, the words are written from the voice")
            parser.add_argument("--language", help="en, hi, gu ... Default: detected from the voice")
            parser.add_argument("--native-script", action="store_true", help="keep Hindi in Devanagari instead of Latin letters")
            parser.add_argument("--plan", type=Path, help="JSON plan written by a chat assistant (see references/web-chat.md)")
            parser.add_argument("--name")
            parser.add_argument("--no-open", action="store_true")
        if key in ["build", "preview", "render", "verify"]:
            parser.add_argument("project")
        if key in ["analyze", "handoff", "start"]:
            parser.add_argument("--out", type=Path, required=True)
        if key == "handoff":
            parser.add_argument("--project")
        if key == "build":
            parser.add_argument("--recipe", type=Path, required=True)
        if key == "render":
            parser.add_argument("--approved-revision", required=True)
        if key in ["preview", "render"]:
            parser.add_argument(
                "--width",
                type=int,
                choices=[540, 1080],
                default=540 if key == "preview" else 1080,
            )
    a = p.parse_args()
    if getattr(a, "project", None):
        st.check(
            st.re.fullmatch("[a-zA-Z0-9_-]+", a.project), "Use a simple project name"
        )
        st.base = st.WORK / a.project
    if a.action == "studio":
        studio(a.video, a.words, a.plan, a.name, not a.no_open, a.language, not a.native_script)
    elif a.action == "styles":
        import styles
        print(st.dump(styles.resolve(a.choice)) if a.choice else styles.menu())
    elif a.action == "start":
        import styles
        st.check(a.video.is_file(), "Choose a local raw video.")
        st.check(not a.out.exists(), "Choose a fresh analysis folder")
        choice = a.style or (styles.choose(not a.no_open) if a.pick else styles.DEFAULT)
        styles.start(a.video.resolve(), a.out.resolve(), choice, not a.skip_transcript)
    elif a.action == "doctor":
        from proof import chrome
        import styles
        try:
            exe, model = styles.speech_tools()
            speech = bool(exe and model)
        except (OSError, ValueError, TypeError, AttributeError):
            speech = False

        print(
            st.dump(
                dict(
                    python=sys.version.split()[0],
                    work=str(st.WORK),
                    built_in_styles=len(styles.catalog()),
                    whisper_cpp_configured=speech,
                    browser=chrome() or "Check Playwright Chromium",
                    tools={
                        k: shutil.which(k) for k in ["ffmpeg", "ffprobe", "whisper"]
                    },
                    modules={
                        k: bool(importlib.util.find_spec(k))
                        for k in ["numpy", "scipy", "cv2", "playwright", "faster_whisper"]
                    },
                )
            )
        )
    elif a.action == "analyze":
        from analyze import analyze

        print(st.dump(analyze(a.video.resolve(), a.out)))
    elif a.action == "build":
        from recipe import build

        build(a.project, a.video.resolve(), a.recipe)
    elif a.action == "handoff":
        portable(a.out, a.project)
    elif a.action == "verify":
        p = st.validate(st.read(st.base / "project.json"))
        n = round(p["duration"] * 24)
        if p["media"] == "source.mp4":
            data = st.probe(st.base / "source.mp4")
            video = next(t for t in data["streams"] if t["codec_type"] == "video")
            st.check(
                int(video["nb_frames"]) == n and video["avg_frame_rate"] == "24/1",
                "Use a matching 24 fps project",
            )
            st.check(
                any(t["codec_type"] == "audio" for t in data["streams"]),
                "Audio missing",
            )
        if (st.base / "masks").exists():
            for i in range(n):
                st.check(
                    (st.base / "masks" / f"{i:04d}.png").is_file(), f"Missing mask {i}"
                )
        print(
            st.dump(
                dict(
                    style=p.get("style"),
                    revision=st.digest(p),
                    frames=n,
                    scenes=len(p["scenes"]),
                    layers=sum(len(s["layers"]) for s in p["scenes"]),
                )
            )
        )
    else:
        from proof import render

        render(a.width, getattr(a, "approved_revision", None))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, ImportError, sp.CalledProcessError) as e:
        sys.exit("Cut & Code: " + str(e))

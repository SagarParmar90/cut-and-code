# Operations

## Runtime

Use a local shell, Python 3.10 or newer (tested on 3.10 to 3.13), FFmpeg with libx264, and ffprobe. For browser review use recent Chrome. The basic editor, manual render and JSON commands require only Python's standard library plus FFmpeg. Build and analyze use the dependencies in scripts/requirements.txt. Automated previews and exports use Playwright. From the project directory, with CC set to the absolute path to scripts/cc.py, use a virtual environment if needed.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r "$(dirname "$CC")/requirements.txt"
python3 "$CC" doctor
```

If a local Chrome or Chromium executable is unavailable, install Playwright's Chromium using `python3 -m playwright install chromium`. Set CC_CHROME to a working absolute executable path to override browser discovery. For minimal Linux hosts that cannot run system Chromium, use the host's working headless Chrome executable. A browser without H.264 playback can still composite overlays for the automated renderer via FFmpeg. Use Chrome for interactive footage playback. Do not upload media to resolve local setup problems.

## Built-in styles

The normal workflow is start, directed recipe, build, verify and preview. The local Whisper.cpp executable and an existing model are optional. Set CUT_AND_CODE_WHISPER and CUT_AND_CODE_WHISPER_MODEL to override detection. The default uses whisper-cli on PATH and the model configured in ~/.content-creator-os/config.json if present. Pass --skip-transcript when doing your own local listening. The older new command below is a separate rough-draft route.

If this build includes reference clips (assets/originals), they are private and for offline viewing: never redistribute them without permission. If it does not, the DNA files keep their measurements. Portable handoffs intentionally omit the gallery and reference clips. They keep all eight profiles, the saved selection and editable layers. In a handoff set SKILL to the folder containing AGENTS.md.

## Input options

- For rough assembly try `python3 "$CC" new rough --video take.mp4 --trim --transcribe small`. Requires optional local Whisper CLI and a cached model or permission to download weights. For multilingual speech keep auto-detection unless a specific language was requested. With no Whisper CLI, use the bundled speech model (`motion prep` writes the words and their times); otherwise stop. Never invent timings.
- For a supplied script or SRT use `python3 "$CC" new rough --video take.mp4 --script lines.srt`. SRT cue starts must match the processed video. Plain text uses weighted line durations. Review for sync. Basic new uses a centered portrait crop and optional silence shortening. It creates a simple caption draft. Use build for the art-directed edit.
- Keep new and build inputs local. Build accepts one talking-head video. Concatenate separate takes with consistent framing and sound first if needed. Keep render media, raw and reference in different locations.
- For a quick smoke test use `python3 "$CC" new demo` then `python3 "$CC" preview demo`. This synthetic demo does not use private footage.

## Review and interchange

Open the browser editor with serve. Use Fit, pan empty space, drag and resize layers, double-click copy and change typography, animation or timing in the inspector. Space plays. Save before requesting agent edits. Notes are read on the next invocation. Use Review agent edits to load saved changes after reconciling local edits.

Each work/slug folder contains project.json, source.mp4 or demo.wav, optional masks and assets. Generated recipes also keep a cut list and 48 kHz audio stems. Align Dialogue, Music and Effects WAVs at zero with the MP4 muted in an external editor. The combined mix has mastering applied. Backgrounds, crop, sound and cuts are baked into source.mp4. Keep original media, mattes and plates separately for reconstruction. recipe.json is the original build plan. project.json is the live layout. Never overwrite the live layout with the plan.

For the older 24 fps Claude reel, point CC_WORK at the extracted Reel/work directory, use the slug claude and run verify. Keep 30 fps projects in their original editor until rebuilt. History stores previous JSON revisions. Use a new direct plan to restore a field. For structural edits only, extract the project object from inspect, preserve locks, and run `python3 "$CC" apply reel --file updated.json --revision HASH`. Keep total time and media fixed.

For handoff, point the other coding assistant at the new workspace root. Tell it to read AGENTS.md and use scripts/cc.py from there. CLAUDE.md and GEMINI.md contain the same instructions. No automatic host discovery is required. Open-Studio.command (Mac), Open-Studio.bat (Windows) and open-studio.sh (Linux) open it when a project is included. Otherwise run `python3 scripts/run.py serve SLUG` there. The handoff includes current media and layers. It excludes history, old previews, raw videos, reference videos, standalone plates and external runtimes. Review notes, filenames and recipe paths before external sharing.

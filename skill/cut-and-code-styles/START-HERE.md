# Start here

This folder is the whole Cut & Code editing skill: the look, the reference sheets, the fonts, the logo and the sound effects. You do not need any other file from the owner.

## You need
- **A coding agent** on your computer, such as Claude Code, Codex, Cursor or Antigravity.
- **Python 3.10 or newer.**
- **Internet the first time.** The skill sets itself up and downloads its Python packages, plus ffmpeg and a browser if your computer has none. After that it works offline.
- **The raw video and its transcript with times** (an `.srt` file). Most editing apps can export one. The skill does not write the transcript itself.

## Install
Copy the whole `cut-and-code-styles` folder to one of these places, then restart your agent:

| Agent | Folder in your home folder |
|---|---|
| Claude Code | `.claude/skills/` |
| Codex, Cursor, Gemini CLI, Copilot | `.agents/skills/` |
| Antigravity | `.gemini/config/skills/` |

## First edit
Say: **"Edit raw.mp4 with Cut & Code. The transcript is raw.srt. Open the Studio first so I can watch."**

Or start it yourself, from the folder that holds your video (on Windows type `python` instead of `python3`):

```
python3 PATH/TO/cut-and-code-styles/scripts/run.py studio --video raw.mp4 --words raw.srt
```

The first draft is a rough. Ask your agent to direct it, then check it against the picture sheets in `assets/dna-evidence/cut-and-code/`.

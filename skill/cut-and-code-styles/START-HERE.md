# Start here

This folder is the whole Cut & Code editing skill: the look, the reference sheets, the fonts, the logo and the sound effects. You do not need any other file from the owner.

1. Open a terminal in the folder that holds this one and run `python3 cut-and-code-styles/install.py` (Windows: `py -3 cut-and-code-styles\install.py`). It copies the skill into your coding agents (Claude Code, Antigravity, Codex, Cursor, Gemini CLI) and installs everything it needs, including the speech model that writes word-by-word subtitles.
2. Restart your agent. Open it in the folder with your video and say: **"Edit raw.mp4 with Cut & Code. Open the Studio first so I can watch."**

No subtitle file is needed. The skill listens to the voice (English, Hindi, Hinglish), writes every word with its time, cuts the pauses, writes a storyboard and then edits. If you do have an `.srt`, add it and say so: it is used for the spelling only.

Per-agent steps for Claude, Antigravity and ChatGPT, options and fixes are in [INSTALL.md](INSTALL.md).

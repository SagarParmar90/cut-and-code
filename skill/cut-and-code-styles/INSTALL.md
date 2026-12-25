# Install Cut & Code in your agent

One folder, `cut-and-code-styles`, works in every agent below. It carries the look, the picture sheets, the fonts, the logo and the copyright-free sound effects, so you need nothing else from the owner.

**You need:** Python 3.10 or newer (tested on 3.10 to 3.13; setup warns above that) and internet the first time. You do **not** need a subtitle file: the skill listens to the voice, writes the words and times every one of them. English, Hindi and Hinglish work.

## The one-command install (Mac, Windows, Linux)

Unzip, open a terminal in the unzipped folder and run:

```
python3 cut-and-code-styles/install.py
```

On Windows type `py -3 cut-and-code-styles\install.py`. It finds the agents on your computer, copies the skill into each one's skills folder, installs the Python packages (numpy, scipy, opencv, playwright, faster-whisper), fetches ffmpeg and a browser only if you have none, and downloads the speech model once (about 460 MB). Then restart your agent.

Options: `--agent claude|codex|cursor|gemini|antigravity|all` picks agents yourself, `--project` installs into the current folder only, `--no-model` skips the model download until first use.

Doing it by hand is also fine: copy the folder to the place in the table, then run `python3 scripts/run.py setup` once.

| Agent | Skills folder (copy `cut-and-code-styles` into it) |
|---|---|
| Claude Code (terminal, desktop app, VS Code) | `~/.claude/skills/` |
| Antigravity (the app) | `~/.gemini/config/skills/`, or `<your project>/.agents/skills/` for one project |
| Antigravity CLI | `~/.gemini/antigravity-cli/skills/` |
| Codex, Cursor, Gemini CLI, Copilot | `~/.agents/skills/` |

## Using it

Open the agent in the folder that holds your video and say:

> Edit raw.mp4 with Cut & Code. Open the Studio first so I can watch.

Add `raw.srt` only if you have one and trust its spelling. Say "in Hindi" or "in Hinglish" if the voice is not English; Hindi is written in Latin letters unless you ask for Devanagari. Or run it yourself:

```
python3 ~/.claude/skills/cut-and-code-styles/scripts/run.py studio --video raw.mp4
```

(`--language hi` forces a language, `--native-script` keeps Hindi in Devanagari, `--words raw.srt` supplies spelling.)

## Per agent

### Claude (Claude Code, the Claude desktop app's Code tab)
Install as above, restart, and ask. Claude runs commands on your computer, so it does the whole job: cut, storyboard, Studio, render.
Claude in a plain chat (claude.ai or the desktop Chat tab) can take `cut-and-code-styles.zip` as a skill (Settings, Skills, upload), but a chat cannot see your video files. Use it to write the plan, as in [web-chat](references/web-chat.md), and render on your computer.

### Antigravity
Install as above, or put the folder in `<project>/.agents/skills/`. Open the project folder that contains your video and ask in the agent panel. Antigravity runs terminal commands, so it does everything Claude Code does. If it does not list the skill, your build reads another folder: copy the folder to `~/.gemini/antigravity-cli/skills/` or into the project's `.agents/skills/`, and tell it "read `.agents/skills/cut-and-code-styles/SKILL.md`".

### ChatGPT
ChatGPT in the browser or phone cannot run commands or touch your files, so it can only **write the edit plan**; your computer renders it:
1. On your computer run `python3 cut-and-code-styles/scripts/run.py motion prep --video raw.mp4 --out prep`. It writes `prep/words.json` from the voice. No subtitle file needed.
2. In ChatGPT attach `references/web-chat.md` and `prep/words.json` and say "follow this file and give me the plan".
3. Save its reply as `plan.json` and run `python3 cut-and-code-styles/scripts/run.py studio --video raw.mp4 --plan plan.json`.

ChatGPT's coding agent (Codex app or CLI) runs commands, so it works like Claude Code: install into `~/.agents/skills/` and ask.

## If something fails
- `run.py doctor` prints what is installed and what is missing.
- "No speech was heard": the video has no readable sound. Check it plays with sound.
- Wrong spelling of a name: edit it in `prep/words.json` (or supply an `.srt` with `--words`); the timing stays from the voice.
- A smaller or bigger speech model: set `CUT_AND_CODE_ASR_MODEL` to `base`, `small` (default), `medium` or `large-v3`. Larger is slower and spells Hinglish better.
- Packages installed somewhere else: set `CC_ENV` to the folder you want.

## Not tested
The skill was built and run in Claude Code. Antigravity, ChatGPT and Codex follow their documented skill folders but this build has not been run inside them yet.

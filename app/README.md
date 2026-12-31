# Cut & Code app (storyboard first)

Run: `python3 app/server.py` then open http://localhost:5173

Flow: paste script, Run agents, review the storyboard on the canvas, Approve, Build motion graphic.

- Centre: Figma-style canvas (drag to pan, wheel to zoom, drag card headers to move, edit text in place).
- Left: script, voiceover file, brand kit, and the sub-agents (each has its own cursor on the canvas).
- Right: Chat, Audio, Color, Text and Captions panels.

## Real agents (local, nothing extra to pay)
`server.py` uses what is on your machine:
- **Segmenter and Reviewer agents**: run through your own `claude` CLI login (Sonnet by default, `CC_PLAN_MODEL` to change). No separate API key.
- **Render agent**: after you approve, the spec is saved to `app/jobs/<id>/` and `claude -p` runs there with `claude-opus-5-6` (Opus 5.6; change with `CC_RENDER_MODEL`). Progress shows in Chat.
- **Transcription**: `pip install -r app/requirements.txt`, then upload the voiceover. First run downloads a speech model.
Without these, the app falls back to a built-in splitter, words-per-minute timing and a downloaded spec file, and says so in Chat.

## Tested vs not
Tested on a real 56 s talking-head clip on a Mac: transcription (15 s, small model), Claude segmenter (14 s) and reviewer (22 s). The small speech model misheard one key word, so check the transcript before approving.
Tested with a stand-in `claude` command only: the browser flow and render hand-off.
Not tested: a real Opus render. Plain `claude -p` may be refused permission to write files or run commands.

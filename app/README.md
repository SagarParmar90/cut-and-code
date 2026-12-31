# Cut & Code app (storyboard first)

Run: `python3 app/server.py` then open http://localhost:5173

Flow: paste script, Run agents, review the storyboard on the canvas, Approve, Build motion graphic.

- Centre: Figma-style canvas (drag to pan, wheel to zoom, drag card headers to move, edit text in place).
- Left: script, voiceover file, brand kit, and the sub-agents (each has its own cursor on the canvas).
- Right: Chat, Audio, Color, Text and Captions panels.

## Real agents (local, nothing extra to pay)
`server.py` uses what is on your machine:
- **Segmenter and Reviewer agents**: run through your own `claude` CLI login (Sonnet by default, `CC_PLAN_MODEL` to change). No separate API key.
- **Render agent**: after you approve, the spec is saved to `app/jobs/<id>/` and `claude -p` runs there with Opus (`CC_RENDER_MODEL`, set it to the exact Opus 5.6 name you use). Progress shows in Chat.
- **Transcription**: `pip install faster-whisper`, then upload the voiceover. First run downloads a speech model.
Without these, the app falls back to a built-in splitter, words-per-minute timing and a downloaded spec file, and says so in Chat.

## Tested vs not
Tested: the UI flow, and the agent and render wiring against a stand-in `claude` command. Not tested: real Claude output quality, real transcription, and whether a real render produces a good video.

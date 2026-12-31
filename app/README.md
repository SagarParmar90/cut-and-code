# Cut & Code app (storyboard first)

Run: `python3 app/server.py` then open http://localhost:5173

Flow: paste script, Run agents, review the storyboard on the canvas, Approve, Build motion graphic.

- Centre: Figma-style canvas (drag to pan, wheel to zoom, drag card headers to move, edit text in place).
- Left: script, voiceover file, brand kit, and the sub-agents (each has its own cursor on the canvas).
- Right: Chat, Audio, Color, Text and Captions panels.

Status: the UI and the planning flow work. Segment timing uses words per minute (the browser does not transcribe audio yet). "Build motion graphic" exports `cut-and-code-spec.json`; handing that spec to Opus 5.6 or another agent for the real render is not connected yet. Panel settings are saved into the spec but do not change a video yet.

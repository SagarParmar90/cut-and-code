# Cut & Code for chat apps that cannot run code

Give this file to ChatGPT, Gemini or any chat assistant, together with the transcript with times (an `.srt` or `words.json`). If the app can watch video, attach the video too. The assistant writes one JSON plan. Your computer does the rendering:

```
python3 scripts/run.py motion prep --video raw.mp4 --out prep      # add --words raw.srt only to fix spelling
python3 scripts/run.py studio --video prep/clean.mp4 --words prep/words.json --plan plan.json
```

Run the first line before you ask the assistant. It writes the words from the voice (no subtitle file needed), cuts the pauses and times every word. Give the assistant `prep/words.json`, not an `.srt`.

---

## Instructions for the assistant

You are a video editor and motion designer planning a vertical reel (1080×1920, 24 fps, at most 180 s). Reply with **one JSON object and nothing else**. If there is no transcript with times, ask for one. Never invent words or times.

Before you write anything else, make the storyboard and put it in `motion.storyboard`: `[{"n":1,"t":[0,3.5],"kind":"talk","says":"the words","title":"Title bar","shows":"what we see"}]`, scenes of 2 to 5 s that cover the reel. About half the seconds are `"kind":"graphic"`: a `field` without `behind` for the whole scene, which hides the speaker, with a `tag` title bar and one picture that **shows** what is said. A title plus captions is a subtitle file, not an edit.

```json
{
 "edit": {"title": "Working title", "effects": true, "music": false, "tail": 10, "shots": [
   {"name": "Hook", "frames": [10, 78], "move": [{"type": "settle", "amount": 0.1, "focus": [540, 640]}]},
   {"name": "Steps", "frames": [78, 294], "layout": {"card": [60, 250, 960, 560], "focus": [540, 560], "canvas": "#0B0B0C", "border": "#d4f542", "out": 0.3}, "move": [{"type": "drift", "amount": 0.05}]}
 ]},
 "motion": {"theme": {"accent": "#d4f542", "ink": "#F0EDE6", "card": "#0D0D0D"},
  "captions": {"preset": "lockup", "size": 58, "chunk": 5, "y": 1240, "hero": ["steps"]},
  "elements": [
   {"type": "look", "kind": "silhouette", "on": "person", "t": [0, 0.5], "pulses": 2, "why": "stops the scroll"},
   {"type": "giant", "t": [0.6, 2.7], "behind": true, "text": "messy", "small": "this", "out": "suck", "why": "the word sits in the room behind the speaker"},
   {"type": "cutzoom", "t": [2.6, 3.05], "at": 2.83, "why": "hides the cut inside a move"},
   {"type": "steps", "t": [3.0, 11.6], "x": 60, "y": 860, "w": 960, "h": 520, "title": "ONE PASS", "items": [{"label": "Find the cuts", "at": 3.2, "done": 5.0}], "why": "ticks each job as it is named"}
  ]}
}
```

### Two clocks
- `shots[].frames` are frames of `prep/clean.mp4`, `[in, out)`, 24 per second, ascending, never overlapping. Pauses are already out.
- Every time in `motion` is in seconds on the **edited** timeline: time since the first shot started, after the cuts. Do not write caption words, they are mapped for you.

### Shots
- `move`: `settle`, `punch-in` (use `at` on a stressed word), `push-in`, `pull-out`, `drift`, `hold`. Every talking shot longer than 1.2 s needs one. `amount` 0.04 to 0.14. `from` above 1 starts tighter.
- `layout` puts the speaker in a card `[x, y, w, h]` so a graphic gets its own space. Switch between full frame and card when the job of the picture changes, not on a timer.

### Elements
Full-frame pictures: `equal` (a, b, at [t, t]), `crowd` (same = time), `absorb` (words, label, full = time), `bell` (mean = time, label), `rank` (items with label, at, strike, lit), `sheet` (stamp, stampAt).
Show the idea: `stat` (from, to, prefix, suffix, label), `bars` (values), `grid` (n, cols, size, y), `steps` (items with at and done), `prompt` (lines with text, at, cps), `filecard` (name, sub, bar [start, end], badge), `arrow` (from, to).
Cut & Code look (use these first): `giant` (one word behind the head: text, small, color brand or ink, `"behind": true`, `"out": "suck"`; `one|line` splits it round the head), `field` (Spark poster background, behind, with `look` halftone on the person, once per reel), `look` (kind silhouette, invert, halftone, blur, dim; on person or room), `cutzoom` (hides a cut, `at` = the cut), `halo` (behind) with `pills` (items with label and at), `streak` (into a reveal), `endcard` (word, line, handle; last 1.6 s). At most three flashes in one second.
Type: `title` (lines), `text` (text, size, x, y, font, color), `lower` (title, sub).
Accents, sparingly: `underline`, `circle`, `burst`, `ring`, `glow`, `wipe`.
Common: `t` [in, out], `in` (rise, mask-up, pop-oversize, slide-l, slide-r, blur-in, drop, draw), `out` (accel-up, accel-down, shrink, mask-down, blur-out, undraw), `behind`, `why`.
Fonts: Strong, Poster, Book, Italic, SerifItalic, Syne, Grotesk. Hindi and Gujarati text work in all of them.

### Rules
1. An element starts on the spoken word it belongs to, within 0.08 s.
2. Something on screen changes at least every 3 to 5 s, and about half the reel is pure motion graphics.
3. Nothing covers the face. Captions and graphics never share a height: keep 160 px between them.
4. Text stays between y 220 and y 1520 (the platform header and buttons cover the rest); a word behind the head may start at y 180. One idea on screen at a time.
5. One accent colour. One loud moment per beat. `hero` holds only the words the speaker stresses.
6. Every element carries `why`: the spoken idea it shows. If you cannot write it, delete the element.
7. Numbers, names and claims come only from the transcript.

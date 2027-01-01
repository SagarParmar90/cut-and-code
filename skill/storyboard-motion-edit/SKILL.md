---
name: storyboard-motion-edit
description: "Turns a talking-head video or a voiceover into a finished motion graphics video, storyboard first. Listens to the voice, trims pauses, splits it into panels, draws a rough sketch storyboard, waits for the user's approval, then builds animated scenes, word-by-word captions, sound effects and the final MP4. Use when the user gives a script, voiceover or raw video and wants a storyboard, motion graphics, a reel or an explainer, or says 'same process as the Mona Lisa edit'. Not for plain trimming or for writing scripts only."
---

# Storyboard first, then motion graphics

The user is a creator, not a coder. You run every command and show pictures, never code. They decide the story and approve the board. You do the rest.

`RUN` below means `python3 <this skill folder>/scripts/run.py` (Windows: `py -3`). `PROJECT` is a new folder next to the user's video, or wherever they ask.

If the `scripts/` folder is missing beside this file, only the text was installed. Get the full skill from https://github.com/SagarParmar90/cut-and-code (folder `skill/storyboard-motion-edit`) and use that copy.

## Rules that never bend
1. **No render before approval.** Show the board, then stop and wait. `RUN approve` needs the user's own words. Never write them yourself, and never approve on a guess.
2. **The original video is only read.** Never change, move or delete it.
3. **Captions never touch a face.** `finish` checks this in the pixels. Fix every hit.
4. **Never invent words.** Captions are what was said. If a word is unclear, hide it and ask.
5. **Sound effects peak below -12 dB.** Search the user's own sound library before using the built-in draft sounds. Use no music without a licence note, and no stock previews with watermarks.
6. **Say what you could not check.** You cannot hear the mix. Tell the user to listen.

## The process

### 0. Set up (first time only)
`RUN doctor`. If something says FIX, run `RUN setup`. It downloads about 1 GB into `~/.cache/storyboard-motion-edit` (plus about 1.6 GB for the speech model on the first transcription) and installs nothing else on the computer, except that ffmpeg and Node must already be there. In a sandbox (Codex, Antigravity), ask for permission to use the network here, and to run `board`, `look` and `render` outside the sandbox if the browser cannot start.

### 1. Ask only what is missing
You need a video or a voiceover. Script, brand fonts and colours, logo and shape are optional. Default shape is 9:16. Ask for all missing things in one short message, then carry on with placeholders and say so.

```
RUN new PROJECT --source VIDEO --script SCRIPT.txt --shape 9:16 --lang en
```
Use `--lang hi` or `gu` for Hindi or Gujarati; leave it out for mixed speech. Put brand values in `PROJECT/brand.json` ([how](references/brand-and-sound.md)). Copy logos and pictures into `PROJECT/media/`.

### 2. Listen and split
```
RUN transcribe PROJECT
RUN draft PROJECT
```
- Read the transcript against the script. Fix spelling in `words.json`; never change `s` and `e` times. `"hide": true` keeps a word out of the captions, `"show": "+"` shows something else.
- `plan.json` now has one panel per sentence, with pauses cut out. Merge or split panels so each holds **one idea** for 2 to 5 seconds. When you split or merge, move the `cuts` (seconds in the source) with the words, keep them in order, and never cut inside a word.

### 3. Design the storyboard
Read [references/storyboard.md](references/storyboard.md). For every panel in `plan.json` fill in `presenter` (`full`, `card`, `pip`, `none`), `matte`, `onscreen`, `first` and `then`. Draw the sketch in `sketches.js`. Then:
```
RUN board PROJECT
```
Open every `storyboard/board-N.png` yourself. Fix anything a stranger would not understand.

### 4. Get approval, then stop
Show the board pictures and give `storyboard/feedback-board.html`: the user opens it, taps a panel to comment, presses **Copy all** and pastes the comments to you. Ask one question: "Approve this, or what should change?" **End your turn.**

- Comments but no yes: change the plan, make the board again, show it again.
- "Approved", or comments plus "go ahead": apply the comments, then
```
RUN approve PROJECT --words "the user's exact words"
```
If the plan text changes later, rendering locks again. When the user asked for that change, approve with those words. When it was your idea, ask.

### 5. Build the scenes
```
RUN build PROJECT
```
Read [references/scenes.md](references/scenes.md), then draw each panel in `scenes.js`. Work in groups of 3 or 4 panels and look after each group:
```
RUN look PROJECT --panel 3     six moments of one panel
RUN look PROJECT               three moments of every panel
RUN look PROJECT 260 294 334   exact frames
```
Open the `build/look-N.jpg` it names and judge it against the storyboard. Every panel needs: the approved idea, something new at least every 3 seconds, a move that lands on the spoken word, readable text, nothing cut off or overlapping by accident. `basic()` (speaker plus a headline) is a stand-in, not a finished panel.

### 6. Add sound
List effects in `cues.json`, tied to spoken words ([how](references/brand-and-sound.md)). One sound for each important move; vary them.

### 7. Render, check, deliver
```
RUN render PROJECT
RUN finish PROJECT
```
A 45-second video takes about 3 to 6 minutes to render. Fix every `FIX` line, and look at `build/final-sheet.jpg` picture by picture. After a fix in one panel, use `RUN render PROJECT --panels 4` and `RUN finish PROJECT`.

Give the user the file in `final/`, and say in a few lines: what each of their comments became, what is still a placeholder (brand, draft sounds, no music), and that they should listen to the sound. Ask for changes by panel number or time.

### 8. Changes
Panel look: edit its scene, `look`, render that panel, `finish`. Words, cuts or a different idea: change `plan.json`, `approve` with the user's words, `build`, then render everything, because later frames move. Each `finish` saves a new version and keeps the old ones.

## Pick up later
Read `project.json`, `plan.json`, `approval.json` and the files in `final/` to see where a project stands. Do not start again.

## Files
| File | What it holds |
|---|---|
| `plan.json` | panels, cuts, approved ideas, key words |
| `words.json` | every spoken word with its time |
| `sketches.js`, `storyboard/` | the board |
| `brand.json`, `media/` | fonts, colours, pictures |
| `scenes.js` | the motion graphics |
| `cues.json` | sound effects and music |
| `build/` | working files, safe to rebuild |
| `final/` | finished videos and the check report |

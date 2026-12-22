# Cut & Code: user guide

## 0. Setup
```sh
SK=skill/cut-and-code-styles; CC=$SK/scripts/run.py   # installs what is missing on the first run
python $CC doctor
```
Run from a folder that holds your raw video. Projects are created under `work/<name>/`; keep project names simple (`reel`).

## 1. Pick a style
Skip this for the Cut & Code house look: it is the default. `python $CC studio --video RAW --words WORDS` writes a directed first draft and opens the Studio. For another style:

Match your video type to a style in the README table. You can pass a number, id, old name or a tag (`podcast`). Testing several styles? Use a different one per clip.

## 2. Prepare the raw
- Wide or split-screen footage: `python $CC motion reframe RAW reframed.mp4` (follows the active speaker, 9:16).
- Cut dead air, fillers and false starts: `python $CC motion roughcut --words raw_words.json --out cut/`. Review `cut/cuts.md` and veto cuts you disagree with.

## 3. Word timings (required)
Provide `words.json` (`[{"w":"Hello","s":0.32,"e":0.61}]`, seconds) or an `.srt`. Local options: Whisper for text plus a CTC model for timing (see sherpa-onnx notes below). Check names and numbers by ear.

Sherpa-onnx recipe: models come from the k2-fsa/sherpa-onnx `asr-models` release. Whisper-small.en for text, nemo-ctc-en-conformer-medium for word times, chunks under 30 s, align with difflib, snap starts to energy onsets, then verify by re-transcribing the built audio.

## 4. Scaffold
```sh
python $CC start --video RAW --style opinion-hot-take --out review
python $CC dna plan --style opinion-hot-take --words cut/words.json --cut cut/edit.json --out review --title "Working title"
```
Gives `review/edit.json` (24 fps recipe) and `review/cuesheet.md` (visual groups, B-roll slots, SFX cues).

## 5. Art-direct
Read `review/dna.md`. Then rewrite the hook title in the speaker's sharpest words, fill B-roll slots with real supplied material, add motion graphics that have a reason (a bar grows because a number grows), keep max 4 layers and one idea per screen.

## 6. Motion pass
```sh
python $CC motion plan --style opinion-hot-take --words review/words.json --edit review/edit.json \
  --out review/motion.json --camera --title "hook line|BIG WORD" [--brand brand.json]
```
Elements: stat, grid, bars, underline, circle, arrow, burst, ring, wipe, box, image, lower, prompt, steps, filecard, clip. Every element needs an in, an out and a `why`. Optional text behind the speaker: `motion matte` (works with the bundled model, RVM is an optional finer one).

## 7. Lint, build, preview
```sh
python $CC dna lint --style opinion-hot-take --edit review/edit.json
python $CC motion lint --motion review/motion.json --edit review/edit.json
python $CC build reel --video RAW --recipe review/edit.json
cp review/motion.json review/words.json work/reel/
python $CC motion board reel --motion work/reel/motion.json --out review/board.jpg
python $CC motion render reel --motion work/reel/motion.json     # 540p preview
python $CC motion editor reel --motion work/reel/motion.json     # the Studio
```
Keep the engine `layers` empty when the motion pass draws text, otherwise captions double.

## 8. Approve and export
Watch the preview with sound. Check every text layer against its spoken word (±2 frames), safe zones (top 220 px, bottom 400 px), highlights, B-roll in/out, SFX peaks. Then:
```sh
python $CC motion render reel --motion work/reel/motion.json --approved-revision HASH
python $CC handoff --project reel --out ReelStudio
```
`HASH` is printed by each render or editor save. `ReelStudio/Open-Studio` (Mac, Windows and Linux versions) reopens the Studio for later tweaks.

## Revisions
`brief`, `inspect`, then `direct` with one-based scene/layer numbers. Never overwrite a project with an earlier recipe.

## Troubleshooting
- Whoosh on every cut: use the patched engine in this repo (whoosh only on source jumps or background change).
- Wide footage looks wrong: engine centre-crops 16:9, so reframe first.
- opencv 5 breaks things: keep `opencv-python-headless<5`.
- Caption order odd after `dna plan`: it reorders hero words; generate captions in word order yourself.
- Cloud boxes without Hugging Face access: use the sherpa-onnx models from GitHub releases.
- Assets (png) must sit beside `edit.json`.

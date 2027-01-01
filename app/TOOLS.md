# Tools needed to edit a video

"Have" = code exists in this repo or was found on the machine. It does not mean the new app already uses it.

| Step | Tool | Status |
|---|---|---|
| Understand | ffmpeg / ffprobe | Have in the skill; check the Mac with `run.py doctor` |
| Understand | faster-whisper (word times) | In the skill's requirements; the app needs it installed |
| Plan | `claude` CLI (Segmenter, Reviewer, Opus 5.6 render) | Wired, only tested with a stand-in command |
| Plan | Storyboard canvas and approval gate | Have in the app |
| Plan | Brand kit | Font names and colours only; logo and font files needed |
| Motion | HTML/CSS/JS renderer (Playwright) | In the skill, portrait 1080x1920 |
| Motion | Speaker cut-out (`motion/matte.py`) | In the skill |
| Motion | Free stock B-roll and textures | Needed; stock APIs need a key, record licence per clip |
| Motion | Icon and UI asset set | Needed |
| Edit | Compositor (`motion/render.py`) | In the skill |
| Edit | Sound library search | On Sagar's SSD |
| Edit | Sound mix (`mixer.py`) | In the skill; app panel not wired |
| Edit | Colour grading | App panel only; not wired to a render |
| Edit | Dynamic captions (English, Hindi, Gujarati, Hinglish) | In the skill; app panel not wired |
| Deliver | MP4 export | In the skill; not yet proven from the app |
| Deliver | Show the final video in the app chat | Needed (it only prints the file path) |

## Known gap
The app starts Opus with plain `claude -p`, which may be refused permission to write files or run commands. Expect the first real render to need a permission setting that Sagar chooses.

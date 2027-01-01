# Cut & Code

An AI skill that turns raw talking-head footage into an **editable vertical reel** that looks like an experienced editor and motion designer made it. It edits in the **Cut & Code house look** by default, and in 8 other measured styles on request.

Works as a Claude skill (`skill/cut-and-code-styles/SKILL.md`) and as a plain CLI (`scripts/cc.py`).

## What you get
- **The house look by default**: words behind the head, two-tier captions, cuts hidden inside zooms, flashes, a poster moment, an end card. [How it works](skill/cut-and-code-styles/references/dna/cut-and-code.md).
- **8 more styles** with tags, picked by video type.
- **Speech-timed everything**: captions and cards hit the spoken word (needs word timings).
- **Motion pass**: eased camera moves, word-by-word animated captions, mograph elements, sounds that peak on the movement.
- **Your own sounds**: point it at your library once and it builds a pack. The public repo carries no sounds, see [sounds](skill/cut-and-code-styles/references/motion/sounds.md).
- **Clips from motion libraries** go on the video as transparent overlays, see [libraries](skill/cut-and-code-styles/references/motion/libraries.md).
- **Depth and layout**: type behind the speaker, and a speaker card that makes room for graphics.
- **Cut & Code Studio**: a local timeline app that shows your coding agent at work: its cursor adds layers one by one while the preview plays them.
- **A craft gate** that refuses a reel made of only a title and captions.
- **Hindi, Gujarati and Hinglish captions.**

## Second skill: storyboard first
[`skill/storyboard-motion-edit`](skill/storyboard-motion-edit/SKILL.md) turns a talking-head video or a voiceover into motion graphics in this order: transcript, panels, hand-drawn storyboard, **your approval**, animated scenes, captions, sound, final MP4. Rendering stays locked until you approve the board. It works in Codex, Antigravity, Claude Code and other agents that read `SKILL.md`.
```sh
python3 skill/storyboard-motion-edit/install.py --setup
```
Then say: *Use storyboard-motion-edit on my video.*

## The 8 other styles
| Style (id) | Use it for | Tags |
|---|---|---|
| Creator Vlog Kinetic (`creator-vlog-kinetic`) | selfie, travel, day-in-the-life | vlog, travel, b-roll-heavy |
| Podcast Quote Cards (`podcast-quote-cards`) | podcast and interview clips | podcast, interview, quote |
| Brand Presenter Glow (`brand-presenter-glow`) | real estate, beauty, coaching promos | promo, real-estate, coaching |
| AI Tool Demo (`ai-tool-demo`) | software and prompt demos | software-demo, ai-tool, saas |
| Case Study Explainer (`case-study-explainer`) | numbered case studies, listicles | long-form, case-study, listicle |
| Opinion Hot Take (`opinion-hot-take`) | talking-head opinions, A-vs-B | talking-head, opinion, hot-take |
| Cinematic Story Poster (`cinematic-story-poster`) | brand films, manifestos | cinematic, storytelling |
| Founder Journey Montage (`founder-journey-montage`) | about-me, portfolio, intros | founder-story, intro |

Style boards: [`docs/boards/`](docs/boards/). Full DNA specs: `skill/cut-and-code-styles/references/dna/`.

## Start here (complete beginner)

You need a coding agent (Claude Code, Antigravity, Codex, Cursor or Gemini CLI), Python 3.10 or newer, and internet for the first run. Open your agent, then **paste this prompt**:

```text
Install the Cut & Code video editing skill for me.
1. Clone https://github.com/SagarParmar90/cut-and-code into a new folder.
2. Run `python3 install.py` inside it (on Windows: `py -3 install.py`). If Python is missing, tell me how to install it first.
3. When it finishes, run `python3 skill/cut-and-code-styles/scripts/run.py doctor` and show me the result in plain words.
4. Tell me to restart you, then tell me the exact sentence to say to edit my first video.
Explain each step in one short line, and fix errors yourself before asking me.
```

Restart the agent, open it in the folder that holds your video, and say:

> Edit raw.mp4 with Cut & Code. Open the Studio first so I can watch.

### How to use it, in short
1. **Put your raw talking-head video in a folder** and open your agent in that folder.
2. **Ask for the edit** with the sentence above. No subtitle file is needed: the skill listens to the voice (English, Hindi, Hinglish), cuts pauses, writes a storyboard and builds the reel in the Cut & Code look.
3. **Watch it in the Studio** (a local timeline in your browser). Ask for changes in plain words: "make the hook bigger", "less zoom", "new caption colour".
4. **Approve, then export.** Nothing is exported until you say so.

Options: pick another style by name ("use Podcast Quote Cards"), or say "in Hinglish" if the voice is mixed. More detail and per-agent steps: [INSTALL.md](skill/cut-and-code-styles/INSTALL.md) and [START-HERE.md](skill/cut-and-code-styles/START-HERE.md).

### Manual install
```sh
git clone https://github.com/SagarParmar90/cut-and-code.git && cd cut-and-code
python3 install.py            # copies the skill into every coding agent on this computer
python3 install.py --agent claude   # or one agent: claude, codex, cursor, gemini, antigravity
```
Prefer Node? `npx skills add SagarParmar90/cut-and-code` does the same.

> **Not in this repo:** the author's sound-effect pack and the picture sheets of the house look are private, so the public copy has no `assets/sfx` sounds and no `assets/dna-evidence/cut-and-code` sheets. Edits still work; add your own copyright-free sounds to `assets/sfx` ([how](skill/cut-and-code-styles/references/motion/sounds.md)).
>
> **Tested so far:** Claude Code on Mac and Linux. Not yet run inside Antigravity, ChatGPT or Codex, or on Windows.

## Demo reels
540p previews made with the skill (each test used a different style):

| Style | Preview |
|---|---|
| Opinion Hot Take | [demos/opinion-hot-take-compounding-career.mp4](demos/opinion-hot-take-compounding-career.mp4) |
| Case Study Explainer | [demos/case-study-explainer-delusional.mp4](demos/case-study-explainer-delusional.mp4) |
| AI Tool Demo | [demos/ai-tool-demo-cut-and-code.mp4](demos/ai-tool-demo-cut-and-code.mp4) |

## The workflow (7 steps)
Full guide: [docs/GUIDE.md](docs/GUIDE.md).
1. **Reframe + rough cut** the raw (`motion reframe`, `motion roughcut`).
2. **Transcribe** to word timings (`words.json` or `.srt`). No timings, no text.
3. **Scaffold** with `studio --video --words` (house look) or `dna plan --style <id>`.
4. **Art-direct** `edit.json` against the style DNA.
5. **Motion pass** with `motion plan`, then tweak `motion.json`.
6. **Lint**: `dna lint` and `motion lint` must pass.
7. **Preview, approve, export**: `motion board`, `motion render`, `motion editor`, final render with `--approved-revision`.

## Repo layout
```
skill/cut-and-code-styles/   the skill (SKILL.md, scripts, DNA references, motion engine, editor)
install.py                   installer for coding agents
tests/                       regression tests (python3 -m unittest discover tests)
docs/GUIDE.md                step-by-step user guide
docs/STYLES.md               how to choose a style
docs/boards/                 style board images
demos/                       demo reel previews
```

## Not included
- The 8 reference videos (`assets/originals/`) are private and not redistributed. Style DNA, boards and evidence stills are included.
- Third-party code is not vendored. Optional tools (Manim, Real-ESRGAN, RVM, etc.) and their licences are listed in `skill/cut-and-code-styles/references/motion/repos.md`. RVM weights are GPL-3.0 and MMAudio weights are non-commercial; both are used only as optional external downloads.
- Fonts ship with their OFL licences. The bundled face detector (YuNet, MIT) and person cut-out model (MediaPipe Selfie Segmenter, Apache-2.0) are credited in `skill/cut-and-code-styles/assets/models/NOTICE.md`.

## Rules the skill enforces
No invented captions, no copying reference footage or music, no YouTube downloading for B-roll (ToS/copyright), output ≤ 180 s, no final export without the user's approval.

## Licence
Code: MIT (see LICENSE). Fonts: SIL OFL. Reference videos: not licensed for reuse.

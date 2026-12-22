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

## Quick start
```sh
git clone https://github.com/SagarParmar90/cut-and-code.git && cd cut-and-code
python3 install.py            # puts the skill into every coding agent on this computer
```
Then tell your agent: "Edit this video with Cut & Code". You need Python 3.10+. The first run installs the rest, and tells you if ffmpeg has to be installed by hand.

Prefer Node? `npx skills add SagarParmar90/cut-and-code` does the same.

| Where you work | How to use it |
|---|---|
| Claude Code, Codex, Cursor, Gemini CLI, Antigravity, GitHub Copilot and other coding agents | `python3 install.py` |
| Claude app | Zip `skill/cut-and-code-styles` and upload it as a skill. Code execution must be on |
| ChatGPT or Gemini in the browser | Give it [references/web-chat.md](skill/cut-and-code-styles/references/web-chat.md) and your transcript. It writes the plan, your computer renders it with the command below |

```sh
python3 skill/cut-and-code-styles/scripts/run.py studio --video raw.mp4 --words raw.srt --plan plan.json
```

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

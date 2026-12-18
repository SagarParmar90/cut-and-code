# Cut & Code

An AI skill that turns raw talking-head footage into an **editable vertical reel** that looks like an experienced editor and motion designer made it. It follows measured "Editing DNA" from 8 reference videos: SFX, text timing and placement, highlights, B-roll, motion graphics.

Works as a Claude skill (`skill/cut-and-code-styles/SKILL.md`) and as a plain CLI (`scripts/cc.py`).

## What you get
- **8 use-case styles** with tags, so you pick by video type.
- **Speech-timed everything**: captions and cards hit the spoken word (needs word timings).
- **Motion pass**: eased camera moves, word-by-word animated captions, mograph elements, generated SFX.
- **Local Figma-style editor** for caption, colour, font, timing and logo tweaks.
- **Lint gates** so flat or broken edits don't ship.

## The 8 styles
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
git clone <this repo> && cd cut-and-code
pip install -r skill/cut-and-code-styles/scripts/requirements.txt
python -m playwright install chromium   # or use system Chrome
SK=skill/cut-and-code-styles
python $SK/scripts/cc.py doctor
```
Requirements: Python 3.10+, ffmpeg, Chrome/Chromium.

## Demo reels
540p previews made with the skill (each test used a different style):

| Style | Preview |
|---|---|
| Opinion Hot Take | [demos/opinion-hot-take-compounding-career.mp4](demos/opinion-hot-take-compounding-career.mp4) |
| Case Study Explainer | [demos/case-study-explainer-delusional.mp4](demos/case-study-explainer-delusional.mp4) |
| AI Tool Demo | [demos/ai-tool-demo-cut-and-code.mp4](demos/ai-tool-demo-cut-and-code.mp4) |

## Install as a Claude skill
The skill is the folder `skill/cut-and-code-styles/` (it contains `SKILL.md`).

- **Claude.ai / Claude desktop:** zip that folder (`cd skill && zip -r cut-and-code-styles.zip cut-and-code-styles`), then Settings > Capabilities > Skills > Upload skill.
- **Claude Code:** copy it into your skills folder:
  ```sh
  git clone https://github.com/SagarParmar90/cut-and-code.git
  mkdir -p ~/.claude/skills && cp -r cut-and-code/skill/cut-and-code-styles ~/.claude/skills/
  ```
  Per project: copy it to `<project>/.claude/skills/` instead.
- **Then use it:** say "edit this raw into a reel, style: podcast" and attach the video plus word timings or an SRT.

## Share with others
- Make the repo public (Settings > General > Danger Zone > Change visibility) or add collaborators (Settings > Collaborators).
- Anyone can then clone it and follow the install steps above.
- Before going public, check you are happy with the MIT licence and that no client footage sits in the repo (the reference videos are already excluded).

## The workflow (7 steps)
Full guide: [docs/GUIDE.md](docs/GUIDE.md).
1. **Reframe + rough cut** the raw (`motion reframe`, `motion roughcut`).
2. **Transcribe** to word timings (`words.json` or `.srt`). No timings, no text.
3. **Scaffold** with `dna plan --style <id>`.
4. **Art-direct** `edit.json` against the style DNA.
5. **Motion pass** with `motion plan`, then tweak `motion.json`.
6. **Lint**: `dna lint` and `motion lint` must pass.
7. **Preview, approve, export**: `motion board`, `motion render`, `motion editor`, final render with `--approved-revision`.

## Repo layout
```
skill/cut-and-code-styles/   the skill (SKILL.md, scripts, DNA references, motion engine, editor)
docs/GUIDE.md                step-by-step user guide
docs/STYLES.md               how to choose a style
docs/boards/                 style board images
demos/                       demo reel previews
```

## Not included
- The 8 reference videos (`assets/originals/`) are private and not redistributed. Style DNA, boards and evidence stills are included.
- Third-party code is not vendored. Optional tools (Manim, Real-ESRGAN, RVM, etc.) and their licences are listed in `skill/cut-and-code-styles/references/motion/repos.md`. RVM weights are GPL-3.0 and MMAudio weights are non-commercial; both are used only as optional external downloads.
- Fonts (Anton, Inter Tight) ship with their OFL licences.

## Rules the skill enforces
No invented captions, no copying reference footage or music, no YouTube downloading for B-roll (ToS/copyright), output ≤ 180 s, no final export without the user's approval.

## Licence
Code: MIT (see LICENSE). Fonts: SIL OFL. Reference videos: not licensed for reuse.

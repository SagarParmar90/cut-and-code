# Source repos: what was used, how, and what was left out (checked 2026-12-17)

Repos and their files were read as data. No third-party code is vendored in this skill: every module here is
original code that follows the *ideas* below, or calls an external tool/model the user installs themselves.

## Batch 1: motion-graphics repos (20)
| Repo | Licence | Verdict | How it shows up here |
|---|---|---|---|
| LottieFiles/motion-design-skill | MIT | **Used (principles)** | Ease table, entrance/exit durations, choreography → `camera.py` + `motion.js` eases, motion rules in README |
| Tejashmakwana/motionmaxxing | Apache-2.0 | **Used (principles)** | Measured findings (10 f median move, land decelerates/leave accelerates, arrive from oversize, < 9 % overshoot, no dead frames, gates) → eases, `lint`, captions |
| greensock/gsap-skills | MIT (skills); GSAP itself free under its own standard licence | **Used (pattern)** | Timeline-seek rendering pattern (`renderAt(t)` stepped clock), stagger/SplitText-style per-word reveals. GSAP not bundled; our tween core is self-contained. To use GSAP in a custom element, `npm i gsap` and `tl.seek(t)` inside `renderAt`. |
| Vincentwei1021/mg-styles-15 | MIT | **Used (method)** | Same render method: page draws any moment `renderAt(t)`, headless Chrome captures, ffmpeg joins. Style looks (aurora glass, collage, HUD) are a reference for future element skins. |
| Alchemist0823/three.quarks | MIT | **Used (params)** | `burst` element uses its emitter vocabulary (count, speed, drag, gravity, size/alpha over life) in 2D canvas; full three.js particles stay optional (WebGL in headless Chrome is slow on CPU). |
| PavelDoGreat/WebGL-Fluid-Simulation | MIT | **Adapted** | `wipe` gives a fluid-looking liquid front without a GPU sim. Real fluid sim is interactive/real-time, not deterministic per frame → not used directly. |
| motion-canvas/motion-canvas | MIT | Optional | Great for code/diagram explainers rendered to video; heavy TS toolchain. Render a clip with it and drop in as B-roll/image layers. |
| ManimCommunity/manim | MIT | Optional | Math/diagram explainers (Case Study Explainer, AI Tool Demo). Needs LaTeX/Cairo; render separately, then insert. |
| Leonxlnx/cinetic | MIT | Reference | Multi-scene storyboard → Remotion films. Overlaps our board/plan flow; Remotion licence has company terms, so not adopted. |
| alchaincyf/huashu-art-motion | MIT | Reference | 36 art-style recipes; useful for future card skins. Docs mostly Chinese. |
| alchaincyf/huashu-motion | MIT | **Used (idea)** | "Score first, then picture": our SFX are generated from the motion events so hits land on the animation. |
| JuneYaooo/rea-video | Apache-2.0 | Optional | Reverse-engineers a reference video into shots (VIDEO.md). Our 8 DNA files already did this for the references; use rea-video when a client brings a new reference. |
| DanielSWolf/rhubarb-lip-sync | MIT | Not used now | Only needed for an animated mascot/avatar. No talking-head use. |
| xinntao/Real-ESRGAN | BSD-3 | Optional | Upscale low-res or heavily zoomed (> 1.5×) segments. CPU is very slow; use the ncnn-vulkan build on a GPU Mac/PC before `build`. Our zooms stay ≤ 1.3× so it is not in the default path. |
| elvarofficial/teardown | MIT | Optional B-roll | Builds three.js machine simulators + film. For "how X works" topics, render a clip and insert. |
| annnguyentt/anatomy-reveal-skill | MIT | Optional B-roll | Exploded-view object films (needs ImageMagick 7). Same use as Teardown. |
| img2threejs/img2threejs | Apache-2.0 | Optional B-roll | Photo → three.js model; textured GLB path uses paid generators. |
| sparkjsdev/spark | MIT | Optional B-roll | Gaussian-splat camera fly-throughs; needs a splat file and WebGL. |
| alexgreensh/anidoodle | Apache-2.0 | Reference | Doodle styles; our `underline`/`circle`/`arrow` borrow the hand-drawn wobble idea (original code). |
| openfilm/openfilm | MIT | Not used | Full AI video agent; overlaps the whole skill. |

## Batch 2: workflow repos (10)
| Repo | Licence | Verdict | How it shows up here |
|---|---|---|---|
| matt-j-penny/rough-cut | **none published** (all rights reserved) | **Idea only** | `motion roughcut`: our own code — dead air ≥ 0.4 s with 0.12 s pad, fillers, false starts, `cuts.md` for veto. |
| matt-j-penny/free-b-roll | **none published** | Idea only, **YouTube path rejected** | Pexels/Pixabay/Unsplash have their own licences and need API keys; record source + licence per clip. Pulling YouTube with yt-dlp breaks YouTube's ToS and the footage is usually copyrighted: never use it for client or monetised work. |
| matt-j-penny/motion-graphics | **none published** | Idea only | Routing table: `repo-router` section below. |
| matt-j-penny/storyboard | **none published** | Idea only | `motion board`: key-frame contact sheet for Accept/Revise before the full render. |
| heygen-com/hyperframes | Apache-2.0 | Optional | HTML→MP4 framework + "remake a video". Same architecture as our renderer; use when a client wants their own HTML compositions. |
| getopenscreen/openscreen | MIT | Optional (recording) | Desktop screen recorder with auto-zoom. Record with it; our `punch-in` with `focus` reproduces auto-zoom in the edit (AI Tool Demo). |
| WangWilly/gaze-correction-cam | BSD-style | Not used | 2019 TensorFlow-1 live-webcam tool; unmaintained and not file-based. |
| PeterL1n/RobustVideoMatting | **GPL-3.0** | **Used as external model** | `motion matte` runs the RVM ONNX model (user downloads it) through onnxruntime; only our wrapper ships. Enables text behind the speaker. Measured ≈ 10 fps on CPU at 540 px. |
| hkchengrex/MMAudio | code MIT, **weights CC-BY-NC 4.0** | Not for client work | Non-commercial weights + GPU. Our procedural SFX (`sfx.py`) cover hits/whooshes; drop licensed CC0 samples in to upgrade. |
| ace-step/ACE-Step-1.5 | MIT | Optional | Local music generation; GPU recommended, CPU very slow. If installed, render a bed and set it as music; otherwise the engine's procedural bed. |

## Repo router (which tool for which motion-graphic ask)
- Caption, title, number, chart, highlight, panel, logo → built-in `motion.js` elements (fast, deterministic).
- Maths/diagram explainer longer than 3 s → Manim or Motion Canvas clip, inserted as a shot.
- "How does this machine/object work" → Teardown or Anatomy Reveal film, inserted as B-roll.
- Product photo to 3D spin → img2threejs / Spark (needs WebGL; check render time first).
- Particle-heavy hero moment → `burst`/`ring`; three.quarks only when 3D depth is the point.
- Text behind the speaker → `motion matte` + `"behind": true`.
- Low-res or > 1.5× zoom → Real-ESRGAN pre-pass.

Motion libraries whose rendered clips can be placed on a reel (Opus Motion Library, libraries.dev) are covered in [libraries.md](libraries.md).

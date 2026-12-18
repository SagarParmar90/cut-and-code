# Motion pass (v3): camera, animated captions, motion graphics, SFX, editor

The v2 engine cut correctly but looked flat: near-zero zooms (1.00→1.01), static captions, cards that only appeared.
The motion pass sits on top of the built reel and fixes that. Everything is local, headless and deterministic.

```
raw.mp4 ─ motion reframe ─▶ reframed.mp4 ─┐
raw words ─ motion roughcut ─▶ edit.json + words.json (output timeline)
                         motion plan --camera ─▶ edit.json (eased moves) + motion.json (captions, transitions)
                         art-direct motion.json (see catalogue) ─ motion lint
cc.py build ─▶ work/P/source.mp4 ─ motion board (stills) ─ motion render (preview) ─ motion editor (Figma-style)
                                                         └ motion render --approved-revision (final, 1080p)
```

## Commands (`$PY $CC motion …`)
| Command | What it does |
|---|---|
| `reframe IN OUT [--prefer speaker\|largest\|left\|right]` | 16:9 → 9:16 that follows the active speaker's face, locks the frame and only re-centres with a short eased move. Detects split-screen two-shots and keeps the crop inside the speaker's panel. Adds 200 px headroom. |
| `roughcut --words raw_words.json --out cut/` | Transcript-first rough cut: removes dead air ≥ 0.4 s (keeps 0.12 s pad), fillers (um/uh/hm), false starts and short restarts. Writes `edit.json`, output-timeline `words.json`, and `cuts.md` listing every removal for a human veto. |
| `plan --style ID --words W --edit E --out motion.json [--camera] [--hero a,b] [--title "line\|big line"] [--brand brand.json]` | Style profile → captions, card transitions, finish. `--camera` writes eased moves on every talking shot (alternating tight/wide jump cuts, micro-segments hold). Card placeholders carry a `todo` that lint refuses until you art-direct them. |
| `lint --motion M --edit E` | Refuses: unresolved TODOs, fades as entrances, text outside the safe zone, captions without word timings, talking shots > 1.2 s with no camera move. |
| `board P --motion M --out board.jpg` | Storyboard contact sheet (key frames with overlay) before the full render. |
| `render P --motion M [--width 540]` | Preview. Overlay frames come from `web/motion.js` stepped in headless Chrome, composited on the built reel with SFX, grain and vignette. `--approved-revision HASH` renders the final 1080p export. |
| `matte IN OUT --model rvm_mobilenetv3_fp32.onnx` | Person matte (RVM, GPL-3.0 model downloaded separately) so elements with `"behind": true` sit behind the speaker. Run it on `work/P/source.mp4`, set top-level `"matte"` in motion.json. |
| `editor P --motion M` | Local Figma-style editor (127.0.0.1 + token): layers, inspector, timeline with draggable bars, live canvas that runs the same `motion.js`, brand panel (accent, text colour, fonts, logo upload), word-level caption edits, Render preview, Export final (needs the approval tick). Handoff writes `Open-Editor.command`. |

## Camera moves (edit.json shot `move`)
`{"type": "settle|punch-in|push-in|pull-out|drift|hold", "amount": 0.14, "at": 0.0, "dur": 0.35, "from": 1.2, "focus": [540, 820], "ease": "snapSettle"}` — a list runs in order.
- **settle**: fast decelerating punch (0.4 s) then a slow creep, so the frame is never dead. Use on hook words and new thoughts.
- **punch-in** at a stressed word (`at` = word time − shot start), 0.06–0.10 amount. **push-in** slow (silk ease) through an explanation. **pull-out** before a release or at the end.
- `from` starts the shot tighter: alternating `from` between shots makes jump cuts read as intentional.
- Fast moves get a 180° shutter blend (motion blur). Cubic resampling. Focus = face position in output px.

## Element catalogue (motion.json `elements`)
Every element: `t:[in,out]`, `in`, `out`, optional `inDur`, `outDur`, `sfx`, `behind`.
`in`: rise, mask-up, pop-oversize, slide-l, slide-r, blur-in, drop, draw, cut. `out`: accel-up, accel-down, shrink, mask-down, slide-out-l/r, blur-out, undraw, cut.

| type | Use when the speaker… | Key fields |
|---|---|---|
| `title` | opens with a hook / names the idea | `lines[{text,font,size,accent}]`, per-word masked rise |
| `text` | stresses one phrase | `text,font,size,color,x,y,maxW` (auto-fits) |
| `stat` | says a number | `from,to,prefix,suffix,decimals,label,count` (round for claims, un-round for data) |
| `grid` | counts repetitions ("20 times") | `n,cols,size,gap,stagger` |
| `bars` | describes growth / compounding / comparison | `values[]`, last bar highlighted with a late lean |
| `underline`, `circle`, `arrow` | points at a word or a change | hand-drawn draw-on, `out:"undraw"` |
| `burst`, `ring`, `glow` | lands a payoff | seeded particles (three.quarks-style params), ripple rings, light pulse |
| `wipe` | moves footage → card | liquid front, `dir:up|down` |
| `box` | needs a panel (chapter frame, hide burned-in text) | `x,y,w,h,color,edge` |
| `lower` | introduces a person | `title,sub` |
| `image` | shows a logo, screenshot, product | `src` (relative to motion.json), `fit`, `radius`, `push` (Ken Burns) |

Captions (`captions`): word-by-word, words land from oversize with a blur and settle, the active word gets a small punch (`activePunch`), hero words switch to `heroFont`/accent (optional `heroBox` highlighter), chunks exit by accelerating away before the next chunk. `chunk`, `gap`, `y`, `yAt:[[t0,t1,y]]`, `skip:[[t0,t1]]` (card windows), `upper`, `stroke`, `activeColor`.

## Motion rules (from LottieFiles motion-design-skill, motionmaxxing, GSAP skills)
1. Land decelerates (softLand / snapSettle), leave accelerates (accelExit). Median move ≈ 10 frames; text entries 6–12 f.
2. Arrive from oversize or by moving/unmasking; nothing grows from zero; fades are not entrances.
3. Overshoot is rare and late (`leanOver`, < 9 %): at most one visible spring per reel.
4. Emphasis is spent, not spread: ≤ 1 hero word per ~4 s, one lit thing per frame.
5. No dead frame: a held talking shot still drifts or creeps; cards keep a living element.
6. Every element has an in AND an out. A hard-cut out is fine only on a picture cut.
7. Show it, then say it: a card must *show* the line (count, grow, point), not repeat it as text.
8. Words move at speech rhythm: captions are always driven by word timings (hard rule).

## Brand kit (`--brand brand.json`)
`{"accent":"#FF5A1F","ink":"#FFFFFF","card":"#0E0E10","captionFont":"Strong","heroFont":"Italic","logo":"assets/logo.png"}` — overrides the style palette; the editor's Brand panel edits the same fields live. Fonts available: Strong, Poster, Book, Italic (bundled, OFL).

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
| `reframe IN OUT [--prefer speaker\|largest\|left\|right]` | 16:9 → 9:16 that follows the active speaker's face, locks the frame and only re-centres with a short eased move. Detects split-screen two-shots and keeps the crop inside the speaker's panel. `--headroom auto` adds room on top only when the picture is already black there. Vertical input is only resized. |
| `prep --video RAW --words SRT --out prep/ [--gap 0.3]` | **Step 1 of every edit.** Times each word from the sound (the `.srt` is spelling only), cuts pauses, fillers and false starts at the real edge of the voice, crops wide footage. Writes `clean.mp4`, `words.json`, `joins.json`, `cuts.md`, `sync.json`. |
| `storyboard --words W --joins J --out prep/ [--share 0.5]` | **Step 2.** Scenes of 2 to 5 s, about half `graphic`. Fill in `title` and `shows`, then run it again to refresh `edit.json`. An existing storyboard is kept. |
| `sync P` | Listens to the built reel and compares it with the captions. Exit 1 when they disagree. |
| `roughcut --words raw_words.json --out cut/` | Transcript-first rough cut: removes dead air ≥ 0.4 s (keeps 0.12 s pad), fillers (um/uh/hm), false starts and short restarts. Writes `edit.json`, output-timeline `words.json`, and `cuts.md` listing every removal for a human veto. |
| `plan --style ID --words W --edit E --out motion.json [--camera] [--hero a,b] [--title "line\|big line"] [--brand brand.json]` | Style profile → captions, card transitions, finish. `--camera` writes eased moves on every talking shot (alternating tight/wide jump cuts, micro-segments hold). Card placeholders carry a `todo` that lint refuses until you art-direct them. |
| `lint --motion M --edit E [--video source.mp4]` | The craft gate. Refuses: a reel that is only a title and captions, more than 7 s of captions alone, guessed key words, elements without `why`, unknown types and missing fields, elements that cover each other, the captions or (with `--video`) the face, words shown twice, TODOs, fades, words drawn outside the safe zone (y 220 to 1520, 180 behind the head, 40 px from the sides, measured with movement, rotation and shadow), captions whose `y` is outside 900 to 1520, talking shots > 1.2 s with no camera move. |
| `qc PROJECT [--video F] [--preview] [--language hi]` | The last gate, on the finished file. Eight checks, each PASS, FAIL or NOT CHECKED: duration, format, black frames, loudness, caption sync, sound offset, safe zones, face coverage. Writes `qc.md` and `qc.json` in the project. Exit 0: all passed, 1: something failed, 2: something was not checked. |
| `board P --motion M --out board.jpg` | Storyboard contact sheet (key frames with overlay) before the full render. |
| `render P --motion M [--width 540] [--sfx-peak -22]` | Preview. `--sfx-peak` sets the [sound level](sounds.md#how-loud). When only sound changed, the picture is reused and it takes seconds. Overlay frames come from `web/motion.js` stepped in headless Chrome, composited on the built reel with SFX, grain and vignette. `--approved-revision HASH` renders the final 1080p export. |
| `matte IN OUT [--model rvm_mobilenetv3_fp32.onnx]` | Person cut-out so elements with `"behind": true` sit behind the speaker. Works out of the box with a small bundled model. The optional RVM model (GPL-3.0, separate download) gives finer hair. Run it on `work/P/source.mp4`, set top-level `"matte"` in motion.json. |
| `editor P --motion M` | The Studio (127.0.0.1 + token): library, layers, live stage, plan as JSON, activity log, motion curve and presets, project colours, tracks with cuts, captions, sound and voice. Plays changes agents make to motion.json layer by layer, each agent with its own cursor (`Live` turns this off, any click or key skips ahead). `Replay build` rebuilds the finished edit from nothing. `Check` runs the craft gate. Re-skin it in `scripts/motion/web/studio-tokens.css`. |
| `sounds [--build cuts.json --library DIR]` | Lists the sound pack, or rebuilds it from the owner's library ([sounds](sounds.md)). |
| `layer P add JSON \| set N JSON \| remove N \| list [--by NAME]` | Changes ONE layer of `work/P/motion.json` safely, even with several agents at once, and logs who did it. An open Studio shows it live: the agent's cursor, the layer landing, the moment playing. JSON may be a file name, or `-` for stdin. |
| `note P "text" --by NAME [--at 3.2]` | Adds a line to the Studio activity log and shows it on that agent's cursor. |

## Camera moves (edit.json shot `move`)
`{"type": "settle|punch-in|push-in|pull-out|drift|hold", "amount": 0.14, "at": 0.0, "dur": 0.35, "from": 1.2, "focus": [540, 820], "ease": "snapSettle"}` — a list runs in order.
- **settle**: fast decelerating punch (0.4 s) then a slow creep, so the frame is never dead. Use on hook words and new thoughts.
- **punch-in** at a stressed word (`at` = word time − shot start), 0.06–0.10 amount. **push-in** slow (silk ease) through an explanation. **pull-out** before a release or at the end.
- `from` starts the shot tighter: alternating `from` between shots makes jump cuts read as intentional.
- Fast moves get a 180° shutter blend (motion blur). Cubic resampling. Focus = face position in output px.

## Speaker card (edit.json shot `layout`)
`{"card": [60, 250, 960, 560], "focus": [540, 560], "tight": 0.86, "canvas": "#0B0B0C", "border": "#d4f542", "radius": 48, "in": 0.45, "out": 0.3}`: the take shrinks into a rounded card and the graphic gets the rest of the frame. `in: 0` starts as a card (use it when the shot before was one too), `out` grows back to full frame before the cut, `tight` below 1 crops closer to the face, `dots: false` removes the canvas grid. Does not combine with a `matte` or `key` in edit.json.

## Element catalogue (motion.json `elements`)
Every element: `t:[in,out]`, `in`, `out`, `why`, optional `inDur`, `outDur`, `inEase`, `sfx`, `behind`, `rot`, and for text, stat, bars, image, clip and cards also `scale` and `opacity`. `over: true` allows a deliberate overlap.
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
| `steps` | lists jobs or stages | `title,items[{label,at,done}]`, ticks each one |
| `prompt` | quotes what they typed | `title,lines[{text,at,cps}],send` |
| `filecard` | exports, delivers, downloads | `name,sub,ext,bar:[t0,t1],badge` |
| `clip` | talks about something that was filmed | `src` (your own B-roll), `from`, `x,y,w,h,radius` |
| `image` | shows a logo, screenshot, product | `src` (relative to motion.json), `fit`, `radius`, `push` (Ken Burns) |
| `equal` | says X is Y | `a,b,at:[ta,tb],y,gap,size`, `on: light` on a light ground |
| `crowd` | says everybody is or becomes the same | `cols,rows,y,same` (time they turn equal) |
| `absorb` | says many things go into one | `words[],label,x,y,radius,full` (time it is full), `n` |
| `bell` | talks about odds, averages, what is usual | `y,rows,fill,mean` (time the middle lights),`label` |
| `rank` | says who is first or last | `items[{label,at,strike,lit}],y,size,row` |
| `sheet` | talks about a text or document | `title,rows,write,mark,stamp,stampAt,x,y,w,h` |
| `giant` | lands one word that matters | `text` (`one\|line` splits it round the head), `small`, `color: brand\|accent\|chalk\|ink`, `order: lr\|scatter`, `handles`, `out: suck\|hold`; use `behind: true` |
| `field` | needs a poster moment | `color`, `pattern: grid\|mesh\|checker\|none`, `in: blocks\|cut`; behind the speaker, or **without `behind` it covers the speaker: a pure motion graphic scene** (captions stay on top) |
| `look` | flash, cut-out, calm the room | `kind: mono\|halftone\|invert\|blur\|dim\|silhouette`, `on: all\|person\|room`, `pulses`, `ramp`, `rim` |
| `cutzoom` | changes thought at a cut | `kind: zoom\|whip`, `at` (the cut), `amount`, `flash` |
| `halo`, `pills` | lists things | ring behind the speaker; `items[{label,at,icon}]`, icons bolt, scissors, rocket, code |
| `streak`, `halftone`, `pixels` | builds to a reveal | light strands that burst into dots; dot ring; pixel blocks |
| `tag`, `icon`, `logo`, `endcard` | names, signs off | brand label, icon, mark; `word,line,handle` |

`prompt`, `steps`, `filecard` and cards accept `beam: true` (light running round the border). A `clip` may be a transparent video, see [libraries](libraries.md). More than three flashes in one second is refused.

**Two-tier captions** (house look): `"preset": "lockup"` sets small words around one big word per group. `hero` words glow, `glow` sets how much, `breaks: [t]` stops a group from running across a cut.

Captions (`captions`): word-by-word, words land from oversize with a blur and settle, the active word gets a small punch (`activePunch`), hero words switch to `heroFont`/accent (optional `heroBox` highlighter), chunks exit by accelerating away before the next chunk. `chunk`, `gap`, `y`, `yAt:[[t0,t1,y]]`, `skip:[[t0,t1]]` (card windows), `behind: true` or `behind:[[t0,t1]]` (caption groups that start in a window sit behind the speaker: needs the matte. Give those groups their own look with `behindStyle: {"size": 230, "chunk": 1, "y": 420, "maxW": 1040, "stroke": 0}`; keep `y` near the top of the head so most of each word stays readable), `upper`, `stroke`, `activeColor`.

## Motion rules (from LottieFiles motion-design-skill, motionmaxxing, GSAP skills)
1. Land decelerates (softLand / snapSettle), leave accelerates (accelExit). Median move ≈ 10 frames; text entries 6–12 f.
2. Arrive from oversize or by moving/unmasking; nothing grows from zero; fades are not entrances.
3. Overshoot is rare and late (`leanOver`, < 9 %): at most one visible spring per reel.
4. Emphasis is spent, not spread: ≤ 1 hero word per ~4 s, one lit thing per frame.
5. No dead frame: a held talking shot still drifts or creeps; cards keep a living element.
6. Every element has an in AND an out. A hard-cut out is fine only on a picture cut.
7. Show it, then say it: a card must *show* the line (count, grow, point), not repeat it as text.
8. Captions follow the word timings from `motion prep` (SKILL.md rule 1).

## Brand kit (`--brand brand.json`)
`{"accent":"#FF5A1F","ink":"#FFFFFF","card":"#0E0E10","captionFont":"Strong","heroFont":"Italic","logo":"assets/logo.png"}` — overrides the style palette; the editor's Brand panel edits the same fields live. `titleFont` sets the big title line. Fonts (bundled, OFL): Strong, Poster, Book, Italic, SerifItalic, Syne, SyneLight, Grotesk, GroteskLight, GroteskBold, GroteskLabel. Hindi and Gujarati letters are covered in every font.

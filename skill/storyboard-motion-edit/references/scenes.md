# Drawing the scenes

`scenes.js` is a normal web page drawn one frame at a time. `draw(f, a)` is called for every frame and must give the same picture each time for the same frame.

**Never use** CSS transitions or animations, `setTimeout`, `Date.now()`, `Math.random()`, `<video>` or links to the internet. Work everything out from `f.t`, `f.u` and spoken words. Use `a.rnd()` only inside `setup`.

## Shape of the file
```js
export const css = `.tile{background:var(--accent);color:var(--ink);border-radius:36px;display:grid;place-content:center;font-size:150px}`;
export const layers = {
  back:  `<div class="sc" data-p="2" style="background:var(--bg)"></div>`,
  mid:   `<div class="sc" data-p="1"><div class="ab accent" id="two" style="left:0;width:1080px;top:40px;text-align:center;font:900 1080px/1 var(--display)">2</div></div>`,
  front: `<div class="sc" data-p="2"><div class="ab tile" id="label" style="left:110px;top:210px;width:860px;height:250px">Utility</div></div>`,
};
export async function setup(a) {}
export function draw(f, a) {
  const { tr, op, pg, eo, sp1, word, presenter } = a, t0 = f.t - f.u;
  switch (f.no) {
    case 1:
      presenter(f, { zoom: 1 + .012 * f.u });
      tr('two', `translateY(${(1 - eo(pg(f.u, .2, .3))) * 500}px) scale(${.6 + .4 * sp1(f.u, .25, 2, 6)})`);
      break;
    case 2: {
      presenter(f);
      const at = word(1, 'utility') - t0;      // word(panel counted from 0, word, 0 = first time)
      tr('label', `scale(${sp1(f.u, at - .05)})`);
      break;
    }
    default: a.basic(f);
  }
}
```
`class="sc" data-p="3 4"` shows a block only in panels 3 and 4. `class="ab"` is absolute position. Layer order from the back: `back`, speaker, `mid`, cut-out speaker, `front`, small window, captions, grain. So `mid` plus `"matte": true` puts things **behind the head**. Do not use these ids: st, back, sp, mid, cut, front, pip, cap, grain, fl.

## What you get
| In `f` | Meaning |
|---|---|
| `no`, `p` | panel number; the same counted from 0 |
| `t`, `u`, `D` | seconds in the video; seconds in this panel; panel length |

| In `a` | Meaning |
|---|---|
| `presenter(f,{zoom})` | draws the speaker the way the plan says, framed on the face found in this panel |
| `pip(f,{x,y})` | the small window, at a place you choose |
| `basic(f)` | speaker plus a headline; stand-in only |
| `word(p,'text',n)` | when a word is spoken, in seconds of the video |
| `tr(id,transform)`, `op(id,0..1)`, `$(id)` | move, fade, find |
| `pg(t,start,length)` | progress 0 to 1 |
| `eo`, `io`, `bk` | ease out, ease both ways, overshoot; they take progress |
| `sp1(t,start,speed,damping)` | springy pop from 0 to 1 |
| `lp(a,b,k)`, `cl(x,min,max)` | mix, limit |
| `VW`, `VH`, `U` | output size; `U` is 1 on a 1080-wide frame, so multiply sizes by it in other shapes |
| `C`, `svgbg(colour,freq,seed,depth)` | brand colours; a plaster or wall texture |
| `LAY[p]` | where the speaker is: `chin`, `top`, `cap` (caption centre) in output pixels |
| `spk(im,mt,{s,x,y,top,dx},mode)` | free speaker framing for special shots |

Colours: `var(--accent)`, `--hot`, `--text`, `--ink`, `--bg`. Fonts: `var(--display)`, `var(--serif)`. Pictures: `/project/media/name.jpg`. Classes: `.glass`, `.accent`.

## Space (9:16, 1080 x 1920)
- `full`: graphics at y 80 to 560 (or behind the head). Captions sit under the chin.
- `card`: graphics at y 100 to 960. The speaker card starts at y 1018. On tight phone shots the captions move just above the card (`a.LAY[p].cap` tells you where), so end graphics at y 860.
- `pip`: the window is at x 50, y 1131, 250 x 330. Captions are near y 1550.
- Keep text 60 px from the sides. Keep the bottom 300 px free of important things; the app's buttons cover it.

## Good motion
- The move lands **on** the word: start it 0.05 to 0.1 s early.
- In fast (0.25 to 0.5 s) with `eo`, `bk` or `sp1`, then a slow drift so nothing is ever frozen.
- One main move at a time. Dim the old thing when the new thing arrives.
- Labels 46 px or bigger, headlines 90 px or bigger on a 1080 frame.
- Carry something across cuts (an object, a background, a direction) so panels feel connected.
- Real materials beat flat boxes: shadows, glass, frames, texture, light.

## 3D
`import * as T from 'three'` works in `scenes.js` (also `three/addons/...`). Draw on your own canvas in `back` and render inside `draw`. Ready-made glass calculator:
```js
import { makeCalculator } from '/assets/glass-calculator.js';
// back: `<canvas class="sc" data-p="4" id="gl"></canvas>`
let calc; export async function setup(a) { calc = await makeCalculator(a, a.$('gl')); }
// draw: calc(f.t, { x: 0, y: 0, s: .9, rx: -.16, ry: .26, press: [['5', word(3, '5')]], txt: '5' });
```
Use `preserveDrawingBuffer: true`. Strong reflections wash out the text, so keep `envMapIntensity` under .5.

## Learn from a finished one
[examples/mona-lisa/scenes.js](../examples/mona-lisa/scenes.js) has 12 finished panels: number behind the head, flipping label, glass code window, calculator, stamp, two editors at work, paired cards, framed painting, swinging price tag, printer, ageing cracks, threads and falling letters. Open the part you need. Take the technique, and draw new pictures for the new script.

## When it stops
- "the word ... is not spoken in panel": the message lists the words that are. `p` counts from 0 in `word()`.
- "no element with id": the id is missing in `layers`.
- "file not found": the picture is not in `media/`.
- Caption over a face: set `captionY` for that panel, or lower `zoom`.

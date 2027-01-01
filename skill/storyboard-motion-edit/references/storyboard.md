# Designing the storyboard

## Turn each line into one picture
Ask: **what would a viewer draw to explain this sentence?** Show that thing, not a decoration.
- A number: make it huge, or count it up.
- A comparison: two things side by side, one changes.
- An example: show the real object (calculator, painting, phone) doing what the words say.
- A process: the object moves through the steps.
- An abstract idea: a physical metaphor ("held up by stories" became threads holding a painting).
- A strong opinion or emotion: the speaker, full screen.

Panels 1 and 2 are the hook. Something surprising must move in the first second.

## Choose where the speaker is (`presenter`)
| Value | Use it for | Space for graphics |
|---|---|---|
| `full` | hook, opinion, ending | above the head, or behind it with `"matte": true` |
| `card` | explaining something | top half |
| `pip` | a demo where the face still helps | almost all |
| `none` | a full-screen picture moment | all |

Never use the same value more than twice in a row. Aim for about half the time with big graphics and half with the speaker. A voice-only project uses `none` everywhere, so change the background, the scale and the direction of movement instead.

## Panel fields in plan.json
```json
{
 "line": "Like you do 5 plus 5 on a calculator...",
 "cuts": [[13.4, 16.2], [16.36, 17.12]],
 "presenter": "pip",
 "matte": false,
 "onscreen": "5 + 5 = 10",
 "first": "Close on the calculator, keys press as spoken.",
 "then": "10 jumps out big with a flash."
}
```
Optional: `"flash": true` (light burst on the cut, at most every third panel), `"punch": false` (no zoom on the cut), `"captions": false`, `"captionY": 1480` (caption centre in output pixels; leave it out and it goes under the chin). At the top level, `"keywords": ["calculator", "10"]` makes those words bigger and coloured in the captions.

`first` and `then` are for the user: plain words, one movement each. They are what gets approved.

## Draw the sketch
`sketches.js` returns one SVG string per panel, in order. Canvas is `w` x `h` (270 x 480 for 9:16, 480 x 270 for 16:9). Helpers: `text(x,y,size,words)`, `rect(x,y,w,h,radius,fill)`, `line(path)`, `arrow(x1,y1,x2,y2)`, `speaker(x,y,scale)`, `window(x,y)`, `tag(x,y,words)`, `calculator(x,y,scale,display)`, `card(x,y,w,h,words)`, `accent`.
```js
module.exports = ({ text, rect, arrow, speaker, accent }) => [
  text(135, 250, 290, '2', 'middle', `style="fill:${accent}"`) + speaker(135, 300, 1.35) + arrow(135, 150, 135, 28),
  null, // automatic sketch
];
```
Rough is right. Keep words inside the frame, put red arrows only where something moves, and place the speaker where they will really be. Twelve finished sketches: [examples/mona-lisa/sketches.js](../examples/mona-lisa/sketches.js).

## Pace
2 to 5 seconds a panel. 45 seconds is 10 to 14 panels. Trim pauses, but keep a short breath (about 0.3 s) after a punchline.

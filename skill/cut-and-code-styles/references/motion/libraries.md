# Motion libraries: render a clip, place it on the video

Any tool that exports a transparent video works. Export **WebM VP9 with alpha** (or ProRes 4444), 1080×1920, put it in the project folder, and place it:

```json
{"type": "clip", "src": "arcs.webm", "t": [6.6, 8.0], "x": 0, "y": 0, "w": 1080, "h": 1920, "push": 0, "behind": true, "in": "cut", "out": "cut", "why": "energy while the tool is named"}
```
`behind: true` puts it between the room and the speaker. `blend: "screen"` suits light effects. For opaque B-roll use `edge: "wave"` (glowing wavy lower edge) or `border: true`.

## Opus Motion Library
https://github.com/GovinduSasanka/opus-motion-library, MIT (© 2026 Govindu Sasanka). Tested with `electric-arcs`:
```sh
git clone https://github.com/GovinduSasanka/opus-motion-library && cd opus-motion-library && npm install
node cli/mgl.mjs export electric-arcs --as webm-alpha --format portrait --frames 45 --concurrency 4 \
  --props '{"color":"#ffffff","glowColor":"#D4F542","background":"transparent","showSubject":false}' --out arcs.webm
```
It renders with **Remotion**, which has its own licence: free for individuals and companies of up to 3 people, paid above that (https://www.remotion.dev/docs/license). So it stays an optional download on the user's computer and is not part of this skill. Rendering needs access to Google Fonts and, the first time, Remotion's browser download.

## libraries.dev
https://libraries.dev: nine React effects for websites (border beam, thinking orbs, gooey, voice, distortion waves, liquid metal and others). The packages are MIT; the studio and presets are paid. They draw in a web page, not to video. The light-running border on our cards (`beam`) was written from scratch for this skill.

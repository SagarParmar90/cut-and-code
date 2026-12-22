# Sounds

Every sound effect comes from the pack in `assets/sfx`: short cuts from the owner's own library, trimmed, levelled per kind and stored with the time of their loudest moment, so a whoosh peaks on the movement and a riser peaks on the burst. `cc.py motion sounds` lists each file, its original name and the shop its name points to.

**Never use generated effects in the Cut & Code look.** If a copy of the skill has no pack, that look renders without effects and says so. The other styles then use plain generated stand-ins.

| Kind | Fires on |
|---|---|
| `whoosh`, `swish` | words, cards, underlines, the halo |
| `whoosh-big`, `whip` | cut moves, poster fields, wipes |
| `pop`, `click` | stressed caption words, pills, ticks, labels |
| `tick` | typing in a prompt window |
| `thump` | giant words, punch-ins |
| `riser` | `streak`, peaking at its burst |
| `glitch` | silhouette and invert flashes |
| `impact` | end card, logo |
| `success`, `error` | a finished export, a failure |

Set `"sfx": "kind"` on an element to change its sound, `"sfx": false` to silence it, `"sfxGain": 0.5` to turn it down. Sounds of one kind take turns. Sounds that would peak together are thinned to the strongest.

## How loud
One number sets it: how loud the loudest effect may get in the finished file, in dBFS. The voice is levelled to -14 LUFS first, so the number means the same in every reel.
- **For every reel:** `PEAK` at the top of `scripts/motion/sfx.py`.
- **For one reel:** `"sfxPeak": -28` in motion.json, `render --sfx-peak -28`, or the `Sound effects: Level` slider in the Studio, which you can hear while it plays.

Lower is quieter: -12 is upfront, -22 sits under the voice, -45 is close to silent.

## Rebuild or extend the pack
`cc.py motion sounds --build cuts.json --library "/path/to/Sound Effects"`. The library is only read. `cuts.json` is a list of `{"kind": "whoosh", "src": "Whooshes/file.mp3", "from": 0.2, "to": 0.9, "fadeOut": 0.1}`; the list used for the current pack is in `assets/sfx/cuts.json`.

## Licences
Sound shops usually allow use inside a finished video and forbid passing on the raw files. The audio, `pack.json` and `cuts.json` are therefore git-ignored: they travel in the owner's own zip, not in the public repository. Before giving away or selling the skill, take out every sound whose licence does not allow it.

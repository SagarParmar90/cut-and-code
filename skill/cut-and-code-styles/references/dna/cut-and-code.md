# Cut & Code house look (`cut-and-code`): the default

For talking-head videos and Cut & Code's own content. Based on the owner's brand board and four reference reels they picked for text animation, captions, easing, zooms, masking, flashes and graphics. Timings below were read from stills, frame by frame. Nobody listened to the references, so nothing here describes their sound.

## Brand
| | |
|---|---|
| Spark `#D4F542` | the one accent. Hero words, one lit thing at a time |
| Spark 2 `#BFE030`, Spark Dim `#8AAD1A` | only inside the gradient, 135°: Dim, Spark, Spark 2 (`color: "brand"`) |
| Ink `#0D0D0D`, Ink 2 `#1A1A1A` | rooms, cards |
| Chalk `#F0EDE6`, Chalk 2 `#C8C4BB`, Chalk 3 `#8A8880` | text, never pure white |
| Syne 800 | headings, hero words (set 1.5× taller behind the head, because Syne is wide and low) |
| Space Grotesk | body 400, small tier 300 to 500, labels 600 in CAPS with 0.12em tracking |
| Accent numbers | the board says Syne 300. Syne starts at 400, so `SyneLight` is 400 |
| Mark, wordmark, tagline | `logo`, `endcard`: C and angle brackets, CUT.AND.CODE, "Automation win", @cut.and.code |

## The grammar
1. **First half second:** something flashes. A `look` silhouette on the speaker, alternating every 3 frames (`pulses: 2`).
2. **The word lives behind the head.** `giant`, one word, arriving letter by letter from a blur (2 to 3 frames apart). A small light line above it (`small`). Long word: split it round the head with `one|line`. Black on Spark, or the gradient on the room.
3. **It leaves the way it came.** `out: "suck"` pulls it back into the speaker in about 5 frames.
4. **Captions are two tiers** (`preset: "lockup"`): small chalk words, one big Syne word that glows when it is a stressed one. Words land from below and overshoot over 8 or 9 frames.
5. **Cuts hide inside a move.** `cutzoom` starts before the cut and lands after it, about 10 frames, with a Spark light sweep. `kind: "whip"` for a change of subject.
6. **One poster moment.** `field` in Spark plus `look` halftone on the person. Once per 20 seconds, no more.
7. **Lists point at the speaker.** `halo` behind, `look` blur on the room, `pills` appearing on their words.
8. **Energy with a job.** `streak` runs up the speaker and bursts into the reveal. `pixels` break up a word entrance.
9. **End card** over the last 1.6 seconds.

## Rhythm
A new picture every 2 to 3 seconds. Alternate loud (giant, field) and calm (halo, card). Never two loud devices in a row, never more than three flashes in one second (lint refuses it: photosensitive viewers).

## Sound
Only the owner's own library, through `assets/sfx`. See [sounds](../motion/sounds.md). Whooshes peak on the movement, not at its start.

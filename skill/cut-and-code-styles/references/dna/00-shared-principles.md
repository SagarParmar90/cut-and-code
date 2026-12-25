# Shared editing principles (all styles)

Derived from frame-by-frame review of the 8 reference clips (contact sheets at every detected cut, full-res stills, audio energy analysis). Per-style specifics live in `<style-id>.md` and `<style-id>.json`.

## The five rules that separate pro edits from template edits
1. **Text follows the voice, never the timeline.** Every text layer appears on the first frame of the spoken word it represents (±2 frames, never late). Word times come from `motion prep` (the voice), never from guesses. Reference clips reveal words one by one, so the text *is* the speech rhythm.
2. **One idea per screen.** Max 1 hero element + 1 support element. A shot that needs 3 things gets split into 3 shots.
3. **Every motion has a reason.** Shapes grow because a quantity grows, circles converge because two ideas merge, a card slides in because a new source is introduced, a zoom punches in because the speaker stresses a word. If no reason, use Still.
4. **Breathe.** After every dense graphic beat (≥3 layers or a card), return to clean footage for ≥1 shot. Reference edits alternate dense / clean.
5. **Hold the payoff.** The decisive word or number gets the biggest scale and the longest hold (≥ 0.5 s after its last syllable); fast beats come *before* it.

## Text timing
- Word reveal: 4–6 frames at 24 fps (0.17–0.25 s). Blur-in or rise 20–40 px. Never typewriter per letter except where a style says so (Product Pulse typing UI, Creator Vlog Kinetic glitch-letters).
- Layer lifetime: stays until the phrase ends, exits with the cut (no separate exit animation unless the style says so).
- Hold minimum: reading time ≈ 0.12 s/char for ≥2-word chunks; single words ≥ 0.4 s.
- Pre-roll: card/B-roll shots start 2–4 frames *before* the first spoken word on the card so the eye lands before the ear.

## Safe zones (1080×1920 portrait output)
- Side margin 90 px. Top 220 px free (platform header). Bottom 400 px free (caption/UI overlay). Keep captions in y 1050–1500 unless a style says otherwise; hero type may enter y 180–1000.
- Never cover the speaker's eyes/mouth with text. Put text beside or below the face, or behind the subject only when a matte exists.
- Landscape references (16:9) were re-framed: scale the *composition ratios*, not pixel positions.

## B-roll
- B-roll supports a noun, a number, or a claim spoken in the current sentence. It enters on the word, exits at the sentence's end or the next noun.
- Footage B-roll holds 0.8–2.0 s; stills/screens 1.2–3.0 s with a slow push (1.00→1.06).
- Only use supplied or clearly-licensed footage. If no B-roll exists, use a typographic card or UI mock built from the speaker's words instead of invented imagery.

## Cuts
- **Sound and picture cut separately.** Sound: the edit point sits in the silence immediately before the stressed consonant, so no syllable is clipped. Picture: the cut, card or scale change lands on the consonant itself. In `edit.json`, start the new shot on the consonant's frame with no gap in `frames` (a gap cuts the sound too), or put a `punch-in` with `at` on it. Jump cuts on the same shot alternate scale: 100% → 108% → 100% → 115% (never the same scale twice in a row).
- **Pauses are shortened, not erased**, and shorter breaths stay whole. Each stage has its own threshold:

  | Stage | Shortens a pause of | Silence left at the join |
  |---|---|---|
  | `motion prep` (every edit, first) | 0.3 s or more (`--gap`) | up to 0.16 s |
  | `dna plan` (the 8 other styles, after prep) | over 0.6 s (`--tighten`) | 0.16 s |
  | `motion roughcut` (older route, instead of prep) | 0.4 s or more (`--gap`) | 0.24 s (`--pad` 0.12 each side) |

  After prep the 0.6 s stage rarely finds anything left to cut, so 0.3 s is the number that decides the pace. No stage can tell a deliberate pause before a conclusion from dead air: read `prep/cuts.md`, and if one was lost, run prep again with a higher `--gap`.

## SFX (what the references actually do)
Direct isolation of SFX from the mixed track is not possible without stem separation (not run; footage must stay local). Cue types below are **inferred** from transient position (≈40% of card/B-roll entries in Violet, Cobalt and Portfolio carry a 5–10 kHz swish within ±120 ms), picture logic, and the old profiles' REA effect estimates. Treat as strong convention, not ground truth.
- **Whoosh/swish (air band)**: cut *into* a card, B-roll panel, collage, or scale change. 0.2–0.35 s, low level (−24 to −20 dBFS under voice at −17).
- **Pop/click**: a keyword lands, a lozenge/circle appears.
- **Ding/chime**: a number, statistic, checkmark, or "answer" reveal.
- **Impact/thump (sub <120 Hz)**: poster-scale words and hard scale changes, only in the cinematic style.
- **Key clicks**: only when a typing UI is on screen.
- Never stack 2 SFX within 120 ms. No SFX on plain captions. Music bed ducks 4–6 dB under speech.

## Colour & finishing
- Each style owns 3–4 colours. Use them for type/shapes only; do not grade the footage to match unless the style lists a grade.
- Final loudness −16 to −14 LUFS; speech peaks ≤ −1 dBFS.

## Honest gaps (could not be verified)
- Fonts are identified by look (see each file) — exact typefaces unknown; the engine's Strong/Poster/Book/Italic/Serif fonts are the closest substitutes.
- No speech transcript or SFX stems were available; timing numbers for text are from the visible frames only (24–30 fps sampling), not word alignment.

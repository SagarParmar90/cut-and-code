# Editing DNA

- `00-shared-principles.md`: rules every style obeys.
- `<style-id>.md`: human-readable DNA (text, placement, highlights, B-roll, motion graphics, SFX, rhythm, do/don't).
- `<style-id>.json`: the machine-readable subset used by `cc.py dna plan` / `dna lint`.
- `../../assets/dna-evidence/<style-id>/`: timecoded contact sheets (frame at each detected cut, +0.3 s) and `data.json` (cut times, audio events, loud segments) the DNA was derived from.

## Adding or revising a style from a new reference video
1. `python3 scripts/tools/dna_extract.py ref.mp4 evidence/<id>` (cuts, audio events, contact sheets; needs numpy, scipy, opencv).
2. Optional: `scripts/tools/stats.py` (rhythm, palette) and `scripts/tools/sfx.py` (low/high-band transient alignment with cuts). Edit their glob path to your evidence folder.
3. Open every contact sheet and full-resolution stills at text-heavy moments. Fill the same sections as an existing `<style-id>.md`, marking anything unverified.
4. Write `<style-id>.json` (copy a sibling), add the profile in `references/styles/` and an entry in `references/styles/index.json` with tags, best_for, avoid_for, legacy_ids.
5. Test: `cc.py dna plan --style <id> --words sample.json --out /tmp/t && cc.py build ...`

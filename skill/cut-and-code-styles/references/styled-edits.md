# Direct a styled edit

> **Editing DNA comes first.** Before writing any shot, read `references/dna/00-shared-principles.md` and the style's `references/dna/<id>.md`. Generate the speech-timed scaffold with `cc.py dna plan` (see SKILL.md), then use this page for the recipe mechanics of refining it. The `layout`/`headline` shortcut below is for quick fixes only; it does not encode the DNA.

The agent writes the shots. Start produces an empty plan intentionally, so it cannot export guessed copy. Use the selected profile in direction.json. Keep its style field in edit.json. For example, a hypothetical interview that actually contains these words could use this plan.

```json
{
  "title": "The first attempt",
  "style": "podcast-quote-cards",
  "music": false,
  "effects": false,
  "shots": [
    {"frames":[0,56],"layout":"hook","headline":"We tried twice","support":"The first attempt","note":"Keep the face visible."},
    {"frames":[56,104],"layout":"clean","note":"Leave the pause intact."},
    {"frames":[109,174],"layout":"card","headline":"What changed?","adjust":{"headline":{"delay":0.16}}},
    {"frames":[174,260],"layout":"beat","headline":"We listened","support":"The second attempt"}
  ]
}
```

- Use source frames at 24 fps with the end excluded. Keep intervals in increasing order. Gaps cut speech too. One source can drive many different graphics without cutting the voice. Split at phrase boundaries.
- Use hook for a distinctive first frame, beat for an emphasis, card for a pivot and clean for unadorned footage or wholly custom layers. There is no fixed sequence. A card may cover the whole picture. Brand Presenter Glow keeps the picture behind a metric. Give each spoken idea enough time.
- Use a short headline and optional support in the actual language. Check the profile's slot geometry and the readability of the full words. Adjust headline or support with normal layer fields inside adjust. A behind setting needs a tested matte or key. Use extra layers for clean copies of evidence. Inspect a sample of each layout. Avoid obscuring faces and leave the bottom controls clear.
- A shot can override zoom, bg and shade. Explicit layers are above generated layers within the same depth group. A clean shot accepts layers directly. For wide screen evidence, use a real still from the take fit inside a box with the same proportions. Avoid stretching or losing content in a centre crop.
- Override music and effects according to the source mix. The original procedural score follows the profile’s estimated tempo when available, otherwise 120 BPM. Never layer a second bed over existing music. Check speech clarity, entrances and the final syllable.
- The source hash and timestamped observations link the profile to the included sample. REA Video supplied automatic segment starts and mixed audio estimates. Visual review supplied scene descriptions. Type choices, palette and layout coordinates are adaptations to portrait. Exact fonts, asset origins and audio sources are unknown. Verify manually before asserting them.
- After build, project.json owns the live scene layers. style.json records the selected DNA and recipe.json preserves the compact original plan. Reconcile saved manual changes before rebuilding. Never run start again for a simple text revision.

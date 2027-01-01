# Brand and sound

## brand.json
```json
{
 "colors": {"accent": "#f5b92e", "hot": "#ffc83a", "text": "#f8efdc", "caption": "#fff8e8", "ink": "#1b1410", "bg": "#1b0a12", "flash": "#ffe7ae"},
 "fonts": {"display": {"family": "Brand Sans", "files": [{"file": "media/BrandSans-Bold.ttf", "weight": 800}]}},
 "caption": {"size": 92}
}
```
- `accent` marks the important thing, `hot` is the spoken caption word, `ink` is text on the accent colour.
- Add a font file for each weight you have. Without files, Inter Tight and Playfair are used. Hindi and Gujarati letters always fall back to Noto Sans.
- The starter values are placeholders (`"placeholder": true`). Remove that line when the real brand is in, and tell the user as long as it is not.

## cues.json
```json
{
 "voice_lufs": -15,
 "music": null,
 "cues": [
  {"panel": 1, "sound": "thud", "shift": 0.22},
  {"panel": 4, "word": "5", "nth": 2, "sound": "media/key-press.wav", "db": -18},
  {"panel": 4, "word": "10", "sound": "ding", "shift": -0.02},
  {"at": 12.4, "sound": "whoosh", "db": -17}
 ]
}
```
- Time: `panel` alone is its first frame; `panel` and `word` is when the word is spoken (`nth` for a repeated word); `at` is seconds in the finished video. `shift` moves it.
- `sound`: a file, or a built-in draft sound: `whoosh`, `pop`, `key`, `ding`, `thud`, `paper`, `riser`, `crackle`. `pitch` (0.7 to 1.4) varies the built-in ones. `from` and `len` use part of a file.
- `db` is the loudest point. Good values: whoosh -18, pop -19, keys -22, ding -21, thud -15. Anything above -12 is lowered.
- Start a whoosh 0.1 s before the cut. Put a pop or thud exactly where the object lands.

## Where sounds come from
1. The user's own library. Its folder is in `~/.storyboard-motion-edit.json` as `{"sound_library": "/path"}`. If that file is missing, ask where the library is once and save it there. If the library has an `AGENTS.md` or a search script, read and use it. Copy the chosen files into `PROJECT/media/`; never change the library.
2. Built-in draft sounds, and tell the user they are drafts.
3. Downloaded sounds, only if the licence allows it. Write down the source.

## Music
```json
"music": {"file": "media/bed.mp3", "lufs": -32, "licence": "Own track, paid licence from ..."}
```
It loops, sits under the voice and gets quieter while someone speaks. Without a clear licence, leave it out and tell the user.

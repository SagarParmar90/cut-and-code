"""The sound pack in assets/sfx: short, trimmed, level-matched cuts from the owner's own sound library.

pack.json holds one entry per sound: kind, file, `peak` (seconds from the start to the loudest moment, so a whoosh
can be placed with its peak ON the movement), and where it came from. Audio files are never committed to the public
repository because their licences do not allow passing on raw files; the owner's own zip carries them.

  cc.py motion sounds                       list the pack
  cc.py motion sounds --build cuts.json --library "/path/to/library"   rebuild it from a list of cuts
"""
import json, re, subprocess
from functools import lru_cache
from pathlib import Path
import numpy as np
from scipy.io import wavfile

FS = 48000
DIR = Path(__file__).resolve().parents[2] / "assets" / "sfx"
# loudest 10 ms of each kind, in dBFS, so every sound of a kind sits at the same level under the voice
LEVEL = {"whoosh": -17, "swish": -20, "whoosh-big": -13, "whip": -13, "pop": -18, "click": -19, "tick": -29, "thump": -13,
         "impact": -10, "riser": -17, "success": -19, "glitch": -18, "error": -18}
ALIAS = {"click": "pop", "success": "pop", "glitch": "impact", "whip": "whoosh-big", "error": "thump"}  # for packs without the kind


def _loudest(x):
    h = FS // 100; n = max(1, len(x) // h); r = np.sqrt((x[: n * h].reshape(n, h, -1) ** 2).mean((1, 2)))
    return int(r.argmax()) * h + h // 2, float(r.max())


def build(cuts, library, out=DIR):
    """cuts: [{kind, src, from, to, fadeOut?, decay?}] with src relative to the library folder, times in seconds."""
    library, out = Path(library), Path(out); out.mkdir(parents=True, exist_ok=True); rows, count = [], {}
    for c in cuts:
        src = library / c["src"]
        if not src.is_file(): raise SystemExit(f"Sound not found in the library: {c['src']}")
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-ac", "2", "-ar", str(FS), "-f", "f32le", "-"], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)[int(c.get("from", 0) * FS): int(c["to"] * FS) if "to" in c else None].copy()
        if len(x) < FS // 100: raise SystemExit(f"Empty cut: {c['src']}")
        if c.get("decay"): x *= np.exp(-np.arange(len(x)) / FS / c["decay"])[:, None]
        a, b = int(.003 * FS), min(len(x) // 2, int(c.get("fadeOut", .04) * FS))
        x[:a] *= np.linspace(0, 1, a)[:, None]; x[-b:] *= np.linspace(1, 0, b)[:, None] ** 2
        peak, level = _loudest(x); x *= 10 ** (LEVEL[c["kind"]] / 20) / max(level, 1e-6); x *= min(1, .97 / np.abs(x).max())
        count[c["kind"]] = count.get(c["kind"], 0) + 1; name = f"{c['kind']}-{count[c['kind']]}.wav"
        wavfile.write(out / name, FS, (x * 32767).astype(np.int16))
        rows.append({"kind": c["kind"], "file": name, "peak": round(peak / FS, 3), "seconds": round(len(x) / FS, 2), "from": c["src"], "source": source_of(c["src"])})
    (out / "pack.json").write_text(json.dumps({"note": "Licences allow use inside videos. Do not share or sell these files on their own.", "sounds": rows}, indent=1), encoding="utf-8")
    load.cache_clear(); return rows


def source_of(name):
    """Best guess at the shop from the file name. A guess, not a licence check."""
    if "Epidemic Sound" in name or re.search(r"(^|/)ES_", name): return "Epidemic Sound (from the file name)"
    if "hoopr" in name.lower(): return "Hoopr (from the file name)"
    if re.search(r"(^|/)MA_|_source_\d+|^Whip SFX Pack/", name): return "Motion Array (guessed from the file name)"
    return "unknown"


@lru_cache(maxsize=4)
def load(folder=str(DIR)):
    """{kind: [(samples, peak seconds)]}, empty when this copy of the skill carries no sounds."""
    p = Path(folder) / "pack.json"; pack = {}
    if not p.is_file(): return pack
    for s in json.loads(p.read_text(encoding="utf-8"))["sounds"]:
        f = p.parent / s["file"]
        if f.is_file(): pack.setdefault(s["kind"], []).append((wavfile.read(f)[1].astype(np.float64) / 32768, s["peak"]))
    return pack


def pick(pack, kind, turn):
    """The next sound of a kind. Taking turns keeps the same sample from firing twice in a row."""
    row = pack.get(kind) or pack.get(ALIAS.get(kind))
    if not row: return None
    turn[kind] = turn.get(kind, -1) + 1
    return row[turn[kind] % len(row)]

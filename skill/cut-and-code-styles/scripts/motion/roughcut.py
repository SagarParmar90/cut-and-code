"""Transcript-first rough cut (idea from matt-j-penny/rough-cut, which ships without a licence; this is original code).

  cc.py motion roughcut --words raw_words.json --out cut/ [--gap 0.4] [--pad 0.12] [--start S] [--end S]

Input: word timings on the RAW video ([{"w","s","e"}], seconds). Cuts dead air >= gap (keeping pad on each side so
words don't clip) and drops a false start when the speaker restarts the same 3+ words within 10 s (the later take
wins). Writes cut/edit.json (shots in 24 fps raw frames, ready for art direction) and cut/words.json (word timings on
the OUTPUT timeline, for captions) plus cut/cuts.md listing every removal so a human can veto it.
"""
import json, re
from pathlib import Path

from motion.textutil import norm

def drops(words):
    """Fillers and abandoned takes: (keep flag per word, what was dropped and why)."""
    FILL = {"um", "uh", "hm", "hmm", "mm", "er", "erm", "ah"}
    keep = [norm(w["w"]) not in FILL for w in words]; log = [f"filler \"{w['w']}\" at {w['s']:.2f}s" for w in words if norm(w["w"]) in FILL]
    toks = [norm(w["w"]) for w in words]
    from motion.cli import STOP
    # a take that reached the end of its sentence was not abandoned: "X is the most valuable. What is the most likely" is two thoughts
    finished = lambda i, j: any(re.search(r"[.?!।]$", w["w"]) for w in words[i:j])
    # also catch short restarts: 'one of, one way' (same first word within 1.2 s, the earlier fragment <= 2 words)
    for j in range(1, len(words)):
        for i in range(max(0, j - 3), j - 1):
            if toks[i] and toks[i] == toks[j] and toks[i] not in ('i', 'a', 'the', 'you', 'and', 'to') and words[j]['s'] - words[i]['s'] < 1.2 and all(keep[i:j]) and not finished(i, j):
                for k in range(i, j): keep[k] = False
                log.append(f"restart {words[i]['s']:.2f}s: \"{' '.join(x['w'] for x in words[i:j])}\"")
    for j in range(len(words)):
        for i in range(max(0, j - 40), j):
            if words[j]["s"] - words[i]["s"] > 10: continue
            if toks[i:i + 3] == toks[j:j + 3] and len(toks[i:i + 3]) == 3 and all(toks[i:i + 3]) and all(keep[i:j]) and not finished(i, j) and any(t not in STOP for t in toks[i:i + 3]):
                # restart: everything from i up to j is the abandoned take
                for k in range(i, j): keep[k] = False
                log.append(f"false start {words[i]['s']:.2f}-{words[j]['s']:.2f}s: \"{' '.join(x['w'] for x in words[i:j])}\"")
                break
    return keep, log


def run(a):
    from motion.cli import load_words
    words = load_words(a.words)
    if a.start: words = [w for w in words if w["s"] >= float(a.start)]
    if a.end: words = [w for w in words if w["e"] <= float(a.end)]
    gap, pad = float(a.gap), float(a.pad)
    keep, log = drops(words)
    kept = [w for w, k in zip(words, keep) if k]
    segs = []
    for w in kept:
        if segs and w["s"] - segs[-1]["e"] < gap and w["s"] >= segs[-1]["e"] - 1e-3: segs[-1]["e"] = w["e"]; segs[-1]["w"].append(w)
        else:
            if segs: log.append(f"dead air {segs[-1]['e']:.2f}-{w['s']:.2f}s ({w['s'] - segs[-1]['e']:.2f}s)")
            segs.append({"s": w["s"], "e": w["e"], "w": [w]})
    shots, out_words, t = [], [], 0.0; last = 0
    for sg in segs:
        a0 = max(last, round((sg["s"] - pad) * 24)); b0 = round((sg["e"] + pad) * 24)
        if b0 - a0 < 3: continue
        shots.append({"frames": [a0, b0], "name": sg["w"][0]["w"] + "…", "layers": []}); last = b0
        for w in sg["w"]:
            out_words.append({"w": w["w"], "s": round(t + w["s"] - a0 / 24, 3), "e": round(t + w["e"] - a0 / 24, 3)})
        t += (b0 - a0) / 24
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if not shots: raise ValueError("The rough cut removed everything. Check the word timings before editing.")
    (out / "edit.json").write_text(json.dumps({"title": "Rough cut", "music": False, "effects": True, "tail": 10, "shots": shots}, indent=1))
    (out / "words.json").write_text(json.dumps(out_words, indent=1))
    (out / "cuts.md").write_text("# Rough-cut removals\n\n" + "\n".join("- " + x for x in log) + "\n")
    print(json.dumps({"shots": len(shots), "seconds": round(t, 2), "removed": len(log)}))

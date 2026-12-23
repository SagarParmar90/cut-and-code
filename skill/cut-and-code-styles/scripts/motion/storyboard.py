"""Step 2 of every edit: the storyboard. No layer is made before it exists.

  cc.py motion storyboard --words prep/words.json --joins prep/joins.json --out prep/ [--share 0.5]

Cuts the talk into scenes of 2 to 5 seconds at sentence ends and marks each one `graphic` (a full-frame motion graphic
scene, the speaker is only heard) or `talk` (the speaker, with a camera move). About half the reel is graphic.
Writes storyboard.json (to fill in), storyboard.md (to read) and edit.json (the shots that match it).
`title` and `shows` start empty on purpose: which picture shows the idea is the editor's decision. `motion lint` waits.
"""
import json, re
from pathlib import Path

FPS, LONG, SHORT = 24, 5.0, 2.0


def scenes(words, share=.5, end=None):
    """[{n, t, kind, says, title, shows}] that cover the reel without a hole."""
    if not words: raise ValueError("A storyboard needs the words and their times. Run motion prep first.")
    end = end or words[-1]["e"] + .1; groups, cur = [], []
    for w, nxt in zip(words, words[1:] + [None]):
        cur.append(w)
        if nxt is None or re.search(r"[.?!।]$", w["w"]) or nxt["s"] - w["e"] > .45: groups.append(cur); cur = []
    span = lambda g: g[-1]["e"] - g[0]["s"]; i = 0
    while i < len(groups):  # too short to read: join the neighbour that stays shortest
        if span(groups[i]) >= SHORT or len(groups) == 1: i += 1; continue
        near = [j for j in (i - 1, i + 1) if 0 <= j < len(groups)]; j = min(near, key=lambda j: span(groups[j])); a, b = sorted((i, j))
        if groups[b][-1]["e"] - groups[a][0]["s"] > LONG + .8: i += 1; continue
        groups[a:b + 1] = [groups[a] + groups[b]]; i = max(0, a - 1)
    out = []
    for g in groups:  # too long to hold: split at the best word near the middle, a comma first
        todo = [g]
        while todo:
            h = todo.pop(0)
            if span(h) <= LONG or len(h) < 4: out.append(h); continue
            mid = (h[0]["s"] + h[-1]["e"]) / 2; k = min(range(1, len(h)), key=lambda k: abs(h[k]["s"] - mid) - .6 * h[k - 1]["w"].endswith(",") - min(.6, h[k]["s"] - h[k - 1]["e"])); todo = [h[:k], h[k:]] + todo
    cuts = [0.0] + [round(round((max(a[-1]["e"], b[0]["s"] - .06)) * FPS) / FPS, 3) for a, b in zip(out, out[1:])] + [round(end, 3)]
    board, graphic = [], 0.0
    for i, g in enumerate(out):
        a, b = cuts[i], cuts[i + 1]
        kind = "talk" if i == 0 else "graphic" if graphic + (b - a) / 2 <= share * b else "talk"  # the reel opens on a face
        if [s["kind"] for s in board[-2:]] == [kind] * 2: kind = "talk" if kind == "graphic" else "graphic"
        graphic += (b - a) * (kind == "graphic")
        board.append({"n": i + 1, "t": [a, b], "kind": kind, "says": " ".join(w["w"] for w in g), "title": "", "shows": ""})
    return board


def shots(board, joins, title="Cut and Code edit"):
    """Shots that match the storyboard. A talking scene also changes shot where the clean video was joined, so the
    camera changes size there and the jump reads as a cut."""
    out = []
    for s in board:
        a, b = s["t"]; cuts = [a]
        if s["kind"] == "talk":
            for j in joins:
                if j - cuts[-1] >= .7 and b - j >= .7: cuts.append(j)
        for k, (p, q) in enumerate(zip(cuts, cuts[1:] + [b])): out.append({"name": f"{s['n']} {s['kind']}" + (f" {k + 1}" if k else ""), "frames": [round(p * FPS), round(q * FPS)], "layers": []})
    return {"title": title, "music": False, "effects": False, "tail": 40, "shots": [x for x in out if x["frames"][1] > x["frames"][0]]}


def share(board):
    total = board[-1]["t"][1] - board[0]["t"][0]
    return sum(s["t"][1] - s["t"][0] for s in board if s["kind"] == "graphic") / max(.1, total)


def markdown(board):
    row = lambda s: f"| {s['n']} | {s['t'][0]:.2f} to {s['t'][1]:.2f} | {'Motion graphic' if s['kind'] == 'graphic' else 'Speaker'} | {s['says']} | {s['title'] or '(decide)'} | {s['shows'] or '(decide)'} |"
    return f"# Storyboard\n\n{share(board) * 100:.0f}% pure motion graphics, {len(board)} scenes.\n\n| # | Seconds | Picture | He or she says | Title | What we see |\n|---|---|---|---|---|---|\n" + "\n".join(map(row, board)) + "\n"


def write(words, joins, out, end=None, part=.5):
    out = Path(out); out.mkdir(parents=True, exist_ok=True); f = out / "storyboard.json"
    if f.is_file(): board = json.loads(f.read_text(encoding="utf-8")); print("Kept the scenes in storyboard.json. Delete it to start over.")  # an edited board is never thrown away
    else: board = scenes(words, part, end)
    for name, data in (("storyboard.json", board), ("edit.json", shots(board, joins))): (out / name).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "storyboard.md").write_text(markdown(board), encoding="utf-8")
    print(json.dumps({"scenes": len(board), "motion_graphics": round(share(board), 2), "read": str(out / "storyboard.md")}))

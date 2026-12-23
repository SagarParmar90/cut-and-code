"""First draft in the Cut & Code house look: a directed cut, not a subtitle file.

Every shot gets one device, chosen in rotation and pinned to a word the speaker says, so no two neighbours look alike.
The agent still has to add what code cannot know: the picture that shows each idea (`motion lint` asks for it).
"""
import re

from motion.textutil import norm

F = 1 / 24
DEVICES = ("giant", "field", "halo", "handles", "giant")
MOVES = ("zoom", None, "whip", "streak", "zoom", None)  # how each cut is hidden, None is a plain cut
FLASH_GAP = 1.2  # seconds between bright flashes: gentler on the eye and on photosensitive viewers


def _word(words, a, b, hero, stop):
    """The word this shot is about: a chosen hero word first, then a number, then the longest content word."""
    room = [w for w in words if a - .02 <= w["s"] <= b - .8 and 1 < len(norm(w["w"])) <= 11]
    rank = lambda w: ((norm(w["w"]) in hero) * 100, bool(re.search(r"\d", w["w"])) * 50, (norm(w["w"]) not in stop) * len(norm(w["w"])))
    best = max(room, key=rank, default=None)
    return best if best and (norm(best["w"]) in hero or norm(best["w"]) not in stop) else None


def _beats(rows, words):
    """Shots longer than 3 s hold two devices: split them on the word nearest the middle."""
    out = []
    for a, b, shot in rows:
        mids = [w["s"] for w in words if a + 1.2 <= w["s"] <= b - 1.2] if b - a > 3 else []
        m = min(mids, key=lambda s: abs(s - (a + b) / 2), default=None)
        out += [(a, m, shot, True), (m, b, shot, False)] if m else [(a, b, shot, True)]
    return out


GROUNDS = (("ink", "grid"), ("accent", "grid"), ("ink", "mesh"), ("chalk", "grid"))


def graphic(scene, n, words, hero, stop):
    """A full-frame scene in draft: ground, title bar, the spoken key word. Its picture is added by the editor."""
    a, b = scene["t"]; colour, pattern = GROUNDS[n % len(GROUNDS)]; w = _word(words, a, b, hero, stop)
    els = [{"type": "field", "t": [a, b], "color": colour, "pattern": pattern, "in": "blocks", "out": "cut", "seed": n + 3, "why": "pure motion graphic scene: " + (scene.get("shows") or scene["says"])}]
    if scene.get("title"): els.append({"type": "tag", "t": [round(a + .12, 3), b], "text": scene["title"], "y": 270, "size": 38, "solid": colour == "ink", "in": "drop", "out": "cut", "why": "title bar: names this scene"})
    if w: els.append({"type": "giant", "t": [round(max(a + .1, w["s"]), 3), b], "text": re.sub(r"[.,;:!?।]+$", "", w["w"]), "y": 760, "color": "brand" if colour == "ink" else "ink", "out": "hold", "why": "the word this scene is about, as it is said. Replace it with the picture from the storyboard"})
    return els


def direct(words, board, hero, stop, end, headline=None, line=None):
    """board: scenes from storyboard.py. end: length of the reel, tail included."""
    rows = [(*s["t"], {"shade": 1} if s["kind"] == "graphic" else {}) for s in board]
    els, last_flash = [], .5
    clean = lambda s: re.sub(r"[.,;:!?।]+$", "", s)
    els.append({"type": "look", "kind": "silhouette", "on": "person", "t": [0, .5], "pulses": 2, "why": "the speaker lights up: the scroll stop"})
    cuts = 0
    for n, s in enumerate(x for x in board if x["kind"] == "graphic"): els += graphic(s, n, words, hero, stop)
    for i, (a, b, shot, cut) in enumerate(_beats([r for r in rows if not r[2]], words)):
        n = i % len(DEVICES)
        if i and cut and b - a > .8:
            move = MOVES[cuts % len(MOVES)]; cuts += 1
            if move and a - last_flash < FLASH_GAP: move = None
            if move in ("zoom", "whip"):
                els.append({"type": "cutzoom", "kind": move, "at": round(a, 3), "t": [round(a - 4 * F, 3), round(a + 7 * F, 3)]}); last_flash = a
            elif move == "streak":
                els.append({"type": "streak", "t": [round(a - .1, 3), round(min(b, a + 1.0), 3)], "x": 540, "y": 560}); last_flash = a + .5
        if shot.get("shade", 0) >= .9 or shot.get("layout"): continue
        w = _word(words, a, b, hero, stop); dev = DEVICES[n]; t1 = round(b, 3)
        if i == 0 and headline:
            els.append({"type": "giant", "t": [.15, t1], "behind": True, "text": headline, "y": 450, "out": "hold", "why": "the hook, as big as the frame, behind the speaker"}); continue
        if dev == "field" and b - a > 1.2:
            els += [{"type": "field", "t": [round(a, 3), t1], "behind": True, "color": "accent", "in": "cut", "out": "cut", "why": "a poster frame resets the eye"},
                    {"type": "look", "kind": "halftone", "on": "person", "t": [round(a, 3), t1], "why": "print treatment, so the colour owns the frame"}]
        if dev == "halo" and b - a > 1.2:
            els += [{"type": "look", "kind": "blur", "on": "room", "t": [round(a, 3), t1], "why": "clears the room so the speaker stands out"},
                    {"type": "halo", "t": [round(a + .05, 3), t1], "behind": True, "y": 640, "radius": 430}]
        if not w: continue
        t0 = round(max(a, w["s"]), 3); g = {"type": "giant", "t": [t0, t1], "behind": True, "text": clean(w["w"]), "y": 600 if dev == "field" else 450, "why": f"'{clean(w['w'])}' lands behind the head as it is said"}
        if dev == "field": g["color"] = "ink"
        if dev == "halo": g.update(color="chalk", y=430)
        if dev == "handles": g.update(handles=True)
        if i % 2 == 0 and dev == "giant":
            g["order"] = "scatter"; els.append({"type": "pixels", "t": [t0, round(min(t1, t0 + .8), 3)], "y": 400, "h": 360, "seed": i + 3, "behind": True})
        g["out"] = "hold" if t1 - t0 < 1.4 else "suck"
        els.append(g)
    spoken = rows[-1][1] if not words else max(rows[-1][1] - .05, words[-1]["e"])
    if end - spoken >= 1.0:
        els.append({"type": "endcard", "t": [round(spoken, 3), round(end, 3)], **({"line": line} if line else {}), "why": "brand close after the last word"})
    return els

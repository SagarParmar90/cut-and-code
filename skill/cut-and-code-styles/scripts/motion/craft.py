"""The craft gate: checks that an edit was directed, not only assembled.

`motion lint` used to pass a reel holding nothing but a title and captions, which is how generic edits shipped.
These checks fail that reel. They cannot judge taste, so the storyboard still has to be looked at.
"""
# Elements that SHOW the spoken idea. The rest decorate or repeat it.
SHOW = {"stat", "grid", "bars", "arrow", "image", "clip", "prompt", "steps", "filecard", "pills", "rank", "bell", "crowd", "absorb", "equal", "sheet"}
DECOR = {"burst", "ring", "glow", "wipe", "underline", "circle", "pixels", "halftone", "streak", "halo", "cutzoom", "icon", "logo", "tag"}
TEXTUAL = {"text", "title", "stat", "lower"}
REQUIRED = {"text": ["text"], "stat": ["from", "to"], "bars": ["values"], "arrow": ["from", "to"], "image": ["src"],
            "clip": ["src"], "prompt": ["lines"], "steps": ["items"], "lower": ["title"], "title": [], "grid": [],
            "underline": [], "circle": [], "burst": [], "ring": [], "glow": [], "wipe": [], "box": [], "filecard": [],
            "giant": ["text"], "field": [], "look": ["kind"], "cutzoom": [], "pixels": [], "halftone": [], "streak": [], "halo": [], "tag": ["text"], "pills": ["items"],
            "icon": ["name"], "logo": [], "endcard": [],
            "rank": ["items"], "bell": [], "crowd": [], "absorb": ["words"], "equal": ["a", "b"], "sheet": []}
LOOKS = {"mono", "halftone", "invert", "blur", "dim", "silhouette"}
ICONS = {"bolt", "scissors", "rocket", "code"}
GAP_S = 7.0        # longest stretch with captions only
CHANGE_S = 5.0     # house look: something on screen changes at least this often
SHARE = (.4, .6)   # house look: part of the talk that is pure motion graphics
IDEA_EVERY_S = 10  # at least one shown idea per this many seconds


def bbox(el):
    """Approximate box (x0, y0, x1, y1) in output pixels, or None when the element has no fixed place."""
    ty = el["type"]
    if ty in ("wipe", "burst", "ring", "glow", "arrow", "underline", "circle", "box", "look", "cutzoom", "pixels", "halftone", "streak", "halo", "field", "endcard", "icon", "logo"):
        return None
    if ty == "rank":
        r = el.get("row") or el.get("size", 84) * 1.75; y = el.get("y", 620); return 90, y, 990, y + r * len(el["items"])
    if ty == "bell": return 90, el.get("y", 1240) - 700, 990, el.get("y", 1240) + 40
    if ty == "crowd":
        y, g = el.get("y", 620), el.get("gap") or 900 / el.get("cols", 5) * 1.12; return 90, y, 990, y + g * el.get("rows", 4)
    if ty == "absorb":
        y, r = el.get("y", 800), el.get("radius", 170); return 540 - r, y - r, 540 + r, y + r
    if ty == "equal": return 90, el.get("y", 700) - 200, 990, el.get("y", 700) + el.get("gap", 420) + 50
    if ty == "sheet": return el.get("x", 170), el.get("y", 420), el.get("x", 170) + el.get("w", 740), el.get("y", 420) + el.get("h", 820)
    if ty == "tag":
        s = el.get("size", 34); w = len(el["text"]) * s * .75 + s * 1.9; x, y = el.get("x", 540), el.get("y", 300)
        return x - w / 2, y - s, x + w / 2, y + s
    if ty == "pills":
        s, n = el.get("size", 56), len(el["items"])
        return 170, el.get("y", 760), 910, el.get("y", 760) + n * s * 2 + (n - 1) * el.get("gap", 26)
    if ty == "giant":
        y = el.get("y", 450)
        return 40, y - 300, 1040, y
    if ty == "title":
        y, size = el.get("y", 230), el.get("size", 88)
        lines = el.get("lines") or [{"text": el.get("text", "")}]
        h, widest = 0, 0
        for i, ln in enumerate(lines):
            s = ln.get("size", size)
            h += s * (1.1 if i else 0)
            widest = max(widest, min(940, len(ln.get("text", "")) * s * .62))
        return 540 - widest / 2, y - lines[0].get("size", size), 540 + widest / 2, y + h
    if ty in ("text", "stat"):
        x, y = el.get("x", 540), el.get("y", 900)
        size = el.get("size", 220 if ty == "stat" else 100)
        txt = el.get("text") or f"{el.get('prefix', '')}{el.get('to', '')}{el.get('suffix', '')}"
        w = min(el.get("maxW", 940), len(txt) * size * .62)
        return x - w / 2, y - size, x + w / 2, y + (100 if el.get("label") else size * .25)
    if ty == "bars":
        x, y = el.get("x", 120), el.get("y", 1180)
        return x, y - el.get("h", 700), x + el.get("w", 840), y
    if ty == "grid":
        cols, n, s, g = el.get("cols", 5), el.get("n", 20), el.get("size", 150), el.get("gap", 22)
        w, rows = cols * s + (cols - 1) * g, -(-n // cols)
        return 540 - w / 2, el.get("y", 1000), 540 + w / 2, el.get("y", 1000) + rows * s + (rows - 1) * g
    if ty == "lower":
        return el.get("x", 70), el.get("y", 1500), el.get("x", 70) + el.get("w", 560), el.get("y", 1500) + 120
    x, y = el.get("x", 90), el.get("y", 200)
    return x, y, x + el.get("w", 900), y + el.get("h", 160)


def _overlap(a, b):
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return w * h / max(1, small)


def _name(i, el):
    said = el.get("text") or el.get("label") or " / ".join(l.get("text", "") for l in el.get("lines", []) if isinstance(l, dict))
    return f"element {i + 1} ({el['type']}{' ' + repr(said[:24]) if said else ''})"


def covers(motion):
    return [el["t"] for el in motion.get("elements", []) if el["type"] == "field" and not el.get("behind")]


def storyboard(motion, good, full, duration):
    """The house rules: a storyboard first, about half pure motion graphics, and never a picture that stands still."""
    board = motion.get("storyboard"); out = []
    if not board: return ["storyboard: missing. Run `motion storyboard`, decide every scene, then `motion plan --storyboard`"]
    for s in board:
        if not (s.get("title") and s.get("shows")): out.append(f"storyboard: scene {s['n']} ({s['t'][0]:.1f}s, \"{s['says'][:40]}\") has no title or no `shows`. Decide what we see before making layers")
    end = board[-1]["t"][1]; seen = {round(t / 24, 3) for t in range(int(end * 24)) if any(a <= t / 24 < b for a, b in full)}; part = len(seen) / max(1, int(end * 24))
    if not SHARE[0] <= part <= SHARE[1]: out.append(f"storyboard: {part * 100:.0f}% of the reel is pure motion graphics (a `field` without behind). Aim for half, {SHARE[0] * 100:.0f} to {SHARE[1] * 100:.0f}%")
    for s in board:
        a, b = s["t"]
        if s["kind"] == "graphic" and not any(el["type"] in SHOW and el["t"][0] < b - .3 and el["t"][1] > a + .3 for _, el in good): out.append(f"storyboard: graphic scene {s['n']} at {a:.1f}s only has type on it. Add the picture that shows \"{s['says'][:40]}\"")
    hits = {0.0, end}
    for _, el in good:
        if el["type"] in ("look", "cutzoom", "pixels", "glow"): continue
        hits.add(el["t"][0]); hits |= {it[k] for it in el.get("items", []) if isinstance(it, dict) for k in ("at", "strike", "lit", "done") if it.get(k) is not None}; hits |= {el[k] for k in ("mean", "same", "stampAt", "mark") if el.get(k) is not None}
    hits = sorted(h for h in hits if 0 <= h <= end)
    out += [f"storyboard: nothing on screen changes from {a:.1f}s to {b:.1f}s. Change a picture, icon or title bar at least every {CHANGE_S:.0f}s" for a, b in zip(hits, hits[1:]) if b - a > CHANGE_S]
    return out


def check(motion, duration=None, edit_rows=None, faces=None):
    issues, warn = [], []
    els = motion.get("elements", [])
    cap = motion.get("captions") or {}
    good = []
    for i, el in enumerate(els):
        tag = _name(i, el)
        if el["type"] not in REQUIRED:
            issues.append(f"{tag}: unknown type, it would render as nothing. Use one of {', '.join(sorted(REQUIRED))}")
            continue
        lack = [k for k in REQUIRED[el["type"]] if el.get(k) in (None, "", [])]
        if lack:
            issues.append(f"{tag}: missing {', '.join(lack)}")
            continue
        if duration and el["t"][0] >= duration - .05:
            issues.append(f"{tag}: starts at {el['t'][0]}s, after the reel ends ({duration:.2f}s)")
            continue
        if duration and el["t"][1] > duration + .3:
            warn.append(f"{tag}: runs past the end of the reel, so its exit never plays")
        if el["type"] not in DECOR and el["type"] != "box" and not el.get("why"):
            issues.append(f"{tag}: add \"why\": which spoken idea this shows and why it moves this way")
        if el["type"] == "look" and el["kind"] not in LOOKS: issues.append(f"{tag}: unknown kind. Use {', '.join(sorted(LOOKS))}")
        for name in [el.get("name")] if el["type"] == "icon" else [x.get("icon") for x in el.get("items", []) if isinstance(x, dict)]:
            if name and name not in ICONS: issues.append(f"{tag}: unknown icon {name!r}. Use {', '.join(sorted(ICONS))}")
        good.append((i, el))
    # flashes: more than three in one second can trigger photosensitive seizures (WCAG 2.3.1)
    hits = sorted([el["t"][0] + k * .25 for _, el in good if el["type"] == "look" and el["kind"] in ("silhouette", "invert") for k in range(el.get("pulses") or 1)]
                  + [el.get("at", el["t"][0]) for _, el in good if el["type"] == "cutzoom" and el.get("flash") is not False])
    for a, b in zip(hits, hits[3:]):
        if b - a < 1:
            issues.append(f"flashes: more than three between {a:.1f}s and {b:.1f}s, which is unsafe for photosensitive viewers. Space them out")
            break
    # collisions
    boxes = [(i, el, bbox(el)) for i, el in good]
    for n, (i, a, ba) in enumerate(boxes):
        if ba is None or a.get("behind"):
            continue
        for j, b, bb in boxes[n + 1:]:
            if bb is None or b.get("behind") or b.get("over") or a.get("over"):
                continue
            both = min(a["t"][1], b["t"][1]) - max(a["t"][0], b["t"][0])
            if both > .2 and _overlap(ba, bb) > .2:
                issues.append(f"{_name(i, a)} and {_name(j, b)} cover each other for {both:.1f}s. Move one, or set \"over\": true if it is a deliberate stack")
        if cap.get("words"):
            size = cap.get("size", 92)
            back = cap.get("behind")
            lock = cap.get("preset") == "lockup"
            up, down = (size * 2.2, size * 2.2) if lock else (size * .8, size * .5)  # a lockup stacks up to three lines round y
            for w in cap["words"]:
                if back is True or any(s <= w["s"] < e for s, e in back or []):
                    continue  # behind the speaker, so behind the graphics too
                if not a["t"][0] + .1 < w["s"] < a["t"][1] - .1 or any(s <= w["s"] < e for s, e in cap.get("skip", [])):
                    continue
                y = next((v for s, e, v in cap.get("yAt", []) if s <= w["s"] < e), cap.get("y", 1360))
                if ba[1] < y + down and ba[3] > y - up and not a.get("over"):
                    issues.append(f"{_name(i, a)}: captions run through it at {w['s']:.1f}s. Move it, or add a captions.yAt window")
                    break
    full = covers(motion)
    # face
    for t, (fx, fy, fw, fh) in faces or []:
        if any(a <= t < b for a, b in full): continue  # a full-frame scene: no face on screen
        face = (fx + fw * .1, fy + fh * .12, fx + fw * .9, fy + fh)  # brow to chin
        for i, el, b in boxes:
            if b and not el.get("behind") and el["t"][0] + .2 <= t <= el["t"][1] - .2 and _overlap(face, b) > .12:
                msg = f"{_name(i, el)}: covers the speaker's face at {t:.1f}s"
                if not any(m.startswith(_name(i, el) + ": covers") for m in issues):
                    issues.append(msg)
    # direction
    if cap.get("heroAuto"):
        issues.append("captions: hero words were guessed from word length. Pick the words the speaker stresses with --hero, or edit captions.hero and remove heroAuto")
    if motion.get("style") == "cut-and-code" and duration: issues += storyboard(motion, good, full, duration)
    if duration:
        ideas = [el for _, el in good if el["type"] in SHOW]
        cards = [r for r in edit_rows or [] if r[2].get("layers") and r[2].get("shade", 0) >= .9]
        need = max(1, int(duration // IDEA_EVERY_S))
        if len(ideas) + len(cards) < need:
            issues.append(f"direction: {len(ideas) + len(cards)} shown ideas in {duration:.0f}s, at least {need} needed. A title plus captions is a subtitle file, not an edit. Use {', '.join(sorted(SHOW))}")
        spans = sorted([el["t"] for _, el in good if el["type"] not in ("wipe", "glow", "look", "cutzoom", "halo") and el["t"][1] - el["t"][0] < duration * .9] + [[a, b] for a, b, _ in cards])
        t, worst = 0.0, (0, 0)
        for a, b in spans + [[duration, duration]]:
            if a - t > worst[1] - worst[0]:
                worst = (t, a)
            t = max(t, b)
        if worst[1] - worst[0] > GAP_S:
            issues.append(f"direction: nothing but captions from {worst[0]:.1f}s to {worst[1]:.1f}s (limit {GAP_S:.0f}s)")
        kinds = {el["type"] for el in ideas}
        if len(ideas) >= 4 and len(kinds) == 1:
            warn.append(f"direction: all {len(ideas)} shown ideas use '{kinds.pop()}'. Vary the device")
    return issues, warn


def find_faces(video, times):
    """Largest face at each time, in output pixels (bundled YuNet model, MIT)."""
    import cv2
    from pathlib import Path
    model = Path(__file__).resolve().parents[2] / "assets" / "models" / "yunet.onnx"
    det = cv2.FaceDetectorYN.create(str(model), "", (540, 960), 0.6, 0.3, 20)
    cap, out = cv2.VideoCapture(str(video)), []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, fr = cap.read()
        if not ok:
            continue
        _, found = det.detect(cv2.resize(fr, (540, 960)))
        if found is not None and len(found):
            out.append((t, tuple(float(v) * 2 for v in max(found, key=lambda f: f[2] * f[3])[:4])))
    cap.release()
    return out

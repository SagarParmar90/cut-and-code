"""The craft gate: checks that an edit was directed, not only assembled.

`motion lint` used to pass a reel holding nothing but a title and captions, which is how generic edits shipped.
These checks fail that reel. They cannot judge taste, so the storyboard still has to be looked at.
"""
# Elements that SHOW the spoken idea. The rest decorate or repeat it.
SHOW = {"stat", "grid", "bars", "arrow", "image", "clip", "prompt", "steps", "filecard"}
DECOR = {"burst", "ring", "glow", "wipe", "underline", "circle"}
TEXTUAL = {"text", "title", "stat", "lower"}
REQUIRED = {"text": ["text"], "stat": ["from", "to"], "bars": ["values"], "arrow": ["from", "to"], "image": ["src"],
            "clip": ["src"], "prompt": ["lines"], "steps": ["items"], "lower": ["title"], "title": [], "grid": [],
            "underline": [], "circle": [], "burst": [], "ring": [], "glow": [], "wipe": [], "box": [], "filecard": []}
GAP_S = 7.0        # longest stretch with captions only
IDEA_EVERY_S = 10  # at least one shown idea per this many seconds


def bbox(el):
    """Approximate box (x0, y0, x1, y1) in output pixels, or None when the element has no fixed place."""
    ty = el["type"]
    if ty in ("wipe", "burst", "ring", "glow", "arrow", "underline", "circle", "box"):
        return None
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
        good.append((i, el))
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
            for w in cap["words"]:
                if back is True or any(s <= w["s"] < e for s, e in back or []):
                    continue  # behind the speaker, so behind the graphics too
                if not a["t"][0] + .1 < w["s"] < a["t"][1] - .1 or any(s <= w["s"] < e for s, e in cap.get("skip", [])):
                    continue
                y = next((v for s, e, v in cap.get("yAt", []) if s <= w["s"] < e), cap.get("y", 1360))
                if ba[1] < y + size * .5 and ba[3] > y - size * .8 and not a.get("over"):
                    issues.append(f"{_name(i, a)}: captions run through it at {w['s']:.1f}s. Move it, or add a captions.yAt window")
                    break
    # face
    for t, (fx, fy, fw, fh) in faces or []:
        face = (fx + fw * .1, fy + fh * .12, fx + fw * .9, fy + fh)  # brow to chin
        for i, el, b in boxes:
            if b and not el.get("behind") and el["t"][0] + .2 <= t <= el["t"][1] - .2 and _overlap(face, b) > .12:
                msg = f"{_name(i, el)}: covers the speaker's face at {t:.1f}s"
                if not any(m.startswith(_name(i, el) + ": covers") for m in issues):
                    issues.append(msg)
    # direction
    if cap.get("heroAuto"):
        issues.append("captions: hero words were guessed from word length. Pick the words the speaker stresses with --hero, or edit captions.hero and remove heroAuto")
    if duration:
        ideas = [el for _, el in good if el["type"] in SHOW]
        cards = [r for r in edit_rows or [] if r[2].get("layers") and r[2].get("shade", 0) >= .9]
        need = max(1, int(duration // IDEA_EVERY_S))
        if len(ideas) + len(cards) < need:
            issues.append(f"direction: {len(ideas) + len(cards)} shown ideas in {duration:.0f}s, at least {need} needed. A title plus captions is a subtitle file, not an edit. Use {', '.join(sorted(SHOW))}")
        spans = sorted([el["t"] for _, el in good if el["type"] not in ("wipe", "glow") and el["t"][1] - el["t"][0] < duration * .9] + [[a, b] for a, b, _ in cards])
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

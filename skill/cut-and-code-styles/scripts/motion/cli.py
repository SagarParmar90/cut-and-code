"""cc.py motion <reframe|plan|lint|render|editor> — the motion pass (see references/motion/README.md)."""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).parent
REF = HERE.parent.parent / "references" / "motion"
STOP = set("a an the and or but so to of in on at for is are was were be been i you he she it we they me my your our this that these those with as by from like just really very have has had do does did not no yes um uh".split())


def load_words(path):
    w = json.loads(Path(path).read_text())
    out = []
    for i, x in enumerate(w):
        s = x.get("s", x.get("start", x.get("out_s")))
        e = x.get("e", x.get("end"))
        if e is None:
            e = min((w[i + 1].get("s", w[i + 1].get("out_s")) if i + 1 < len(w) else s + .4), s + .55)
        out.append({"w": x.get("w", x.get("word", "")).strip(), "s": round(float(s), 3), "e": round(float(e), 3)})
    return out


def auto_hero(words, k):
    # emphasis is spent, not spread: numbers + the longest content words, at most one per ~4 s
    cand = [(len(re.sub(r"[^A-Za-z]", "", w["w"])) + (6 if re.search(r"\d", w["w"]) else 0), w) for w in words if w["w"].lower().strip(".,!?") not in STOP]
    cand.sort(key=lambda x: -x[0]); picked = []
    for score, w in cand:
        if len(picked) >= k: break
        if all(abs(w["s"] - p["s"]) > 4 for p in picked) and score >= 7: picked.append(w)
    return sorted({re.sub(r"[^a-z0-9']", "", p["w"].lower()) for p in picked})


def shot_table(edit):
    t, rows = 0.0, []
    for s in edit["shots"]:
        a, b = s["frames"]; d = (b - a) / 24; rows.append((t, t + d, s)); t += d
    return rows


def plan(a):
    profiles = json.loads((REF / "profiles.json").read_text())
    prof = json.loads(json.dumps(profiles[a.style]))
    if a.brand:  # brand kit overrides: {"accent","ink","card","captionFont","heroFont","logo"}
        b = json.loads(Path(a.brand).read_text())
        prof["theme"].update({k: b[k] for k in ("accent", "ink", "card") if k in b})
        if "captionFont" in b: prof["captions"]["font"] = b["captionFont"]
        if "heroFont" in b: prof["captions"]["heroFont"] = b["heroFont"]
    words = load_words(a.words)
    edit = json.loads(Path(a.edit).read_text())
    rows = shot_table(edit)
    cards = [[round(t0, 3), round(t1, 3)] for t0, t1, s in rows if s.get("shade", 0) >= .9]
    hero = [h.strip().lower() for h in a.hero.split(",")] if a.hero else auto_hero(words, max(2, int(rows[-1][1] / 4)))
    cap = {**prof["captions"], "words": words, "hero": hero, "skip": cards}
    els = []
    if a.title:
        lines = [{"text": x.strip()} for x in a.title.split("|")]
        if len(lines) > 1: lines[-1].update(font="Italic", size=140, accent=True)
        first = rows[1][0] if len(rows) > 1 else 3.0
        els.append({"type": "title", "t": [0.0, round(min(max(first, 2.5), 4.0), 2)], "lines": lines, "size": 78, "y": 270, "outDur": .25})
    for t0, t1, s in rows:  # every card entrance gets a transition, every card a placeholder the agent must art-direct
        if s.get("shade", 0) >= .9 and t0 > 0:
            if prof["transition"] == "wipe": els.append({"type": "wipe", "t": [round(t0 - .25, 2), round(t0 + .25, 2)], "color": prof["theme"].get("accent")})
            elif prof["transition"] == "glow": els.append({"type": "glow", "t": [round(t0, 2), round(t0 + .8, 2)]})
            spoken = " ".join(w["w"] for w in words if t0 <= w["s"] < t1)
            els.append({"type": "text", "t": [round(t0 + .05, 2), round(t1, 2)], "text": spoken[:40] or "TODO", "size": 110, "y": 900, "in": "pop-oversize", "out": "accel-up", "todo": "art-direct: replace with stat/grid/bars/arrow that SHOWS this line"})
    if a.brand and json.loads(Path(a.brand).read_text()).get("logo"):
        els.append({"type": "image", "src": json.loads(Path(a.brand).read_text())["logo"], "t": [0.0, round(rows[-1][1], 2)], "x": 820, "y": 110, "w": 180, "h": 180, "fit": "contain", "push": 0, "in": "pop-oversize", "out": "cut", "why": "logo holds to the last frame"})
    motion = {"fps": 24, "style": a.style, "theme": prof["theme"], "captions": cap, "elements": els, "finish": prof["finish"], "sfx": True, "sfxGain": .7}
    Path(a.out).write_text(json.dumps(motion, indent=1))
    if a.camera:  # fill moves on talking shots that have none, rhythm from the profile
        rhythm = prof["camera"]["rhythm"]; amt = prof["camera"]["amount"]; k = 0; zend = 1.0
        focus = [int(v) for v in a.focus.split(",")] if a.focus else [540, 820]
        for t0, t1, s in rows:
            if s.get("shade", 0) >= .9 or "cam" in s: continue
            if "move" in s: continue
            if (t1 - t0) < .6:  # micro jump-cut segment: hold the previous framing, no jolt
                s["move"] = [{"type": "hold", "from": round(zend, 3), "focus": focus}]; continue
            ty = rhythm[k % len(rhythm)]; k += 1
            mv = {"type": ty, "focus": focus, "amount": amt if ty != "drift" else amt * .4}
            if ty == "pull-out": mv["from"] = round(1 + amt * 1.8, 2)
            elif k % 2 == 0: mv["from"] = round(1 + amt * 1.6, 2)  # jump-cut: alternate wide / tight
            z0 = mv.get("from", 1.0); zend = z0 / (1 + mv["amount"]) if ty == "pull-out" else z0 * (1 + mv["amount"]) * (1.035 if ty == "settle" else 1)
            s["move"] = [mv]
        Path(a.edit).write_text(json.dumps(edit, indent=1))
    print(json.dumps({"motion": a.out, "hero": hero, "cards": cards, "elements": len(els), "camera_written": bool(a.camera)}))


def lint(a):
    m = json.loads(Path(a.motion).read_text()); edit = json.loads(Path(a.edit).read_text()) if a.edit else None
    issues, warn = [], []
    for i, el in enumerate(m.get("elements", [])):
        tag = f"element {i + 1} ({el['type']})"
        if el.get("todo"): issues.append(f"{tag}: unresolved TODO — {el['todo']}")
        if el["t"][1] - el["t"][0] < .25: issues.append(f"{tag}: on screen < 0.25 s")
        if el["type"] in ("text", "stat", "title", "bars", "grid", "lower") and el.get("out") == "cut" and not el.get("why"):
            warn.append(f"{tag}: hard-cut exit without 'why' (fine on a picture cut)")
        if el.get("in") == "fade" or el.get("out") == "fade": issues.append(f"{tag}: fades are not an entrance; arrive by moving (motionmaxxing)")
        y = el.get("y", 900)
        if el["type"] in ("text", "stat", "title") and not (180 <= y <= 1540): issues.append(f"{tag}: y={y} outside safe zone 180-1540")
    cap = m.get("captions")
    if cap:
        if not cap.get("words"): issues.append("captions: no word timings (hard rule: no speech timing, no text)")
        if not (900 <= cap.get("y", 1370) <= 1520): issues.append("captions: y outside 900-1520")
        if len(cap.get("hero", [])) > max(3, len(cap["words"]) // 10): warn.append("captions: too many hero words; emphasis is spent, not spread")
    if edit:
        rows = shot_table(edit)
        talk = [(t0, t1, s) for t0, t1, s in rows if s.get("shade", 0) < .9]
        still = [f"{t0:.1f}-{t1:.1f}s" for t0, t1, s in talk if (t1 - t0) > 1.2 and not (s.get("move") or s.get("cam") or (s.get("zoom") and abs(s["zoom"][1] - s["zoom"][0]) > .03))]
        if still: issues.append("camera: talking shots > 1.2 s with no real move: " + ", ".join(still))
        tot = rows[-1][1]; cov = sum(t1 - t0 for t0, t1, s in rows if s.get("shade", 0) >= .9 or s.get("layers"))
        if not m.get("elements") and cov == 0: issues.append("no motion graphics at all; DNA needs at least one shown idea")
    print(json.dumps({"issues": issues, "warnings": warn}, indent=1))
    if issues: sys.exit(1)


def main(argv):
    p = argparse.ArgumentParser(prog="cc.py motion"); sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reframe"); r.add_argument("src"); r.add_argument("out"); r.add_argument("--headroom", default="200"); r.add_argument("--hold", default="2.0")
    q = sub.add_parser("plan"); q.add_argument("--style", required=True); q.add_argument("--words", required=True); q.add_argument("--edit", required=True)
    q.add_argument("--out", required=True); q.add_argument("--hero"); q.add_argument("--title", help="Hook title, lines split with |"); q.add_argument("--brand")
    q.add_argument("--camera", action="store_true", help="also write eased camera moves into edit.json"); q.add_argument("--focus", help="x,y of the face in output px")
    l = sub.add_parser("lint"); l.add_argument("--motion", required=True); l.add_argument("--edit")
    d = sub.add_parser("render"); d.add_argument("project"); d.add_argument("--motion", required=True); d.add_argument("--width", type=int, choices=[540, 1080], default=540); d.add_argument("--approved-revision")
    bd = sub.add_parser("board"); bd.add_argument("project"); bd.add_argument("--motion", required=True); bd.add_argument("--out", required=True)
    mt = sub.add_parser("matte"); mt.add_argument("src"); mt.add_argument("out"); mt.add_argument("--model", required=True)
    rc = sub.add_parser("roughcut"); rc.add_argument("--words", required=True); rc.add_argument("--out", required=True); rc.add_argument("--gap", default="0.4"); rc.add_argument("--pad", default="0.12"); rc.add_argument("--start"); rc.add_argument("--end")
    e = sub.add_parser("editor"); e.add_argument("project"); e.add_argument("--motion", required=True); e.add_argument("--port", type=int, default=0); e.add_argument("--no-open", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "reframe":
        import subprocess as sp
        sys.exit(sp.call([sys.executable, str(HERE / "reframe.py"), a.src, a.out, "--headroom", a.headroom, "--hold", a.hold]))
    if a.cmd == "matte":
        import subprocess as sp
        sys.exit(sp.call([sys.executable, str(HERE / "matte.py"), a.src, a.out, "--model", a.model]))
    if a.cmd == "roughcut":
        from motion import roughcut
        return roughcut.run(a)
    if a.cmd == "plan": return plan(a)
    if a.cmd == "lint": return lint(a)
    import studio as st
    st.check(re.fullmatch("[a-zA-Z0-9_-]+", a.project), "Use a simple project name")
    st.base = st.WORK / a.project
    if a.cmd == "render":
        from motion import render as R
        return R.render(st.base, a.motion, 1080 if a.approved_revision else a.width, a.approved_revision)
    if a.cmd == "board":
        from motion import render as R
        return R.board(st.base, a.motion, a.out)
    if a.cmd == "editor":
        from motion import editor
        return editor.serve(st.base, Path(a.motion).resolve(), a.port, not a.no_open)

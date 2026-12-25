"""cc.py motion <reframe|plan|lint|render|editor> — the motion pass (see references/motion/README.md)."""
import argparse, json, re, sys
from pathlib import Path

from motion.textutil import norm

HERE = Path(__file__).parent
REF = HERE.parent.parent / "references" / "motion"
STOP = set("a an the and or but so to of in on at for is are was were be been i you he she it we they me my your our this that these those with as by from like just really very have has had do does did not no yes um uh into onto than then about over under out up down off if when while because can could will would should may might must some any all more most much many here there what which who how why its their them his her also only even too".split())


def load_words(path):
    if Path(path).suffix.lower() == ".srt":
        from dnaplan import read_words
        return read_words(path)
    w = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if isinstance(w, dict): w = w.get("words", [])
    out = []
    for i, x in enumerate(w):
        s = x.get("s", x.get("start", x.get("out_s")))
        e = x.get("e", x.get("end"))
        if e is None:
            e = min((w[i + 1].get("s", w[i + 1].get("out_s")) if i + 1 < len(w) else s + .4), s + .55)
        out.append({"w": str(x.get("w", x.get("word", x.get("text", "")))).strip(), "s": round(float(s), 3), "e": round(float(e), 3)})
    return [x for x in out if x["w"]]


def to_output_times(words, edit):
    """Move word times from the raw video onto the edited timeline. Words in removed parts drop out."""
    out, t = [], 0.0
    for s in edit["shots"]:
        a, b = s["frames"][0] / 24, s["frames"][1] / 24
        for w in words:
            if a <= w["s"] < b: out.append({"w": w["w"], "s": round(w["s"] - a + t, 3), "e": round(min(w["e"], b) - a + t, 3)})
        t += b - a
    return out


def auto_hero(words, k):
    # emphasis is spent, not spread: numbers + the longest content words, at most one per ~4 s
    cand = [(len(norm(w["w"])) + (6 if re.search(r"\d", w["w"]) else 0), w) for w in words if norm(w["w"]) not in STOP]
    cand.sort(key=lambda x: -x[0]); picked = []
    for score, w in cand:
        if len(picked) >= k: break
        if all(abs(w["s"] - p["s"]) > 4 for p in picked) and score >= 7: picked.append(w)
    return sorted({norm(p["w"]) for p in picked})


def shot_table(edit):
    t, rows = 0.0, []
    for s in edit["shots"]:
        a, b = s["frames"]; d = (b - a) / 24; rows.append((t, t + d, s)); t += d
    return rows


def take_over_text(edit):
    """The motion pass draws captions and titles, so remove the scaffold's own (they would show twice) and join the
    one-shot-per-caption pieces back into real shots. Cards keep their art-directed layers."""
    hook, shots, removed = None, [], 0
    for s in edit["shots"]:
        m = re.match(r"(Caption|Beat|Hook title|Card) (\d+)\.\d+$", s.get("name", ""))
        if m and m.group(1) != "Card" and s.get("layers"):
            text = [l for l in s["layers"] if l.get("kind", "text") == "text" and "image" not in l]
            if m.group(1) == "Hook title" and text: hook = text[0].get("text")
            removed += len(text); s["layers"] = [l for l in s["layers"] if l not in text]
        prev = shots[-1] if shots else None
        if (m and prev and prev.get("_g") == m.group(2) and prev["frames"][1] == s["frames"][0] and not (s.get("layers") or prev.get("layers"))
                and s.get("bg") == prev.get("bg") and not (s.get("move") or prev.get("move"))):
            prev["frames"][1] = s["frames"][1]
            if s.get("zoom") and prev.get("zoom"): prev["zoom"] = [prev["zoom"][0], s["zoom"][1]]
            continue
        s["_g"] = m.group(2) if m else None; shots.append(s)
    for s in shots: s.pop("_g", None)
    edit["shots"] = shots
    return hook, removed


def plan(a):
    import styles
    a.style = styles.resolve(a.style or styles.DEFAULT)["id"]  # number, name, old name or tag
    profiles = json.loads((REF / "profiles.json").read_text())
    prof = json.loads(json.dumps(profiles[a.style])); brand = {}
    if a.brand:  # brand kit overrides: {"accent","ink","card","captionFont","heroFont","logo"}
        b = brand = json.loads(Path(a.brand).read_text(encoding="utf-8"))
        prof["theme"].update({k: b[k] for k in ("accent", "ink", "card") if k in b})
        if "captionFont" in b: prof["captions"]["font"] = b["captionFont"]
        if "heroFont" in b: prof["captions"]["heroFont"] = b["heroFont"]
    words = load_words(a.words)
    edit = json.loads(Path(a.edit).read_text(encoding="utf-8")); before = json.dumps(edit)
    hook, removed = take_over_text(edit)
    if brand.get("card"):  # the brand's card colour replaces the style's own
        for s in edit["shots"]:
            if s.get("shade", 0) >= .9: s["bg"] = brand["card"]
    rows = shot_table(edit)
    if words and words[-1]["s"] > rows[-1][1] + .5:
        raise ValueError(f"Word times run to {words[-1]['s']:.1f}s but the edit is {rows[-1][1]:.1f}s long, so captions would drift. Use the words.json that `dna plan` or `motion roughcut` wrote next to edit.json")
    house = prof.get("director") == "house"
    if house:  # room after the last word for the end card
        edit["tail"] = max(edit.get("tail", 0), 40)
    cards = [[round(t0, 3), round(t1, 3)] for t0, t1, s in rows if s.get("shade", 0) >= .9]
    hero = [norm(h) for h in a.hero.split(",") if norm(h)] if a.hero else auto_hero(words, max(2, int(rows[-1][1] / 4)))
    cap = {**prof["captions"], "words": words, "hero": hero, "skip": cards}
    if not a.hero: cap["heroAuto"] = True
    title_font = brand.get("titleFont", brand.get("heroFont", prof["captions"].get("heroFont", "Italic")))
    els = []
    if house:
        from motion import director
        cap["breaks"] = [round(t0, 3) for t0, _, _ in rows[1:]]
        from motion import storyboard as SB
        board = json.loads(Path(a.storyboard).read_text(encoding="utf-8")) if a.storyboard else SB.scenes(words, .5, rows[-1][1])
        els = director.direct(words, board, set(hero), STOP, rows[-1][1] + edit["tail"] / 24, a.title, brand.get("line", prof.get("line") if not a.brand else None))
        if a.brand:
            for e in els:
                if e["type"] == "endcard": e.update(word=brand.get("name", ""), handle=brand.get("handle", ""))
    elif a.title or hook:
        lines = [{"text": x.strip()} for x in (a.title or hook).split("|")]
        if len(lines) > 1: lines[-1].update(font=title_font, size=140, accent=True)
        first = rows[1][0] if len(rows) > 1 else 3.0
        els.append({"type": "title", "t": [0.0, round(min(max(first, 2.5), 4.0), 2)], "lines": lines, "size": 78, "y": 270, "outDur": .25})
        if a.title: els[-1]["why"] = "the hook, readable before the first cut"
        else: els[-1]["todo"] = "write the hook in the speaker's sharpest words (--title \"line|BIG WORD\")"
    for t0, t1, s in rows:  # every card entrance gets a transition, every card a placeholder the agent must art-direct
        if s.get("shade", 0) >= .9 and t0 > 0:
            if house: pass
            elif prof["transition"] == "wipe": els.append({"type": "wipe", "t": [round(t0 - .25, 2), round(t0 + .25, 2)], "color": prof["theme"].get("accent")})
            elif prof["transition"] == "glow": els.append({"type": "glow", "t": [round(t0, 2), round(t0 + .8, 2)]})
            if s.get("layers") or house: continue  # the engine already draws this card
            spoken = " ".join(w["w"] for w in words if t0 <= w["s"] < t1)
            els.append({"type": "text", "t": [round(t0 + .05, 2), round(t1, 2)], "text": spoken[:40] or "TODO", "size": 110, "y": 900, "in": "pop-oversize", "out": "accel-up", "todo": "art-direct: replace with stat/grid/bars/arrow that SHOWS this line"})
    if brand.get("logo"):
        els.append({"type": "image", "src": brand["logo"], "t": [0.0, round(rows[-1][1], 2)], "x": 820, "y": 110, "w": 180, "h": 180, "fit": "contain", "push": 0, "in": "pop-oversize", "out": "cut", "why": "logo holds to the last frame"})
    motion = {"fps": 24, "style": a.style, "theme": prof["theme"], "captions": cap, "elements": els, "finish": prof["finish"], "sfx": True}
    if house: motion["storyboard"] = board
    if any(e.get("behind") for e in els): motion["matte"] = "matte.mp4"  # motion matte writes it after the build
    Path(a.out).write_text(json.dumps(motion, indent=1, ensure_ascii=False), encoding="utf-8")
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
    if json.dumps(edit) != before:
        Path(a.edit).with_suffix(".before-motion.json").write_text(before, encoding="utf-8")
        Path(a.edit).write_text(json.dumps(edit, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"motion": a.out, "hero": hero, "cards": cards, "elements": len(els), "camera_written": bool(a.camera), "duplicate_text_removed": removed}))


def lint(a):
    issues, warn = lint_issues(a)
    print(json.dumps({"issues": issues, "warnings": warn}, indent=1, ensure_ascii=False))
    if issues: sys.exit(1)


def lint_issues(a):
    from motion import craft
    m = json.loads(Path(a.motion).read_text(encoding="utf-8")); edit = json.loads(Path(a.edit).read_text(encoding="utf-8")) if a.edit else None
    issues, warn = [], []
    for i, el in enumerate(m.get("elements", [])):
        tag = f"element {i + 1} ({el['type']})"
        if el.get("todo"): issues.append(f"{tag}: unresolved TODO — {el['todo']}")
        if el["t"][1] - el["t"][0] < .25 and not (el["type"] == "look" and el.get("kind") in ("invert", "silhouette")): issues.append(f"{tag}: on screen < 0.25 s")
        if el["type"] in ("text", "stat", "title", "bars", "grid", "lower") and el.get("out") == "cut" and not el.get("why"):
            warn.append(f"{tag}: hard-cut exit without 'why' (fine on a picture cut)")
        if el.get("in") == "fade" or el.get("out") == "fade": issues.append(f"{tag}: fades are not an entrance; arrive by moving (motionmaxxing)")
    cap = m.get("captions")
    if cap:
        if not cap.get("words"): issues.append("captions: no word timings (hard rule: no speech timing, no text)")
        low = 260 if cap.get("behind") is True and "y" not in cap.get("behindStyle", {}) else 900  # behind the speaker, captions belong at head height
        if not (low <= cap.get("y", 1370) <= 1520): issues.append(f"captions: y outside {low}-1520")
        if len(cap.get("hero", [])) > max(3, len(cap["words"]) // (6 if cap.get("preset") == "lockup" else 10)): warn.append("captions: too many hero words; emphasis is spent, not spread")
    if edit:
        rows = shot_table(edit)
        talk = [(t0, t1, s) for t0, t1, s in rows if s.get("shade", 0) < .9]
        still = [f"{t0:.1f}-{t1:.1f}s" for t0, t1, s in talk if (t1 - t0) > 1.2 and not (s.get("move") or s.get("cam") or (s.get("zoom") and abs(s["zoom"][1] - s["zoom"][0]) > .03))]
        if still: issues.append("camera: talking shots > 1.2 s with no real move: " + ", ".join(still))
        tot = rows[-1][1]; cov = sum(t1 - t0 for t0, t1, s in rows if s.get("shade", 0) >= .9 or s.get("layers"))
        if not m.get("elements") and cov == 0: issues.append("no motion graphics at all; DNA needs at least one shown idea")
        drawn = sum(1 for s in edit["shots"] if s.get("shade", 0) < .9 for l in s.get("layers", []) if l.get("kind", "text") == "text" and "image" not in l)
        if drawn and cap: issues.append(f"captions: {drawn} text layers in edit.json sit on top of the motion captions, so words show twice. Run motion plan again or empty those layers")
    faces = None
    if a.video:
        times = sorted({round(t, 1) for e in m.get("elements", []) if e.get("type") in craft.REQUIRED and craft.bbox(e) for t in (e["t"][0] + .4, (e["t"][0] + e["t"][1]) / 2)})
        faces = craft.find_faces(a.video, times)
        if times and not faces: warn.append("face check: no face found in the sampled frames, so check face cover by eye")
    more = craft.check(m, rows[-1][1] + edit.get("tail", 0) / 24 if edit else None, rows if edit else None, faces)
    issues += more[0]; warn += more[1]
    from motion import zones
    try:  # the drawing itself is measured, by the same function as the final gate
        with zones.stage(m, Path(a.motion).parent) as tab: issues += [f"safe zone: {x}" for x in zones.safe(tab, m)]
    except Exception as e: warn.append(f"safe zone: not measured, because the graphics could not be drawn ({str(e).splitlines()[0][:120] if str(e) else type(e).__name__})")
    return issues, warn


def layer(a, st):
    from motion import craft, editor
    path = Path(a.motion) if a.motion else st.base / "motion.json"; st.check(path.is_file(), f"No plan at {path}")
    names = lambda m: [f"{i + 1}. {e['type']} {e['t'][0]:.2f} to {e['t'][1]:.2f} s  {e.get('text') or e.get('title') or e.get('name') or ''}" for i, e in enumerate(m.get("elements", []))]
    if a.do == "list": return print("\n".join(names(json.loads(path.read_text(encoding="utf-8")))) or "No layers yet")
    st.check(len(a.rest) == {"add": 1, "set": 2, "remove": 1}[a.do], "Use: add JSON | set NUMBER JSON | remove NUMBER")
    new = None
    if a.do != "remove":
        raw = a.rest[-1]; raw = sys.stdin.read() if raw == "-" else Path(raw).read_text(encoding="utf-8-sig") if not raw.lstrip().startswith("{") else raw
        try: new = json.loads(raw)
        except ValueError as e: raise SystemExit(f"The layer is not valid JSON: {e}")
        st.check(isinstance(new, dict), "A layer is one JSON object")

    def change(m):
        els = m.setdefault("elements", []); old = None
        if a.do != "add":
            st.check(a.rest[0].isdigit() and 1 <= int(a.rest[0]) <= len(els), f"There is no layer {a.rest[0]}. Layers:\n" + "\n".join(names(m))); old = els[int(a.rest[0]) - 1]
        if a.do == "remove": els.remove(old); return old
        e = {**(old or {}), **new}; known = set(craft.REQUIRED)
        st.check(e.get("type") in known, f"Unknown layer type {e.get('type')!r}. Known: {', '.join(sorted(known))}")
        t = e.get("t"); st.check(isinstance(t, list) and len(t) == 2 and all(isinstance(x, (int, float)) for x in t) and t[0] < t[1], 'Every layer needs "t": [start, end] in seconds')
        missing = [k for k in craft.REQUIRED.get(e["type"], []) if k not in e]; st.check(not missing, f"{e['type']} needs {', '.join(missing)}")
        st.check(bool(e.get("why")) or e["type"] in craft.DECOR, 'Every layer needs a "why": the spoken idea it shows')
        if (e.get("behind") or e["type"] == "look" and e.get("on", "all") != "all") and not m.get("matte"):
            if (path.parent / "matte.mp4").is_file(): m["matte"] = "matte.mp4"
            else: print("This layer needs the speaker cut out: run `motion matte` on work/PROJECT/source.mp4", file=sys.stderr)
        if old: els[els.index(old)] = e
        else: els.append(e)
        return e
    e = editor.edit_layers(path, change); verb = {"add": "added", "set": "changed", "remove": "removed"}[a.do]
    what = e.get("text") or e.get("title") or e.get("name") or ""
    editor.note(st.base, a.by, f"{verb} {e['type']}{': ' + str(what) if what else ''}{' (' + e['why'] + ')' if a.do == 'add' and e.get('why') else ''}", e["t"][0], {"type": e["type"], "t": round(e["t"][0], 3)})
    print(f"{verb} {e['type']} at {e['t'][0]:.2f} s")


def main(argv, leave=True):
    p = argparse.ArgumentParser(prog="cc.py motion"); sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reframe"); r.add_argument("src"); r.add_argument("out"); r.add_argument("--headroom", default="auto"); r.add_argument("--prefer", default="speaker", choices=["speaker", "largest", "left", "right"]); r.add_argument("--hold", default="2.0")
    q = sub.add_parser("plan"); q.add_argument("--style", help="number, name or tag. Default: the Cut & Code house look"); q.add_argument("--words", required=True); q.add_argument("--edit", required=True)
    q.add_argument("--out", required=True); q.add_argument("--hero"); q.add_argument("--title", help="Hook title, lines split with |"); q.add_argument("--brand"); q.add_argument("--storyboard", help="storyboard.json from `motion storyboard`, with every scene decided")
    q.add_argument("--camera", action="store_true", help="also write eased camera moves into edit.json"); q.add_argument("--focus", help="x,y of the face in output px")
    l = sub.add_parser("lint"); l.add_argument("--motion", required=True); l.add_argument("--edit"); l.add_argument("--video", help="built source.mp4: also checks that nothing covers the speaker's face")
    d = sub.add_parser("render"); d.add_argument("project"); d.add_argument("--motion", required=True); d.add_argument("--width", type=int, choices=[540, 1080], default=540); d.add_argument("--approved-revision"); d.add_argument("--sfx-peak", type=float, help="how loud the loudest sound effect is, in dBFS (0 is full scale, -45 is nearly silent). Saved in motion.json")
    bd = sub.add_parser("board"); bd.add_argument("project"); bd.add_argument("--motion", required=True); bd.add_argument("--out", required=True); bd.add_argument("--at", help="times in seconds, split with commas"); bd.add_argument("--tile", type=int, default=270)
    mt = sub.add_parser("matte"); mt.add_argument("src"); mt.add_argument("out"); mt.add_argument("--model")
    rc = sub.add_parser("roughcut"); rc.add_argument("--words", required=True); rc.add_argument("--out", required=True); rc.add_argument("--gap", default="0.4"); rc.add_argument("--pad", default="0.12"); rc.add_argument("--start"); rc.add_argument("--end")
    pr = sub.add_parser("prep", help="step 1: time every word from the sound, then cut the pauses"); pr.add_argument("--video", type=Path, required=True); pr.add_argument("--words", help="optional .srt or words.json. Used for spelling only. Without it the words are written from the voice"); pr.add_argument("--out", required=True); pr.add_argument("--gap", type=float, default=.3, help="cut pauses longer than this many seconds"); pr.add_argument("--language", help="en, hi, gu ... Default: detected from the voice"); pr.add_argument("--native-script", action="store_true", help="keep Hindi in Devanagari instead of Latin letters")
    sb = sub.add_parser("storyboard", help="step 2: plan every scene before any layer is made"); sb.add_argument("--words", required=True); sb.add_argument("--joins"); sb.add_argument("--out", required=True); sb.add_argument("--length", type=float, help="seconds of the clean video"); sb.add_argument("--share", type=float, default=.5, help="part of the reel that is pure motion graphics")
    sy = sub.add_parser("sync", help="listen to the built reel and compare it with the captions"); sy.add_argument("project")
    qc = sub.add_parser("qc", help="the last gate: eight checks on the finished file, one report"); qc.add_argument("project"); qc.add_argument("--video", help="default: the newest final export"); qc.add_argument("--preview", action="store_true", help="check the newest preview instead; its size is not checked"); qc.add_argument("--language", help="en, hi, gu ... Default: detected from the voice")
    e = sub.add_parser("editor"); e.add_argument("project"); e.add_argument("--motion", required=True); e.add_argument("--port", type=int, default=0); e.add_argument("--no-open", action="store_true")
    so = sub.add_parser("sounds", help="list the sound pack, or rebuild it from the owner's library"); so.add_argument("--build", help="cuts.json: which part of which file becomes which kind"); so.add_argument("--library", help="folder the cuts are taken from (read only)")
    nt = sub.add_parser("note", help="write one line to the Studio activity log, so the user sees what you are doing"); nt.add_argument("project"); nt.add_argument("text"); nt.add_argument("--by", default="Agent"); nt.add_argument("--at", type=float, help="reel time in seconds this is about")
    ly = sub.add_parser("layer", help="add, change or remove ONE layer, so the user watches it happen in the Studio")
    ly.add_argument("project"); ly.add_argument("do", choices=["add", "set", "remove", "list"]); ly.add_argument("rest", nargs="*", help="add JSON | set NUMBER JSON | remove NUMBER. JSON may be a file name, or - for standard input")
    ly.add_argument("--by", default="Agent"); ly.add_argument("--motion", help="default: work/PROJECT/motion.json")
    a = p.parse_args(argv)
    if a.cmd == "reframe":
        import subprocess as sp
        sys.exit(sp.call([sys.executable, str(HERE / "reframe.py"), a.src, a.out, "--headroom", a.headroom, "--hold", a.hold, "--prefer", a.prefer]))
    if a.cmd == "matte":
        import subprocess as sp
        code = sp.call([sys.executable, str(HERE / "matte.py"), a.src, a.out] + (["--model", a.model] if a.model else []))
        if code or leave: sys.exit(code)
        return
    if a.cmd == "roughcut":
        from motion import roughcut
        return roughcut.run(a)
    if a.cmd == "prep":
        from motion import prep
        if not a.video.is_file(): raise ValueError(f"Video not found: {a.video}")
        return print(json.dumps(prep.prepare(a.video, load_words(a.words) if a.words else None, a.out, a.gap, a.language, not a.native_script), indent=1, ensure_ascii=False))
    if a.cmd == "storyboard":
        from motion import storyboard
        return storyboard.write(load_words(a.words), json.loads(Path(a.joins).read_text()) if a.joins else [], a.out, a.length, a.share)
    if a.cmd == "plan": return plan(a)
    if a.cmd == "lint": return lint(a)
    if a.cmd == "sounds":
        from motion import sfxpack
        if a.build:
            if not a.library: raise SystemExit("--build needs --library: the folder the sounds are cut from")
            sfxpack.build(json.loads(Path(a.build).read_text(encoding="utf-8")), a.library)
        f = sfxpack.DIR / "pack.json"
        rows = json.loads(f.read_text(encoding="utf-8"))["sounds"] if f.is_file() else []
        print(json.dumps({"folder": str(sfxpack.DIR), "sounds": [{k: r[k] for k in ("kind", "file", "seconds", "from")} for r in rows]}, indent=1)); return
    import studio as st
    st.check(re.fullmatch("[a-zA-Z0-9_-]+", a.project), "Use a simple project name")
    st.base = st.WORK / a.project
    if a.cmd == "note":
        from motion import editor
        st.check((st.base / "project.json").is_file(), f"No project at {st.base}")
        return editor.note(st.base, a.by, a.text, a.at)
    if a.cmd == "sync":
        from motion import prep
        r = prep.check(st.base); print(json.dumps(r, indent=1, ensure_ascii=False)); sys.exit(0 if r["ok"] else 1)
    if a.cmd == "qc":
        from motion import qc
        st.check((st.base / "project.json").is_file(), f"No project at {st.base}")
        sys.exit(qc.run(st.base, a.video, a.preview, a.language))
    if a.cmd == "layer": return layer(a, st)
    if a.cmd == "render":
        if a.sfx_peak is not None:
            m = json.loads(Path(a.motion).read_text(encoding="utf-8")); m["sfxPeak"] = a.sfx_peak
            Path(a.motion).write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
        from motion import render as R
        return R.render(st.base, a.motion, 1080 if a.approved_revision else a.width, a.approved_revision)
    if a.cmd == "board":
        from motion import render as R
        return R.board(st.base, a.motion, a.out, [float(x) for x in a.at.split(",")] if a.at else None, a.tile)
    if a.cmd == "editor":
        from motion import editor
        return editor.serve(st.base, Path(a.motion).resolve(), a.port, not a.no_open)

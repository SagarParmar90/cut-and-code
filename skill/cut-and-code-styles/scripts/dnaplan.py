#!/usr/bin/env python3
"""Editing-DNA planner: speech-timed scaffold + lint for Cut & Code edits.

plan : words.json|SRT + style  ->  edit.json (24 fps recipe) + cuesheet.md/json
lint : edit.json + style       ->  report of departures from the style's DNA

The scaffold applies the measured rules in references/dna/<style>.json
(caption chunking, hero-keyword emphasis, card cadence, zoom alternation,
SFX cues). It is a first pass: the agent still chooses B-roll, rewrites the
hook title and adds the motion graphics described in references/dna/<style>.md.
Standard library only.
"""
import argparse, json, re, statistics, sys, unicodedata
from pathlib import Path

FPS = 24
HERE = Path(__file__).resolve().parent
DNA = HERE.parent / "references" / "dna"
STOP = set("""a an the and or but so if then than that this these those of to in on at by for with from as is are was
were be been being am it its it's i i'm i've i'd you your you're we they he she them his her our their my me not no
do does did done have has had will would can could should just very really like about into over up out what when
where who how why which there here also too more most some any all""".split())
TERMINAL = (".", "?", "!", "…", "।", "॥")


def die(msg):
    sys.exit("dnaplan: " + msg)


def load_dna(style):
    key = str(style).strip().casefold()
    for f in DNA.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        names = [d["id"], *d.get("legacy", [])]
        if key in names or key == d["id"].replace("-", " "):
            return d
    try:  # numbers, display names and tags (for example "podcast") resolve through the style catalogue
        import styles
        return json.loads((DNA / (styles.resolve(style)["id"] + ".json")).read_text(encoding="utf-8"))
    except ValueError:
        pass
    die("unknown style %r. Known: %s" % (style, ", ".join(sorted(p.stem for p in DNA.glob("*.json")))))


# ---------- words ----------
def ts(s):
    h, m, rest = s.replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest)


def read_words(path):
    p = Path(path)
    text = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() == ".srt":
        words = []
        for block in re.split(r"\n\s*\n", text.strip()):
            lines = block.strip().splitlines()
            m = next((re.match(r"(\S+)\s*-->\s*(\S+)", l) for l in lines if "-->" in l), None)
            if not m:
                continue
            a, b = ts(m.group(1)), ts(m.group(2))
            toks = " ".join(l for l in lines if "-->" not in l and not l.strip().isdigit()).split()
            if not toks:
                continue
            wts = [max(1, len(t)) for t in toks]  # interpolate by character weight
            tot, t = sum(wts), a
            for tok, w in zip(toks, wts):
                d = (b - a) * w / tot
                words.append(dict(w=tok, s=round(t, 3), e=round(t + d, 3)))
                t += d
        return words
    data = json.loads(text)
    data = data.get("words", data) if isinstance(data, dict) else data
    out = []
    for x in data:
        w = x.get("w", x.get("word", x.get("text")))
        s, e = x.get("s", x.get("start")), x.get("e", x.get("end"))
        if w is None or s is None or e is None:
            die("each word needs w/word, s/start and e/end in seconds")
        out.append(dict(w=str(w).strip(), s=float(s), e=float(e)))
    out = [x for x in out if x["w"]]
    if any(b["s"] < a["s"] for a, b in zip(out, out[1:])):
        die("words must be in time order")
    return out


def clean(w):
    ok = lambda ch: ch in "$€£₹%_" or unicodedata.category(ch)[0] in "LNM"
    a, b = 0, len(w)
    while a < b and not ok(w[a]):
        a += 1
    while b > a and not ok(w[b - 1]):
        b -= 1
    return w[a:b].lower()


def is_num(w):
    return bool(re.search(r"\d", w))


# ---------- chunking ----------
def chunks(words, cfg):
    lo, hi = cfg["chunk_words"] if isinstance(cfg["chunk_words"], list) else (cfg["chunk_words"],) * 2
    out, cur = [], []

    def flush():
        nonlocal cur
        if cur:
            out.append(cur)
            cur = []

    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        brk = nxt is None or w["w"].endswith(TERMINAL) or nxt["s"] - w["e"] > 0.45
        soft = w["w"].endswith((",", ";", ":"))
        full = len(cur) >= hi
        if len(cur) >= lo and clean(w["w"]) in STOP and not full and not brk and not soft:
            continue  # do not end on a function word if we can extend
        if brk or full or (soft and len(cur) >= lo) or (len(cur) >= lo and lo == hi):
            flush()
    flush()
    return [dict(words=c, s=c[0]["s"], e=c[-1]["e"], phrase_end=c[-1]["w"].endswith(TERMINAL)) for c in out]


def keyword(chunk):
    best, score = None, -1
    for w in chunk["words"]:
        c = clean(w["w"])
        weak = c in STOP or "'" in c or "’" in c
        sc = (3 if is_num(c) else 0) + (0 if weak else 2) + min(len(c), 12) / 12
        if sc > score:
            best, score = w, sc
    return best


def fmt(text, case):
    if not text.isascii():
        return text  # keep joined scripts untouched
    if case == "upper":
        return text.upper()
    if case == "lower":
        return text.lower()
    if case == "title":
        return text.title()
    return text


def f(sec):
    return int(round(sec * FPS))


# ---------- planning ----------
def layer(dna_c, text, delay, **over):
    l = dict(text=text, x=dna_c.get("x", 90), y=dna_c.get("y", 1200), w=dna_c.get("w", 900), h=dna_c.get("h", 120),
             size=dna_c.get("size", 80), color=dna_c.get("color", "#FFFFFF"), font=dna_c.get("font", "Strong"),
             align=dna_c.get("align", "center"), motion=dna_c.get("motion", "Pop"), speed=dna_c.get("speed", 0.14),
             delay=round(max(0, delay), 3))
    if dna_c.get("rotation"):
        l["rotation"] = dna_c["rotation"]
    l.update(over)
    return l


def plan(style, words, tighten, title):
    D = load_dna(style)
    pace, cap, cards, hook = D["pace"], D["captions"], D.get("cards"), D.get("hook") or {}
    emp = cap.get("emphasis") or {}
    mode = cap["mode"]
    if not words:
        die("no words")
    cs = chunks(words, cap)
    lo, hi = pace["visual_shot_s"]
    # visual groups
    groups, cur = [], []
    for c in cs:
        cur.append(c)
        dur = c["e"] - cur[0]["s"]
        if (dur >= lo and (c["phrase_end"] or dur >= hi * 0.75)) or dur >= hi:
            groups.append(cur)
            cur = []
    if cur:
        if groups and cur[-1]["e"] - cur[0]["s"] < lo * 0.5:
            groups[-1].extend(cur)
        else:
            groups.append(cur)
    zc = pace["zoom_cycle"]
    shots, cues, summary = [], [], []
    ncard = 0
    # hook shot merges the first chunks up to hook.dur_s
    hook_n = 0
    if hook.get("title"):
        t0, acc = cs[0]["s"], 0
        for c in groups[0]:
            acc += 1
            if c["e"] - t0 >= hook.get("dur_s", 2):
                break
        hook_n = acc
    for gi, g in enumerate(groups):
        g0, g1 = g[0]["s"], g[-1]["e"]
        zoom = zc[gi % len(zc)]
        is_card = False
        if cards and cards.get("every_groups") and 0 < gi < len(groups) - 1:
            if cards.get("only_for") == "number":
                is_card = any(is_num(w["w"]) for c in g for w in c["words"]) and gi % cards["every_groups"] == cards["every_groups"] - 1
            else:
                is_card = gi % cards["every_groups"] == cards["every_groups"] - 1
        entry = dict(group=gi + 1, t0=round(g0, 2), t1=round(g1, 2), type="card" if is_card else "footage")
        sub = []
        if gi == 0 and hook_n:
            htxt = " ".join(w["w"] for w in g[0]["words"])
            toks = " ".join(w["w"] for c in g for w in c["words"]).split()[: hook.get("words", 3)]
            if hook.get("pick") == "keyword":
                kw0 = keyword(dict(words=[w for c in g[:2] for w in c["words"]]))
                toks = [kw0["w"]]
            htxt = fmt(" ".join(toks).rstrip(".,"), hook.get("case", "upper"))
            lay = layer(dict(hook, y=hook.get("y", 230)), htxt, 0, size=hook.get("size", 120), font=hook.get("font", "Strong"),
                        motion="Pop", speed=0.12, color=hook.get("color", "#FFFFFF"), align=hook.get("align", "center"))
            if hook.get("arc"):
                lay["arc"] = hook["arc"]
            sub.append(dict(s=g0, e=g[hook_n - 1]["e"], layers=[lay], name="Hook title"))
            rest = g[hook_n:]
            entry["note"] = "hook title: rewrite in the speaker's own sharpest 2-3 words"
            g_rest = rest
        else:
            g_rest = g
        if is_card and g_rest:
            ncard += 1
            bg = cards["bg"] if ncard % 2 else cards.get("bg_alt", cards["bg"])
            # a card is short (DNA: 0.6-2.2 s). Chunks beyond that return to footage.
            k, acc = 0, 0.0
            for c in g_rest:
                if k and acc + (c["e"] - c["s"]) > cards.get("max_s", 2.2):
                    break
                acc += c["e"] - c["s"]
                k += 1
            card_chunks, g_rest = g_rest[:k], g_rest[k:]
            for ci_, c in enumerate(card_chunks):
                txt = " ".join(w["w"] for w in c["words"])
                words_ = txt.split()
                if len(words_) > cards.get("max_words", 4):
                    words_ = words_[: cards["max_words"]]
                txt = fmt(" ".join(words_).rstrip(",."), "upper" if cards.get("font") in ("Poster",) else "sentence")
                ls = [layer(cards, txt, 0, rotation=cards.get("rotation", 0))]
                kw = keyword(c)
                if cards.get("accent_second_line") and kw and len(words_) > 1 and D.get("accent"):
                    ac = D["accent"]
                    head = " ".join(w for w in words_ if clean(w) != clean(kw["w"])) or txt
                    ls = [layer(cards, head, 0, y=cards["y"] - 40, size=int(cards["size"] * 0.7)),
                          layer(cards, kw["w"].rstrip(",."), (kw["s"] - c["s"]) + 0.08, y=cards["y"] + 120, size=ac["size"],
                                font=ac["font"], color=ac["color"], motion="Rise")]
                sub.append(dict(s=c["s"] - cards.get("pad_before_s", 0.08), e=c["e"], layers=ls, bg=bg, shade=cards.get("shade", 1), name="Card"))
                if ci_ == 0:
                    cues.append(dict(t=round(c["s"] - 0.05, 2), type=D["sfx"].get("cut_to_card", "whoosh"), why="cut into card"))
                if any(is_num(w["w"]) for w in c["words"]):
                    cues.append(dict(t=round(c["s"] + 0.1, 2), type=D["sfx"].get("number", "ding"), why="number"))
            entry["broll_slot"] = D["broll"]["note"] if D.get("broll") and cards.get("every_groups") else None
        if not g_rest:
            pass
        elif mode == "replace":
            hero_done = 0
            kc = max(g_rest, key=lambda c: keyword(c) and (is_num(keyword(c)["w"]) * 3 + len(clean(keyword(c)["w"]))), default=None)
            for c in g_rest:
                txt = fmt(" ".join(w["w"] for w in c["words"]).rstrip(","), cap["case"])
                ls = [layer(cap, txt, 0)]
                if emp and c is kc and hero_done < emp.get("max_per_group", 1) and len(clean(keyword(c)["w"])) > 2:
                    kw = keyword(c)
                    rest = " ".join(w["w"] for w in c["words"] if w is not kw)
                    ek = {k: v for k, v in emp.items() if k in ("font", "size", "color", "y", "rotation", "w", "h")}
                    hero = layer(dict(cap, **ek), fmt(kw["w"].rstrip(",."), emp.get("case", "upper")), kw["s"] - c["s"], **{"align": cap["align"]})
                    ls = ([layer(cap, fmt(rest, cap["case"]), 0, y=hero["y"] - 150)] if rest else []) + [hero]
                    hero_done += 1
                    cues.append(dict(t=round(kw["s"], 2), type=D["sfx"].get("number", "ding") if is_num(kw["w"]) else D["sfx"].get("keyword", "pop"), why="hero keyword '%s'" % kw["w"].rstrip(",.")))
                sub.append(dict(s=c["s"], e=c["e"], layers=ls, name="Caption"))
        else:  # accumulate | keywords : one shot, layers persist until the cut
            ls, stack = [], D.get("stack_y", [cap["y"]])
            kcs = sorted(g_rest, key=lambda c: -(is_num(keyword(c)["w"]) * 3 + len(clean(keyword(c)["w"]))))[: emp.get("max_per_group", 1)] if emp else []
            ci = 0
            for i, c in enumerate(g_rest):
                kw = keyword(c)
                delay = c["s"] - g_rest[0]["s"]
                if c in kcs and len(clean(kw["w"])) > 2:
                    cols = emp.get("colors") or [emp.get("color", "#FFFFFF")]
                    ek = {k: v for k, v in emp.items() if k in ("font", "size", "color", "y", "rotation", "w", "h")}
                    ek["color"] = cols[ci % len(cols)]
                    ls.append(layer(dict(cap, **ek), fmt(kw["w"].rstrip(",."), emp.get("case", "lower")), (kw["s"] - g_rest[0]["s"]), motion="Pop", speed=0.12, align="left" if ci % 2 == 0 else "right"))
                    ci += 1
                    cues.append(dict(t=round(kw["s"], 2), type=D["sfx"].get("keyword", D["sfx"].get("emphasis", "pop")), why="hero keyword '%s'" % kw["w"].rstrip(",.")))
                elif mode == "accumulate":
                    ac = D.get("accent")
                    over = dict(y=stack[i % len(stack)] if stack else cap["y"], x=cap["x"] + (60 * (i % 2)), w=cap["w"] - 60 * (i % 2))
                    if ac and ac.get("use") == "connectives" and i % 2 == 1:
                        over.update(font=ac["font"], size=ac["size"], color=ac["color"])
                    ls.append(layer(cap, fmt(" ".join(w["w"] for w in c["words"]).rstrip(","), cap["case"]), delay, **over))
            ls = ls[:4]  # max 4 layers per shot (rule 2: one idea per screen)
            sub.append(dict(s=g_rest[0]["s"], e=g_rest[-1]["e"], layers=ls, name="Beat"))
        # zoom ramp across sub-shots
        span = max(1e-6, g1 - g0)
        for sh in sub:
            fa = min(1.0, max(0.0, (sh["s"] - g0) / span))
            fb = min(1.0, max(0.0, (sh["e"] - g0) / span))
            a = zoom[0] + (zoom[1] - zoom[0]) * fa
            b = zoom[0] + (zoom[1] - zoom[0]) * fb
            sh["zoom"] = [round(a, 3), round(b, 3)]
            sh["group"] = gi + 1
        shots.extend(sub)
        summary.append(entry)
        if D.get("broll") and not is_card and D["broll"].get("every_groups") and gi % D["broll"]["every_groups"] == D["broll"]["every_groups"] - 1 and gi > 0:
            entry["broll_slot"] = D["broll"]["note"]
    # frames: continuous unless the gap exceeds `tighten`
    out, prev_end, lead = [], 0, 0.04
    for i, sh in enumerate(shots):
        a = max(prev_end, f(sh["s"] - lead))
        nxt = shots[i + 1] if i + 1 < len(shots) else None
        if nxt is None:
            b = f(sh["e"] + 0.3)
        else:
            gap = nxt["s"] - sh["e"]
            b = f(nxt["s"] - lead) if gap <= tighten else f(sh["e"] + 0.12)
        b = max(b, a + 3)
        o = dict(frames=[a, b], name="%s %d.%d" % (sh["name"], sh["group"], i + 1), zoom=sh["zoom"], layers=sh["layers"])
        if "bg" in sh:
            o.update(bg=sh["bg"], shade=sh["shade"])
        out.append(o)
        prev_end = b
    # first shot must begin at the first spoken word minus lead
    edit = dict(title=title[:100], style=D["id"], music=D["music"], effects=D["effects"], tail=8, shots=out)
    return D, edit, summary, cues


def remap_words(words, edit):
    """Word times on the edit's OUTPUT timeline. Shots drop silences, so raw times drift after the first cut."""
    out, t, i = [], 0.0, 0
    for sh in edit["shots"]:
        a, b = (x / FPS for x in sh["frames"])
        while i < len(words) and words[i]["s"] < b:
            w = words[i]
            i += 1
            if w["e"] <= a:
                continue
            s = max(w["s"], a)
            out.append(dict(w=w["w"], s=round(t + s - a, 3), e=round(t + min(max(w["e"], s + 0.04), b) - a, 3)))
        t += b - a
    return out


def through_cut(edit, cut):
    """Shots planned on a rough cut's timeline, expressed in SOURCE frames so `build` reads the raw video correctly."""
    segs, t = [], 0
    for s in cut["shots"]:
        a, b = s["frames"]
        segs.append((t, t + b - a, a))
        t += b - a
    shots = []
    for sh in edit["shots"]:
        a, b = sh["frames"]
        for t0, t1, src in segs:
            x, y = max(a, t0), min(b, t1)
            if y <= x:
                continue
            piece = json.loads(json.dumps(sh))
            piece["frames"] = [src + x - t0, src + y - t0]
            gone = (x - a) / FPS
            keep = []
            for l in piece.get("layers", []):
                if l.get("delay", 0) >= (y - a) / FPS:
                    continue
                if gone:
                    if l.get("delay", 0) < gone:
                        l["motion"] = "Still"
                    l["delay"] = round(max(0, l.get("delay", 0) - gone), 3)
                keep.append(l)
            piece["layers"] = keep
            shots.append(piece)
    if not shots:
        die("the rough cut and the word timings do not overlap")
    return dict(edit, shots=shots)


def write_cues(path, D, edit, summary, cues):
    cues = sorted(cues, key=lambda c: c["t"])
    n, tot = len(edit["shots"]), edit["shots"][-1]["frames"][1] / FPS
    lines = ["# Cue sheet (%s)" % D["name"], "",
             "Shots: %d, source span %.1f s. Engine `effects=%s` already adds whooshes on cuts and pops on entrances; the list below is what to place or verify by ear." % (n, tot, D["effects"]), "",
             "## Visual groups", "", "| # | start | end | type | note |", "|---|---|---|---|---|"]
    for g in summary:
        lines.append("| %d | %.2f | %.2f | %s | %s |" % (g["group"], g["t0"], g["t1"], g["type"], (g.get("broll_slot") or g.get("note") or "")[:110]))
    lines += ["", "## SFX cues", "", "| time | cue | why |", "|---|---|---|"] + ["| %.2f | %s | %s |" % (c["t"], c["type"], c["why"]) for c in cues]
    lines += ["", "## Still manual (see references/dna/%s.md)" % D["id"], "- B-roll / evidence for each slot above", "- Rewrite the hook title", "- Motion graphics (shapes, diagrams) with a stated reason", "- Verify every text layer lands on its spoken word"]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------- lint ----------
def lint(edit, D):
    issues, warn = [], []
    shots = edit["shots"]
    prev = 0
    for i, s in enumerate(shots, 1):
        a, b = s["frames"]
        if a < prev:
            issues.append("shot %d overlaps previous" % i)
        prev = b
        dur = (b - a) / FPS
        texts = [l for l in s.get("layers", []) if l.get("kind", "text") == "text"]
        if len(s.get("layers", [])) > 4:
            warn.append("shot %d has %d layers: split it (one idea per screen)" % (i, len(s["layers"])))
        for l in texts:
            if l.get("delay", 0) >= dur:
                issues.append("shot %d layer '%s' appears after the shot ends" % (i, l.get("text", "")[:20]))
            if not s.get("bg") and l.get("y", 0) + l.get("h", 0) > 1540 and l.get("motion") != "Still":
                warn.append("shot %d text '%s' enters the bottom 380 px (platform UI zone)" % (i, l.get("text", "")[:20]))
            if l.get("x", 0) < 40 or l.get("x", 0) + l.get("w", 0) > 1040:
                warn.append("shot %d text '%s' leaves the 40 px side margin" % (i, l.get("text", "")[:20]))
    groups = [s for s in shots if not s.get("name", "").startswith("Caption")]
    lens = [(s["frames"][1] - s["frames"][0]) / FPS for s in shots]
    grp = {}
    for s in shots:
        m = re.search(r" (\d+)\.\d+$", s.get("name", ""))
        k = m.group(1) if m else id(s)
        grp[k] = grp.get(k, 0) + (s["frames"][1] - s["frames"][0]) / FPS
    glens = list(grp.values())
    zooms = [tuple(s.get("zoom", (1, 1))) for s in shots]
    if len(set(zooms)) < 2 and len(shots) > 4:
        warn.append("every shot has the same zoom: alternate scale on each cut (DNA zoom_cycle)")
    total = sum(lens)
    rate = len(glens) / total * 10 if total else 0
    lo, hi = D["pace"]["visual_shot_s"]
    med = statistics.median(glens)
    info = dict(recipe_shots=len(shots), visual_shots=len(glens), seconds=round(total, 1), visual_cuts_per_10s=round(rate, 1), median_visual_shot_s=round(med, 2), dna_visual_shot_s=[lo, hi])
    if med < lo * 0.7 or med > hi * 1.3:
        warn.append("median visual shot %.1f s is outside the DNA range %.1f-%.1f s" % (med, lo, hi))
    if not any(s.get("layers") for s in shots):
        issues.append("no text layers at all")
    if D.get("cards") and D["cards"].get("every_groups") and not any(s.get("bg") for s in shots) and total > 25:
        warn.append("DNA expects type cards (bg shots) about every %d groups; none found" % D["cards"]["every_groups"])
    return info, issues, warn


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--style", default="cut-and-code")
    p.add_argument("--words", required=True, help="words.json (w,s,e seconds) or .srt")
    p.add_argument("--out", type=Path, required=True, help="folder for edit.json and cuesheet.*")
    p.add_argument("--title", default="Cut and Code edit")
    p.add_argument("--tighten", type=float, default=0.6, help="remove silences longer than this many seconds (0 keeps all)")
    p.add_argument("--cut", type=Path, help="cut/edit.json from `motion roughcut` when --words is cut/words.json")
    l = sub.add_parser("lint")
    l.add_argument("--style", default="cut-and-code")
    l.add_argument("--edit", type=Path, required=True)
    a = ap.parse_args()
    if a.cmd == "plan":
        words = read_words(a.words)
        tighten = a.tighten if a.tighten > 0 else 1e9
        D, edit, summary, cues = plan(a.style, words, tighten, a.title)
        a.out.mkdir(parents=True, exist_ok=True)
        timed = remap_words(words, edit)
        if a.cut:
            edit = through_cut(edit, json.loads(a.cut.read_text(encoding="utf-8")))
        (a.out / "words.json").write_text(json.dumps(timed, indent=1, ensure_ascii=False), encoding="utf-8")
        (a.out / "edit.json").write_text(json.dumps(edit, indent=1, ensure_ascii=False), encoding="utf-8")
        write_cues(a.out / "cuesheet.md", D, edit, summary, cues)
        (a.out / "cuesheet.json").write_text(json.dumps(dict(groups=summary, sfx=sorted(cues, key=lambda c: c["t"])), indent=1), encoding="utf-8")
        info, issues, warn = lint(edit, D)
        print(json.dumps(dict(style=D["name"], wrote=str(a.out), **info, issues=issues, warnings=warn[:8]), indent=1))
    else:
        D = load_dna(a.style)
        info, issues, warn = lint(json.loads(a.edit.read_text(encoding="utf-8")), D)
        print(json.dumps(dict(style=D["name"], **info, issues=issues, warnings=warn), indent=1))
        sys.exit(1 if issues else 0)


if __name__ == "__main__":
    main()

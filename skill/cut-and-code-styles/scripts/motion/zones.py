"""Where the drawn pixels are. `motion lint` and `motion qc` both use this, so they can never disagree.

Boxes are measured on the real drawing, so rotation, outline, shadow, scale and movement all count. An element is
measured from the middle of its entrance to the middle of its exit: before and after that it is still arriving or
already leaving, and a slide has to start outside the frame.
"""
import json, tempfile
from pathlib import Path

TOP, REAR_TOP, BOTTOM, SIDE = 220, 180, 1520, 40   # y of the platform header, of words behind the head, of the buttons; side margin
SLACK = 2                                          # px, for soft edges
FAINT = 13                                         # alpha (of 255) below which a shadow is not visible
ROW = 7 / 24                                       # s a row of a list takes to arrive (it slides in, and overshoots a little)
STEP = 1 / 8                                       # seconds between two measurements
# elements that carry words. Full-frame grounds, looks, light, B-roll and the end card may fill the frame.
WORDS = {"text", "title", "stat", "lower", "tag", "pills", "steps", "prompt", "filecard", "rank", "equal", "absorb", "sheet", "giant", "bell"}
NOT_A_COVER = {"wipe", "glow", "look", "cutzoom"}  # light and transitions pass over a face, they do not hide it

JS_BOX = """async ({jobs, faint}) => {
  const all = window.MO, cv = document.getElementById('c'), c = cv.getContext('2d'), W = cv.width, H = cv.height, out = [];
  const box = () => { const d = c.getImageData(0, 0, W, H).data; let x0 = W, y0 = H, x1 = -1, y1 = -1;
    for (let y = 0; y < H; y++) { let i = y * W * 4 + 3, l = -1, r = -1; for (let x = 0; x < W; x++, i += 4) if (d[i] >= faint) { if (l < 0) l = x; r = x; } if (l >= 0) { if (y < y0) y0 = y; y1 = y; if (l < x0) x0 = l; if (r > x1) x1 = r; } }
    return x1 < 0 ? null : [x0, y0, x1 + 1, y1 + 1]; };
  for (const j of jobs) {
    window.MO = {...all, elements: j.el === null ? [] : [all.elements[j.el]], captions: j.el === null ? all.captions : null, _scenes: []};
    window.ccPass = j.pass || undefined; window.ccReset();
    out.push(j.times.map(t => { window.renderAt(t); return box(); }));
  }
  window.MO = all; window.ccPass = undefined; window.ccReset(); return out; }"""

JS_COVER = """({rows, skip}) => {
  const all = window.MO, cv = document.getElementById('c'), c = cv.getContext('2d');
  window.MO = {...all, elements: all.elements.filter(e => !skip.includes(e.type))}; window.ccPass = 'front'; window.ccReset();
  const out = rows.map(([t, x, y, w, h]) => { window.renderAt(t); const d = c.getImageData(x, y, w, h).data; let s = 0; for (let i = 3; i < d.length; i += 4) s += d[i]; return s / (255 * w * h); });
  window.MO = all; window.ccPass = undefined; window.ccReset(); return out; }"""


def stage(motion, folder):
    """The page that draws the reel, ready to measure. Use as a context manager."""
    import contextlib
    from motion import render as R

    @contextlib.contextmanager
    def opened():
        plan = R.with_assets({**motion, "elements": motion.get("elements", [])}, Path(folder))
        with tempfile.TemporaryDirectory() as td, R.Stage(plan, td) as s: yield s.tab
    return opened()


def span(a, b, step=STEP):
    n = max(1, round((b - a) / step)); return [round(a + (b - a) * i / n, 4) for i in range(n + 1)]


def outside(box, rear):
    """How far a box leaves the safe zone: [(edge, reached, limit)]."""
    x0, y0, x1, y1 = box; top = REAR_TOP if rear else TOP
    return [r for r, bad in ((("top", y0, top), y0 < top - SLACK), (("bottom", y1, BOTTOM), y1 > BOTTOM + SLACK),
                             (("left", x0, SIDE), x0 < SIDE - SLACK), (("right", x1, 1080 - SIDE), x1 > 1080 - SIDE + SLACK)) if bad]


def safe(tab, motion):
    """Every place where words leave the safe zone: one line per element and edge, with its worst moment."""
    jobs, names = [], []
    for i, e in enumerate(motion.get("elements", [])):
        if e["type"] not in WORDS: continue
        a, b = e["t"][0] + e.get("inDur", 10 / 24) / 2, e["t"][1] - e.get("outDur", 8 / 24) / 2
        said = e.get("text") or e.get("title") or e.get("word") or e.get("label") or ""
        own = e["at"] if isinstance(e.get("at"), list) else [x["at"] for x in e.get("items") or [] if isinstance(x, dict) and x.get("at") is not None]
        times = span(a, b) if b > a else [round(sum(e["t"]) / 2, 4)]
        jobs.append({"el": i, "times": [t for t in times if not any(0 <= t - x < ROW for x in own)] or times[-1:]})  # rows slide in one by one
        names.append((f"element {i + 1} ({e['type']}{' ' + repr(str(said)[:24]) if said else ''})", bool(e.get("behind"))))
    cap = motion.get("captions") or {}
    if cap.get("words"):
        back = cap.get("behind"); rear = lambda w: back is True or any(s <= w["s"] < e for s, e in back or [])
        landing = lambda t: any(0 <= t - w["s"] < 3 / 24 - 1e-3 for w in cap["words"])  # a word is still flying in: judge it once it has landed
        for behind in (False, True):
            ts = [round(t, 4) for w in cap["words"] if rear(w) == behind for t in (w["s"] + 3 / 24, w["e"]) if not landing(t)]
            if ts: jobs.append({"el": None, "times": sorted(set(ts)), "pass": "rear" if behind else "front"}); names.append(("captions behind the head" if behind else "captions", behind))
    out = []
    for job, (name, behind), boxes in zip(jobs, names, tab.evaluate(JS_BOX, {"jobs": jobs, "faint": FAINT}) if jobs else []):
        worst = {}
        for t, box in zip(job["times"], boxes):
            for edge, got, limit in outside(box, behind) if box else []:
                if edge not in worst or abs(got - limit) > abs(worst[edge][0] - limit): worst[edge] = (got, limit, t)
        out += [f"{name}: {edge} edge reaches {'y' if edge in ('top', 'bottom') else 'x'} {got} at {t:.1f}s (limit {limit})" for edge, (got, limit, t) in worst.items()]
    return out


def faces(tab, motion, video, duration, scenes=(), step=.5):
    """[(time, share of the brow-to-chin area that is hidden)] on speaker scenes. Nothing behind the head counts."""
    from motion import craft
    full = craft.covers(motion) + [e["t"] for e in motion.get("elements", []) if e["type"] == "endcard"] + [[a, b] for a, b, _, shade in scenes if shade >= .9]
    times = [t for t in span(.25, max(.25, duration - .25), step) if not any(a <= t < b for a, b in full)]
    rows = []
    for t, (x, y, w, h) in craft.find_faces(video, times):
        x0, y0 = max(0, round(x + w * .1)), max(0, round(y + h * .12)); x1, y1 = min(1080, round(x + w * .9)), min(1920, round(y + h))
        if x1 - x0 > 20 and y1 - y0 > 20: rows.append([t, x0, y0, x1 - x0, y1 - y0])
    return list(zip([r[0] for r in rows], tab.evaluate(JS_COVER, {"rows": rows, "skip": sorted(NOT_A_COVER)}))) if rows else []

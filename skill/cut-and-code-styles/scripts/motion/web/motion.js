// Cut & Code motion pass: deterministic canvas renderer. window.renderAt(t) draws one frame of
// transparent overlay at time t (seconds). Pure function of t, so frames can be rendered in any order.
// Original code. Easing and timing rules follow LottieFiles motion-design-skill + motionmaxxing findings
// (land decelerates, leave accelerates, arrive from oversize, nothing grows from zero, median move ~10 frames).
(() => {
const W = 1080, H = 1920, FPS = 24, F = 1 / FPS;
const cv = document.getElementById("c"), c = cv.getContext("2d");
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
function bez(x1, y1, x2, y2) {
  return (u) => {
    if (u <= 0) return 0; if (u >= 1) return 1;
    let lo = 0, hi = 1, t;
    for (let i = 0; i < 30; i++) { t = (lo + hi) / 2; const x = 3*(1-t)**2*t*x1 + 3*(1-t)*t*t*x2 + t**3; if (x < u) lo = t; else hi = t; }
    t = (lo + hi) / 2; return 3*(1-t)**2*t*y1 + 3*(1-t)*t*t*y2 + t**3;
  };
}
const E = {
  linear: (u) => u, softLand: bez(.16, 1, .3, 1), snapSettle: bez(.05, .9, .1, 1), silk: bez(.65, 0, .35, 1),
  accelExit: bez(.55, 0, 1, .45), leanOver: (u) => { const b = bez(.22, 1, .36, 1)(u); return b + .05 * Math.sin(Math.PI * Math.min(1, u * 1.25)) * (1 - u) ** 2 * (u > .35 ? 1 : 0); },
};
const ease = (n, u) => (E[n] || E.softLand)(clamp(u));
function rng(seed) { let s = seed >>> 0 || 1; return () => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296); }

// ---------- in / out phases shared by every element ----------
// returns {a, sx, sy, dx, dy, blur, clip} where clip is 0..1 reveal from bottom (mask), or 1 when unused
const IN = {
  "rise":       (p) => ({ dy: (1 - p) * 70, a: clamp(p * 3) }),
  "mask-up":    (p) => ({ dy: (1 - p) * 0, clip: p, dyc: (1 - p) * 0.9 }),
  "pop-oversize": (p) => ({ s: 1 + (1 - p) * 0.38, a: clamp(p * 4), blur: (1 - p) * 10 }),
  "slide-l":    (p) => ({ dx: -(1 - p) * 520, a: clamp(p * 3) }),
  "slide-r":    (p) => ({ dx: (1 - p) * 520, a: clamp(p * 3) }),
  "draw":       (p) => ({ draw: p, a: 1 }),
  "blur-in":    (p) => ({ blur: (1 - p) * 18, a: clamp(p * 2), s: 1.06 - 0.06 * p }),
  "drop":       (p) => ({ dy: -(1 - p) * 260, a: clamp(p * 4), s: 1.12 - .12 * p }),
  "cut":        () => ({}),
};
const OUT = {
  "accel-up":   (p) => ({ dy: -p * 90, a: 1 - clamp(p * 1.4) }),
  "accel-down": (p) => ({ dy: p * 90, a: 1 - clamp(p * 1.4) }),
  "shrink":     (p) => ({ s: 1 - p * 0.18, a: 1 - clamp(p * 1.5) }),
  "mask-down":  (p) => ({ clip: 1 - p, dyc: 0 }),
  "slide-out-l": (p) => ({ dx: -p * 620, a: 1 - clamp(p * 1.3) }),
  "slide-out-r": (p) => ({ dx: p * 620, a: 1 - clamp(p * 1.3) }),
  "blur-out":   (p) => ({ blur: p * 16, a: 1 - clamp(p * 1.6), s: 1 + p * 0.05 }),
  "undraw":     (p) => ({ draw: 1 - p, a: 1 }),
  "cut":        () => ({}),
};
function phase(el, t) {
  const t0 = el.t[0], t1 = el.t[1];
  const din = (el.inDur ?? 10 * F), dout = (el.outDur ?? 8 * F);
  let o = { a: 1, s: 1, dx: 0, dy: 0, blur: 0, clip: 1, draw: 1, dyc: 0 };
  const pin = clamp((t - t0) / din), pout = clamp((t - (t1 - dout)) / dout);
  const inn = (IN[el.in || "rise"] || IN.rise)(ease(el.inEase || "softLand", pin));
  const out = (OUT[el.out || "accel-up"] || OUT["accel-up"])(ease(el.outEase || "accelExit", pout));
  if (pin < 1) Object.assign(o, inn, { a: (inn.a ?? 1) });
  if (pout > 0 && (el.out || "accel-up") !== "cut") { for (const k in out) { if (k === "a") o.a *= out.a; else if (k === "s") o.s *= out.s; else if (k === "dx" || k === "dy") o[k] += out[k]; else o[k] = out[k]; } }
  if (o.s === undefined) o.s = 1;
  if (el.type !== "box") o.a = (o.a ?? 1) * (el.opacity ?? 1);
  o.s *= el.scale ?? 1;
  return { ...o, pin, pout };
}
function applyPhase(ph, cx, cy, w, h) {
  c.globalAlpha *= ph.a ?? 1;
  c.translate(cx + (ph.dx || 0), cy + (ph.dy || 0)); c.scale(ph.s || 1, ph.s || 1); c.translate(-cx, -cy);
  if (ph.blur > 0.3) c.filter = `blur(${ph.blur.toFixed(1)}px)`;
  if (ph.clip < 1) { c.beginPath(); c.rect(cx - w / 2 - 40, cy - h / 2 + h * (1 - ph.clip) - 4 + (ph.dyc || 0), w + 80, h * ph.clip + 8); c.clip(); }
}

// ---------- text helpers ----------
const T = () => (window.MO.theme || {});
const FACE = { Syne: ["Syne", 800], SyneLight: ["Syne", 400], Grotesk: ["Grotesk", 500], GroteskLight: ["Grotesk", 300], GroteskLabel: ["Grotesk", 600], GroteskBold: ["Grotesk", 700] };
function setFont(font, size) { const [fam, wt] = FACE[font] || [font || "Strong", ""]; c.font = `${font === "Italic" ? "italic " : ""}${wt} ${size}px ${fam}, Deva, Gujr, "Noto Sans Devanagari", "Noto Sans Gujarati", sans-serif`; /* Indic scripts fall through to bundled faces */ }
function textW(txt, font, size, track = 0) { setFont(font, size); c.letterSpacing = track + "px"; const w = c.measureText(txt).width; return w; }
function drawText(txt, x, y, o) {
  setFont(o.font, o.size); c.letterSpacing = (o.track || 0) + "px"; c.textAlign = o.align || "left"; c.textBaseline = "alphabetic";
  if (typeof o.color === "string" && window.ccPaint) { const w = c.measureText(txt).width; o = { ...o, color: window.ccPaint(o.color, x - (o.align === "center" ? w / 2 : o.align === "right" ? w : 0), y - o.size * .8, w, o.size * .8) }; }
  if (o.outline) { c.lineWidth = o.outline === true ? 4 : o.outline; c.strokeStyle = o.color; c.lineJoin = "round"; c.strokeText(txt, x, y); return; }
  if (o.glow) { c.save(); c.shadowColor = T().accent || "#C9B6FF"; c.shadowBlur = o.glow; c.fillStyle = o.color; c.fillText(txt, x, y); c.globalAlpha *= .6; c.shadowBlur = o.glow * 2.2; c.fillText(txt, x, y); c.restore(); }
  if (o.shadow !== false) { c.save(); c.shadowColor = "rgba(0,0,0,.55)"; c.shadowBlur = o.shadowBlur ?? 22; c.shadowOffsetY = o.shadowY ?? 6; c.fillStyle = o.color; c.fillText(txt, x, y); c.restore(); }
  if (o.stroke) { c.lineWidth = o.stroke; c.strokeStyle = o.strokeColor || "rgba(0,0,0,.9)"; c.lineJoin = "round"; c.strokeText(txt, x, y); }
  c.fillStyle = o.color; c.fillText(txt, x, y);
}

// ---------- captions: word-timed, chunked, animated in/out ----------
function chunkWords(words, cfg) {
  const max = cfg.chunk || 3, gap = cfg.gap ?? 0.28, chunks = []; let cur = [];
  const win = (x) => (cfg.skip || []).findIndex(([a, b]) => x >= a - 0.02 && x < b);
  words = words.filter((w) => win(w.s) < 0);
  for (let i = 0; i < words.length; i++) {
    const w = words[i], prev = words[i - 1];
    const crossesSkip = prev && ((cfg.skip || []).some(([a]) => prev.s < a && w.s >= a) || (cfg.breaks || []).some((a) => prev.s < a - .04 && w.s >= a - .04)); // breaks: picture cuts a group never runs across
    const brk = crossesSkip || cur.length >= max || (prev && w.s - prev.e > gap) || (prev && /[.?!।॥]$/.test(prev.w));
    if (cur.length && brk) { chunks.push(cur); cur = []; }
    cur.push(w);
  }
  if (cur.length) chunks.push(cur);
  return chunks;
}
const bare = (s) => s.toLowerCase().replace(/\u2019/g, "'").replace(/[^\p{L}\p{N}\p{M}']/gu, "");
const isHero = (w, cfg) => (cfg.hero || []).some((h) => bare(w.w) === bare(h));
function layoutChunk(ch, cfg) {
  const size = cfg.size || 92, track = cfg.track ?? 1, maxW = cfg.maxW || 940, font = cfg.font || "Strong";
  const items = ch.map((w) => { const hero = isHero(w, cfg); const sz = hero ? size * (cfg.heroScale || 1.28) : size; const txt = (cfg.upper === false ? w.w : w.w.toUpperCase()); return { w, hero, sz, txt, font: hero && cfg.heroFont ? cfg.heroFont : font, tw: textW(txt, hero && cfg.heroFont ? cfg.heroFont : font, sz, track) }; });
  items.forEach((it) => { if (it.tw > maxW) { it.sz *= maxW / it.tw; it.tw = maxW; } }); // one long word never runs off the frame
  const boxPad = cfg.heroBox ? 16 : 0; items.forEach((it) => { it.pad = it.hero ? boxPad : 0; it.tw += it.pad * 2; });
  const space = size * 0.3 + (cfg.stroke ?? 10) * 0.6; const lines = []; let line = [], lw = 0;
  for (const it of items) { const add = (line.length ? space : 0) + it.tw; if (line.length && lw + add > maxW) { lines.push({ it: line, w: lw }); line = []; lw = 0; } lw += (line.length ? space : 0) + it.tw; line.push(it); }
  if (line.length) lines.push({ it: line, w: lw });
  return { lines, space, size, track };
}
let CAPCACHE = null;
// captions.behind: true, or [[from, to], ...] windows whose caption groups sit behind the speaker
const inRear = (cfg, w) => cfg.behind === true || (Array.isArray(cfg.behind) && cfg.behind.some(([a, b]) => w.s >= a - .02 && w.s < b));
// captions.behindStyle overrides size, y, chunk, font and so on for those groups only
function capGroups(cfg) {
  const make = (words, o, rear) => chunkWords(words, o).map((ch) => ({ ch, cfg: o, rear, lay: layoutChunk(ch, o), s: ch[0].s, e: Math.max(ch[ch.length - 1].e, ch[0].s + 0.25) }));
  const back = cfg.words.filter((w) => inRear(cfg, w)); if (!back.length) return make(cfg.words, cfg, false);
  return [...make(back, { ...cfg, yAt: [], ...(cfg.behindStyle || {}) }, true), ...make(cfg.words.filter((w) => !inRear(cfg, w)), cfg, false)].sort((x, y) => x.s - y.s);
}
function drawCaptions(capCfg, t, pass) { // pass: "rear", "front", or undefined for all
  if (capCfg.preset === "lockup" && window.ccLockup) { if (pass !== "rear") window.ccLockup(capCfg, t); return; }
  if (!CAPCACHE) CAPCACHE = capGroups(capCfg);
  const A = T().accent || "#C9B6FF", INK = T().ink || "#FFFFFF";
  for (let ci = 0; ci < CAPCACHE.length; ci++) {
    const ck = CAPCACHE[ci], next = CAPCACHE[ci + 1]; if (pass && (pass === "rear") !== ck.rear) continue; const cfg = ck.cfg, lh = (cfg.size || 92) * 1.08;
    const outD = cfg.outDur ?? 5 * F; const hold = cfg.hold ?? 0.12;
    const nextSkip = Math.min(...(cfg.skip || []).map(([a]) => a).filter((a) => a > ck.s), 1e9);
    let end = Math.min(ck.e + hold, (next ? next.s : 1e9) - outD, nextSkip - outD); end = Math.max(end, ck.e - 0.02);
    if (t < ck.s - 0.001 || t > end + outD || (next && t >= next.s)) continue;
    // chunk-level out (accelerate away) once the chunk is finished
    const po = clamp((t - end) / outD); const eo = ease("accelExit", po);
    const yo = (cfg.yAt || []).find(([a, b]) => ck.s >= a - 0.02 && ck.s < b); const baseY = yo ? yo[2] : (cfg.y || 1360);
    c.save();
    const lines = ck.lay.lines, total = lines.length * lh; const topY = baseY - total / 2 + lh * 0.8;
    c.globalAlpha = 1 - clamp(eo * 1.4);
    const cx = W / 2, cy = baseY; c.translate(cx, cy + eo * -26); c.scale(1 - eo * .07, 1 - eo * .07); c.translate(-cx, -cy);
    lines.forEach((ln, li) => {
      // Centre on the words spoken so far. Reserving room for unspoken words parked every line left of centre.
      let seen = 0, shown = 0; ln.it.forEach((it) => { const k = ease("softLand", clamp((t - it.w.s) / (cfg.inDur ?? 6 * F))); if (t >= it.w.s - 0.001) { seen += (shown ? ck.lay.space : 0) * k + it.tw * k; shown++; } });
      let x = (W - (cfg.reserve ? ln.w : seen)) / 2; const y = topY + li * lh;
      ln.it.forEach((it) => {
        const w = it.w; const age = t - w.s;
        if (age < -0.001) { x += it.tw + ck.lay.space; return; }   // not spoken yet: not shown (word-by-word)
        const pin = clamp(age / (cfg.inDur ?? 6 * F)); const k = ease("softLand", pin), ks = ease(it.hero ? "leanOver" : "softLand", pin);
        const active = t >= w.s && t <= w.e + 0.04;
        // land from oversize, never from zero; active word gets a tiny punch
        x += it.pad; const tw = it.tw - it.pad * 2;
        const s = (1 + (1 - ks) * (it.hero ? .55 : .32)) * (active ? 1 + (cfg.activePunch ?? .06) * Math.sin(Math.PI * clamp(age / .22)) : 1);
        const dy = (1 - k) * 34;
        c.save(); c.globalAlpha *= clamp(pin * 3.2);
        const mx = x + tw / 2, my = y - it.sz * .34;
        c.translate(mx, my + dy); c.scale(s, s); c.translate(-mx, -my);
        if (pin < 1) c.filter = `blur(${((1 - k) * 9).toFixed(1)}px)`;
        const col = it.hero ? A : (active && cfg.activeColor ? (cfg.activeColor === true ? A : cfg.activeColor) : INK);
        if (it.hero && cfg.heroBox) { c.save(); c.fillStyle = cfg.heroBox; const pad = 16; c.beginPath(); c.roundRect(x - pad, y - it.sz * .86, tw + pad * 2, it.sz * 1.0, 14); c.fill(); c.restore(); }
        drawText(it.txt, x, y, { font: it.font, size: it.sz, color: it.hero && cfg.heroBox ? (cfg.heroInk || "#101113") : col, align: "left", track: ck.lay.track, stroke: it.hero && cfg.heroBox ? 0 : cfg.stroke ?? 10, shadow: !(it.hero && cfg.heroBox) });  // an outline on boxed ink turns letters into a blob
        c.restore();
        x += tw + it.pad + ck.lay.space;
      });
    });
    c.restore();
  }
}

// ---------- elements ----------
// Clips to the card shape and returns what draws its border: edge "wave" for a live glowing waterline, border for a plain accent frame
function frame(el, b, t, rad) {
  const A = T().accent || "#C9B6FF"; c.save();
  if (el.edge === "wave" && window.ccWave) { const [shape, line] = window.ccWave(b, t); c.clip(shape); return () => { c.restore(); c.save(); c.strokeStyle = A; c.shadowColor = A; for (const [w, s] of [[12, 60], [5, 14]]) { c.lineWidth = w; c.shadowBlur = s; c.stroke(line); } c.restore(); }; }
  if (rad) { c.beginPath(); c.roundRect(b.x, b.y, b.w, b.h, rad); c.clip(); }
  return () => { c.restore(); if (el.border) { c.save(); c.lineWidth = 8; c.strokeStyle = el.border === true ? A : el.border; c.beginPath(); c.roundRect(b.x, b.y, b.w, b.h, rad || 0); c.stroke(); c.restore(); } };
}
function boxOf(el) { return { x: el.x ?? 90, y: el.y ?? 200, w: el.w ?? 900, h: el.h ?? 160 }; }
const EL = {
  title(el, t, ph) { // kinetic headline: per-word masked rise, staggered
    const A = T().accent || "#C9B6FF", INK = T().ink || "#fff"; const lines = el.lines || [{ text: el.text || "" }];
    const size = el.size || 88, maxW = el.maxW ?? 940; let y = (el.y ?? 230), prev = 0, n = 0;
    lines.forEach((ln, li) => {
      const words = ln.text.split(" "); const font = ln.font || el.font || "Strong"; const track = ln.track ?? 0; let sz = ln.size || size;
      const wide = (z) => words.reduce((a, w) => a + textW(ln.upper === false ? w : w.toUpperCase(), font, z, track), 0) + z * .28 * (words.length - 1); while (sz > 30 && wide(sz) > maxW) sz *= .96; /* never run off the frame */
      if (li) y += prev * .12 + sz * .98; prev = sz;
      const space = sz * .28; const ws = words.map((w) => textW(ln.upper === false ? w : w.toUpperCase(), font, sz, track)); const tot = ws.reduce((a, b) => a + b, 0) + space * (words.length - 1);
      let x = (W - tot) / 2; const stag = el.stagger ?? 3 * F;
      words.forEach((w, wi) => {
        const t0 = el.t[0] + (n + wi) * stag; const p = ease("softLand", clamp((t - t0) / (9 * F)));
        const po = ease("accelExit", clamp((t - (el.t[1] - (el.outDur ?? 8 * F) + wi * 1 * F)) / (8 * F)));
        c.save(); c.beginPath(); c.rect(x - 30, y - sz * 1.05, ws[wi] + 60, sz * 1.5); c.clip();
        const off = (1 - p) * sz * 1.1 - po * sz * 1.1;
        drawText(ln.upper === false ? w : w.toUpperCase(), x, y + off, { font, size: sz, color: ln.color || (ln.accent ? A : INK), track, stroke: el.stroke ?? 0 });
        c.restore(); x += ws[wi] + space;
      }); n += words.length;
    });
  },
  stat(el, t, ph) { // count-up number + label; un-round for data, round for claims
    const A = T().accent || "#C9B6FF"; const p = ease("softLand", clamp((t - el.t[0]) / (el.count ?? 0.9)));
    const v = el.from + (el.to - el.from) * p; const txt = (el.prefix || "") + (el.decimals ? v.toFixed(el.decimals) : Math.round(v).toLocaleString("en-US")) + (el.suffix || "");
    const cx = el.x ?? W / 2, cy = el.y ?? 900; c.save(); applyPhase(ph, cx, cy, 800, 300);
    drawText(txt, cx, cy, { font: el.font || "Strong", size: el.size || 220, color: el.color || A, align: "center", stroke: el.stroke ?? 0, glow: el.glow });
    if (el.label) drawText(el.label.toUpperCase(), cx, cy + Math.max(90, (el.size || 220) * .44), { font: el.labelFont || "Strong", size: 52, color: T().ink || "#fff", align: "center", track: 4, stroke: el.stroke ?? 0 });
    c.restore();
  },
  bars(el, t, ph) { // bars that grow because a quantity grows (compounding)
    const A = T().accent || "#C9B6FF"; const n = el.values.length, bw = (el.w ?? 840) / n * 0.68, gap = (el.w ?? 840) / n * 0.32, x0 = el.x ?? 120, base = el.y ?? 1180, mh = el.h ?? 700, mx = Math.max(...el.values);
    c.save(); applyPhase(ph, W / 2, base - mh / 2, el.w ?? 840, mh);
    el.values.forEach((v, i) => { const p = ease(i === n - 1 ? "leanOver" : "softLand", clamp((t - el.t[0] - 0.06 - i * (el.stagger ?? 3 * F)) / (0.5))); const hh = (v / mx) * mh * p; const x = x0 + i * (bw + gap);
      const al = c.globalAlpha; c.fillStyle = i === n - 1 ? (el.hot || "#fff") : A; c.globalAlpha *= i === n - 1 ? 1 : 0.9 - (n - i) * 0.015; c.beginPath(); c.roundRect(x, base - hh, bw, Math.max(2, hh), 14); c.fill(); c.globalAlpha = al; });
    c.fillStyle = "rgba(255,255,255,.35)"; c.fillRect(x0 - 10, base + 8, (el.w ?? 840) + 20, 4); c.restore();
  },
  underline(el, t, ph) { // hand-drawn stroke that draws itself on
    const b = boxOf(el); const p = ease("softLand", clamp((t - el.t[0]) / (el.drawDur ?? 0.38))); const q = el.out === "undraw" ? ph.draw : 1;
    c.save(); c.lineWidth = el.width ?? 14; c.lineCap = "round"; c.strokeStyle = el.color || T().accent || "#C9B6FF"; c.globalAlpha *= ph.a ?? 1; c.beginPath();
    const n = 24, amp = el.wobble ?? 5; for (let i = 0; i <= n * Math.min(p, q); i++) { const u = i / n; const px = b.x + u * b.w, py = b.y + Math.sin(u * 9.4 + (el.seed || 1)) * amp + u * (el.slope ?? 6); i ? c.lineTo(px, py) : c.moveTo(px, py); } c.stroke(); c.restore();
  },
  circle(el, t, ph) { // marker ellipse drawn around a region
    const b = boxOf(el); const p = ease("snapSettle", clamp((t - el.t[0]) / (el.drawDur ?? 0.42))); const q = el.out === "undraw" ? ph.draw : 1;
    c.save(); c.lineWidth = el.width ?? 12; c.lineCap = "round"; c.strokeStyle = el.color || "#FFE45C"; c.globalAlpha *= ph.a ?? 1; c.beginPath();
    const cx = b.x + b.w / 2, cy = b.y + b.h / 2, steps = 90, tot = 1.08 * Math.min(p, q); for (let i = 0; i <= steps * tot; i++) { const a = -Math.PI * .6 + (i / steps) * Math.PI * 2; const r = 1 + 0.05 * Math.sin(a * 2 + (el.seed || 2)) + (i / steps) * .04; const px = cx + Math.cos(a) * b.w / 2 * r, py = cy + Math.sin(a) * b.h / 2 * r; i ? c.lineTo(px, py) : c.moveTo(px, py); } c.stroke(); c.restore();
  },
  arrow(el, t, ph) { // curved arrow drawn on, with head popping at the end
    const [x0, y0] = el.from, [x1, y1] = el.to; const p = ease("softLand", clamp((t - el.t[0]) / (el.drawDur ?? 0.5))); const q = el.out === "undraw" ? ph.draw : 1; const m = Math.min(p, q);
    const cx = (x0 + x1) / 2 + (el.bend ?? 90), cy = (y0 + y1) / 2 - (el.bend ?? 90) * .5; c.save(); c.lineWidth = el.width ?? 12; c.lineCap = "round"; c.strokeStyle = el.color || "#fff"; c.globalAlpha *= ph.a ?? 1; c.beginPath();
    for (let i = 0; i <= 40 * m; i++) { const u = i / 40; const x = (1 - u) ** 2 * x0 + 2 * (1 - u) * u * cx + u * u * x1, y = (1 - u) ** 2 * y0 + 2 * (1 - u) * u * cy + u * u * y1; i ? c.lineTo(x, y) : c.moveTo(x, y); } c.stroke();
    if (m > .92) { const u = .98, ax = (1 - u) ** 2 * x0 + 2 * (1 - u) * u * cx + u * u * x1, ay = (1 - u) ** 2 * y0 + 2 * (1 - u) * u * cy + u * u * y1; const ang = Math.atan2(y1 - ay, x1 - ax); c.translate(x1, y1); c.rotate(ang); const s = .6 + .4 * ease("leanOver", (m - .92) / .08); c.scale(s, s); c.beginPath(); c.moveTo(-34, -22); c.lineTo(0, 0); c.lineTo(-34, 22); c.stroke(); } c.restore();
  },
  burst(el, t, ph) { // seeded particle emitter (three.quarks-style params: count, speed, gravity, drag, size/alpha over life)
    const R = rng(el.seed || 7), n = el.count ?? 46, age = t - el.t[0]; if (age < 0) return; const life = el.life ?? 1.0; const cols = el.colors || [T().accent || "#C9B6FF", "#fff", "#FFE45C"];
    c.save(); c.globalCompositeOperation = el.additive === false ? "source-over" : "lighter";
    for (let i = 0; i < n; i++) { const a = R() * Math.PI * 2, sp = (el.speed ?? 900) * (0.35 + R() * .65), sz = (el.size ?? 14) * (0.5 + R()), col = cols[i % cols.length], l = life * (0.6 + R() * .4), spin = R();
      const ox = el.x ?? W / 2, oy = el.y ?? 900; const u = age / l; if (u >= 1) continue; const drag = el.drag ?? 3.2, g = el.gravity ?? 500;
      const k = (1 - Math.exp(-drag * age)) / drag; const x = ox + Math.cos(a) * sp * k, y = oy + Math.sin(a) * sp * k + 0.5 * g * age * age;
      const al = (1 - u) ** 1.5, s = sz * (1 - u * .6); c.globalAlpha = al; c.fillStyle = col; c.save(); c.translate(x, y); c.rotate(spin * 6 + age * 4 * spin); if (i % 3 === 0) c.fillRect(-s / 2, -s / 2, s, s * 1.6); else { c.beginPath(); c.arc(0, 0, s / 2, 0, 7); c.fill(); } c.restore(); }
    c.restore();
  },
  ring(el, t, ph) { // ripple rings
    const age = t - el.t[0]; if (age < 0) return; const n = el.n ?? 3; c.save(); for (let i = 0; i < n; i++) { const a = age - i * 0.09; if (a < 0 || a > (el.life ?? .7)) continue; const u = ease("softLand", a / (el.life ?? .7)); c.globalAlpha = (1 - a / (el.life ?? .7)) * .9; c.lineWidth = (el.width ?? 10) * (1 - u * .7); c.strokeStyle = el.color || T().accent || "#C9B6FF"; c.beginPath(); c.arc(el.x ?? W / 2, el.y ?? 900, 60 + u * (el.radius ?? 420), 0, 7); c.stroke(); } c.restore();
  },
  wipe(el, t, ph) { // liquid wipe: warped colour front sweeps the frame (fluid look without a sim)
    const d = el.t[1] - el.t[0]; const p = (t - el.t[0]) / d; if (p < 0 || p > 1) return; const e = ease("silk", p); const dir = el.dir === "down" ? 1 : -1;
    const front = dir < 0 ? H * (1.25 - e * 1.5) : H * (-0.25 + e * 1.5); c.save(); c.fillStyle = el.color || T().accent || "#C9B6FF"; c.beginPath();
    if (dir < 0) { c.moveTo(0, H + 10); for (let x = 0; x <= W; x += 20) c.lineTo(x, front + Math.sin(x * .012 + p * 6) * 70 + Math.sin(x * .031 - p * 9) * 28); c.lineTo(W, H + 10); }
    else { c.moveTo(0, -10); for (let x = 0; x <= W; x += 20) c.lineTo(x, front + Math.sin(x * .012 + p * 6) * 70 + Math.sin(x * .031 - p * 9) * 28); c.lineTo(W, -10); }
    c.closePath(); c.fill(); c.restore();
  },
  grid(el, t, ph) { // blocks that pop in one by one (counting a quantity)
    const A = T().accent || "#C9B6FF", cols = el.cols ?? 5, n = el.n ?? 20, sz = el.size ?? 150, gap = el.gap ?? 22, rows = Math.ceil(n / cols), tw = cols * sz + (cols - 1) * gap, x0 = (W - tw) / 2, y0 = el.y ?? 1000;
    c.save(); const base = ph; for (let i = 0; i < n; i++) { const t0 = el.t[0] + i * (el.stagger ?? 2 * F); const p = clamp((t - t0) / (9 * F)); if (p <= 0) continue; const k = ease("softLand", p), s = 1 + (1 - k) * .6; const po = ease("accelExit", clamp((t - (el.t[1] - 8 * F - (n - i) * .004)) / (8 * F)));
      const col = i === n - 1 ? (el.hot || "#fff") : (el.color || A); const x = x0 + (i % cols) * (sz + gap) + sz / 2, y = y0 + Math.floor(i / cols) * (sz + gap) + sz / 2 + po * 60;
      c.save(); c.globalAlpha = clamp(p * 4) * (1 - po); c.translate(x, y); c.scale(s * (1 - po * .15), s * (1 - po * .15)); c.fillStyle = col; c.beginPath(); c.roundRect(-sz / 2, -sz / 2, sz, sz, 26); c.fill(); c.restore(); } c.restore();
  },

  prompt(el, t, ph) { // AI-tool prompt window: dark panel, accent caret, text typed at speech pace (el.lines[{text,at,cps}])
    const A = T().accent || "#d4f542", b = boxOf(el), cx = b.x + b.w / 2, cy = b.y + b.h / 2;
    c.save(); applyPhase(ph, cx, cy, b.w, b.h);
    c.shadowColor = "rgba(0,0,0,.55)"; c.shadowBlur = 50; c.shadowOffsetY = 20; c.fillStyle = el.color || "#0B0B0C"; c.beginPath(); c.roundRect(b.x, b.y, b.w, b.h, 30); c.fill(); c.shadowColor = "transparent";
    c.lineWidth = 2; c.strokeStyle = A + "55"; c.stroke();
    [0, 1, 2].forEach((i) => { c.fillStyle = i === 0 ? A : "#3a3a3d"; c.beginPath(); c.arc(b.x + 44 + i * 30, b.y + 44, 9, 0, 7); c.fill(); });
    drawText(el.title || "cut-and-code", b.x + b.w - 40, b.y + 54, { font: "Grotesk", size: 28, color: "#8d8d92", align: "right", shadow: false, track: 1 });
    c.fillStyle = "#222"; c.fillRect(b.x, b.y + 84, b.w, 2);
    let y = b.y + 170, last = null;
    (el.lines || []).forEach((ln) => {
      const n = Math.max(0, Math.min(ln.text.length, Math.floor((t - ln.at) * (ln.cps ?? 14)))); if (t < ln.at) { y += 96; return; }
      drawText("›", b.x + 44, y, { font: "Grotesk", size: 56, color: A, shadow: false });
      const sub = ln.text.slice(0, n); drawText(sub, b.x + 96, y, { font: "Grotesk", size: 56, color: "#F5F5F2", shadow: false });
      last = { x: b.x + 96 + textW(sub, "Grotesk", 56, 0), y, done: n >= ln.text.length }; y += 96;
    });
    if (last && (Math.floor(t * 2.4) % 2 === 0 || !last.done)) { c.fillStyle = A; c.fillRect(last.x + 6, last.y - 46, 22, 54); }
    if (el.send && t >= el.send) { const u = clamp((t - el.send) / .5); c.globalAlpha *= 1 - u * .0; c.fillStyle = A; c.beginPath(); c.roundRect(b.x + b.w - 190, b.y + b.h - 96, 150, 60, 30); c.fill(); drawText("RUN", b.x + b.w - 115, b.y + b.h - 54, { font: "Syne", size: 34, color: "#0B0B0C", align: "center", shadow: false, track: 2 });
      if (u < 1) { c.strokeStyle = A; c.lineWidth = 4; c.globalAlpha = 1 - u; c.beginPath(); c.roundRect(b.x + b.w - 190 - u * 40, b.y + b.h - 96 - u * 40, 150 + u * 80, 60 + u * 80, 30 + u * 40); c.stroke(); } }
    c.restore();
  },
  steps(el, t, ph) { // numbered pipeline: each row slides in at item.at, spinner until item.done then check pops
    const A = T().accent || "#d4f542", b = boxOf(el), cx = b.x + b.w / 2, cy = b.y + b.h / 2; c.save(); applyPhase(ph, cx, cy, b.w, b.h);
    c.shadowColor = "rgba(0,0,0,.55)"; c.shadowBlur = 50; c.shadowOffsetY = 20; c.fillStyle = el.color || "#0B0B0C"; c.beginPath(); c.roundRect(b.x, b.y, b.w, b.h, 30); c.fill(); c.shadowColor = "transparent";
    c.lineWidth = 2; c.strokeStyle = A + "55"; c.stroke();
    drawText(el.title || "", b.x + 48, b.y + 70, { font: "Syne", size: 40, color: A, shadow: false, track: 3 });
    const items = el.items || [], rh = (b.h - 120) / Math.max(1, items.length);
    items.forEach((it, i) => {
      const p = ease("softLand", clamp((t - it.at) / (10 * F))); if (p <= 0) return; const y = b.y + 120 + i * rh + rh / 2, dn = it.done != null && t >= it.done, k = ease("snapSettle", clamp((t - (it.done ?? 1e9)) / (8 * F)));
      c.save(); c.globalAlpha *= p; c.translate((1 - p) * 120, 0);
      c.fillStyle = dn ? A : "#1c1c1f"; c.beginPath(); c.arc(b.x + 86, y, 36 * (dn ? 0.9 + 0.1 * k : 1), 0, 7); c.fill();
      if (dn) { c.strokeStyle = "#0B0B0C"; c.lineWidth = 8; c.lineCap = "round"; c.lineJoin = "round"; c.beginPath(); c.moveTo(b.x + 68, y); c.lineTo(b.x + 82, y + 14); c.lineTo(b.x + 106, y - 14); c.stroke(); }
      else { const a0 = t * 7; c.strokeStyle = A; c.lineWidth = 7; c.lineCap = "round"; c.beginPath(); c.arc(b.x + 86, y, 26, a0, a0 + 4.2); c.stroke(); }
      drawText(it.label, b.x + 150, y + 18, { font: "Syne", size: it.size ?? 54, color: dn ? "#FFFFFF" : "#B8B8BC", shadow: false });
      if (it.tag) drawText(it.tag, b.x + b.w - 44, y + 14, { font: "Grotesk", size: 32, color: dn ? A : "#6c6c70", align: "right", shadow: false });
      c.restore();
    });
    c.restore();
  },
  filecard(el, t, ph) { // exported file card: progress bar fills over el.bar=[t0,t1], then a check + el.badge
    const A = T().accent || "#d4f542", b = boxOf(el), cx = b.x + b.w / 2, cy = b.y + b.h / 2; c.save(); applyPhase(ph, cx, cy, b.w, b.h);
    c.shadowColor = "rgba(0,0,0,.55)"; c.shadowBlur = 50; c.shadowOffsetY = 20; c.fillStyle = el.color || "#0B0B0C"; c.beginPath(); c.roundRect(b.x, b.y, b.w, b.h, 30); c.fill(); c.shadowColor = "transparent";
    c.lineWidth = 2; c.strokeStyle = A + "55"; c.stroke();
    c.fillStyle = A; c.beginPath(); c.roundRect(b.x + 44, b.y + 48, 120, 150, 18); c.fill();
    drawText(el.ext || "MP4", b.x + 104, b.y + 134, { font: "Syne", size: 28, color: "#0B0B0C", align: "center", shadow: false });
    drawText(el.name || "reel.mp4", b.x + 196, b.y + 108, { font: "Syne", size: 58, color: "#fff", shadow: false });
    drawText(el.sub || "", b.x + 196, b.y + 160, { font: "Grotesk", size: 34, color: "#8d8d92", shadow: false });
    const [b0, b1] = el.bar || [el.t[0], el.t[0] + 1], u = ease("silk", clamp((t - b0) / (b1 - b0))), by = b.y + b.h - 70, bw = b.w - 88;
    c.fillStyle = "#222"; c.beginPath(); c.roundRect(b.x + 44, by, bw, 18, 9); c.fill(); c.fillStyle = A; c.beginPath(); c.roundRect(b.x + 44, by, Math.max(18, bw * u), 18, 9); c.fill();
    if (u >= 1) { const k = ease("snapSettle", clamp((t - b1) / (8 * F))); drawText(el.badge || "DONE", b.x + b.w - 44, b.y + 110, { font: "Syne", size: 40 * (0.8 + 0.2 * k), color: A, align: "right", shadow: false, track: 2 }); }
    else drawText(Math.round(u * 100) + "%", b.x + b.w - 44, b.y + 110, { font: "Grotesk", size: 44, color: A, align: "right", shadow: false });
    c.restore();
  },
  box(el, t, ph) { // solid panel / card region (covers burned-in text, frames a chapter); wipes in from its top edge
    const b = boxOf(el); const p = ease("softLand", clamp((t - el.t[0]) / (el.inDur ?? 12 * F))), po = ease("accelExit", clamp((t - (el.t[1] - (el.outDur ?? 8 * F))) / (el.outDur ?? 8 * F)));
    const hh = el.in === "cut" ? b.h : b.h * p; const top = el.out === "cut" ? 0 : b.h * po;
    c.save(); c.globalAlpha *= el.opacity ?? 1; c.fillStyle = el.color || T().card || "#172234"; c.beginPath(); c.roundRect(b.x, b.y + top, b.w, Math.max(0, hh - top), el.radius || 0); c.fill();
    if (el.edge) { c.fillStyle = el.edge; c.fillRect(b.x, b.y + hh - 8, b.w * p, 8); } c.restore();
  },
  image(el, t, ph) { // logo / screenshot / stock still with in/out + slow Ken Burns push
    const img = IMGS[el.src]; if (!img || !img.width) return; const b = boxOf(el);
    const kb = 1 + (el.push ?? 0.06) * ease("silk", clamp((t - el.t[0]) / Math.max(.1, el.t[1] - el.t[0])));
    c.save(); applyPhase(ph, b.x + b.w / 2, b.y + b.h / 2, b.w, b.h);
    const edge = frame(el, b, t, el.radius);
    const r = Math.max(b.w / img.width, b.h / img.height) * (el.fit === "contain" ? Math.min(b.w / img.width, b.h / img.height) / Math.max(b.w / img.width, b.h / img.height) : 1) * kb;
    const dw = img.width * r, dh = img.height * r; if (el.shadow !== false && el.radius) { c.shadowColor = "rgba(0,0,0,.45)"; c.shadowBlur = 40; c.shadowOffsetY = 16; }
    c.drawImage(img, b.x + (b.w - dw) / 2, b.y + (b.h - dh) / 2, dw, dh); edge(); c.restore();
  },
  clip(el, t, ph) { // B-roll: a real video card. Frames arrive decoded from render.py so every frame is exact
    const fr = CLIPS[el.src]; if (!fr || !fr.length) return; const b = boxOf(el); const img = fr[Math.min(fr.length - 1, Math.max(0, Math.floor((t - el.t[0]) * FPS + 1e-3)))]; if (!img.width) return;
    const kb = 1 + (el.push ?? 0.05) * ease("silk", clamp((t - el.t[0]) / Math.max(.1, el.t[1] - el.t[0]))), r = Math.max(b.w / img.width, b.h / img.height) * kb, dw = img.width * r, dh = img.height * r, rad = el.radius ?? 36;
    c.save(); applyPhase(ph, b.x + b.w / 2, b.y + b.h / 2, b.w, b.h);
    if (rad && !el.edge && !el.alpha) { c.save(); c.shadowColor = "rgba(0,0,0,.5)"; c.shadowBlur = 50; c.shadowOffsetY = 20; c.fillStyle = "#000"; c.beginPath(); c.roundRect(b.x, b.y, b.w, b.h, rad); c.fill(); c.restore(); }
    const edge = frame(el, b, t, el.alpha ? 0 : rad); if (el.blend) c.globalCompositeOperation = el.blend; c.drawImage(img, b.x + (b.w - dw) / 2, b.y + (b.h - dh) / 2, dw, dh); c.globalCompositeOperation = "source-over"; edge(); c.restore();
  },
  glow(el, t, ph) { const age = t - el.t[0]; if (age < 0) return; const u = clamp(age / (el.life ?? .6)); const r = (el.radius ?? 520) * (0.6 + ease("softLand", u) * .6); const g = c.createRadialGradient(el.x ?? W / 2, el.y ?? 900, 0, el.x ?? W / 2, el.y ?? 900, r); const col = el.color || T().accent || "#C9B6FF"; g.addColorStop(0, col + "AA"); g.addColorStop(1, col + "00"); c.save(); c.globalAlpha = (1 - u) ** 1.4; c.fillStyle = g; c.fillRect(0, 0, W, H); c.restore(); },
  lower(el, t, ph) { // name chip: bar wipes in, text masked rise
    const A = T().accent || "#C9B6FF"; const x = el.x ?? 70, y = el.y ?? 1500; const p = ease("softLand", clamp((t - el.t[0]) / (10 * F))); const po = ease("accelExit", clamp((t - (el.t[1] - 8 * F)) / (8 * F)));
    c.save(); const w = (el.w ?? 560) * (p - po * p); c.fillStyle = A; c.beginPath(); c.roundRect(x, y, Math.max(0, w), 120, 18); c.fill(); c.clip();
    if (p > .3) { drawText(el.title, x + 28, y + 56, { font: "Strong", size: 52, color: "#101113", shadow: false }); drawText(el.sub || "", x + 28, y + 100, { font: "Book", size: 32, color: "#2a2540", shadow: false }); } c.restore();
  },
  text(el, t, ph) { // generic single text with in/out phases, auto-fits maxW
    const cx = el.x ?? W / 2, cy = el.y ?? 900; const txt0 = el.upper === false ? el.text : el.text.toUpperCase();
    if (!el._fit) { let sz = el.size || 100; while (sz > 30 && textW(txt0, el.font || "Strong", sz, el.track ?? 0) > (el.maxW ?? 940)) sz *= 0.96; el._fit = sz; } const fitSize = el._fit; c.save(); applyPhase(ph, cx, cy, el.w ?? 900, (el.size || 100) * 1.6);
    drawText(el.upper === false ? el.text : el.text.toUpperCase(), cx, cy, { font: el.font || "Strong", size: fitSize, color: el.color || "#fff", align: "center", track: el.track ?? 0, stroke: el.stroke ?? 0, glow: el.glow, outline: el.outline, shadow: el.shadow }); c.restore();
  },
};

const IMGS = {}, CLIPS = {};
const one = (src) => new Promise((res) => { const im = new Image(); im.onload = im.onerror = () => res(im); im.src = src; });
const loadClips = () => Promise.all(Object.entries((window.MO && window.MO._clips) || {}).filter(([k]) => !CLIPS[k]).map(async ([k, list]) => { CLIPS[k] = await Promise.all(list.map(one)); }));
window.ccAssets = loadClips().then(() => Promise.all(((window.MO && window.MO.elements) || []).filter((e) => e.type === "image" && e.src).map((e) => new Promise((res) => { const im = new Image(); im.onload = im.onerror = () => res(); im.src = (window.MO._assets || {})[e.src] || e.src; IMGS[e.src] = im; }))));
window.renderAt = (t) => {
  c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, W, H); c.filter = "none"; c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  const M = window.MO;
  const draw = (el) => {
    if (t < el.t[0] - 1e-6 || t > el.t[1] + 1e-6) return; const fn = EL[el.type]; if (!fn) return;
    c.save(); c.globalAlpha = 1; const ph = phase(el, t);
    if (el.rot) { const b = boxOf(el), mid = ["text", "stat"].includes(el.type), rx = mid ? el.x ?? W / 2 : b.x + b.w / 2, ry = mid ? el.y ?? 900 : b.y + b.h / 2; c.translate(rx, ry); c.rotate(el.rot * (ph.rotk ?? 1) * Math.PI / 180); c.translate(-rx, -ry); }
    fn(el, t, ph);
    if (el.beam && window.ccBeam && el.w) { const b = boxOf(el); c.save(); applyPhase(ph, b.x + b.w / 2, b.y + b.h / 2, b.w, b.h); window.ccBeam(b, el.radius ?? (el.type === "clip" ? 36 : 30), t); c.restore(); }
    c.restore();
  };
  // Passes. rear: what sits behind the speaker. front: everything else. full: the picture itself is part of the frame
  // (looks and cut moves), so video, rear layers, speaker and front layers are stacked here. render.py picks one per
  // frame. In the preview there is no pass: rear layers are drawn and the speaker is punched out of them.
  const pass = window.ccPass, person = window.ccPerson && window.ccPerson(), L = window.ccLook;
  const rear = () => { if (M.captions) { c.save(); drawCaptions(M.captions, t, "rear"); c.restore(); } (M.elements || []).filter((e) => e.behind).forEach(draw); };
  if (pass === "rear") { rear(); return true; }
  const video = pass !== "front" && L && L.needs(t) && window.ccVideo && window.ccVideo();
  if (video) { L.room(t, video); rear(); L.person(t, video, person); L.camera(t); }
  else if (person && pass !== "front") { rear(); c.globalCompositeOperation = "destination-out"; c.drawImage(person, 0, 0, W, H); c.globalCompositeOperation = "source-over"; }
  for (const sc of M._scenes || []) { if (t >= sc[0] && t < sc[1] && sc[3] > 0) { c.globalAlpha = sc[3]; c.fillStyle = sc[2]; c.fillRect(0, 0, W, H); c.globalAlpha = 1; } }
  const cover = (e) => e.type === "field" && !e.behind; const covers = (M.elements || []).filter(cover); covers.forEach((e) => draw(covers.some((o) => Math.abs(o.t[0] - e.t[1]) < .05) ? { ...e, t: [e.t[0], e.t[1] + .6], out: "cut" } : e)); // the old ground stays under the new one, so the speaker never flashes between two scenes
  // a full-frame scene covers the speaker, and captions stay on top of it
  if (M.captions) { c.save(); drawCaptions(M.captions, t, pass || video || person ? "front" : undefined); c.restore(); }
  for (const el of M.elements || []) if (!cover(el) && !((pass || video || person) && el.behind)) draw(el);
  return true;
};
// which passes frame t needs, so render.py can skip empty ones
window.ccNeeds = (t) => {
  const M = window.MO, on = (e) => t >= e.t[0] - 1e-6 && t <= e.t[1] + 1e-6, els = (M.elements || []).filter(on), caps = M.captions ? window.ccChunks() : [], near = (k) => t >= k.s - .05 && t <= k.e + 1;
  return { full: !!(window.ccLook && window.ccLook.needs(t)), rear: els.some((e) => e.behind) || caps.some((k) => k.rear && near(k)), front: els.some((e) => !e.behind) || caps.some((k) => !k.rear && near(k)) || (M._scenes || []).some((s) => t >= s[0] && t < s[1] && s[3] > 0) };
};
// still pictures of the video and the speaker's matte for the full pass
let VF = null, PF = null;
window.ccFrame = async (t, pass, v, p) => { window.ccPass = pass; if (pass === "full") { VF = await one(v); PF = p ? await one(p) : null; window.ccVideo = () => VF; window.ccPerson = () => PF; } window.renderAt(t); return pass === "full" ? cv.toDataURL("image/jpeg", .97).split(",")[1] : cv.toDataURL("image/png").split(",")[1]; };
window.ccReset = () => { CAPCACHE = null; for (const e of window.MO.elements || []) delete e._fit; };
window.ccLoadImages = () => loadClips().then(() => Promise.all((window.MO.elements || []).filter((e) => e.type === "image" && e.src && !IMGS[e.src]).map((e) => new Promise((res) => { const im = new Image(); im.onload = im.onerror = () => res(); im.src = (window.MO._assets || {})[e.src] || e.src; IMGS[e.src] = im; }))));
window.ccChunks = () => { if (((window.MO || {}).captions || {}).preset === "lockup" && window.ccLockup) return window.ccLockup(window.MO.captions, -1); if (!CAPCACHE && window.MO.captions) drawCaptions(window.MO.captions, -1); return CAPCACHE || []; };
window.ccEase = ease;
window.ccKit = { c, W, H, F, FPS, EL, IN, OUT, clamp, ease, rng, T, textW, drawText, applyPhase, boxOf, isHero, chunkWords };
window.ccReady = true;
})();

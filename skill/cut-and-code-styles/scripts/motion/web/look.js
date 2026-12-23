// Cut & Code house look: the devices the 8 general styles do not have. Runs after motion.js, on the same canvas.
// Type behind the head, two-tier captions, speaker cut-outs and flashes, light streaks, pixel blocks, brand marks.
// Original code. Every device is a pure function of t, so any frame can be drawn on its own.
(() => {
const { c, W, H, F, FPS, EL, IN, OUT, clamp, ease, rng, T, textW, drawText, applyPhase, boxOf, isHero, chunkWords } = window.ccKit;
const B = { spark: "#D4F542", spark2: "#BFE030", dim: "#8AAD1A", ink: "#0D0D0D", ink2: "#1A1A1A", chalk: "#F0EDE6", chalk2: "#C8C4BB", chalk3: "#8A8880" };
const accent = () => T().accent || B.spark, dark = () => T().card || B.ink, light = () => T().ink || B.chalk;
const INDIC = /[\u0900-\u0DFF]/; // Hindi, Gujarati and friends: marks above and below the line need more room
const isBrand = () => accent().toLowerCase() === B.spark.toLowerCase();
const hexA = (h, a) => h + Math.round(clamp(a) * 255).toString(16).padStart(2, "0");
const backOut = (u) => { u = clamp(u); const k = 1.9; return 1 + (k + 1) * (u - 1) ** 3 + k * (u - 1) ** 2; };
// 135 degree brand gradient across a box. A different accent colour keeps the same light-to-dark build.
function brandFill(x, y, w, h) { const g = c.createLinearGradient(x, y, x + w, y + h); if (isBrand()) { g.addColorStop(0, B.dim); g.addColorStop(.38, B.spark); g.addColorStop(1, B.spark2); } else { g.addColorStop(0, accent()); g.addColorStop(1, accent()); } return g; }
function darkFill(x, y, w, h) { const g = c.createLinearGradient(x, y, x + w, y + h); g.addColorStop(0, isBrand() ? "#1E2800" : dark()); g.addColorStop(1, isBrand() ? "#0F1A00" : dark()); return g; }
const paint = (name, x, y, w, h) => name === "brand" ? brandFill(x, y, w, h) : name === "darkbrand" ? darkFill(x, y, w, h) : name === "accent" || name === "spark" ? accent() : name === "ink" ? dark() : name === "chalk" ? light() : name;
window.ccPaint = paint;

// ---------- brand marks (redrawn from the Cut & Code board, 100 units high) ----------
const P = (d) => new Path2D(d);
const MARK = { w: 199.5, paths: [P("M116 0H46A50 50 0 0 0 46 100H91L69 78.4H46A28.4 28.4 0 0 1 46 21.6H96Z"), P("M129 38H115.5Q110 38 106 42L83.4 64.4Q80.4 67.5 83.4 70.6L106 93Q110 97 115.5 97H130L103 67.5Z"), P("M151.5 38H165Q170.5 38 174.5 42L197.1 64.4Q200.1 67.5 197.1 70.6L174.5 93Q170.5 97 165 97H150.5L177.5 67.5Z")] };
const ICONS = {
  bolt: { w: 65.5, d: P("M51.2.3 48.5.8.3 52.5V55.4L2.4 57.3H23.3L24.7 58.4 10.9 97.1V98.9L12.2 100 16.2 97.6 65.5 45.6V44L63.4 42.7H41.1L39.5 41.4 52.3 4.8 52.5 2.1Z") },
  scissors: { w: 104, d: P("M21 0A20.5 20.5 0 1 0 31.8 39.5L42.5 49.5V51.8L33.4 61.2A20.5 20.5 0 1 0 42.5 71.9L53.5 61.9 62.5 69.9A20.5 20.5 0 1 0 73.6 61.5H70.6L63.5 55.2V53.5L102 13.4Q106 8 101 2 95-2 90 1L50.5 41.5 40.5 31.8A20.5 20.5 0 0 0 21 0ZM21 10A10.5 10.5 0 1 1 20.9 10ZM21 69A10.5 10.5 0 1 1 20.9 69ZM83 69A10.5 10.5 0 1 1 82.9 69ZM56.3 46.8A4 4 0 1 1 56.2 46.8Z") },
  rocket: { w: 109, d: P("M20.1 62.5H16.3L4.5 72.2V79.9L0 91.7 2.4 94.8H6.2L11.8 92.4 22.2 92 28.5 88.2 33.7 81.2 34 78.8 32.3 77.4 20.5 81.9 16.3 79.2 16 76 22.2 67ZM107.3 1 99 0 87.2.3 76.7 2.1 64.9 5.9 53.5 12.2 40.6 23.6 25.3 24.3 20.8 26 14.6 30.9 3.5 42.7 3.1 45.1 5.9 47.6 23.6 49 25.3 51 27.1 57.6 30.9 63.5 39.2 71.2 46.2 74.7 43.1 80.6V97.6L46.9 99.7 54.9 95.5 64.2 88.9 70.1 82.3 72.2 75.7 72.9 67.4 87.2 53.8 95.5 42.7 100.3 33.7 108.7 9.4ZM64 21A17.5 17.5 0 1 1 63.9 21Z") },
  code: { w: 100, draw() { c.lineWidth = 7; c.lineCap = c.lineJoin = "round"; c.beginPath(); c.roundRect(4, 4, 92, 92, 22); c.moveTo(34, 35); c.lineTo(20, 50); c.lineTo(34, 65); c.moveTo(66, 35); c.lineTo(80, 50); c.lineTo(66, 65); c.moveTo(56, 29); c.lineTo(44, 71); c.stroke(); } },
};
function drawIcon(name, x, y, h, fill) { const i = ICONS[name]; if (!i) return 0; c.save(); c.translate(x, y); c.scale(h / 100, h / 100); c.fillStyle = c.strokeStyle = fill === "brand" ? brandFill(0, 0, i.w, 100) : fill; if (i.draw) i.draw(); else c.fill(i.d, "evenodd"); c.restore(); return i.w * h / 100; }
function drawMark(cx, cy, h, fill, p = 1) { const k = h / 100; c.save(); c.translate(cx - MARK.w * k / 2, cy - h / 2); c.scale(k, k); c.fillStyle = fill === "brand" ? brandFill(0, 0, MARK.w, 100) : fill;
  MARK.paths.forEach((d, i) => { const u = clamp((p - i * .22) / .56), e = ease("softLand", u); if (!u) return; c.save(); c.globalAlpha *= clamp(u * 3); c.translate([-60, 40, -40][i] * (1 - e), 0); c.fill(d); c.restore(); }); c.restore(); }

// ---------- type ----------
const seg = window.Intl && Intl.Segmenter ? new Intl.Segmenter(undefined, { granularity: "grapheme" }) : null;
const glyphs = (s) => (seg ? [...seg.segment(s)].map((x) => x.segment) : [...s]);
const joined = (s) => /[\u0600-\u06FF\u0900-\u0DFF]/.test(s); // scripts whose letters join: reveal them by word, never by letter
// Letters arrive one by one, soft to sharp. order: "lr" (written on) or "scatter" (they light up at random)
function letters(txt, cx, y, o) {
  const parts = joined(txt) ? txt.split(/(?<= )/) : glyphs(txt), full = textW(txt, o.font, o.size, o.track || 0), x0 = cx - full / 2, n = parts.length, R = rng(n * 97 + 5);
  const idx = parts.map((_, i) => i); if (o.order === "scatter") idx.sort(() => R() - .5); const rank = []; idx.forEach((v, k) => (rank[v] = k));
  const stag = o.stagger ?? Math.min(2.5 * F, .55 / n), dur = o.dur ?? 6 * F; let pre = "";
  const fill = paint(o.color, x0, y - o.size * .8, full, o.size * .8);
  parts.forEach((g, i) => {
    const x = x0 + (pre ? textW(pre, o.font, o.size, o.track || 0) : 0); pre += g; const u = clamp((o.age - rank[i] * stag) / dur); if (u <= 0) return; const e = ease("softLand", u);
    c.save(); c.globalAlpha *= clamp(u * 1.6); if (u < 1) { c.filter = `blur(${((1 - e) * o.size * .07).toFixed(1)}px)`; c.translate((1 - e) * o.size * .05, (1 - e) * o.size * .2); }
    drawText(g, x, y, { ...o, color: fill, align: "left" }); c.restore();
  });
  return { x: x0, w: full, done: o.age > n * stag + dur };
}
const fit = (txt, font, size, maxW, track = 0) => { const w = textW(txt, font, size, track); return w > maxW ? size * maxW / w : size; };
IN.letters = () => ({}); // the letters move, not the block
IN.fan = (p) => ({ dy: (1 - p) * 420, a: clamp(p * 5), rotk: p, s: .82 + .18 * p });
OUT.suck = (p) => ({ s: 1 - p * .72, blur: p * 14, a: 1 - clamp(p * 1.25) }); // falls back into the speaker
OUT.hold = () => ({});

EL.giant = (el, t, ph) => { // one word, frame-wide, meant to sit behind the head
  const up = el.upper === true, txt = (up ? el.text.toUpperCase() : el.text).replace("|", " "), halves = el.text.includes("|") ? (up ? el.text.toUpperCase() : el.text).split("|") : null, indic = INDIC.test(txt), font = el.font || "Syne", tall = el.tall ?? (font === "Syne" && !indic ? 1.5 : 1), cx = el.x ?? W / 2, y = el.y ?? 450, age = t - el.t[0]; let size = fit(txt, font, Math.min(el.size || 440, indic ? 330 : 1e4), el.maxW || (el.handles ? 880 : 1000));
  const drift = 1 + .045 * clamp(age / Math.max(.5, el.t[1] - el.t[0])), out = { ...ph, a: ph.pout > 0 ? ph.a : 1, s: (ph.pout > 0 ? ph.s : 1) * drift, dx: 0, dy: ph.pout > 0 ? ph.dy : 0, clip: 1, blur: ph.pout > 0 ? ph.blur : 0 };
  c.save(); applyPhase(out, cx, y + size * (el.out === "suck" ? .6 : -.3), 1000, size);
  c.save(); c.translate(0, y); c.scale(1, tall); c.translate(0, -y); // Syne is wide and low, so the hero word is set taller
  const o = { font, size, age, color: el.color || "brand", order: el.order, stagger: el.stagger, glow: el.glow ?? 0, outline: el.outline, shadow: el.shadow ?? false }; let r;
  if (halves) { const g = el.gap ?? 400, z = Math.min(size, ...halves.map((h) => fit(h, font, size, (W - g) / 2 - 36))), ws = halves.map((h) => textW(h, font, z)); halves.forEach((h, i) => letters(h, cx + (i ? 1 : -1) * (g + ws[i]) / 2, y, { ...o, size: z, age: age - i * .16 })); r = { w: g + ws[0] + ws[1] }; size = z; } // one word each side of the head
  else r = letters(txt, cx, y, o); c.restore();
  if (el.small) { const s2 = el.smallSize || 64, sy = el.smallPos === "below" ? y + s2 * 1.25 : Math.max(170, y - size * (indic ? .95 : .72) * tall - s2 * .5), x1 = el.smallPos === "below" ? cx + r.w / 2 - textW(el.small, "GroteskLight", s2) / 2 : cx - r.w / 2 + textW(el.small, "GroteskLight", s2) / 2;
    rise(el.small.split(" ").map((w, i) => ({ w, at: el.t[0] + i * 2.5 * F })), x1, sy, s2, "GroteskLight", el.smallColor || light(), t); }
  if (el.handles) { const k = ease("softLand", clamp((age - .15) / .3)), b = { x: cx - r.w / 2 - 26, y: y - size * .8 * tall, w: r.w + 52, h: size * tall * (/[gjpqy]/.test(txt) ? 1.06 : .88) }; c.globalAlpha *= k; c.strokeStyle = hexA(light(), .55); c.lineWidth = 2; const ov = 120 * k;
    c.beginPath(); for (const yy of [b.y, b.y + b.h]) { c.moveTo(b.x - ov, yy); c.lineTo(b.x + b.w + ov, yy); } for (const xx of [b.x, b.x + b.w]) { c.moveTo(xx, b.y - ov); c.lineTo(xx, b.y + b.h + ov); } c.stroke();
    c.lineWidth = 4; for (const xx of [b.x, b.x + b.w]) for (const yy of [b.y, b.y + b.h]) { c.fillStyle = dark(); c.strokeStyle = accent(); c.beginPath(); c.rect(xx - 9, yy - 9, 18, 18); c.fill(); c.stroke(); } }
  c.restore();
};
function rise(ws, cx, y, size, font, color, t) { const sp = size * .26, w = ws.map((q) => textW(q.w, font, size)), tot = w.reduce((a, b) => a + b, 0) + sp * (ws.length - 1); let x = cx - tot / 2;
  ws.forEach((q, i) => { const u = clamp((t - q.at) / (8 * F)); if (u > 0) { const e = backOut(u); c.save(); c.globalAlpha *= clamp(u * 2.5); drawText(q.w, x, y + (1 - e) * size * .8, { font, size, color, shadowBlur: 14, shadowY: 3 }); c.restore(); } x += w[i] + sp; }); }

// ---------- two-tier captions ----------
// Each group is a small line and one big line. Words land from below with a small overshoot, so the baseline ripples.
let LOCK = null;
const weak = new Set("a an the and or but so to of in on at for is are was were be been i you he she it we they me my your our this that these those with as by from like just really very have has had do does did not no hai ka ki ke ko se me main mein toh bhi ye yeh wo woh hi na aur ek kya".split(" "));
function lockGroups(cfg) {
  const max = cfg.maxW || 940, sm = cfg.size || 58, big = sm * (cfg.heroScale || 2);
  return chunkWords(cfg.words, { ...cfg, chunk: cfg.chunk || 5, gap: cfg.gap ?? .34 }).map((ch) => {
    let a = ch.findIndex((w) => isHero(w, cfg)), hot = a >= 0, b = a; if (hot) while (b + 1 < ch.length && isHero(ch[b + 1], cfg)) b++;
    else { const sc = ch.map((w) => { const k = w.w.toLowerCase().replace(/[^\p{L}\p{N}\p{M}]/gu, ""); return weak.has(k) ? 0 : k.length; }), m = Math.max(...sc); a = b = m > 2 ? sc.lastIndexOf(m) : -1; }
    const rows = a < 0 ? [[ch, 0]] : [[ch.slice(0, a), 0], [ch.slice(a, b + 1), 1], [ch.slice(b + 1), 0]].filter((r) => r[0].length);
    const lay = rows.map(([ws, top]) => { const font = top ? cfg.heroFont || "Syne" : cfg.font || "GroteskBold", tx = (w) => (top ? w.w.replace(/[,.;:]+$/, "") : w.w), full = ws.map(tx).join(" "), size = fit(full, font, top ? (hot ? big : big * .78) : sm, max, top ? -2 : 0), sp = size * .26; return { ws, top, font, size, sp, tx, w: ws.map((w) => textW(tx(w), font, size, top ? -2 : 0)) }; });
    return { ch, hot, lay, s: ch[0].s, e: ch[ch.length - 1].e };
  });
}
window.ccLockup = (cfg, t) => {
  if (!LOCK) LOCK = lockGroups(cfg); if (t < 0) return LOCK;
  for (let i = 0; i < LOCK.length; i++) {
    const g = LOCK[i], next = LOCK[i + 1], cut = Math.min(...(cfg.breaks || []).filter((x) => x >= g.e - .06), 1e9), end = Math.min(g.e + (cfg.hold ?? .3), next ? next.s : 1e9, cut), outD = 3 * F; if (t < g.s - .001 || t >= end) continue;
    const po = clamp((t - (end - outD)) / outD), yo = (cfg.yAt || []).find(([a, b]) => g.s >= a - .02 && g.s < b), cy = yo ? yo[2] : cfg.y || 1270;
    const H0 = g.lay.reduce((a, r) => a + r.size * (r.top ? .92 : 1.12), 0); let y = cy - H0 / 2; c.save(); c.globalAlpha = 1 - po * po; if (po > 0) { c.translate(W / 2, cy); c.scale(1 - .05 * po, 1 - .05 * po); c.translate(-W / 2, -cy); }
    for (const r of g.lay) {
      y += r.size * (r.top ? .86 : .9); const tot = r.w.reduce((a, b) => a + b, 0) + r.sp * (r.ws.length - 1); let x = W / 2 - tot / 2; const x0 = x;
      const day = (window.MO.elements || []).some((e) => e.type === "field" && !e.behind && ["accent", "brand", "chalk"].includes(e.color || "accent") && g.s >= e.t[0] - .05 && g.s < e.t[1]), fill = day ? dark() : r.top && g.hot ? (cfg.heroFill || accent()) : light(); // dark words on a light scene
      r.ws.forEach((w, k) => { const u = clamp((t - w.s) / (9 * F)); if (t >= w.s - .001) { const e = backOut(u); c.save(); c.globalAlpha *= clamp(.25 + u * 3); if (u < .4) c.filter = `blur(${((.4 - u) * 14).toFixed(1)}px)`; c.translate(0, (1 - e) * (r.top ? 78 : 46));
        drawText(r.tx(w), x, y, { font: r.font, size: r.size, track: r.top ? -2 : 0, color: fill === "brand" ? brandFill(x0, y - r.size * .8, tot, r.size * .8) : fill, glow: r.top && g.hot && !day ? cfg.glow ?? 34 : 0, shadow: !day, shadowBlur: 18, shadowY: 4 }); c.restore(); } x += r.w[k] + r.sp; });
      y += r.size * (r.top ? (r.ws.some((w) => INDIC.test(w.w)) ? .24 : .06) : .22);
    }
    c.restore();
  }
};
const reset0 = window.ccReset; window.ccReset = () => { LOCK = null; reset0(); };

// ---------- fields, blocks, light ----------
function mesh(t, a, y0 = 1180, h = 700) { c.save(); c.strokeStyle = B.dim; c.lineWidth = 1.6; for (let i = 0; i < 26; i++) { const k = i / 25; c.globalAlpha = a * (.25 + .75 * (1 - k)); c.beginPath(); for (let x = -20; x <= W + 20; x += 20) { const u = x / W, y = y0 + k * h - Math.sin(u * 4.2 + t * .35 + k * 1.4) * 150 * (1 - k * .5) - Math.sin(u * 9 - t * .25 + k * 3) * 36; x < 0 ? c.moveTo(x, y) : c.lineTo(x, y); } c.stroke(); } c.restore(); }
function gridLines(a, col) { c.save(); c.strokeStyle = col; c.globalAlpha *= a; c.lineWidth = 2; c.beginPath(); for (const x of [W * .25, W * .5, W * .75]) { c.moveTo(x, 0); c.lineTo(x, H); } for (const y of [H * .2, H * .4, H * .6, H * .8]) { c.moveTo(0, y); c.lineTo(W, y); } c.stroke(); c.restore(); }
EL.field = (el, t) => { // full-frame colour behind the speaker. With behind:true it turns the shot into a cut-out poster
  const age = t - el.t[0], left = el.t[1] - t, cols = 4, rows = 7, cw = W / cols, ch = H / rows, R = rng(el.seed || 3), name = el.color || "accent"; c.save(); c.globalAlpha = el.opacity ?? 1; c.fillStyle = paint(name, 0, 0, W, H);
  const checker = el.pattern === "checker", mode = el.in || "blocks";
  for (let r = 0; r < rows; r++) for (let k = 0; k < cols; k++) { const d = R(), e = R(); if (checker && (r + k) % 2) continue; const pin = mode === "cut" ? 1 : clamp((age - d * 5 * F) / (2 * F)), pout = el.out === "cut" ? 1 : clamp((left - e * 4 * F) / (2 * F)); if (pin >= .5 && pout > .25) c.fillRect(k * cw - .5, r * ch - .5, cw + 1, ch + 1); }
  if (age > 6 * F || mode === "cut") { const on = ["ink", "darkbrand"].includes(name); if (el.pattern === "mesh") mesh(t, .8); else if (el.pattern !== "none" && !checker) gridLines(.28, on ? accent() : dark()); }
  c.restore();
};
EL.pixels = (el, t) => { // blocks that flicker round a word as it lands
  const s = el.size || 46, n = el.n || 9, R = rng(el.seed || 11), age = t - el.t[0], life = el.t[1] - el.t[0], bx = el.x ?? W / 2, by = el.y ?? 520, wx = (el.w || 900) / 2, wy = (el.h || 300) / 2; c.save();
  for (let i = 0; i < n; i++) { let gx = bx + (R() * 2 - 1) * wx, gy = by + (R() * 2 - 1) * wy; const t0 = R() * life * .5, st = Math.floor((age - t0) * 12); for (let q = 0; q < 5; q++) { const dx = Math.round(R() * 2 - 1), dy = Math.round(R() * 2 - 1), a = [.25, .5, 1][Math.floor(R() * 3)], from = R() * 4; if (st >= from && st < from + 4 && age >= t0) { c.globalAlpha = a * clamp((life - age) / (4 * F)); c.fillStyle = i % 4 === 3 ? light() : accent(); c.fillRect(Math.round(gx / s) * s, Math.round(gy / s) * s, s + .5, s + .5); } gx += dx * s; gy += dy * s; } } c.restore();
};
EL.halftone = (el, t) => { // a ring of dots that opens outwards
  const d = el.t[1] - el.t[0], u = clamp((t - el.t[0]) / d), x0 = el.x ?? W / 2, y0 = el.y ?? 620, R = (el.radius || 620) * ease("softLand", u), band = 40 + 170 * (1 - u), g = 24; c.save(); c.fillStyle = el.color || accent(); c.globalAlpha = (1 - u) ** .8; c.beginPath();
  for (let y = y0 - R - band; y < y0 + R + band; y += g) for (let x = x0 - R - band; x < x0 + R + band; x += g) { const a = Math.atan2(y - y0, x - x0), q = Math.abs(Math.hypot(x - x0, y - y0) - R * (1 + .07 * Math.sin(a * 5 + 1))) / band; if (q < 1) { const r = (1 - q) * g * .46; c.moveTo(x + r, y); c.arc(x, y, r, 0, 7); } } c.fill(); c.restore();
};
EL.streak = (el, t) => { // two strands of light run up the speaker and burst into dots
  const run = el.run || .5, age = t - el.t[0], x1 = el.x ?? W / 2, y1 = el.y ?? 620, y0 = el.y0 ?? H + 60, at = (u, k) => [x1 + Math.sin(u * 7.5 + k * 2.2) * 120 * (1 - u) * (k ? -1 : 1) + (1 - u) * 60, y0 + (y1 - y0) * u];
  const head = ease("silk", clamp(age / run)), tail = ease("silk", clamp((age - run * .42) / run)); if (tail < 1) for (const k of [0, 1]) { const pts = []; for (let i = 0; i <= 44; i++) pts.push(at(tail + (head - tail) * i / 44, k)); c.save(); c.lineCap = "round"; c.globalCompositeOperation = "lighter"; const col = k ? "#ffffff" : accent(); c.shadowColor = accent(); c.shadowBlur = 70; c.strokeStyle = accent(); c.globalAlpha = .5; c.lineWidth = 8; c.beginPath(); pts.slice(12).forEach((q, i) => (i ? c.lineTo(...q) : c.moveTo(...q))); c.stroke(); c.shadowBlur = 0; c.strokeStyle = col;
    for (let i = 1; i < pts.length; i++) { c.globalAlpha = (i / 44) ** 1.4; c.lineWidth = (k ? 7 : 20) * (i / 44); c.beginPath(); c.moveTo(...pts[i - 1]); c.lineTo(...pts[i]); c.stroke(); } c.restore(); }
  if (age > run * .8) EL.halftone({ ...el, y: y1, x: x1, t: [el.t[0] + run * .8, el.t[1]] }, t);
};
EL.halo = (el, t, ph) => { // the neon ring from the brand portrait, drawn on behind the presenter
  const x = el.x ?? W / 2, y = el.y ?? 760, r = el.radius || 430, p = ease("silk", clamp((t - el.t[0]) / .6)), q = 1 - ease("accelExit", ph.pout), br = 1 + .08 * Math.sin(t * 3); c.save(); c.globalAlpha = q; c.lineCap = "round"; c.beginPath(); c.arc(x, y, r, -2.2, -2.2 + Math.PI * 2 * p); c.shadowColor = accent(); c.strokeStyle = accent(); for (const [w, b, a] of [[26, 110 * br, .35], [14, 50, .8], [7, 18, 1]]) { c.globalAlpha = q * a; c.lineWidth = w; c.shadowBlur = b; c.stroke(); } c.strokeStyle = "#FBFFE2"; c.shadowBlur = 0; c.lineWidth = 4; c.stroke(); c.restore();
};
// ---------- brand components ----------
EL.tag = (el, t, ph) => { const s = el.size || 34, txt = el.text.toUpperCase(), tr = s * .12, w = textW(txt, "GroteskLabel", s, tr), x = el.x ?? W / 2, y = el.y ?? 300, pw = w + s * 1.9, h = s * 1.9; c.save(); applyPhase(ph, x, y, pw, h); c.beginPath(); c.roundRect(x - pw / 2, y - h / 2, pw, h, h / 2); c.fillStyle = el.solid ? accent() : hexA(dark(), .72); c.fill(); c.lineWidth = 3; c.strokeStyle = accent(); c.stroke(); drawText(txt, x + tr / 2, y + s * .35, { font: "GroteskLabel", size: s, track: tr, align: "center", color: el.solid ? dark() : accent(), shadow: false }); c.restore(); };
EL.pills = (el, t, ph) => { // a spoken list: the row being said is lit, the ones before it cool down
  const items = el.items || [], s = el.size || 56, h = s * 2, gap = el.gap ?? 26; let y = el.y ?? 760; const now = items.reduce((a, it, i) => (t >= it.at ? i : a), -1); c.save(); applyPhase({ ...ph, ...(ph.pout > 0 ? {} : { a: 1, dy: 0, dx: 0, s: 1, blur: 0 }) }, W / 2, y, 900, h * items.length);
  items.forEach((it, i) => { const u = clamp((t - it.at) / (9 * F)); if (u > 0) { const e = backOut(u), hot = i === now, iw = it.icon ? h * .62 : 0, z = fit(it.label, "Syne", s, 760 - iw), w = textW(it.label, "Syne", z) + iw + s * 1.7, x = (el.x ?? W / 2) - w / 2 + (i % 2 ? 1 : -1) * (el.zig ?? 34);
      c.save(); c.globalAlpha *= clamp(u * 3); c.translate(0, (1 - e) * 80); if (hot) { c.shadowColor = accent(); c.shadowBlur = 46; } else { c.shadowColor = "rgba(0,0,0,.5)"; c.shadowBlur = 30; } c.fillStyle = hot ? brandFill(x, y, w, h) : "rgba(13,13,13,.86)"; c.beginPath(); c.roundRect(x, y, w, h, 30); c.fill(); c.shadowBlur = 0; c.lineWidth = 3; c.strokeStyle = hexA(accent(), hot ? 1 : .45); c.stroke();
      if (it.icon) drawIcon(it.icon, x + s * .7, y + h * .24, h * .52, hot ? dark() : accent()); drawText(it.label, x + s * .85 + iw, y + h / 2 + z * .35, { font: "Syne", size: z, color: hot ? dark() : light(), shadow: false }); c.restore(); } y += h + gap; }); c.restore();
};
EL.icon = (el, t, ph) => { const h = el.h || 200, w = (ICONS[el.name] || { w: 100 }).w * h / 100, x = el.x ?? W / 2, y = el.y ?? 900; c.save(); applyPhase(ph, x, y, w, h); c.shadowColor = accent(); c.shadowBlur = el.glow ?? 40; drawIcon(el.name, x - w / 2, y - h / 2, h, el.color || "brand"); c.restore(); };
EL.logo = (el, t, ph) => { const x = el.x ?? W / 2, y = el.y ?? 900; c.save(); c.globalAlpha = ph.pout > 0 ? ph.a : 1; drawMark(x, y, el.h || 160, paint(el.color || "accent"), clamp((t - el.t[0]) / .55)); c.restore(); };
EL.endcard = (el, t) => { // ring, mark, wordmark, handle. The last word stays the speaker's own line
  const age = t - el.t[0], fade = ease("softLand", clamp(age / (5 * F))); c.save(); c.globalAlpha = fade * (el.opacity ?? 1); c.fillStyle = dark(); c.fillRect(0, 0, W, H); const g = c.createRadialGradient(W / 2, 760, 0, W / 2, 760, 900); g.addColorStop(0, isBrand() ? "#1E2800" : dark()); g.addColorStop(1, hexA(dark(), 0)); c.fillStyle = g; c.fillRect(0, 0, W, H); mesh(t, .7 * fade); c.globalAlpha = 1;
  const end = { t: el.t, x: W / 2, y: 720, radius: 270 }; EL.halo(end, t, { pout: 0 }); drawMark(W / 2, 720, 170, accent(), clamp((age - .12) / .5));
  const word = el.word || "CUT.AND.CODE"; letters(word, W / 2 + 14, 1150, { font: "GroteskBold", size: 84, track: 16, age: age - .3, color: light(), shadow: false, stagger: F });
  if (el.line) { const z = fit(el.line, "Syne", 92, 920); const u = clamp((age - .5) / (9 * F)); if (u > 0) { c.save(); c.globalAlpha = clamp(u * 3); drawText(el.line, W / 2, 1300 + (1 - backOut(u)) * 60, { font: "Syne", size: z, color: "brand", align: "center", shadow: false }); c.restore(); } }
  if (el.handle !== "") EL.tag({ text: el.handle || "@cut.and.code", y: el.line ? 1420 : 1290, t: el.t }, t, { a: clamp((age - .6) / .2), s: 1, dx: 0, dy: (1 - ease("softLand", clamp((age - .6) / .3))) * 40, blur: 0, clip: 1 }); c.restore();
};
window.ccBeam = (b, r, t, col) => { const g = c.createConicGradient(t * 3.4, b.x + b.w / 2, b.y + b.h / 2), k = col || accent(); g.addColorStop(0, k); g.addColorStop(.08, "#FBFFE2"); g.addColorStop(.12, k); g.addColorStop(.3, hexA(k, .12)); g.addColorStop(.85, hexA(k, .12)); g.addColorStop(1, k); c.save(); c.strokeStyle = g; c.shadowColor = k; for (const [w, s] of [[10, 40], [4, 0]]) { c.lineWidth = w; c.shadowBlur = s; c.beginPath(); c.roundRect(b.x, b.y, b.w, b.h, r); c.stroke(); } c.restore(); };
window.ccWave = (b, t) => { const p = new Path2D(), e = new Path2D(), y = (x) => b.y + b.h + Math.sin(x * .0125 + t * 2.6) * 24 + Math.sin(x * .031 - t * 1.9) * 12; p.moveTo(b.x, b.y); p.lineTo(b.x + b.w, b.y); for (let i = 0; i <= 60; i++) { const x = b.x + b.w * (1 - i / 60); p.lineTo(x, y(x)); i ? e.lineTo(x, y(x)) : e.moveTo(x, y(x)); } p.closePath(); return [p, e]; };

// ---------- looks: change the picture itself, whole frame, room only or speaker only ----------
for (const k of ["look", "cutzoom"]) EL[k] = () => {};
const cvs = () => { const q = document.createElement("canvas"); q.width = W; q.height = H; return q; }; let PC = null, SC = null, DOTS = null;
const live = (t, ty) => (window.MO.elements || []).filter((e) => e.type === ty && t >= e.t[0] - 1e-6 && t < e.t[1] - 1e-6);
const ramp = (e, t) => { const r = e.ramp ?? 0; return r ? Math.min(ease("softLand", clamp((t - e.t[0]) / r)), clamp((e.t[1] - t) / r)) : 1; };
const pulseOn = (e, t) => !e.pulses || Math.floor((t - e.t[0]) * FPS / 3) % 2 === 0 && (t - e.t[0]) * FPS < e.pulses * 6;
const filt = (e, k) => ({ mono: `grayscale(${k}) contrast(${1 + .25 * k})`, halftone: `grayscale(${k}) brightness(${1 + .45 * k}) contrast(${1 + .25 * k})`, invert: "invert(1) grayscale(1) contrast(1.35)", blur: `blur(${(18 * k).toFixed(1)}px) brightness(${1 - .4 * k})`, dim: `brightness(${1 - (e.amount ?? .6) * k})`, silhouette: "none" }[e.kind] || "none");
const filters = (list, t) => list.filter((e) => pulseOn(e, t)).map((e) => filt(e, ramp(e, t))).filter((x) => x !== "none").join(" ") || "none";
window.ccLook = {
  needs: (t) => live(t, "look").length + live(t, "cutzoom").length > 0,
  room(t, video) { const L = live(t, "look").filter((e) => (e.on || "all") !== "person"); c.save(); c.filter = filters(L, t); const m = L.some((e) => e.kind === "blur") ? 40 : 0; c.drawImage(video, -m, -m, W + 2 * m, H + 2 * m); c.restore(); },
  person(t, video, matte) {
    if (!matte) return; PC = PC || cvs(); const p = PC.getContext("2d"), L = live(t, "look").filter((e) => (e.on || "all") !== "room"); p.globalCompositeOperation = "copy"; p.filter = filters(L, t); p.drawImage(video, 0, 0, W, H); p.filter = "none"; p.globalCompositeOperation = "destination-in"; p.drawImage(matte, 0, 0, W, H); p.globalCompositeOperation = "source-atop";
    for (const e of L) { if (!pulseOn(e, t)) continue; if (e.kind === "silhouette") { p.fillStyle = paint(e.color || "#FFFFFF", 0, 0, W, H); p.fillRect(0, 0, W, H); } if (e.kind === "halftone") { if (!DOTS) { const d = document.createElement("canvas"); d.width = d.height = 12; const x = d.getContext("2d"); x.fillStyle = "rgba(0,0,0,.42)"; for (const [a, b] of [[3, 3], [9, 9]]) { x.beginPath(); x.arc(a, b, 2.5, 0, 7); x.fill(); } DOTS = p.createPattern(d, "repeat"); } p.globalAlpha = ramp(e, t); p.fillStyle = DOTS; p.fillRect(0, 0, W, H); p.globalAlpha = 1; } }
    const rim = L.find((e) => e.rim), sil = L.some((e) => e.kind === "silhouette" && pulseOn(e, t)), field = live(t, "field").some((e) => e.behind); c.save(); if (rim || sil) { c.shadowColor = sil ? "#ffffff" : accent(); c.shadowBlur = 60; c.drawImage(PC, 0, 0); } else if (field) { c.shadowColor = "rgba(0,0,0,.55)"; c.shadowBlur = 50; } c.drawImage(PC, 0, 0); c.restore();
  },
  camera(t) { // a move that starts before the cut and lands after it, so the cut disappears inside it
    const e = live(t, "cutzoom")[0]; if (!e) return; const at = e.at ?? (e.t[0] + e.t[1]) / 2, pre = t < at - 1e-3, u = pre ? clamp((t + F - e.t[0]) / (at - e.t[0])) : clamp((t - at) / (e.t[1] - at)), k = pre ? u ** 3 : 1 - (1 - (1 - u) ** 3), amt = e.amount ?? .55;
    SC = SC || cvs(); const s = SC.getContext("2d"); s.globalCompositeOperation = "copy"; s.drawImage(c.canvas, 0, 0); c.save(); c.globalCompositeOperation = "source-over"; const n = 7, fx = e.x ?? W / 2, fy = e.y ?? 700;
    for (let i = 0; i < n; i++) { c.globalAlpha = 1 / (i + 1); const q = (i / (n - 1) - .5); if (e.kind === "whip") { const d = (pre ? -1 : 1) * k * W * .5 * (e.dir === "right" ? -1 : 1) + q * k * 260; const z = 1.02; for (const m of [-1, 0, 1]) { c.save(); c.translate(d + m * W, 0); if (m) { c.translate(W, 0); c.scale(-1, 1); } c.drawImage(SC, -W * (z - 1) / 2, 0, W * z, H); c.restore(); } } else { const z = 1 + k * amt * (1 + (q + .5) * .5); c.save(); c.translate(fx, fy); c.scale(z, z); c.translate(-fx, -fy); c.drawImage(SC, 0, 0); c.restore(); } }
    c.globalAlpha = 1; if (e.flash !== false) { c.globalCompositeOperation = "screen"; const a = (pre ? k : (1 - u) ** 2) * (e.flash ?? .75); for (const [x, y, r, d] of [[W * (.15 + .7 * u), 480, 900, 1], [W * (.9 - .6 * u), 1500, 800, .8]]) { const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, hexA(accent(), a * d)); g.addColorStop(.5, hexA(isBrand() ? B.dim : accent(), a * d * .5)); g.addColorStop(1, hexA(accent(), 0)); c.fillStyle = g; c.fillRect(0, 0, W, H); } } c.restore();
  },
};
window.ccIcons = Object.keys(ICONS);
})();

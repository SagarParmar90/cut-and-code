// Live edits. When an agent saves motion.json, the Studio works out what changed and carries it out one step at a
// time: that agent's own cursor picks the tool, lands the layer on its track, and the stage plays the new moment.
// The steps shown are the real changes in the file. Only their pacing is ours, and touching anything skips ahead.
let LIVE = null, WATCH = true, HOLD = false, heard = null;
const CURS = new Map(), nap = (ms) => new Promise((r) => setTimeout(r, ms));
const EMPTY = () => ({ ...strip(M), elements: [], captions: null });

function cursor(by) {
  let q = CURS.get(by); if (q) return q;
  const d = document.createElement("div"); d.className = "agent"; d.style.setProperty("--a", hue(by));
  d.innerHTML = `<svg viewBox="0 0 16 16"><path d="M1 1l5 13 2-6 6-2z"/></svg><b></b><p></p><em></em>`; d.querySelector("b").textContent = by; document.body.appendChild(d);
  const s = $("stage").getBoundingClientRect(); q = { d, by, x: s.left + s.width / 2, y: s.bottom - 90 }; d.style.transform = `translate(${q.x}px,${q.y}px)`; CURS.set(by, q); return q;
}
function rest(q) { clearTimeout(q.t1); clearTimeout(q.t2); q.d.classList.remove("idle"); q.t1 = setTimeout(() => q.d.classList.add("idle"), 9000); q.t2 = setTimeout(() => { q.d.remove(); CURS.delete(q.by); }, 90000); }
function say(q, text) { const p = q.d.querySelector("p"); p.textContent = text || ""; clearTimeout(q.t3); if (text) q.t3 = setTimeout(() => (p.textContent = ""), 5000); }
async function go(q, x, y, ms = 420) { // stays on screen, and flips its label near the right edge
  q.x = Math.max(4, Math.min(innerWidth - 16, x)); q.y = Math.max(52, Math.min(innerHeight - 24, y)); q.d.classList.toggle("flip", q.x > innerWidth - 250); q.d.style.transitionDuration = ms + "ms"; q.d.style.transform = `translate(${q.x}px,${q.y}px)`; rest(q); await nap(ms);
}
async function press(q, el) { q.d.classList.add("down"); if (el) el.classList.add("press"); await nap(130); q.d.classList.remove("down"); if (el) el.classList.remove("press"); }
const mid = (el, fx = .5) => { const r = el.getBoundingClientRect(); return [r.left + Math.min(r.width * fx, 60), r.top + r.height / 2]; };
const barOf = (e) => [...document.querySelectorAll(".bar")].find((b) => b._el === e);
const into = (el) => el && el.scrollIntoView({ block: "nearest", inline: "nearest" });

function diff(a, b) { // the steps that turn plan a into plan b
  const S = JSON.stringify, left = a.elements.slice(), fresh = [], ops = [];
  for (const e of b.elements) { const i = left.findIndex((x) => S(x) === S(e)); if (i >= 0) left.splice(i, 1); else fresh.push(e); }
  const adds = [];
  for (const e of fresh) { const same = left.filter((x) => x.type === e.type), near = same.find((x) => label(x) === label(e)) || same.find((x) => Math.abs(x.t[0] - e.t[0]) < .05); if (near) { left.splice(left.indexOf(near), 1); ops.push({ op: "edit", from: near, e }); } else adds.push({ op: "add", e }); }
  left.forEach((from) => ops.unshift({ op: "remove", from, e: from }));
  if (S(a.captions || null) !== S(b.captions || null)) ops.push({ op: "captions" });
  return [...ops, ...adds.sort((x, y) => x.e.t[0] - y.e.t[0])];
}
const logged = (o, rows) => [...rows].reverse().find((r) => r.el && o.e && r.el.type === o.e.type && Math.abs(r.el.t - o.e.t[0]) < .03);
function author(o, rows, recent) { // `motion layer` logs who did what; otherwise the last agent that spoke
  const r = logged(o, rows); if (r) return r.by;
  const last = [...rows].reverse().find((r) => !["Studio", "You", "Check"].includes(r.by) && (!recent || Date.now() / 1000 - r.ts < 900)); return last ? last.by : "Agent";
}

async function play(full, from, ops, title, name) {
  const me = (LIVE = { full, muted: v.muted }), ok = () => LIVE === me, pace = ops.length > 24 ? .45 : ops.length > 9 ? .7 : 1, order = strip(full).elements.map((e) => JSON.stringify(e)), KEY = (e) => { const i = order.indexOf(JSON.stringify(strip(e))); return i < 0 ? 1e9 : i; };
  const work = { ...full, elements: from.elements.slice(), captions: from.captions }, sound = AMP.sound; AMP.sound = []; if (!work.captions) delete work.captions;
  v.pause(); v.muted = true; sel = null; M = work; window.MO = M; HOLD = false; window.ccReset(); layers(); timeline(); inspect(); code(); $("replay").textContent = "Skip"; $("live").classList.add("busy");
  const draw = (fresh) => { M.elements.sort((a, b) => KEY(a) - KEY(b)); window.ccReset(); layers(); timeline(fresh); inspect(); reveal(); into($("layers").querySelector(".on")); };
  const watch = async (a, b) => { v.currentTime = Math.max(0, a - .12); await nap(160); if (!ok()) return; v.play().catch(() => {}); await nap(Math.min(1700, Math.max(700, (b - a) * 1000 + 250)) * pace); if (ok()) { v.pause(); v.currentTime = Math.min(b - .08, a + Math.max(.3, (b - a) * .6)); } }; // rests on the layer, not after it
  for (let i = 0; i < ops.length && ok(); i++) {
    const o = ops[i], e = o.e, by = name || author(o, LAST, true), q = cursor(by); status(`${title} ${i + 1} of ${ops.length}`);
    if (o.op === "captions") {
      say(q, "timing the captions"); M.captions = full.captions; if (!M.captions) delete M.captions; draw(); const b = [...document.querySelectorAll(".bar")].find((x) => x.style.cssText.includes("--t-cap")); if (b) { b.classList.add("new"); await go(q, ...mid(b)); if (!ok()) return; }
      const w = M.captions && M.captions.words[0]; if (w) await watch(w.s, w.s + 1.4); continue;
    }
    const nm = (TYPES[e.type] || ["", e.type])[1], what = label(e) === nm ? nm : `${nm}: ${label(e)}`.slice(0, 44);
    if (o.op === "add") {
      const tool = $("lib").querySelector(`[data-k="${e.type}"]`); say(q, e.why ? String(e.why).slice(0, 90) : "");
      if (tool) { into(tool); await go(q, ...mid(tool), 420 * pace); if (!ok()) return; await press(q, tool); if (!ok()) return; }
      q.d.querySelector("em").textContent = what; q.d.style.setProperty("--c", tint(e.type)); q.d.classList.add("carry");
      M.elements.push(e); sel = e; v.currentTime = Math.min(e.t[1] - .05, e.t[0] + .02); draw(); const b = barOf(e); if (b) { b.style.opacity = 0; into(b); await go(q, ...mid(b, .3), 520 * pace); }
      q.d.classList.remove("carry"); if (!ok()) return; const bb = barOf(e); if (bb) { bb.style.opacity = ""; bb.classList.add("new"); }
    } else {
      const b = barOf(o.from) || barOf(e); say(q, o.op === "remove" ? `removing ${what}` : `changing ${what}`); if (b) { into(b); await go(q, ...mid(b, .3), 420 * pace); if (!ok()) return; await press(q, b); if (!ok()) return; }
      const at = M.elements.findIndex((x) => JSON.stringify(strip(x)) === JSON.stringify(strip(o.from))); if (at >= 0) M.elements.splice(at, 1);
      if (o.op === "remove") { sel = null; draw(); await nap(450 * pace); continue; } M.elements.push(e); sel = e; draw([e]);
    }
    if (!ok()) return; const a = area(e), fr = $("frame").getBoundingClientRect(); const run = watch(e.t[0], e.t[1]); if (a) go(q, fr.left + (a[0] + a[2] * .82) * fr.width / 1080, fr.top + Math.min(1750, a[1] + a[3] * .9) * fr.height / 1920, 480); await run;
  }
  if (ok()) { AMP.sound = sound; settle(); }
}
function settle() { // whatever was on its way is simply there now
  const me = LIVE; if (!me) return; LIVE = null; HOLD = false; v.pause(); v.muted = me.muted; const i = sel && sel.t ? JSON.stringify(strip(sel)) : null; M = me.full; window.MO = M; sel = i ? M.elements.find((e) => JSON.stringify(strip(e)) === i) || null : null;
  CURS.forEach((q) => { q.d.classList.remove("carry", "down"); rest(q); }); $("replay").textContent = "Replay build"; $("live").classList.remove("busy"); window.ccReset(); layers(); timeline(); inspect(); brand(); code(); status("Up to date"); hear(); api("/sounds").then((x) => x.json()).then((x) => { AMP.sound = x; if (!LIVE) timeline(); });
}
// what agents say (`motion note`) shows on their own cursor, over the moment they mean
function speak(rows) {
  const last = rows.length ? rows[rows.length - 1].ts : 0; if (heard === null) { heard = last; return; } const fresh = rows.filter((r) => r.ts > heard && !r.el && r.by !== "Studio"); heard = Math.max(heard, last); if (!WATCH) return;
  for (const r of fresh.slice(-3)) { const q = cursor(r.by); say(q, r.text); rest(q); if (r.at != null && !LIVE) { const l = $("tlin").getBoundingClientRect(); go(q, l.left + r.at * PX, l.top + 14); } }
}
// ---------- the reel's sound effects, at the level they will have in the render ----------
const fx = new Audio(); fx.preload = "auto"; let FXDEF = -22, fxOf = null;
function hear() { if (fxOf === STAMP || LIVE) return; fxOf = STAMP; fx.src = "/sfx?k=" + K + "&n=" + STAMP; }
function follow() { // keeps the effects beside the picture
  fx.volume = M && M.sfx !== false ? Math.min(1, 10 ** ((M.sfxPeak ?? FXDEF) / 20)) : 0; if (v.paused || LIVE || !fx.duration) { if (!fx.paused) fx.pause(); return; }
  if (Math.abs(fx.currentTime - v.currentTime) > .09) fx.currentTime = v.currentTime; if (fx.paused) fx.play().catch(() => {});
}
for (const k of ["pointerdown", "keydown"]) addEventListener(k, (ev) => { if (LIVE && ev.isTrusted && !(ev.target.closest && ev.target.closest("#replay,#live"))) settle(); }, true);
$("live").onclick = () => { WATCH = !WATCH; $("live").classList.toggle("on", WATCH); if (!WATCH) settle(); };
$("replay").onclick = async () => { if (LIVE) return settle(); if (dirty && !(await save())) return; const full = M; play(full, EMPTY(), diff(EMPTY(), strip(full)), "Replaying", null); };

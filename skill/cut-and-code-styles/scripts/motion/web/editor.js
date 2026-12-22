// Cut & Code Studio: library and layers left, stage centre, plan and activity, motion inspector right, tracks below.
(() => {
const K = new URLSearchParams(location.search).get("k"), $ = (id) => document.getElementById(id);
const api = (p, opt = {}) => fetch(p + (p.includes("?") ? "&" : "?") + "k=" + K, { ...opt, headers: { "X-CC-Token": K, ...(opt.headers || {}) } });
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
const v = $("v"), mv = $("mv"), cv = $("c"), AMP = { sound: [], voice: [] };
let M, SC = [], DUR = 10, sel = null, hist = [], fut = [], PX = 60, dirty = false, STAMP = null, VIDEO = null, REPLAY = null, seen = 0;

// type: [track, label, icon path]
const TYPES = {
  stat: ["show", "Number", "M4 7l3-2v12M12 7a3 3 0 016 0c0 4-6 5-6 10h7"], bars: ["show", "Bars", "M5 19v-5M12 19V9M19 19V4"], grid: ["show", "Blocks", "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z"],
  steps: ["show", "Steps", "M4 6l2 2 3-4M13 6h7M4 16l2 2 3-4M13 16h7"], prompt: ["show", "Prompt", "M3 5h18v14H3zM7 10l3 2-3 2M12 15h5"], filecard: ["show", "File", "M6 3h8l4 4v14H6zM9 16h6"], arrow: ["show", "Arrow", "M4 19C6 10 12 6 20 6M14 3l6 3-4 5"],
  pills: ["show", "List", "M4 5h16v4H4zM4 11h13v4H4zM4 17h15v3H4z"], giant: ["type", "Behind", "M3 6h18M12 6v13M8 19h8"], tag: ["type", "Label", "M4 8h16v8H4zM8 12h8"],
  title: ["type", "Title", "M5 5h14M12 5v14"], text: ["type", "Text", "M4 7h16M4 12h11M4 17h14"], lower: ["type", "Name tag", "M3 14h18v6H3zM6 17h6"],
  underline: ["mark", "Underline", "M4 18c5-3 11-3 16-1M7 4v5a5 5 0 0010 0V4"], circle: ["mark", "Circle", "M12 5c6 0 9 3 9 7s-4 7-9 7-9-3-9-7 4-8 11-7"], burst: ["mark", "Burst", "M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2 2M16 16l2 2M18 6l-2 2M8 16l-2 2"],
  ring: ["mark", "Ripple", "M12 9a3 3 0 100 6 3 3 0 000-6M12 4a8 8 0 100 16 8 8 0 000-16"], glow: ["mark", "Glow", "M12 8a4 4 0 100 8 4 4 0 000-8M12 2v2M12 20v2M2 12h2M20 12h2"], wipe: ["mark", "Wipe", "M3 14c3-3 6 3 9 0s6 3 9 0M3 20h18"],
  look: ["look", "Look", "M12 4a8 8 0 100 16zM12 4a8 8 0 010 16"], cutzoom: ["look", "Cut move", "M4 9V4h5M20 15v5h-5M4 4l6 6M20 20l-6-6"], field: ["look", "Poster", "M4 3h16v18H4zM4 10h16M12 3v18"], halo: ["look", "Neon ring", "M12 4a8 8 0 100 16 8 8 0 000-16"], streak: ["look", "Light streak", "M8 21c8-5-2-9 5-18"], halftone: ["look", "Dot burst", "M6 6h1M12 5h1M18 6h1M5 12h1M12 12h2M19 12h1M6 18h1M12 19h1M18 18h1"], pixels: ["look", "Pixels", "M4 4h5v5H4zM9 9h5v5H9zM15 5h4v4h-4zM5 15h4v4H5z"],
  logo: ["brand", "Logo", "M12 5H8a7 7 0 000 14h4M17 9l-3 3 3 3M20 9l2 3-2 3"], icon: ["brand", "Icon", "M13 3L5 13h6l-1 8 8-11h-6z"], endcard: ["brand", "End card", "M4 4h16v16H4zM12 8a4 4 0 100 8 4 4 0 000-8"],
  image: ["media", "Image", "M3 5h18v14H3zM3 16l5-5 5 5 3-3 5 4"], clip: ["media", "B-roll", "M3 5h18v14H3zM10 9l5 3-5 3z"], box: ["media", "Panel", "M4 4h16v16H4z"],
};
const TRACKS = { type: "Type", show: "Graphics", look: "Effects", mark: "Accents", brand: "Brand", media: "Media" };
const GROUPS = { show: "Show the idea", type: "Type", look: "Effects", brand: "Brand", mark: "Accents", media: "Media" };
const tint = (ty) => `var(--t-${(TYPES[ty] || ["mark"])[0]})`;
const INS = ["rise", "mask-up", "pop-oversize", "slide-l", "slide-r", "blur-in", "drop", "fan", "draw", "cut"], OUTS = ["accel-up", "accel-down", "shrink", "mask-down", "slide-out-l", "slide-out-r", "blur-out", "suck", "hold", "undraw", "cut"];
const FONTS = ["Strong", "Poster", "Book", "Italic", "SerifItalic", "Syne", "SyneLight", "Grotesk", "GroteskLight", "GroteskBold"], EASES = ["softLand", "snapSettle", "silk", "leanOver", "linear"];
const F = 1 / 24, PRESETS = {
  Snap: { in: "pop-oversize", inEase: "snapSettle", inDur: 6 * F, out: "shrink", outDur: 5 * F }, Land: { in: "rise", inEase: "softLand", inDur: 10 * F, out: "accel-up", outDur: 7 * F },
  Glide: { in: "slide-l", inEase: "softLand", inDur: 14 * F, out: "slide-out-r", outDur: 9 * F }, Drift: { in: "blur-in", inEase: "silk", inDur: 18 * F, out: "blur-out", outDur: 12 * F },
};
const PHASED = ["text", "stat", "bars", "image", "clip", "prompt", "steps", "filecard"]; // types that take scale and opacity
const DEF = (t) => ({
  text: { text: "New text", size: 110, x: 540, y: 1100, in: "pop-oversize", out: "accel-up" }, title: { lines: [{ text: "Hook line" }, { text: "big word", font: "SerifItalic", size: 160, accent: true, upper: false }], size: 78, y: 270 },
  stat: { from: 0, to: 100, suffix: "%", label: "label", x: 540, y: 1100, size: 220, in: "pop-oversize", out: "shrink" }, bars: { values: [1, 1.5, 2.3, 3.5, 5.5, 9], x: 120, y: 1300, w: 840, h: 400 }, grid: { n: 6, cols: 6, size: 130, gap: 16, y: 980 },
  steps: { x: 60, y: 860, w: 960, h: 480, title: "STEPS", items: [{ label: "First", at: t + .3, done: t + .9 }, { label: "Second", at: t + 1, done: t + 1.6 }] }, prompt: { x: 60, y: 900, w: 960, h: 340, title: "prompt", lines: [{ text: "type the prompt here", at: t + .3, cps: 16 }] },
  filecard: { x: 80, y: 960, w: 920, h: 300, name: "file.mp4", sub: "details", bar: [t + .3, t + 1.5], badge: "READY" }, underline: { x: 240, y: 1000, w: 600, out: "undraw" }, circle: { x: 290, y: 820, w: 500, h: 220, out: "undraw" }, arrow: { from: [200, 1200], to: [800, 900], out: "undraw" },
  giant: { text: "word", y: 450, color: "brand", behind: true, out: "suck", inDur: .2 }, pills: { y: 930, size: 50, items: [{ label: "First", at: t + .1, icon: "scissors" }, { label: "Second", at: t + .7, icon: "code" }, { label: "Third", at: t + 1.3, icon: "bolt" }] }, tag: { text: "Label", y: 300, in: "rise", out: "accel-up" },
  look: { kind: "halftone", on: "person" }, cutzoom: { kind: "zoom", ...cutAt(t) }, field: { color: "accent", pattern: "grid", in: "blocks", behind: true }, halo: { y: 640, radius: 430, behind: true }, streak: { x: 540, y: 560 }, halftone: { x: 540, y: 620 }, pixels: { x: 540, y: 420, w: 900, h: 360, behind: true }, logo: { x: 540, y: 900, h: 160 }, icon: { name: "bolt", x: 540, y: 1000, h: 200, in: "pop-oversize", out: "shrink" }, endcard: { word: "CUT.AND.CODE", line: "Automation win", handle: "@cut.and.code", t: [+Math.max(0, DUR - 1.7).toFixed(2), DUR] },
  burst: { x: 540, y: 1000, count: 40 }, ring: { x: 540, y: 1000 }, glow: { x: 540, y: 900 }, wipe: { dir: "up" }, lower: { title: "NAME", sub: "role", y: 1300 }, image: { x: 340, y: 900, w: 400, h: 400, radius: 28, in: "pop-oversize", out: "shrink" }, box: { x: 0, y: 960, w: 1080, h: 500, color: "#0E0E10" },
});
const cutAt = (t) => { const cut = SC.map((s) => s[0]).filter((x) => x > .3).reduce((p, q) => (Math.abs(q - t) < Math.abs(p - t) ? q : p), 1e9), at = cut < 1e9 ? cut : Math.max(.3, t); return { at: +at.toFixed(3), t: [+(at - 4 * F).toFixed(3), +(at + 7 * F).toFixed(3)] }; }; // a cut move belongs on the nearest cut
const strip = (m) => JSON.parse(JSON.stringify(m, (k, x) => (["_assets", "_scenes", "_clips", "_fit"].includes(k) ? undefined : x)));
const clock = (ts) => new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
const label = (e) => e.text || (e.lines ? e.lines.map((l) => l.text).join(" ") : "") || e.label || e.title || e.name || e.src || (TYPES[e.type] || [])[1] || e.type;
const status = (s) => { $("status").textContent = s; $("status").title = s; };
function snap(state) { hist.push(state || JSON.stringify(strip(M))); if (hist.length > 80) hist.shift(); fut = []; }
let codeT = 0;
function changed(rebuild = true) { dirty = true; $("approve").checked = false; gate(); window.ccReset(); status("Unsaved changes"); if (rebuild) { layers(); timeline(); } clearTimeout(codeT); codeT = setTimeout(code, 250); }
function swap(m) { m._assets = M._assets; m._clips = M._clips; m._scenes = SC.map((s) => s.slice(0, 4)); m.elements = m.elements || []; const i = M.elements.indexOf(sel), cap = sel === M.captions; M = m; window.MO = M; sel = cap ? M.captions : M.elements[i] || null; window.ccReset(); return window.ccLoadImages(); }

// ---------- load and stay in step with the file ----------
async function load(first) {
  const r = await api("/motion"); if (!r.ok) return status("Could not read the plan file");
  const d = await r.json(), old = M && !first ? strip(M).elements.map((e) => JSON.stringify(e)) : null;
  SC = d.scenes; DUR = d.duration; STAMP = d.stamp; const keep = sel && M ? M.elements.indexOf(sel) : -1, cap = M && sel === M.captions;
  M = d.motion; M.elements = M.elements || []; M.elements.forEach((e) => (e.t = e.t.map((x) => +(+x).toFixed(3)))); M._scenes = SC.map((s) => s.slice(0, 4)); window.MO = M; window.ccReset(); await window.ccLoadImages();
  sel = cap ? M.captions : M.elements[keep] || null; dirty = false; $("pname").textContent = d.project; $("fname").textContent = d.path;
  if (d.matte && !mv.src) { mv.src = "/matte?k=" + K; window.ccPerson = person; }
  const fresh = old ? M.elements.filter((e) => !old.includes(JSON.stringify(strip(e)))) : [];
  brand(); layers(); timeline(fresh); inspect(); code(); api("/sounds").then((x) => x.json()).then((x) => { AMP.sound = x; timeline(); });
  return fresh;
}
let person_c = null, person_t = -1;
function person() { // speaker cut-out for type behind them, from the matte video
  if (!mv.videoWidth || !((M.captions || {}).behind || M.elements.some((e) => (e.behind || e.type === "look" || e.type === "cutzoom") && v.currentTime >= e.t[0] - .1 && v.currentTime <= e.t[1] + .1))) return null;
  if (v.paused && Math.abs(mv.currentTime - v.currentTime) > .02 && !mv.seeking) mv.currentTime = v.currentTime;
  if (!v.paused && (mv.paused || Math.abs(mv.currentTime - v.currentTime) > .12)) { mv.currentTime = v.currentTime; mv.play().catch(() => {}); } if (v.paused && !mv.paused) mv.pause();
  if (!person_c) { person_c = document.createElement("canvas"); person_c.width = 270; person_c.height = 480; }
  if (mv.readyState < 2) return person_c; if (person_t === mv.currentTime) return person_c; person_t = mv.currentTime;
  const x = person_c.getContext("2d", { willReadFrequently: true }); x.globalCompositeOperation = "copy"; x.drawImage(mv, 0, 0, 270, 480); const d = x.getImageData(0, 0, 270, 480), p = d.data; for (let i = 0; i < p.length; i += 4) p[i + 3] = p[i]; x.putImageData(d, 0, 0); return person_c;
}
window.ccVideo = () => (v.readyState >= 2 ? v : null); // looks and cut moves redraw the picture itself
async function pulse() {
  try {
    const p = await (await api("/pulse")).json();
    if (VIDEO && p.video !== VIDEO) { const t = v.currentTime; v.src = "/video?k=" + K + "&n=" + p.video; v.currentTime = t; } VIDEO = p.video;
    if (STAMP && p.stamp !== STAMP && !REPLAY) { if (dirty) conflict(); else { const fresh = await load(); if (fresh && fresh.length) { const by = (p.log.filter((l) => l.by !== "Studio").pop() || {}).by || "Agent"; local(by, `changed ${fresh.length} layer${fresh.length > 1 ? "s" : ""}: ${fresh.slice(0, 3).map(label).join(", ")}`, fresh[0].t[0]); point(fresh[fresh.length - 1], by); } } }
    log(p.log); status(p.busy ? "Rendering…" : dirty ? "Unsaved changes" : $("status").textContent.replace("Rendering…", "Render finished"));
  } catch { status("Studio server stopped. Start it again to save."); }
}
function conflict() { const n = $("note"); if (n.style.display === "flex") return; n.innerHTML = "An agent changed this edit while you were working. <button id=nT class=p>Load theirs</button><button id=nM>Keep mine</button>"; n.style.display = "flex"; $("nT").onclick = () => { snap(); n.style.display = "none"; load(); }; $("nM").onclick = async () => { STAMP = null; n.style.display = "none"; await save(); }; }
const LOCAL = []; let LAST = [];
function local(by, text, at, bad) { LOCAL.push({ ts: Date.now() / 1000, by, text, at, bad }); log(LAST); }
const hue = (s) => { let h = 7; for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) % 360; return s === "Studio" ? "var(--mute)" : `hsl(${h} 75% 70%)`; };
function log(rows) {
  LAST = rows; const all = [...rows, ...LOCAL].sort((a, b) => a.ts - b.ts).slice(-120), key = all.length + ":" + (all.length ? all[all.length - 1].ts : 0); if (key === seen) return; seen = key;
  $("log").innerHTML = all.map((r) => `<div><time>${clock(r.ts)}</time><span class="${r.bad ? "bad" : ""}"><b style="color:${hue(r.by)}">${esc(r.by)}</b> ${esc(r.text)}${r.at != null ? ` <a data-t="${+r.at}">${(+r.at).toFixed(1)}s</a>` : ""}</span></div>`).join("") || '<p class="empty">What you and your agents change shows up here.</p>';
  $("log").querySelectorAll("a").forEach((a) => (a.onclick = () => (v.currentTime = +a.dataset.t))); $("log").scrollTop = 1e6;
  const who = [...new Set(all.filter((r) => r.by !== "Studio" && Date.now() / 1000 - r.ts < 600).map((r) => r.by))].slice(-4); $("who").innerHTML = who.map((w) => `<i style="background:${hue(w)}" title="${esc(w)}">${esc(w[0].toUpperCase())}</i>`).join("");
}
function point(e, by) { const c = $("cur"), b = [...document.querySelectorAll(".bar")].find((x) => x._el === e); if (!b) return; c.style.display = "block"; c.lastElementChild.textContent = by; c.style.left = b.offsetLeft + Math.min(40, b.offsetWidth / 2) + "px"; c.style.top = b.parentNode.offsetTop + $("tracks").offsetTop + 12 + "px"; clearTimeout(point.t); point.t = setTimeout(() => (c.style.display = "none"), 2600); }

// ---------- frame loop ----------
function loop() {
  const t = v.currentTime || 0; if (M) { window.renderAt(REPLAY ? REPLAY.t : t); $("clock").textContent = t.toFixed(2) + " / " + DUR.toFixed(2); $("ph").style.left = t * PX + "px"; box(); wordsNow(); if (sel && sel.t) curve(); }
  requestAnimationFrame(loop);
}
const CENTRED = ["text", "stat", "burst", "ring", "glow", "giant", "tag", "halo", "logo", "icon", "pixels", "streak", "halftone"], WHOLE = ["wipe", "look", "cutzoom", "field", "endcard"];
function area(e) { if (e === M.captions) return [70, (e.y || 1360) - 90, 940, 130]; if (e.type === "arrow") return [Math.min(e.from[0], e.to[0]), Math.min(e.from[1], e.to[1]), Math.abs(e.to[0] - e.from[0]), Math.abs(e.to[1] - e.from[1])];
  if (e.type === "title") { const s = e.size || 88, L = e.lines || [{}]; return [60, (e.y ?? 230) - (L[0].size || s), 960, L.reduce((a, l) => a + (l.size || s) * 1.1, s * .2)]; } if (WHOLE.includes(e.type)) return null; if (e.type === "giant") return [40, (e.y ?? 450) - 300, 1000, 330]; if (e.type === "pills") return [170, e.y ?? 760, 740, e.items.length * ((e.size || 56) * 2 + (e.gap ?? 26))]; if (e.type === "halo") { const r = e.radius || 430; return [(e.x ?? 540) - r, (e.y ?? 760) - r, 2 * r, 2 * r]; } if (e.type === "bars") return [e.x ?? 120, (e.y ?? 1180) - (e.h ?? 700), e.w ?? 840, e.h ?? 700];
  if (e.type === "grid") { const c = e.cols ?? 5, s = e.size ?? 150, g = e.gap ?? 22, w = c * s + (c - 1) * g, r = Math.ceil((e.n ?? 20) / c); return [540 - w / 2, e.y ?? 1000, w, r * s + (r - 1) * g]; }
  const s = e.size || 120, w = e.w ?? (e.text ? Math.min(e.maxW ?? 940, e.text.length * s * .62) : e.type === "lower" ? 560 : CENTRED.includes(e.type) ? 600 : 900), h = e.h ?? (e.type === "lower" ? 120 : s * 1.3), x = e.x ?? (CENTRED.includes(e.type) ? 540 : 90), y = e.y ?? 900; return CENTRED.includes(e.type) ? [x - w / 2, y - h * .8, w, h] : [x, y, w, h]; }
function box() { const s = $("sel"), a = sel && (!sel.t || (v.currentTime >= sel.t[0] && v.currentTime <= sel.t[1])) && v.paused ? area(sel) : null; if (!a) { s.style.display = "none"; return; } s.style.cssText = `display:block;left:${a[0] / 10.8}%;top:${a[1] / 19.2}%;width:${a[2] / 10.8}%;height:${a[3] / 19.2}%`; }

// ---------- library, layers, plan ----------
function library() {
  $("lib").innerHTML = Object.entries(GROUPS).map(([g, n]) => `<p>${n}</p>` + Object.entries(TYPES).filter(([k, x]) => x[0] === g && k !== "clip").map(([k, x]) => `<button data-k="${k}" style="--c:${tint(k)}"><svg viewBox="0 0 24 24"><path d="${x[2]}"/></svg>${x[1]}</button>`).join("")).join("");
  $("lib").querySelectorAll("button").forEach((b) => (b.onclick = () => add(b.dataset.k)));
}
function add(ty) { if (ty === "image") return $("bFile").click(); snap(); const t = +Math.max(0, Math.min(v.currentTime, DUR - .5)).toFixed(2), el = { type: ty, t: [t, +Math.min(DUR, t + 2).toFixed(2)], ...DEF(t)[ty] }; M.elements.push(el); sel = el; v.currentTime = Math.min(DUR, el.t[0] + Math.min(.6, (el.t[1] - el.t[0]) / 2)); changed(); inspect(); }
$("bFile").onchange = async (e) => { const f = e.target.files[0]; e.target.value = ""; if (!f) return; const j = await (await api("/upload?name=" + encodeURIComponent(f.name), { method: "POST", body: f })).json(); if (j.error) return status(j.error);
  snap(); M._assets = M._assets || {}; M._assets[j.src] = URL.createObjectURL(f); const t = +v.currentTime.toFixed(2), el = { type: "image", src: j.src, t: [t, +Math.min(DUR, t + 3).toFixed(2)], ...DEF(t).image, fit: "contain" }; M.elements.push(el); await window.ccLoadImages(); sel = el; changed(); inspect(); };
function pick(e, seek = true) { sel = e; layers(); timeline(); inspect(); if (seek && e && e.t) v.currentTime = Math.min(e.t[1] - .05, e.t[0] + .6); reveal(); }
function layers() {
  const L = $("layers"); L.innerHTML = ""; $("count").textContent = M.elements.length;
  const row = (txt, c, obj, info) => { const d = document.createElement("div"); d.className = "layer" + (sel === obj ? " on" : ""); d.style.setProperty("--c", c); d.innerHTML = `<i></i><span>${esc(txt)}</span><small>${info}</small>`; d.onclick = () => pick(obj); L.appendChild(d); };
  if (M.captions) row("Captions", "var(--t-cap)", M.captions, M.captions.words.length + " words");
  [...M.elements].sort((a, b) => a.t[0] - b.t[0]).forEach((e) => row(label(e), tint(e.type), e, e.behind ? "behind" : e.t[0].toFixed(1) + "s"));
}
function code() { if (document.activeElement === $("code")) return; const m = strip(M); if (m.captions && m.captions.words) m.captions.words = `[${m.captions.words.length} words, edit them in Captions]`; $("code").value = JSON.stringify(m, null, 1).replace(/\[\s+([^[\]{}]{1,60}?)\s+\]/g, (a, b) => "[" + b.replace(/\s+/g, " ") + "]"); $("apply").hidden = true; $("code").classList.remove("err"); }
function reveal() { if (!sel || !sel.t) return; code(); const T = $("code"), i = M.elements.indexOf(sel), at = [...T.value.matchAll(/^  \{/gm)][i]; if (!at) return; T.scrollTop = (T.value.slice(0, at.index).split("\n").length - 2) * 17.8; }
$("code").oninput = () => { $("apply").hidden = false; };
$("apply").onclick = async () => { let m; try { m = JSON.parse($("code").value); if (!Array.isArray(m.elements) || m.elements.some((e) => !e || !e.type || !Array.isArray(e.t) || !e.t.every(Number.isFinite))) throw Error("every element needs a type and t: [start, end]"); } catch (e) { $("code").classList.add("err"); return status("Plan not applied: " + e.message); }
  if (m.captions && !Array.isArray(m.captions.words)) m.captions.words = strip(M).captions.words; snap(); $("code").blur(); await swap(m); changed(); inspect(); brand(); };

// ---------- inspector ----------
const uid = () => "f" + Math.random().toString(36).slice(2, 8);
function bind(id, obj, k, read, rebuild) { setTimeout(() => { const el = $(id); if (!el) return; let before = null; el.addEventListener("focus", () => (before = JSON.stringify(strip(M)))); const put = (ev) => { const x = read(ev.target); if (before === null) before = JSON.stringify(strip(M)); if (x === undefined) delete obj[k]; else obj[k] = x; if (ev.type === "change") { snap(before); before = null; } const twin = document.querySelector(`[data-twin="${id}"]`) || $(el.dataset.twin); if (twin) twin.value = el.value; changed(rebuild && ev.type === "change"); }; el.oninput = put; el.onchange = put; }); }
const f = (name, html) => `<div class="f"><label>${name}</label>${html}</div>`;
function sel_(name, obj, k, opts, def) { const id = uid(); bind(id, obj, k, (e) => e.value); return f(name, `<select id=${id}>${opts.map((o) => `<option ${o === (obj[k] ?? def) ? "selected" : ""}>${o}</option>`).join("")}</select>`); }
function txt(name, obj, k) { const id = uid(); bind(id, obj, k, (e) => e.value, true); return f(name, `<input id=${id} value="${esc(obj[k])}">`); }
function num(name, obj, k, lo, hi, step, def) { const id = uid(), id2 = uid(), val = obj[k] ?? def; const rd = (e) => (e.value === "" ? undefined : +e.value); bind(id, obj, k, rd); bind(id2, obj, k, rd); return `<div class="f s"><label>${name}</label><input type=range id=${id} min=${lo} max=${hi} step=${step} value="${val}"><input type=number id=${id2} data-twin=${id} step=${step} value="${+(+val).toFixed(3)}"></div>`; }
function col(name, obj, k, def) { const id = uid(); bind(id, obj, k, (e) => e.value); return f(name, `<input type=color id=${id} value="${esc(obj[k] || def)}">`); }
function yes(name, obj, k, def) { const id = uid(); bind(id, obj, k, (e) => e.checked); return f(name, `<input type=checkbox id=${id} ${(obj[k] ?? def) ? "checked" : ""} style="width:auto;justify-self:start">`); }
function curve() { const c = $("curve"); if (!c) return; const e = sel, w = (c.width = c.clientWidth * 2), h = (c.height = 224), x = c.getContext("2d"), css = getComputedStyle(document.documentElement), n = e.inEase || "softLand"; x.lineWidth = 2; x.strokeStyle = css.getPropertyValue("--line"); for (let i = 1; i < 4; i++) { x.beginPath(); x.moveTo((w * i) / 4, 0); x.lineTo((w * i) / 4, h); x.stroke(); }
  const X = (u) => 20 + u * (w - 40), Y = (u) => h - 34 - u * (h - 76); x.strokeStyle = css.getPropertyValue("--acc"); x.lineWidth = 5; x.lineJoin = "round"; x.beginPath(); for (let i = 0; i <= 60; i++) x.lineTo(X(i / 60), Y(window.ccEase(n, i / 60))); x.stroke();
  const u = Math.min(1, Math.max(0, (v.currentTime - e.t[0]) / (e.inDur ?? 10 * F))); x.fillStyle = css.getPropertyValue("--ink"); x.beginPath(); x.arc(X(u), Y(window.ccEase(n, u)), 9, 0, 7); x.fill(); }
function inspect() {
  const I = $("insp"); if (!sel) { I.innerHTML = '<h4>Motion</h4><p class="empty">Pick a layer, or click something on the stage.</p>'; return; }
  if (sel === M.captions) {
    const c = sel; c.hero = c.hero || [];
    I.innerHTML = "<h4>Captions</h4>" + sel_("Style", c, "preset", ["lockup", "pop"], "pop") + num("Height", c, "y", 260, 1520, 5, 1360) + num("Size", c, "size", 40, 140, 1, 92) + num("Words shown", c, "chunk", 1, 6, 1, 3) + sel_("Font", c, "font", FONTS, "Strong") + sel_("Key font", c, "heroFont", FONTS, "Strong") + num("Key size", c, "heroScale", 1, 2, .02, 1.28) + num("Outline", c, "stroke", 0, 20, 1, 10) + yes("Capitals", c, "upper", true) + (Array.isArray(c.behind) ? "" : yes("Behind me", c, "behind", false)) + col("Spoken word", c, "activeColor", "#ffffff") + col("Key box", c, "heroBox", "#ffffff") +
      f("Key words", `<input id=hw value="${esc(c.hero.join(", "))}">`) + "<h4>Words <span>text, start, end</span></h4><div id=words></div>";
    $("hw").onchange = (e) => { snap(); c.hero = e.target.value.split(",").map((s) => s.trim().toLowerCase()).filter(Boolean); delete c.heroAuto; changed(false); };
    const W = $("words"); c.words.forEach((w, i) => { const d = document.createElement("div"); d.dataset.i = i; d.innerHTML = `<input value="${esc(w.w)}" aria-label="Word"><input type=number step=0.01 value=${w.s} aria-label="Start"><input type=number step=0.01 value=${w.e} aria-label="End">`;
      const [a, b, e] = d.querySelectorAll("input"); a.onchange = () => { snap(); w.w = a.value; changed(); }; b.onchange = () => { snap(); w.s = +b.value; changed(); }; e.onchange = () => { snap(); w.e = +e.value; changed(); }; a.onfocus = () => (v.currentTime = w.s + .02); W.appendChild(d); });
    return;
  }
  const e = sel, P = PHASED.includes(e.type), still = ["burst", "ring", "glow", "wipe", "title", "grid", "lower", "box", "pills", "pixels", "streak", "halftone", "halo", "logo", "giant", ...WHOLE].includes(e.type); let h = `<h4>Motion <button id=del class=q>Delete</button></h4>`;
  h += f("On screen", `<div class=two><input id=t0 type=number step=0.01 value=${e.t[0]} aria-label="Start"><input id=t1 type=number step=0.01 value=${e.t[1]} aria-label="End"></div>`);
  if (!still) h += `<canvas id=curve></canvas><div class=pre>${Object.entries(PRESETS).map(([n, p]) => `<button data-p="${n}" class="${e.in === p.in && e.inEase === p.inEase ? "on" : ""}">${n}</button>`).join("")}</div>` + sel_("Curve", e, "inEase", EASES, "softLand") + sel_("Comes in", e, "in", INS, "rise") + num("In time", e, "inDur", .04, 1.2, .01, 10 * F) + sel_("Leaves", e, "out", OUTS, "accel-up") + num("Out time", e, "outDur", .04, 1, .01, 8 * F);
  if (e.type === "look") h += sel_("Look", e, "kind", ["mono", "halftone", "invert", "blur", "dim", "silhouette"], "mono") + sel_("Applies to", e, "on", ["all", "person", "room"], "all") + num("Pulses", e, "pulses", 0, 3, 1, 0) + num("Ease", e, "ramp", 0, 1, .05, 0) + (e.on === "room" ? "" : yes("Rim light", e, "rim", false));
  if (e.type === "cutzoom") h += sel_("Move", e, "kind", ["zoom", "whip"], "zoom") + num("Cut at", e, "at", 0, DUR, .001, e.at) + num("Flash", e, "flash", 0, 1, .05, .75);
  if (e.type === "field") h += sel_("Fill", e, "color", ["accent", "brand", "ink", "darkbrand", "chalk"], "accent") + sel_("Pattern", e, "pattern", ["grid", "mesh", "checker", "none"], "grid") + sel_("Builds", e, "in", ["blocks", "cut"], "blocks") + yes("Behind me", e, "behind", true);
  if (e.type === "giant") h += sel_("Letters", e, "order", ["lr", "scatter"], "lr") + sel_("Fill", e, "color", ["brand", "accent", "chalk", "ink"], "brand") + sel_("Leaves", e, "out", ["suck", "hold", "accel-up", "blur-out"], "accel-up") + yes("Selection box", e, "handles", false);
  if (e.type === "icon") h += sel_("Icon", e, "name", ["bolt", "scissors", "code", "rocket"], "bolt");
  if (!WHOLE.includes(e.type) && e.type !== "arrow") { h += "<h4>Position</h4>"; if (!["title", "grid"].includes(e.type)) h += num("X", e, "x", 0, 1080, 1, CENTRED.includes(e.type) ? 540 : 90); h += num("Y", e, "y", 0, 1920, 1, 900); if (P) h += num("Scale", e, "scale", .3, 2, .01, 1); if (!["title", "wipe"].includes(e.type)) h += num("Rotation", e, "rot", -45, 45, .5, 0); if (P) h += num("Opacity", e, "opacity", 0, 1, .01, 1); for (const [k, n, hi] of [["size", "Size", 420], ["w", "Width", 1080], ["h", "Height", 1500], ["radius", "Corners", 120]]) if (k in e) h += num(n, e, k, 0, hi, 1, e[k]); h += yes("Behind me", e, "behind", false); }
  h += "<h4>Content</h4>"; for (const [k, n] of [["text", "Text"], ["label", "Label"], ["title", "Title"], ["name", "Name"], ["sub", "Small text"], ["badge", "Badge"], ["small", "Small line"], ["word", "Name"], ["line", "Line"], ["handle", "Handle"], ["prefix", "Before"], ["suffix", "After"]]) if (k in e) h += txt(n, e, k);
  const list = e.lines ? "text" : e.items ? "label" : null, arr = e.lines || e.items; if (list) h += f(e.items ? "Rows" : "Lines", `<textarea id=lines rows=${Math.min(5, arr.length + 1)}>${esc(arr.map((l) => l[list]).join("\n"))}</textarea>`);
  if (["text", "stat"].includes(e.type)) h += sel_("Font", e, "font", FONTS, "Strong"); for (const [k, n] of [["from", "From"], ["to", "To"], ["n", "Count"], ["cols", "Per row"], ["count", e.type === "stat" ? "Count time" : "Pieces"], ["stagger", "Stagger"]]) if (typeof e[k] === "number") { const id = uid(); bind(id, e, k, (x) => (x.value === "" ? undefined : +x.value)); h += f(n, `<input type=number step=any id=${id} value="${e[k]}">`); }
  if (["prompt", "steps", "filecard", "clip", "image"].includes(e.type)) h += yes("Light border", e, "beam", false); if (["clip", "image"].includes(e.type)) h += sel_("Edge", e, "edge", ["none", "wave"], "none");
  if (e.values) { const id = uid(); bind(id, e, "values", (x) => x.value.split(",").map(Number).filter((n) => !isNaN(n))); h += f("Values", `<input id=${id} value="${e.values.join(", ")}">`); }
  if (["text", "stat", "underline", "circle", "arrow", "glow", "ring", "wipe", "box", "grid"].includes(e.type)) h += col("Colour", e, "color", e.type === "text" ? "#ffffff" : M.theme.accent || "#c9b6ff"); h += txt("Why", e, "why");
  I.innerHTML = h; const time = (i) => (x) => { if (x.target.value === "" || isNaN(+x.target.value)) return inspect(); snap(); e.t[i] = +x.target.value; if (e.t[1] < e.t[0] + .1) e.t[1] = +(e.t[0] + .1).toFixed(2); changed(); inspect(); }; $("t0").onchange = time(0); $("t1").onchange = time(1);
  if ($("lines")) $("lines").onchange = (x) => { snap(); const ls = x.target.value.split("\n").filter(Boolean), last = arr[arr.length - 1] || {}; const nw = ls.map((t, i) => (arr[i] ? { ...arr[i], [list]: t } : { ...last, ...(last.at != null ? { at: +(last.at + .6 * (i - arr.length + 1)).toFixed(2) } : {}), ...(last.done != null ? { done: +(last.done + .6 * (i - arr.length + 1)).toFixed(2) } : {}), [list]: t })); if (e.items) e.items = nw; else e.lines = nw; changed(); };
  I.querySelectorAll("[data-p]").forEach((b) => (b.onclick = () => { snap(); Object.assign(e, PRESETS[b.dataset.p]); for (const k of ["inDur", "outDur"]) e[k] = +e[k].toFixed(3); changed(); inspect(); v.currentTime = Math.max(0, e.t[0] - .1); v.play(); setTimeout(() => v.pause(), 1300); })); $("del").onclick = remove;
}
function remove() { if (!sel || sel === M.captions) return; snap(); M.elements = M.elements.filter((z) => z !== sel); sel = null; changed(); inspect(); }
function wordsNow() { const W = $("words"); if (!W || sel !== M.captions) return; const t = v.currentTime; for (const d of W.children) { const w = M.captions.words[+d.dataset.i]; if (w) d.classList.toggle("now", t >= w.s && t < w.e); } }
function brand() {
  const th = M.theme || (M.theme = {}), ids = [["accent", "Accent", "#d4f542"], ["ink", "Text", "#ffffff"], ["card", "Card", "#0e0e10"]].map((x) => [uid(), ...x]); ids.forEach(([id, k]) => bind(id, th, k, (e) => e.value));
  $("brand").innerHTML = "<h4>Project colours</h4><div class=sw>" + ids.map(([id, k, n, d]) => `<label>${n}<input type=color id=${id} value="${esc(th[k] || d)}"></label>`).join("") + "</div>";
}

// ---------- timeline ----------
function rows() { const out = []; for (const g of Object.keys(TRACKS)) { const lanes = []; M.elements.filter((e) => (TYPES[e.type] || ["mark"])[0] === g).sort((a, b) => a.t[0] - b.t[0]).forEach((e) => { let l = lanes.find((x) => x[x.length - 1].t[1] <= e.t[0] + .01); if (!l) lanes.push((l = [])); l.push(e); }); lanes.forEach((l, i) => out.push([i ? "" : TRACKS[g], l])); } return out; }
function timeline(fresh = []) {
  const wide = Math.max($("tl").clientWidth - 100, DUR * 46); PX = (wide - 12) / DUR; $("tlin").style.width = wide + "px"; const N = ["Time"], T = $("tracks"); T.innerHTML = "";
  $("ruler").innerHTML = Array.from({ length: Math.floor(DUR) + 1 }, (_, s) => `<div class=tick style="left:${s * PX}px">${s % 2 ? "" : `<span>${s}s</span>`}</div>`).join("");
  const track = (n) => { N.push(n); const d = document.createElement("div"); d.className = "track"; T.appendChild(d); return d; }, bar = (tr, a, b, c, cls, text) => { const d = document.createElement("div"); d.className = "bar " + cls; d.style.cssText = `left:${a * PX}px;width:${Math.max(4, (b - a) * PX - 2)}px;--c:${c}`; d.textContent = text; tr.appendChild(d); return d; };
  const sh = track("Shots"); SC.forEach((s) => (bar(sh, s[0], s[1], "var(--t-shot)", "shot", s[4]).onclick = () => (v.currentTime = s[0] + .02)));
  if (M.captions && !(REPLAY && REPLAY.n < 1)) { const c = track("Captions"); for (const k of window.ccChunks()) bar(c, k.s, k.e, "var(--t-cap)", sel === M.captions ? "on" : "", k.ch.map((w) => w.w).join(" ")).onclick = () => { v.currentTime = k.s + .05; pick(M.captions, false); }; }
  rows().forEach(([n, list]) => { const tr = track(n); list.forEach((e) => { const b = bar(tr, e.t[0], e.t[1], tint(e.type), (sel === e ? "on " : "") + (fresh.includes(e) ? "new" : ""), label(e)); b._el = e; b.insertAdjacentHTML("beforeend", '<span class="h l"></span><span class="h r"></span>'); b.onmousedown = (ev) => drag(ev, e, b); }); });
  const s = track("Sound"); AMP.sound.forEach((x) => { const d = document.createElement("div"); d.className = "dot"; d.title = x.kind; d.style.cssText = `left:${x.t * PX}px;height:${6 + 13 * Math.min(1, x.gain)}px`; s.appendChild(d); });
  const vo = track("Voice"), w = document.createElement("canvas"); vo.appendChild(w); w.width = wide * 2; w.height = 56; const g = w.getContext("2d"); g.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--t-sound"); AMP.voice.forEach((p, i) => { const h = Math.max(2, p * 46); g.fillRect((i / 30) * PX * 2, 28 - h / 2, Math.max(1.5, (PX * 2) / 30 - 1.2), h); });
  $("names").innerHTML = N.map((n) => `<div>${n}</div>`).join("");
}
function drag(ev, e, b) {
  ev.stopPropagation(); ev.preventDefault(); const mode = ev.target.classList.contains("l") ? "l" : ev.target.classList.contains("r") ? "r" : "m", x0 = ev.clientX, [a, z] = e.t, before = JSON.stringify(strip(M)), inner = JSON.parse(JSON.stringify(e)); let moved = false;
  const marks = [...SC.map((s) => s[0]), ...((M.captions || {}).words || []).map((w) => w.s)], near = (t) => { const m = marks.reduce((p, q) => (Math.abs(q - t) < Math.abs(p - t) ? q : p), 1e9); return Math.abs(m - t) * PX < 6 ? m : t; }; // snaps to cuts and spoken words
  const mv = (m) => { let d = (m.clientX - x0) / PX; if (!moved && Math.abs(m.clientX - x0) < 3) return; moved = true; if (mode === "m") { const s = Math.max(0, near(a + d)); d = s - a; e.t = [+s.toFixed(2), +(z + d).toFixed(2)]; const sh = (o, src, k) => { if (typeof src[k] === "number") o[k] = +(src[k] + d).toFixed(2); }; (e.lines || e.items || []).forEach((l, i) => { const s0 = (inner.lines || inner.items)[i]; sh(l, s0, "at"); sh(l, s0, "done"); }); if (inner.send) sh(e, inner, "send"); if (inner.bar) e.bar = inner.bar.map((q) => +(q + d).toFixed(2)); }
    if (mode === "l") e.t[0] = +Math.min(z - .1, Math.max(0, near(a + d))).toFixed(2); if (mode === "r") e.t[1] = +Math.max(a + .1, Math.min(DUR, near(z + d))).toFixed(2); b.style.left = e.t[0] * PX + "px"; b.style.width = (e.t[1] - e.t[0]) * PX - 2 + "px"; v.currentTime = mode === "r" ? e.t[1] - .05 : e.t[0] + .02; window.ccReset(); };
  const up = () => { removeEventListener("mousemove", mv); removeEventListener("mouseup", up); sel = e; if (moved) { snap(before); changed(); inspect(); } else pick(e); }; addEventListener("mousemove", mv); addEventListener("mouseup", up);
}
$("tlin").onmousedown = (ev) => { if (ev.target.closest(".bar")) return; const go = (m) => (v.currentTime = Math.max(0, Math.min(DUR, (m.clientX - $("tlin").getBoundingClientRect().left) / PX))); go(ev); const up = () => { removeEventListener("mousemove", go); removeEventListener("mouseup", up); }; addEventListener("mousemove", go); addEventListener("mouseup", up); };
// ---------- stage ----------
cv.onmousedown = (ev) => {
  const r = cv.getBoundingClientRect(), k = 1080 / r.width, X = (ev.clientX - r.left) * k, Y = (ev.clientY - r.top) * k, t = v.currentTime, inside = (e) => { const a = area(e); return a && X >= a[0] && X <= a[0] + a[2] && Y >= a[1] && Y <= a[1] + a[3]; };
  const hit = [...M.elements].reverse().find((e) => t >= e.t[0] && t <= e.t[1] && inside(e)) || (M.captions && inside(M.captions) ? M.captions : null); v.pause(); pick(hit, false); if (!hit) return; const before = JSON.stringify(strip(M)), o = JSON.parse(JSON.stringify(strip(hit))), a0 = area(hit); let moved = false;
  const go = (m) => { const dx = Math.round((m.clientX - ev.clientX) * k), dy = Math.round((m.clientY - ev.clientY) * k); if (!moved && Math.abs(dx) + Math.abs(dy) < 4) return; moved = true; if (hit.type === "arrow") { hit.from = [o.from[0] + dx, o.from[1] + dy]; hit.to = [o.to[0] + dx, o.to[1] + dy]; } else { hit.y = (o.y ?? (hit === M.captions ? 1360 : hit.type === "title" ? 230 : hit.type === "grid" ? 1000 : a0[1])) + dy; if (hit !== M.captions && !["title", "grid"].includes(hit.type)) hit.x = (o.x ?? (CENTRED.includes(hit.type) ? 540 : a0[0])) + dx; } window.ccReset(); };
  const up = () => { removeEventListener("mousemove", go); removeEventListener("mouseup", up); if (moved) { snap(before); changed(false); inspect(); } }; addEventListener("mousemove", go); addEventListener("mouseup", up);
};
$("play").onclick = () => (v.paused ? v.play() : v.pause()); v.onplay = () => ($("play").textContent = "❚❚"); v.onpause = () => ($("play").textContent = "▶"); $("tsafe").onclick = (e) => { $("frame").classList.toggle("safe"); e.target.classList.toggle("on"); }; $("tside").onclick = (e) => { document.body.classList.toggle("noside"); e.target.classList.toggle("on"); timeline(); };
// Replay the edit being assembled: empty stage first, then every real layer in reel order.
$("replay").onclick = async () => {
  if (REPLAY) { REPLAY.stop = true; return; } if (dirty && !(await save())) return; const full = M, order = [...full.elements].sort((a, b) => a.t[0] - b.t[0]), wait = (ms) => new Promise((r) => setTimeout(r, ms)); v.pause(); sel = null; REPLAY = { n: 0, t: 0 }; $("replay").textContent = "Stop"; $("frame").classList.add("blank");
  M = { ...full, elements: [], captions: null, _scenes: [] }; window.MO = M; window.ccReset(); inspect(); layers(); timeline(); await wait(900); $("frame").classList.remove("blank"); await wait(500); M = { ...full, elements: [] }; window.MO = M; REPLAY.n = 1; window.ccReset(); layers(); timeline(); code(); await wait(500);
  for (const e of order) { if (REPLAY.stop) break; M.elements.push(e); REPLAY.t = Math.min(e.t[1] - .1, e.t[0] + .8); v.currentTime = REPLAY.t; window.ccReset(); layers(); timeline([e]); code(); reveal(); point(e, (TYPES[e.type] || ["", e.type])[1]); await wait(620); }
  M = full; window.MO = M; const stop = REPLAY.stop; REPLAY = null; $("replay").textContent = "Replay build"; window.ccReset(); layers(); timeline(); code(); v.currentTime = 0; if (!stop) v.play().catch(() => {});
};
// ---------- save, check, render ----------
async function travel(from, to) { if (!from.length || REPLAY) return; to.push(JSON.stringify(strip(M))); await swap(JSON.parse(from.pop())); dirty = true; status("Unsaved changes"); layers(); timeline(); inspect(); brand(); code(); }
$("undo").onclick = () => travel(hist, fut); $("redo").onclick = () => travel(fut, hist);
async function save() { if (REPLAY) return false; const r = await api("/motion", { method: "POST", body: JSON.stringify(strip(M)), headers: STAMP ? { "X-CC-Stamp": STAMP } : {} }), j = await r.json(); if (j.conflict) { conflict(); return false; } if (j.error) { status(j.error); return false; } STAMP = j.stamp; dirty = false; status("Saved"); local("You", "saved the edit"); api("/sounds").then((x) => x.json()).then((x) => { AMP.sound = x; timeline(); }); return true; }
$("save").onclick = save;
$("check").onclick = async () => { if (dirty && !(await save())) return; status("Checking…"); const j = await (await api("/check")).json(), n = j.issues.length, b = $("check"); b.textContent = n ? `${n} to fix` : "Passed"; b.className = n ? "bad" : "good"; status(n ? "See Activity for what to fix" : "Craft check passed"); if (!n) local("Check", "passed"); j.issues.forEach((x) => local("Check", x, undefined, true)); j.warnings.forEach((x) => local("Check", x)); };
async function job(path, body) { if (dirty && !(await save())) return; const j = await (await api(path, { method: "POST", body: JSON.stringify(body || {}) })).json(); if (j.error) return status(j.error); status("Rendering…"); const go = setInterval(async () => { const s = await (await api("/status")).json(); if (s.busy) return; clearInterval(go); status(s.log.startsWith("render failed") ? s.log : "Render finished"); if (s.last && !s.log.startsWith("render failed")) { const n = $("note"); n.innerHTML = `Your ${path === "/export" ? "final video" : "preview"} is ready. <button class=p id=nO>Open it</button><button id=nX>Close</button>`; n.style.display = "flex"; $("nO").onclick = () => { open("/last?k=" + K, "_blank"); n.style.display = "none"; }; $("nX").onclick = () => (n.style.display = "none"); } }, 1500); }
const gate = () => ($("export").disabled = !$("approve").checked); $("approve").onchange = gate; $("render").onclick = () => job("/render"); $("export").onclick = () => job("/export", { approved: $("approve").checked });
addEventListener("keydown", (e) => { const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName), mod = e.ctrlKey || e.metaKey; if (mod && e.key === "s") { e.preventDefault(); save(); } if (typing) return; if (e.code === "Space" && document.activeElement.tagName !== "BUTTON") { e.preventDefault(); $("play").click(); }
  if (mod && e.key.toLowerCase() === "z") { e.preventDefault(); $(e.shiftKey ? "redo" : "undo").click(); } if (["Delete", "Backspace"].includes(e.key)) remove(); if (e.key === "ArrowLeft" || e.key === "ArrowRight") v.currentTime = Math.max(0, Math.min(DUR, v.currentTime + (e.key === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 1 : F))); });
addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } }); addEventListener("resize", () => M && timeline());
library(); v.src = "/video?k=" + K; load(true).then(() => { loop(); pulse(); setInterval(pulse, 1200); api("/peaks").then((r) => r.json()).then((p) => { AMP.voice = p; timeline(); }); });
})();

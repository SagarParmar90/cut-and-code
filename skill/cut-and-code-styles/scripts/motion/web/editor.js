// Cut & Code reel editor (Figma-style): layers left, inspector right, timeline bottom, live WYSIWYG canvas.
(() => {
const K = new URLSearchParams(location.search).get("k"), $ = (id) => document.getElementById(id);
const api = (p, opt = {}) => fetch(p + (p.includes("?") ? "&" : "?") + "k=" + K, { ...opt, headers: { "X-CC-Token": K, ...(opt.headers || {}) } });
let M, SC = [], DUR = 10, sel = null, hist = [], PX = 60, dirty = false;
const v = $("v"), cv = $("c");
const TYPES = { text: "T", title: "H", stat: "#", bars: "▮", grid: "▦", underline: "_", circle: "◯", arrow: "↗", burst: "✸", ring: "◎", glow: "☼", wipe: "≋", lower: "▭", image: "▣", box: "■" };
const COLORS = { text: "#7b61ff", title: "#7b61ff", stat: "#0fa958", bars: "#0fa958", grid: "#0fa958", underline: "#f24e1e", circle: "#f24e1e", arrow: "#f24e1e", burst: "#ffc700", ring: "#ffc700", glow: "#ffc700", wipe: "#0d99ff", lower: "#7b61ff", image: "#9747ff", box: "#5c5c5c" };
const INS = ["rise", "mask-up", "pop-oversize", "slide-l", "slide-r", "blur-in", "drop", "draw", "cut"], OUTS = ["accel-up", "accel-down", "shrink", "mask-down", "slide-out-l", "slide-out-r", "blur-out", "undraw", "cut"];
const FONTS = ["Strong", "Poster", "Book", "Italic", "Syne", "Grotesk"];
const DEF = {
  text: () => ({ text: "New text", size: 110, x: 540, y: 900, color: "#ffffff", in: "pop-oversize", out: "accel-up" }),
  title: () => ({ lines: [{ text: "Hook line" }, { text: "big word", font: "Italic", size: 140, accent: true }], size: 78, y: 270 }),
  stat: () => ({ from: 0, to: 100, suffix: "%", label: "label", x: 540, y: 900, size: 220, in: "pop-oversize", out: "shrink" }),
  bars: () => ({ values: [1, 1.5, 2.3, 3.5, 5.5, 9], x: 120, y: 1400, w: 840, h: 700, in: "rise", out: "accel-down" }),
  grid: () => ({ n: 12, cols: 4, size: 140, gap: 20, y: 800 }),
  underline: () => ({ x: 240, y: 1000, w: 600, out: "undraw" }), circle: () => ({ x: 290, y: 820, w: 500, h: 220, out: "undraw" }),
  arrow: () => ({ from: [200, 1200], to: [800, 900], out: "undraw" }), burst: () => ({ x: 540, y: 900, count: 40 }),
  ring: () => ({ x: 540, y: 900 }), glow: () => ({ x: 540, y: 900 }), wipe: () => ({ dir: "up" }), lower: () => ({ title: "NAME", sub: "role", y: 1500 }),
  image: () => ({ x: 340, y: 300, w: 400, h: 400, radius: 28, in: "pop-oversize", out: "shrink" }),
  box: () => ({ x: 0, y: 0, w: 1080, h: 1000, color: "#172234" }),
};
function snap() { hist.push(JSON.stringify(strip(M))); if (hist.length > 80) hist.shift(); }
function strip(m) { const o = JSON.parse(JSON.stringify(m)); delete o._assets; delete o._scenes; (o.elements || []).forEach((e) => delete e._fit); return o; }
function changed(rebuild = true) { dirty = true; window.ccReset(); status("unsaved changes"); if (rebuild) { layers(); timeline(); } }
function status(s) { $("status").textContent = s; }
async function load() {
  const d = await (await api("/motion")).json(); M = d.motion; SC = d.scenes; DUR = d.duration; $("pname").textContent = d.project;
  M._scenes = SC.map((s) => s.slice(0, 4)); window.MO = M; window.ccReset(); await window.ccLoadImages();
  v.src = "/video?k=" + K; v.muted = false; brand(); layers(); timeline(); inspect(); loop();
  $("add").innerHTML = '<option value="">+ Add element</option>' + Object.keys(TYPES).map((t) => `<option>${t}</option>`).join("");
}
function loop() { window.renderAt(v.currentTime || 0); $("clock").textContent = (v.currentTime || 0).toFixed(2) + " / " + DUR.toFixed(2); $("ph").style.left = (v.currentTime * PX) + "px"; wordsNow(); requestAnimationFrame(loop); }
// ---------- brand panel ----------
function brand() {
  const th = M.theme || (M.theme = {}), cap = M.captions || {};
  $("brand").innerHTML = `<div class="f"><label>Accent</label><input type=color id=bA value="${th.accent || "#c9b6ff"}"></div>
  <div class="f"><label>Text</label><input type=color id=bI value="${th.ink || "#ffffff"}"></div>
  <div class="f"><label>Caption font</label><select id=bF>${FONTS.map((f) => `<option ${cap.font === f ? "selected" : ""}>${f}</option>`).join("")}</select></div>
  <div class="f"><label>Hero font</label><select id=bH>${FONTS.map((f) => `<option ${cap.heroFont === f ? "selected" : ""}>${f}</option>`).join("")}</select></div>
  <div class="row"><button id=bLogo>Upload logo / asset</button><input type=file id=bFile accept="image/png,image/jpeg,image/webp,image/svg+xml" hidden></div>`;
  $("bA").oninput = (e) => { snap(); th.accent = e.target.value; changed(false); };
  $("bI").oninput = (e) => { snap(); th.ink = e.target.value; changed(false); };
  $("bF").onchange = (e) => { snap(); cap.font = e.target.value; changed(false); };
  $("bH").onchange = (e) => { snap(); cap.heroFont = e.target.value; changed(false); };
  $("bLogo").onclick = () => $("bFile").click();
  $("bFile").onchange = async (e) => { const f = e.target.files[0]; if (!f) return; const r = await api("/upload?name=" + encodeURIComponent(f.name), { method: "POST", body: f }); const j = await r.json(); if (j.error) return status(j.error);
    snap(); M._assets = M._assets || {}; M._assets[j.src] = URL.createObjectURL(f); const el = { type: "image", src: j.src, t: [0, DUR], ...DEF.image(), x: 780, y: 120, w: 220, h: 220, radius: 0, push: 0 }; M.elements.push(el); await window.ccLoadImages(); sel = el; changed(); inspect(); };
}
// ---------- layers ----------
function label(e) { return e.text || e.label || e.title || (e.lines ? e.lines.map((l) => l.text).join(" / ") : "") || e.src || e.type; }
function layers() {
  const L = $("layers"); L.innerHTML = "";
  const add = (txt, icon, obj) => { const d = document.createElement("div"); d.className = "layer" + (sel === obj ? " on" : ""); d.innerHTML = `<i>${icon}</i>${txt}`; d.onclick = () => { sel = obj; layers(); timeline(); inspect(); if (obj.t) v.currentTime = obj.t[0] + 0.05; }; L.appendChild(d); };
  if (M.captions) add("Captions (" + M.captions.words.length + " words)", "¶", M.captions);
  [...M.elements].reverse().forEach((e) => add(label(e), TYPES[e.type] || "•", e));
}
// ---------- inspector ----------
function field(obj, k, type, opts) {
  const id = "f_" + k + Math.random().toString(36).slice(2, 6); let inp;
  const val = obj[k];
  if (type === "select") inp = `<select id=${id}>${opts.map((o) => `<option ${o === val ? "selected" : ""}>${o}</option>`).join("")}</select>`;
  else if (type === "color") inp = `<input type=color id=${id} value="${val || "#ffffff"}">`;
  else if (type === "bool") inp = `<input type=checkbox id=${id} ${(k === "upper" ? val !== false : !!val) ? "checked" : ""} style="width:auto">`;
  else if (type === "area") inp = `<textarea id=${id} rows=3>${val ?? ""}</textarea>`;
  else inp = `<input id=${id} type=${type === "num" ? "number" : "text"} step="any" value="${val ?? ""}">`;
  setTimeout(() => { const el = $(id); if (!el) return; el.oninput = el.onchange = (ev) => { snap(); let x = ev.target.value;
    if (type === "num") x = x === "" ? undefined : +x; if (type === "bool") x = ev.target.checked; if (type === "list") x = x.split(",").map((s) => s.trim()).filter(Boolean);
    if (type === "nums") x = x.split(",").map(Number).filter((n) => !isNaN(n));
    if (x === undefined) delete obj[k]; else obj[k] = x; changed(type !== "color" && type !== "num"); }; });
  return `<div class="f"><label>${k}</label>${inp}</div>`;
}
function inspect() {
  const I = $("insp");
  if (!sel) { I.innerHTML = '<p style="color:var(--mute)">Select a layer, or click the frame.</p>'; return; }
  if (sel === M.captions) {
    const c = sel; c.hero = c.hero || [];
    I.innerHTML = `<h4 style="padding:0 0 6px">Captions</h4>` + field(c, "y", "num") + field(c, "size", "num") + field(c, "chunk", "num") + field(c, "font", "select", FONTS) + field(c, "heroFont", "select", FONTS) + field(c, "heroScale", "num") + field(c, "stroke", "num") + field(c, "upper", "bool") + field(c, "activeColor", "color") + field(c, "heroBox", "color") +
      `<div class="f"><label>hero words</label><input id=hw value="${c.hero.join(", ")}"></div><h4 style="padding:8px 0 4px">Words <span>text · start · end</span></h4><div id=words></div>`;
    $("hw").onchange = (e) => { snap(); c.hero = e.target.value.split(",").map((s) => s.trim().toLowerCase()).filter(Boolean); changed(false); };
    const W = $("words"); c.words.forEach((w, i) => { const d = document.createElement("div"); d.dataset.i = i; d.innerHTML = `<input value="${w.w.replace(/"/g, "&quot;")}"><input type=number step=0.01 value=${w.s}><input type=number step=0.01 value=${w.e}>`;
      const [a, b, e] = d.querySelectorAll("input"); a.onchange = () => { snap(); w.w = a.value; changed(false); }; b.onchange = () => { snap(); w.s = +b.value; changed(); }; e.onchange = () => { snap(); w.e = +e.value; changed(); };
      a.onfocus = () => (v.currentTime = w.s); W.appendChild(d); });
    return;
  }
  const e = sel, num = ["x", "y", "w", "h", "size", "from", "to", "count", "speed", "radius", "n", "cols", "gap", "stagger", "decimals", "width", "push", "inDur", "outDur"];
  let h = `<h4 style="padding:0 0 6px">${e.type}<button id=del class=warn>Delete</button></h4>`;
  h += `<div class="f"><label>start / end</label><div style="display:flex;gap:4px"><input id=t0 type=number step=0.01 value=${e.t[0]}><input id=t1 type=number step=0.01 value=${e.t[1]}></div></div>`;
  for (const k of ["text", "label", "title", "sub", "prefix", "suffix"]) if (k in e || (e.type === "text" && k === "text")) h += field(e, k, "text");
  if (e.lines) h += `<div class="f"><label>lines</label><textarea id=lines rows=3>${e.lines.map((l) => l.text).join("\n")}</textarea></div>`;
  if ("font" in e || ["text", "stat"].includes(e.type)) h += field(e, "font", "select", FONTS);
  for (const k of num) if (k in e) h += field(e, k, "num");
  for (const k of ["color", "hot"]) if (k in e || ["text", "underline", "circle", "arrow", "wipe", "glow", "ring", "stat"].includes(e.type) && k === "color") h += field(e, k, "color");
  if (e.values) h += field(e, "values", "nums");
  if (e.type === "wipe") h += field(e, "dir", "select", ["up", "down"]);
  if (!["burst", "ring", "glow", "wipe"].includes(e.type)) h += field(e, "in", "select", INS) + field(e, "out", "select", OUTS);
  h += field(e, "behind", "bool");
  I.innerHTML = h;
  $("t0").onchange = (x) => { snap(); e.t[0] = +x.target.value; changed(); }; $("t1").onchange = (x) => { snap(); e.t[1] = +x.target.value; changed(); };
  if ($("lines")) $("lines").onchange = (x) => { snap(); const ls = x.target.value.split("\n").filter(Boolean); e.lines = ls.map((t, i) => ({ ...(e.lines[i] || {}), text: t })); changed(); };
  $("del").onclick = () => { snap(); M.elements = M.elements.filter((z) => z !== e); sel = null; changed(); inspect(); };
}
function wordsNow() { const W = $("words"); if (!W || !M.captions) return; const t = v.currentTime; for (const d of W.children) { const w = M.captions.words[+d.dataset.i]; d.classList.toggle("now", t >= w.s && t < w.e); } }
// ---------- timeline ----------
function timeline() {
  const width = Math.max($("tl").clientWidth - 4, DUR * 60); PX = width / DUR; $("tlin").style.width = width + "px";
  const R = $("ruler"); R.innerHTML = ""; for (let s = 0; s <= DUR; s += 1) { const t = document.createElement("div"); t.className = "tick"; t.style.left = s * PX + "px"; t.textContent = s + "s"; R.appendChild(t); }
  const T = $("tracks"); T.innerHTML = "";
  const track = (name) => { const d = document.createElement("div"); d.className = "track"; d.innerHTML = `<div class=tname><span>${name}</span></div>`; T.appendChild(d); return d; };
  const shots = track("Shots"); SC.forEach((s) => { const b = document.createElement("div"); b.className = "bar"; b.style.cssText = `left:${s[0] * PX}px;width:${(s[1] - s[0]) * PX - 1}px;background:${s[3] > .5 ? s[2] : "#444"};cursor:pointer`; b.textContent = s[4]; b.onclick = () => (v.currentTime = s[0]); shots.appendChild(b); });
  if (M.captions) { const cap = track("Captions"); for (const ck of window.ccChunks()) { const b = document.createElement("div"); b.className = "bar" + (sel === M.captions ? " on" : ""); b.style.cssText = `left:${ck.s * PX}px;width:${Math.max(4, (ck.e - ck.s) * PX)}px;background:#5a4fcf`; b.textContent = ck.ch.map((w) => w.w).join(" "); b.onclick = () => { sel = M.captions; v.currentTime = ck.s; layers(); inspect(); timeline(); }; cap.appendChild(b); } }
  M.elements.forEach((e) => { const tr = track(""); const b = document.createElement("div"); b.className = "bar" + (sel === e ? " on" : ""); b.style.cssText = `left:${e.t[0] * PX}px;width:${(e.t[1] - e.t[0]) * PX}px;background:${COLORS[e.type] || "#666"}`; b.innerHTML = `<span class="h l"></span>${TYPES[e.type] || ""} ${label(e)}<span class="h r"></span>`; tr.appendChild(b);
    b.onmousedown = (ev) => { sel = e; inspect(); layers(); const mode = ev.target.classList.contains("l") ? "l" : ev.target.classList.contains("r") ? "r" : "m"; const x0 = ev.clientX, a = e.t[0], z = e.t[1]; snap();
      const mv = (m) => { const d = (m.clientX - x0) / PX; if (mode === "m") { e.t[0] = +(Math.max(0, a + d)).toFixed(2); e.t[1] = +(e.t[0] + z - a).toFixed(2); } if (mode === "l") e.t[0] = +Math.min(z - .1, Math.max(0, a + d)).toFixed(2); if (mode === "r") e.t[1] = +Math.max(a + .1, z + d).toFixed(2);
        b.style.left = e.t[0] * PX + "px"; b.style.width = (e.t[1] - e.t[0]) * PX + "px"; v.currentTime = mode === "r" ? e.t[1] - .05 : e.t[0] + .02; dirty = true; };
      const up = () => { removeEventListener("mousemove", mv); removeEventListener("mouseup", up); changed(); inspect(); }; addEventListener("mousemove", mv); addEventListener("mouseup", up); ev.stopPropagation(); }; });
}
$("tl").onmousedown = (ev) => { if (ev.target.closest(".bar")) return; const r = $("tlin").getBoundingClientRect(); v.currentTime = Math.max(0, Math.min(DUR, (ev.clientX - r.left) / PX)); };
// ---------- drag on canvas ----------
cv.onmousedown = (ev) => {
  const r = cv.getBoundingClientRect(), sx = 1080 / r.width, X = (ev.clientX - r.left) * sx, Y = (ev.clientY - r.top) * sx, t = v.currentTime;
  const live = M.elements.filter((e) => t >= e.t[0] && t <= e.t[1] && e.type !== "wipe");
  let hit = live.reverse().find((e) => { const cx = e.x ?? 540, cy = e.y ?? 900, w = e.w ?? 700, h = e.h ?? (e.size || 120) * 1.4; const center = ["text", "stat", "burst", "ring", "glow"].includes(e.type); const x0 = center ? cx - w / 2 : cx, y0 = center ? cy - h * .7 : (e.type === "title" ? cy - 100 : cy); return X >= x0 && X <= x0 + w && Y >= y0 && Y <= y0 + h; });
  if (!hit && M.captions && Math.abs(Y - (M.captions.y || 1370)) < 140) hit = M.captions;
  sel = hit || null; layers(); inspect(); timeline(); if (!hit || hit.type === "arrow") return;
  const before = JSON.stringify(strip(M)); let moved = false; const ox = hit.x, oy = hit.y; const mv = (m) => { if (!moved) { hist.push(before); moved = true; } const dx = (m.clientX - ev.clientX) * sx, dy = (m.clientY - ev.clientY) * sx; if (hit !== M.captions && ox !== undefined) hit.x = Math.round(ox + dx); hit.y = Math.round((oy ?? 900) + dy); dirty = true; window.ccReset(); };
  const up = () => { removeEventListener("mousemove", mv); removeEventListener("mouseup", up); if (moved) { changed(false); inspect(); } }; addEventListener("mousemove", mv); addEventListener("mouseup", up);
};
// ---------- toolbar ----------
$("play").onclick = () => (v.paused ? v.play() : v.pause()); v.onplay = () => ($("play").textContent = "❚❚"); v.onpause = () => ($("play").textContent = "▶");
$("undo").onclick = () => { if (!hist.length) return; const keep = M._assets; M = JSON.parse(hist.pop()); M._assets = keep; M._scenes = SC.map((s) => s.slice(0, 4)); window.MO = M; sel = null; changed(); inspect(); };
$("add").onchange = (ev) => { const ty = ev.target.value; ev.target.value = ""; if (!ty) return; if (ty === "image") return $("bFile").click(); snap(); const t = v.currentTime; const el = { type: ty, t: [+t.toFixed(2), +Math.min(DUR, t + 2).toFixed(2)], ...DEF[ty]() }; M.elements.push(el); sel = el; changed(); inspect(); };
async function save() { const r = await api("/motion", { method: "POST", body: JSON.stringify(strip(M)) }); const j = await r.json(); dirty = false; status("saved · revision " + j.revision); return j; }
$("save").onclick = save;
async function job(path, body) { if (dirty) await save(); const r = await api(path, { method: "POST", body: JSON.stringify(body || {}) }); const j = await r.json(); if (j.error) return status(j.error);
  status("rendering… keep this tab open"); const poll = setInterval(async () => { const s = await (await api("/status")).json(); status(s.log); if (!s.busy) { clearInterval(poll); if (s.last) window.open("/last?k=" + K, "_blank"); } }, 1500); }
$("render").onclick = () => job("/render"); $("export").onclick = () => job("/export", { approved: $("approve").checked });
addEventListener("keydown", (e) => { if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return; if (e.code === "Space") { e.preventDefault(); $("play").click(); }
  if ((e.ctrlKey || e.metaKey) && e.key === "s") { e.preventDefault(); save(); } if ((e.ctrlKey || e.metaKey) && e.key === "z") { e.preventDefault(); $("undo").click(); }
  if ((e.key === "Delete" || e.key === "Backspace") && sel && sel !== M.captions) { snap(); M.elements = M.elements.filter((z) => z !== sel); sel = null; changed(); inspect(); } });
addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
addEventListener("resize", timeline);
load();
})();

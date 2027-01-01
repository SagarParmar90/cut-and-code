'use strict';
const $ = (s, r = document) => r.querySelector(s);
const STEPS = ['Script', 'Segments', 'Storyboard', 'Approved', 'Motion', 'Edit', 'Export'];
const AGENTS = [
  { id: 'transcriber', name: 'Transcriber', role: 'Script / voiceover to timed text', color: '#4f8cff' },
  { id: 'segmenter', name: 'Segmenter', role: 'Splits the text into beats', color: '#ff7a59' },
  { id: 'storyboarder', name: 'Storyboarder', role: 'Sketches one card per beat', color: '#b36bff' },
  { id: 'brand', name: 'Brand Guard', role: 'Checks fonts, colours, contrast', color: '#2fc58a' },
  { id: 'motion', name: 'Motion Builder (Opus 5.6)', role: 'Builds motion from approved cards', color: '#f5b83d' },
  { id: 'editor', name: 'Editor', role: 'Audio, grade, captions, export', color: '#ff5fa2' }
];
const LAYOUTS = ['title', 'head+graphic', 'ui', 'stat', 'list', 'quote', 'end'];
const DEFAULT = {
  name: 'Untitled reel', script: '', words: [], fileName: '', format: '9:16', wpm: 150,
  brand: { fontH: 'Syne', fontB: 'Inter Tight', c1: '#d4f542', c2: '#111111', c3: '#ffffff' },
  segments: [], approved: false, stage: 0, cam: { x: 40, y: 40, z: 1 },
  audio: { music: 60, sfx: 80, voice: 100, duck: true, normalize: true },
  grade: { preset: 'None', exposure: 0, contrast: 0, saturation: 0, temp: 0 },
  text: { weight: 800, size: 64, caseStyle: 'As written', anim: 'Pop', stroke: false },
  captions: { on: true, style: 'Word by word', highlight: true, pos: 'Lower third', lang: 'English' },
  chat: [{ r: 'a', t: 'Hi! Paste a script, press Run agents, and I\'ll draft the storyboard. Nothing is animated until you approve it.' }]
};
let S = load();
function load() { try { return Object.assign(structuredClone(DEFAULT), JSON.parse(localStorage.getItem('cc-app') || '{}')); } catch { return structuredClone(DEFAULT); } }
function save() { localStorage.setItem('cc-app', JSON.stringify(S)); }
const agentState = {}; AGENTS.forEach(a => agentState[a.id] = 'idle');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const status = t => $('#status').textContent = t;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

/* ---------- segmenting ---------- */
function splitText(text) {
  const sents = text.replace(/\s+/g, ' ').trim().split(/(?<=[.!?।])\s+/).filter(Boolean);
  const out = [];
  for (const s of sents) {
    const words = s.split(' ');
    if (words.length > 16) {
      const parts = s.split(/(?<=[,;:])\s+/);
      let cur = '';
      for (const p of parts) { if ((cur + ' ' + p).trim().split(' ').length > 14 && cur) { out.push(cur.trim()); cur = p; } else cur += ' ' + p; }
      if (cur.trim()) out.push(cur.trim());
    } else out.push(s);
  }
  return out;
}
function pickLayout(t, i, n) {
  if (i === 0) return 'title';
  if (i === n - 1 && n > 2) return 'end';
  if (/\d/.test(t) || /percent|million|billion|%/i.test(t)) return 'stat';
  if (/["“”]/.test(t)) return 'quote';
  if (/\b(three|steps?|tips?|list|first|second|third|reasons?)\b/i.test(t)) return 'list';
  if (/\b(app|tool|screen|dashboard|website|software|prompt|click|open)\b/i.test(t)) return 'ui';
  return 'head+graphic';
}
function keyText(t) {
  const w = t.replace(/[^\p{L}\p{N}\s'%$-]/gu, '').split(/\s+/).filter(x => x.length > 3);
  return w.sort((a, b) => b.length - a.length).slice(0, 3).join(' ').toUpperCase() || t.slice(0, 20).toUpperCase();
}
const MOTION = { 'title': 'Words pop in on a spring, background drifts', 'head+graphic': 'Speaker stays on screen, graphic slides in beside them', 'ui': 'UI card rises in, cursor clicks, element highlights', 'stat': 'Number counts up, bar or ring fills', 'list': 'Items stagger in every 0.4 s', 'quote': 'Quote marks scale in, line reveals word by word', 'end': 'Logo and call to action hold, soft zoom out' };
function buildSegments() {
  const lines = splitText(S.script), wps = S.wpm / 60; let t = 0, wi = 0;
  const timed = S.words && S.words.length && S.words.length >= lines.join(' ').split(/\s+/).length * .8;
  return lines.map((text, i) => {
    const n = text.split(/\s+/).length; let dur = Math.max(1.5, +(n / wps).toFixed(1));
    if (timed) { const a = S.words[Math.min(wi, S.words.length - 1)], b = S.words[Math.min(wi + n - 1, S.words.length - 1)]; wi += n; t = a.s; dur = Math.max(1, +(b.e - a.s).toFixed(1)); }
    const layout = pickLayout(text, i, lines.length);
    const seg = { id: 'seg' + (i + 1), n: i + 1, start: +t.toFixed(1), dur, line: text, layout, onscreen: keyText(text), motion: MOTION[layout], talkingHead: layout === 'head+graphic' };
    t += dur; return seg;
  });
}

/* ---------- sketches ---------- */
const P = 'stroke="#222" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"';
const head = (x, y, s = 1) => `<g transform="translate(${x} ${y}) scale(${s})"><circle cx="0" cy="-18" r="14" ${P}/><path d="M-26 20 Q-26 -2 0 -2 Q26 -2 26 20" ${P}/></g>`;
const lines = (x, y, w, n) => Array.from({ length: n }, (_, i) => `<path d="M${x} ${y + i * 10}h${w - (i % 2) * 18}" ${P} stroke-width="1.5"/>`).join('');
function sketch(l, text) {
  const t = esc(text.length > 11 ? text.slice(0, 10) + "..." : text);
  const arrow = (a, b, c, d) => `<path d="M${a} ${b}L${c} ${d}" ${P}/><path d="M${c} ${d}l-6 -2m6 2l-2 6" ${P}/>`;
  const body = {
    'title': `<text x="120" y="70" text-anchor="middle" font-family="cursive" font-size="17" fill="#222">${t}</text>${lines(70, 90, 100, 2)}<rect x="60" y="45" width="120" height="60" rx="4" ${P} stroke-dasharray="4 4"/>`,
    'head+graphic': `${head(70, 90, 1.6)}<rect x="130" y="40" width="90" height="70" rx="6" ${P}/>${lines(140, 55, 70, 3)}${arrow(95, 125, 128, 100)}`,
    'ui': `<rect x="40" y="25" width="160" height="100" rx="6" ${P}/><path d="M40 42h160" ${P}/>${lines(52, 55, 90, 3)}<rect x="60" y="95" width="60" height="18" rx="9" ${P}/><path d="M150 85l0 22l7-6l5 11" ${P}/>`,
    'stat': `<text x="120" y="82" text-anchor="middle" font-family="cursive" font-size="44" fill="#222">00</text>${arrow(120, 110, 120, 96)}<path d="M50 120h140" ${P}/><path d="M50 120h90" ${P} stroke-width="5"/>`,
    'list': [0, 1, 2].map(i => `<rect x="55" y="${35 + i * 32}" width="14" height="14" ${P}/>${lines(80, 42 + i * 32, 100, 1)}`).join('') + arrow(210, 40, 210, 110),
    'quote': `<text x="60" y="80" font-size="60" font-family="serif" fill="#222">“</text>${lines(90, 60, 100, 3)}<text x="190" y="120" font-size="40" font-family="serif" fill="#222">”</text>`,
    'end': `<rect x="95" y="35" width="50" height="50" rx="8" ${P}/><text x="120" y="68" text-anchor="middle" font-family="cursive" font-size="22">C&amp;C</text><rect x="80" y="100" width="80" height="20" rx="10" ${P}/>`
  }[l] || '';
  return `<svg viewBox="0 0 240 150">${body}</svg>`;
}

/* ---------- canvas ---------- */
const world = $('#world'), canvas = $('#canvas');
const pos = i => ({ x: (i % 4) * 290, y: Math.floor(i / 4) * 440 });
function applyCam() { world.style.transform = `translate(${S.cam.x}px,${S.cam.y}px) scale(${S.cam.z})`; $('#zLabel').textContent = Math.round(S.cam.z * 100) + '%'; }
function renderCards() {
  world.querySelectorAll('.card').forEach(e => e.remove());
  S.segments.forEach((g, i) => {
    const p = g.pos || (g.pos = pos(i));
    const c = document.createElement('div');
    c.className = 'card' + (S.approved ? ' locked' : ''); c.id = g.id; c.style.left = p.x + 'px'; c.style.top = p.y + 'px';
    c.innerHTML = `<div class="hd"><span>${g.n}. ${g.layout}</span><i>${g.start}s - ${(g.start + g.dur).toFixed(1)}s</i></div>${sketch(g.layout, g.onscreen)}
      <div class="bd"><div class="f"><b>Spoken</b><span data-k="line" contenteditable>${esc(g.line)}</span></div>
      <div class="f"><b>On-screen text</b><span data-k="onscreen" contenteditable>${esc(g.onscreen)}</span></div>
      <div class="f"><b>Motion</b><span data-k="motion" contenteditable>${esc(g.motion)}</span></div>
      <div class="f"><b>Type</b><select data-k="layout" ${S.approved ? 'disabled' : ''}>${LAYOUTS.map(l => `<option ${l === g.layout ? 'selected' : ''}>${l}</option>`).join('')}</select>${g.talkingHead ? ' talking head' : ''}</div></div>`;
    c.addEventListener('input', e => { const k = e.target.dataset.k; if (k && k !== 'layout') { g[k] = e.target.textContent; save(); } });
    c.addEventListener('change', e => { if (e.target.dataset.k === 'layout') { g.layout = e.target.value; g.talkingHead = g.layout === 'head+graphic'; g.motion = MOTION[g.layout]; save(); renderCards(); } });
    drag(c, g); world.appendChild(c);
  });
  $('#empty').style.display = S.segments.length ? 'none' : 'grid';
}
function drag(el, g) {
  el.querySelector('.hd').addEventListener('pointerdown', e => {
    if (S.approved) return; e.stopPropagation();
    const sx = e.clientX, sy = e.clientY, ox = g.pos.x, oy = g.pos.y;
    const mv = ev => { g.pos = { x: ox + (ev.clientX - sx) / S.cam.z, y: oy + (ev.clientY - sy) / S.cam.z }; el.style.left = g.pos.x + 'px'; el.style.top = g.pos.y + 'px'; };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); save(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  });
}
canvas.addEventListener('pointerdown', e => {
  if (e.target.closest('.card')) return; canvas.classList.add('pan');
  const sx = e.clientX, sy = e.clientY, ox = S.cam.x, oy = S.cam.y;
  const mv = ev => { S.cam.x = ox + ev.clientX - sx; S.cam.y = oy + ev.clientY - sy; applyCam(); };
  const up = () => { canvas.classList.remove('pan'); removeEventListener('pointermove', mv); removeEventListener('pointerup', up); save(); };
  addEventListener('pointermove', mv); addEventListener('pointerup', up);
});
function zoomAt(f, cx, cy) { const z = Math.min(2, Math.max(.2, S.cam.z * f)), k = z / S.cam.z; S.cam.x = cx - (cx - S.cam.x) * k; S.cam.y = cy - (cy - S.cam.y) * k; S.cam.z = z; applyCam(); save(); }
canvas.addEventListener('wheel', e => { e.preventDefault(); const r = canvas.getBoundingClientRect(); zoomAt(e.deltaY < 0 ? 1.1 : .9, e.clientX - r.left, e.clientY - r.top); }, { passive: false });
$('#zIn').onclick = () => zoomAt(1.2, canvas.clientWidth / 2, canvas.clientHeight / 2);
$('#zOut').onclick = () => zoomAt(1 / 1.2, canvas.clientWidth / 2, canvas.clientHeight / 2);
$('#zFit').onclick = () => {
  if (!S.segments.length) return;
  const xs = S.segments.map(g => g.pos.x), ys = S.segments.map(g => g.pos.y);
  const w = Math.max(...xs) + 260, h = Math.max(...ys) + 420, z = Math.min(1, canvas.clientWidth / (w + 80), canvas.clientHeight / (h + 80));
  S.cam = { z, x: 40, y: 40 }; applyCam(); save();
};

/* ---------- agent cursors ---------- */
const cursors = {};
function cursorFor(a) {
  if (cursors[a.id]) return cursors[a.id];
  const el = document.createElement('div'); el.className = 'cursor'; el.style.left = '0px'; el.style.top = '0px';
  el.innerHTML = `<svg viewBox="0 0 18 18"><path d="M2 1l12 7-5 1.5L7 15z" fill="${a.color}" stroke="#fff" stroke-width="1"/></svg><span style="background:${a.color}">${a.name.split(' (')[0]}</span>`;
  world.appendChild(el); return cursors[a.id] = el;
}
async function moveTo(a, x, y) { const c = cursorFor(a); c.style.left = x + 'px'; c.style.top = y + 'px'; await sleep(750); }
const hideCursor = a => { if (cursors[a.id]) { cursors[a.id].remove(); delete cursors[a.id]; } };
const cardPt = i => { const g = S.segments[i], p = g.pos || pos(i); return [p.x + 120, p.y + 90]; };

/* ---------- agents / pipeline ---------- */
function setAgent(id, st) { agentState[id] = st; renderAgents(); }
function renderAgents() {
  $('#agents').innerHTML = AGENTS.map(a => `<li class="${agentState[a.id] === 'working' ? 'working' : ''}"><span class="dot" style="background:${a.color}"></span><div>${a.name}<small>${a.role}</small></div><span class="st">${agentState[a.id]}</span></li>`).join('');
}
function say(t, r = 'a') { S.chat.push({ r, t }); save(); if (tab === 'Chat') renderPanel(); }
function setStage(n) { S.stage = n; save(); $('#steps').innerHTML = STEPS.map((s, i) => `<li class="${i < n ? 'done' : i === n ? 'now' : ''}">${s}</li>`).join(''); $('#btnApprove').disabled = !(S.segments.length && !S.approved); $('#btnRender').disabled = !S.approved || busy; }
let busy = false;
async function runAgents() {
  if (busy) return; S.script = $('#script').value.trim();
  if (!S.script) { status('Paste a script first'); return; }
  busy = true; S.approved = false; S.segments = []; renderCards(); setStage(0); $('#btnRun').disabled = true;
  const [tr, sg, sb, br] = AGENTS;
  setAgent('transcriber', 'working'); status('Transcriber: reading your script'); await moveTo(tr, 60, 60); await sleep(500);
  say(S.fileName ? `Using your pasted script. I can't transcribe "${S.fileName}" in the browser yet, so timings come from words per minute (${S.wpm}).` : `Using your pasted script, timed at ${S.wpm} words per minute.`);
  setAgent('transcriber', 'done'); hideCursor(tr); setStage(1);
  setAgent('segmenter', 'working'); status('Segmenter: splitting into beats'); await sleep(400);
  let segs = null, real = false;
  if (CAP.agent) {
    try {
      status('Segmenter: asking Claude (' + CAP.models.plan + ')');
      const r = await api('/api/agent', { role: 'segmenter', input: S.script + (S.words.length ? '\n\nWORD TIMES: ' + JSON.stringify(S.words) : '') });
      segs = r.segments.map((g, i) => ({ id: 'seg' + (i + 1), n: i + 1, start: +g.start || 0, dur: +g.dur || 2, line: g.line, layout: LAYOUTS.includes(g.layout) ? g.layout : 'head+graphic', onscreen: g.onscreen || keyText(g.line), motion: g.motion || MOTION[g.layout] || '', talkingHead: !!g.talkingHead }));
      real = true;
    } catch (e) { say('Claude segmenter failed (' + e.message + '). Using the built-in splitter instead.'); }
  }
  if (!segs) segs = buildSegments();
  say(real ? 'Segments written by Claude.' : 'Segments made by the built-in splitter (no Claude call).');
  setAgent('segmenter', 'done');
  setAgent('storyboarder', 'working'); status('Storyboarder: sketching cards');
  for (let i = 0; i < segs.length; i++) {
    S.segments.push(segs[i]); renderCards(); S.segments[i].pos = pos(i);
    const [x, y] = [pos(i).x + 120, pos(i).y + 90];
    await moveTo(sb, x, y); renderCards();
    if (i === 0) $('#zFit').click();
  }
  hideCursor(sb); setAgent('storyboarder', 'done'); setStage(2); $('#zFit').click();
  if (real) { try { const rv = await api('/api/agent', { role: 'reviewer', input: JSON.stringify(S.segments.map(({ n, start, dur, line, layout }) => ({ n, start, dur, line, layout }))) }); say('Reviewer notes:\n' + [...rv.issues, ...rv.suggestions].map(x => '- ' + x).join('\n')); } catch (e) { say('Reviewer skipped: ' + e.message); } }
  setAgent('brand', 'working'); status('Brand Guard: checking'); await moveTo(br, 300, -10);
  const notes = brandCheck(); say(`Storyboard ready: ${segs.length} segments, about ${(segs.at(-1).start + segs.at(-1).dur).toFixed(0)} s.\nBrand check: ${notes}\nEdit any card, then press Approve storyboard.`);
  hideCursor(br); setAgent('brand', 'done'); busy = false; $('#btnRun').disabled = false; setStage(2); status('Review the storyboard, then approve');
}
function lum(h) { const n = parseInt(h.slice(1), 16), f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return .2126 * f(n >> 16) + .7152 * f(n >> 8 & 255) + .0722 * f(n & 255); }
function brandCheck() {
  const a = lum(S.brand.c1), b = lum(S.brand.c2), r = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
  return `${S.brand.fontH} / ${S.brand.fontB}, accent on dark contrast ${r.toFixed(1)}:1 ${r >= 4.5 ? '(OK)' : '(low, pick another colour)'}.`;
}
async function approve() { S.approved = true; setStage(3); renderCards(); say('Storyboard approved and locked. Press Build motion graphic when ready.'); status('Approved'); }
async function build() {
  if (busy || !S.approved) return; busy = true; $('#btnRender').disabled = true; const [, , , , mo, ed] = AGENTS;
  setStage(4); setAgent('motion', 'working'); status('Motion Builder: one card at a time');
  for (let i = 0; i < S.segments.length; i++) { const [x, y] = cardPt(i); await moveTo(mo, x, y); status(`Motion Builder: segment ${i + 1} of ${S.segments.length}`); }
  hideCursor(mo); setAgent('motion', 'done'); setStage(5);
  setAgent('editor', 'working'); status('Editor: audio, grade, captions'); await moveTo(ed, 40, -10); await sleep(600); hideCursor(ed); setAgent('editor', 'done');
  const spec = exportSpec(); setStage(6); busy = false;
  try {
    const j = await api('/api/handoff', spec); say(j.state === 'needs-agent' ? j.note : `Render job ${j.id} started with the render agent.`);
    status('Spec saved in app/jobs/' + j.id);
    if (j.state !== 'needs-agent') pollJob(j.id);
  } catch (e) {
    const url = URL.createObjectURL(new Blob([JSON.stringify(spec, null, 2)], { type: 'application/json' }));
    const a = document.createElement('a'); a.href = url; a.download = 'cut-and-code-spec.json'; a.click();
    say('No local server, so I downloaded cut-and-code-spec.json instead. Give it to your coding agent to render.'); status('Spec exported');
  }
}
function exportSpec() { const { name, format, wpm, brand, segments, audio, grade, text, captions } = S; return { version: 1, name, format, wpm, brand, audio, grade, text, captions, segments: segments.map(({ n, start, dur, line, layout, onscreen, motion, talkingHead }) => ({ n, start, dur, line, layout, onscreen, motion, talkingHead })) }; }

async function pollJob(id) {
  for (;;) {
    await sleep(4000); let j; try { j = await (await fetch('/api/job/' + id)).json(); } catch { return; }
    status('Render job: ' + j.state);
    if (['done', 'failed'].includes(j.state)) { say(j.state === 'done' ? `Render finished: app/jobs/${id}/output/final.mp4` : `Render failed. ${j.note}\n${j.log.slice(-400)}`); return; }
  }
}
async function api(path, body) { const r = await fetch(path, { method: 'POST', body: JSON.stringify(body) }); const j = await r.json(); if (!r.ok) throw new Error(j.error || r.status); return j; }
let CAP = { agent: false, transcribe: false, models: {} };
api('/api/capabilities', {}).then(c => { CAP = c; say(`Server found. Claude agent: ${c.agent ? 'yes' : 'no'}. Transcription: ${c.transcribe ? 'yes' : 'no (pip install -r app/requirements.txt)'}.`); }).catch(() => {});

/* ---------- right panels ---------- */
let tab = 'Chat';
const TABS = ['Chat', 'Audio', 'Color', 'Text', 'Captions'];
$('#tabs').innerHTML = TABS.map(t => `<button data-t="${t}">${t}</button>`).join('');
$('#tabs').onclick = e => { if (e.target.dataset.t) { tab = e.target.dataset.t; renderPanel(); } };
const slider = (grp, k, l, min, max) => `<div class="ctl"><div class="l"><span>${l}</span><span>${S[grp][k]}</span></div><input type="range" data-g="${grp}" data-k="${k}" min="${min}" max="${max}" value="${S[grp][k]}"></div>`;
const select = (grp, k, l, opts) => `<div class="ctl"><div class="l">${l}</div><select data-g="${grp}" data-k="${k}">${opts.map(o => `<option ${o === S[grp][k] ? 'selected' : ''}>${o}</option>`).join('')}</select></div>`;
const check = (grp, k, l) => `<label class="ctl"><span><input type="checkbox" style="width:auto" data-g="${grp}" data-k="${k}" ${S[grp][k] ? 'checked' : ''}> ${l}</span></label>`;
function renderPanel() {
  document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('on', b.dataset.t === tab));
  const p = $('#panel');
  if (tab === 'Chat') {
    p.innerHTML = `<div class="chat"><div class="msgs">${S.chat.map(m => `<div class="m ${m.r}">${esc(m.t)}</div>`).join('')}</div><div>${['Approve', 'Make it faster', 'Add a stat'].map(x => `<span class="pill">${x}</span>`).join('')}</div><form><input id="chatIn" placeholder="Ask for changes..." autocomplete="off"><button class="primary">Send</button></form></div>`;
    const m = p.querySelector('.msgs'); m.scrollTop = m.scrollHeight;
    p.querySelector('form').onsubmit = e => { e.preventDefault(); const v = $('#chatIn').value.trim(); if (v) chat(v); };
    p.querySelectorAll('.pill').forEach(x => x.onclick = () => chat(x.textContent));
  } else {
    p.innerHTML = {
      Audio: slider('audio', 'voice', 'Voice level', 0, 150) + slider('audio', 'music', 'Music level', 0, 100) + slider('audio', 'sfx', 'Sound effects level', 0, 100) + check('audio', 'duck', 'Lower music under voice') + check('audio', 'normalize', 'Normalize loudness') + '<div class="muted">Sound picks come from your own sound library, never downloaded or generated first.</div>',
      Color: select('grade', 'preset', 'Look', ['None', 'Clean', 'Warm', 'Cool', 'Punchy', 'Film']) + slider('grade', 'exposure', 'Exposure', -50, 50) + slider('grade', 'contrast', 'Contrast', -50, 50) + slider('grade', 'saturation', 'Saturation', -50, 50) + slider('grade', 'temp', 'Temperature', -50, 50),
      Text: slider('text', 'size', 'Title size', 24, 140) + slider('text', 'weight', 'Weight', 300, 900) + select('text', 'caseStyle', 'Case', ['As written', 'UPPERCASE', 'lowercase']) + select('text', 'anim', 'Entrance', ['Pop', 'Slide up', 'Fade', 'Typewriter']) + check('text', 'stroke', 'Outline'),
      Captions: check('captions', 'on', 'Show captions') + select('captions', 'style', 'Style', ['Word by word', 'Two lines', 'Karaoke']) + select('captions', 'pos', 'Position', ['Lower third', 'Center', 'Top']) + select('captions', 'lang', 'Language', ['English', 'Hindi', 'Gujarati', 'Hinglish']) + check('captions', 'highlight', 'Highlight spoken word') + `<div class="cap" style="font-family:'${esc(S.brand.fontH)}',sans-serif;color:#fff">WORDS <span style="color:${S.brand.c1}">POP</span> HERE</div>`
    }[tab];
    p.querySelectorAll('[data-g]').forEach(i => i.oninput = i.onchange = () => { S[i.dataset.g][i.dataset.k] = i.type === 'checkbox' ? i.checked : i.type === 'range' ? +i.value : i.value; save(); if (i.type === 'range') i.closest('.ctl').querySelector('.l span:last-child').textContent = i.value; if (tab === 'Captions') renderPanel(); });
  }
}
function chat(v) {
  $('#chatIn') && ($('#chatIn').value = ''); say(v, 'u'); const t = v.toLowerCase();
  const m = t.match(/segment (\d+)/), seg = m && S.segments[+m[1] - 1];
  if (/approve/.test(t)) { S.segments.length && !S.approved ? approve() : say('Nothing to approve yet.'); }
  else if (/build|render/.test(t)) { S.approved ? build() : say('Approve the storyboard first.'); }
  else if (/faster|trim|shorter/.test(t)) { if (S.approved) return say('Storyboard is locked. Unlock isn\'t available yet; re-run the agents to change it.'); S.wpm = Math.min(260, S.wpm + 20); $('#wpm').value = S.wpm; let t0 = 0; S.segments.forEach(g => { g.dur = Math.max(1.2, +(g.line.split(/\s+/).length / (S.wpm / 60)).toFixed(1)); g.start = +t0.toFixed(1); t0 += g.dur; }); renderCards(); say(`Retimed to ${S.wpm} words per minute.`); }
  else if (/stat|number/.test(t) && seg) { seg.layout = 'stat'; seg.motion = MOTION.stat; renderCards(); say(`Segment ${seg.n} is now a stat card.`); }
  else if (/delete|remove/.test(t) && seg && !S.approved) { S.segments = S.segments.filter(g => g !== seg); S.segments.forEach((g, i) => g.n = i + 1); renderCards(); say('Removed. Timings are unchanged.'); }
  else say('I can: approve, build, "make it faster", "make segment 3 a stat", "remove segment 2". Free-form edits need the agent hand-off, which isn\'t connected yet.');
}

/* ---------- wiring ---------- */
$('#script').value = S.script; $('#projName').textContent = S.name; $('#wpm').value = S.wpm; $('#format').value = S.format;
$('#script').oninput = e => { S.script = e.target.value; S.words = []; save(); };
$('#projName').oninput = e => { S.name = e.target.textContent; save(); };
$('#wpm').onchange = e => { S.wpm = +e.target.value || 150; save(); };
$('#format').onchange = e => { S.format = e.target.value; save(); };
$('#voFile').onchange = async e => {
  const f = e.target.files[0]; S.fileName = f?.name || ''; $('#voName').textContent = S.fileName || 'No file chosen'; save();
  if (!f || !CAP.transcribe) return; status('Transcriber: listening (first run downloads a speech model)'); setAgent('transcriber', 'working');
  try {
    const r = await (await fetch('/api/transcribe', { method: 'POST', headers: { 'X-Filename': f.name }, body: f })).json();
    if (r.error) throw new Error(r.error);
    S.script = r.text; S.words = r.words; $('#script').value = r.text; save(); say(`Transcribed ${r.words.length} words (${r.language}). Segment times will follow the real voice.`);
  } catch (err) { say('Transcription failed: ' + err.message); }
  setAgent('transcriber', 'idle'); status('Ready');
};
$('#voName').textContent = S.fileName || 'No file chosen';
$('#fontH').value = S.brand.fontH; $('#fontB').value = S.brand.fontB;
$('#fontH').oninput = e => { S.brand.fontH = e.target.value; save(); }; $('#fontB').oninput = e => { S.brand.fontB = e.target.value; save(); };
$('#colors').innerHTML = [['c1', 'Accent'], ['c2', 'Dark'], ['c3', 'Light']].map(([k, l]) => `<label>${l}<input type="color" data-c="${k}" value="${S.brand[k]}"></label>`).join('');
$('#colors').oninput = e => { S.brand[e.target.dataset.c] = e.target.value; save(); if (tab === 'Captions') renderPanel(); };
$('#btnRun').onclick = runAgents; $('#btnApprove').onclick = approve; $('#btnRender').onclick = build;
renderAgents(); renderCards(); applyCam(); renderPanel(); setStage(S.stage > 3 ? 3 : S.stage);

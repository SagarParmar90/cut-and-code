"use strict";
const $ = (id) => document.getElementById(id),
  media = $("media"),
  local = location.protocol === "http:" && location.hostname === "127.0.0.1";
const clone = (x) => JSON.parse(JSON.stringify(x)),
  cap = (v, a, b) => Math.min(b, Math.max(a, v)),
  round = (n) => Math.round(n * 1000) / 1000;
const esc = (v) =>
  String(v).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const pad = (n) => String(n).padStart(2, "0"),
  clock = (t) =>
    pad(Math.floor(t / 60)) +
    ":" +
    pad(Math.floor(t % 60)) +
    "." +
    (Math.floor(t * 10 + 1e-6) % 10);
let p,
  rev,
  si = 0,
  li = 2,
  t = 1.3,
  scale = 1,
  playing = false,
  area = [],
  starts = [],
  thumbs = [],
  undo = [],
  redo = [],
  dirty = false,
  busy = false,
  mode = "board",
  generation = 0;
const images = new Map();
async function assets(q) {
  let keys = new Set(
    q.scenes.flatMap((s) =>
      s.layers.filter((l) => l.kind === "image").map((l) => l.asset),
    ),
  );
  for (let key of keys) {
    if (!local || !/^[a-f0-9]{64}$/.test(key))
      throw Error("This image needs the original studio project");
    if (images.has(key)) continue;
    const im = new Image();
    im.src = "/assets/" + key;
    await im.decode();
    images.set(key, im);
  }
}
async function upload(file) {
  if (!file) return;
  if (file.size > 16000000) throw Error("Use an image under 16 MB");
  const { key } = await api("asset", file);
  const im = new Image();
  im.src = "/assets/" + key;
  await im.decode();
  images.set(key, im);
  const l = clone(DEMO.scenes[0].layers[3]),
    k = Math.min(870 / im.naturalWidth, 1210 / im.naturalHeight);
  let w = Math.max(8, Math.round(im.naturalWidth * k)),
    h = Math.max(8, Math.round(im.naturalHeight * k));
  Object.assign(l, {
    kind: "image",
    asset: key,
    x: (1080 - w) / 2,
    y: (1920 - h) / 2,
    w,
    h,
    motion: "Pop",
    delay: 0,
  });
  snapshot();
  scene().layers.push(l);
  choose(si, scene().layers.length - 1);
  change();
}
let toastTimer;
function notify(msg) {
  $("toast").textContent = msg;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($("toast").hidden = true), 4300);
}
const scene = () => p.scenes[si],
  layer = () => scene().layers[li];
async function api(path, data) {
  const res = await fetch(
    "/" + path,
    data
      ? {
          method: "POST",
          headers: { "X-Cut": "studio" },
          body: data instanceof Blob ? data : JSON.stringify(data),
        }
      : { cache: "no-cache" },
  );
  const val = await res.json();
  if (!res.ok) throw Error(val.error || "Studio unavailable");
  return val;
}
function ease(v, e) {
  v = cap(v, 0, 1);
  return e === "Linear"
    ? v
    : e === "Spring"
      ? 1 - Math.cos(v * Math.PI * 2.5) * Math.pow(1 - v, 3)
      : 1 - (1 - v) ** 3;
}
function lettering(c, l, w, h) {
  const fam = {
    Sans: "Arial, Helvetica, sans-serif",
    Mono: '"Courier New", monospace',
    Serif: "Georgia, serif",
  }[l.font];
  let lines = [],
    size = l.size;
  for (let pass = 0; pass < 100; pass++) {
    c.font = (l.bold ? "900 " : "400 ") + size + "px " + fam;
    c.letterSpacing = (l.font === "Sans" ? -size * 0.052 : 0) + "px";
    lines = [];
    for (const chunk of l.text.split("\n")) {
      let line = "";
      for (const word of chunk.split(" ")) {
        const test = line ? line + " " + word : word;
        if (line && c.measureText(test).width > w) {
          lines.push(line);
          line = word;
        } else line = test;
      }
      lines.push(line);
    }
    if (
      size * lines.length * 0.99 <= h &&
      lines.every((a) => c.measureText(a).width <= w)
    )
      break;
    size *= 0.965;
  }
  c.textBaseline = "alphabetic";
  c.textAlign = l.align;
  lines.forEach((line, i) =>
    c.fillText(
      line,
      l.align === "left" ? 0 : l.align === "center" ? w / 2 : w,
      h / 2 + size * ((i - (lines.length - 1) / 2) * 0.99 + 0.35),
      w,
    ),
  );
}
let hasMasks = false;
const plates = new Map();
async function depth(n) {
  if (!hasMasks) return null;
  n = cap(n, 0, Math.round(p.duration * 24) - 1);
  if (plates.has(n)) return plates.get(n);
  let im = new Image();
  im.src = "/masks/" + String(n).padStart(4, "0") + ".png";
  let req = im.decode().then(() => im);
  plates.set(n, req);
  if (plates.size > 46) plates.delete(plates.keys().next().value);
  return req;
}
async function loadMid() {
  await Promise.all(
    ["Poster", "Strong", "Italic", "Book"].map((f) =>
      document.fonts.load("100px " + f),
    ),
  );
  await Promise.all(
    p.scenes.map(async (s, i) => {
      if (hasMasks)
        sMask.set(
          i,
          await depth(Math.floor((starts[i] + s.duration * 0.52) * 24)),
        );
    }),
  );
  area.forEach((b, i) => redraw(i));
}
const sMask = new Map(),
  rear = document.createElement("canvas");
function cinema(c, l, w, h, t) {
  let text = l.text,
    arc = l.arc || 0;
  c.font = l.size + "px " + l.font;
  c.textAlign = "left";
  c.textBaseline = "alphabetic";
  c.fontKerning = "normal";
  c.letterSpacing = (l.track || 0) + "px";
  let metric = c.measureText(text),
    length = metric.width || 1;
  const test = c.measureText("H"),
    ch = test.actualBoundingBoxAscent || l.size * 0.72;
  const reveal = l.reveal
    ? Math.min(
        text.length,
        Math.max(1, Math.ceil((t / l.reveal) * text.length)),
      )
    : text.length;
  c.shadowColor = l.flat
    ? "transparent"
    : "rgba(10,3,1," + (l.font === "Poster" ? ".33" : ".50") + ")";
  c.shadowBlur = ((l.font === "Poster" ? 11 : 7) * c.canvas.width) / 1080;
  c.shadowOffsetY = ((l.font === "Poster" ? 7 : 4) * c.canvas.width) / 1080;
  if (arc) {
    const base = (arc * Math.PI) / 180,
      r = w / (2 * Math.sin(base / 2)),
      x0 = w / 2,
      y0 = (h + r * (1 + Math.cos(base / 2))) / 2;
    const stretch = (r * base) / length;
    let x = 0;
    for (let i = 0; i < text.length; i++) {
      let cw = c.measureText(text[i]).width,
        theta = ((x + cw / 2) / length - 0.5) * base;
      x += cw;
      if (i >= reveal) break;
      c.save();
      c.translate(x0 + r * Math.sin(theta), y0 - r * Math.cos(theta));
      c.rotate(theta);
      c.scale(stretch, 1);
      c.fillText(text[i], -cw / 2, ch / 2);
      c.restore();
    }
    return;
  }
  const factor = l.font === "Poster" ? w / length : Math.min(w / length, 1);
  const dx =
    (w - length * factor) *
    (l.align === "left" ? 0 : l.align === "center" ? 0.5 : 1);
  c.translate(dx, h / 2);
  c.scale(factor, l.font === "Poster" ? h / ch : 1);
  if (l.chop) {
    let progress = cap((t - 0.13) * 11, 0, 1),
      offset = 11 * progress;
    for (let i of [-1, 1]) {
      c.save();
      c.beginPath();
      c.moveTo(-60, 24);
      c.lineTo(length + 60, -24);
      c.lineTo(length + 60, i * 800);
      c.lineTo(-60, i * 800);
      c.closePath();
      c.clip();
      c.translate(i * offset, i * 4 * progress);
      c.fillText(text, 0, ch / 2);
      c.restore();
    }
  } else c.fillText(text.slice(0, reveal), 0, ch / 2);
}

function art(c, l, time) {
  const { w, h } = l;
  c.fillStyle = c.strokeStyle = l.color;
  function rect(x, y, a, b, r = 0) {
    c.beginPath();
    c.roundRect(x, y, a, b, r);
    c.fill();
  }
  function path(pts) {
    c.beginPath();
    for (const pt of pts) c.lineTo(...pt);
    c.closePath();
    c.fill();
  }
  if (l.kind === "image") {
    c.drawImage(images.get(l.asset), 0, 0, w, h);
    return;
  }
  if (l.kind === "text") {
    if (["Poster", "Strong", "Italic", "Book"].includes(l.font))
      cinema(c, l, w, h, time - l.delay);
    else lettering(c, l, w, h);
    return;
  }
  if (l.kind === "box") {
    if (l.paper) {
      c.shadowColor = "#1104008a";
      c.shadowOffsetY = (9 * c.canvas.width) / 1080;
      c.shadowBlur = (19 * c.canvas.width) / 1080;
    }
    rect(0, 0, w, h, l.radius);
    return;
  }
  if (l.kind === "circle") {
    c.beginPath();
    c.ellipse(w / 2, h / 2, w / 2, h / 2, 0, 0, Math.PI * 2);
    c.fill();
    return;
  }
  c.scale(w / 940, h / 575);
  if (l.kind === "wave") {
    for (let i = 0; i < 63; i++) {
      let x = i * 15,
        b =
          26 +
          470 *
            (0.54 + 0.46 * Math.sin(i * 0.34 + time * 3)) *
            (0.4 + 0.6 * Math.sin(i * 7.5 + time * 6) ** 2);
      rect(x, 288 - b / 2, 9, b, 6);
    }
    rect(448, 0, 4, 575);
    path([
      [425, 0],
      [474, 0],
      [450, 33],
    ]);
  } else if (l.kind === "splice") {
    let a = 52 * (1 + Math.sin(time * 4));
    c.save();
    c.translate(0, 40);
    for (let j = 0; j < 3; j++) {
      c.globalAlpha *= j === 1 ? 0.55 : 1;
      let y = 171 * j;
      rect(0, y, 330 - a, 143, 19);
      rect(350 - a, y, 246, 143, 19);
      rect(616 - a, y, 320 + a, 143, 19);
      c.fillStyle = "#f5f3ec";
      for (let i = 0; i < 41; i++) {
        let x = 16 + i * 22;
        if (Math.abs(x - 340 + a) < 23 || Math.abs(x - 606 + a) < 23) continue;
        let h = 10 + 76 * Math.abs(Math.sin(i * 1.875 + j) * Math.cos(i * 0.2));
        rect(x, y + 71 - h / 2, 6, h, 4);
      }
      c.fillStyle = l.color;
    }
    c.restore();
    c.fillStyle = "#151518";
    rect(460, 0, 7, 575);
    path([
      [434, 0],
      [495, 0],
      [464, 38],
    ]);
  } else if (l.kind === "orbit") {
    c.translate(470, 287);
    c.scale(1.53, 0.94);
    c.rotate(time * 0.42);
    c.lineWidth = 7;
    for (let i = 0; i < 9; i++) {
      c.rotate(Math.PI / 9);
      c.beginPath();
      c.ellipse(0, 0, 285, 105, 0, 0, Math.PI * 2);
      c.stroke();
    }
    c.beginPath();
    c.arc(0, 0, 57, 0, Math.PI * 2);
    c.fill();
  } else {
    for (let i = 0; i < 3; i++) {
      c.save();
      c.translate(i * 275, 0);
      c.globalAlpha *= 0.4 + 0.6 * Math.sin(time * 3 - i) ** 2;
      path([
        [0, 0],
        [194, 0],
        [383, 286],
        [194, 575],
        [0, 575],
        [188, 286],
      ]);
      c.restore();
    }
  }
}
function paint(canvas, s, time, bg, editing = false, mask = null) {
  const c = canvas.getContext("2d");
  c.setTransform(canvas.width / 1080, 0, 0, canvas.height / 1920, 0, 0);
  c.clearRect(0, 0, 1080, 1920);
  if (bg && (!("readyState" in bg) || bg.readyState >= 2)) {
    try {
      c.drawImage(bg, 0, 0, 1080, 1920);
    } catch {}
  }
  c.globalAlpha = s.shade;
  c.fillStyle = s.bg;
  c.fillRect(0, 0, 1080, 1920);
  c.globalAlpha = 1;
  if (s.layers.some((l) => l.behind)) {
    if (rear.width !== canvas.width || rear.height !== canvas.height) {
      rear.width = canvas.width;
      rear.height = canvas.height;
    }
    let rc = rear.getContext("2d");
    rc.setTransform(canvas.width / 1080, 0, 0, canvas.height / 1920, 0, 0);
    rc.clearRect(0, 0, 1080, 1920);
    drawSet(
      rc,
      s.layers.filter((l) => l.behind),
      time,
      editing,
    );
    if (mask) {
      rc.globalCompositeOperation = "destination-out";
      rc.drawImage(mask, 0, 0, 1080, 1920);
      rc.globalCompositeOperation = "source-over";
    }
    c.drawImage(rear, 0, 0, 1080, 1920);
  }
  drawSet(
    c,
    s.layers.filter((l) => !l.behind),
    time,
    editing,
  );
}
function drawSet(c, layers, time, editing) {
  for (const l of layers) {
    if (l.hidden) continue;
    const v = editing ? 1 : cap((time - l.delay) / l.speed, 0, 1),
      k = ease(v, l.ease),
      a = 1 - k;
    if (!editing && time < l.delay) continue;
    c.save();
    c.translate(l.x + l.w / 2, l.y + l.h / 2);
    c.globalAlpha = l.opacity * (l.motion === "Still" ? 1 : Math.min(1, v * 3));
    if (l.motion === "Move")
      c.translate(a * (l.fromX - l.x), a * (l.fromY - l.y));
    if (l.motion === "Slide") c.translate(-a * 205, 0);
    if (l.motion === "Rise") c.translate(0, a * 156);
    if (l.motion === "Fade") c.globalAlpha = l.opacity * v;
    if (l.motion === "Pop") c.scale(0.48 + 0.52 * k, 0.48 + 0.52 * k);
    if (l.motion === "Spin") c.rotate(-a * 1.6);
    c.rotate((l.rotation * Math.PI) / 180);
    c.translate(-l.w / 2, -l.h / 2);
    if (l.motion === "Wipe") {
      c.beginPath();
      c.rect(0, 0, l.w * k, l.h);
      c.clip();
    }
    if (l.drift && !editing) c.translate(0, -l.drift * (time - l.delay));
    art(c, l, editing ? 1000 : time);
    c.restore();
  }
}
function timing() {
  let n = 0;
  starts = p.scenes.map((s) => {
    let a = n;
    n += s.duration;
    return a;
  });
  $("scrub").max = p.duration;
  $("length").textContent = clock(p.duration);
}
function locate(time) {
  let i = starts.length - 1;
  while (i > 0 && time < starts[i] - 1e-8) i--;
  return i;
}
function redraw(i = si) {
  const s = p.scenes[i],
    active = i === si && mode !== "board";
  if (active && s.layers.some((l) => l.behind)) {
    const n = Math.floor(t * 24);
    depth(n).then((m) => {
      if (i === si && mode !== "board" && Math.floor(t * 24) === n)
        paint(
          area[i].querySelector("canvas"),
          s,
          t - starts[i],
          media.readyState >= 2 ? media : thumbs[i],
          false,
          m,
        );
    });
  } else
    paint(
      area[i].querySelector("canvas"),
      s,
      active ? t - starts[i] : s.duration * 0.52,
      active && p.media === "source.mp4" && media.readyState >= 2
        ? media
        : thumbs[i],
      !active,
      sMask.get(i),
    );
  if (i === si) selection();
}
function selection() {
  const sel = area[si].querySelector(".selection"),
    l = layer();
  sel.hidden = !l || l.hidden || mode !== "board";
  if (sel.hidden) return;
  Object.assign(sel.style, {
    left: l.x / 10.8 + "%",
    top: l.y / 19.2 + "%",
    width: l.w / 10.8 + "%",
    height: l.h / 19.2 + "%",
    transform: "rotate(" + l.rotation + "deg)",
  });
  sel.querySelector(".handle").hidden = l.locked;
}
function fit() {
  let n = Math.min(p.scenes.length, $("viewport").clientWidth > 715 ? 3 : 2);
  return Math.max(
    126,
    Math.min(
      (($("viewport").clientHeight - 100) * 9) / 16,
      ($("viewport").clientWidth - 76 - 28 * (n - 1)) / n,
    ),
  );
}
function sizeBoards() {
  const w = Math.round(fit() * scale);
  $("zoom").textContent = Math.round(100 * scale) + "%";
  for (const b of area) {
    b.style.width = w + "px";
    b.style.height = (w * 16) / 9 + "px";
  }
}
function bring() {
  area[si].scrollIntoView({ block: "nearest", inline: "nearest" });
  $("strip").children[si].scrollIntoView({
    block: "nearest",
    inline: "nearest",
  });
}
function boards() {
  $("boards").replaceChildren();
  area = p.scenes.map((s, i) => {
    const b = document.createElement("div");
    b.className = "board";
    b.innerHTML =
      '<div class="caption"><span></span><small>' +
      s.duration.toFixed(1) +
      's</small></div><canvas width="432" height="768"></canvas><div hidden class="selection"><div class="handle"></div><div class="handle"></div></div>';
    $("boards").append(b);
    b.querySelector(".caption").onclick = () => choose(i, -1);
    b.querySelector("canvas").onpointerdown = (e) => drag(e, i, false);
    b.querySelector(".handle").onpointerdown = (e) => drag(e, i, true);
    b.querySelector("canvas").ondblclick = inline;
    return b;
  });
  sizeBoards();
  area.forEach((_, i) => redraw(i));
}
function lists() {
  $("count").textContent = pad(area.length);
  $("scenes").innerHTML = p.scenes
    .map(
      (s, i) =>
        '<button class="item ' +
        (i === si ? "active" : "") +
        '"><span>' +
        pad(i + 1) +
        "</span><span>" +
        esc(s.name) +
        "</span><small>" +
        s.duration.toFixed(1) +
        "s</small></button>",
    )
    .join("");
  $("strip").style.width =
    Math.max(
      100,
      ((p.scenes.length * 92) / Math.max(1, $("stage").clientWidth - 36)) * 100,
    ) + "%";
  $("strip").innerHTML = p.scenes
    .map(
      (s, i) =>
        '<button style="flex:' +
        s.duration +
        ' 1 0" class="' +
        (i === si ? "active" : "") +
        '">' +
        pad(i + 1) +
        " &nbsp; " +
        esc(s.name) +
        "</button>",
    )
    .join("");
  area.forEach((a, i) => {
    a.classList.toggle("sel", i === si);
    a.querySelector(".caption span").textContent =
      pad(i + 1) + "   " + p.scenes[i].name;
    for (let n of ["scenes", "strip"])
      $(n).children[i].onclick = () => {
        choose(i, -1);
        bring();
      };
  });
  $("note").value = scene().note;
  layerList();
}
function layerList() {
  const ls = scene().layers;
  $("layers").innerHTML =
    ls
      .map(
        (l, i) =>
          '<button class="item ' +
          (i === li ? "active" : "") +
          '" data-i="' +
          i +
          '"><span>' +
          ({ text: "T", box: "□", circle: "○" }[l.kind] || "✧") +
          "</span><span>" +
          esc(l.kind === "text" ? l.text.replace(/\n/g, " ") : l.kind) +
          "</span><small>" +
          (l.hidden ? "Off" : l.locked ? "Lock" : "") +
          "</small></button>",
      )
      .reverse()
      .join("") || "<small>Use the toolbar to add a layer.</small>";
  for (let b of $("layers").children)
    b.onclick = () => choose(si, Number(b.dataset.i));
  $("up").disabled = !layer() || li === ls.length - 1;
  $("down").disabled = li < 1;
}
function state() {
  return JSON.stringify({ p, si, li });
}
function snapshot() {
  undo.push(state());
  if (undo.length > 60) undo.shift();
  redo = [];
}
function change() {
  dirty = true;
  $("status").textContent = "Unsaved changes";
  $("undo").disabled = !undo.length;
  $("redo").disabled = !redo.length;
}
function restore(a, b) {
  if (!a.length) return;
  pause();
  b.push(state());
  const n = p.scenes.length;
  ({ p, si, li } = JSON.parse(a.pop()));
  if (n !== p.scenes.length) thumbs = [];
  refresh();
  if (!thumbs.length) thumbnails();
  change();
}
function widget(obj, key, name, options) {
  const v =
      obj[key] ??
      {
        arc: 0,
        reveal: 0,
        track: 0,
        behind: false,
        flat: false,
        chop: false,
        paper: false,
      }[key],
    tag = ' data-key="' + key + '"';
  let html;
  if (Array.isArray(options))
    html =
      "<select" +
      tag +
      ">" +
      options
        .map(
          (x) =>
            "<option " + (x === v ? "selected" : "") + ">" + x + "</option>",
        )
        .join("") +
      "</select>";
  else if (typeof v === "boolean")
    html = '<input type="checkbox"' + tag + (v ? " checked" : "") + ">";
  else if (key === "text")
    html = "<textarea" + tag + ' maxlength="1000">' + esc(v) + "</textarea>";
  else
    html =
      "<input" +
      tag +
      ' value="' +
      esc(v) +
      '" ' +
      (typeof v === "number"
        ? 'type="number" step="' + (options || 1) + '"'
        : key === "color" || key === "bg"
          ? 'type="color"'
          : 'type="text"') +
      ">";
  return "<label>" + name + html + "</label>";
}
function props() {
  const s = scene(),
    l = layer(),
    o = l || s,
    f = (...args) => widget(o, ...args);
  const row = (...a) => '<div class="row">' + a.join("") + "</div>",
    pane = (n, ...a) =>
      '<div class="pane"><b>' + n + "</b>" + a.join("") + "</div>";
  $("props").innerHTML = l
    ? pane(
        "Design",
        row(f("x", "X"), f("y", "Y")),
        row(f("w", "Width"), f("h", "Height")),
        row(
          f("rotation", "Rotate °"),
          f("opacity", "Opacity", 0.05),
          f("color", "Fill"),
        ),
        l.kind === "text"
          ? f("text", "Content") +
              row(
                f("font", "Typeface", [
                  "Strong",
                  "Poster",
                  "Italic",
                  "Book",
                  "Sans",
                  "Serif",
                  "Mono",
                ]),
                f("size", "Max size"),
              ) +
              row(
                f("align", "Alignment", ["left", "center", "right"]),
                ["Strong", "Poster", "Italic", "Book"].includes(l.font)
                  ? f("flat", "No shadow ")
                  : f("bold", "Bold "),
              ) +
              (["Strong", "Poster", "Italic", "Book"].includes(l.font)
                ? row(f("arc", "Arc °"), f("track", "Tracking", 0.5)) +
                  row(f("reveal", "Reveal (s)", 0.05), f("chop", "Slice "))
                : "")
          : l.kind === "image"
            ? "<small>Imported artwork</small>"
            : f("kind", "Shape", [
                "box",
                "circle",
                "wave",
                "splice",
                "orbit",
                "chevron",
              ]) +
              (l.kind === "box"
                ? row(f("radius", "Corners"), f("paper", "Paper "))
                : ""),
        row(f("locked", "Lock position "), f("hidden", "Hide ")),
        hasMasks ? f("behind", "Behind presenter ") : "",
      ) +
      pane(
        "Motion",
        row(
          f("motion", "Enter", [
            "Still",
            "Move",
            "Rise",
            "Slide",
            "Fade",
            "Spin",
            "Pop",
            "Wipe",
          ]),
          f("ease", "Easing", ["Smooth", "Spring", "Linear"]),
        ),
        l.motion === "Move"
          ? row(f("fromX", "Start X"), f("fromY", "Start Y")) +
              "<small>Move ends at the layer position.</small>"
          : "",
        row(f("delay", "Delay (s)", 0.05), f("speed", "Duration (s)", 0.05)),
        '<br><button id="preview">▷ Play scene</button>',
      ) +
      pane(
        "Layer",
        row(
          '<button id="dup">Duplicate</button>',
          '<button class="remove" id="remove">Delete</button>',
        ),
        '<br><button id="settings">Scene settings →</button>',
      )
    : pane(
        "Scene " + pad(si + 1),
        f("name", "Name"),
        row(f("bg", "Backdrop"), f("shade", "Strength", 0.05)),
        '<br><small>Set strength to 0 for clear footage or 1 for an opaque background. Select a layer to edit its design.</small><br><br><button id="preview">▷ Play scene</button>',
      );
  for (const el of $("props").querySelectorAll("[data-key]")) {
    let tracked = false;
    const k = el.dataset.key;
    el.oninput = () => {
      if (el.type === "number" && !Number.isFinite(el.valueAsNumber)) return;
      if (!tracked) {
        snapshot();
        tracked = true;
      }
      pause();
      mode = "board";
      const range = {
        fromX: [-4000, 5000],
        fromY: [-4000, 6000],
        x: [-4000, 5000],
        y: [-4000, 6000],
        w: [8, 4500],
        h: [8, 4500],
        size: [8, 900],
        rotation: [-360, 360],
        opacity: [0, 1],
        shade: [0, 1],
        delay: [0, s.duration - 0.01],
        speed: [0.01, 120],
        arc: [0, 180],
        track: [-40, 120],
        reveal: [0, 120],
        radius: [0, 2200],
      };
      o[k] =
        el.type === "number"
          ? cap(el.valueAsNumber, ...range[k])
          : el.type === "checkbox"
            ? el.checked
            : el.value;
      if (k === "motion" && o.motion === "Move") {
        o.fromX ??= Math.max(-4000, o.x - 250);
        o.fromY ??= o.y;
      }
      redraw();
      change();
      if (k === "name") lists();
      else layerList();
    };
    el.onchange = () => {
      tracked = false;
      if (el.type === "number") el.value = o[k];
      if (k === "kind" || k === "motion" || k === "font") props();
    };
    if (l?.locked && ["x", "y", "w", "h", "rotation"].includes(k))
      el.disabled = true;
  }
  if (l) {
    $("dup").onclick = duplicate;
    $("remove").onclick = remove;
    $("settings").onclick = () => choose(si, -1);
    $("props").querySelector("[data-key=locked]").onchange = props;
  }
  $("preview").onclick = () => {
    seek(starts[si]);
    play(starts[si] + s.duration);
  };
}
function choose(i, j) {
  pause();
  const old = si;
  mode = "board";
  area[old].querySelector(".selection").hidden = true;
  si = i;
  li = j;
  t = starts[i];
  redraw(old);
  redraw();
  lists();
  props();
  clockUI();
}
function drag(e, i, resize) {
  if (e.button !== 0) return;
  e.stopPropagation();
  e.preventDefault();
  const b = area[i],
    rect = b.getBoundingClientRect(),
    k = 1080 / rect.width;
  const x = (e.clientX - rect.left) * k,
    y = (e.clientY - rect.top) * k;
  let j = resize
    ? li
    : p.scenes[i].layers.findLastIndex((l) => {
        const a = (-l.rotation * Math.PI) / 180,
          xx = x - l.x - l.w / 2,
          yy = y - l.y - l.h / 2;
        return (
          !l.hidden &&
          Math.abs(xx * Math.cos(a) - yy * Math.sin(a)) <= l.w / 2 &&
          Math.abs(xx * Math.sin(a) + yy * Math.cos(a)) <= l.h / 2
        );
      });
  choose(i, j);
  const l = layer();
  if (!l || l.locked) return;
  let init = clone(l),
    moved = false;
  const move = (ev) => {
    const dx = Math.round((ev.clientX - e.clientX) * k),
      dy = Math.round((ev.clientY - e.clientY) * k);
    if (!moved && Math.hypot(dx, dy) < 3) return;
    if (!moved) {
      snapshot();
      moved = true;
    }
    if (resize) {
      const a = (init.rotation * Math.PI) / 180,
        C = Math.cos(a),
        S = Math.sin(a);
      l.w = cap(Math.round(init.w + dx * C + dy * S), 8, 4500);
      l.h = cap(Math.round(init.h + dy * C - dx * S), 8, 4500);
      l.x = cap(
        Math.round(
          init.x + ((l.w - init.w) * (C - 1) - (l.h - init.h) * S) / 2,
        ),
        -4000,
        5000,
      );
      l.y = cap(
        Math.round(
          init.y + ((l.h - init.h) * (C - 1) + (l.w - init.w) * S) / 2,
        ),
        -4000,
        6000,
      );
    } else {
      l.x = cap(init.x + dx, -4000, 5000);
      l.y = cap(init.y + dy, -4000, 6000);
      if (Math.abs(l.x + l.w / 2 - 540) < 12) l.x = 540 - l.w / 2;
    }
    redraw();
    for (let field of $("props").querySelectorAll("input[type=number]"))
      field.value = l[field.dataset.key];
    change();
  };
  window.addEventListener("pointermove", move);
  window.addEventListener(
    "pointerup",
    () => window.removeEventListener("pointermove", move),
    { once: true },
  );
}
function inline() {
  let l = layer();
  if (l?.kind !== "text") return;
  const b = area[si],
    a = document.createElement("textarea");
  a.className = "inline";
  a.value = l.text;
  a.maxLength = 1000;
  const k = b.clientWidth / 1080;
  Object.assign(a.style, {
    left: l.x * k + "px",
    top: l.y * k + "px",
    width: Math.max(120, l.w * k) + "px",
    height: Math.max(70, l.h * k + 18) + "px",
    fontSize: cap(l.size * k * 0.74, 13, 50) + "px",
  });
  b.append(a);
  a.focus();
  a.select();
  a.onkeydown = (e) => {
    e.stopPropagation();
    if (e.key === "Escape") {
      a.value = l.text;
      a.blur();
    }
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) a.blur();
  };
  a.onblur = () => {
    if (a.value !== l.text) {
      snapshot();
      l.text = a.value;
      change();
      redraw();
      props();
      layerList();
    }
    a.remove();
  };
}
function add(kind) {
  snapshot();
  let l = clone(
    DEMO.scenes[0].layers[kind === "text" ? 2 : kind === "box" ? 1 : 3],
  );
  Object.assign(l, {
    x: 140,
    y: 776,
    w: 800,
    h: 340,
    text: kind === "text" ? "New text" : "",
    size: 162,
    color: "#fffdf9",
    behind: false,
    font: "Strong",
    delay: 0,
    align: "center",
  });
  scene().layers.push(l);
  choose(si, scene().layers.length - 1);
  change();
}
function duplicate() {
  if (!layer()) return;
  snapshot();
  let l = clone(layer());
  l.y = Math.min(6000, l.y + 55);
  scene().layers.splice(li + 1, 0, l);
  choose(si, li + 1);
  change();
}
function remove() {
  if (!layer()) return;
  snapshot();
  scene().layers.splice(li, 1);
  choose(si, -1);
  change();
}
function split() {
  pause();
  const s = scene(),
    at = Math.round((t - starts[si]) * 24) / 24;
  if (at < 0.1 || at > s.duration - 0.1 || p.scenes.length >= 500) {
    notify("Scrub inside a scene, at least 0.1s from either edge.");
    return;
  }
  snapshot();
  const other = clone(s);
  s.duration = at;
  other.duration -= at;
  other.name += " · 2";
  for (const q of [s, other])
    for (const l of q.layers) l.delay = Math.min(q.duration - 0.02, l.delay);
  p.scenes.splice(si + 1, 0, other);
  si++;
  li = -1;
  thumbs = [];
  refresh();
  change();
  thumbnails();
}
function swap(d) {
  if (!layer() || !scene().layers[li + d]) return;
  snapshot();
  const a = scene().layers;
  a.splice(li + d, 0, a.splice(li, 1)[0]);
  choose(si, li + d);
  change();
}
function clockUI() {
  $("clock").textContent = clock(t);
  $("scrub").value = t;
}
function display(time) {
  t = cap(time, 0, p.duration);
  mode = "preview";
  const next = locate(t);
  if (next !== si) {
    area[si].querySelector(".selection").hidden = true;
    const prev = si;
    si = next;
    li = -1;
    redraw(prev);
    lists();
    props();
    bring();
  }
  redraw();
  clockUI();
}
function seek(v) {
  pause();
  if (local && media.readyState) media.currentTime = v;
  display(v);
}
let token = 0;
function pause() {
  playing = false;
  token++;
  media.pause();
  $("play").textContent = "▶";
}
async function play(end = p.duration) {
  if (playing) {
    pause();
    return;
  }
  if (t >= end - 0.01) t = 0;
  playing = true;
  const stamp = ++token;
  let start = performance.now() - t * 1000;
  $("play").textContent = "Ⅱ";
  bring();
  if (local) {
    try {
      media.currentTime = t;
      await media.play();
    } catch {
      if (stamp === token) {
        pause();
        notify("Audio or video could not play. Try Chrome.");
      }
      return;
    }
  }
  function frame() {
    if (!playing || stamp !== token) return;
    let v = local
      ? media.ended
        ? p.duration
        : media.currentTime
      : (performance.now() - start) / 1000;
    if (v >= end) {
      display(end - 0.001);
      pause();
      return;
    }
    display(v);
    requestAnimationFrame(frame);
  }
  frame();
}
async function thumbnails(initial = false) {
  if (p.media !== "source.mp4" || !local) return;
  if (hasMasks && !initial) await loadMid();
  const g = ++generation;
  let v = document.createElement("video");
  v.muted = true;
  v.src = "/media";
  v.preload = "auto";
  await new Promise((resolve, reject) => {
    v.onloadeddata = resolve;
    v.onerror = reject;
  });
  for (let i = 0; i < area.length && g === generation; i++) {
    await new Promise((resolve) => {
      v.onseeked = resolve;
      v.currentTime = starts[i] + p.scenes[i].duration * 0.52;
    });
    if (g !== generation) return;
    const c = document.createElement("canvas");
    c.width = 243;
    c.height = 432;
    c.getContext("2d").drawImage(v, 0, 0, 243, 432);
    thumbs[i] = c;
    redraw(i);
  }
  v.removeAttribute("src");
  v.load();
}
function refresh() {
  mode = "board";
  t = starts[si] || 0;
  timing();
  t = starts[si];
  $("title").textContent = p.style ? p.title + " · " + p.style : p.title;
  boards();
  lists();
  props();
  clockUI();
  bring();
}
async function save() {
  pause();
  const snap = clone(p);
  if (local) {
    const r = await api("save", { project: snap, revision: rev });
    rev = r.revision;
  } else {
    try {
      localStorage.setItem("cutcode01", JSON.stringify(snap));
    } catch {
      throw Error("Use ↓ JSON to keep a local copy");
    }
  }
  dirty = JSON.stringify(p) !== JSON.stringify(snap);
  $("status").textContent = dirty
    ? "Unsaved changes"
    : local
      ? "Saved locally"
      : "Saved in browser";
  return snap;
}
function exportJSON() {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(p, null, 2)], { type: "application/json" }),
  );
  a.download = "storyboard.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
async function loadDoc(q) {
  if (
    q.format !== 1 ||
    q.media !== p.media ||
    q.duration !== p.duration ||
    !Array.isArray(q.scenes) ||
    !q.scenes.length ||
    q.scenes.some(
      (s) =>
        !Array.isArray(s.layers) ||
        typeof s.name !== "string" ||
        s.layers.some(
          (l) =>
            typeof l.hidden !== "boolean" ||
            typeof l.locked !== "boolean" ||
            typeof l.text !== "string" ||
            ![
              "text",
              "box",
              "wave",
              "circle",
              "chevron",
              "orbit",
              "splice",
              "image",
            ].includes(l.kind),
        ),
    )
  )
    throw Error("Choose a matching Cut & Code storyboard");
  await assets(q);
  snapshot();
  p = q;
  si = 0;
  li = -1;
  thumbs = [];
  refresh();
  change();
  thumbnails();
}
let stop = false,
  lastURL;
function confirmRender() {
  pause();
  $("confirm").showModal();
  $("modalTitle").textContent = "Approve this cut?";
  $("progress").hidden = true;
  $("res").hidden = false;
  $("out").hidden = true;
  $("export").hidden = false;
  $("summary").textContent =
    p.title +
    " · " +
    p.scenes.length +
    " scenes · " +
    p.duration.toFixed(2) +
    " seconds";
  $("detail").textContent = local
    ? "This saves your storyboard and renders a new MP4 with the original audio. Keep this tab open."
    : "Standalone demo exports a silent WebM in real time. Open the full studio for MP4 and audio.";
}
async function offline(canvas, snap) {
  if (!window.MediaRecorder || !canvas.captureStream)
    throw Error("Use desktop Chrome for WebM export");
  const stream = canvas.captureStream(30),
    record = new MediaRecorder(stream, {
      mimeType: "video/webm",
      videoBitsPerSecond: 9000000,
    });
  const data = [];
  record.ondataavailable = (e) => data.push(e.data);
  const done = new Promise((resolve) => (record.onstop = resolve));
  const draw = (v) => {
    let i = locate(v);
    paint(canvas, snap.scenes[i], v - starts[i], null);
    $("progress").value = v / snap.duration;
  };
  draw(0);
  record.start();
  let start = performance.now();
  await new Promise((resolve) => {
    function next() {
      let v = (performance.now() - start) / 1000;
      if (v >= snap.duration || stop) return resolve();
      draw(v);
      requestAnimationFrame(next);
    }
    next();
  });
  record.stop();
  await done;
  stream.getTracks().forEach((x) => x.stop());
  if (stop) throw Error("Render cancelled");
  if (lastURL) URL.revokeObjectURL(lastURL);
  return (lastURL = URL.createObjectURL(
    new Blob(data, { type: "video/webm" }),
  ));
}
async function render() {
  if (busy) return;
  stop = false;
  busy = true;
  let job;
  const width = +$("res").value,
    c = document.createElement("canvas");
  c.width = width;
  c.height = (width * 16) / 9;
  $("export").hidden = true;
  $("res").hidden = true;
  $("progress").value = 0;
  $("progress").hidden = false;
  $("modalTitle").textContent = "Rendering reel…";
  $("close").textContent = "Cancel";
  try {
    const snap = local ? await save() : clone(p);
    await assets(snap);
    let url;
    if (local) {
      job = await api("approve", { project: snap, revision: rev, width });
      for (let n = 0; n < job.count; n++) {
        if (stop) throw Error("Render cancelled");
        const v = n / 24,
          i = locate(v);
        paint(
          c,
          snap.scenes[i],
          v - starts[i],
          null,
          false,
          snap.scenes[i].layers.some((l) => l.behind) ? await depth(n) : null,
        );
        const png = await new Promise((resolve) =>
          c.toBlob(resolve, "image/png"),
        );
        await api("frame/" + job.id + "/" + n, png);
        $("progress").value = (n + 1) / job.count;
        if (n % 5 === 0)
          $("detail").textContent =
            "Frame " + (n + 1) + " of " + job.count + " · Keep this tab open";
      }
      $("close").disabled = true;
      $("detail").textContent = "Checking video length and finishing audio…";
      url = (await api("finish", { id: job.id })).url;
    } else url = await offline(c, snap);
    $("modalTitle").textContent = "Reel ready";
    $("detail").textContent = local
      ? "Saved in the project’s exports folder with your approved storyboard."
      : "Silent WebM demo ready.";
    $("progress").value = 1;
    $("out").download = "Cut-and-Code." + (local ? "mp4" : "webm");
    $("out").href = url;
    $("out").hidden = false;
  } catch (err) {
    if (job) await api("cancel", { id: job.id }).catch(() => {});
    $("detail").textContent = err.message;
    $("modalTitle").textContent = "Export stopped";
  } finally {
    busy = false;
    $("close").disabled = false;
    $("close").textContent = "✕";
  }
}
async function start() {
  if (local) {
    $("sync").onclick = () => {
      if (dirty) {
        notify(
          "Export your unsaved changes as JSON first, then reload the tab.",
        );
        return;
      }
      location.reload();
    };
    setInterval(async () => {
      if (!busy && !playing && !document.hidden) {
        try {
          const x = await api("revision");
          $("sync").hidden = x.revision === rev;
        } catch {}
      }
    }, 3000);
    let a = await api("project");
    p = a.project;
    hasMasks = a.hasMasks;
    rev = a.revision;
    await assets(p);
    media.src = "/media";
    $("image").hidden = false;
    $("image").onclick = () => $("imageFile").click();
    $("imageFile").onchange = async (e) => {
      try {
        await upload(e.target.files[0]);
      } catch (err) {
        notify(err.message);
      }
      e.target.value = "";
    };

    media.onseeked = () => {
      if (mode === "preview") redraw();
    };
    $("status").textContent = "Local project";
  } else {
    p = clone(DEMO);
    try {
      p = JSON.parse(localStorage.getItem("cutcode01")) || p;
    } catch {}
    $("agentHint").textContent =
      "Export JSON to pass these notes to your coding agent.";
    $("status").textContent = "Standalone demo";
  }

  li = scene().layers.length > 2 ? 2 : scene().layers.length - 1;
  refresh();
  await loadMid();
  window.ccReady = true;
  thumbnails(true).catch(() =>
    notify("Could not decode the video. Try Chrome."),
  );
  $("undo").disabled = $("redo").disabled = true;
  const actions = {
    split,
    addText: () => add("text"),
    addBox: () => add("box"),
    addGraphic: () => add("wave"),
    up: () => swap(1),
    down: () => swap(-1),
    undo: () => restore(undo, redo),
    redo: () => restore(redo, undo),
    save: () => save().catch((e) => notify(e.message)),
    play: () => play(),
    home: () => {
      seek(0);
      bring();
    },
    download: exportJSON,
    import: () => $("jsonfile").click(),
    approve: confirmRender,
    export: render,
    close: () => (busy ? (stop = true) : $("confirm").close()),
  };
  for (const [id, fn] of Object.entries(actions)) $(id).onclick = fn;
  $("confirm").oncancel = (e) => {
    if (busy) e.preventDefault();
  };
  $("jsonfile").onchange = async (e) => {
    try {
      const file = e.target.files[0];
      if (file) await loadDoc(JSON.parse(await file.text()));
    } catch (err) {
      notify(err.message);
    }
    e.target.value = "";
  };
  $("note").onfocus = () => {
    pause();
    snapshot();
  };
  $("note").oninput = (e) => {
    scene().note = e.target.value;
    change();
  };
  $("scrub").oninput = (e) => seek(+e.target.value);
  function zoom(z) {
    scale = cap(z, 0.35, 4);
    sizeBoards();
    bring();
  }
  $("minus").onclick = () => zoom(scale / 1.2);
  $("plus").onclick = () => zoom(scale * 1.2);
  $("zoom").onclick = () => zoom(1);
  $("focus").onclick = () =>
    zoom((($("viewport").clientHeight - 100) * 9) / 16 / fit());
  const view = $("viewport");
  view.onwheel = (e) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      zoom(scale * Math.exp(-e.deltaY * 0.005));
    }
  };
  view.onpointerdown = (e) => {
    if (e.target !== view && e.target !== $("boards")) return;
    let x = view.scrollLeft,
      y = view.scrollTop;
    view.setPointerCapture(e.pointerId);
    view.onpointermove = (v) => {
      view.scrollLeft = x + e.clientX - v.clientX;
      view.scrollTop = y + e.clientY - v.clientY;
    };
    view.onlostpointercapture = () => (view.onpointermove = null);
  };
  window.onresize = sizeBoards;
  window.onbeforeunload = (e) => {
    if (dirty || busy) {
      e.preventDefault();
      e.returnValue = "";
    }
  };
  window.onkeydown = (e) => {
    if ($("confirm").open) return;
    const mod = e.ctrlKey || e.metaKey,
      k = e.key.toLowerCase();
    if (mod && k === "s") {
      e.preventDefault();
      document.activeElement.blur();
      actions.save();
      return;
    }
    if (["TEXTAREA", "INPUT", "SELECT"].includes(e.target.tagName)) return;
    if (mod && k === "z") {
      e.preventDefault();
      e.shiftKey ? actions.redo() : actions.undo();
    } else if (mod && k === "d") {
      e.preventDefault();
      duplicate();
    } else if (k === " ") {
      e.preventDefault();
      play();
    } else if (k === "delete" || k === "backspace") {
      e.preventDefault();
      remove();
    } else if (k === "escape") choose(si, -1);
    else if (layer() && !layer().locked && k.startsWith("arrow")) {
      e.preventDefault();
      snapshot();
      pause();
      mode = "board";
      let z = e.shiftKey ? 10 : 1;
      layer().x = cap(
        layer().x + z * ((k === "arrowright") - (k === "arrowleft")),
        -4000,
        5000,
      );
      layer().y = cap(
        layer().y + z * ((k === "arrowdown") - (k === "arrowup")),
        -4000,
        6000,
      );
      redraw();
      props();
      change();
    }
  };
}
start().catch((e) => notify(e.message));

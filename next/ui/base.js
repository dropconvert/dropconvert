// The small tools every page uses: talking to the program, words, buttons, menus and boxes.
"use strict";
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const S = {}, W = { words: {}, patterns: [], lang: "en" };
let F = null; // what never changes (sent once)

// ---------- making elements: el("div.row.grow", {title, onclick}, child, "text")
function el(tag, props, ...kids) {
  const [name, ...cls] = tag.split("."), e = document.createElement(name || "div");
  if (cls.length) e.className = cls.join(" ");
  if (props && (props.nodeType || typeof props !== "object" || Array.isArray(props))) { kids.unshift(props); props = null; }
  for (const k in props || {}) {
    const v = props[k];
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "style") e.style.cssText = v;
    else if (k === "html") e.innerHTML = v;
    else if (k === "tip") e.dataset.tip = v;
    else if (k in e && k !== "list") e[k] = v;
    else e.setAttribute(k, v);
  }
  add(e, kids);
  return e;
}
const add = (e, kids) => { for (const k of kids.flat(3)) if (k != null && k !== false) e.append(k); return e; };
function icon(k, box) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", box || "0 0 24 24");
  s.innerHTML = ICONS[k] || "";
  if (!box || k === "logo") s.k = k;
  return s;
}

// ---------- crisp icons: drawn for the very size they're shown at, on whole pixels
const drawn = new Map(), R1 = v => Math.round(v * 100) / 100;
/** An icon's shapes at n pixels: line widths whole, straight edges on the pixel grid. */
function drawIcon(k, n) {
  const key = k + n;
  if (drawn.has(key)) return drawn.get(key);
  const z = n / (k === "logo" ? 256 : 24), out = (ICONS[k] || "").replace(/<(polyline|polygon|rect|circle)([^>]*)\/>/g, (_, tag, at) => {
    const a = Object.fromEntries([...at.matchAll(/([\w-]+)="([^"]*)"/g)].map(m => [m[1], m[2]])), line = a.stroke && a["stroke-width"];
    const w = line ? Math.max(1, Math.floor(a["stroke-width"] * z + .66)) : 0, // (whole, and never thinner than its neighbours)
      snap = w % 2 ? v => Math.floor(v) + .5 : v => Math.round(v);
    if (line) a["stroke-width"] = w;
    if (tag === "circle") { // its edges on the grid, all four alike
      const D = Math.max(2, Math.round(2 * a.r * z + w)), mid = v => Math.round(v * z - D / 2) + D / 2;
      Object.assign(a, { cx: mid(a.cx), cy: mid(a.cy), r: (D - w) / 2 });
    } else if (tag === "rect") {
      const x = +a.x * z, y = +a.y * z, r = x + a.width * z, b = y + a.height * z, x0 = snap(x), y0 = snap(y);
      Object.assign(a, { x: x0, y: y0, width: Math.max(1, snap(r) - x0), height: Math.max(1, snap(b) - y0) }); if (a.rx) a.rx = R1(a.rx * z);
    } else {
      const p = a.points.trim().split(/\s+/).map(q => q.split(",").map(v => v * z)), q = p.map(v => [...v]), last = tag === "polygon" ? p.length : p.length - 1;
      const fix = [new Map(), new Map()]; // where the straight edges go; the points between move along with them
      for (let i = 0; i < last; i++) { const j = (i + 1) % p.length, dx = Math.abs(p[i][0] - p[j][0]), dy = Math.abs(p[i][1] - p[j][1]); if (dy < .06 && dx >= 1.6) fix[1].set(R1(p[i][1]), snap(p[i][1])); if (dx < .06 && dy >= 1.6) fix[0].set(R1(p[i][0]), snap(p[i][0])); }
      for (const ax of [0, 1]) {
        const f = [...fix[ax]].sort((u, v) => u[0] - v[0]); if (!f.length) continue;
        for (const v of q) { const c = v[ax]; let k = f.findIndex(g => g[0] >= c - .03); v[ax] = k === 0 ? c + f[0][1] - f[0][0] : k < 0 ? c + f[f.length - 1][1] - f[f.length - 1][0] : f[k - 1][1] + (c - f[k - 1][0]) * (f[k][1] - f[k - 1][1]) / (f[k][0] - f[k - 1][0]); }
      }
      a.points = q.map(v => R1(v[0]) + "," + R1(v[1])).join(" ");
    }
    return "<" + tag + Object.entries(a).map(([n1, v]) => ` ${n1}="${v}"`).join("") + "/>";
  });
  const whole = out.replace(/<(path|ellipse)([^>]*)\/>/g, `<$1 transform="scale(${R1(z * 100) / 100})"$2/>`);
  drawn.set(key, whole);
  return whole;
}
/** Draw every icon on screen for the size it has there. (The engine puts it on whole pixels.) */
function crisp() {
  const d = devicePixelRatio || 1, todo = [];
  for (const s of document.querySelectorAll("svg:not(.ov)")) if (s.k && s.d !== d) { if (s.sized) { s.style.width = s.style.height = ""; s.sized = false; } const w = s.clientWidth; if (w) todo.push([s, Math.round(w * d), w]); }
  for (const [s, n, w] of todo) { s.d = d; s.setAttribute("viewBox", `0 0 ${n} ${n}`); s.innerHTML = drawIcon(s.k, n); if (Math.abs(w * d - n) > .01) { s.style.width = s.style.height = n / d + "px"; s.sized = true; } } // (at 125% a 22-pixel icon would fill 27.5 dots and be squeezed into 27: it gets 28)
}
/** Names in front of rows: as wide as the longest, so everything after them lines up. */
function lineNames(box, sel, least) {
  const ls = $$(sel, box); box.style.setProperty("--lab", "auto");
  const w = Math.max(least, ...ls.map(l => Math.ceil(l.getBoundingClientRect().width) + 14)); box.style.setProperty("--lab", w + "px");
}
/** A grid of buttons whose words don't fit: a size smaller with the icons kept, then words only. */
const gridSize = new ResizeObserver(es => es.forEach(({ target: g }) => { if (g.wide !== g.clientWidth) fitGrid(g); }));
function fitGrid(g) {
  g.wide = g.clientWidth; gridSize.observe(g); // (again whenever its room changes)
  g.classList.remove("small", "plain", "tiny");
  const over = () => [...g.children].some(b => { const r = b.getBoundingClientRect(); return r.width && [...b.children].map(c => c.getBoundingClientRect()).some(c => c.width && (c.right > r.right - 3.5 || c.left < r.left + 3)); });
  if (over()) { g.classList.add("small"); if (over()) { g.classList.add("plain"); if (over()) g.classList.add("tiny"); } }
}
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
function later(ms, fn) { let t; const f = (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; f.stop = () => clearTimeout(t); return f; }

// ---------- words (languages.txt): the code is in English, tr() says it in the one that's on
const said = new Map();
function tr(s) {
  if (W.lang === "en" || typeof s !== "string" || s.length < 2) return s;
  if (!said.has(s)) said.set(s, trNew(s));
  return said.get(s);
}
function trNew(s) {
  if (s in W.words) return W.words[s];
  if (s.includes("\n")) return s.split("\n").map(tr).join("\n");
  const cap = s[0] + s.slice(1).toLowerCase();
  if (s === s.toUpperCase() && cap in W.words) return W.words[cap].toUpperCase();
  for (const [re, out] of W.patterns) {
    const m = re.exec(s);
    if (m) { let i = 1; return out.replace(/\{\}/g, () => m[i++] ?? ""); }
  }
  return s;
}
function setWords(w) {
  Object.assign(W, w, { patterns: w.patterns.map(([p, o]) => [new RegExp("^(?:" + p + ")$", "s"), o]) });
  said.clear();
  document.documentElement.lang = W.lang;
}
const cap = s => s && !/^[^\n:]*\.\w+:/.test(s) ? /* (not a file's name) */ s[0].toUpperCase() + s.slice(1) : s;
const esc = s => s.replace(/[&<>"]/g, c => "&#" + c.charCodeAt() + ";");
/** **bold** and [[a chip]] */
const rich = s => esc(tr(s)).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\[\[(.+?)\]\]/g, "<u>$1</u>");

// ---------- the program
const host = window.chrome && chrome.webview, waits = new Map(), hears = {};
let callNo = 0;
let isReady; const ready = new Promise(ok => { isReady = ok; }); // the page has been drawn once
const post = m => host && host.postMessage(JSON.stringify(m));
function call(m, ...a) {
  const id = ++callNo;
  return new Promise(ok => { waits.set(id, ok); post({ id, m, a }); });
}
/** Dropped files: only the program may know where they are, so the files themselves go along. */
function callFiles(m, files, ...a) {
  const id = ++callNo;
  return new Promise(ok => {
    waits.set(id, ok);
    host.postMessageWithAdditionalObjects(JSON.stringify({ id, m, a, files: files.length }), files);
  });
}
const hear = (ev, fn) => { (hears[ev] = hears[ev] || []).push(fn); };
if (host) host.addEventListener("message", e => {
  const m = e.data;
  if (m.ev === "r") { const ok = waits.get(m.id); waits.delete(m.id); if (ok) ok(m.v); return; }
  for (const fn of hears[m.ev] || []) fn(m);
});

// ---------- the look
function theme(T, dark) {
  const r = document.documentElement;
  for (const k in T) r.style.setProperty("--" + k, T[k]);
  r.style.setProperty("--hole", T.card);
  r.style.colorScheme = dark ? "dark" : "light";
  document.body.classList.toggle("dark-look", !!dark);
}

// ---------- pieces
const btn = (text, onclick, { cls = "", ic, tip, box } = {}) => el("button.btn" + (cls && "." + cls.split(" ").join(".")) + (text ? "" : ".round"),
  { onclick, tip, type: "button" }, ic && icon(ic, box), text && el("span", tr(text)));
const blueAdd = (text, onclick) => el("button.btn.blue", { onclick, type: "button" }, el("span.add", icon("plus")), el("span", tr(text)));
const sw = (on, flip) => el("div.sw" + (on ? ".on" : ""), { role: "switch", tabIndex: 0, ariaChecked: on, onclick: flip, onkeydown: e => (e.key === " " || e.key === "Enter") && (e.preventDefault(), e.stopPropagation(), flip()) });
const switchChip = (text, on, flip, big) => el("button." + (big ? "btn" : "chip") + (on ? ".is-on" : ""), { onclick: flip, type: "button", role: "switch", ariaChecked: on }, el("span.dot"), el("span", tr(text)));

/** A picker: items [[value, label]], and more [[value, what it's for] | [null, heading]].
 *  Choices that don't fit the room go to the top of the More menu. */
function seg(items, value, pick, { more = [], moreLabel = v => v } = {}) {
  const box = el("div.seg.still", { role: "radiogroup" }), bar = el("i"), names = new Map(items);
  const bs = items.map(([v, label]) => el("button", { type: "button", role: "radio", onclick: () => pick(v) }, el("span", tr(label))));
  let shown = items.length;
  const label = v => names.has(v) ? names.get(v) : moreLabel(v);
  const mb = el("button", { type: "button", ariaHasPopup: "menu", onclick: () => menu(mb, [...items.slice(shown).map(([v]) => [v, ""]), ...more].map(([v, d]) => v == null ? { cap: d } : { text: label(v), d, on: v === box.value, go: () => pick(v) })) }, el("span"), icon("chev"));
  box.append(bar, ...bs, mb);
  const paint = () => {
    let on = null;
    items.forEach(([x], i) => { const y = x === box.value; bs[i].hidden = i >= shown; bs[i].classList.toggle("on", y); bs[i].ariaChecked = y; if (y && i < shown) on = bs[i]; });
    mb.hidden = !more.length && shown === items.length;
    const inMore = !on && !mb.hidden && (names.has(box.value) || more.some(m => m[0] === box.value));
    mb.classList.toggle("on", inMore); mb.firstChild.textContent = tr(inMore ? label(box.value) : "More");
    if (inMore) on = mb;
    bar.style.width = on ? on.offsetWidth + "px" : 0; if (on) bar.style.transform = `translateX(${on.offsetLeft}px)`;
  };
  box.fit = () => {
    const p = box.parentElement; if (!p || !p.clientWidth) return paint();
    shown = items.length; paint();
    if (!p.classList.contains("line")) return;
    const room = p.clientWidth - [...p.children].reduce((n, e) => e === box ? n : n + e.offsetWidth + 12, 0);
    while (shown > 1 && box.scrollWidth > room + 1) { shown--; paint(); }
  };
  box.set = v => { box.value = v; paint(); if (box.isConnected) box.fit(); };
  box.set(value);
  watchSize.observe(box);
  return box;
}
const watchSize = new ResizeObserver(es => es.forEach(({ target: t }) => {
  if (!t.fit || !t.offsetWidth) return;
  t.classList.add("still"); t.fit(); requestAnimationFrame(() => t.classList.remove("still"));
}));
/** The same as one button with a menu, when there's less room. */
function pickBtn(items, value, pick, label = v => v) {
  const b = el("button.btn.pick", { type: "button" }, el("span"), icon("chev"));
  b.set = v => { b.value = v; b.firstChild.textContent = tr(label(v)); };
  b.onclick = () => menu(b, items.map(([v, d]) => v == null ? { cap: d } : { text: label(v), d, on: v === b.value, go: () => pick(v) }));
  b.set(value);
  return b;
}
function field(ic, props, ...end) {
  const input = el("input", Object.assign({ spellcheck: false, autocomplete: "off" }, props));
  const b = el("label.box", ic && icon(ic), input, ...end);
  b.input = input;
  return b;
}

// ---------- menus and pop-ups: one at a time, closed by a click elsewhere, Esc or leaving
const layer = () => $("#layer");
let popNow = null;
function shut() { if (popNow) { const p = popNow; popNow = null; p.remove(); p.from && p.from.classList && p.from.classList.remove("open"); p.gone && p.gone(); } }
function pop(from, body, { cls = "", right, gone, up } = {}) {
  const again = popNow && popNow.from === from;
  shut();
  if (again) return null;
  const p = el("div.pop" + (cls && "." + cls), body);
  p.from = from; p.gone = gone;
  layer().append(p);
  popNow = p;
  const r = from.getBoundingClientRect ? from.getBoundingClientRect() : from, w = p.offsetWidth, h = p.offsetHeight, H = innerHeight;
  let x = right ? r.right - w : r.left, y = r.bottom + 6;
  if (up || y + h > H - 12) y = r.top - h - 6 >= 12 ? r.top - h - 6 : Math.max(12, H - h - 12);
  p.style.left = clamp(x, 12, innerWidth - w - 12) + "px"; p.style.top = y + "px";
  from.classList && from.classList.add("open");
  return p;
}
/** rows: {text, d, on, ic, go} | {cap} | {line: 1} */
function menu(from, rows, o = {}) {
  const box = el("div", rows.map(r => r.cap ? el("div.cap", tr(r.cap)) : r.line ? el("hr") : el("div.item" + (r.on ? ".on" : ""), {
    onclick: () => { shut(); r.go(); }, onpointerenter: e => hot(e.currentTarget) },
    r.ic && icon(r.ic), r.tag, el("span", tr(r.text)), r.d && el("span.d", tr(r.d)), r.end && el("button.xb.end", { type: "button", tip: r.end[1], ariaLabel: tr(r.end[1]), onclick: e => { e.stopPropagation(); shut(); r.end[2](); } }, icon(r.end[0])), r.on && el("span.tick", icon("tick")))));
  const its = $$(".item", box), hot = e => its.forEach(i => i.classList.toggle("hot", i === e));
  const p = pop(from, box, o);
  if (!p) return;
  p.keys = e => {
    const i = its.findIndex(x => x.classList.contains("hot"));
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { const n = its[(i + (e.key === "ArrowDown" ? 1 : i < 0 ? 0 : -1) + its.length) % its.length]; hot(n); n.scrollIntoView({ block: "nearest" }); }
    else if (e.key === "Enter" && i >= 0) its[i].click();
    else return false;
    return true;
  };
  const on = $(".item.on", box);
  on && on.scrollIntoView({ block: "nearest" });
}
document.addEventListener("pointerdown", e => { if (popNow && !popNow.contains(e.target) && !(popNow.from.contains && popNow.from.contains(e.target))) shut(); }, true);
addEventListener("blur", () => { hideTip(); if (popNow && !popNow.stay) setTimeout(() => document.hasFocus() || shut(), 120); });
addEventListener("resize", () => { if (popNow && !popNow.stay) shut(); hideTip(); });

/** A panel in the middle. clickOff: a click beside it closes it (never for ones with typing). */
const modals = [];
function modal(title, body, { clickOff = true, gone, cls = "" } = {}) {
  shut(); hideTip();
  const box = el("div.modal" + (cls && "." + cls), { role: "dialog" }), veil = el("div.veil", box), was = document.activeElement;
  const m = { box, veil, close(v) {
    const i = modals.indexOf(m); if (i < 0) return;
    modals.splice(i, 1); veil.remove(); gone && gone(v); was && was.focus && was.isConnected && was.focus({ preventScroll: true });
  } };
  if (title) box.append(el("div.mhead", el("b", tr(title)), el("button.xb", { onclick: () => m.close(), ariaLabel: tr("Close"), type: "button" }, icon("p_x"))));
  box.append(typeof body === "function" ? body(m) : body);
  veil.addEventListener("pointerdown", e => { if (clickOff && e.target === veil) m.close(); });
  layer().append(veil);
  modals.push(m);
  const f = $("input:not([type=color]), textarea", box) || $(".btn.blue", box);
  f && f.focus({ preventScroll: true });
  return m;
}
/** The app's message box. buttons: [[text, value, style]]; resolves to the value, null for Esc. */
function ask(title, body = "", kind = "info", buttons = [["OK", true, "primary"]], detail = "") {
  return new Promise(ok => {
    const one = buttons.length === 1;
    modal("", m => el("div", el("div.msg" + (detail || /\n/.test(body) || body.length > 100 ? ".long" : ""), el("div.face" + (kind === "error" ? ".error" : ""), icon(kind === "error" ? "alert" : kind === "ask" ? "quest" : "info")),
      el("div.grow", el("b", tr(title)), body && el("p", cap(tr(body))), detail && el("p.small.muted", tr(detail)))),
      el("div.btns.even", buttons.map(([t, v, st]) => btn(t, () => { ok(v); m.close(); }, { cls: st === "primary" ? "blue" : "" })))),
      { clickOff: one, gone: () => ok(one ? true : null) });
  });
}
let toastT;
function toast(text) {
  if (!text) return;
  $("#toast") && $("#toast").remove();
  layer().append(el("div", { id: "toast", role: "status" }, tr(text)));
  clearTimeout(toastT); toastT = setTimeout(() => $("#toast") && $("#toast").remove(), 2600 + text.length * 30);
}

// (right after anything is added or shown, before it's painted)
const crispSoon = later(90, crisp);
new MutationObserver(ms => { if (ms.some(m => m.type === "attributes" || [...m.addedNodes].some(n => n.nodeType === 1 && (n.tagName === "svg" || n.querySelector("svg"))))) crisp(); else crispSoon(); })
  .observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });

// ---------- hints: data-tip on anything
let tipT, tipOn = null;
function hideTip() { clearTimeout(tipT); tipOn = null; const t = $("#tipbox"); t && t.remove(); }
document.addEventListener("pointerover", e => {
  const t = e.target.closest && e.target.closest("[data-tip]");
  if (t === tipOn) return;
  hideTip(); tipOn = t;
  if (t) tipT = setTimeout(() => {
    if (!t.isConnected || t.classList.contains("open")) return;
    const b = el("div", { id: "tipbox" }, tr(t.dataset.tip)); layer().append(b);
    const r = t.getBoundingClientRect(), w = b.offsetWidth, h = b.offsetHeight;
    b.style.left = clamp(r.left + r.width / 2 - w / 2, 8, innerWidth - w - 8) + "px";
    b.style.top = (r.bottom + h + 14 > innerHeight ? r.top - h - 7 : r.bottom + 7) + "px";
  }, 450);
});
document.addEventListener("pointerdown", () => { hideTip(); document.body.classList.remove("tabbing"); }, true);

addEventListener("keydown", e => {
  if (e.key === "Tab") document.body.classList.add("tabbing");
  if (popNow && popNow.keys && popNow.keys(e)) { e.preventDefault(); e.stopPropagation(); return; }
  if (e.key === "Escape") {
    if (popNow) { shut(); e.stopPropagation(); e.preventDefault(); }
    else if (modals.length) { modals[modals.length - 1].close(); e.stopPropagation(); e.preventDefault(); }
  } else if (e.key === "Enter" && modals.length && !/^(TEXTAREA|BUTTON)$/.test(e.target.tagName)) {
    const b = $(".btn.blue:not(:disabled)", modals[modals.length - 1].box);
    if (b) { b.click(); e.preventDefault(); e.stopPropagation(); }
  }
}, true);
// nothing of the browser shows through: no menus of its own, no dropping a file to open it
document.addEventListener("contextmenu", e => { if (!/^(INPUT|TEXTAREA)$/.test(e.target.tagName)) e.preventDefault(); });
document.addEventListener("dragstart", e => e.preventDefault());

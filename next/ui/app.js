// The tools: sidebar, files, options, Save to and Export, preview.
"use strict";
const IMG = "PDF to images", WORD = "PDF to Word (.docx)", TEXT = "PDF to text", MERGE = "Merge PDFs", SPLIT = "Split PDF", COMP = "Compress PDF", PDF = "Convert files to PDF";
const UI = {}; // the page's parts
const one = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
const opt = (k, v) => { S.opts = { ...S.opts, [k]: v }; call("opt", k, v); };
const base = p => p.split(/[\\/]/).filter(Boolean).pop() || p;
const isView = () => S.action === F.view;

// ---------- the frame that's always there
function build() {
  UI.nav = el("nav.nav"); UI.main = el("main");
  UI.logo = icon("logo", "0 0 256 256"); UI.word = el("b");
  UI.brand = el("button.brand", { type: "button", onclick: brandMenu, ariaLabel: tr("Switch app") }, UI.logo, UI.word, el("span.chev", icon("chev")));
  UI.upd = el("button.chip.upd", { type: "button", onclick: updatePanel, hidden: true }, el("span.dot"), el("span", tr("Update ready")));
  UI.darkSw = sw(S.dark, () => call("set", "dark", !S.dark));
  $("#app").replaceChildren(el("aside.side", UI.brand, UI.nav, el("div.foot",
    UI.upd, el("div.row", el("div.row.dark", { onclick: e => UI.darkSw.contains(e.target) || UI.darkSw.click() }, UI.darkSw, el("span", tr("Dark mode"))),
      el("button.btn.round.cog", { type: "button", tip: "Settings", ariaLabel: tr("Settings"), onclick: settingsPanel }, icon("cog"))),
    el("div.badge", { onclick: () => F.github && call("v:link", F.github) }, tr("FREE  ·  OFFLINE  ·  OPEN SOURCE")))), UI.main);
  UI.nav.append(...F.nav.map(([a, label], i) => [i === F.nav.length - 1 && el("hr"), el("a", { tabIndex: 0, role: "button", onclick: () => pickTool(a), onkeydown: e => e.key === "Enter" && pickTool(a) }, icon("nav:" + a), el("span", tr(label)))]).flat().filter(Boolean));
  UI.links = $$("a", UI.nav);
  requestAnimationFrame(() => { // (words longer in this language: a touch smaller, never cut off)
    for (const [e, px, least] of [[$(".badge"), 12.3, 9.6], [$(".foot .dark span"), 18.3, 14]]) { const room = () => UI.brand.parentNode.clientWidth - 18 - (e.offsetLeft - UI.brand.parentNode.offsetLeft) - (e.className === "badge" ? 0 : 44); for (let f = px; f > least && e.scrollWidth > room(); f -= .3) e.style.fontSize = f + "px"; }
  });
  buildTools(); buildQuick(); buildView();
  UI.main.append(UI.tools, UI.quick, UI.view);
  sizeWatch.observe(UI.main);
}
function pickTool(a) {
  if (S.quick) call("quick_close");
  S.action = a; showPage(); // (at once: the program's answer comes a moment later)
  call("tool", a);
}
const wordKey = () => S.action === IMG ? S.opts.img_fmt.toLowerCase() : { [WORD]: "docx", [TEXT]: "txt", [MERGE]: "drop", [SPLIT]: "drop", [COMP]: "drop", [F.unzip]: "drop", [F.media]: "drop" }[S.action] || "pdf"; // (tools that don't convert one kind into another: the app's own name)

function head(title, kinds) {
  const k = el("div.kinds"), h = el("h1");
  const help = el("button.btn.round.help", { type: "button", ariaLabel: tr("What each tool does"), onclick: () => helpPanel(help) }, "?");
  const o = el("header", el("div.grow", h, k), el("div.top",
    el("button.btn.quickbtn", { type: "button", onclick: () => S.quick ? call("quick_close") : call("quick_open"), ariaLabel: tr("Quick Convert") }, icon("p_bolt"), el("span", tr("Quick Convert"))),
    help));
  o.set = (t, sub) => {
    if (o.key === t + W.lang) return; o.key = t + W.lang;
    h.textContent = tr(t); sub = tr(sub);
    k.replaceChildren(...(sub.match(/\[\[.+?\]\]|[^\s[\]]+/g) || []).map(p => { const m = /^\[\[(!?)(.+)\]\]$/.exec(p); return m ? el("span" + (m[1] ? ".to" : ""), tr(m[2])) : el("i", { style: "font-style:normal" }, p); }));
    if (!sub.includes("[[")) k.textContent = tr(sub);
    o.fit();
  };
  /** No room for every kind: the last ones it takes go first, so what comes out still shows. */
  o.fit = () => {
    const ks = [...k.children]; ks.forEach(e => e.hidden = false);
    const from = ks.filter(e => e.tagName === "SPAN" && !e.classList.contains("to")).reverse(), to = ks.filter(e => e.classList.contains("to")).reverse();
    const over = () => k.scrollWidth > k.clientWidth + 1;
    while (over() && (from.length > 2 || to.length > 1)) (from.length > Math.max(2, to.length - 2) ? from : to.length > 1 ? to : from).shift().hidden = true;
  };
  return o;
}

// ---------- the tools' page
function buildTools() {
  const u = UI;
  u.head = head();
  u.count = el("span.muted");
  u.pvSwitch = switchChip("Preview", true, () => call("set", "preview", !S.set.preview), true); u.pvSwitch.classList.add("quiet");
  u.remove = btn("Remove", () => call("remove", S.sel), { tip: "Take the chosen file off the list" });
  u.up = btn("", () => call("move", -1), { ic: "p_up", tip: "Move up" }); u.down = btn("", () => call("move", 1), { ic: "p_down", tip: "Move down" });
  u.list = el("div", { id: "list" });
  u.strip = el("div.drop", { onclick: () => call("browse") }, el("i", icon("p_tray")), el("span", tr("Drop more files here")));
  u.big = el("div.drop.big", { onclick: () => call("browse") }, el("i", icon("p_tray")), u.bigT = el("b"), el("span", tr("or click anywhere to choose them")));
  u.files = el("section.card", { id: "files" });
  for (const b of [u.remove, u.up, u.down]) b.classList.add("spare");
  u.fileHead = el("div.head.fileHead", el("div.words", el("h2", tr("Files")), u.count), u.pvSwitch, blueAdd("Add files", () => call("browse")), u.remove, u.up, u.down, u.clear = btn("Clear", () => call("clear"), { ic: "trash", tip: "Take every file off the list" }));
  u.optHead = el("div.head", el("h2.grow", tr("Options")), u.prof = el("button.chip", { type: "button", onclick: profilePanel }, el("span.cut", tr("Profiles")), icon("chev")));
  u.optBody = el("div.optbody"); u.opts = el("section.card", { id: "opts" }, u.optHead, u.optBody);
  buildRun(); buildSide();
  u.tools = el("div.page", { id: "tools" }, u.head, u.files, u.opts, u.run, u.side);
}
function filesPart() {
  const n = S.files.length, empty = !n && !S.opening.length, u = UI;
  u.tools.classList.toggle("nofiles", empty);
  u.files.classList.toggle("empty", empty);
  if (empty) {
    u.bigT.textContent = tr(S.action === F.unzip ? "Drop a zip here" : S.anyFile ? "Drop files or folders here" : "Drop PDFs here");
    if (u.big.parentNode !== u.files) u.files.replaceChildren(u.big);
    return;
  }
  if (u.fileHead.parentNode !== u.files) u.files.replaceChildren(u.fileHead, u.list, u.strip);
  u.count.textContent = tr(one(n, "file"));
  u.remove.disabled = !n;
  const at = S.sel.map(f => S.files.findIndex(x => x.path === f));
  u.up.disabled = !at.length || at.includes(0); u.down.disabled = !at.length || at.includes(n - 1);
  const have = new Map($$(".file", u.list).map(e => [e.key, e])), rows = [];
  for (const f of S.files) {
    let e = have.get(f.path);
    if (!e || e.size !== f.size) e = fileRow(f);
    e.classList.toggle("on", S.sel.includes(f.path));
    rows.push(e);
  }
  for (const name of S.opening) rows.push(el("div.file.open", el("span.spin", { style: "margin-left:9px" }), el("span.n.cut", tr("Opening {}").replace("{}", name))));
  if (rows.length !== u.list.children.length || rows.some((r, i) => u.list.children[i] !== r)) u.list.replaceChildren(...rows);
}
function fileRow(f) {
  const e = el("div.file", { tabIndex: -1 }, el("span.grip", icon("dots")), el("span.type", f.ext.slice(0, 5)), el("span.n.cut", { title: f.path }, f.name),
    f.in && el("span.where" + (f.zip ? ".z" : ""), icon("folder_full"), el("span.cut", f.in)), el("span.s", f.size),
    el("button.xb", { type: "button", ariaLabel: tr("Take off the list"), onclick: ev => { ev.stopPropagation(); call("remove", [f.path]); } }, icon("p_x")));
  e.key = f.path; e.size = f.size;
  e.addEventListener("pointerdown", ev => ev.button === 0 && !ev.target.closest(".xb") && holdRow(ev, e, f));
  e.addEventListener("dblclick", ev => { if (ev.target.closest(".xb")) return; if (f.archive) call("open_inside", f.path); else if (f.ext === "PDF") openInViewer(f.path); });
  return e;
}
function choose(paths) { S.sel = S.files.map(f => f.path).filter(p => paths.includes(p)); filesPart(); PV.page = 0; call("select", paths); preview(); }
/** Click to choose (Ctrl and Shift for more), drag to put it somewhere else. */
function holdRow(ev, row, f) {
  const list = UI.list, rows = $$(".file:not(.open)", list), from = rows.indexOf(row), H = 50, y0 = ev.clientY, s0 = list.scrollTop;
  const paths = S.files.map(x => x.path);
  if (ev.ctrlKey) return choose(S.sel.includes(f.path) && S.sel.length > 1 ? S.sel.filter(p => p !== f.path) : [...S.sel, f.path]);
  if (ev.shiftKey && S.sel.length) { const a = paths.indexOf(S.sel[0]); return choose(paths.slice(Math.min(a, from), Math.max(a, from) + 1)); }
  if (!(S.sel.length === 1 && S.sel[0] === f.path)) choose([f.path]);
  let to = from, on = false;
  const move = e => {
    const box = list.getBoundingClientRect();
    if (e.clientY < box.top + 24) list.scrollTop -= 10; else if (e.clientY > box.bottom - 24) list.scrollTop += 10;
    const d = e.clientY - y0 + list.scrollTop - s0;
    if (!on && Math.abs(d) < 5) return;
    if (!on) { on = true; row.classList.add("held"); row.setPointerCapture(ev.pointerId); }
    row.style.transform = `translateY(${d}px)`;
    to = clamp(from + Math.round(d / H), 0, rows.length - 1);
    rows.forEach((r, i) => { if (r !== row) r.style.transform = i > from && i <= to ? `translateY(${-H}px)` : i < from && i >= to ? `translateY(${H}px)` : ""; });
  };
  const up = () => {
    removeEventListener("pointermove", move); removeEventListener("pointerup", up); removeEventListener("pointercancel", up);
    if (!on) return;
    rows.forEach(r => { r.style.transition = "none"; r.style.transform = ""; });
    row.classList.remove("held");
    paths.splice(to, 0, paths.splice(from, 1)[0]);
    S.files = paths.map(p => S.files.find(x => x.path === p));
    filesPart(); requestAnimationFrame(() => rows.forEach(r => r.style.transition = ""));
    if (to !== from) call("order", paths);
  };
  addEventListener("pointermove", move); addEventListener("pointerup", up); addEventListener("pointercancel", up);
}

// ---------- options: described as a list, and only rebuilt when the list itself changes
const dpiLabel = v => v === "scan" ? "Match scan" : v + " dpi";
function optList() {
  const o = S.opts, a = S.action, L = [], pairs = k => F.in[k];
  const P = (lab, key, items, more, label) => L.push({ t: "seg", lab, key, items, more, label });
  const tip = s => s && L.push({ t: "tip", s });
  const scans = () => L.push({ t: "tog", key: "read_scans", s: "Read scanned pages", d: "For scans and photos of pages: types out the words. Logos and pictures on them are left out." });
  if (a === PDF) {
    P("Page size", "paper", ["Auto", "Letter", "Legal", "A4"].map(v => [v, v]), F.paperMore);
    L.push({ t: "tog", key: "combine", s: "Combine into one PDF", d: "In the order listed. Off makes one PDF per file." });
    tip(o.paper === "Auto" && "**Auto** makes each page exactly the size of its picture.");
  } else if (a === IMG) {
    const extra = F.imgMore.map(m => m[0]);
    P("Format", "img_fmt", pairs("imgFormats").filter(([k]) => !extra.includes(k)), F.imgMore, k => F.imgFormats[k]);
    if (S.dpiUsed) { P("Quality", "dpi", ["72", "150", "300", "600"].map(v => [v, dpiLabel(v)]), F.dpiMore, dpiLabel); L[L.length - 1].px = 1; }
    P("Pages", "img_layout", narrow ? [["pages", "One per page"], ["single", "All in one image"]] : [["pages", "One image per page"], ["single", "All pages in one image"]]);
    P("Size", "img_size", pairs("imgSizes").filter(([k]) => k !== "exact" || S.sizing)); if (!S.dpiUsed) L[L.length - 1].px = 1;
    if (o.img_size === "exact") narrow ? (delete L[L.length - 1].px, L.push({ t: "nums" })) : L.find(x => x.key === "img_size").with = "nums"; // (the boxes are on the same line where there's room, or the files get none)
    if (!S.picsOnly) L.push({ t: "bw", key: "img_grey" });
    if (S.sizing) { P("No bigger than", "img_max", pairs("imgLimits")); if (o.img_max === "own") narrow ? L.push({ t: "own" }) : L[L.length - 1].with = "own"; }
    let h = "";
    if (o.img_layout === "single" && o.img_fmt === "TIFF") h = "All pages go into **one multi-page TIFF**, like a scanner makes.";
    if (S.dpiUsed && o.dpi === "scan") h = "**Match scan** keeps each page at the quality it was scanned.";
    else if (S.dpiUsed && +o.dpi >= 2400) h = "**Very high dpi** makes huge files. It's lowered if it won't fit.";
    if (o.img_fmt === "GIF") h = "A GIF of a photo or page is **one still picture**, and looks grainy. PNG or JPG is sharper."; else if (o.img_fmt === "ICO") h = "Icons come out **256 × 256**, with the smaller sizes inside.";
    if (S.sizeNote) h = S.sizeNote; else if (!h && S.sizing && o.img_max !== "0" && !["JPG", "WEBP", "HEIC", "AVIF"].includes(o.img_fmt)) h = "A JPG stays sharper under a size.";
    tip(h);
  } else if (a === SPLIT) {
    P("Pages", "split_mode", [["every", "Every page"], ["ranges", "Page ranges"]]);
    if (o.split_mode === "ranges") { L.push({ t: "text", lab: "Ranges", key: "ranges", hint: "1-3, 5" }); tip("Type ranges like [[1-3]] [[5]] [[8-]] Each one becomes its own PDF."); }
  } else if (a === COMP) {
    P("Format", "zip_fmt", S.zipKinds.filter(k => k !== "TAR" && k !== "TGZ").map(k => [k, F.zips[k]]), [["TAR", "Mac and Linux"], ["TGZ", "Smaller TAR"]], k => F.zips[k]);
    if (o.zip_fmt === "PDF") L.push({ t: "tog", key: "shrink_images", s: "Shrink large images", d: "Much smaller files, with a tiny loss in photo quality." });
    tip({ ZIP: "**Opens anywhere.** Put any files or folders in it.", "7Z": "**Usually the smallest.** Opens in 7-Zip and newer Windows 11.", RAR: "Opens in **WinRAR**, 7-Zip and newer Windows 11.", TAR: "Keeps files together, but **doesn't shrink them**.", TGZ: "Like a ZIP, for **Mac and Linux**." }[o.zip_fmt]);
  } else if (a === MERGE) tip("**Drag the files** into the order you want.");
  else if (a === WORD) {
    P("Format", "office_fmt", pairs("office")); scans();
    tip({ DOCX: "Makes a Word file with **text you can edit**, not a picture of the page. You don't need Word to convert.", XLSX: "Makes an Excel file with **a sheet for each page**. Works best with tables and real text.", PPTX: "Makes a PowerPoint file with **a slide for each page** and text you can edit. You don't need PowerPoint to convert." }[o.office_fmt]);
  } else if (a === F.media) {
    P("Format", "media_fmt", ["MP4", "MP3", "WAV", "M4A"].map(v => [v, v]), [["GIF", "Moving picture"], ["MKV", "Video for media players"], ["WEBM", "Video for websites"], ["WMV", "Windows video"], ["FLAC", "Full-quality sound"], ["OGG", "Sound for games and websites"], ["WMA", "Windows sound"]].filter(k => F.mediaKinds.includes(k[0])), v => v === "WEBM" ? "WebM" : v);
    if (o.media_fmt === "GIF") {
      const one = filmOf(), len = v => v === "0" ? "Whole" : v + "\u202fs";
      if (one) { // a video of its own: only the lengths that fit it, and a strip to pick the part from
        const l = gifLengths(one.secs), few = l.length > 5 ? l.slice(0, 4) : l; if (l.length) L.push({ t: "seg", lab: "Length", key: "gif_len", value: gifPart(one).pick, items: few.map(v => [v, len(v)]), more: l.slice(few.length).map(v => [v, len(v)]), label: len });
        if (gifPart(one).pick !== "0") L.push({ t: "trim", key: "gif_from", f: one.f, pick: gifPart(one).pick });
      } else { L.push({ t: "text", lab: "Start at", key: "gif_from", hint: "0:00", ic: "clock" }); P("Length", "gif_len", ["2", "3", "5", "10"].map(v => [v, len(v)]), ["15", "20", "30"].map(v => [v, len(v)]), len); }
      P("Size", "gif_size", [["320", "Small"], ["480", "Medium"], ["640", "Large"]], [["800", "Extra large"]], v => ({ 800: "Extra large" })[v] || v);
    } else if (["MP4", "MKV", "WEBM", "WMV"].includes(o.media_fmt)) L.push({ t: "tog", key: "no_sound", s: "Remove sound", d: "The video comes out silent." });
    tip({ GIF: "**A moving picture** that repeats, without sound. Short and small keeps the file light.", MP4: "**Plays on anything.** Sound files can't become videos, so they're left out.", MKV: "**Keeps the quality** and holds nearly anything. Plays in VLC and on most TVs.", WEBM: "**Made for websites.** Small files, but slower to make.", OGG: "**Small, good sound** for games and websites.", WMV: "A video for **older Windows** programs.", MP3: "**Just the sound**, for any player.", WAV: "**Full-quality sound**, but big files.", M4A: "**Small, good sound.** Plays well on iPhones and Macs.", FLAC: "**Full-quality sound**, about half the size of WAV.", WMA: "Sound for **older Windows** programs." }[o.media_fmt]);
  } else if (a === F.unzip) {
    L.push({ t: "tog", key: "unzip_own", s: "Create a folder for these files", d: "Off puts them loose in the Save to folder." });
    tip("**Click a file** to preview it. Use the **×** to leave one out, then export the rest.");
  } else if (a === TEXT) {
    P("Format", "text_fmt", pairs("text")); scans();
    tip({ TXT: "**Just the words**, ready to paste anywhere.", HTML: "One page with the words and pictures in it, for **any browser**.", EPUB: "The words **flow to fit** the reader. Works with Kindle, Apple Books and Kobo." }[o.text_fmt]);
  }
  return L;
}
// ----- the part of a video that becomes a GIF
const FILM = { f: null, secs: 0, img: "", bad: "", asked: null }, GP = { f: null, key: "", imgs: [], at: 0, still: matchMedia("(prefers-reduced-motion: reduce)").matches && "calm" };
const VIDEO = /\.(mp4|mov|m4v|avi|wmv|mkv|webm|mpg|mpeg|3gp|3g2|mts|m2ts|ts|asf)$/i;
/** The one video a GIF is made of, once it has been looked through; null while there are more files, or it can't be read. */
function filmOf() {
  const f = S.action === F.media && S.opts.media_fmt === "GIF" && S.files.length === 1 && S.files[0].path; if (!f || !VIDEO.test(f)) return null;
  if (FILM.f === f) return FILM.bad || !(FILM.secs > 0) ? null : FILM; if (FILM.asked !== f) { FILM.asked = f; call("film", f); } return null;
}
hear("film", m => { if (FILM.asked !== m.f && m.f !== FILM.f) return; if (m.bad && FILM.f === m.f && FILM.secs) return; if (FILM.f && FILM.f !== m.f && S.opts.gif_from !== "0:00") opt("gif_from", "0:00"); /* (another video: from its start) */ Object.assign(FILM, { f: m.f, secs: m.secs || 0, img: m.img || "", bad: m.bad || "" }); GP.key = ""; const d = filmOf(); if (d) fixPart(d); optsPart(); layout(); preview(); });
/** The lengths that fit a video that long ("0": all of it), none if there's nothing to pick. */
const gifLengths = secs => { const l = ["2", "3", "5", "10", "15", "20", "30"].filter(v => v < secs - .25); return l.length && secs <= 30.25 ? [...l.slice(0, 4), "0", ...l.slice(4)] : l; };
const gifSecs = t => String(t || "0").split(":").reduce((a, v) => a * 60 + (parseFloat(v) || 0), 0), gifClock = t => Math.floor(t / 60) + ":" + (t % 60 < 10 ? "0" : "") + (Math.round(t % 60 * 10) / 10), mmss = t => Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0");
/** What goes into the GIF: from, len (seconds) and which length that is. */
function gifPart(d) { const l = gifLengths(d.secs), pick = l.includes(S.opts.gif_len) ? S.opts.gif_len : l.length && !l.includes("0") ? "5" : "0", len = +pick || Math.min(30, d.secs); return { pick, len, from: +pick ? Math.max(0, Math.min(gifSecs(S.opts.gif_from), d.secs - len)) : 0 }; }
/** The export reads the choices: they have to say what the strip shows. */
function fixPart(d) { const p = gifPart(d); if (p.pick !== S.opts.gif_len) opt("gif_len", p.pick); if (p.pick !== "0" && Math.abs(gifSecs(S.opts.gif_from) - p.from) > .04) opt("gif_from", gifClock(p.from)); }
/** The whole video as a strip, with a frame round the part that's used: drag it, or click where it should be. */
function trimmer() {
  const d = FILM, say = el("span"), mark = GP.mark = el("i"), part = el("div.part", mark), strip = el("div.strip", { tabIndex: 0, role: "slider", ariaLabel: tr("Part to use"), ariaValueMin: "0" }, el("img", { src: d.img, alt: "", draggable: false }), part); let from = 0, len = 5, room = 1;
  const put = t => { from = Math.round(Math.max(0, Math.min(room, t)) * 10) / 10; const w = `max(30px, ${len / d.secs * 100}%)`; part.style.width = w; part.style.left = `calc((100% - ${w}) * ${room > 0 ? from / room : 0})`; say.textContent = mmss(from) + " – " + mmss(from + len); strip.ariaValueMax = String(Math.round(room)); strip.ariaValueNow = String(from); strip.ariaValueText = say.textContent; };
  const save = () => { opt("gif_from", gifClock(from)); preview(); };
  strip.onpointerdown = e => {
    if (e.button || S.converting) return; const a = strip.getBoundingClientRect(), b = part.getBoundingClientRect(), run = a.width - b.width, inside = e.clientX >= b.left && e.clientX <= b.right, grab = inside ? e.clientX - b.left : b.width / 2, was = GP.still;
    const move = q => { mark.style.left = 0; put((q.clientX - a.left - grab) / run * room); call("film_part", d.f, from, 0); }; strip.setPointerCapture(e.pointerId); GP.still = true; strip.classList.add("held"); if (!inside) move(e); strip.onpointermove = move;
    strip.onpointerup = strip.onpointercancel = () => { strip.onpointermove = strip.onpointerup = strip.onpointercancel = null; strip.classList.remove("held"); GP.still = was === "calm" ? false : was; GP.key = ""; save(); };
  };
  strip.onkeydown = e => { const k = { ArrowLeft: -.5, ArrowDown: -.5, ArrowRight: .5, ArrowUp: .5, PageUp: 5, PageDown: -5, Home: -1e9, End: 1e9 }[e.key]; if (!k || S.converting) return; e.preventDefault(); e.stopPropagation(); put(from + k); saveSoon(); }; const saveSoon = later(250, save);
  optSets.gif_from = () => { if (strip.classList.contains("held") || !(d.secs > 0)) return; const p = gifPart(d); len = p.len; room = d.secs - len; put(p.from); };
  return el("div.opt.trim", el("div.lab", tr("Part to use"), say), strip);
}
/** The preview plays just the part that's picked, over and over. */
hear("film_part", m => {
  const d = filmOf(); if (!d || d.f !== m.f || !UI.well || !pvOn()) return;
  if (!m.len) { if ($(".strip.held")) showFilm(m); return; } GP.imgs = m.imgs.map(s => { const i = new Image(); i.src = s; return i; }); GP.at = 0; GP.fps = m.fps; GP.w = m.w; GP.h = m.h; showFilm(m); GP.run = (GP.run || 0) + 1; tickFilm(GP.run);
});
function showFilm(m) {
  const b = el("button.playb", { type: "button", onclick: () => { GP.still = !GP.still; b.sign(); if (GP.key !== partKey()) return preview(); tickFilm(GP.run = (GP.run || 0) + 1); } }); b.sign = () => { b.replaceChildren(icon(GP.still ? "play" : "pause")); b.ariaLabel = tr(GP.still ? "Play" : "Pause"); }; b.sign();
  GP.img = el("img", { src: m.imgs[0], alt: "" }); const pg = el("div.pg", { style: `--ar:${m.w / m.h}` }, GP.img), had = $(".pg.film", UI.well); pg.classList.add("film"); if (had) { had.replaceWith(pg); const o = $(".playb", UI.well); o && o.replaceWith(b); } else UI.well.replaceChildren(pg, b);
}
const partKey = () => { const d = filmOf(), p = d && gifPart(d); return d ? [d.f, p.from, p.len].join() : ""; };
function tickFilm(run) { const step = () => { if (run !== GP.run || GP.still || !GP.img || !GP.img.isConnected || S.converting) return; GP.at = (GP.at + 1) % GP.imgs.length; GP.img.src = GP.imgs[GP.at].src; if (GP.mark) GP.mark.style.left = GP.at / GP.imgs.length * 100 + "%"; setTimeout(step, 1000 / GP.fps); }; setTimeout(step, 1000 / GP.fps); }
/** A number that's typed: an exact size, or the most a file may be. */
function numBox(key, hint) {
  const send = later(200, () => { opt(key, f.input.value.trim()); preview(); }), f = field("", { value: S.opts[key], placeholder: tr(hint), ariaLabel: tr(hint), inputMode: "decimal", maxLength: 6, oninput: send });
  optSets[key] = v => { if (document.activeElement !== f.input) f.input.value = v; }; return f;
}
const typedSize = k => { if (k === "nums") return [numBox("img_w", "Width"), el("span.px", "×"), numBox("img_h", "Height"), narrow && el("span.px", "px")].filter(Boolean); const u = seg([["KB", "KB"], ["MB", "MB"]], S.opts.img_unit, v => { opt("img_unit", v); u.set(v); }); optSets.img_unit = u.set; return [numBox("img_own", "Size"), el("div.unit", u)]; }; // (in a box of its own: it never folds away)
let optKey = "", optSets = {}, tight = 0;
function optsPart() {
  if (isView()) return;
  if (S.action === F.media && S.files.length > 1 && S.opts.gif_len === "0") opt("gif_len", "5"); // (all of it is only for a video on its own)
  const L = optList(), key = JSON.stringify([L.map(x => x.t === "tip" ? 0 : x), W.lang, tight, narrow]);
  const px = el("span.px"), tipText = (L.find(x => x.t === "tip") || {}).s;
  if (key !== optKey) {
    optKey = key; optSets = {};
    UI.px = null;
    UI.optBody.replaceChildren(...L.map(x => {
      if (x.t === "trim") return trimmer();
      const pick = v => { opt(x.key, v); optsPart(); };
      if (x.t === "seg") {
        const p = tight ? pickBtn([...x.items.map(([v]) => [v, ""]), ...(x.more || [])], S.opts[x.key], pick, v => { const i = x.items.find(y => y[0] === v); return i ? i[1] : (x.label || (y => y))(v); })
          : seg(x.items, S.opts[x.key], pick, { more: x.more, moreLabel: x.label });
        optSets[x.key] = p.set;
        if (x.px) UI.px = px;
        // (narrow: the pixel line sits up beside the name, so the picker has the whole row)
        return el("div.opt" + (tight ? ".tight" : ""), el("div.lab", tr(x.lab), x.px && narrow && px), el("div.line" + (x.with ? ".nums" : ""), p, x.with ? typedSize(x.with) : x.px && !narrow && px));
      }
      if (x.t === "tog") { const s = sw(S.opts[x.key], () => pick(!S.opts[x.key])); optSets[x.key] = v => { s.classList.toggle("on", !!v); s.ariaChecked = !!v; }; return el("div.tog", s, el("div", { onclick: () => s.click() }, el("b", tr(x.s)), el("p", tr(x.d)))); }
      if (x.t === "bw") { const c = switchChip("Black & white", S.opts[x.key], () => pick(!S.opts[x.key]), true); optSets[x.key] = v => { c.classList.toggle("is-on", !!v); c.ariaChecked = !!v; }; c.classList.add("bw"); return c; }
      if (x.t === "nums" || x.t === "own") return el("div.opt.nolab", el("div.line.nums", typedSize(x.t)));
      if (x.t === "text") { const f = field(x.ic || "file_full", { value: S.opts[x.key], placeholder: tr(x.hint), oninput: later(200, () => opt(x.key, f.input.value)) }); optSets[x.key] = v => { if (document.activeElement !== f.input) f.input.value = v; }; return el("div.opt.full", el("div.lab", tr(x.lab)), el("div.line.grow", f)); }
      return el("div.tip");
    }));
  }
  const bw = $(".bw", UI.optBody); // Black & white shares the Size line, at its right end
  if (bw && bw.parentNode === UI.optBody) { if (narrow) { const at = bw.previousElementSibling; at.after(el("div.opt" + (tight ? ".tight" : ""), tight && el("div.lab", tr("Color")), el("div.line", bw))); } else bw.previousElementSibling.lastChild.append(bw); }
  for (const k in optSets) optSets[k](k === "gif_len" && filmOf() ? gifPart(FILM).pick : S.opts[k]);
  const t = $(".tip", UI.optBody); if (t) t.innerHTML = rich(tipText);
  if (UI.px) { const was = UI.px.textContent; UI.px.textContent = tr(S.pxLine); const s = was !== UI.px.textContent && !narrow && UI.px.parentNode && $(".seg", UI.px.parentNode); if (s && s.fit) s.fit(); }
  UI.prof.firstChild.textContent = S.profile || tr("Profiles"); UI.prof.classList.toggle("on", !!S.profile);
}

// ---------- Save to and Export
function buildRun() {
  const u = UI;
  u.openF = btn("Open folder", () => call("open_folder"), { cls: "link" });
  u.favs = el("div.row.favs");
  u.path = el("span.path.cut");
  const folder = el("div.box", icon("folder_full"), u.path, btn("Browse", () => call("folder")));
  u.name = el("input", { spellcheck: false, ariaLabel: tr("File name") }); u.ghost = el("span"); u.suf = el("span.suf");
  u.nameBox = el("label.box.namebox", icon("file_full"), el("span.fit", u.ghost, u.name), u.suf, icon("pencil"));
  u.nameBox.lastChild.classList.add("pen");
  const fit = () => { u.ghost.textContent = u.name.value || u.name.placeholder || " "; };
  u.name.fit = fit;
  u.name.oninput = () => { fit(); sendName(); }; const sendName = later(150, () => call("name", u.name.value));
  u.name.onblur = () => { sendName.stop(); call("name", u.name.value).then(() => { u.name.value = S.name.text; fit(); }); };
  u.name.onkeydown = e => e.key === "Enter" && u.name.blur();
  u.status = el("div"); u.say = el("div", { id: "say" }, u.status);
  u.print = el("button.btn.round", { id: "print", type: "button", tip: "Export & print", ariaLabel: tr("Export & print"), onclick: () => call("export", true) }, icon("print"), el("span", tr("Export & print")));
  u.goWords = [0, 1].map(i => el("span" + (i ? ".fill" : ""), icon("p_tray"), el("b", { style: "font:inherit" })));
  u.go = el("button.go", { type: "button", onclick: () => S.converting || call("export") }, u.goWords);
  u.run = el("section.card", { id: "run" }, el("div.head", el("h2.grow", { style: "font-size:16.67px" }, tr("Save to")), u.openF), u.favs, el("div.saves", folder, u.nameBox), u.say, el("div.gorow", u.print, u.go));
}
function runPart() {
  const u = UI, here = !S.folder, star = p => call("favorite", p, true);
  const same = (a, b) => a.toLowerCase() === b.toLowerCase(), isFav = S.favorites.some(f => same(f, S.folder));
  u.openF.disabled = !S.canOpen;
  u.favs.replaceChildren(el("button.chip" + (here ? ".on" : ""), { type: "button", onclick: () => call("folder", "") }, el("span", tr("Next to originals"))),
    ...S.favorites.map(f => el("button.chip" + (!here && same(f, S.folder) ? ".on" : ""), { type: "button", title: f, onclick: () => call("folder", f) }, icon("star_full"), el("span.cut", base(f)),
      el("span.x", { onclick: e => { e.stopPropagation(); call("favorite", f, false); }, ariaLabel: tr("Take off the favorites") }, icon("p_x")))),
    ...(S.favorites.length < F.maxFav ? [!here && !isFav ? el("button.chip", { type: "button", onclick: () => star(S.folder), tip: "Keep this folder one click away" }, icon("star"), el("span", tr("Add to favorites")))
      : el("button.chip", { type: "button", onclick: () => call("favorite"), tip: "Keep a folder one click away" }, icon("star"), S.favorites.length ? null : el("span", tr(narrow ? "Favorites" : "Pick a favorite folder")))] : []),
    S.recent.length ? el("button.chip.recbtn", { type: "button", onclick: e => recentMenu(e.currentTarget) }, icon("clock"), el("span", tr("Recent"))) : "");
  u.path.textContent = here ? tr("Next to originals") : S.folder; u.path.title = S.folder;
  u.path.classList.toggle("muted", false); u.path.style.color = S.folderOk ? "" : "var(--red)";
  if (document.activeElement !== u.name) u.name.value = S.name.text;
  u.name.placeholder = S.name.text ? "" : tr(S.name.hint); u.name.fit(); u.suf.textContent = S.name.text ? tr(S.name.suffix) : "";
}
function goPart() {
  const u = UI, w = tr({ [MERGE]: "Merge", [SPLIT]: "Split", [COMP]: "Compress" }[S.action] || "Export").toUpperCase();
  u.goWords.forEach(s => s.lastChild.textContent = w);
  u.go.classList.toggle("busy", S.converting && !(S.quick && S.quick.busy));
  u.go.style.setProperty("--p", 100 * S.progress + "%");
  u.print.hidden = !S.canPrint; u.print.disabled = S.converting;
  const st = S.status, on = st.kind !== "idle" && !!st.text;
  u.say.classList.toggle("on", on || !!S.log.length);
  if (on || S.log.length) u.status.replaceChildren(
    on && el("div.status" + (st.kind === "ok" ? ".ok" : st.kind === "bad" ? ".bad" : ""), { onclick: () => st.kind === "ok" && call("open_folder") },
      st.kind === "busy" ? el("span.spin") : icon(st.kind === "ok" ? "tick" : st.kind === "bad" ? "alert" : "info"), ...(st.home ? [el("span", st.home[0]), icon("folder_full"), el("span.cut.home", { title: st.home[1] }, st.home[1])] : [el("span.cut", tr(st.text))])) || "",
    S.log.length ? el("div.log", S.log.join("\n")) : "");
  homeFit();
}
/** "Saved to", then the whole folder if it fits, else just its own name (by design). */
function homeFit() {
  const h = $(".home", UI.status), v = S.status && S.status.home; if (!h || !v) return;
  h.textContent = v[1]; if (h.scrollWidth > h.clientWidth) h.textContent = v[2];
}
function recentMenu(from) {
  menu(from, [...S.recent.map(r => ({ text: r.name, d: r.when, tag: kindTag(r), end: ["folder", "Show in folder", () => call("show_recent", r.path)], go: () => openRecent(r.path) })), { line: 1 }, { text: "Clear the list", ic: "trash", go: () => S.recent.forEach(r => call("forget_recent", r.path)) }]);
}
const kindTag = r => r.dir || !r.ext ? el("span.type.bare", icon(r.dir ? "folder_full" : "file_full")) : el("span.type", r.ext);
const openRecent = p => call("open_recent", p).then(v => v && (v.view ? openInViewer(v.view) : v.peek && peekPanel(v.peek)));
hear("open_recent", m => openRecent(m.path));

// ---------- the right side: the preview, or the recent exports while there are no files
const PV = { page: 0, n: 0, file: null };
function buildSide() {
  const u = UI;
  u.pvName = el("span.muted.small.cut"); u.well = el("div.well"); u.pvInfo = el("div.small", { id: "pvinfo", style: "color:var(--sub)" });
  u.pvL = btn("", () => turn(-1), { ic: "prev", tip: "Previous page" }); u.pvR = btn("", () => turn(1), { ic: "next", tip: "Next page" });
  u.pvMid = el("div.mid"); u.crop = btn("Crop", cropPanel, { ic: "crop", tip: "Keep only part of this picture" });
  u.well.addEventListener("wheel", e => { if (PV.count > 1) { PV.wheel = (PV.wheel || 0) + e.deltaY; if (Math.abs(PV.wheel) >= 60) { turn(PV.wheel > 0 ? 1 : -1); PV.wheel = 0; } } }, { passive: true });
  u.pv = el("section.card", el("div.head", el("h2.grow", tr("Preview")), u.pvName), u.well, el("div.pager", u.pvPill = el("div.pill", u.pvL, u.pvMid, u.pvR), u.crop), u.pvInfo);
  u.recents = el("div.recents"); u.recClear = el("button.chip", { type: "button", onclick: () => S.recent.forEach(r => call("forget_recent", r.path)) }, el("span", tr("Clear")));
  u.recent = el("section.card", el("div.head", el("h2.grow", tr("Recent exports")), u.recClear), u.recents);
  u.split = el("div", { id: "split" }); u.split.onpointerdown = splitDrag; u.split.ondblclick = () => { call("set", "split", 0); S.set.split = 0; layout(); };
  u.side = el("div", { id: "side", style: "position:relative" }, u.pv, u.recent, u.split);
  pvSize.observe(u.well);
}
function turn(d) { const p = clamp(PV.page + d, 0, (PV.count || 1) - 1); if (p !== PV.page) { PV.page = p; preview(); } }
let pvBusy = false, pvAgain = false;
const pvSize = new ResizeObserver(later(160, () => preview()));
const pvOn = () => !isView() && !S.quick && S.set && S.set.preview && S.files.length > 0;
/** Ask for the picture; while one is being made, only the newest wish is kept. */
async function preview() {
  if (!pvOn()) return;
  if (filmOf() && !S.converting) { const p = gifPart(FILM), k = partKey(); fixPart(FILM); if (GP.key === k && $(".pg.film", UI.well)) return; GP.key = k; UI.pvName.textContent = base(FILM.f); UI.pvMid.textContent = UI.pvInfo.textContent = ""; UI.pvPill.classList.add("one"); UI.crop.hidden = true; call("film_part", FILM.f, p.from, p.len); return; } GP.key = "";
  if (pvBusy) { pvAgain = true; return; }
  const b = UI.well.getBoundingClientRect(), k = devicePixelRatio;
  if (b.width < 40) return;
  pvBusy = true;
  const r = await call("preview", PV.page, Math.floor((b.width - 28) * k), Math.floor((b.height - 28) * k));
  pvBusy = false;
  if (pvAgain) { pvAgain = false; if (r && r.img) drawPreview(r); return preview(); }
  drawPreview(r || {});
}
function drawPreview(r) {
  const u = UI;
  u.pvName.textContent = r.name || "";
  PV.count = r.count || 0; if (r.img) PV.page = r.page;
  if (r.img) {
    const im = new Image(); im.src = r.img; im.alt = "";
    im.decode().catch(() => 0).then(() => u.well.replaceChildren(el("div.pg" + (r.paper ? ".paper" : ""), { style: `--ar:${r.w / r.h}` }, im)));
  } else u.well.replaceChildren(el("div.none", el("div.ico", icon(r.wait ? "clock" : r.icon ? "nav:" + F.media : "eye")), el("b", tr(r.msg || "Nothing to preview yet")), el("span", cap(tr(r.sub || ""))), r.office && el("div", btn("Preview with Office", () => { call("preview_office"); preview(); }))));
  u.pvL.disabled = !r.img || PV.page === 0; u.pvR.disabled = !r.img || PV.page >= PV.count - 1;
  u.pvMid.textContent = r.img ? tr(PV.count > 1 ? `Page ${PV.page + 1} of ${PV.count}` : "1 page") : "";
  if (r.crop && PV.count < 2) u.pvMid.textContent = "";
  u.pvPill.classList.toggle("one", PV.count < 2); // (one page: no arrows, just the words)
  u.crop.hidden = !r.crop; u.crop.classList.toggle("on", !!r.cropped);
  u.pvInfo.textContent = tr(r.info || "");
}
function sidePart() {
  const empty = UI.files.classList.contains("empty"), u = UI, on = S.set.preview;
  u.pv.hidden = empty || !on; u.recent.hidden = !empty;
  u.tools.classList.toggle("nopv", !empty && !on);
  u.pvSwitch.classList.toggle("is-on", on); u.pvSwitch.ariaChecked = on;
  u.recClear.hidden = !S.recent.length;
  if (empty) u.recents.replaceChildren(...(S.recent.length ? S.recent.map(r => el("div.rec", { onclick: () => openRecent(r.path), title: r.path }, kindTag(r), el("div.grow", el("div.cut.n", r.name), el("div.w.cut", tr(r.when) + "  ·  " + r.in)),
    el("button.btn.round", { type: "button", tip: "Show in folder", onclick: e => { e.stopPropagation(); call("show_recent", r.path); } }, icon("folder")))) : [el("p.muted", { style: "margin:4px 8px" }, tr("Your exports will show up here."))]));
}

// ---------- fitting the window: one column on the right when it's small
const sizeWatch = new ResizeObserver(() => layout());
let narrow = false, wasNarrow = false;
function layout() {
  const w = UI.main.clientWidth, h = UI.main.clientHeight;
  if (!w) return;
  narrow = w < (narrow ? 1000 : 955) || h < (narrow ? 890 : 850);
  UI.tools.classList.toggle("narrow", narrow); UI.view.classList.toggle("narrow", w < 1080);
  UI.opts.classList.toggle("wide-opts", !narrow);
  const room = w - 32 - 14, set = S.set && S.set.split;
  if (!narrow) {
    const auto = Math.round(clamp(room - 690, 330, room / 2));
    const b = clamp(set || auto, 330, Math.max(330, room - 560));
    UI.tools.style.setProperty("--a", room - b + "px"); UI.tools.style.setProperty("--b", b + "px");
    PV.auto = auto; PV.b = b;
  }
  if (narrow !== wasNarrow) { wasNarrow = narrow; runPart(); optsPart(); }
  // no recent exports (or, in the small layout, no room for them over the options): no card
  UI.tools.classList.toggle("norecent", !S.recent.length);
  if (narrow && S.recent.length && !S.files.length && UI.side.clientHeight < 130) UI.tools.classList.add("norecent");
  UI.tools.classList.toggle("wide-run", !narrow && UI.run.clientWidth >= 740); homeFit(); // (a very wide window)
  UI.head.fit();
  UI.strip.hidden = false; // (when the list needs the room, files can still be dropped anywhere)
  if (S.files.length > 1 && UI.list.scrollHeight > UI.list.clientHeight + 2) UI.strip.hidden = true;
  const fh = UI.fileHead; fh.classList.remove("few", "least"); const tooFew = () => UI.count.scrollWidth > UI.count.clientWidth || UI.count.parentNode.scrollWidth > UI.count.parentNode.clientWidth + 1 || fh.scrollWidth > fh.clientWidth;
  if (tooFew()) { fh.classList.add("few"); if (tooFew()) fh.classList.add("least"); }
  fitOpts();
}
/** The options turn into drop-downs when the column is too short for them. */
function fitOpts() {
  if (!narrow && !isView() && !S.quick) { lineNames(UI.optBody, ".lab", 76); for (const s of $$(".seg", UI.optBody)) if (s.fit) s.fit(); } // (longer names leave the pickers less room)
  if (isView() || S.quick) return;
  const over = () => narrow && UI.opts.scrollHeight > UI.opts.clientHeight + 1;
  if (tight) { tight = 0; optsPart(); }
  if (over() && (S.action === IMG || filmOf())) { tight = 1; optsPart(); }
}
function splitDrag(e) {
  if (e.button) return;
  const x0 = e.clientX, b0 = PV.b, room = UI.main.clientWidth - 46, t = e.currentTarget;
  t.setPointerCapture(e.pointerId); document.body.classList.add("splitting");
  t.onpointermove = m => {
    let b = b0 + x0 - m.clientX;
    for (const s of [PV.auto, room / 3, room / 2]) if (Math.abs(b - s) < 14) b = s;
    S.set.split = Math.round(Math.abs(b - PV.auto) < 2 ? 0 : b); layout();
  };
  t.onpointerup = () => { t.onpointermove = t.onpointerup = null; document.body.classList.remove("splitting"); call("set", "split", S.set.split); };
}

// ---------- the logo's menu
function wordPart() {
  const k = wordKey(), own = S.set.app_colors && F.appColors[k];
  UI.word.innerHTML = `${esc(k)}<i>convert</i>`;
  UI.brand.style.setProperty("--c", own ? own[S.dark ? 1 : 0] : "var(--accent)"); UI.word.lastChild.style.color = own ? "var(--c)" : "";
  UI.word.style.fontSize = ""; const over = UI.word.scrollWidth / 137; if (over > 1) UI.word.style.fontSize = 24 / over + "px"; // (one size for all; only webpconvert is a touch smaller)
}
function brandMenu() {
  const favs = S.set.fav_brands, list = [...favs.map(k => F.brands.find(b => b[0] === k)), null, ...F.brands.filter(b => !favs.includes(b[0]))], now = wordKey();
  pop(UI.brand, el("div", { style: "min-width:218px" }, list.map(b => b ? el("div.brandrow" + (b[0] === now ? ".on" : ""), { style: S.set.app_colors ? `--c:${F.appColors[b[0]][S.dark ? 1 : 0]}` : "", tip: b[2], onclick: () => { shut(); if (S.quick) call("quick_close"); call("brand", b[0]); } },
    el("span.leaf", b[1]), el("b", { html: `${b[0]}<i>convert</i>` }), el("span.end.row", b[0] === now && icon("tick"), el("span.st" + (favs.includes(b[0]) ? ".on" : ""), { ariaLabel: tr("Keep at the top"), onclick: e => { e.stopPropagation(); call("brand_star", b[0]).then(() => { shut(); brandMenu(); }); } }, icon(favs.includes(b[0]) ? "star_full" : "star")))) : favs.length ? el("hr") : null)));
}

// ---------- drawing: only the parts that what changed touches
const NEEDS = [
  [["T", "dark"], () => { theme(S.T, S.dark); UI.darkSw.classList.toggle("on", S.dark); UI.darkSw.ariaChecked = S.dark; }],
  [["action", "opts", "set", "dark"], wordPart],
  [["action", "quick", "docs"], () => showPage()],
  [["files", "sel", "opening", "action", "anyFile"], filesPart],
  [["set", "recent", "files", "opening"], sidePart],
  [["action", "opts", "picsOnly", "dpiUsed", "zipKinds", "pxLine", "profile", "profiles", "T", "files"], optsPart],
  [["folder", "folderOk", "favorites", "name", "canOpen", "recent"], runPart],
  [["converting", "progress", "status", "log", "canPrint", "action", "quick"], goPart],
  [["quick", "converting", "progress"], () => quickPart()],
  [["update"], () => { UI.upd.hidden = !S.update; }],
  [["updateCheck"], () => UI.updCheck && UI.updCheck()],
  [["updateNote"], () => UI.updNote && (UI.updNote.textContent = tr(S.updateNote))],
  [["docs", "dark"], () => viewPart()],
  [["action", "opts", "files", "opening", "set", "canPrint", "log", "status", "favorites", "recent"], () => layout()],
];
const PV_KEYS = ["files", "sel", "action", "opts", "converting", "set", "quick"];
function render(changed) {
  const hit = k => changed.includes(k);
  if (hit("sel") || hit("files")) { const f = S.sel[0] || (S.files[0] || {}).path; if (f !== PV.file) { PV.file = f; PV.page = 0; } }
  for (const [keys, fn] of NEEDS) if (keys.some(hit)) fn();
  if (PV_KEYS.some(hit)) preview();
}
function showPage() {
  const q = !!S.quick, v = isView() && !q, nav = F.nav.find(n => n[0] === S.action);
  UI.quick.hidden = !q; UI.view.hidden = !v; UI.tools.hidden = q || v;
  UI.links.forEach((a, i) => a.classList.toggle("on", !q && F.nav[i][0] === S.action));
  UI.head.set(nav[2], nav[3]); UI.vhead.set(nav[2], nav[3]);
  if (v && !UI.wasView) enterView();
  UI.wasView = v;
}

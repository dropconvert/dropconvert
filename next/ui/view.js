// The PDF viewer: tabs, pages, reading, and everything that can be put on or done to a page.
// Places are in "shown" points: 72 to an inch, on the page as it's turned on screen.
"use strict";
const V = { shown: [], cur: null, tool: null, left: null, toc: false, q: "", hits: [], hit: -1, panes: new Map() };
const UNIT = 120 / 72, ZOOMS = [25, 50, 75, 100, 125, 150, 200, 300, 400], MARGIN = 18, GAPY = 16;
const SIZES = [8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32, 40, 48, 60, 72];
const INKS = ["#111111", "#1d4ed8", "#dc2626"], HILITES = ["#ffe066", "#a7e8a0", "#9fd0ff", "#ffb3c7"];
const doc = id => (S.docs || []).find(d => d.id === id), curDoc = () => doc(V.cur), pane = () => V.panes.get(V.cur);
const vs = k => S.set["view_" + k], vset = (k, v) => { S.set["view_" + k] = v; call("set", "view_" + k, v); };
/** Ask the program about the PDF being worked on; what it says back shows under the page. */
function vcall(m, ...a) { return dcall(V.cur, m, ...a); }
async function dcall(id, m, ...a) {
  const r = await call("v:" + m, id, ...a);
  if (r && r.say) say(r.say);
  const p = V.panes.get(id);
  if (p && r && Array.isArray(r.sel)) { p.sel = new Set(r.sel); p.cur = r.cur; thumbsPart(); }
  if (p && r && r.at != null) p.goto(r.at);
  return r;
}
let sayT;
function say(text, stay) { if (!UI.vnote) return; UI.vnote.textContent = tr(text); if (text && UI.vnote.scrollWidth > UI.vnote.clientWidth + 1) { UI.vnote.textContent = ""; toast(text); } clearTimeout(sayT); if (!stay) sayT = setTimeout(() => UI.vnote.textContent = "", 5000); }

// ---------- the frame
function buildView() {
  const u = UI, T = (k, text, ic, tip) => { const b = btn(text, () => setTool(k), { ic, tip }); u.vt[k] = b; return b; };
  V.panes.clear(); u.vt = {};
  u.vhead = head();
  u.thumbs = el("div.thumbs", { onpointerdown: holdThumb }); u.toc = el("div.toc", { hidden: true });
  u.tocBtn = btn("", () => { V.toc = !V.toc; thumbsPart(true); }, { ic: "bookmark", tip: "Bookmarks: the PDF's own contents" });
  u.leftT = el("h2.grow"); u.left = el("section.card", { id: "left" }, el("div.head.lh", u.leftT, u.tocBtn), u.thumbs, u.toc);
  u.tabs = el("div.tabs"); u.tabs.addEventListener("wheel", e => { u.tabs.scrollLeft += e.deltaY; }, { passive: true });
  u.vname = el("b.cut"); u.vmeta = el("span.muted.small", { style: "white-space:nowrap" });
  u.leftBtn = btn("", () => { V.left = u.left.hidden; vlayout(); }, { ic: "pages", tip: "Show or hide the pages" });
  u.undo = btn("", () => vdo("undo"), { ic: "undo", tip: "Undo  (Ctrl+Z)" }); u.redo = btn("", () => vdo("redo"), { ic: "redo", tip: "Redo  (Ctrl+Y)" });
  u.cnt = el("span.cnt"); u.prevHit = btn("", () => nextHit(-1), { ic: "p_up", tip: "Previous match  (Shift+Enter)" }); u.nextHit = btn("", () => nextHit(1), { ic: "p_down", tip: "Next match  (Enter)" });
  const findSoon = later(180, () => find(u.find.input.value));
  u.find = field("search", { placeholder: tr("Find"), oninput: () => { u.find.parentNode.classList.toggle("finding", !!u.find.input.value); findSoon(); }, onkeydown: e => { if (e.key === "Enter") { nextHit(e.shiftKey ? -1 : 1); e.stopPropagation(); } else if (e.key === "Escape") { u.find.input.value = ""; u.find.parentNode.classList.remove("finding"); find(""); u.find.input.blur(); } } }, u.cnt, u.prevHit, u.nextHit);
  u.zoom = el("button.btn", { id: "zoom", type: "button", onclick: () => { const p = pane(); p && menu(u.zoom, [["width", "Fit width"], ["page", "Fit page"], ...ZOOMS.map(z => [z, z + "%"])].map(([v, t]) => ({ text: t, on: p.zoom === v, go: () => p.setZoom(v) }))); } }, el("span"), icon("chev"));
  u.panes = el("div.panes");
  u.vpage = el("input", { ariaLabel: tr("Page"), onkeydown: e => { if (e.key === "Enter") { const p = pane(), n = parseInt(u.vpage.value); if (p && n) p.goto(clamp(n, 1, curDoc().pages.length) - 1); u.vpage.blur(); e.stopPropagation(); } }, onfocus: () => u.vpage.select() }); u.vof = el("span");
  u.vL = btn("", () => { const p = pane(); p && p.step(-1); }, { ic: "prev", tip: "Previous page" }); u.vR = btn("", () => { const p = pane(); p && p.step(1); }, { ic: "next", tip: "Next page" });
  u.vnote = el("span.note.cut", { role: "status" }); u.vdark = btn("", () => { vset("dark_pages", !vs("dark_pages")); viewPart(); }, { ic: "moon", tip: "Dark pages" });
  u.vtwo = btn("", () => setTwo(!vs("two")), { ic: "two", tip: "Two pages side by side" }); u.vfull = btn("", () => setFull(true), { ic: "full", tip: "Full screen  (F11)" });
  u.vwork = el("div", { style: "display:contents" }, el("div.vbar", u.leftBtn, u.undo, u.redo, u.find, btn("", () => stepZoom(-1), { ic: "minus", tip: "Zoom out  (Ctrl+-)" }), u.zoom, btn("", () => stepZoom(1), { ic: "plus", tip: "Zoom in  (Ctrl++)" })),
    u.panes, el("div.vfoot", el("div.pill", u.vL, el("div.row", { style: "gap:6px;white-space:nowrap" }, el("span", tr("Page")), u.vpage, u.vof), u.vR), u.vnote, u.vdark, u.vtwo, u.vfull));
  u.read = el("div.read", el("div.pill", u.rL = btn("", () => pane().step(-1), { ic: "prev", tip: "Previous page" }), u.rN = el("span"), u.rR = btn("", () => pane().step(1), { ic: "next", tip: "Next page" })), btn("", () => setFull(false), { ic: "unfull", tip: "Leave full screen  (Esc)" }));
  u.lock = el("div.lock");
  u.mid = el("section.card", { id: "mid" }, el("div.vhead", u.vname, u.vmeta), el("div.row", { style: "margin-top:8px" }, u.tabs, btn("", () => call("v:browse"), { ic: "plus", tip: "Open another PDF  (Ctrl+O)" })), u.vwork, u.lock);
  u.vdrop = el("div.drop.big", { style: "grid-area:mid", onclick: () => call("v:browse") }, el("i", icon("p_tray")), el("b", tr("Drop a PDF here")), el("span", tr("to read it, fill it in or sign it")));
  u.vrec = el("section.card", { style: "grid-area:tools" });
  u.vopt = el("div.vopt", { hidden: true }); u.vsigns = el("div", { hidden: true }); u.vsignBox = el("div", { hidden: true, style: "margin-top:10px" }, el("div.lab", { style: "margin-bottom:6px" }, tr("Your signatures")), u.vsigns);
  const P = (text, ic, fn, tip) => btn(text, fn, { ic, tip });
  u.vtools = el("section.card", { id: "vtools" }, el("div.vscroll", el("h3", tr("Fill and sign")),
    el("div.g2", T("text", "Text", "text", "Type anywhere on the page"), T("draw", "Draw", "draw", "Draw lines, arrows and boxes, circle words, or tick"), T("mark", "Highlight", "marker", "Highlight, underline or strike out words"),
      P("Sign", "sign", () => signPanel(png => placeSign(png)), "Add your signature"), T("note", "Note", "note", "Put a sticky note on the page"), T("redact", "Redact", "redact", "Black out part of a page: drag over it. Saving removes what's under it for good")),
    u.vopt, u.vsignBox,
    el("h3", tr("Pages")), el("div.g3", u.rot = P("Rotate", "rotate", rotate), u.del = P("Delete", "trash", () => removeThing()), P("Blank", "blank", () => vdo("blank"), "Put in an empty page after this one"),
      P("Duplicate", "copy", () => vdo("duplicate"), "Copy the chosen pages, right after them"), u.vt.crop = P("Crop", "crop", cropMenu, "Trim the margins, or keep just part of the page"), u.num = P("Numbers", "numbers", numbersPop, "Put page numbers on every page"),
      P("Insert", "insert", () => putPages(false), "Put in pages from another PDF, after this one"), P("Replace", "replace", () => putPages(true), "Swap this page for the pages of another PDF"), P("Extract", "p_open", () => { const p = pane(); vcall("extract", [...p.sel], p.cur); }, "Save the chosen pages as a new PDF")),
    el("h3", tr("Document")), el("div.g2", T("edit", "Edit text", "edit", "Change the PDF's own words: click a line"), P("Read scan", "scan", () => vcall("read_scan"), "Find the words on scanned pages, so you can search and copy them"), u.pw = P("Password", "lock", passwordPop, "Lock the saved copy with a password"), P("Print", "print", () => printPanel(), "Print  (Ctrl+P)"))),
    el("div", { style: "margin:12px 0 10px;display:grid" }, u.save = btn("Save as…", () => saveDoc(V.cur), { tip: "Save a copy with your changes  (Ctrl+S)" })),
    el("button.go", { type: "button", style: "flex:none", onclick: e => convertMenu(e.currentTarget) }, el("span", icon("p_tray"), el("b", { style: "font:inherit" }, tr("Export").toUpperCase()))));
  u.view = el("div.page", { id: "view", hidden: true }, u.vhead, u.left, u.mid, u.vdrop, u.vrec, u.vtools);
}

// ---------- opening and closing
async function enterView() {
  const pdfs = S.files.filter(f => f.ext === "PDF").map(f => f.path), have = S.docs.map(d => d.path.toLowerCase());
  const fresh = pdfs.filter(p => !have.includes(p.toLowerCase()));
  if (fresh.length) {
    const first = S.sel.find(p => fresh.includes(p)) || fresh[0];
    await call("v:open", [...fresh.filter(p => p !== first), first]).then(r => r && r.id && showDoc(r.id));
  }
  else { const g = (S.given || []).filter(p => !have.includes(p.toLowerCase())), p = S.sel.find(x => g.includes(x)) || g[0]; if (p) await call("v:open", [p]).then(r => r && r.id && showDoc(r.id)); } // (a photo opened with the app, from Explorer: as a page)
  viewPart();
}
async function openInViewer(path) {
  UI.wasView = true; // (just this one, not the whole list)
  if (!isView()) { S.action = F.view; showPage(); call("tool", F.view); }
  const r = await call("v:open", [path]);
  if (r && r.id) showDoc(r.id);
  return !!(r && r.id);
}
function showDoc(id) { V.shown = [id]; focusDoc(id); }
function focusDoc(id) {
  if (V.cur !== id) { endEdit(); unpick(); V.cur = id; V.hits = []; V.hit = -1; if (UI.find) { UI.find.input.value = ""; UI.cnt.textContent = ""; } }
  viewPart(); const p = pane(); p && p.el.focus({ preventScroll: true });
}
hear("v_open", async m => { await ready; if (m.id) { UI.wasView = true; if (!isView()) { S.action = F.view; showPage(); } showDoc(m.id); } });
hear("v_say", m => { if (m.id === V.cur) { say(m.say); const p = pane(); if (m.sel) { p.sel = new Set(m.sel); p.cur = m.at; } if (m.at != null) p.goto(m.at); thumbsPart(); } });
hear("printing", m => say(m.text, true));
hear("printed", m => { if (m.err) ask("Couldn't print", m.err, "error"); else say(`Sent to ${m.printer}`); V.panes.forEach(p => p.draw()); });
/** Click a tab: show it, beside the one there (two at most). Click the one in use: put it away again. */
function clickTab(id) {
  if (!V.shown.includes(id)) { if (V.shown.length > 1) V.shown = [V.cur]; if (!doc(id).locked && !curDoc().locked) V.shown.push(id); else V.shown = [id]; }
  else if (id === V.cur && V.shown.length === 2) { V.shown = V.shown.filter(x => x !== id); id = V.shown[0]; }
  V.shown.sort((a, b) => S.docs.findIndex(d => d.id === a) - S.docs.findIndex(d => d.id === b));
  focusDoc(id);
}
const savers = new Map();
hear("v_saved", m => { m.say && say(m.say); const ok = savers.get(m.id); savers.delete(m.id); ok && ok(m.ok); });
async function saveDoc(id) { await endEdit(); const p = new Promise(ok => savers.set(id, ok)); const r = await dcall(id, "save"); if (r && r.no) { savers.delete(id); return false; } return p; }
async function mayLeave(id) {
  await endEdit();
  const d = doc(id);
  if (!d || !d.dirty) return true;
  const a = await ask("Save your changes?", `To ${d.name}. If you don't, your edits are lost.`, "ask", [["Don't save", "no", "link"], ["Cancel", null, ""], ["Save", "yes", "primary"]]);
  return a === "no" || a === "yes" && await saveDoc(id);
}
async function closeTab(id) {
  if (!await mayLeave(id)) return;
  const i = S.docs.findIndex(d => d.id === id);
  await call("v:close", id);
  V.panes.delete(id); V.shown = V.shown.filter(x => x !== id);
  if (V.cur === id) { const n = doc(V.shown[0]) || S.docs[i] || S.docs[i - 1]; V.cur = n ? n.id : null; if (n && !V.shown.length) V.shown = [n.id]; }
  viewPart();
}
async function leaveAll() { for (const d of [...(S.docs || [])]) if (d.dirty) { if (!isView()) pickTool(F.view); showDoc(d.id); if (!await mayLeave(d.id)) return false; } return true; }

// ---------- bringing the screen up to date
let recKey = "";
function viewPart() {
  const u = UI, ds = S.docs || [];
  if (!isView()) return;
  V.shown = V.shown.filter(doc);
  if (!doc(V.cur)) V.cur = V.shown[0] || (ds.length ? ds[ds.length - 1].id : null);
  if (V.cur && !V.shown.includes(V.cur)) V.shown = [V.cur];
  const d = curDoc(), none = !d;
  u.view.classList.toggle("none-open", none);
  u.mid.hidden = none; u.vtools.hidden = none; u.vdrop.hidden = !none; if (!none) u.vrec.hidden = true; u.vhead.set("View or edit a PDF", "[[Read]] [[Fill in]] [[Sign]] [[Tidy pages]]");
  if (none) {
    u.left.hidden = true;
    call("v:recent").then(rs => { const k = JSON.stringify([rs, W.lang]); if (k === recKey && u.vrec.firstChild) { u.vrec.hidden = !rs.length || !!curDoc(); return; } recKey = k; u.view.classList.toggle("norecent", !rs.length); u.vrec.hidden = !rs.length; u.vrec.replaceChildren(el("div.head", el("h2.grow", tr("Recent PDFs"))), el("div.recents", rs.length ? rs.map(r => el("div.rec", { title: r.path, onclick: () => openInViewer(r.path) }, icon("file_full"), el("div.grow", el("div.cut", r.name), el("div.w.cut", r.in)))) : el("p.muted", { style: "margin:4px 8px" }, tr("PDFs you open will show up here.")))); });
    return;
  }
  u.tabs.replaceChildren(...ds.map(x => el("div.tab" + (x.id === V.cur ? ".on" : V.shown.includes(x.id) ? ".also" : ""), { title: x.path, onclick: () => clickTab(x.id), onauxclick: e => e.button === 1 && closeTab(x.id) }, x.locked ? icon("lock") : x.dirty && el("span.edited"), el("span.cut", x.name), el("button.xb", { type: "button", ariaLabel: tr("Close"), onclick: e => { e.stopPropagation(); closeTab(x.id); } }, icon("p_x")))));
  u.vname.textContent = d.name;
  u.vmeta.textContent = d.locked ? "" : [one(d.pages.length, "page"), d.form && "form to fill in", d.dirty && "unsaved changes"].filter(Boolean).map(tr).join("  ·  ");
  u.vwork.style.display = d.locked ? "none" : "contents"; u.lock.hidden = !d.locked;
  u.vtools.inert = d.locked; u.vtools.style.opacity = d.locked ? .45 : "";
  if (d.locked) { if (u.lock.doc !== d.id) lockForm(d); u.left.hidden = true; u.view.classList.add("noleft"); return; }
  u.lock.doc = null;
  if (V.full && V.fullP.id !== d.id) setFull(false); // (another PDF was opened from outside)
  for (const id of V.shown) if (!V.panes.has(id)) V.panes.set(id, new Pane(id));
  const els = V.shown.filter(id => !doc(id).locked).map(id => V.panes.get(id).el);
  if (els.length !== u.panes.children.length || els.some((e, i) => u.panes.children[i] !== e)) { const at = V.shown.map(id => V.panes.get(id)).map(p => [p, p.top]); u.panes.replaceChildren(...els); at.forEach(([p, t]) => { p.el.scrollTop = t; }); }
  V.shown.forEach(id => { const p = V.panes.get(id); p.el.classList.toggle("ring", V.shown.length > 1 && id === V.cur); p.el.classList.toggle("inv", !!vs("dark_pages")); p.update(); });
  const dk = !!vs("dark_pages"); u.vdark.classList.toggle("on", dk); u.vdark.ariaPressed = dk; u.vtwo.classList.toggle("on", !!vs("two")); u.vtwo.ariaPressed = !!vs("two"); u.vtwo.disabled = d.pages.length < 2;
  vlayout(); barPart(); thumbsPart(); optionsPart();
}
function vlayout() {
  const w = UI.main.clientWidth;
  UI.left.hidden = !(V.left == null ? w >= 960 && V.shown.length < 2 || w >= 1250 : V.left) || !curDoc() || curDoc().locked;
  UI.view.classList.toggle("noleft", UI.left.hidden);
  $$(".g2,.g3", UI.vtools).forEach(fitGrid);
}
function barPart() {
  turnPop();
  const d = curDoc(), p = pane(), u = UI; if (!d || !p || d.locked) return;
  const n = d.pages.length, k = p.sel.size, what = tr(k > 1 ? `the ${k} selected pages` : "this page");
  u.undo.disabled = !d.undo; u.redo.disabled = !d.redo;
  if (document.activeElement !== u.vpage) u.vpage.value = p.cur + 1;
  u.vof.textContent = tr(`of ${n}`); u.vL.disabled = u.rL.disabled = p.row(p.cur) <= 0; u.vR.disabled = u.rR.disabled = p.row(p.cur) >= p.row(n - 1); u.rN.textContent = tr(`${p.two && p.cur + 1 < n ? (p.row(p.cur) * 2 + 1) + "–" + (p.row(p.cur) * 2 + 2) : p.cur + 1} of ${n}`);
  u.zoom.firstChild.textContent = tr({ width: "Fit width", page: "Fit page" }[p.zoom] || Math.round(p.s / UNIT * 100) + "%");
  u.rot.dataset.tip = `Rotate ${what}  (Ctrl+R)`; u.del.dataset.tip = `Delete ${V.pick ? tr("what's selected") : what}  (Del)`;
  u.num.classList.toggle("on", !!d.numbers); u.pw.classList.toggle("on", d.pw); u.save.classList.toggle("blue", d.dirty || d.photo);
  u.prevHit.hidden = u.nextHit.hidden = V.hits.length < 2;
}
function lockForm(d) {
  const f = field("lock", { type: "password", placeholder: tr("Password") }), why = el("p.small", { style: "color:var(--red);min-height:22px;margin-top:8px" });
  const go = async () => { const r = await dcall(d.id, "unlock", f.input.value); if (r && r.ok === false) { why.textContent = tr("That password didn't work. Try again."); f.input.select(); } };
  f.input.onkeydown = e => e.key === "Enter" && go();
  UI.lock.doc = d.id; UI.lock.replaceChildren(el("div.in", el("div.ico", icon("lock")), el("b", tr(`${d.name} is locked`)), el("div.row", (f.classList.add("grow"), f), btn("Unlock", go, { cls: "blue" })), why)); f.input.focus();
}

// ---------- the pages on the left
function thumbsPart(force) {
  const d = curDoc(), p = pane(), u = UI; if (!d || d.locked || !p || u.left.hidden && !force) return;
  u.tocBtn.hidden = !d.toc.length; const toc = V.toc && d.toc.length > 0;
  u.tocBtn.classList.toggle("on", toc); u.leftT.textContent = tr(toc ? "Contents" : "Pages"); u.toc.hidden = !toc; u.thumbs.hidden = toc;
  if (toc) { if (u.toc.key !== d.id + d.rev) { u.toc.key = d.id + d.rev; u.toc.replaceChildren(...d.toc.map(([lv, t, pg]) => el("a.l" + lv, { style: `padding-left:${8 + Math.min(3, lv - 1) * 11}px`, onclick: () => { const i = d.pages.findIndex(x => x[0] === pg); i >= 0 && p.goto(i); } }, t))); } return; }
  const key = d.id + "|" + d.pages.map((x, i) => x[3] + "," + d.marks.filter(m => m.slot === i).map(m => m.v).join(".")).join("|");
  if (u.thumbs.key !== key) {
    const same = u.thumbs.key && u.thumbs.key.startsWith(d.id + "|"), old = same ? new Map($$(".th", u.thumbs).map(t => [t.k, t])) : new Map(), top = same ? u.thumbs.scrollTop : 0;
    u.thumbs.key = key; const ks = key.split("|").slice(1), used = {};
    u.thumbs.replaceChildren(...d.pages.map((x, i) => {
      const [, w, h] = x, z = Math.min(104 / w, 118 / h), k = ks[i] + "#" + (used[ks[i]] = (used[ks[i]] || 0) + 1);
      let t = old.get(k);
      if (!t) { t = el("div.th", el("div.im", { style: `--w:${Math.round(w * z)}px;--hh:${Math.round(h * z)}px` }, el("img", { alt: "" })), el("div.no")); t.k = k; t.z = z; t.doc = d.id; thumbEye.observe(t); const was = [...old.values()].find(o => o.k.split(",")[0].split(".")[1] === k.split(",")[0].split(".")[1]); if (was) $("img", t).src = $("img", was).src; }
      t.i = i; return t;
    }));
    u.thumbs.scrollTop = top;
  }
  $$(".th", u.thumbs).forEach((t, i) => {
    t.classList.toggle("on", p.sel.has(i));
    const no = t.lastChild, alone = p.sel.size === 1 && p.sel.has(i) && d.pages.length > 1; // the chosen page: little arrows to move it
    if (alone !== !!t.arrows) { t.arrows = alone; no.replaceChildren(...(alone ? [thArrow("chev_up", "Move up", -1), el("span"), thArrow("chev", "Move down", 1)] : [])); }
    if (alone) { no.children[1].textContent = i + 1; no.firstChild.disabled = !i; no.lastChild.disabled = i === d.pages.length - 1; } else no.textContent = i + 1;
  });
  $(".inv", u.left); u.thumbs.classList.toggle("inv", !!vs("dark_pages"));
}
const thArrow = (ic, tip, by) => el("button", { type: "button", tip, ariaLabel: tr(tip), onclick: () => { const i = [...pane().sel][0]; vdo("move", by < 0 ? i - 1 : i + 2); } }, icon(ic));
const thumbEye = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting && !e.target.done) { e.target.done = 1; thumbJobs.push(e.target); thumbPump(); } }), { rootMargin: "300px" });
const thumbJobs = []; let thumbBusy = false;
async function thumbPump() {
  if (thumbBusy) return; thumbBusy = true;
  while (thumbJobs.length) {
    const t = thumbJobs.pop(); if (!t.isConnected || !doc(t.doc)) { t.done = 0; continue; }
    const r = await call("v:thumb", t.doc, t.i, t.z * devicePixelRatio);
    if (r && r.wait) { thumbJobs.push(t); await new Promise(ok => setTimeout(ok, 400)); } else if (r && r.img) $("img", t).src = r.img;
  }
  thumbBusy = false;
}
function showThumb(i) { const t = UI.thumbs.children[i]; if (!t || UI.thumbs.hidden) return; const a = UI.thumbs, y = t.offsetTop; if (y < a.scrollTop + 4) a.scrollTop = y - 8; else if (y + t.offsetHeight > a.scrollTop + a.clientHeight - 4) a.scrollTop = y + t.offsetHeight - a.clientHeight + 8; }
/** Click to go there (Ctrl and Shift choose more), drag to put pages somewhere else. */
function holdThumb(ev) {
  const t = ev.target.closest(".th"), p = pane(), box = UI.thumbs; if (!t || ev.button || !p || ev.target.closest(".no button")) return;
  const i = t.i, was = p.sel.has(i); endEdit(); unpick();
  if (ev.ctrlKey) { was && p.sel.size > 1 ? p.sel.delete(i) : p.sel.add(i); p.from = i; return thumbsPart(), barPart(); }
  if (ev.shiftKey) { const a = p.from ?? p.cur; p.sel = new Set(Array.from({ length: Math.abs(a - i) + 1 }, (_, k) => Math.min(a, i) + k)); return thumbsPart(), barPart(); }
  if (!was) { p.sel = new Set([i]); p.from = i; p.goto(i, 0, true); thumbsPart(); }
  let line = null, at = null; const y0 = ev.clientY;
  const move = e => {
    if (!line && Math.abs(e.clientY - y0) < 6) return;
    if (!line) { line = el("div.thline"); box.append(line); box.setPointerCapture(ev.pointerId); $$(".th", box).forEach(x => p.sel.has(x.i) && (x.style.opacity = .45)); }
    const r = box.getBoundingClientRect(); if (e.clientY < r.top + 30) box.scrollTop -= 12; else if (e.clientY > r.bottom - 30) box.scrollTop += 12;
    const y = e.clientY - r.top + box.scrollTop, ts = $$(".th", box); at = ts.findIndex(x => y < x.offsetTop + x.offsetHeight / 2); if (at < 0) at = ts.length;
    line.style.top = (at < ts.length ? ts[at].offsetTop - 2 : ts[ts.length - 1].offsetTop + ts[0].offsetHeight - 2) + "px";
  };
  const up = () => {
    removeEventListener("pointermove", move); removeEventListener("pointerup", up);
    if (line) { line.remove(); $$(".th", box).forEach(x => x.style.opacity = ""); if (at != null) vdo("move", at); }
    else if (was && p.sel.size > 1) { p.sel = new Set([i]); p.goto(i, 0, true); thumbsPart(); barPart(); }
  };
  addEventListener("pointermove", move); addEventListener("pointerup", up);
}

// ---------- one PDF on screen
class Pane {
  constructor(id) {
    const d = doc(id);
    Object.assign(this, { id, cur: d.cur, sel: new Set(d.sel), top: 0, geo: [], sheets: new Map(), words: new Map(), lines: new Map(), links: new Map(), flds: new Map(), pics: new Map(), key: "", text: null });
    this.zoom = vs("zoom") || "width"; this.from = this.cur;
    this.paper = el("div.paper"); this.el = el("div.pgs", { tabIndex: 0 }, this.paper);
    this.el.addEventListener("scroll", () => { this.top = this.el.scrollTop; this.seen(); this.draw(); }, { passive: true });
    this.el.addEventListener("wheel", e => { if (e.ctrlKey) { e.preventDefault(); stepZoom(e.deltaY < 0 ? 1 : -1, this, e); } else if (this.slide) { e.preventDefault(); const t = performance.now(); if (Math.abs(e.deltaY) > 3 && t - (this.rolled || 0) > 160) { this.rolled = t; this.step(e.deltaY > 0 ? 1 : -1); } } }, { passive: false });
    this.el.addEventListener("pointerdown", e => press(this, e));
    this.el.addEventListener("pointermove", e => !e.buttons && hover(this, e));
    this.el.addEventListener("dblclick", e => dbl(this, e));
    new ResizeObserver(() => this.layout(true)).observe(this.el);
    this.start = this.cur;
  }
  get d() { return doc(this.id); }
  update() {
    const k = JSON.stringify(this.d.pages.map(p => p[3]));
    if (k !== this.key) { this.key = k; [this.words, this.lines, this.links, this.flds].forEach(m => m.clear()); this.text = null; this.cur = clamp(this.cur, 0, this.d.pages.length - 1); this.sel = new Set([...this.sel].filter(i => i < this.d.pages.length)); if (!this.sel.size) this.sel.add(this.cur); this.layout(true); if (V.q && this.id === V.cur) find(V.q, true); }
    else { this.flds.clear(); this.dress(); }
  }
  layout(keep) {
    const W = this.el.clientWidth, H = this.el.clientHeight, ps = this.d ? this.d.pages : [];
    if (W < 60 || !ps.length) return;
    const mid = keep && this.geo.length ? this.spot(W / 2, H / 2, true) : null;
    const wid = Math.max(...ps.map(p => p[1])), hei = Math.max(...ps.map(p => p[2]));
    const two = this.two = !!vs("two") && ps.length > 1, n = two ? 2 : 1, gx = two ? 10 : 0, slide = this.slide = V.full && this.zoom === "page"; // (slide: full screen, a page at a time)
    let s = this.zoom === "width" ? (W - 2 * MARGIN - gx) / wid / n : this.zoom === "page" ? Math.min((W - 2 * MARGIN - gx) / wid / n, (H - 2 * MARGIN) / hei) : this.zoom / 100 * UNIT;
    s = clamp(s, .05, 12); this.s = s;
    const full = Math.max(W, wid * s * n + gx + 2 * MARGIN); let y = MARGIN; this.ends = [];
    this.geo = [];
    for (let i = 0; i < ps.length; i += n) {
      const of = ps.slice(i, i + n), tall = Math.max(...of.map(p => p[2])) * s, top = slide ? i / n * H + (H - tall) / 2 : y;
      of.forEach((p, k) => { const w = p[1] * s, h = p[2] * s; this.geo.push({ x: Math.round(two ? k ? (full + gx) / 2 : (full - gx) / 2 - w : (full - w) / 2), y: Math.round(slide ? top + (tall - h) / 2 : top), w: Math.round(w), h: Math.round(h) }); });
      y = slide ? (i / n + 1) * H + GAPY - MARGIN : top + tall + GAPY; this.ends.push(slide ? (i / n + 1) * H : y - GAPY / 2);
    }
    this.paper.style.width = full + "px"; this.paper.style.height = y - GAPY + MARGIN + "px";
    for (const [i, sh] of this.sheets) if (this.geo[i]) this.put(sh, i); else { sh.el.remove(); this.sheets.delete(i); }
    if (slide || performance.now() < (this.stay || 0)) { this.start = null; this.el.scrollTop = this.above(this.cur); this.el.scrollLeft = 0; }
    else if (this.start != null) { this.el.scrollTop = this.start ? this.geo[this.start].y - 8 : 0; this.start = null; }
    else if (mid && this.geo[mid.i]) { const g = this.geo[mid.i]; this.el.scrollTop = g.y + mid.y * s - H / 2; this.el.scrollLeft = g.x + mid.x * s - W / 2; }
    this.top = this.el.scrollTop;
    this.hold = performance.now() + 120; // (pages turned or resized: the one in hand stays the one in hand)
    this.draw(); barPart();
  }
  row(i) { return this.two ? i >> 1 : i; }
  /** Where to scroll to for a page's top. */
  above(i) { return this.slide ? this.row(i) * this.el.clientHeight : Math.max(0, this.geo[i].y - 8); }
  /** The next or the last page, or two of them when two are side by side. */
  step(d) { const r = this.row(this.cur) + d; if (r >= 0 && r <= this.row(this.geo.length - 1)) this.goto(this.two ? r * 2 : r); }
  /** The page at a height, and with two side by side the one on that side. */
  near(y, x) { let r = this.ends.findIndex(e => y < e); if (r < 0) r = this.ends.length - 1; if (!this.two) return r; const b = this.geo[r * 2 + 1]; return r * 2 + (b && x != null && x > b.x - 5 ? 1 : 0); }
  put(sh, i) { const g = this.geo[i]; sh.el.style.cssText = `left:${g.x}px;top:${g.y}px;width:${g.w}px;height:${g.h}px`; }
  /** Where on the pages a place in the pane is: {i, x, y}, in points. */
  spot(px, py, near) {
    const y = py + this.el.scrollTop, x = px + this.el.scrollLeft;
    const i = this.near(y, x), g = this.geo[i], r = { i, x: (x - g.x) / this.s, y: (y - g.y) / this.s };
    return near || true ? r : r;
  }
  at(e) { const r = this.el.getBoundingClientRect(); return this.spot(e.clientX - r.left, e.clientY - r.top); }
  /** The page being looked at (the one across the upper part of the view). */
  seen() {
    if (!this.geo.length) return;
    if (this.going || performance.now() < (this.hold || 0)) return;
    const y = this.el.scrollTop + this.el.clientHeight * .4; let i = this.near(y - GAPY / 2);
    if (this.el.scrollTop < 2) i = 0;
    if (this.two && this.row(i) === this.row(this.cur)) i = this.cur; // (the one picked of the two stays picked)
    if (i !== this.cur) { const one = this.sel.size === 1; this.cur = i; if (one) { this.sel = new Set([i]); this.from = i; } if (this.id === V.cur) { barPart(); $$(".th", UI.thumbs).forEach((t, k) => t.classList.toggle("on", this.sel.has(k))); showThumb(i); } this.tell(); }
  }
  tell = later(500, () => doc(this.id) && call("v:at", this.id, this.cur));
  goto(i, y = 0, keepSel) {
    i = clamp(i, 0, this.geo.length - 1); const g = this.geo[i]; if (!g) return;
    this.going = true; this.el.scrollTop = this.slide || !y ? this.above(i) : g.y + y * this.s - this.el.clientHeight / 3; if (g.x < this.el.scrollLeft || g.x + Math.min(g.w, 80) > this.el.scrollLeft + this.el.clientWidth) this.el.scrollLeft = g.x - MARGIN; this.top = this.el.scrollTop; this.cur = i;
    if (!keepSel && !this.sel.has(i)) this.sel = new Set([i]);
    this.draw(); requestAnimationFrame(() => requestAnimationFrame(() => { this.going = false; }));
    if (this.id === V.cur) { barPart(); $$(".th", UI.thumbs).forEach((t, k) => t.classList.toggle("on", this.sel.has(k))); showThumb(i); } this.tell();
  }
  setZoom(z) { this.zoom = z; V.full || vset("zoom", z); endEdit(); this.layout(true); }
  see() { const a = this.el.scrollTop, H = this.el.clientHeight, out = []; this.geo.forEach((g, i) => { if (g.y + g.h > a - H * .7 && g.y < a + H * 1.7) out.push(i); }); return out.sort((p, q) => this.far(p) - this.far(q)); }
  far(i) { const g = this.geo[i], a = this.el.scrollTop + this.el.clientHeight / 2; return Math.max(0, g.y - a, a - g.y - g.h); }
  draw() {
    const want = this.see(), set = new Set(want);
    for (const [i, sh] of this.sheets) if (!set.has(i)) { sh.el.remove(); this.sheets.delete(i); }
    for (const i of want) if (!this.sheets.has(i)) {
      const sh = { i, img: el("img", { alt: "" }), marks: el("div"), hits: el("div"), over: el("div") };
      sh.ink = el("div.ink", sh.img, sh.marks); sh.el = el("div.sheetp", sh.ink, sh.hits, sh.over); this.put(sh, i); this.sheets.set(i, sh); this.paper.append(sh.el); this.dressOne(sh);
    }
    this.pump();
  }
  /** Get page pictures one at a time, the nearest first; an old one stays up until its new one is ready. */
  async pump() {
    if (this.busy) { this.again = true; return; } this.busy = true;
    for (;;) {
      const d = this.d; if (!d || !this.el.isConnected) break;
      const i = this.see().find(k => { const sh = this.sheets.get(k); return sh && d.pages[k] && (sh.key !== d.pages[k][3] || Math.abs(sh.s / this.want(k) - 1) > .004); });
      if (i == null) break;
      const key = d.pages[i][3], s = this.want(i), r = await call("v:page", this.id, i, s), sh = this.sheets.get(i);
      if (r && r.wait) { await new Promise(ok => setTimeout(ok, 400)); continue; }
      if (!r || !r.img) break;
      if (sh) { sh.key = r.key || key; sh.s = s; const im = el("img", { src: r.img, alt: "" }); await im.decode().catch(() => 0); sh.img.replaceWith(im); sh.img = im; }
    }
    this.busy = false; if (this.again) { this.again = false; this.pump(); return; }
    for (const i of this.see().slice(0, 3)) await this.known(i);
  }
  want(i) { const p = this.d.pages[i], k = devicePixelRatio * this.s; return Math.min(k, Math.sqrt(1.8e7 / (p[1] * p[2]))); }
  /** Words, links and form boxes of a page: fetched once, before the mouse needs them. */
  async known(i) {
    if (!this.d || !this.d.pages[i]) return;
    if (!this.words.has(i)) { const k = this.key, w = await call("v:words", this.id, i), l = await call("v:links", this.id, i), ln = await call("v:lines", this.id, i); if (k !== this.key || !Array.isArray(w)) return; this.words.set(i, w); this.links.set(i, l); this.lines.set(i, ln); }
    if (this.d.form && !this.flds.has(i)) { const f = await call("v:fields", this.id, i); if (Array.isArray(f)) { this.flds.set(i, f); this.dressOne(this.sheets.get(i)); } }
  }
  dress() { for (const sh of this.sheets.values()) this.dressOne(sh); this.pump(); }
  marksOn(i) { return this.d.marks.filter(m => m.slot === i); }
  /** Draw what's been added to a page, the found and selected words, and its form boxes. */
  dressOne(sh) {
    if (!sh || !this.d || !this.d.pages[sh.i]) return;
    const i = sh.i, [, w, h] = this.d.pages[i], pc = r => `left:${r[0] / w * 100}%;top:${r[1] / h * 100}%;width:${(r[2] - r[0]) / w * 100}%;height:${(r[3] - r[1]) / h * 100}%`;
    const live = V.live && V.live.pane === this ? V.live : null, ov = `<svg class="ov" viewBox="0 0 ${w} ${h}">`; let svg = "", pics = [], hits = [];
    for (let m of this.marksOn(i)) {
      if (live && live.v === m.v) m = { ...m, ...live.new };
      if (m.k === "mark") for (const r of m.rects) { const t = Math.max(1, (r[3] - r[1]) * .07), y = m.style === "under" ? r[3] - (r[3] - r[1]) * .1 : r[1] + (r[3] - r[1]) * .55; hits.push(el("div.hit", { style: pc(m.style ? [r[0], y - t / 2, r[2], y + t / 2] : r) + ";background:" + m.color })); }
      else if (m.k === "ink" || m.k === "tick") {
        let q = m.pts; if (live && live.v === m.v && live.new.r) { const a = live.was, b = live.new.r; q = q.map(([x, y]) => [b[0] + (x - a[0]) / (a[2] - a[0]) * (b[2] - b[0]), b[1] + (y - a[1]) / (a[3] - a[1]) * (b[3] - b[1])]); }
        svg += inkSvg(q, m);
      } else if (m.k === "redact") pics.push(el("div.mk", { style: pc(m.r) + ";background:#000" }));
      else if (!(V.edit && V.edit.v === m.v)) {
        const c = this.pic(m, sh); if (!c) continue;
        const k = m.k === "sign" ? [(m.r[2] - m.r[0]) / c.bw, (m.r[3] - m.r[1]) / c.bh] : [1, 1], x = m.r[0] + c.dx * k[0], y = m.r[1] + c.dy * k[1];
        pics.push(el("div.mk", { style: pc([x, y, x + c.w * k[0], y + c.h * k[1]]) }, el("img", { src: c.img, alt: "" })));
      }
    }
    sh.marks.replaceChildren(...pics); if (svg) sh.marks.insertAdjacentHTML("beforeend", ov + svg + "</svg>");
    V.hits.forEach((q, n) => this.id === V.cur && q[0] === i && hits.push(el("div.hit" + (n === V.hit ? ".now" : ".f"), { style: pc(q.slice(1)) })));
    for (const r of this.selRects(i)) hits.push(el("div.hit.s", { style: pc(r) }));
    sh.hits.replaceChildren(...hits);
    const over = [], p = V.pick && V.pick.pane === this && this.d.marks.find(m => m.v === V.pick.v && m.slot === i);
    if (p && !V.edit) { const r = live && live.v === p.v && live.new.r || p.r, g = 3 / this.s; over.push(el("div.sel", { style: pc([r[0] - g, r[1] - g, r[2] + g, r[3] + g]) })); for (const [n, [x, y]] of Object.entries(spots(this, p, r))) { const c = { n: "ns", s: "ns", e: "ew", w: "ew", nw: "nwse", se: "nwse", ne: "nesw", sw: "nesw" }[n]; over.push(el("div.hd", { "data-h": n, style: `left:${x / w * 100}%;top:${y / h * 100}%;cursor:${c}-resize` })); } }
    if (live && live.i === i && live.box) over.push(el("div", { style: `position:absolute;${pc(live.box)};${live.look}` }));
    if (live && live.i === i && live.svg) over.push(el("div", { html: ov + live.svg + "</svg>" }));
    if (live && live.i === i && live.guides) for (const [x0, y0, x1, y1] of live.guides) over.push(el("div.guide", { style: `left:${x0 * this.s}px;top:${y0 * this.s}px;width:${Math.max(1, (x1 - x0) * this.s)}px;height:${Math.max(1, (y1 - y0) * this.s)}px` }));
    if (!live) for (const f of this.flds.get(i) || []) over.push(fieldBox(this, i, f, pc(f.r)));
    const typing = sh.over.contains(document.activeElement) && document.activeElement.xref;
    sh.over.replaceChildren(...over, ...(V.edit && V.edit.pane === this && V.edit.i === i ? [V.edit.box] : []));
    if (typing) { const f = $$("input,textarea", sh.over).find(x => x.xref === typing); f && f.focus(); } else if (V.edit && V.edit.pane === this && V.edit.i === i) V.edit.input.focus({ preventScroll: true });
  }
  /** The picture of an added thing, by what it looks like (so moving one needs no new picture). */
  pic(m, sh) {
    const s = Math.min(this.s * devicePixelRatio, 8), look = JSON.stringify([m.k, m.text, m.size, m.color, m.bw, m.turn, m.k === "sign" || m.k === "edit" ? m.v : 0, m.k === "text" ? m.bh : 0]), key = look + s.toFixed(3), have = this.pics.get(key);
    if (have && have.img) { this.pics.set("last" + m.k + (m.k === "text" ? look : m.v), have); return have; }
    if (!have) { this.pics.set(key, {}); this.fetchPic(m, s, key).then(ok => { if (ok) for (const x of this.sheets.values()) this.dressOne(x); }); }
    return this.pics.get("last" + m.k + (m.k === "text" ? look : m.v)) || null;
  }
  async fetchPic(m, s, key) {
    const r = await call("v:mark", this.id, m.v, s); if (!r || !r.img) { this.pics.delete(key); if (r && r.wait) setTimeout(() => this.dress(), 400); return false; }
    await Object.assign(new Image(), { src: r.img }).decode().catch(() => 0);
    if (this.pics.size > 300) this.pics.clear();
    this.pics.set(key, { img: r.img, dx: r.x - m.r[0], dy: r.y - m.r[1], w: r.w, h: r.h, bw: m.r[2] - m.r[0], bh: m.r[3] - m.r[1] }); return true;
  }
  selRects(i) {
    if (!this.text) return [];
    let [a, b] = this.text; if (b[0] < a[0] || b[0] === a[0] && b[1] < a[1]) [a, b] = [b, a];
    if (i < a[0] || i > b[0]) return [];
    const ws = this.words.get(i) || [], out = []; let last;
    for (let k = i === a[0] ? a[1] : 0; k <= (i === b[0] ? b[1] : ws.length - 1); k++) { const w = ws[k]; if (!w) continue; if (last && last.ln === w[5] && w[0] >= last.r[0] - 1) { last.r = [last.r[0], Math.min(last.r[1], w[1]), Math.max(last.r[2], w[2]), Math.max(last.r[3], w[3])]; out[out.length - 1] = last.r; } else { last = { ln: w[5], r: w.slice(0, 4) }; out.push(last.r); } }
    return out;
  }
  selText() {
    if (!this.text) return ""; let [a, b] = this.text; if (b[0] < a[0] || b[0] === a[0] && b[1] < a[1]) [a, b] = [b, a]; let s = "", ln;
    for (let i = a[0]; i <= b[0]; i++) { const ws = this.words.get(i) || []; for (let k = i === a[0] ? a[1] : 0; k <= (i === b[0] ? b[1] : ws.length - 1); k++) { if (!ws[k]) continue; const n = i + "/" + ws[k][5]; s += (s ? n === ln ? " " : "\r\n" : "") + ws[k][4]; ln = n; } }
    return s;
  }
  word(i, x, y, exact) { let best = null, bd = 1e12; (this.words.get(i) || []).forEach((w, k) => { const dx = Math.max(w[0] - x, 0, x - w[2]), dy = Math.max(w[1] - y, 0, y - w[3]), q = dx + dy * 4; if (q < bd) { best = k; bd = q; } }); return exact && bd > 0 ? null : best; }
  markAt(i, x, y) { return this.marksOn(i).reverse().find(m => m.k === "mark" ? m.rects.some(r => x >= r[0] && x <= r[2] && y >= r[1] && y <= r[3]) : x >= m.r[0] - 3 && x <= m.r[2] + 3 && y >= m.r[1] - 3 && y <= m.r[3] + 3); }
}
function inkSvg(q, m) {
  const st = `fill="none" stroke="${m.color}" stroke-width="${m.w || 2.2}" stroke-linecap="round" stroke-linejoin="round"`, P = a => a.map(p => p[0].toFixed(2) + "," + p[1].toFixed(2)).join(" "); let s = `<poly${m.closed ? "gon" : "line"} points="${P(q)}" ${st}/>`;
  if (m.arrow && q.length > 1) { const a = q[q.length - 2], b = q[q.length - 1], t = Math.atan2(b[1] - a[1], b[0] - a[0]), n = Math.max(7, (m.w || 2.2) * 3.6), h = k => [b[0] - n * Math.cos(t + k), b[1] - n * Math.sin(t + k)]; s += `<polyline points="${P([h(.45), b, h(-.45)])}" ${st}/>`; }
  return s;
}
/** Where the handles of what's selected go: corners, and sides if there's room. */
function spots(p, m, r) {
  if (m.k === "mark") return {};
  const g = 3 / p.s, [x0, y0, x1, y1] = [r[0] - g, r[1] - g, r[2] + g, r[3] + g], cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  if (m.k === "note" || m.k === "edit") return {};
  if (!(m.k === "text" && m.boxy)) return { se: [x1, y1] };
  const d = { nw: [x0, y0], ne: [x1, y0], sw: [x0, y1], se: [x1, y1] };
  if ((y1 - y0) * p.s >= 44) Object.assign(d, { w: [x0, cy], e: [x1, cy] }); if ((x1 - x0) * p.s >= 60) Object.assign(d, { n: [cx, y0], s: [cx, y1] });
  return d;
}

// ---------- forms
function fieldBox(p, i, f, at) {
  const b = el("div.fld", { style: at, title: f.kind === "sign" ? tr("Click to sign") : "" }), fill = v => dcall(p.id, "fill", i, f.xref, v);
  if (f.kind === "check" || f.kind === "radio") { b.onclick = () => fill(f.kind === "check" ? !f.value : true); b.style.cursor = "pointer"; }
  else if (f.kind === "list") { b.style.cursor = "pointer"; b.onclick = () => menu(b, f.choices.map(c => ({ text: c, on: c === f.value, go: () => fill(c) }))); }
  else if (f.kind === "sign") { b.style.cursor = "pointer"; b.onclick = () => signPanel(png => placeSign(png, { i, r: f.r })); }
  else b.onclick = () => {
    if (b.firstChild) return; b.style.cursor = "text";
    const x = el(f.multi ? "textarea" : "input", { value: f.value, spellcheck: false, type: f.hidden ? "password" : f.multi ? undefined : "text", maxLength: f.most || undefined }); x.xref = f.xref; x.style.fontSize = f.size * p.s + "px";
    let done = false; const end = keep => { if (done) return; done = true; x.remove(); if (keep && x.value !== f.value) { f.value = x.value; return fill(x.value); } };
    x.onblur = () => end(true);
    x.onkeydown = e => {
      e.stopPropagation();
      if (e.key === "Escape") { end(false); p.el.focus({ preventScroll: true }); } else if (e.key === "Enter" && !f.multi) { end(true); p.el.focus({ preventScroll: true }); }
      else if (e.key === "Tab") { e.preventDefault(); end(true); nextField(p, i, f, e.shiftKey ? -1 : 1); }
      else if (e.ctrlKey && /^[sp]$/i.test(e.key)) { end(true); e.preventDefault(); e.key.toLowerCase() === "s" ? saveDoc(p.id) : printPanel(); }
    };
    b.replaceChildren(x); x.focus(); x.select && x.select();
  };
  b.fld = f; b.onpointerdown = e => { if (!V.tool || V.tool === "text") { e.stopPropagation(); V.cur !== p.id && focusDoc(p.id); if (V.edit) endEdit(); } }; if (V.tool && V.tool !== "text") b.style.pointerEvents = "none";
  return b;
}
async function nextField(p, i, f, d) {
  const n = p.d.pages.length, order = fs => fs.filter(x => x.kind === "text").sort((a, b) => Math.round(a.r[1] / 8) - Math.round(b.r[1] / 8) || a.r[0] - b.r[0]);
  for (let k = i, first = true; k >= 0 && k < n; k += d, first = false) {
    let fs = p.flds.get(k); if (!fs) { fs = await call("v:fields", p.id, k); if (!Array.isArray(fs)) return; }
    fs = order(fs); const at = first ? fs.findIndex(x => x.xref === f.xref) + d : d > 0 ? 0 : fs.length - 1, g = fs[at];
    if (g) { const y = p.geo[k].y + g.r[1] * p.s; if (y < p.el.scrollTop + 10 || y > p.el.scrollTop + p.el.clientHeight - 60) p.goto(k, g.r[1]); await new Promise(ok => setTimeout(ok, 30)); await p.known(k); const b = $$(".fld", p.sheets.get(k).over).find(x => x.fld.xref === g.xref); b && b.onclick(); return; }
  }
}

// ---------- the mouse on a page
const cursor = () => ({ text: "text", draw: "crosshair", redact: "crosshair", crop: "crosshair", note: "copy", mark: "text", edit: "text" })[V.tool] || "";
function hover(p, e) {
  if (!p.geo.length) return; const { i, x, y } = p.at(e); let c = cursor();
  if (!c || V.tool === "text") { if (p.markAt(i, x, y)) c = "move"; else if (!V.tool) c = (p.links.get(i) || []).some(l => inR(l.r, x, y)) ? "pointer" : p.word(i, x, y, true) != null ? "text" : ""; }
  p.el.style.cursor = c;
}
const inR = (r, x, y) => x >= r[0] && x <= r[2] && y >= r[1] && y <= r[3];
function drag(p, e, move, up) {
  p.el.setPointerCapture(e.pointerId);
  const m = q => { const r = p.el.getBoundingClientRect(); if (q.clientY < r.top) p.el.scrollTop -= 14; else if (q.clientY > r.bottom) p.el.scrollTop += 14; move(p.at(q), q); };
  const u = q => { p.el.removeEventListener("pointermove", m); p.el.removeEventListener("pointerup", u); p.el.removeEventListener("pointercancel", u); up(p.at(q), q); };
  p.el.addEventListener("pointermove", m); p.el.addEventListener("pointerup", u); p.el.addEventListener("pointercancel", u);
}
const showLive = (p, i) => p.dressOne(p.sheets.get(i));
function endLive(p, i) { V.live = null; showLive(p, i); }
async function press(p, e) {
  if (e.button || !p.geo.length) return;
  if (e.offsetX > p.el.clientWidth && e.target === p.el) return; // (the scrollbar)
  if (V.edit && V.edit.box.contains(e.target)) return;
  if (V.cur !== p.id) focusDoc(p.id);
  const { i, x, y } = p.at(e), size = p.d.pages[i], tool = V.tool, h = e.target.dataset.h; p.el.focus({ preventScroll: true });
  if (p.text) { p.text = null; p.dress(); }
  if (h && V.pick) return dragMark(p, e, i, x, y, h);
  const ended = V.edit ? endEdit() : null;
  const m = !tool || tool === "text" || tool === "note" ? p.markAt(i, x, y) : null;
  if (m && !ended) { pick(p, m.v); return dragMark(p, e, i, x, y, "move"); }
  unpick();
  const inside = x >= 0 && y >= 0 && x <= size[1] && y <= size[2]; if (!inside && tool) return;
  const box = (a, look, done) => drag(p, e, q => { const bx = clamp(q.x, 0, size[1]), by = clamp(q.i > i ? size[2] : q.i < i ? 0 : q.y, 0, size[2]); V.live = { pane: p, i, box: [Math.min(a[0], bx), Math.min(a[1], by), Math.max(a[0], bx), Math.max(a[1], by)], look }; showLive(p, i); }, () => { const b = V.live && V.live.box; endLive(p, i); done(b); });
  if (tool === "text") return box([x, y], "border:1.5px dashed #2563eb;border-radius:3px", b => { if (b && (b[2] - b[0]) * p.s > 24) typeAt(p, i, b[0], b[1], { bw: b[2] - b[0], bh: b[3] - b[1] }); else typeAt(p, i, x, y, {}); });
  if (tool === "redact") return box([x, y], "background:#000;opacity:.8", b => b && b[2] - b[0] > 3 && b[3] - b[1] > 3 && vcall("add", { k: "redact", slot: i, r: b }).then(() => say("Blacked out. What's under it is removed for good when you save.")));
  if (tool === "crop") return box([x, y], "outline:2px solid #2563eb;box-shadow:0 0 0 9999px rgba(10,12,18,.4)", b => { if (b) { vdo("crop", i, b); setTool(null); } });
  if (tool === "note") return noteBox(p, i, x, y);
  if (tool === "edit") return ended ? ended.then(() => editLine(p, i, x, y)) : editLine(p, i, x, y);
  if (tool === "draw") return drawOn(p, e, i, x, y);
  await p.known(i);
  if (tool === "mark" && !(p.words.get(i) || []).length) return box([x, y], `background:${vs("mark") === "Highlight" || !vs("mark") ? hlColor() : inkColor()};opacity:.45`, b => b && b[2] - b[0] > 3 && b[3] - b[1] > 3 && addMark(p, [[i, [b]]]));
  const a = p.word(i, x, y), exact = p.word(i, x, y, true), X = e.clientX, Y = e.clientY; let moved = false;
  drag(p, e, (q, ev) => { if (!moved && Math.abs(ev.clientX - X) + Math.abs(ev.clientY - Y) < 5) return; moved = true; p.known(q.i); const b = p.word(q.i, q.x, q.y); if (a == null || b == null) return; const n = [[i, a], [q.i, b]]; if (JSON.stringify(n) !== JSON.stringify(p.text)) { p.text = n; for (const sh of p.sheets.values()) p.dressOne(sh); } }, async () => {
    if (moved) { if (tool === "mark" && p.text) markText(p); return; }
    const l = !tool && (p.links.get(i) || []).find(k => inR(k.r, x, y));
    if (l) { if (l.slot != null) p.goto(l.slot); else if (await ask("Open this link?", "It opens in your browser.", "ask", [["Cancel", null, ""], ["Open link", true, "primary"]], l.uri.slice(0, 300))) call("v:link", l.uri); return; }
    const hl = !tool && p.marksOn(i).reverse().find(k => k.k === "mark" && k.rects.some(r => inR(r, x, y))); if (hl) pick(p, hl.v); void exact;
  });
}
function dbl(p, e) {
  const { i, x, y } = p.at(e), m = p.markAt(i, x, y);
  if (V.edit && V.edit.box.contains(e.target)) return;
  if (m && m.k === "text") return typeAt(p, i, m.r[0], m.r[1], m); if (m && m.k === "note") return noteBox(p, i, x, y, m); if (m && m.k === "edit") return editLine(p, i, x, y);
  if (V.tool) return; const k = p.word(i, x, y, true); if (k != null) { p.text = [[i, k], [i, k]]; p.dress(); }
}
function pick(p, v) { V.pick = { pane: p, v }; p.dress(); optionsPart(); barPart(); }
function unpick() { if (!V.pick) return; const p = V.pick.pane; V.pick = null; if (p.d) p.dress(); optionsPart(); barPart(); }
const picked = () => V.pick && V.pick.pane.d && V.pick.pane.d.marks.find(m => m.v === V.pick.v);
async function change(v, n) { const p = pane(), r = await vcall("change", v, n); if (r && r.v && V.pick) { V.pick.v = r.v; } else V.pick = null; p.dress(); optionsPart(); return r; }

/** Snap text to the lines and left edges around it: [x, y, guide lines]. */
function lineUp(p, i, x, y, size, skip, click) {
  const L = [...(p.lines.get(i) || [])]; for (const m of p.marksOn(i)) if (m.v !== skip && m.k === "text" && m.boxy) { const n = Math.round((m.r[3] - m.r[1]) / (m.size * 1.2)); for (let j = 0; j < n; j++) L.push([m.r[0], m.r[1] + m.size * (.95 + 1.2 * j), m.r[2]]); }
  let b = y + size * .95; const reach = 7 / p.s, away = k => Math.max(k[0] - x, 0, x - k[2]), near = L.filter(k => Math.abs(k[1] - b) < (click ? Math.max(reach, size * .5) : reach)); let row = [], g = [];
  if (near.length) { const best = near.reduce((a, k) => Math.abs(k[1] - b) + away(k) * .02 < Math.abs(a[1] - b) + away(a) * .02 ? k : a); b = best[1]; row = near.filter(k => Math.abs(k[1] - b) < .5); }
  const ed = [...L.filter(k => Math.abs(k[1] - b) < 220).map(k => [k[0], k[1]]), ...row.filter(k => k[2] > k[0]).map(k => [k[2] + size * .28, null])].filter(k => Math.abs(k[0] - x) < reach);
  if (ed.length) { x = ed.reduce((a, k) => Math.abs(k[0] - x) < Math.abs(a[0] - x) ? k : a)[0]; const ys = ed.filter(k => Math.abs(k[0] - x) < .5 && k[1] != null && Math.abs(k[1] - b) > .5).map(k => k[1]); if (ys.length) g.push([x, Math.min(...ys, b) - size, x, Math.max(...ys, b) + 2]); }
  if (row.length) g.push([Math.min(x, ...row.map(k => k[0])), b + 1.5, Math.max(x + 40, ...row.map(k => k[2])), b + 1.5]);
  return [x, b - size * .95, g];
}
function dragMark(p, e, i, x, y, how) {
  const m = picked(); if (!m) return; const r = m.r, [, pw, ph] = p.d.pages[i], w = r[2] - r[0], h = r[3] - r[1]; let n = null; if (m.k === "mark" || m.k === "edit") return;
  drag(p, e, (q, ev) => {
    if (q.i !== i) { const g = p.geo; q = { x: q.x + (g[q.i].x - g[i].x) / p.s, y: q.y + (g[q.i].y - g[i].y) / p.s }; }
    const dx = q.x - x, dy = q.y - y; let guides = null; if (!n && (Math.abs(dx) + Math.abs(dy)) * p.s < 3) return;
    if (how === "move") { let nx = clamp(r[0] + dx, -w / 2, pw - w / 2), ny = clamp(r[1] + dy, -h / 2, ph - h / 2); if (m.k === "text" && m.boxy && !ev.altKey) [nx, ny, guides] = lineUp(p, i, nx, ny, m.size, m.v); n = { r: [nx, ny, nx + w, ny + h] }; }
    else if (m.k === "text" && m.boxy) { let [a, b, c, d] = r; const lw = Math.max(20, m.size * 2), lh = m.size * 1.2; if (/e/.test(how)) c = Math.max(c + dx, a + lw); if (/w/.test(how)) a = Math.min(a + dx, c - lw); if (/s/.test(how)) d = Math.max(d + dy, b + lh); if (/n/.test(how)) b = Math.min(b + dy, d - lh); n = { r: [a, b, c, d], bw: /[ew]/.test(how) ? c - a : m.bw || w + .5, bh: /[ns]/.test(how) ? d - b : m.bh || null }; }
    else { const f = clamp(Math.max((q.x - r[0]) / w, (q.y - r[1]) / h), 8 / Math.max(w, h), Math.min(pw / w, ph / h)); n = { r: [r[0], r[1], r[0] + w * f, r[1] + h * f] }; if (m.k === "text") n.size = m.size * f; }
    V.live = { pane: p, i, v: m.v, new: n.size || n.bw ? { r: n.r } : n, was: r, guides }; showLive(p, i);
  }, async () => { if (n) await change(m.v, n); V.live = null; p.dress(); });
}
function drawOn(p, e, i, x, y) {
  const mode = vs("draw") || "Pen", color = inkColor(), look = { color, w: 2.2 };
  if (mode === "Tick") return vcall("add", { k: "tick", slot: i, r: [x - 7, y - 7, x + 7, y + 7], color });
  let pts = [[x, y]], alt = false;
  const straight = (a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], n = Math.hypot(dx, dy), t = Math.atan2(dy, dx) * 180 / Math.PI, k = Math.round(t / 45) * 45; if (n < 1 || Math.abs(t - k) > 7) return b; const z = k * Math.PI / 180; return [a[0] + n * Math.cos(z), a[1] + n * Math.sin(z)]; };
  drag(p, e, (q, ev) => {
    alt = ev.altKey; if (q.i !== i) return; const b = [q.x, q.y];
    if (mode === "Pen") pts.push(b); else pts = mode === "Box" ? [[x, y], [b[0], y], b, [x, b[1]]] : [[x, y], alt ? b : straight([x, y], b)];
    V.live = { pane: p, i, svg: inkSvg(pts, { ...look, arrow: mode === "Arrow", closed: mode === "Box" }) }; showLive(p, i);
  }, async () => { const l = pts[pts.length - 1], far = mode === "Pen" ? pts.length > 1 : pts.length > 1 && Math.abs(l[0] - x) + Math.abs(l[1] - y) + (mode === "Box" ? Math.abs(pts[1][0] - x) : 0) >= 3; if (far) await vcall("add", { k: "ink", slot: i, pts, color, tidy: mode === "Pen" && vs("snap") !== false && !alt, shape: mode === "Pen" ? null : mode.toLowerCase() }); endLive(p, i); });
}

// ---------- highlighting
const inkColor = () => INKS.includes(vs("ink")) ? vs("ink") : INKS[0], hlColor = () => HILITES.includes(vs("highlight")) ? vs("highlight") : HILITES[0];
async function addMark(p, list) { const st = { Underline: "under", Strike: "strike" }[vs("mark")]; for (const [slot, rects] of list) await dcall(p.id, "add", { k: "mark", slot, rects, style: st, color: st ? inkColor() : hlColor() }); }
function markText(p) { const a = Math.min(p.text[0][0], p.text[1][0]), b = Math.max(p.text[0][0], p.text[1][0]), list = []; for (let i = a; i <= b; i++) { const r = p.selRects(i); r.length && list.push([i, r]); } p.text = null; addMark(p, list).then(() => p.dress()); }

// ---------- typing on a page
const textFont = 'Arial, Helvetica, sans-serif', ruler = document.createElement("canvas").getContext("2d");
function typeAt(p, i, x, y, m) {
  const old = m.v ? m : null, size = old ? old.size : vs("text_size") || 12, color = old ? old.color : inkColor(); let guides = null;
  if (!old) { [x, y, guides] = lineUp(p, i, x, m.bw ? y : y - size * .6, size, 0, true); }
  const input = el("textarea", { value: old ? old.text : "", spellcheck: false }), box = el("div.typebox" + (m.bw ? ".wraps" : ""), input), st = { pane: p, i, v: old && old.v, box, input, size, color, x, y };
  st.fit = () => {
    const s = p.s, f = st.size * s; ruler.font = `${st.size * 10}px ${textFont}`; const lines = input.value.split("\n"), wide = m.bw || Math.max(...lines.map(l => ruler.measureText(l).width / 10)) + st.size * .6;
    input.style.fontSize = f + "px"; input.style.color = st.color; box.style.cssText = `left:${st.x * s}px;top:${st.y * s}px;width:${Math.max(wide * s, 8)}px;height:0`; input.style.height = "0"; const h = Math.max(input.scrollHeight, lines.length * f * 1.2, (m.bh || 0) * s); box.style.height = input.style.height = h + "px";
  };
  st.done = async keep => {
    const t = input.value.replace(/\s+$/, "");
    if (keep && old && (t !== old.text || st.size !== old.size || st.color !== old.color)) { const r = await dcall(p.id, "change", old.v, { text: t, size: st.size, color: st.color }); r && r.v && V.cur === p.id && !V.tool && (V.pick = { pane: p, v: r.v }); }
    else if (keep && !old && t) await dcall(p.id, "add", { k: "text", slot: i, x: st.x, y: st.y, text: t, size: st.size, color: st.color, bw: m.bw || null, bh: m.bh || null });
    await Promise.all(p.marksOn(i).filter(q => q.k === "text").map(q => { const s = Math.min(p.s * devicePixelRatio, 8); p.pic(q); return new Promise(ok => setTimeout(ok, 0)); }));
  };
  input.addEventListener("input", st.fit); input.onkeydown = e => { e.stopPropagation(); if (e.key === "Escape" || e.ctrlKey && e.key === "Enter") { e.preventDefault(); endEdit(); p.el.focus({ preventScroll: true }); } else if (e.ctrlKey && /^[sp]$/i.test(e.key)) { e.preventDefault(); e.key.toLowerCase() === "s" ? saveDoc(p.id) : endEdit().then(() => printPanel()); } };
  V.pick = null; V.edit = st; if (guides && guides.length) { V.live = { pane: p, i, guides }; setTimeout(() => { if (V.live && V.live.guides === guides) endLive(p, i); }, 1200); }
  p.dressOne(p.sheets.get(i)); st.fit(); input.focus({ preventScroll: true }); input.setSelectionRange(input.value.length, input.value.length); optionsPart();
}
async function endEdit(keep = true) { const st = V.edit; if (!st) return; V.edit = null; try { await st.done(keep); } finally { st.box.remove(); st.pane.d && st.pane.dress(); optionsPart(); } }
async function editLine(p, i, x, y) {
  const r = await vcall("edit_at", i, x, y); if (!r || r.no) return;
  const s = p.s, [x0, y0, x1, y1] = r.r, input = el("input.lineedit", { value: r.text, spellcheck: false }), lh = r.size * 1.25; input.style.cssText = `position:static;width:100%;height:100%;font-size:${r.size * s}px;color:${r.color}`;
  const w = Math.max(140, (x1 - x0) * s + 60), box = el("div.typebox", { style: `left:${(r.mid ? (x0 + x1) / 2 * s - w / 2 : x0 * s - 4)}px;top:${((y0 + y1) / 2 - lh / 2) * s - 3}px;width:${w}px;height:${lh * s + 6}px` }, input); if (r.mid) input.style.textAlign = "center";
  V.edit = { pane: p, i, box, input, v: 0, done: k => dcall(p.id, "edit_done", r.id, k ? input.value : r.text) };
  input.onkeydown = e => { e.stopPropagation(); if (e.key === "Enter" || e.key === "Escape") { endEdit(e.key === "Enter"); p.el.focus({ preventScroll: true }); } };
  p.dressOne(p.sheets.get(i)); input.focus({ preventScroll: true }); input.select();
}
function noteBox(p, i, x, y, m) {
  const g = p.geo[i], b = p.el.getBoundingClientRect(), X = b.left + g.x + x * p.s - p.el.scrollLeft, Y = b.top + g.y + y * p.s - p.el.scrollTop, t = el("textarea", { value: m ? m.text : "", rows: 5, style: "width:300px;background:var(--field);border-radius:10px;padding:8px 11px;box-shadow:inset 0 0 0 1px var(--line);resize:none;display:block;user-select:text", placeholder: tr("Write a note") });
  const done = () => { const v = t.value.trim(); shut(); if (m) v !== m.text && change(m.v, { text: v }); else if (v) vcall("add", { k: "note", slot: i, r: [x, y, x + 18, y + 18], text: v }); };
  setTimeout(() => { const q = pop({ getBoundingClientRect: () => ({ left: X + 8, right: X + 8, top: Y, bottom: Y + 8 }) }, el("div", el("b", { style: "display:block;margin-bottom:8px" }, tr("Note")), t, el("div.row", { style: "justify-content:flex-end;margin-top:10px" }, m && btn("Delete", () => { shut(); vcall("remove", [m.v]); unpick(); }, { cls: "link" }), el("span.grow"), btn("Cancel", shut), btn("Done", done, { cls: "blue" }))), { cls: "pane" }); if (q) q.stay = true; t.focus(); }, 0);
  t.onkeydown = e => { e.stopPropagation(); if (e.key === "Escape") shut(); else if (e.ctrlKey && e.key === "Enter") done(); };
}
function placeSign(png, to) {
  const p = pane(); if (!p) return; const im = new Image();
  im.onload = async () => {
    let i, r; const iw = im.naturalWidth, ih = im.naturalHeight;
    if (to) { i = to.i; const [a, b, c, d] = to.r, k = Math.min((c - a) / iw, (d - b) / ih), w = iw * k, h = ih * k; r = [(a + c - w) / 2, (b + d - h) / 2, (a + c + w) / 2, (b + d + h) / 2]; }
    else { i = p.cur; const [, pw, ph] = p.d.pages[i], k = Math.min(Math.min(170, pw * .35) / iw, Math.min(70, ph * .12) / ih), g = p.geo[i], lo = Math.max(0, (p.el.scrollTop - g.y) / p.s), hi = Math.min(ph, (p.el.scrollTop + p.el.clientHeight - g.y) / p.s), cy = (lo + hi) / 2, w = iw * k, h = ih * k; r = [(pw - w) / 2, cy - h / 2, (pw + w) / 2, cy + h / 2]; }
    setTool(null); const a = await vcall("add", { k: "sign", slot: i, r, png }); if (a && a.v) { pick(p, a.v); say("Drag your signature into place. Drag its corner to resize it.", true); } signsPart();
  };
  im.src = png;
}

// ---------- the tools' own choices
function setTool(k) { endEdit(); unpick(); if (pane()) pane().turned = null; turnPop(); V.tool = V.tool === k ? null : k; if (k && V.tool && pane()) { pane().text = null; } optionsPart(); V.panes.forEach(p => p.d && !p.d.locked && p.el.isConnected && p.dress());
  if (V.tool) say({ text: "Click where to type, or drag out a box.", draw: "Drag on the page to draw.", mark: "Drag over the words.", note: "Click where the note goes.", redact: "Drag over what to black out.", crop: "Drag a box around the part to keep.", edit: "Click a line of text to change it." }[V.tool], true); else say(""); }
let signsShown = false;
function signsPart() { signsShown = true; showSigns(UI.vsigns, png => placeSign(png)).then(() => UI.vsignBox.hidden = UI.vsigns.hidden); }
function optionsPart() {
  if (!UI.vopt) return; const m = picked(), k = V.edit && V.edit.color ? "text" : m ? { ink: "draw", tick: "draw" }[m.k] || m.k : V.tool, b = UI.vopt;
  for (const t in UI.vt) UI.vt[t].classList.toggle("on", V.tool === t); if (!signsShown) signsPart();
  const rows = [], plain = m ? !m.style : !vs("mark") || vs("mark") === "Highlight";
  if (!m && k === "draw") rows.push(seg(["Pen", "Line", "Arrow", "Box", "Tick"].map(v => [v, v]), vs("draw") || "Pen", v => { vset("draw", v); optionsPart(); }));
  if (!m && k === "mark") rows.push(seg(["Highlight", "Underline", "Strike"].map(v => [v, v]), vs("mark") || "Highlight", v => { vset("mark", v); optionsPart(); }));
  if (["text", "draw", "mark"].includes(k)) {
    const hl = k === "mark" && plain, now = m ? m.color : V.edit ? V.edit.color : hl ? hlColor() : inkColor();
    const set = c => { vset(hl ? "highlight" : "ink", c); if (V.edit && V.edit.color) { V.edit.color = c; V.edit.fit(); V.edit.input.focus(); } else if (m) change(m.v, { color: c }); optionsPart(); };
    const size = V.edit && V.edit.size || (m ? m.size : vs("text_size") || 12), step = d => { const n = d > 0 ? SIZES.find(z => z > size + .1) : [...SIZES].reverse().find(z => z < size - .1); if (!n) return; vset("text_size", n); if (V.edit && V.edit.color) { V.edit.size = n; V.edit.fit(); V.edit.input.focus(); } else if (m) change(m.v, { size: n }); optionsPart(); };
    const keep = { onmousedown: e => e.preventDefault() }, st = b2 => { b2.addEventListener("pointerdown", e => e.preventDefault()); return b2; };
    rows.push(el("div.row", keep, el("div.inks", (hl ? HILITES : INKS).map(c => el("button.inkb" + (c === now ? ".on" : ""), { type: "button", style: "background:" + c, ariaLabel: c, onclick: () => set(c) }))), k === "text" && [el("span.grow"), st(btn("", () => step(-1), { ic: "minus", tip: "Smaller text" })), el("b", { style: "width:26px;text-align:center" }, String(Math.round(size))), st(btn("", () => step(1), { ic: "plus", tip: "Bigger text" }))]));
    if (!m && k === "draw" && (vs("draw") || "Pen") === "Pen") { const s = sw(vs("snap") !== false, () => { vset("snap", vs("snap") === false); optionsPart(); }); rows.push(el("div.row", { style: "gap:12px" }, s, el("span", tr("Neaten circles, lines and ticks")))); }
  }
  if (m) rows.push(el("div.row", el("span.grow", tr({ text: "Text", ink: "Drawing", tick: "Tick", mark: "Highlight", sign: "Signature", note: "Note", redact: "Blacked out", edit: "Changed text" }[m.k])), (m.k === "text" || m.k === "note") && btn("Edit", () => { const p = pane(); m.k === "text" ? typeAt(p, m.slot, m.r[0], m.r[1], m) : noteBox(p, m.slot, m.r[0], m.r[1], m); }), btn("Delete", removeThing, { ic: "trash" })));
  b.hidden = !rows.length; b.replaceChildren(...rows);
}

// ---------- pages and the document
async function vdo(what, ...a) { if (pane()) pane().turned = null; turnPop(); await endEdit(); unpick(); const p = pane(); if (p) return vcall("do", what, [...p.sel], p.cur, ...a); }
async function removeThing() { await endEdit(); const m = picked(); if (m) { V.pick = null; await vcall("remove", [m.v]); optionsPart(); barPart(); } else vdo("delete"); }
function putPages(swap) { const p = pane(); endEdit().then(() => vcall("put", [...p.sel], p.cur, swap)); }
const chosen = p => [...p.sel].sort((a, b) => a - b).join();
/** A quarter turn for the chosen pages. "Rotate all" then pops up, until another page is chosen or something else is done (by design: no button of its own). */
async function rotate() {
  const p = pane(); if (!p) return; const key = chosen(p), t = p.turned, n = t && t.key === key && !t.all ? t.n + 1 : 1; await vdo("rotate");
  p.turned = p.sel.size < p.d.pages.length ? { key, n } : null; turnPop();
}
/** The other pages, turned as far as those were: one step to undo. */
async function rotateAll() { const p = pane(), t = p.turned; await vdo("turn_others", t.n); p.turned = { ...t, all: true }; turnPop(); }
function turnPop() {
  const p = pane(), old = $(".turnp"); if (p && p.turned && chosen(p) !== p.turned.key) p.turned = null; const t = p && p.turned; if (!t || !p.el.isConnected) return old && old.remove();
  const now = t.all ? "all" : "one"; if (old && old.now === now && old.for === p) return; if (old) old.remove();
  const b = el("div.turnp", { role: "status" }, t.all ? [el("span", tr("All pages rotated")), btn("Undo", () => vdo("undo"), { ic: "undo" })] : btn("Rotate all", rotateAll, { ic: "rotate_all" }));
  b.now = now; b.for = p; UI.panes.append(b); if ($("#toast")) $("#toast").remove(); /* (a tool's tip would lie right on it) */ b.style.left = p.el.offsetLeft + p.el.offsetWidth / 2 + "px";
}
function cropMenu() { if (V.tool === "crop") return setTool("crop"); const k = pane().sel.size, what = tr(k === 1 ? "this page" : `the ${k} chosen pages`); menu(UI.vt.crop, [{ text: "Trim white margins", d: `Cut the empty edges off ${what}`, go: () => vdo("trim") }, { text: "Draw the area to keep", d: `Drag a box; it's used for ${what}`, go: () => setTool("crop") }], { right: true }); }
function numbersPop() {
  const n = curDoc().numbers || {}; let w = n.where || "Bottom middle", s = n.style || "1"; const a = seg(["Bottom middle", "Bottom right", "Top right"].map(v => [v, v]), w, v => { w = v; a.set(v); }), b = seg([["1", "1"], ["Page 1 of 9", "Page 1 of 9"]], s, v => { s = v; b.set(v); });
  pop(UI.num, el("div", el("b", { style: "font-size:18px" }, tr("Page numbers")), el("p.small.muted", { style: "margin:2px 0 12px" }, tr("Shown on every page, and saved with the copy.")), a, el("div", { style: "margin-top:8px" }, b), el("div.row", { style: "margin-top:16px" }, curDoc().numbers && btn("Remove", () => { shut(); vcall("numbers", null, null); }, { cls: "link" }), el("span.grow"), btn("Cancel", shut), btn("Add numbers", () => { shut(); vcall("numbers", w, s); }, { cls: "blue" }))), { cls: "pane", right: true });
}
function passwordPop() {
  modal("Password", m => { const a = field("lock", { type: "password", placeholder: tr("Password") }), b = field("lock", { type: "password", placeholder: tr("The same again") }), why = el("p.small", { style: "color:var(--red);min-height:20px;margin-top:8px" }); b.style.marginTop = "8px";
    return el("div", { style: "width:380px" }, el("p.small.muted", { style: "margin-bottom:12px" }, tr("The saved copy asks for it when it's opened. Keep it somewhere safe: a lost password can't be recovered.")), a, b, why, el("div.btns.even", { style: "margin-top:8px" }, curDoc().pw && btn("Remove", () => { m.close(); vcall("password", ""); }), btn("Cancel", () => m.close()), btn("Set", () => { if (!a.input.value) { why.textContent = tr("Type a password first."); return; } if (a.input.value !== b.input.value) { why.textContent = tr("The two don't match."); return; } m.close(); vcall("password", a.input.value); }, { cls: "blue" }))); }, { clickOff: false });
}
function convertMenu(from) { menu(from, [[IMG, "To images", "PNG, JPG, TIFF and more"], [WORD, "To Office", "Word, Excel, PowerPoint"], [TEXT, "To text", "Text, web page, e-book"], [SPLIT, "Split", "Into pages or ranges"], [COMP, "Compress", "Make it smaller"], [MERGE, "Merge", "Join it with other PDFs"]].map(([a, t, d]) => ({ text: t, d, ic: "nav:" + a, go: async () => { await endEdit(); if ((curDoc().dirty || curDoc().photo) && !await saveDoc(V.cur)) return; S.action = a; showPage(); await vcall("convert", a); } })), { up: true, right: true }); }

// ---------- finding words
let findNo = 0;
async function find(q, quiet) {
  const n = ++findNo, p = pane(), u = UI; V.q = q = q.trim(); V.hits = []; V.hit = -1; u.cnt.textContent = ""; barPart(); if (!p) return; if (!q) return p.dress();
  const start = p.cur, N = p.d.pages.length; let shown = false;
  for (let a = 0; a < N; a += 15) { const r = await call("v:find", p.id, q, a, a + 15); if (n !== findNo) return; if (r && r.wait) { a -= 15; await new Promise(ok => setTimeout(ok, 400)); continue; } if (Array.isArray(r)) V.hits.push(...r); if (!shown) { const k = V.hits.findIndex(h => h[0] >= start); if (k >= 0) { shown = true; V.hit = k; quiet || goHit(); } } }
  if (!shown && V.hits.length) { V.hit = 0; quiet || goHit(); } hitWords(); p.dress();
}
function hitWords() { UI.cnt.textContent = V.q ? tr(V.hits.length ? `${V.hit + 1} of ${V.hits.length}` : "no matches") : ""; barPart(); }
function goHit() { const p = pane(), h = V.hits[V.hit], y = p.geo[h[0]].y + h[2] * p.s, t = p.el.scrollTop; if (y < t + 20 || y > t + p.el.clientHeight - 60) p.goto(h[0], h[2]); const x = p.geo[h[0]].x + h[1] * p.s; if (x < p.el.scrollLeft + 20 || x > p.el.scrollLeft + p.el.clientWidth - 60) p.el.scrollLeft = x - p.el.clientWidth / 3; p.dress(); }
function nextHit(d) { if (!V.hits.length) return; V.hit = (V.hit + d + V.hits.length) % V.hits.length; goHit(); hitWords(); }
function stepZoom(d, p = pane()) { if (!p) return; const now = p.s / UNIT * 100, z = d > 0 ? ZOOMS.find(v => v > now + 1) : [...ZOOMS].reverse().find(v => v < now - 1); if (z) p.setZoom(z); }

function setTwo(on) { endEdit(); vset("two", on); for (const p of V.panes.values()) { p.stay = performance.now() + 60; p.layout(); } viewPart(); }
/** Only the page, over the whole screen; the arrows and a way out show up when the mouse moves. */
function setFull(on) {
  const p = on ? pane() : V.fullP; if (!!V.full === on || on && (!p || curDoc().locked)) return;
  endEdit(); unpick(); if (V.tool) setTool(V.tool); shut(); V.full = on;
  if (on) { V.fullP = p; V.zoomWas = p.zoom; p.zoom = "page"; UI.main.append(UI.read); restRead(); } else { p.zoom = V.zoomWas; UI.read.remove(); clearTimeout(readT); }
  document.body.classList.toggle("reading", on); document.body.classList.remove("rest"); $$(".pgs", UI.panes).forEach(x => x.classList.toggle("me", x === p.el));
  p.stay = performance.now() + 700; post({ win: on ? "full" : "unfull" }); p.layout(); p.el.focus({ preventScroll: true });
}
let readT; const restRead = () => { document.body.classList.remove("rest"); clearTimeout(readT); readT = setTimeout(() => V.full && !UI.read.matches(":hover") && document.body.classList.add("rest"), 2200); };
addEventListener("pointermove", e => V.full && (e.movementX || e.movementY) && restRead());
function copyText(t) { const x = el("textarea", { value: t, style: "position:fixed;opacity:0" }); document.body.append(x); const was = document.activeElement; x.select(); document.execCommand("copy"); x.remove(); was && was.focus({ preventScroll: true }); }
addEventListener("keydown", e => {
  if (!UI.main || !isView() || S.quick || modals.length || popNow) return;
  const c = e.ctrlKey, k = e.key.toLowerCase(), typing = /^(INPUT|TEXTAREA)$/.test(e.target.tagName), d = curDoc(), p = pane(), H = p ? p.el.clientHeight : 0; let did = true;
  if (k === "f11" && d && !d.locked && p) setFull(!V.full); else if (V.full && k === "escape" && !p.text) setFull(false);
  else if (V.full && (c && /^[osrpfa]$/.test(k) || k === "delete" || k === "f3")) did = true; // (nothing that needs what's hidden)
  else if (p && p.slide && !typing && /^(pageup|pagedown| |arrowup|arrowdown|enter)$/.test(k)) p.step(k === "pageup" || k === "arrowup" || k === " " && e.shiftKey ? -1 : 1);
  else if (c && k === "o") call("v:browse"); else if (!d || d.locked || !p) return;
  else if (c && k === "s") saveDoc(V.cur); else if (c && k === "p") endEdit().then(() => printPanel()); else if (c && k === "f") { UI.find.input.focus(); UI.find.input.select(); }
  else if (k === "f3") nextHit(e.shiftKey ? -1 : 1); else if (c && (k === "+" || k === "=")) stepZoom(1); else if (c && k === "-") stepZoom(-1); else if (c && k === "0") p.setZoom("width");
  else if (typing) return;
  else if (c && k === "z") vdo(e.shiftKey ? "redo" : "undo"); else if (c && k === "y") vdo("redo"); else if (c && k === "r") rotate(); else if (k === "delete") removeThing();
  else if (c && k === "c") { const t = p.selText(); if (t) { copyText(t); say("Copied"); } } else if (c && k === "a") { (async () => { for (let i = 0; i < d.pages.length; i++) await p.known(i); const n = d.pages.length - 1; p.text = [[0, 0], [n, Math.max(0, (p.words.get(n) || []).length - 1)]]; p.dress(); })(); }
  else if (k === "escape") { if (V.edit) endEdit(); else if (V.pick) unpick(); else if (V.tool) setTool(V.tool); else if (p.text) { p.text = null; p.dress(); } }
  else if (e.target.tagName === "BUTTON" && (k === " " || k === "enter")) return;
  else if (k === "pageup") p.el.scrollTop -= H * .9; else if (k === "pagedown" || k === " ") p.el.scrollTop += H * .9 * (e.shiftKey ? -1 : 1); else if (k === "arrowup") p.el.scrollTop -= 60; else if (k === "arrowdown") p.el.scrollTop += 60;
  else if (k === "arrowleft") p.step(-1); else if (k === "arrowright") p.step(1); else if (k === "home") p.goto(0); else if (k === "end") p.goto(d.pages.length - 1); else did = false;
  if (did) e.preventDefault();
});

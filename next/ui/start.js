// Starting up: the frame and colours at once, the rest as soon as the tools are awake.
"use strict";
try { const b = JSON.parse(decodeURIComponent(location.hash.slice(1))); theme(b.T, b.dark); $("#app").append(el("aside.side"), el("main")); } catch (e) { /* no colours yet: the plain ones come with the state */ }

$$("#ctl i").forEach(i => i.onclick = () => post({ win: i.dataset.w }));
$("#grip").onpointerdown = e => e.button || post({ win: "corner" });
addEventListener("focus", () => document.body.classList.remove("away")); addEventListener("blur", () => document.body.classList.add("away"));
hear("zoomed", m => document.body.classList.toggle("big", m.on));
// a very different size all at once: say when it's drawn (the window holds the old picture until then)
hear("settle", m => { let n = 0; (function look() { if (Math.abs(innerWidth - m.w) < 3 && Math.abs(innerHeight - m.h) < 3 || ++n > 20) requestAnimationFrame(() => requestAnimationFrame(() => post({ settled: 1 }))); else requestAnimationFrame(look); })(); });

let early = null; // what changed before the page could be drawn
hear("fixed", m => { F = m.f; F.in = {}; for (const k of ["imgFormats", "imgSizes", "imgLimits", "office", "text", "zips", "colors", "languages"]) { F.in[k] = F[k]; F[k] = Object.fromEntries(F[k]); } setWords(F.words); if (early) { build(); render(early); early = null; isReady(); } });
hear("state", m => {
  Object.assign(S, m.s);
  if (!F || !UI.main) { early = [...(early || []), ...Object.keys(m.s)]; if (F) { build(); render(early); early = null; isReady(); } return; }
  render(Object.keys(m.s));
});
hear("words", m => { setWords(m.w); optKey = ""; UI.wasView = false; build(); render(Object.keys(S)); modals.length && (modals.slice().forEach(x => x.close()), settingsPanel()); });
hear("preview", () => preview());
hear("theme", m => theme(m.T, m.dark));
hear("trouble", m => console.error(m.text));
hear("box", async m => { const v = await ask(m.title, m.body, m.kind, m.buttons, m.detail); post({ answer: m.id, v }); });
hear("password", m => {
  let pw = null;
  modal(m.title, x => { const f = field("lock", { type: "password", placeholder: tr("Password") }); const go = () => { pw = f.input.value; if (pw) x.close(); };
    return el("div", el("p", { html: rich(m.text), style: "color:var(--sub);margin-bottom:12px" }), f, el("div.btns.even", btn("Cancel", () => x.close()), btn("Open", go, { cls: "blue" }))); },
  { clickOff: false, gone: () => post({ answer: m.id, v: pw }) });
});
hear("print_made", async m => { await ready; if (await openInViewer(m.path)) printPanel(m.more ? `The first of ${m.more + 1} files` : ""); });
hear("closing", () => { if ((S.docs || []).some(d => d.dirty)) post({ show: 1 }); return leaveAll().then(ok => ok && post({ quit: 1 })); });

// ---------- files dropped anywhere on the window
let over = 0;
const hasFiles = e => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
document.addEventListener("dragenter", e => { if (hasFiles(e)) { over++; document.body.classList.add("over"); } });
document.addEventListener("dragleave", e => { if (hasFiles(e) && --over <= 0) { over = 0; document.body.classList.remove("over"); } });
document.addEventListener("dragover", e => { e.preventDefault(); if (e.dataTransfer) e.dataTransfer.dropEffect = hasFiles(e) && !modals.length ? "copy" : "none"; });
document.addEventListener("drop", e => {
  e.preventDefault(); over = 0; document.body.classList.remove("over");
  const fs = [...(e.dataTransfer ? e.dataTransfer.files : [])];
  if (!fs.length || modals.length || !UI.main) return;
  if (S.quick) return callFiles("quick_take", fs);
  if (isView()) {
    const pdfs = fs.filter(f => /\.pdf$/i.test(f.name));
    if (!pdfs.length && fs.some(f => /\.(zip|rar|7z|tar|t?gz|tgz|bz2|xz|iso|cab|cbz)$/i.test(f.name))) { pickTool(F.unzip); return callFiles("add", fs); }
    if (!pdfs.length) return toast("Only PDFs open here. Pick another tool on the left for other files.");
    return callFiles("v:open", pdfs).then(v => v && v.id && showDoc(v.id));
  }
  callFiles("add", fs);
});

// ---------- keys on the tools' page (the viewer has its own)
addEventListener("keydown", e => {
  if (!UI.main || modals.length || /^(INPUT|TEXTAREA)$/.test(e.target.tagName)) return;
  if (S.quick) { if (e.key === "Escape") call("quick_close"); else if (e.key === "Enter" && e.target.tagName !== "BUTTON") call("quick_go"); return; }
  if (isView()) return;
  if (e.key === "Delete" && S.sel.length) call("remove", S.sel);
  else if (e.ctrlKey && e.key === "a") { choose(S.files.map(f => f.path)); e.preventDefault(); }
  else if (e.ctrlKey && e.key === "o") { call("browse"); e.preventDefault(); }
  else if ((e.key === "ArrowUp" || e.key === "ArrowDown") && S.files.length && !/^(A|BUTTON)$/.test(e.target.tagName)) {
    const i = clamp(S.files.findIndex(f => f.path === S.sel[0]) + (e.key === "ArrowUp" ? -1 : 1), 0, S.files.length - 1);
    choose([S.files[i].path]); UI.list.children[i].scrollIntoView({ block: "nearest" }); e.preventDefault();
  }
});
addEventListener("error", e => /ResizeObserver loop/.test(e.message) || post({ m: "page_error", a: [String(e.message) + " " + (e.error && e.error.stack || "")] }));
addEventListener("unhandledrejection", e => post({ m: "page_error", a: [String(e.reason && e.reason.stack || e.reason)] }));
post({ hello: 1 });

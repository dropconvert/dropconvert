// Quick Convert: one file in, one file out.
"use strict";
function buildQuick() {
  const u = UI;
  u.qhead = head(); u.qtop = el("div", { style: "display:contents" });
  u.qchips = el("div.chips"); u.qpath = el("span.path.cut"); u.qname = el("input", { spellcheck: false, ariaLabel: tr("File name") }); u.qsuf = el("span.suf"); u.qghost = el("span");
  u.qname.fit = () => { u.qghost.textContent = u.qname.value || " "; };
  u.qname.oninput = () => { u.qname.fit(); send(); }; const send = later(150, () => call("quick_set", "name", u.qname.value));
  u.qnext = el("button.chip", { type: "button", onclick: () => call("quick_set", "folder", "") }, el("span", tr("Next to original")));
  const nameBox = el("label.box.namebox", icon("file_full"), el("span.fit", u.qghost, u.qname), u.qsuf, icon("pencil")); nameBox.lastChild.classList.add("pen");
  u.qnote = el("span.small", { style: "color:var(--accent);font-family:var(--semi)" });
  u.qgoWords = [0, 1].map(i => el("span" + (i ? ".fill" : ""), icon("p_tray"), el("b", { style: "font:inherit" }, tr("Export").toUpperCase())));
  u.qgo = el("button.go", { type: "button", onclick: () => { send.stop(); call("quick_set", "name", u.qname.value); call("quick_go"); } }, u.qgoWords);
  u.qpick = el("div", { style: "display:grid;gap:11px" }, el("div.qrow", el("b", tr("Convert to")), u.qchips),
    el("div.qrow", el("b", tr("Save to")), el("div.qsave", el("div.box", icon("folder_full"), u.qpath, btn("Browse", () => call("quick_set", "folder"))), u.qnext, nameBox)),
    el("div.qend", el("div.row.grow", btn("Different file", () => call("quick_set", "again")), u.qnote), u.qgo));
  u.qdone = el("div", { style: "display:grid;gap:14px" });
  u.qlow = el("section.card", { id: "qlow" }, u.qpick, u.qdone);
  u.quick = el("div.page", { id: "quick", hidden: true }, u.qhead, u.qtop, u.qlow);
}
const qBrowse = () => call("quick_browse");
let qKey = "";
function quickPart() {
  const q = S.quick, u = UI;
  if (!q) { qKey = ""; return; }
  u.qhead.set("Quick Convert", "Add a file, convert, then export.");
  u.quick.classList.toggle("start", !q.file); u.qlow.hidden = !q.file;
  const key = JSON.stringify([q.file, q.target, q.saved, q.note && !q.file ? q.note : 0, S.dark, W.lang]);
  if (key !== qKey) {
    qKey = key;
    const tile = (letters, look) => el("div.sheet" + (letters.length > 4 ? ".long" : ""), { style: { from: "--c:var(--accent);--k:var(--accent2);--f:var(--on_accent)", to: "--c:var(--go);--k:var(--go_hover);--f:var(--on_go)", "?": "--c:var(--tint);--k:var(--tint_hover);--f:var(--muted)" }[look] }, letters);
    const side = (letters, look, name, sub) => el("div.one", tile(letters, look), el("b.cut", { title: name }, name), el("div.small.muted", sub || "\u00a0"));
    u.qtop.replaceChildren(q.file ? el("section.card.versus", side(q.file.kind.slice(0, 5), "from", q.file.name, q.file.size), el("div.arrow", icon("p_right")),
      q.saved ? side(q.target[1], "to", q.savedName, tr("Saved")) : q.target ? side(q.target[1], "to", tr(q.target[0])) : side("?", "?", tr("Convert it to?"), tr("Pick a type below")))
      : el("div.drop.big", { onclick: qBrowse }, el("i", icon("p_tray")), el("b", tr("Drop a file here")), el("span", tr("or click anywhere to choose it")), q.note && el("div.tip", { style: "margin:20px 18px 0;align-self:center;text-align:center" }, tr(q.note))));
    u.qchips.replaceChildren(...q.targets.map(([name, letters]) => el("button.chip" + (q.target && q.target[1] === letters ? ".on" : ""), { type: "button", onclick: () => call("quick_pick", letters) }, el("span", tr(name)))));
    u.qpick.hidden = !!q.saved; u.qdone.hidden = !q.saved;
    if (q.saved) u.qdone.replaceChildren(el("div.row", el("span", { style: "width:24px;height:24px;border-radius:50%;background:var(--go);color:var(--on_go);display:grid;place-items:center" }, icon("tick")), el("b.cut", { title: q.saved }, tr(q.savedWords))),
      el("div.qend", btn("Export another", () => call("quick_set", "again"), { ic: "p_tray" }), el("div.row", btn("Show in folder", () => call("show_recent", q.saved), { ic: "folder" }), el("button.go", { type: "button", onclick: () => openRecent(q.saved) }, el("span", tr("Open").toUpperCase())))));
  }
  if (q.file && !q.saved) lineNames(u.qpick, ".qrow > b", 104);
  u.qpath.textContent = q.folder || tr("Next to original"); u.qpath.title = q.folder; u.qnext.classList.toggle("on", !q.folder);
  if (document.activeElement !== u.qname) u.qname.value = q.name; u.qname.fit();
  u.qsuf.textContent = q.target ? "." + q.target[1].toLowerCase() : "";
  u.qnote.textContent = tr(q.note || ""); u.qgo.disabled = !q.target && !q.busy;
  u.qgo.classList.toggle("busy", q.busy); u.qgo.style.setProperty("--p", 100 * S.progress + "%");
}

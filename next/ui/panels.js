// The panels: Settings, profiles, help, updates, crop, signature, print.
"use strict";
/** "Check now" and what came of it; a newer version opens its own panel. */
function checkNow(daily) {
  let asked = false;
  const b = btn("Check now", () => { asked = true; call("update_check"); }), say = el("div.hint");
  UI.updCheck = () => {
    if (!b.isConnected && asked) return;
    const now = asked ? S.updateCheck : ""; b.disabled = now === "busy";
    const t = { busy: "Checking…", newest: "You have the newest version.", failed: "Couldn't reach GitHub. Try again later." }[now]; say.textContent = t ? tr(t) : ""; say.hidden = !t; // (only what came of it)
    if (now === "found") { asked = false; modals.length && modals[modals.length - 1].close(); updatePanel(); }
  };
  UI.updCheck();
  return [el("div.row", { style: "gap:8px;flex-wrap:wrap" }, daily, b), say];
}

function settingsPanel() {
  modal("Settings", () => {
    const s = S.set, set = (k, v) => call("set", k, v);
    const look = seg([["auto", "Match Windows"], ["light", "Light"], ["dark", "Dark"]], s.theme || "auto", v => { look.set(v); set("theme", v); });
    const style = seg([["slate", "Soft slate"], ["black", "True black"]], s.dark_style, v => { style.set(v); set("dark_style", v); });
    const own = !(s.color in F.colors), name = el("div.hint", tr(own ? "Custom" : s.color)), sws = el("div.sws");
    const mark = k => $$(".swatch", sws).forEach(b => { const on = b.key === k; b.classList.toggle("on", on); b.replaceChildren(...[on && icon("tick"), b.key === "" && el("input", { type: "color", value: own ? s.color : S.T.accent, ariaLabel: tr("Pick a color"), onchange: e => { mark(""); name.textContent = tr("Custom"); set("color", e.target.value); } })].filter(Boolean)); });
    sws.append(...F.in.colors.map(([k, c]) => Object.assign(el("button.swatch", { type: "button", ariaLabel: tr(k), tip: k, style: k === "Cream" ? "background:#f3e6cb;color:#7a4a26" : `background:${c[S.dark ? 1 : 0]};color:${S.dark ? "#14171d" : "#fff"}`, onclick: () => { mark(k); name.textContent = tr(k); set("color", k); } }), { key: k })),
      Object.assign(el("label.swatch", { tip: "Custom", style: "background:conic-gradient(#e5484d,#f5a524,#46a758,#0091ff,#8e4ec6,#e5484d);color:#fff" }), { key: "" }));
    mark(own ? "" : s.color);
    const lang = pickBtn(F.in.languages.map(x => x[0]).map(k => [k, ""]), s.language, v => { lang.set(v); set("language", v); }, k => F.languages[k]);
    const chip = (text, k) => { const c = switchChip(text, s[k], () => { const v = !S.set[k]; c.classList.toggle("is-on", v); c.ariaChecked = v; set(k, v); }, true); return c; };
    const signs = el("div"); showSigns(signs, null);
    const row = (t, ...e) => [el("b", tr(t)), el("div", ...e)];
    return el("div", el("div.set", row("Look", look), row("Dark mode", style), row("Color", sws, name), row("Language", lang), row("App menu", chip("Color-coded logo", "app_colors")), row("Signatures", signs),
      s.installed && row("Right-click", chip("Convert with DropConvert", "right_click")),
      row("Tray", chip("Keep by the clock when closed", "tray")),
      row("Updates", checkNow(chip("Check for Updates", "check_updates")))), el("hr", { style: "margin:18px 0 12px" }), el("div.small.muted.setfoot", el("span", `DropConvert ${F.version}`), "·", el("button.newsb", { type: "button", onclick: newsPanel }, tr("What's new")), "·", el("span", tr("Changes save by themselves"))));
  });
}
/** What changed in each version, in plain words (CHANGES in dropconvert.py). It never comes up by itself. */
function newsPanel() {
  modal("What's new", () => el("div.news", F.changes.map(([v, l]) => [el("h3", tr(`Version ${v}`)), el("ul", l.map(t => el("li", tr(t))))]), F.github && el("div.setfoot.newsfoot", el("button.newsb", { type: "button", onclick: () => call("v:link", F.github + "/releases") }, tr("All versions on GitHub")))));
}

/** The kept signatures as tiles; click(png) puts one on the page. */
async function showSigns(box, click) {
  const r = await call("v:signatures");
  const again = () => showSigns(box, click);
  box.replaceChildren(el("div.signs", { style: click ? "" : "grid-template-columns:repeat(3,120px)" }, r.kept.map(s => el("div.signt", { onclick: () => click && click(s.png), style: click ? "" : "box-shadow:0 0 0 1px var(--line)" }, el("img", { src: s.png, alt: "" }),
    el("button.xb", { type: "button", ariaLabel: tr("Forget this signature"), onclick: async e => { e.stopPropagation(); await call("v:forget_signature", s.path); again(); } }, icon("p_x"))))),
    click ? "" : btn(r.kept.length ? "Add another…" : "Add your signature…", () => signPanel(again, true), { ic: "sign" }));
  if (r.kept.length && !click) box.lastChild.style.marginTop = "10px";
  if (click) box.hidden = !r.kept.length;
}

/** Draw, type or bring a picture of a signature. done(png) */
async function signPanel(done, saving) {
  const r = await call("v:signatures");
  let mode = "draw", ink = "#111111", font = 0, keep = r.keep || saving, png = null, strokes = [], photo = null, name = r.name;
  modal(saving ? "Add a signature" : "Add your signature", m => {
    const pad = el("div.pad"), under = el("div.row", { style: "min-height:36px" }), use = btn(saving ? "Save" : "Use signature", () => { call("v:sign_keep", png, keep, mode === "type" ? name : ""); m.close(); done(png); }, { cls: "blue" });
    const got = p => { png = p; use.disabled = !p; };
    const tabs = seg([["draw", "Draw"], ["type", "Type"], ["photo", "Picture"]], mode, v => { mode = v; tabs.set(v); show(); });
    const inks = el("div.inks", ["#111111", "#1d4ed8", "#dc2626"].map(c => { const b = el("button.inkb" + (c === ink ? ".on" : ""), { type: "button", style: "background:" + c, ariaLabel: c, onclick: () => { ink = c; $$(".inkb", inks).forEach(x => x.classList.toggle("on", x === b)); show(true); } }); return b; }));
    const typed = later(90, async () => { const n = name, p = await call("v:sign_type", name, font, ink); if (mode !== "type" || n !== name) return; got(p); pad.replaceChildren(p ? el("img", { src: p, alt: "" }) : tr("Type your name below")); });
    const drawn = async () => { const p = await call("v:sign_draw", strokes, ink, 480, 190); if (mode === "draw") got(p); };
    function show(same) {
      if (!same) got(null);
      pad.style.cursor = mode === "draw" ? "crosshair" : "default";
      inks.style.visibility = mode === "photo" ? "hidden" : "";
      if (mode === "draw") {
        const cv = el("canvas", { width: 480 * devicePixelRatio, height: 190 * devicePixelRatio }), g = cv.getContext("2d");
        g.scale(devicePixelRatio, devicePixelRatio); g.lineWidth = 3; g.lineCap = g.lineJoin = "round"; g.strokeStyle = g.fillStyle = ink;
        const line = s => { g.beginPath(); g.moveTo(...s[0]); if (s.length === 1) g.lineTo(s[0][0] + .1, s[0][1]); for (let i = 1; i < s.length; i++) { const a = s[i - 1], b = s[i]; g.quadraticCurveTo(a[0], a[1], (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); } g.stroke(); };
        const paint = () => { g.clearRect(0, 0, 480, 190); strokes.forEach(line); };
        const hint = el("span", strokes.length ? "" : tr("Sign here"));
        pad.replaceChildren(hint, cv); paint(); if (strokes.length) drawn();
        cv.onpointerdown = e => { hint.textContent = ""; cv.setPointerCapture(e.pointerId); const s = [[e.offsetX, e.offsetY]]; strokes.push(s); paint();
          cv.onpointermove = q => { for (const k of q.getCoalescedEvents ? q.getCoalescedEvents() : [q]) { const l = s[s.length - 1]; if (Math.abs(k.offsetX - l[0]) + Math.abs(k.offsetY - l[1]) >= 2) s.push([k.offsetX, k.offsetY]); } paint(); };
          cv.onpointerup = () => { cv.onpointermove = cv.onpointerup = null; drawn(); }; };
        under.replaceChildren(el("span.small.muted.grow", tr("Hold the mouse button and sign.")), btn("Clear", () => { strokes = []; show(); }));
      } else if (mode === "type") {
        if (!same) { const f = field("text", { value: name, placeholder: tr("Type your name"), oninput: () => { name = f.input.value; typed(); } }); f.classList.add("grow"); under.replaceChildren(f, r.fonts > 1 ? btn("Change style", () => { font++; typed(); }) : ""); f.input.focus(); }
        typed();
      } else {
        got(photo); pad.replaceChildren(photo ? el("img", { src: photo, alt: "" }) : tr("Upload a picture of your signature"));
        under.replaceChildren(el("span.small.muted.grow", tr("Best on white paper.")), btn("Choose picture…", () => call("v:sign_photo")));
      }
    }
    hears.sign_photo = [x => { photo = x.img; if (mode === "photo" && m.box.isConnected) { show(); if (!photo) pad.textContent = tr(x.why); } }];
    const k = sw(keep, () => { keep = !keep; k.classList.toggle("on", keep); k.ariaChecked = keep; });
    show();
    return el("div", { style: "width:480px" }, el("div.row", { style: "justify-content:space-between" }, tabs, inks), pad, under,
      el("div.btns", !saving && el("label.row.left", { style: "margin-left:0" }, k, el("span", tr("Keep it on this PC"))), btn("Cancel", () => m.close()), use));
  }, { clickOff: false });
}

function helpPanel(from) {
  const upd = switchChip("Check for updates", S.set.check_updates, () => { const v = !S.set.check_updates; upd.classList.toggle("is-on", v); upd.ariaChecked = v; call("set", "check_updates", v); });
  const h = F.help, act = l => F.nav.find(n => n[1] === l)[0];
  pop(from, el("div", { style: "width:min(590px, 92vw)" }, el("div.cap", tr("What each tool does")), h.map(([l, d]) => el("div.item" + (act(l) === S.action && !S.quick ? ".on" : ""), { onclick: () => { shut(); pickTool(act(l)); } }, icon("nav:" + act(l)), el("span", { style: "font-family:var(--semi);width:122px;white-space:normal" }, tr(l)), el("span.small.muted", { style: "white-space:normal;flex:1;font-family:var(--ui,'Segoe UI')" }, tr(d)))),
    el("hr"), el("div.row", { style: "justify-content:space-between;padding:3px 11px 4px" }, el("span.small.muted", `DropConvert ${F.version}`), upd)), { right: true });
}

function profilePanel() {
  const body = el("div", { style: "width:350px" }); let gone = false;
  const draw = () => {
    const f = field("file_full", { placeholder: tr("Name this profile"), maxLength: 40, onkeydown: e => { e.key === "Enter" && save(); } }); f.classList.add("grow");
    const save = () => { const v = f.input.value.trim(); if (v) call("profile_save", v).then(draw); else f.input.focus(); };
    body.replaceChildren(el("b", { style: "font-size:18px;display:block;margin-bottom:8px" }, tr("Profiles")),
      S.profiles.length ? el("div", { style: "margin:0 -9px;max-height:380px;overflow:auto" }, F.nav.flatMap(([a, label]) => { const ps = S.profiles.filter(p => p.tool === a); return ps.length ? [el("div.group", el("b", tr(label)), el("span", ps.length), el("i")), ...ps] : []; }).map(p => {
        if (p.nodeType) return p; // (a heading for each tool: by design)
        const x = el("button.xb", { type: "button", ariaLabel: tr("Delete"), hidden: !gone, onclick: () => x.replaceWith(sure) }, icon("trash")), sure = btn("Delete", () => call("profile_delete", p.name).then(draw));
        sure.style.cssText = "color:var(--red);height:30px";
        return el("div.item" + (S.profile === p.name ? ".on" : ""), { onclick: e => { if (e.target.closest("button")) return; shut(); call("profile_load", p.name); } }, el("div.grow", el("div.cut", p.name), el("div.small.muted.cut", { style: "font-family:Segoe UI" }, tr(p.about))), S.profile === p.name && !gone && el("span.tick", icon("tick")), x);
      })) : el("p.small.muted", { html: rich("**Save your setup**, then load it in one click: the tool, format, quality, page size and folder.") }),
      S.profiles.length ? el("div", { style: "text-align:right;margin-top:4px" }, btn(gone ? "Done" : "Delete a profile", () => { gone = !gone; draw(); }, { cls: "link" })) : "",
      el("hr", { style: "margin:11px 0" }), S.profiles.length < F.maxProfiles ? el("div.row", f, btn("Save", save, { cls: "blue" })) : el("p.small.muted", tr("That's the most profiles. Delete one to save another.")));
  };
  draw();
  const p = pop(UI.prof, body, { cls: "pane", right: true });
  if (p && !S.profiles.length) $("input", body).focus();
}

function updatePanel() {
  const i = S.update; if (!i) return;
  const lines = (i.notes || "").split("\n").map(l => l.trim()).filter(l => l && l[0] !== "#").map(l => l.replace(/^[-*•\s]+/, "").replace(/\*\*/g, "")).slice(0, 8);
  UI.updNote = el("p.small.muted", { style: "margin-top:10px" }, tr(S.updateNote));
  pop(UI.upd, el("div", { style: "width:330px" }, el("div.row", { style: "gap:12px" }, (() => { const l = icon("logo", "0 0 256 256"); l.style.cssText = "width:40px;height:40px"; return l; })(), el("div", el("b", { style: "font-size:20px" }, tr("Update ready")), el("div.small.muted", tr(`Version ${i.version}  ·  you have ${F.version}`)))),
    lines.length ? [el("div.cap", { style: "padding:14px 0 4px" }, tr("What's new")), el("ul", { style: "padding-left:18px;color:var(--sub)" }, lines.map(l => el("li", tr(l))))] : null,
    el("div.row", { style: "justify-content:space-between;margin-top:16px" }, btn("Later", () => { shut(); call("update_later"); }), btn("Update now", () => call("update_now"), { cls: "blue" })), UI.updNote), { cls: "pane", up: true });
  if (popNow) popNow.stay = true;
}

// ---------- cropping a picture
async function cropPanel() {
  const r = await call("crop_open", Math.min(innerWidth - 160, 1100), Math.min(innerHeight - 270, 760));
  if (!r || !r.img) return;
  modal("Crop", m => {
    let b = [...r.box], ratio = r.own ? r.own[0] / r.own[1] : 0;
    const hole = el("div.hole", ["nw", "ne", "sw2", "se"].map(c => el("div.c." + c))), size = el("span.small.left", { style: "color:var(--sub);font-family:var(--semi);margin-left:0;align-self:center" });
    const put = () => { hole.style.cssText = `left:${b[0] * 100}%;top:${b[1] * 100}%;width:${(b[2] - b[0]) * 100}%;height:${(b[3] - b[1]) * 100}%`; size.textContent = `${Math.round((b[2] - b[0]) * r.full[0])} × ${Math.round((b[3] - b[1]) * r.full[1])}${r.own ? ` → ${r.own[0]} × ${r.own[1]}` : ""} px`; };
    const box = el("div.crop", { style: `width:${r.w / devicePixelRatio}px;height:${r.h / devicePixelRatio}px` }, el("img", { src: r.img, alt: "", style: "width:100%;height:100%" }), hole);
    const shape = v => { ratio = v; if (!v) return; const W = r.full[0], H = r.full[1]; let w = 1, h = W / v / H; if (h > 1) { h = 1; w = H * v / W; } b = [(1 - w) / 2, (1 - h) / 2, (1 + w) / 2, (1 + h) / 2]; put(); };
    box.onpointerdown = e => {
      const q = box.getBoundingClientRect(), at = e2 => [(e2.clientX - q.left) / q.width, (e2.clientY - q.top) / q.height], s = at(e), b0 = [...b], c = e.target.classList.contains("c") ? e.target.classList[1] : e.target === hole ? "move" : "new";
      e.preventDefault(); box.setPointerCapture(e.pointerId);
      box.onpointermove = e2 => {
        const p = at(e2).map(v => clamp(v, 0, 1)), d = [at(e2)[0] - s[0], at(e2)[1] - s[1]], min = 0.02;
        if (c === "move") { const w = b0[2] - b0[0], h = b0[3] - b0[1], x = clamp(b0[0] + d[0], 0, 1 - w), y = clamp(b0[1] + d[1], 0, 1 - h); b = [x, y, x + w, y + h]; return put(); }
        let ax = c === "new" ? clamp(s[0], 0, 1) : /w/.test(c) && c !== "new" ? b0[2] : b0[0], ay = c === "new" ? clamp(s[1], 0, 1) : c[0] === "n" ? b0[3] : b0[1], [px, py] = p;
        if (ratio) { const k = r.full[0] / r.full[1] / ratio, sx = Math.sign(px - ax) || 1, sy = Math.sign(py - ay) || 1; let w = Math.abs(px - ax), h = w * k; const maxH = sy > 0 ? 1 - ay : ay; if (h > maxH) { h = maxH; w = h / k; } px = ax + sx * w; py = ay + sy * h; }
        const n = [Math.min(ax, px), Math.min(ay, py), Math.max(ax, px), Math.max(ay, py)];
        if (n[2] - n[0] >= min && n[3] - n[1] >= min) { b = n; put(); }
      };
      box.onpointerup = () => { box.onpointermove = box.onpointerup = null; };
    };
    // (as it was in the old app, by design: Free, Square, 4:3, 16:9; on their side for upright pictures)
    const up = r.full[1] > r.full[0], k = v => up ? 1 / v : v;
    const shapes = seg([[0, "Free"], [1, "Square"], [k(4 / 3), "4:3"], [k(16 / 9), "16:9"]], 0, v => { shapes.set(v); shape(v); });
    put();
    return el("div", !r.own && el("div", { style: "display:flex;margin-bottom:14px" }, shapes), el("div", { style: "display:grid;place-items:center;min-width:480px" }, box),
      el("div.btns", size, btn("Reset", () => { if (r.own) return shape(ratio); ratio = 0; shapes.set(0); b = [0, 0, 1, 1]; put(); }), btn("Crop", () => { m.close(); call("crop", r.file, b).then(preview); }, { cls: "blue" })));
  }, { clickOff: true });
}

// ---------- a finished file, shown in a card (it only leaves the app when asked to)
async function peekPanel(path) {
  const k = devicePixelRatio, W = Math.min(innerWidth - 150, 980), H = Math.min(innerHeight - 250, 760); let at = 0, count = 1, wheel = 0;
  const well = el("div.peek"), info = el("span.small.left", { style: "color:var(--sub);margin-left:0;align-self:center" }), no = el("span", { style: "min-width:104px;text-align:center" });
  const L = btn("", () => go(-1), { ic: "prev", tip: "Previous page" }), R = btn("", () => go(1), { ic: "next", tip: "Next page" }), pager = el("div.pill", { hidden: true, style: "margin:12px auto 0" }, L, no, R);
  const show = async () => {
    const r = await call("peek", path, at, Math.floor(W * k), Math.floor(H * k)) || {};
    if (r.wait && well.isConnected) setTimeout(show, 700);
    count = r.count || 1; if (r.img) at = r.page;
    pager.hidden = count < 2; no.textContent = tr(`Page ${at + 1} of ${count}`); L.disabled = !at; R.disabled = at >= count - 1;
    info.textContent = [r.info, r.size].filter(Boolean).join("  ·  ");
    if (r.img) { const im = new Image(); im.src = r.img; im.alt = ""; im.style.cssText = `width:${r.w / k}px;height:${r.h / k}px`; await im.decode().catch(() => 0); well.replaceChildren(im); }
    else well.replaceChildren(el("div.none", el("div.ico", icon(r.icon ? "nav:" + F.media : "file_full")), el("b", tr(r.msg || "")), el("span", tr(r.sub || ""))));
  };
  const go = d => { const n = clamp(at + d, 0, count - 1); if (n !== at) { at = n; show(); } };
  well.addEventListener("wheel", e => { wheel += e.deltaY; if (Math.abs(wheel) >= 60) { go(wheel > 0 ? 1 : -1); wheel = 0; } }, { passive: true });
  await show();
  const card = modal(base(path), m => { m.keys = e => { if (e.key === "ArrowRight" || e.key === "PageDown") go(1); else if (e.key === "ArrowLeft" || e.key === "PageUp") go(-1); }; m.box.addEventListener("keydown", m.keys);
    return el("div", well, pager, el("div.btns", info, btn("Show in folder", () => call("show_recent", path)), btn("Open in its own app", () => { m.close(); call("open_outside", path); }))); }, { cls: "peekbox" });
  card.box.tabIndex = -1; card.box.focus({ preventScroll: true }); // (so the arrow keys turn its pages)
}

// ---------- printing
async function printPanel(note) {
  const d = curDoc(); if (!d) return;
  const r = await vcall("printers"); if (!r || r.no) return;
  const o = { printer: r.now, copies: 1, color: true, both: false, fit: true }; let which = "All", all = false, can = r.can || {};
  modal("Print", m => {
    const list = el("div"), why = el("p.small", { style: "color:var(--red);min-height:20px;margin-top:8px" }), go = btn("Print", start, { cls: "blue" });
    const names = [o.printer, ...r.names.filter(n => n !== o.printer)].filter(Boolean);
    const pick = async n => { o.printer = n; can = await call("v:printer", n) || {}; show(); };
    const row = (t, e) => { const x = [el("b", tr(t)), el("div.row", e)]; return x; };
    const range = field("file_full", { placeholder: "1-3, 5" }); range.style.width = "150px"; range.hidden = true;
    const w = seg([["All", "All"], ["This page", "This page"], ["Choose", "Choose"]], which, v => { which = v; w.set(v); range.hidden = v !== "Choose"; if (v === "Choose") range.input.focus(); });
    const n = el("b", { style: "width:34px;text-align:center" }, "1"), step = k => { o.copies = clamp(o.copies + k, 1, 99); n.textContent = o.copies; };
    const color = seg([[true, "Color"], [false, "Black & white"]], true, v => { o.color = v; color.set(v); }), sides = seg([[false, "One side"], [true, "Both sides"]], false, v => { o.both = v; sides.set(v); }), fit = seg([[true, "Fit to page"], [false, "Actual size"]], true, v => { o.fit = v; fit.set(v); });
    const rc = row("Color", color), rs = row("Sides", sides);
    function show() {
      list.replaceChildren(...(names.length ? (all ? names : names.slice(0, 3)).map(x => el("div.prn" + (x === o.printer ? ".on" : ""), { onclick: () => pick(x) }, icon("print"), el("span.grow.cut", x), x === o.printer && icon("tick"))) : [el("p.muted", { html: rich("**No printers found.** Add one in Windows Settings, then try again.") })]),
        names.length > 3 && !all ? btn(`More printers (${names.length - 3})`, () => { all = true; show(); }, { cls: "link" }) : "");
      rc.concat().forEach(e => e.hidden = !can.color); rs.forEach(e => e.hidden = !can.both); go.disabled = !o.printer;
    }
    async function start() {
      go.disabled = true;
      const x = await vcall("print", which, range.input.value, doc(d.id).cur, { ...o, color: o.color && !!can.color, both: o.both && !!can.both });
      if (x && x.why) { why.textContent = tr(x.why); go.disabled = false; return; }
      m.close(); if (x && x.ok) say(`Sending to ${o.printer}…`, true);
    }
    hears.print_setup = [x => { o.copies = clamp(x.copies, 1, 99); n.textContent = o.copies; o.color = x.color; o.both = x.both; color.set(x.color); sides.set(x.both); }];
    show();
    return el("div", { style: "width:470px" }, el("p.small.muted.cut", { style: "margin:-10px 0 12px" }, d.name + (note ? "  ·  " + tr(note) : "")), list,
      el("div.set", { style: "min-width:0;margin-top:16px;grid-template-columns:90px 1fr" }, row("Pages", [w, range]), row("Copies", [btn("", () => step(-1), { ic: "minus" }), n, btn("", () => step(1), { ic: "plus" })]), rc, rs, row("Size", fit)), why,
      el("div.btns", { style: "margin-top:8px" }, btn("Printer settings…", () => call("v:print_setup", o.printer), { cls: "link left" }), btn("Cancel", () => m.close()), go));
  });
}

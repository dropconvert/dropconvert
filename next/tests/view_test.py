"""The viewer, used like a person would, and what ends up in the saved file."""
from look import *
import pymupdf as fitz
part = sys.argv[1]
T = os.path.join(OUT, "view_" + part); shutil.rmtree(T, ignore_errors=True); os.makedirs(T)
A = shutil.copy(D + "Garden planner.pdf", os.path.join(T, "Garden.pdf")); B = shutil.copy(A, os.path.join(T, "Second.pdf"))
S1 = os.path.join(T, "saved.pdf")
def pt(d, i, x, y):
    return d.js("const p=pane(),g=p.geo[%d],b=p.el.getBoundingClientRect();return [b.left+g.x+%f*p.s-p.el.scrollLeft,b.top+g.y+%f*p.s-p.el.scrollTop]" % (i, x, y))
def marks(d): return d.js("curDoc().marks")
def save(d, to=S1):
    d.pick(to); d.key("s", 2); d.wait("curDoc() && !curDoc().dirty", 6); d.settle(200); return fitz.open(to)
def opened(d, *ps):
    d.js("UI.links[9].click(); return 1"); d.drop(ps); d.wait("pane() && pane().sheets.size && [...pane().sheets.values()][0].key", 6); d.settle(300)
with Look(name="view_" + part) as d:
    opened(d, A)
    if part == "a":
        d.ok("opened", d.js("curDoc().pages.length") == 4)
        d.click("text=Text"); d.click(pt(d, 0, 80, 520)); d.type("Hello there"); d.key("Escape"); d.settle(200); m = marks(d); d.ok("typed", len(m) == 1 and m[0]["text"] == "Hello there", m)
        d.shot("tv_text"); d.click("text=Text"); d.click(pt(d, 0, 100, m[0]["r"][1] + 6)); d.ok("picked", d.js("!!V.pick")); d.shot("tv_pick")
        r0 = marks(d)[0]["r"]; d.drag(pt(d, 0, 100, r0[1] + 6), pt(d, 0, 200, r0[1] + 46)); r1 = marks(d)[0]["r"]; d.ok("dragged", 90 < r1[0] - r0[0] < 110, (r0, r1))
        d.key("z", 2); d.ok("undo", abs(marks(d)[0]["r"][0] - r0[0]) < 1); d.key("y", 2); d.ok("redo", marks(d)[0]["r"][0] - r0[0] > 80)
        d.click(pt(d, 0, 200, r1[1] + 6)); d.ok("picked again", d.js("!!V.pick"), d.js("[V.tool,!!V.edit,modals.length]")); d.shot("tv_again"); d.click('#vtools [data-tip="Bigger text"]'); d.ok("bigger", marks(d)[0]["size"] == 14, marks(d)); d.click(".inkb:nth-child(3)"); d.ok("red", marks(d)[0]["color"] == "#dc2626")
        d.key("Escape"); d.click("text=Draw"); d.click("text=Arrow"); d.drag(pt(d, 0, 300, 560), pt(d, 0, 420, 562)); m = marks(d); d.ok("arrow, straightened", len(m) == 2 and m[1].get("arrow") and abs(m[1]["pts"][0][1] - m[1]["pts"][1][1]) < .5, m[1:]); d.js("pane().el.scrollTop=300;return 1"); d.settle(200); d.click("text=Box"); d.drag(pt(d, 0, 300, 600), pt(d, 0, 420, 640)); d.click("text=Tick"); d.click(pt(d, 0, 450, 620)); d.ok("box and tick", len(marks(d)) == 4, [(m["k"],m["r"]) for m in marks(d)]); d.shot("tv_box")
        d.click("text=Pen"); d.drag(pt(d, 0, 60, 640), pt(d, 0, 200, 646)); d.ok("pen", len(marks(d)) == 5)
        d.key("Home"); d.settle(200); d.click("text=Highlight"); d.drag(pt(d, 0, 62, 85), pt(d, 0, 370, 85)); m = marks(d); d.ok("highlight", len(m) == 6 and m[5]["k"] == "mark", m[5:]); d.click("text=Underline"); d.drag(pt(d, 0, 62, 117), pt(d, 0, 290, 117)); d.ok("underline", marks(d)[-1].get("style") == "under"); d.shot("tv_marks")
        d.click("text=Note"); d.click(pt(d, 0, 520, 90)); d.type("Water these first"); d.shot("tv_note"); d.click("text=Done"); d.ok("note", marks(d)[-1]["k"] == "note"); d.click("text=Note")
        d.click("text=Edit text"); d.click(pt(d, 0, 100, 85)); d.shot("tv_edit"); d.js("document.activeElement.select();return 1"); d.type("Summer garden planner"); d.key("Enter"); d.settle(300); d.ok("words changed", marks(d)[-1]["k"] == "edit", marks(d)[-1]); d.shot("tv_edited")
        x = save(d); t = x[0].get_text(); d.ok("saved: typed, changed", "Hello there" in t and "Summer garden" in t and "Spring garden" not in t, t[:200]); d.ok("saved: notes", sorted(a.type[1] for a in x[0].annots()) == ["Highlight", "Text", "Underline"], [a.type for a in x[0].annots()]); x.close(); d.ok("carries on with the saved copy", d.js("curDoc().name") == "saved.pdf")
    if part == "b":
        d.click("text=Redact"); d.drag(pt(d, 0, 55, 66), pt(d, 0, 385, 98)); d.ok("blacked out", marks(d)[-1]["k"] == "redact"); d.click("text=Redact")
        d.click(".th:nth-child(2)"); d.click("text=Rotate"); d.ok("rotated", d.js("curDoc().pages[1][1]>curDoc().pages[1][2]")); d.click("text=Duplicate"); d.ok("duplicated", d.js("curDoc().pages.length") == 5); d.click("text=Blank"); d.ok("blank", d.js("curDoc().pages.length") == 6); d.key("Delete"); d.ok("deleted", d.js("curDoc().pages.length") == 5)
        a = d.js("curDoc().pages.map(p=>p[0])"); d.drag(".th:nth-child(4)", ".th:nth-child(1) .im"); b = d.js("curDoc().pages.map(p=>p[0])"); d.ok("page dragged up", a != b, (a, b)); d.shot("tv_pages")
        d.click("text=Numbers"); d.click("text=Page 1 of 9"); d.click("text=Add numbers"); d.settle(300); d.ok("numbers", d.js("!!curDoc().numbers")); d.click("text=Crop"); d.click(".pop .item"); d.settle(200); d.ok("trimmed", "rimmed" in d.js("UI.vnote.textContent + ($('#toast')||{textContent:''}).textContent"), d.js("UI.vnote.textContent"))
        d.pick([B]); d.click("text=Insert"); d.settle(300); d.ok("inserted", d.js("curDoc().pages.length") == 9, d.js("curDoc().pages.length")); d.pick(os.path.join(T, "ex.pdf")); d.click("text=Extract"); d.settle(300); d.ok("extracted", os.path.exists(os.path.join(T, "ex.pdf")))
        d.click("text=Password"); d.type("abc"); d.click(".modal .box:nth-of-type(2) input"); d.type("abc"); d.click("text=Set"); x = save(d); d.ok("saved with a password", x.needs_pass and x.authenticate("abc")); t = "".join(p.get_text() for p in x); d.ok("numbers in it", "Page 1 of 9" in t, [len(p.get_text()) for p in x]); d.ok("redacted words gone", t.count("Spring garden") == 1, t.count("Spring garden")); x.close()
        d.click(".tab .xb"); d.settle(200); d.drop([S1]); d.settle(300); d.ok("asks for the password", d.js("curDoc().locked")); d.look("tv_lock"); d.click(".lock input"); d.type("no"); d.key("Enter"); d.ok("wrong one", "didn't work" in d.js("UI.lock.textContent")); d.js("document.querySelector('.lock input').select();return 1"); d.type("abc"); d.key("Enter"); d.settle(400); d.ok("unlocked", d.js("!curDoc().locked"))
    if part == "c":
        d.key("f", 2); d.type("garden"); d.settle(500); n = d.js("V.hits.length"); d.ok("find", n >= 1, n); d.shot("tv_find"); d.key("Escape")
        d.click(pt(d, 0, 100, 85), 2); d.ok("double-click picks a word", d.js("pane().selText()") == "Spring", d.js("pane().selText()")); d.drag(pt(d, 0, 62, 85), pt(d, 0, 370, 85)); d.ok("drag picks a line", d.js("pane().selText()") == "Spring garden planner", d.js("pane().selText()"))
        d.key("End"); d.settle(200); d.ok("End goes to the last page", d.js("pane().cur") == 3); d.key("Home"); d.click('[data-tip^="Zoom in"]'); d.settle(300); z = d.js("UI.zoom.textContent"); d.ok("zoom", z.endswith("%"), z); d.click("#zoom"); d.click("text=Fit page"); d.settle(300)
        d.click('.vfoot [data-tip="Dark pages"]'); d.settle(200); d.look("tv_dark"); d.click('.vfoot [data-tip="Dark pages"]')
        d.drop([B]); d.settle(400); d.ok("second tab", d.js("S.docs.length") == 2); d.click(".tab:nth-child(1)"); d.settle(500); d.ok("side by side", d.js("V.shown.length") == 2); d.look("tv_two"); d.click("text=Rotate"); d.ok("only the one in use changes", d.js("S.docs.map(x=>x.dirty)") == [True, False], d.js("S.docs.map(x=>x.dirty)"))
        d.click(".tab.on .xb"); d.settle(200); d.ok("closing asks", d.js("modals.length") == 1); d.shot("tv_ask"); d.click("text=Don't save"); d.settle(300); d.ok("closed", d.js("S.docs.length") == 1)
        d.click("text=Sign"); b = d.at(".pad"); d.drag((b[2] + 80, b[3] + 110), (b[2] + 200, b[3] + 60)); d.drag((b[2] + 200, b[3] + 60), (b[2] + 340, b[3] + 120)); d.settle(200); d.shot("tv_sign"); d.click("text=Use signature"); d.settle(500); d.ok("signed", marks(d)[-1]["k"] == "sign"); d.shot("tv_signed"); d.ok("kept for next time", d.js("!UI.vsignBox.hidden")); w0 = marks(d)[-1]["r"]; d.drag(".hd", [d.at(".hd")[0] + 60, d.at(".hd")[1] + 30]); w1 = marks(d)[-1]["r"]; d.ok("resized", w1[2] - w1[0] > w0[2] - w0[0] + 5, (w0, w1))
        x = save(d); d.ok("signature saved", len(x[0].get_images()) == 2, x[0].get_images()); x.close(); d.click("#vtools .go"); d.click("text=To images"); d.settle(400); d.ok("on to another tool", d.js("S.action") == "PDF to images" and d.js("S.files.length") == 1, d.js("[S.action,S.files.length]"))
    if part == "d":
        F0 = os.path.join(T, "form.pdf"); sys.path.insert(0, os.path.join(ROOT, "tests")); import make_form; make_form.make(F0) if hasattr(make_form, "make") else None
        d.drop([F0]); d.settle(600); fs = d.js("[...document.querySelectorAll('.fld')].map(x=>[x.fld.kind,x.fld.name,x.fld.xref])"); d.ok("form boxes", len(fs) > 3, fs); d.shot("tv_form")
        kinds = [k[0] for k in fs]; i = kinds.index("text") + 1; J = "[...document.querySelectorAll('.fld')]"
        d.click(d.js("const r=%s[%d].getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]" % (J, i - 1))); d.type("Robin Reed"); d.key("Tab"); d.settle(200); d.ok("Tab goes to the next box", d.js("document.activeElement.tagName") in ("INPUT", "TEXTAREA")); d.type("12 Elm St"); d.key("Escape") if 0 else d.js("document.activeElement.blur();return 1"); d.settle(200)
        c = kinds.index("check"); d.click(d.js("const r=%s[%d].getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]" % (J, c))); d.settle(300); d.shot("tv_filled"); x = save(d); v = {w.field_name: w.field_value for p in x for w in p.widgets()}; d.ok("form saved", "Robin Reed" in v.values() and "12 Elm St" in v.values(), v); x.close()
    print(part, "fails:", d.fails)

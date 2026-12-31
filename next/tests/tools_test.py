"""Every tool, from dropping files in to the finished file, on the real page."""
from look import *
import pymupdf as fitz
part = sys.argv[1]
T = os.path.join(OUT, "tools_" + part); shutil.rmtree(T, ignore_errors=True); os.makedirs(T)
SRC = os.path.join(T, "in"); shutil.copytree(D, SRC); f = lambda n: os.path.join(SRC, n)
O = os.path.join(T, "out"); os.makedirs(O)
made = lambda: sorted(os.path.relpath(os.path.join(a, x), O).replace("\\", "/") for a, _, xs in os.walk(O) for x in xs)
def go(d, secs=25):
    d.click("#go" if d.js("!!document.querySelector('#go')") else "#tools .go"); ok = d.wait("!S.converting && S.status.kind!='idle'", secs); d.settle(100); return ok
def clear():
    for n in os.listdir(O): p = os.path.join(O, n); shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
with Look(name="tools_" + part, settings={"out_dir": O}) as d:
    d.js("await call('folder', %s); return 1" % json.dumps(O))
    if part == "a":
        d.drop([f("Garden planner.pdf"), f("Sunset hills.jpg"), f("Lake morning.jpg")]); d.ok("three files listed", d.js("S.files.length") == 3)
        d.ok("export to PDF", go(d) and made() == ["Combined.pdf"], made()); x = fitz.open(os.path.join(O, "Combined.pdf")); d.ok("six pages in it", x.page_count == 6, x.page_count); x.close()
        d.shot("t_done"); d.ok("says where", "Saved" in d.js("S.status.text"), d.js("S.status")); clear()
        d.drag(".file:nth-child(3) .n", ".file:nth-child(1) .n"); d.ok("dragged to the top", d.js("S.files[0].name") == "Lake morning.jpg", d.js("S.files.map(x=>x.name)"))
        d.click(".file:nth-child(2) .xb"); d.ok("X takes one off", d.js("S.files.length") == 2)
        d.click("#tools .sw"); go(d); d.ok("one PDF per file", len(made()) == 2, made()); clear()
        d.click(".namebox"); d.js("UI.name.select(); return 1"); d.type("Holiday"); d.settle(300); d.click("#tools .sw"); go(d); d.ok("own name", made() == ["Holiday.pdf"], made()); clear()
        d.add([f("Garden planner.pdf")]); d.click("text=To images"); d.click("text=JPG"); d.click("text=150 dpi"); d.click(".file:nth-child(3)"); go(d); d.ok("images", any(m.endswith(".jpg") for m in made()), made()); d.ok("pixel line", "1275" in d.js("S.pxLine"), d.js("S.pxLine")); clear()
        d.click("text=Black & white"); d.ok("black & white on", d.js("S.opts.img_grey")); d.click("text=More"); d.click("text=HEIC"); d.ok("More menu picks HEIC", d.js("S.opts.img_fmt") == "HEIC"); go(d); d.ok("HEIC made", any(m.lower().endswith(".heic") for m in made()), made()); clear()
    if part == "b":
        d.drop([f("Garden planner.pdf")])
        for n, end in (("PDF to Office", ".docx"), ("PDF to text", ".txt")):
            d.click("text=" + n); go(d); d.ok(n, any(m.endswith(end) for m in made()), made())
        d.click("text=PDF to Office"); d.click("text=Excel"); go(d); d.click("text=PowerPoint"); go(d); d.ok("Excel and PowerPoint", {m[-5:] for m in made()} >= {".xlsx", ".pptx"}, made()); clear()
        d.click("text=PDF to text"); d.click("text=Web page"); go(d); d.click("text=E-book"); go(d); d.ok("web page and e-book", {os.path.splitext(m)[1] for m in made()} >= {".html", ".epub"}, made()); clear()
        d.click("text=Split"); d.click("text=Page ranges"); d.js("document.querySelector('#opts input').select(); return 1"); d.click("#opts input"); d.js("document.activeElement.select(); return 1"); d.type("1-2, 4"); d.settle(300); go(d); d.ok("split by ranges", len(made()) == 2, made()); clear()
        d.click("text=Compress"); go(d); d.ok("smaller PDF", len(made()) == 1, made()); clear(); d.click("text=ZIP"); go(d); d.ok("zip", any(m.endswith(".zip") for m in made()), made()); z = os.path.join(T, "x.zip"); shutil.move(os.path.join(O, made()[0]), z)
        d.click("text=Merge"); go(d); d.ok("one PDF can't merge: says so", d.wait("modals.length==1", 6)); d.shot("t_box"); d.key("Enter"); d.ok("box closed", d.wait("modals.length==0", 3)); d.js("await call('add',%s);return 1" % json.dumps([f("Garden planner.pdf"), shutil.copy(f("Garden planner.pdf"), f("Two.pdf"))])); go(d); d.ok("merge", made() == ["Merged.pdf"], made()); clear()
        d.click("#files .btn:last-child"); d.ok("cleared", d.js("S.files.length") == 0); d.click("text=Unzip"); d.drop([z]); d.settle(300); d.ok("zip opened", d.js("S.files.length") == 1 and d.js("S.files[0].zip"), d.js("S.files")); go(d); d.ok("unzipped", any(m.endswith(".pdf") for m in made()), made())
    if part == "c":
        d.click(".quickbtn"); d.ok("quick opens", d.js("!!S.quick")); d.drop([f("Sunset hills.jpg")]); d.ok("quick took it", d.js("S.quick.file && S.quick.file.name") == "Sunset hills.jpg"); d.click("text=PNG"); d.click("#quick .go"); d.wait("S.quick.saved", 15); d.shot("t_qdone"); d.ok("saved next to it", os.path.exists(f("Sunset hills.png")), os.listdir(SRC)); d.click("text=Export another"); d.ok("starts over", d.js("!S.quick.file")); d.key("Escape"); d.ok("Esc goes back", d.js("!S.quick"))
        d.js("await call('set','right_click',false);return 1") if 0 else None
        d.pick([f("Lake morning.jpg")]); d.click(".drop.big"); d.settle(200); d.ok("click to choose files", d.js("S.files.length") == 1); d.pick(T); d.click("text=Browse"); d.settle(150); d.ok("browse for a folder", d.js("S.folder") == os.path.normpath(T), d.js("S.folder")); d.click("text=Add to favorites"); d.ok("favourite kept", d.js("S.favorites.length") == 1); d.click(".chip .x"); d.ok("and taken off", d.js("S.favorites.length") == 0)
        d.click("text=Crop"); d.settle(300); b = d.at(".crop"); d.drag((b[2] + 40, b[3] + 40), (b[2] + b[4] / 2, b[3] + b[5] / 2)); d.drag(".crop .se", (b[2] + b[4] / 2, b[3] + b[5] / 2)); d.click(".modal .btn.blue"); d.settle(300); d.ok("cropped", d.js("UI.crop.classList.contains('on')")); d.shot("t_crop")
        d.click(".cog"); d.click("text=Dark"); d.ok("dark", d.js("S.dark")); d.click(".swatch:nth-child(2)"); d.ok("cream", d.js("S.set.color") == "Cream"); d.click(".modal .pick"); d.click("text=Deutsch"); d.settle(300); d.ok("German", d.js("W.lang") == "de"); d.shot("t_german"); d.click(".modal .pick"); d.click("text=English"); d.settle(300); d.ok("back to English", d.js("W.lang") == "en"); d.key("Escape")
        d.click("#opts .head .chip"); d.type("Mine"); d.key("Enter"); d.ok("profile saved", d.js("S.profiles.length") == 1); d.click("text=Delete a profile"); d.click(".pop .xb"); d.click("text=Delete"); d.ok("and deleted", d.js("S.profiles.length") == 0); d.key("Escape")
        d.click("text=Unzip"); d.click(".brand"); d.click(".brandrow:nth-child(3)"); d.ok("logo menu picks jpgconvert", d.js("S.opts.img_fmt") == "JPG" and d.js("UI.word.textContent") == "jpgconvert", d.js("UI.word.textContent"))
        bad = os.path.join(T, "broken.pdf"); open(bad, "w").write("nope"); d.click("#files .btn:last-child"); d.add([bad]); d.settle(300); d.shot("t_badpv"); go(d); d.settle(200); d.ok("broken file: a plain message", d.js("modals.length") == 1); d.shot("t_bad"); d.key("Escape")
    print(part, "fails:", d.fails)

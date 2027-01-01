"""Whole folders, dropped or picked: every tool takes what it can use from them, and from the folders inside. folder_test.py phone|computer [folder for pictures]"""
from drive import *
from PIL import Image
KIND = (sys.argv[1:] or ["computer"])[0]; PICS = (sys.argv[2:] or [None])[0]; PH = KIND == "phone"; fails = 0; S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + name + ("" if cond else "   " + str(note)[:400]), flush=True)
T = tempfile.mkdtemp(prefix="dc-folder-"); A = lambda *p: os.path.join(T, *p); im = Image.open(os.path.join(S, "Lake morning.jpg")).resize((400, 300))
for d in ("Trip/Day 2/Night", "Papers", "One", "Empty", "Mixed", "Big"): os.makedirs(A(d))
for n in ("photo 10.jpg", "photo 2.jpg", "photo 1.JPG", "Day 2/beach.jpeg", "Day 2/Night/moon.png"): im.save(A("Trip", n))
for n in ("notes.txt", "Thumbs.db", ".DS_Store", "._photo 1.JPG"): open(A("Trip", n), "w").write("x")
for n in ("B.pdf", "A.pdf"): shutil.copy(os.path.join(S, "Travel notes.pdf"), A("Papers", n))
shutil.copy(os.path.join(S, "Garden report.pdf"), A("One", "Garden report.pdf")); open(A("One", "read me.txt"), "w").write("x"); im.save(A("Mixed", "a.jpg")); shutil.copy(A("Papers", "A.pdf"), A("Mixed", "b.pdf")); [im.save(A("Big", "img %d.jpg" % i)) for i in range(230)]
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port; TRIP = ["beach.jpeg", "moon.png", "photo 1.JPG", "photo 2.jpg", "photo 10.jpg"]
with Phone(u, (390, 844) if PH else (1440, 900), 2 if PH else 1, "iphone" if PH else "windows") as p:
    p.js("HTMLInputElement.prototype.click=function(){};return 1")
    def fresh(k): p.js("const T=TOOLS['%s'];if(T.drop&&T.key=='quick'){T.drop();T.s={}}else{T.s=T.start()}goTo('%s');show();return 1" % (k, k)); time.sleep(.15)
    def pick(d): p.js("document.querySelector('.dirb').click();return 1"); p.files("#pickdir", [A(d)])
    def drop(d): p.drop([A(d)], 700, 400)
    def wait(k, cond="(s.doc||s.list&&s.list.length&&s.list.every(f=>f.thumb||f.pages))"): p.wait("(()=>{const T=TOOLS['%s'],s=T.s;return !T.busy&&%s})()" % (k, cond), 40); time.sleep(.15)
    names = lambda k: p.js("const s=TOOLS['%s'].s;return s.doc?[s.doc.name]:(s.list||[]).map(f=>f.name)" % k); said = lambda: p.js("return document.querySelector('.modal h2')?.innerText||''"); shut_ = lambda: (p.tap("text=OK"), time.sleep(.3)); left = lambda n: p.js("return document.body.innerText.includes('%s left out')" % n)
    ways = [("picked", pick)] + ([] if PH else [("dropped", drop)])
    for w, go in ways:
        for k in ("photos", "images", "quick"): fresh(k); (k == "photos" and PICS and w == "picked" and p.shot(os.path.join(PICS, "folder_empty_%s.png" % KIND))); go("Trip"); wait(k); time.sleep(.3); ok("%s, %s: every photo, the inner folders' too, 2 before 10" % (k, w), sorted(names(k)) == sorted(TRIP) and [n for n in names(k) if n.startswith("photo")] == TRIP[2:], names(k)); ok("%s, %s: says what was left out, hidden files not counted" % (k, w), left("1 file"), p.js("return document.body.innerText")[-300:])
        fresh("merge"); go("Papers"); wait("merge"); ok("merge, %s: the PDFs in order" % w, names("merge") == ["A.pdf", "B.pdf"], names("merge")); ok("merge, %s: nothing left out, nothing said" % w, not left("") and not said())
        fresh("merge"); go("Trip"); time.sleep(.6); ok("merge, %s: no PDFs in it, so it says so" % w, "Nothing to use" in said(), said()); PICS and p.shot(os.path.join(PICS, "folder_none_%s.png" % KIND)); shut_()
        fresh("images"); go("Mixed"); wait("images"); ok("convert, %s: pictures before a PDF" % w, names("images") == ["a.jpg"] and left("1 file"), names("images"))
        fresh("zip"); go("Trip"); wait("zip", "s.list.length>5"); ok("zip, %s: everything, in its folders" % w, len(names("zip")) == 6 and "Trip/Day 2/Night/" in p.js("return TOOLS.zip.s.list.map(f=>f.dir)"), names("zip"))
    fresh("photos"); pick("Trip"); wait("photos"); p.tap(".go"); p.wait("document.querySelector('.done h2')", 40); ok("and it goes into a PDF: 5 pages", "5 pages" in p.js("return document.body.innerText")); p.js("saved(TOOLS.photos.result);history.back();return 1"); time.sleep(.4)
    fresh("photos"); t = time.time(); pick("Big"); p.wait("TOOLS.photos.s.list.length==230", 40); wait("photos"); ok("230 photos, in order", names("photos") == ["img %d.jpg" % i for i in range(230)]); print("      230 small photos in %.1f s" % (time.time() - t))
    if not PH:
        for k in ("split", "compress", "text", "lock", "edit"): fresh(k); drop("One"); wait(k, "s.doc"); ok(k + ": a folder with one PDF opens it", names(k) == ["Garden report.pdf"], names(k)); k == "edit" and p.js("TOOLS.edit.s.hist=[];return 1")
        fresh("split"); drop("Papers"); time.sleep(.6); ok("split: a folder with two asks for one", said() == "One file at a time" and "2 files" in p.js("return document.querySelector('.modal p').innerText"), said()); shut_()
        fresh("photos"); drop("Empty"); time.sleep(.6); ok("an empty folder: says so", "Nothing to use" in said(), said()); shut_()
        fresh("photos"); p.drop([A("Trip"), A("Mixed", "a.jpg")], 700, 400); wait("photos"); ok("a folder and a photo together", len(names("photos")) == 6, names("photos"))
        fresh("photos"); p.drop([A("Mixed", "a.jpg")], 700, 400); wait("photos"); ok("a plain photo still works", names("photos") == ["a.jpg"])
    ok("no errors in the page", not p.errors, p.errors)
print("folder fails", fails)

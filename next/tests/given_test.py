"""A photo opened with DropConvert from Explorer lists in To PDF, and is ready as a page in View/Edit PDF. One that's added in the app isn't."""
from look import *
import pymupdf as fitz, hashlib
S = os.path.abspath("../../web/tests/samples"); L = os.path.join(OUT, "Lake morning.jpg"); H = os.path.join(OUT, "Sunset hills.heic"); shutil.copy(os.path.join(S, "Lake morning.jpg"), L); shutil.copy("../../work/cmp/in/Sunset hills.heic", H); PDF = os.path.join(S, "Garden report.pdf"); was = hashlib.md5(open(L, "rb").read()).hexdigest()
tabs = "S.docs.map(d=>d.name)"
for f in (L, H):
    n = os.path.basename(f)
    with Look(args=[f], name="given", size=(1300, 860)) as d:
        d.ok(n + ": listed in To PDF first", d.wait("S.files&&S.files.length===1", 10) and d.js("S.action") == "Convert files to PDF", d.js("S.action")); d.settle(400); d.js("UI.links[9].click();return 1"); d.ok(n + ": there in View/Edit PDF, as a page", d.wait("pane()&&pane().d.pages.length===1", 10), d.js(tabs)); d.settle(700)
        d.ok(n + ": its name, nothing unsaved, not among recent PDFs", d.js(tabs) == [n] and not d.js("S.docs[0].dirty") and not json.load(open(d.settings, encoding="utf-8")).get("recent_pdfs"), d.js(tabs)); d.look("given_" + n[-4:])
        if f == L:
            d.js("UI.rot.click();return 1"); d.settle(500); out = os.path.join(OUT, "Lake saved.pdf"); os.path.exists(out) and os.remove(out); d.pick(out); d.js("saveDoc(V.cur);return 1"); d.ok("saved as a real PDF, turned", d.wait("S.docs[0].name==='Lake saved.pdf'", 8) and len(fitz.open(out)) == 1 and fitz.open(out)[0].rect.height > fitz.open(out)[0].rect.width); d.ok("the photo itself is untouched", hashlib.md5(open(L, "rb").read()).hexdigest() == was)
            d.js("UI.links[0].click();return 1"); d.settle(400); d.ok("still listed in To PDF", d.js("S.files.length") == 1); d.js("UI.links[9].click();return 1"); d.settle(700); d.ok("and not opened a second time", d.js(tabs) == ["Lake saved.pdf"], d.js(tabs))
        else:
            d.js("closeTab(V.cur);return 1"); d.settle(500); d.js("UI.links[0].click();return 1"); d.settle(300); d.js("UI.links[9].click();return 1"); d.settle(700); d.ok("closed by hand: it stays closed", d.js(tabs) == [], d.js(tabs))
with Look(name="given2", size=(1300, 860)) as d:
    d.js("UI.links[0].click();return 1"); d.drop([L]); d.wait("S.files.length===1", 8); d.settle(300); d.js("UI.links[9].click();return 1"); d.settle(900); d.ok("a photo added in the app: the viewer stays empty, as before", d.js(tabs) == [], d.js(tabs))
with Look(args=[PDF], name="given3", size=(1300, 860)) as d: d.ok("a PDF opened with the app: straight to the viewer, as before", d.wait("pane()&&pane().d.pages.length===6", 10) and d.js("isView()"))
print("given done")

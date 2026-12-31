"""Unzip on the new page: a zip dropped on the viewer, one inside another, a locked one, many files."""
from look import *
import zipfile
T = os.path.join(OUT, "zips"); shutil.rmtree(T, ignore_errors=True); os.makedirs(T); z = lambda n: os.path.join(T, n)
with zipfile.ZipFile(z("in.zip"), "w") as a: a.write(D + "Sunset hills.jpg", "deep/Sunset.jpg")
with zipfile.ZipFile(z("plain.zip"), "w") as a: a.write(D + "Garden planner.pdf", "Garden.pdf"); a.write(z("in.zip"), "in.zip"); a.writestr("notes.txt", "hello")
with zipfile.ZipFile(z("many.zip"), "w") as a: [a.writestr("f%04d.txt" % k, str(k)) for k in range(1500)]
with Look(name="zip") as d:
    d.js("UI.links[9].click();return 1"); d.drop([z("plain.zip")]); d.ok("a zip dropped on the viewer opens in Unzip", d.wait("S.action===F.unzip&&S.files.length==3", 6), d.js("[S.action,S.files.length]")); d.look("z1"); d.js("await call('export');return 1"); d.ok("exported beside it", d.wait("S.status.kind=='ok'", 15) and os.path.isfile(os.path.join(T, "plain", "Garden.pdf")), os.listdir(T))
    k = [f["name"] for f in d.js("S.files")].index("in.zip") + 1; d.click(".file:nth-child(%d) .n" % k, 2); d.ok("a zip inside a zip opens", d.wait("S.files.some(f=>f.name=='Sunset.jpg')", 6), d.js("S.files.map(f=>f.name)")); d.ok("a file from a zip opens in the viewer", (d.js("return await openInViewer(S.files.find(f=>f.ext=='PDF').path)"), d.wait("S.docs.length==1", 5))[1])
    d.js("await call('clear');pickTool(F.unzip);return 1"); t = time.time(); d.drop([z("many.zip")]); d.ok("1500 files listed", d.wait("S.files.length==1500", 10)); print("      in %.1f s" % (time.time() - t)); d.js("await call('export');return 1"); d.ok("and exported", d.wait("S.status.kind=='ok'", 25)); d.js("await call('clear');return 1")
    L = [os.path.join(a, x) for a, _, xs in os.walk(ROOT + "/work/tests/uz1") for x in xs if x in ("old.zip", "aes.zip")]
    if L: d.drop([L[0]]); d.ok("a locked one asks", d.wait("modals.length==1", 6)); d.look("z2"); d.type("wrong"); d.key("Enter"); d.settle(500); d.ok("a wrong password asks again", d.wait("modals.length==1&&$(\".modal\").textContent.includes(\"didn\")", 20), d.js("[modals.length,S.opening,S.status]")); d.key("Escape")
    print("zip fails", d.fails)

"""How fast the page is: opening, moving about, and big jobs (a made-up 100-page PDF). As a phone, the processor 4x slower."""
import fitz
from drive import *
W = os.path.join(WEB, "work"); os.makedirs(W, exist_ok=True); f = os.path.join(W, "hundred.pdf"); d = fitz.open(); [d.insert_pdf(fitz.open(os.path.join(WEB, "tests", "samples", "Garden report.pdf"))) for _ in range(17)]; d.select(range(100)); d.save(f)
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
for name, slow in (("computer", 1), ("phone-like, 4x slower", 4)):
    with Phone(u, (390, 844) if slow > 1 else (1440, 860), 2.5 if slow > 1 else 1, "android" if slow > 1 else "windows") as p:
        p.wait("ready", 30); p.cmd("Emulation.setCPUThrottlingRate", rate=slow); p.go(u); print(name); print("  screen drawn after opening: %d ms" % p.js("return performance.getEntriesByName('first-contentful-paint')[0]?.startTime|0"))
        print("  going to a tool: %d ms" % p.js("const t=performance.now();history.pushState({at:'split'},'');show();document.body.offsetHeight;return performance.now()-t"))
        p.js("HTMLInputElement.prototype.click=function(){};return 1"); p.tap(".drop"); t = time.time(); p.files("#pick", [f]); p.wait("document.querySelectorAll('.page img').length>=6", 60); print("  100-page PDF opened, pages showing: %.1f s" % (time.time() - t)); print("  ticking a page: %d ms" % p.js("const t=performance.now();document.querySelector('.page').click();document.body.offsetHeight;return performance.now()-t"))
        print("  100 pages to 150 dpi JPG: %.1f s" % p.js("const t=performance.now(),id=TOOLS.split.s.doc.id;for(let i=0;i<100;i++)await work('shot',{id,i,type:'jpg',dpi:150});return (performance.now()-t)/1000"))
print("cores here:", os.cpu_count())

"""24 photos into one PDF, as the install animation says."""
from look import *
import pymupdf as fitz
from PIL import Image
T = os.path.join(OUT, "many"); shutil.rmtree(T, ignore_errors=True); os.makedirs(T); N = []
for i in range(24): N.append(os.path.join(T, "Photo %02d.jpg" % (i + 1))); Image.new("RGB", (1200, 800), (i * 10, 120, 255 - i * 10)).save(N[-1])
with Look(name="many") as d:
    t = time.time(); d.add(N); d.js("await call('export');return 1"); ok = d.wait("S.status.kind=='ok'", 30); f = d.js("S.recent[0].path"); p = fitz.open(f); d.ok("24 photos, one PDF of %d pages, %.1f s" % (len(p), time.time() - t), ok and len(p) == 24 and len([x for x in os.listdir(T) if x.endswith(".pdf")]) == 1); print("many fails", d.fails)

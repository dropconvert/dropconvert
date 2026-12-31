"""Compress "Under a size": it fits, with the best pictures that do, and says so plainly when it can't. fit_test.py"""
from drive import *
import io
from PIL import Image
try: import pymupdf as fitz
except ImportError: import fitz
T = tempfile.mkdtemp(prefix="dc-fit-"); fails = 0
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + name + ("" if cond else "   " + str(note)[:300]), flush=True)
def make(name, n, side, q):
    d = fitz.open()
    for i in range(n):
        im = Image.effect_noise((side // 8, side * 3 // 32), 60).resize((side, side * 3 // 4), Image.BICUBIC); im = Image.blend(im, Image.effect_noise(im.size, 40), .25).convert("RGB"); b = io.BytesIO(); im.save(b, "JPEG", quality=q); p = d.new_page(); p.insert_text((72, 60), "Page %d" % (i + 1)); p.insert_image(fitz.Rect(72, 80, 540, 431), stream=b.getvalue())
    f = os.path.join(T, name); d.save(f); d.close(); return f
A, B = make("Photos.pdf", 12, 3000, 88), make("Many.pdf", 60, 1500, 70); C = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples", "Garden report.pdf"); print("      %.1f and %.1f MB" % (os.path.getsize(A) / 1e6, os.path.getsize(B) / 1e6))
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
def largest(b): d = fitz.open("pdf", b); return len(d), max(i[2] for p in d for i in p.get_images()) if any(p.get_images() for p in d) else 0
with Phone(u, (390, 844), 1, "android") as p:
    def run(f, mb):
        p.js("if(typeof saved=='function'&&TOOLS.compress.result)saved(TOOLS.compress.result);return 1"); p.go("about:blank"); p.go(u + "#compress"); p.js("HTMLInputElement.prototype.click=function(){};return 1"); p.tap(".drop"); p.files("#pick", [f]); p.wait("TOOLS.compress.s.doc&&document.querySelector('.go')", 40); p.tap("text=Under a size"); p.tap("text=%d MB" % mb); t = time.time(); p.tap(".go"); p.wait("document.querySelector('.done h2')", 100)
        b = base64.b64decode(p.js("const b=new Uint8Array(await TOOLS.compress.result.files[0].blob.arrayBuffer());let s='';for(let i=0;i<b.length;i+=30000)s+=String.fromCharCode(...b.subarray(i,i+30000));return btoa(s)")); return b, p.js("return document.querySelector('.done').innerText"), time.time() - t
    got = {}
    for mb in (25, 10, 5):
        if os.path.getsize(A) <= mb * 1e6: continue
        b, t, sec = run(A, mb); got[mb] = largest(b); ok("under %d MB: %.1f MB in %.1f s, pictures %d across" % (mb, len(b) / 1e6, sec, got[mb][1]), len(b) <= mb * 1e6 and got[mb][0] == 12 and "under %d MB now" % mb in t, t)
    k = sorted(got); ok("a bigger limit keeps better pictures", all(got[x][1] <= got[y][1] for x, y in zip(k, k[1:])), got)
    b, t, _ = run(C, 5); ok("small already: just as it was", b == open(C, "rb").read() and "under 5 MB already" in t, t)
    b, t, sec = run(B, 5); ok("can't get there: as small as it goes, and it says so (%.1f MB, %.1f s)" % (len(b) / 1e6, sec), len(b) > 5e6 and "can't get under 5 MB" in t and len(b) < os.path.getsize(B), t); ok("still every page", largest(b)[0] == 60)
    ok("no errors in the page", not p.errors, p.errors)
print("fit fails", fails)

"""Compress, PDF to text and Password from start to finish, on a pretend phone and a computer. The results are
checked with the desktop's own MuPDF. Prints ok / FAIL. python pages_test.py [phone|computer] [folder for pictures]"""
import io, fitz
from drive import *
from PIL import Image, ImageChops, ImageStat
HERE = os.path.dirname(os.path.abspath(__file__)); T = tempfile.mkdtemp(prefix="dc-pages-"); F = lambda n: os.path.join(HERE, "samples", n); M = lambda n: os.path.join(T, n); fails = 0
KIND = sys.argv[1] if len(sys.argv) > 1 else "phone"; PICS = sys.argv[2] if len(sys.argv) > 2 else None; PHONE = KIND == "phone"
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + name + ("" if cond else "   " + str(note)[:300]), flush=True)
def look(page, dpi=60): q = page.get_pixmap(dpi=dpi); return Image.frombytes("RGB", (q.width, q.height), q.samples)
def off(a, b): return max(ImageStat.Stat(ImageChops.difference(a, b.resize(a.size))).mean)
im = Image.effect_noise((3000, 2000), 60).convert("RGB"); b = io.BytesIO(); im.save(b, "JPEG", quality=95); d = fitz.open(); q = d.new_page(); q.insert_image((72, 200, 540, 512), stream=b.getvalue()); q.insert_text((72, 72), "Hello there")
a = Image.new("RGBA", (1400, 1400), (0, 0, 0, 0)); a.paste(im.crop((0, 0, 700, 700)), (300, 300)); c = io.BytesIO(); a.save(c, "PNG"); q.insert_image((100, 550, 300, 750), stream=c.getvalue()); g = io.BytesIO(); im.convert("L").save(g, "PNG"); d.new_page().insert_image((72, 72, 540, 384), stream=g.getvalue()); d.save(M("Big photos.pdf"))
d = fitz.open(); d.new_page(); d.new_page().insert_text((72, 72), "Café, señor: page two"); d.save(M("Half scan.pdf")); d = fitz.open(); d.new_page().draw_rect((50, 50, 200, 200), fill=(0, 0, 0)); d.save(M("Scan.pdf"))
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
with Phone(u, (393, 850) if PHONE else (1360, 800), 2 if PHONE else 1.5, "android" if PHONE else "windows") as p:
    n = [0]
    def pic(k): n[0] += 1; PICS and (time.sleep(.25), p.shot(os.path.join(PICS, "%s_%d_%s.png" % (KIND, n[0], k))))
    def tool(name, f, pw=None):
        p.go(u); p.js("HTMLInputElement.prototype.click=function(){};return 1"); p.js("[...document.querySelectorAll('.tools button,.nav button')].find(b=>b.textContent.startsWith(%s)).click();return 1" % json.dumps(name)); p.tap(".drop"); p.files("#pick", [f])
        if pw: p.wait("document.querySelector('input[type=password]')"); p.js("const i=document.querySelector('input[type=password]');i.value=%s;return 1" % json.dumps(pw)); p.js("document.querySelector('.modal .blue').click();return 1")
        p.wait("TOOLS[at].s.doc&&!TOOLS[at].busy&&document.querySelector('.go')"); time.sleep(.3)
    def export(): p.tap(".go"); p.wait("document.querySelector('.done h2')||document.querySelector('.modal')", 60); time.sleep(.2)
    def got(): return p.js("const f=TOOLS[at].result.files[0],b=new Uint8Array(await f.blob.arrayBuffer());let s='';for(let i=0;i<b.length;i+=30000)s+=String.fromCharCode(...b.subarray(i,i+30000));return [f.name,btoa(s)]")
    def raw(): x = got(); return x[0], base64.b64decode(x[1])
    done = lambda: p.js("return document.querySelector('.done').innerText"); press = lambda t: p.js("[...document.querySelectorAll('.btn,.seg button')].find(b=>b.textContent===%s).click();return 1" % json.dumps(t))
    # smaller
    was = os.path.getsize(M("Big photos.pdf")); src = fitz.open(M("Big photos.pdf")); sizes = []
    for how in ("Good quality", "Smallest"):
        tool("Compress", M("Big photos.pdf")); press(how); how[0] == "G" and pic("compress"); export(); how[0] == "G" and pic("compressed"); name, b = raw(); e = fitz.open("pdf", b); sizes.append(len(b)); ok("compress, %s: %d KB to %d KB" % (how, was / 1024, len(b) / 1024), name == "Big photos (compressed).pdf" and "% smaller" in done() and "→" in done(), done())
        ok("compress: words kept, pages look the same", "Hello there" in e[0].get_text() and all(off(look(x), look(y)) < 4 for x, y in zip(src, e)), [off(look(x), look(y)) for x, y in zip(src, e)]); ok("compress: see-through and grey pictures stay so", any(i[1] for i in e[0].get_images()) and e[1].get_images()[0][5] == "DeviceGray", e[1].get_images())
    ok("compress: Smallest is smaller", sizes[1] < sizes[0] < was * .5, sizes); tool("Compress", F("Travel notes.pdf")); export(); ok("compress: a small one comes back untouched, and says so", raw()[1] == open(F("Travel notes.pdf"), "rb").read() and "small as it gets" in done(), done())
    PW = "open"; tool("Compress", F("Locked notes.pdf"), PW)
    export(); e = fitz.open("pdf", raw()[1]); ok("compress: a locked one keeps its password", e.needs_pass and e.authenticate(PW))
    # words
    want = [t.get_text() for t in fitz.open(F("Garden report.pdf"))]
    tool("PDF to text", M("Half scan.pdf")); pic("text"); export(); name, b = raw(); ok("text: the words, accents and all", name == "Half scan.txt" and "Café, señor: page two" in b.decode("utf-8-sig"), b[:80]); ok("text: says a page had none", "1 page has no text" in done(), done()); pic("text_done"); press("Open"); time.sleep(.3); ok("text: can be read here", "Café" in p.js("return document.querySelector('.words').textContent"))
    tool("PDF to text", F("Garden report.pdf")); export(); ok("text: the same words as the desktop's", raw()[1].decode("utf-8-sig").split() == " ".join(want).split()); tool("PDF to text", M("Scan.pdf")); export(); ok("text: a scan says so", "no text in it" in p.js("return document.querySelector('.modal').innerText"))
    # passwords
    for w in ("sun 12", 'a,b"c=d', "päß€日"):
        tool("Password", F("Travel notes.pdf")); ok("password: none typed, nothing to export", p.js("return document.querySelector('.go').disabled")); p.js("const i=document.querySelector('.opts input');i.value=%s;i.dispatchEvent(new Event('input'));return 1" % json.dumps(w)); w[0] == "s" and pic("password"); export(); name, b = raw(); e = fitz.open("pdf", b); ok("password: %s locks it, and opens it" % w, name == "Travel notes locked.pdf" and e.needs_pass and not e.authenticate("x") and e.authenticate(w), e.needs_pass)
        ok("password: really AES-256", e.needs_pass and e.authenticate(w) and "256-bit AES" in str(e.metadata.get("encryption")), e.metadata)
    tool("Password", F("Locked notes.pdf"), PW); pic("unlock"); export(); name, b = raw(); e = fitz.open("pdf", b); ok("password: taken off", name == "Locked notes unlocked.pdf" and not e.needs_pass and len(e[0].get_text()) > 5); tool("Password", F("Locked notes.pdf"), PW); press("Change it"); p.js("const i=document.querySelector('.opts input');i.value='new one';i.dispatchEvent(new Event('input'));return 1"); export(); e = fitz.open("pdf", raw()[1]); ok("password: changed", e.needs_pass and not e.authenticate(PW) and e.authenticate("new one"))
    p.go(u); pic("home"); p.js("settings();return 1"); pic("settings"); ok("no errors in the page", not p.errors, p.errors[:3])
shutil.rmtree(T, True); print(fails, "failed"); sys.exit(bool(fails))

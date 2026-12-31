"""A picture of a signature: photos with shadows, blue ink, see-through PNGs, HEIC-like odd ones, and pictures without one. The paper has to
go, the ink has to stay, and it has to land in the PDF where it was put. sign_test.py [phone|computer] [folder for pictures]"""
import fitz, math
from drive import *
from PIL import Image, ImageDraw, ImageFilter, ImageChops
KIND = (sys.argv[1:] or ["phone"])[0]; PICS = (sys.argv[2:] or [None])[0]; HERE = os.path.dirname(os.path.abspath(__file__)); T = tempfile.mkdtemp(prefix="dc-sign-"); fails = 0; PH = KIND == "phone"
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + KIND + ": " + name + ("" if cond else "   " + str(note)[:300]), flush=True)
def ink(size, col, w=9): # (a made-up squiggle)
    m = Image.new("L", size, 0); g = ImageDraw.Draw(m); W, H = size; p = [(W * (.2 + .6 * k / 200), H * (.5 + .16 * math.sin(k / 9) * math.exp(-k / 260) + .05 * math.sin(k / 3.1))) for k in range(201)]; g.line(p, fill=255, width=w, joint="curve"); return m.filter(ImageFilter.GaussianBlur(1)), col
def photo(name, col, shade, size=(1600, 1200), noise=8):
    m, c = ink(size, col, 14); im = Image.new("RGB", size, (236, 232, 222)); im.paste(Image.new("RGB", size, c), (0, 0), m); im = Image.blend(im, Image.effect_noise(size, 60).convert("RGB"), noise / 200)
    if shade: g = Image.linear_gradient("L").rotate(90).resize(size).point(lambda v: 95 + v * 160 // 255); im = ImageChops.multiply(im, g.convert("RGB")); s = Image.new("L", size, 255); ImageDraw.Draw(s).polygon([(0, 0), (size[0] * .45, 0), (size[0] * .3, size[1]), (0, size[1])], fill=170); im = ImageChops.multiply(im, s.filter(ImageFilter.GaussianBlur(40)).convert("RGB"))
    f = os.path.join(T, name); im.save(f, quality=88); return f
F = {"plain": photo("plain.jpg", (25, 25, 35), 0), "a shadow over it": photo("shadow.jpg", (25, 25, 35), 1), "blue ink": photo("blue.jpg", (30, 60, 170), 1)}
m, c = ink((900, 400), (10, 10, 10)); q = Image.new("RGBA", (900, 400), (10, 10, 10, 0)); q.putalpha(m); F["see-through already"] = os.path.join(T, "clear.png"); q.save(F["see-through already"])
Image.new("RGB", (800, 600), (240, 240, 236)).save(os.path.join(T, "empty.jpg")); s = serve(); u = "http://127.0.0.1:%d/" % s.server_port; src = fitz.open(os.path.join(HERE, "samples", "Turned agreement.pdf"))
def img(page): q = page.get_pixmap(dpi=144); return Image.frombytes("RGB", (q.width, q.height), q.samples)
with Phone(u, (390, 844) if PH else (1440, 860), 2 if PH else 1.5, "android" if PH else "windows") as p:
    def pic(n): PICS and (time.sleep(.35), p.shot(os.path.join(PICS, "%s_%s.png" % (KIND, n))))
    sign = ".vtabs button:nth-child(5)" if PH else ".g2 .btn:nth-child(6)"
    for k, (name, f) in enumerate(F.items()):
        p.go(u); p.js("keep.set('sig',null);HTMLInputElement.prototype.click=function(){};history.pushState({at:'edit'},'');show();mine=null;return 1"); p.tap(".drop"); p.files("#pick", [os.path.join(HERE, "samples", "Turned agreement.pdf")]); p.wait("TOOLS.edit.s.doc&&document.querySelector('.leaf img')"); time.sleep(.3); p.tap(sign); time.sleep(.4); k or pic("s1_draw"); p.tap("text=Use a picture"); time.sleep(.15); k or pic("s2_picture"); p.tap("button.pad"); p.files("#pick", [f]); p.wait("document.querySelector('.pad .ink')"); time.sleep(.2); name[0] == "b" and pic("s3_cleaned")
        r = p.js("const i=document.querySelector('.pad .ink');await i.decode();const c=document.createElement('canvas');c.width=i.naturalWidth;c.height=i.naturalHeight;const g=c.getContext('2d');g.drawImage(i,0,0);const d=g.getImageData(0,0,c.width,c.height).data;let n=0,half=0,R=0,B=0;for(let k=0;k<d.length;k+=4){if(d[k+3]>200){n++;R+=d[k];B+=d[k+2]}else if(d[k+3]>0)half++}return [c.width,c.height,n/(d.length/4),half/(d.length/4),R/n,B/n]")
        ok(name + ": only the ink is left", r[0] / r[1] > 1.8 and .02 < r[2] < .3 and r[3] < .12, r); name[0] == "b" and ok(name + ": and it stays blue", r[5] > r[4] + 30, r)
        if name[0] == "b": p.tap(".modal .swrow")
        p.tap("text=Use it"); p.wait("document.querySelector('.mk.sign img')"); time.sleep(.2); name[0] == "b" and pic("s4_placed"); m = p.js("return TOOLS.edit.s.marks.map(({x,y,w,h})=>[x,y,w,h])[0]"); p.js("document.querySelector('.go').click();return 1"); p.wait("document.querySelector('.done h2')", 30); d = fitz.open("pdf", base64.b64decode(p.js("const f=TOOLS.edit.result.files[0],b=new Uint8Array(await f.blob.arrayBuffer());let s='';for(let i=0;i<b.length;i+=30000)s+=String.fromCharCode(...b.subarray(i,i+30000));return btoa(s)")))
        g = [v / 2 for v in ImageChops.difference(img(d[0]), img(src[0])).convert("L").point(lambda v: 255 if v > 60 else 0).getbbox()]; ok(name + ": in the PDF where it was put, the page showing through", max(abs(a - b) for a, b in zip(g, (m[0], m[1], m[0] + m[2], m[1] + m[3]))) < 4 and d[0].get_text() == src[0].get_text(), (g, m)); 
        if name[0] == "b": p.go(u); ok("remembered on this device, only when asked", p.js("const s=JSON.parse(keep.get('sig'));return !!s.img&&s.img.length<400000"))
        else: ok(name + ": not kept", p.js("return keep.get('sig')") is None)
    p.js("signature(()=>{});return 1"); time.sleep(.3); ok("the kept one is offered next time", p.js("return !!document.querySelector('.had img')")) if p.js("return !!mine") else None; p.go(u); p.js("mine=null;keep.set('sig',null);HTMLInputElement.prototype.click=function(){};signature(()=>{});return 1"); time.sleep(.3); p.tap("text=Use a picture"); p.tap("button.pad"); p.files("#pick", [os.path.join(T, "empty.jpg")]); p.wait("document.querySelector('.pad .err')"); ok("an empty sheet: says so", "No signature found" in p.js("return document.querySelector('.pad').innerText") and p.js("return document.querySelector('.modal .blue:last-child').disabled")); p.tap("button.pad"); p.files("#pick", [os.path.join(HERE, "samples", "Broken.pdf")]); time.sleep(.6); ok("not a picture: says so", "can't read this kind of picture" in p.js("return document.querySelector('.pad').innerText")); ok("nothing was sent anywhere", all(q[0] == "GET" and q[1].startswith((u, "blob:", "data:")) for q in p.asked)); ok("no errors in the page", not p.errors, p.errors[:3])
shutil.rmtree(T, True); print("sign %s: %d failed" % (KIND, fails)); sys.exit(bool(fails))

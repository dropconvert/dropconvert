"""A photo's date stays when it's converted, and its place only if that's asked for. Read back with Pillow and libheif. meta_test.py [a.heic a.jpg ... | rest]  (with work/py314; no name: all of it)"""
from drive import *
import io, zipfile, warnings; warnings.filterwarnings("ignore")
from PIL import Image; import pillow_heif; pillow_heif.register_heif_opener()
T = tempfile.mkdtemp(prefix="dc-meta-"); fails = 0; S = lambda n: os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples", n); f = lambda n: os.path.join(T, n)
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + name + ("" if cond else "   " + str(note)[:400]), flush=True)
DAY = "2024:07:04 18:30:05"; im = Image.open(S("Lake morning.jpg")).convert("RGB").resize((800, 600)); e = Image.Exif(); e[0x010f] = "Apple"; e[0x0110] = "iPhone 15"; e[0x0112] = 1; x = e.get_ifd(0x8769); x[0x9003] = DAY; x[0x9011] = "-07:00"; x[0x9291] = "123"; g = e.get_ifd(0x8825); g[1] = "N"; g[2] = (33.0, 27.0, 1.5); g[3] = "W"; g[4] = (112.0, 4.0, 2.25); EX = e.tobytes()
im.save(f("a.jpg"), exif=EX, quality=92); im.save(f("a.png"), exif=EX); im.save(f("a.webp"), exif=EX, quality=90); im.save(f("a.heic"), exif=EX, quality=80); im.save(f("a.avif"), exif=EX, quality=80); im.save(f("plain.jpg")); im.save(f("a.tif"), exif=EX)
rot = Image.Exif(); rot[0x0112] = 6; rot.get_ifd(0x8769)[0x9003] = DAY; im.save(f("turned.jpg"), exif=rot); xmp = b"\xff\xe1" + (33 + 46 + 0).to_bytes(2, "big"); body = b'http://ns.adobe.com/xap/1.0/\0<x exif:GPSLatitude="33,27.02N" a="\xc3\xa9\x93"/>'; raw = open(f("a.jpg"), "rb").read(); open(f("xmp.jpg"), "wb").write(raw[:2] + b"\xff\xe1" + (len(body) + 2).to_bytes(2, "big") + body + raw[2:])
def facts(b): i = Image.open(io.BytesIO(b)); i.load(); q = i.getexif(); w = q.get_ifd(0x8769); p = q.get_ifd(0x8825); return i, {"kind": i.format, "date": w.get(0x9003), "zone": w.get(0x9011), "model": q.get(0x0110), "turn": q.get(0x0112, 1), "place": [round(float(v), 2) for v in p[2]] if 2 in p else None, "size": i.size}
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
with Phone(u, (390, 844), 1, "android") as p:
    def run(names, to, place=None, side=0):
        p.js("if(TOOLS.images.result)saved(TOOLS.images.result);return 1"); p.go("about:blank"); p.go(u + "#convert-images"); p.js("HTMLInputElement.prototype.click=function(){};return 1"); p.tap(".drop"); p.files("#pick", [f(n) for n in names]); p.wait("document.querySelector('.go')&&!document.querySelector('.go').disabled", 40); p.js("const s=TOOLS.images.s;s.type='%s';s.side=%d;TOOLS.images.draw();return 1" % (to, side)); sw = p.js("return !!document.querySelector('.place')")
        if place: p.tap(".place"); time.sleep(.1)
        p.tap(".go"); p.wait("document.querySelector('.done h2')", 60); return sw, [base64.b64decode(b) for b in p.js("const o=[];for(const f of TOOLS.images.result.files){const b=new Uint8Array(await f.blob.arrayBuffer());let s='';for(let i=0;i<b.length;i+=30000)s+=String.fromCharCode(...b.subarray(i,i+30000));o.push(btoa(s))}return o")]
    A = sys.argv[1:]
    for src in [n for n in ("a.heic", "a.jpg", "a.png", "a.webp", "a.avif", "a.tif") if not A or n in A]:
        for to in ("jpg", "png", "webp", "heic"):
            for keep in (False, True):
                sw, r = run([src], to, keep); i, q = facts(r[0]); d = max(abs(a - b) for a, b in zip(i.convert("RGB").resize((8, 6)).tobytes(), im.resize((8, 6)).tobytes())); ok("%s to %s, place %s" % (src, to, "kept" if keep else "out"), sw and q["date"] == DAY and q["model"] == "iPhone 15" and (q["place"] == [33.0, 27.0, 1.5]) == keep and (keep or q["place"] is None) and q["size"] == (800, 600) and q["turn"] == 1 and d < 14, (sw, q, d))
                if not keep and to != "png": ok("   and nothing of the place left in the file", b"\x21\x00\x00\x00\x01\x00\x00\x00\x1b" not in r[0] and b"\x00\x00\x00\x21\x00\x00\x00\x01\x00\x00\x00\x1b" not in r[0])
    if A and "rest" not in A: print("meta fails", fails); sys.exit(fails)
    sw, r = run(["a.jpg"], "jpg"); ok("a JPG that stays a JPG: the picture itself untouched", (k := raw.index(b"\xff\xdb")) and r[0][k:] == raw[k:] and len(r[0]) == len(raw) and r[0] != raw, (len(r[0]), len(raw))); sw, r = run(["a.heic"], "jpg", side=400 and 1280); ok("made smaller: the date stays", facts(r[0])[1]["date"] == DAY)
    sw, r = run(["plain.jpg"], "png"); ok("a photo that says nothing: no switch, nothing made up", not sw and facts(r[0])[1]["date"] is None); sw, r = run(["turned.jpg"], "png"); i, q = facts(r[0]); ok("one taken sideways comes out upright, once", q["size"] == (600, 800) and q["turn"] == 1 and q["date"] == DAY and not sw, q); sw, r = run(["xmp.jpg"], "jpg"); ok("the place in the other notes goes too, other letters stay", b"GPSLatitude" not in r[0] and b"a=\"\xc3\xa9\x93\"" in r[0] and facts(r[0])[1]["date"] == DAY)
    z = p.js("const b=new Uint8Array(await (await zip([{name:'a.jpg',blob:new Blob(['x']),date:'%s'}])).arrayBuffer());let s='';for(const c of b)s+=String.fromCharCode(c);return btoa(s)" % DAY); ok("in a ZIP it has the day it was taken", zipfile.ZipFile(io.BytesIO(base64.b64decode(z))).infolist()[0].date_time == (2024, 7, 4, 18, 30, 4))
    ok("no errors in the page", not p.errors, p.errors)
print("meta fails", fails)

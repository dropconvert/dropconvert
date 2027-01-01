"""To images: an exact size, and no bigger than. Typed in the real window, and what comes out is measured. size_test.py a|b"""
from look import *
from PIL import Image, ImageChops, ImageStat
import pymupdf as fitz, pillow_heif; pillow_heif.register_heif_opener()
part = sys.argv[1] if len(sys.argv) > 1 else "a"; T = os.path.join(OUT, "size_" + part); shutil.rmtree(T, ignore_errors=True); os.makedirs(T); O = os.path.join(T, "out"); os.makedirs(O); f = lambda n: os.path.join(T, n)
base = Image.open(os.path.join(D, "Lake morning.jpg")).convert("RGB").resize((2000, 1500)); base = Image.blend(base, Image.merge("RGB", [Image.effect_noise((2000, 1500), 60) for _ in "rgb"]), .2); base.paste((220, 40, 40), (0, 0, 240, 1500))
base.save(f("Photo.jpg"), quality=93); base.crop((400, 0, 1400, 1500)).save(f("Tall.jpg"), quality=93)
d0 = fitz.open()
for k in range(2): p0 = d0.new_page(); p0.insert_text((72, 90), "Page %d" % (k + 1), fontsize=40); p0.insert_image(fitz.Rect(72, 200, 540, 551), filename=f("Photo.jpg"))
d0.save(f("Pages.pdf")); d0.close()
def made(): return sorted(os.path.join(a, x) for a, _, xs in os.walk(O) for x in xs)
def clear():
    for n in os.listdir(O): p = os.path.join(O, n); shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
def see(p):  # (read and let go, or it can't be cleared away)
    with Image.open(p) as im: im.load(); return im.copy()
off = lambda a, b: max(ImageStat.Stat(ImageChops.difference(a.convert("RGB"), b.convert("RGB"))).mean) if a.size == b.size else 999
with Look(name="size_" + part, settings={"out_dir": O}) as d:
    d.js("await call('folder', %s); return 1" % json.dumps(O))
    def go(secs=60): d.click("#go" if d.js("!!document.querySelector('#go')") else "#tools .go"); d.wait("S.converting || modals.length", 3); r = d.wait("!S.converting && S.status.kind!='idle'", secs); d.settle(250); return r
    def num(i, v): d.js("const e=document.querySelectorAll('.nums input')[%d];e.focus();e.select();return 1" % i); d.type(str(v)) if v != "" else d.key("Delete"); d.settle(420)
    def start(files, fmt="JPG"): d.js("await call('clear');return 1"); clear(); d.add(files); d.js("await call('tool','PDF to images');for(const [k,v] of [['img_fmt','%s'],['img_size','0'],['img_w',''],['img_h',''],['img_max','0'],['img_own',''],['img_unit','KB'],['img_layout','pages']]) opt(k,v);optsPart();return 1" % fmt); d.settle(450)
    opt = lambda k, v: (d.js("opt('%s','%s');optsPart();return 1" % (k, v)), d.settle(420))
    if part == "a":
        start([f("Photo.jpg")]); d.shot("size_1"); d.ok("Exact and No bigger than are there", "No bigger than" in d.js("UI.optBody.innerText") and d.js("[...F.in.imgSizes].some(x=>x[0]==='exact')"))
        opt("img_size", "exact"); go(2); d.ok("nothing typed: asks for it", d.js("modals.length") == 1 and not made()); d.key("Enter"); d.settle(200)
        num(0, 600); num(1, 600); opt("img_max", "own"); num(2, 240); d.ok("the line says what comes out", "2000 × 1500 → 600 × 600" in d.js("S.pxLine"), d.js("S.pxLine")); d.ok("says the middle is kept", "middle is kept" in d.js("UI.optBody.innerText")); d.js("await preview();return 1"); d.settle(300); pv = d.js("const i=document.querySelector('.pg img');return [i.naturalWidth,i.naturalHeight]"); d.ok("the preview is square", abs(pv[0] - pv[1]) < 3, pv); d.shot("size_2")
        go(); m = made(); im = see(m[0]); d.ok("600 x 600, under 240 KB", im.size == (600, 600) and os.path.getsize(m[0]) <= 240000 and m[0].endswith(".jpg"), (im.size, os.path.getsize(m[0]))); d.ok("the middle of it", off(im, base.crop((250, 0, 1750, 1500)).resize((600, 600), Image.LANCZOS)) < 6); print("     %d KB" % (os.path.getsize(m[0]) / 1000)); clear()
        d.click("text=Crop"); d.settle(400); b = d.at(".crop .hole"); d.ok("Crop has that shape, and says so", abs(b[4] - b[5]) < 2 and "→ 600 × 600" in d.js("document.querySelector('.modal').innerText"), b); d.shot("size_3"); d.drag((b[0], b[1]), (b[0] - 700, b[1])); d.click(".modal .btn.blue"); d.settle(500); go(); im = see(made()[0]).convert("RGB"); px = im.getpixel((30, 300)); d.ok("another part, picked by hand", im.size == (600, 600) and px[0] > 180 > 120 > px[1], px); d.js("await call('crop',S.files[0].path,null);return 1")
        start([f("Photo.jpg")]); opt("img_size", "exact"); num(0, 800); go(); d.ok("only a width: the shape stays", see(made()[0]).size == (800, 600))
        start([f("Tall.jpg")]); opt("img_size", "exact"); num(0, 1600); num(1, 1600); d.ok("bigger than the picture: says so", "bigger than the picture" in d.js("UI.optBody.innerText")); go(); d.ok("and makes it anyway", see(made()[0]).size == (1600, 1600))
    if part == "b":
        for fmt in ("JPG", "WEBP", "HEIC", "AVIF", "PNG"):
            start([f("Photo.jpg")], fmt); opt("img_max", "own"); num(0, 300); t = time.time(); go(); m = made(); im = see(m[0]); d.ok("%s under 300 KB: %d KB, %s, %.1f s" % (fmt, os.path.getsize(m[0]) / 1000, im.size, time.time() - t), os.path.getsize(m[0]) <= 300000 and abs(im.width / im.height - 4 / 3) < .02, (os.path.getsize(m[0]), im.size))
        start([f("Photo.jpg")]); opt("img_size", "exact"); num(0, 2000); num(1, 1500); opt("img_max", "own"); num(2, 5); go(); d.ok("can't be done: saved, and says so", d.js("modals.length") == 1 and "under 5 KB" in d.js("document.querySelector('.modal').innerText") and see(made()[0]).size == (2000, 1500), d.js("modals.length")); d.shot("size_4"); d.key("Enter"); d.settle(200)
        start([f("Pages.pdf")]); opt("img_size", "exact"); num(0, 1000); opt("img_max", "own"); num(2, "0,1"); opt("img_unit", "MB"); d.shot("size_5"); go(); m = made(); d.ok("pages too, 0,1 MB with a comma", len(m) == 2 and all(see(x).width == 1000 and os.path.getsize(x) <= 100000 for x in m), [(see(x).size, os.path.getsize(x)) for x in m])
        opt("img_layout", "single"); d.ok("all pages in one image: not on offer, and off", "No bigger than" not in d.js("UI.optBody.innerText") and d.js("S.opts.img_size") == "0"); clear(); go(); d.ok("and it still exports", len(made()) == 1); opt("img_layout", "pages"); d.ok("back again with what was typed", d.js("S.opts.img_size") == "exact" and d.js("document.querySelector('.nums input').value") == "1000")
        start([f("Photo.jpg"), f("Tall.jpg"), f("Pages.pdf")]); opt("img_size", "exact"); num(0, 500); num(1, 700); go(); d.ok("photos and pages together", [see(x).size for x in made()] == [(500, 700)] * 4, [see(x).size for x in made()])
        start([f("Photo.jpg")]); opt("img_size", "1280"); opt("img_max", "2"); go(); d.ok("1280 px with 2 MB", see(made()[0]).size == (1280, 960) and os.path.getsize(made()[0]) < 2e6); opt("img_max", "0"); opt("img_size", "0")
    d.ok("no errors in the page", not d.errors, d.errors); print("size fails:", d.fails)
sys.exit(d.fails > 0)

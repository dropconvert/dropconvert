"""Pictures of small windows and small phones on one sheet: screenshots/small.png"""
from drive import *
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); S = lambda *n: [os.path.join(HERE, "samples", x) for x in n]; OUT = os.path.join(WEB, "screenshots"); s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
L = [("windows", 1000, 620, "Small window 1000 x 620"), ("windows", 760, 560, "Smaller 760 x 560"), ("windows", 420, 620, "Very narrow 420 x 620"), ("iphone", 375, 667, "Small iPhone 375 x 667"), ("iphone", 320, 568, "Smallest iPhone 320 x 568"), ("android", 280, 653, "Folded phone 280 x 653"), ("iphone", 667, 375, "Phone on its side 667 x 375")]; got = []
for dev, w, h, t in L:
    with Phone(u, (w, h), 2, dev) as p:
        a = os.path.join(OUT, "tmp.png"); time.sleep(.5); p.shot(a); x = Image.open(a).convert("RGB").copy()
        p.js("HTMLInputElement.prototype.click=function(){};history.pushState({at:'photos'},'');show();return 1"); p.tap(".drop"); p.files("#pick", S("Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg")); p.wait("document.querySelectorAll('.file img').length==3"); time.sleep(.5); p.shot(a); y = Image.open(a).convert("RGB").copy()
        wide = p.js("return [document.documentElement.scrollWidth,innerWidth,innerHeight]"); print(t, wide, "ok" if wide[0] <= wide[1] else "TOO WIDE", p.errors); got.append((t, x, y))
os.remove(a); f = ImageFont.truetype("seguisb.ttf", 34); W = 2100; sheet = Image.new("RGB", (W, 4000), "#c3ccd9"); d = ImageDraw.Draw(sheet); X, Y, row = 20, 60, 0
for t, x, y in got:
    k = .5 if x.width > x.height else .62; ims = [i.resize((int(i.width * k), int(i.height * k)), Image.LANCZOS) for i in (x, y)]; w = ims[0].width * 2 + 12
    if X + max(w, d.textlength(t, font=f)) > W - 20: X = 20; Y += row + 80; row = 0
    d.text((X, Y - 46), t, font=f, fill="#0f172a"); [sheet.paste(im, (X + n * (im.width + 12), Y)) for n, im in enumerate(ims)]; X += int(max(w, d.textlength(t, font=f))) + 40; row = max(row, ims[0].height)
sheet.crop((0, 0, W, Y + row + 20)).save(os.path.join(OUT, "small.png"))

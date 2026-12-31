"""The README's scan picture (docs/scan_*.png): an ugly page (sideways, crooked, shadowed, creased, coffee,
pen all over it), and what the app's own reader really makes of it, word for word."""
import sys, math, random, tempfile; from scan_make import *; sys.path.insert(0, ROOT); import dropconvert as c
from PIL import ImageFont
def ugly():
    im = pic(base(), 200).convert("RGB"); w, h = im.size; k = 2; ov = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0)); g = ImageDraw.Draw(ov); random.seed(4)
    def pen(pts, col, wd=7): g.line([(x * k, y * k) for x, y in pts], fill=col, width=wd * k // 2, joint="curve")
    blue, red = (28, 52, 170, 235), (200, 30, 40, 225); u = 200 / 72
    def ring(x, y, rx, ry, col): pen([(x + rx * (1 + a / 900) * math.cos(a / 20), y + ry * math.sin(a / 20) + a / 14) for a in range(0, 145)], col)
    find = lambda word: base()[0].search_for(word)[0] * u
    r = find("4,318 dollars"); ring((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2 - 4, (r.x1 - r.x0) * .62, 30, red)
    r = find("clearer labels"); pen([(r.x0 + i, r.y1 + 3 + 4 * math.sin(i / 9)) for i in range(int(r.x1 - r.x0))], blue)
    r = find("Friday 17 May"); pen([(r.x0 + i, r.y1 + 4 + 2 * math.sin(i / 17)) for i in range(int(r.x1 - r.x0))], red, 8)
    hand = ImageFont.truetype("segoepr.ttf", 54 * k); g.text((250 * k, 1180 * k), "call them back Monday!", font=hand, fill=blue); g.text((1080 * k, 190 * k), "OK?", font=hand, fill=red)
    pen([(250 + i * 1.6, 1420 + 60 * math.sin(i / 7) * math.exp(-i / 160) + 20 * math.sin(i / 2.3)) for i in range(300)], blue, 8) # (a signature)
    for x, y, q in ((1330, 1700, 190), (1020, 760, 150)): # coffee: rings darker at the edge
        for a, wd in ((70, 26), (95, 9)): g.ellipse([(x - q) * k, (y - q) * k, (x + q) * k, (y + q) * k], outline=(120, 74, 30, a), width=wd * k)
        for _ in range(9): X, Y, s = x + random.randint(-260, 260), y + random.randint(-230, 230), random.randint(3, 11); g.ellipse([(X - s) * k, (Y - s) * k, (X + s) * k, (Y + s) * k], fill=(120, 74, 30, 90))
    ov = ov.resize((w, h), Image.LANCZOS); im.paste(ov, (0, 0), ov); im = ImageChops.multiply(im, Image.new("RGB", (w, h), (250, 243, 226)))
    fold = Image.new("L", (w, h), 255); f = ImageDraw.Draw(fold); f.line([(0, h // 3), (w, h // 3 + 14)], fill=150, width=10); f.line([(w // 2 + 30, 0), (w // 2 + 10, h)], fill=175, width=8); im = ImageChops.multiply(im, fold.filter(ImageFilter.GaussianBlur(7)).convert("RGB"))
    sh = Image.linear_gradient("L").rotate(90).resize((w, h)).point(lambda v: 125 + v * 130 // 255); im = ImageChops.multiply(im, sh.convert("RGB")); im = Image.blend(im, Image.effect_noise(im.size, 60).convert("RGB"), .07)
    return im.rotate(93, Image.BICUBIC, True, fillcolor=(92, 78, 66)).filter(ImageFilter.GaussianBlur(.6))
def picture(im, words, wrong, dark):
    """The part of the page with writing on it (the empty paper cut away) beside what was read (the owner's A)."""
    F = lambda n, z: ImageFont.truetype(n, z); W, top, w, h = 2000, 78, 960, 1042; bg, card, tx, ln = ("#0d1117", "#181b22", "#e8eaee", "#3a404c") if dark else ("#ffffff", "#ffffff", "#0f172a", "#cfd6e2")
    S = Image.new("RGB", (W, top + h + 6), bg); g = ImageDraw.Draw(S); g.text((8, 6), "The scan", font=F("seguisb.ttf", 42), fill=tx); g.text((1048, 6), "What DropConvert read", font=F("seguisb.ttf", 42), fill=tx)
    a = im.crop((120, 190, 1590, 1786)).resize((w, h), Image.LANCZOS); m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 44, fill=255); S.paste(a, (4, top), m.resize((w, h), Image.LANCZOS))
    g.rounded_rectangle((1040, top, W - 6, top + h - 1), 22, fill=card, outline=ln, width=2); f = F("segoeui.ttf", 38); x0 = 1084; x, y = x0, top + 34; sp = g.textlength(" ", f)
    for k, w_ in enumerate(words):
        ff = F("seguisb.ttf", 52) if k < 2 else f
        if k == 2 or w_ == "Next" or w_ == "call": x, y = x0, y + (92 if k == 2 else 78)
        n = g.textlength(w_, ff)
        if x + n > W - 40: x, y = x0, y + 53
        g.text((x, y), w_, font=ff, fill=tx)
        if k in wrong: g.line([(x, y + 49), (x + n, y + 49)], fill="#f97316", width=5)
        x += n + sp
    r = 34; k = 4; o = Image.new("RGBA", (r * 2 * k, r * 2 * k), (0, 0, 0, 0)); q = ImageDraw.Draw(o); q.ellipse((0, 0, r * 2 * k - 1, r * 2 * k - 1), fill="#4d94f8" if dark else "#2563eb"); q.line([(.55 * r * k, r * k), (1.42 * r * k, r * k)], fill="#fff", width=6 * k); q.line([(1.05 * r * k, .62 * r * k), (1.45 * r * k, r * k), (1.05 * r * k, 1.38 * r * k)], fill="#fff", width=6 * k, joint="curve"); o = o.resize((r * 2, r * 2), Image.LANCZOS); S.paste(o, (1002 - r, 600 - r), o)
    S.save(os.path.join(ROOT, "docs", "scan_%s.png" % ("dark" if dark else "light")), optimize=True); return y + 53 < top + h
if __name__ == "__main__":
    im = ugly(); im.save(os.path.join(T, "ugly.jpg"), quality=88); (w, turn, tilt), = c.read_pictures([im], tempfile.mkdtemp(dir=T)); got = [x[0] for x in w]; want = truth("page")
    left = [x.strip(".,;:") for x in want + "call them back Monday!".split()]; wrong = []
    for k, x in enumerate(got):
        q = x.strip(".,;:"); left.remove(q) if q in left else wrong.append(k)
    right = len(want) - len([x for x in left if x not in "call them back Monday!".split()]); print("exactly right, capitals too: %d of %d" % (right, len(want)))
    print("%d%% of %d printed words right, turned %s, tilt %.1f, slips %s" % (score(want, got), len(want), turn, tilt, [got[k] for k in wrong])); print([picture(im, got, wrong, k) for k in (0, 1)])

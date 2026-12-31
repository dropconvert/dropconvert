"""Random ugly scans (stains, folds, coloured pen, highlighter, shadow, tilt, any way up) with known words:
how many printed words come out exactly right, capitals too. python scan_ugly.py dev|held [old]"""
import sys, math, random, tempfile, time; from scan_make import *; sys.path.insert(0, ROOT); import dropconvert as c
SAY = ["The committee approved the new schedule on 14 October and asked every branch to confirm its opening hours.", "Please return the signed form together with a copy of your lease before the end of the month.", "Replacement filters cost 38 dollars each, or 210 dollars for a box of six.",
 "Heavy rain delayed the second shipment, but the remaining boxes reached the harbour on Tuesday.", "Our records show that the boiler was last inspected in 2019 by a licensed engineer.", "Visitors must sign in at the front desk and wear a badge at all times.", "The orchard produced nearly twice as many apples as the year before, despite the dry summer.",
 "If the lights flicker, switch off the main breaker and call the office at once.", "Seven volunteers offered to paint the fence, repair the gate and plant new roses.", "Tickets are free for children under twelve; adults pay 9.50 at the door.", "Following the meeting, Mr. Alvarez agreed to provide weekly updates by email.", "Store the varnish in a cool, dry place and keep the lid firmly closed.",
 "Bus 47 stops outside the library every twenty minutes until midnight.", "The museum will be closed for repairs from Monday to Thursday next week.", "Parents are welcome to join the picnic beside the lake after the concert.", "Each parcel weighs less than 5 kilograms and must be labelled clearly."]
def make(seed):
    r = random.Random(seed); say = r.sample(SAY, 7); d = fitz.open(); p = d.new_page(width=612, height=792); font = r.choice(["tiro", "helv", "cour"]); size = r.choice([10.5, 11.5, 12.5]); y = 120
    p.insert_text((60, 90), r.choice(["Notice to Residents", "Quarterly Summary", "Garden Society", "Delivery Report"]), fontsize=20, fontname="hebo")
    for k in range(0, 7, 2): p.insert_textbox((60, y, 552, y + 110), " ".join(say[k:k + 2]), fontsize=size, fontname=font); y += 100
    want = p.get_text().split(); u = 200 / 72; im = pic(d, 200).convert("RGB"); w, h = im.size; k = 2; ov = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0)); g = ImageDraw.Draw(ov); boxes = [fitz.Rect(b[:4]) * u for b in p.get_text("words")]
    line = lambda pts, col, wd: g.line([(x * k, yy * k) for x, yy in pts], fill=col, width=int(wd * k), joint="curve")
    for _ in range(r.randint(2, 6)):  # pen: circles, underlines, strikes through nothing
        b = r.choice(boxes); col = r.choice([(200, 30, 40, 225), (28, 52, 170, 235), (20, 120, 60, 225), (210, 90, 20, 225)]); W = b.x1 - b.x0
        if r.random() < .5: line([(b.x0 - 6 + (W / 2 + 6) * (1 + math.cos(a / 20)), (b.y0 + b.y1) / 2 + (b.height * .62) * math.sin(a / 20) + a / 20) for a in range(140)], col, 3)
        else: line([(b.x0 + i, b.y1 - 2 + 4 * math.sin(i / 8)) for i in range(int(W * r.uniform(1, 2.5)))], col, 3.5)
    if r.random() < .6: b = r.choice(boxes); g.rectangle([b.x0 * k, b.y0 * k, min(w - 80, b.x0 + 420) * k, b.y1 * k], fill=(255, 235, 60, 120))
    for _ in range(r.randint(1, 3)):  # cups
        x, yy, q = r.randint(300, w - 300), r.randint(300, 1500), r.randint(110, 200); c0 = r.choice([(120, 74, 30), (90, 60, 40), (110, 40, 60)])
        for a, wd in ((70, 26), (95, 9)): g.ellipse([(x - q) * k, (yy - q) * k, (x + q) * k, (yy + q) * k], outline=c0 + (a,), width=wd * k)
        for _ in range(8): X, Y, s = x + r.randint(-260, 260), yy + r.randint(-230, 230), r.randint(3, 11); g.ellipse([(X - s) * k, (Y - s) * k, (X + s) * k, (Y + s) * k], fill=c0 + (90,))
    ov = ov.resize((w, h), Image.LANCZOS); im.paste(ov, (0, 0), ov); im = ImageChops.multiply(im, Image.new("RGB", (w, h), (250, 243, r.randint(215, 245))))
    fold = Image.new("L", (w, h), 255); f = ImageDraw.Draw(fold)
    for _ in range(r.randint(1, 3)): yy = r.randint(250, 1500); f.line([(0, yy), (w, yy + r.randint(-20, 20))], fill=r.randint(140, 180), width=r.randint(6, 12))
    im = ImageChops.multiply(im, fold.filter(ImageFilter.GaussianBlur(r.uniform(4, 8))).convert("RGB")); lo = r.randint(110, 190); sh = Image.linear_gradient("L").rotate(r.choice([0, 90, 180, 270])).resize((w, h)).point(lambda v: lo + v * (255 - lo) // 255); im = ImageChops.multiply(im, sh.convert("RGB"))
    im = Image.blend(im, Image.effect_noise(im.size, 60).convert("RGB"), r.uniform(.02, .08)); return im.rotate(r.choice([0, 0, 90, 180, 270]) + r.uniform(-4, 4), Image.BICUBIC, True, fillcolor=(92, 78, 66)).filter(ImageFilter.GaussianBlur(r.uniform(.3, .8))), want
def exact(want, got):
    g = [x.strip(".,;:") for x in got]; n = 0; miss = []
    for x in want:
        x = x.strip(".,;:"); (g.remove(x), None) if x in g else miss.append(x)
    return len(want) - len(miss), miss, g
if __name__ == "__main__":
    seeds = range(1, 9) if sys.argv[1] == "dev" else range(101, 113); P = [make(s) for s in seeds]; ims = [p[0].convert("L") if "old" in sys.argv else p[0] for p in P]; t = time.time(); got = c.read_pictures(ims, tempfile.mkdtemp(dir=T)); t = time.time() - t; A = B = 0
    for s, (im, want), (w, turn, tilt) in zip(seeds, P, got): n, miss, left = exact(want, [x[0] for x in w]); A += n; B += len(want); print("%3d  %3d of %3d  turned %3d  missed %s | read %s" % (s, n, len(want), turn, miss[:9], left[:9]))
    print("%s: %d of %d words exactly right, %.1f%%, %.1f s a page" % (" ".join(sys.argv[1:]), A, B, 100 * A / B, t / len(P)))

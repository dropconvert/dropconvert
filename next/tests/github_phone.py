"""The README's phone picture, light and dark: the web page on a phone's home screen, and opened like an app. The app's screens are real
(web/, on a hidden Chrome at a phone's size); the phone and its home screen are drawn."""
import sys, os; ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); sys.path.insert(0, os.path.join(ROOT, "web", "tests"))
from drive import *
from PIL import Image, ImageDraw, ImageFont, ImageFilter
D = os.path.join(ROOT, "work", "tests", "github_samples"); find = lambda n: next(os.path.join(a, n) for a, _, f in os.walk(D) if n in f)
L = Image.LANCZOS; Z = 3; W, H, BAR = 390, 844, 50; F = lambda n, z: ImageFont.truetype("C:/Windows/Fonts/" + n, z); SEMI, REG = "seguisb.ttf", "segoeui.ttf"
def rnd(im, r, k=2): w, h = im.size; m = Image.new("L", (w * k, h * k), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * k - 1, h * k - 1), r * k, fill=255); im = im.convert("RGBA"); im.putalpha(m.resize((w, h), L)); return im
def put(S, im, x, y, blur=0, dark=110):
    if blur: s = Image.new("RGBA", S.size, (0, 0, 0, 0)); s.paste((0, 0, 0, dark), (x, y + blur // 2), im.getchannel("A").point(lambda v: v * dark // 255)); S.alpha_composite(s.filter(ImageFilter.GaussianBlur(blur)))
    l = Image.new("RGBA", S.size, (0, 0, 0, 0)); l.paste(im, (x, y)); S.alpha_composite(l)
def status(im, ink):
    g = ImageDraw.Draw(im); g.text((52 * Z, 29 * Z), "10:24", font=F(SEMI, 17 * Z), fill=ink, anchor="mm"); x, y = 322 * Z, 23 * Z
    for i in range(4): g.rounded_rectangle((x - 30 * Z + i * 5 * Z, y + (9 - 3 * i) * Z, x - 27 * Z + i * 5 * Z, y + 12 * Z), Z, fill=ink)
    g.rounded_rectangle((x, y, x + 25 * Z, y + 12 * Z), 4 * Z, outline=ink, width=Z); g.rounded_rectangle((x + 2 * Z, y + 2 * Z, x + 20 * Z, y + 10 * Z), 2 * Z, fill=ink); g.rounded_rectangle((127 * Z, 836 * Z, 263 * Z, 840 * Z), 2 * Z, fill=ink); return im
def shots(t):
    s = serve(); u = "http://127.0.0.1:%d/" % s.server_port; o = {}
    with Phone(u, (W, H - BAR), Z, "iphone") as p:
        p.cmd("Emulation.setSafeAreaInsetsOverride", insets={"bottom": 24})
        def grab(n): time.sleep(.5); a = Image.open(p.shot(os.path.join(tempfile.gettempdir(), "dc_%s.png" % n))).convert("RGB"); f = Image.new("RGB", (W * Z, H * Z), a.getpixel((3, 3))); f.paste(a, (0, BAR * Z)); o[n] = status(f, "#f4f6f9" if t == "dark" else "#0f172a")
        p.js("keep.set('look','%s');keep.set('tip','off');return 1" % t); p.go(u); p.js("document.head.append(el('style','::-webkit-scrollbar{display:none}'));return 1"); grab("start")
        print(t, p.errors)
    s.shutdown(); return o
def home(t):
    """A home screen with plain, nameless icons, so DropConvert is the one that's seen."""
    ph = Image.open(find("Lake morning.jpg")).convert("RGB"); h = H * Z; w = ph.width * h // ph.height; ph = ph.resize((w, h), L).crop(((w - W * Z) // 2, 0, (w + W * Z) // 2, h)).filter(ImageFilter.GaussianBlur(5)); ph = Image.blend(ph, Image.new("RGB", ph.size, "#0c1220"), .22 if t == "light" else .5).convert("RGBA"); o = Image.new("RGBA", ph.size, (0, 0, 0, 0)); g = ImageDraw.Draw(o); n = 64
    at = lambda c, r: ((27 + c * 90) * Z, (86 + r * 100) * Z)
    for r in range(5):
        for c in range(4):
            if (r, c) != (0, 1) and r * 4 + c < 18: x, y = at(c, r); g.rounded_rectangle((x, y, x + n * Z, y + n * Z), 15 * Z, fill=(255, 255, 255, 64)); g.rounded_rectangle((x + 14 * Z, y + 73 * Z, x + 50 * Z, y + 79 * Z), 3 * Z, fill=(255, 255, 255, 80))
    g.rounded_rectangle((13 * Z, 738 * Z, 377 * Z, 826 * Z), 30 * Z, fill=(255, 255, 255, 50))
    for c in range(4): x = (27 + c * 90) * Z; g.rounded_rectangle((x, 750 * Z, x + n * Z, (750 + n) * Z), 15 * Z, fill=(255, 255, 255, 70))
    ph.alpha_composite(o); x, y = at(1, 0); i = rnd(Image.open(os.path.join(ROOT, "web", "img", "icon-180.png")).convert("RGB").resize((n * Z, n * Z), L), 15 * Z); put(ph, i, x, y, 24, 120); ImageDraw.Draw(ph).text((x + n * Z // 2, y + 77 * Z), "DropConvert", font=F(SEMI, 13 * Z), fill="#fff", anchor="mm"); return status(ph.convert("RGB"), "#fff")
def phone(im, w, t):
    """A plain phone round a screen, w pixels wide."""
    b = 11 * Z; a = Image.new("RGB", (im.width + 2 * b, im.height + 2 * b), "#0b0e13"); a = rnd(a, 62 * Z); a.alpha_composite(rnd(im, 52 * Z), (b, b)); g = ImageDraw.Draw(a); g.rounded_rectangle((Z, Z, a.width - Z, a.height - Z), 61 * Z, outline="#59616f" if t == "dark" else "#3a4250", width=2 * Z); g.rounded_rectangle((b + 145 * Z, b + 14 * Z, b + 245 * Z, b + 42 * Z), 14 * Z, fill="#0b0e13"); return a.resize((w, a.height * w // a.width), L)
def make(t, s, hm):
    dark = t == "dark"; desk, tx, soft, acc = ("#1d232c", "#f4f6f9", "#a3adbb", "#4d94f8") if dark else ("#e8edf5", "#1f2937", "#566173", "#2563eb"); w = 1910
    def arrow(S, x, y): g = ImageDraw.Draw(S); g.line((x, y, x + 62, y), fill=acc, width=9); g.line([(x + 38, y - 25), (x + 63, y), (x + 38, y + 25)], fill=acc, width=9, joint="curve")
    S = Image.new("RGBA", (w, 876), desk); g = ImageDraw.Draw(S); pw = 800  # (the owner's C, zoomed in: only the top of each phone)
    for x, im, a, b in ((75, hm, "Tap the icon", "It's on your home screen"), (1035, s["start"], "It opens like an app", "Full screen, and it works offline")): g.text((x + pw // 2, 62), a, font=F(SEMI, 54), fill=tx, anchor="mm"); g.text((x + pw // 2, 126), b, font=F(REG, 40), fill=soft, anchor="mm"); put(S, phone(im, pw, t), x, 184, 30, 120)
    arrow(S, 924, 560)
    return rnd(S.convert("RGB"), 22)
if __name__ == "__main__":
    for t in ("light", "dark"):
        s, hm = shots(t), home(t)
        make(t, s, hm).save(os.path.join(ROOT, "docs", "phone_%s.png" % t), optimize=True)
    print("done")

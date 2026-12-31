"""The "Easy install" GIF for the README (docs/install.gif), 1200x750, on solid blue, in the
app's own fonts, cards and ticks. python install_gif.py light blue (or light|dark, plain)

The installer is redrawn large rather than recorded, so it stays sharp: same words, colours,
logo and icons as the real window (SetupWindow), at the spots measured from it. If the
installer's look changes, change it here too (compare with pill_shot.py).
After "Open DropConvert" the real app opens (pictures from next/tests/github_install.py, which
runs this too): two photos drop in and slide together into one PDF.
"""
import json
import math
import os
import sys
import scratch
from scratch import S, ROOT
MODE = "dark" if "dark" in sys.argv else "light"
DARK = MODE == "dark"
scratch.use_settings("install_gif_%s.json" % ("blue" if "blue" in sys.argv else MODE))
import dropconvert as pc
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, SS, K = 1600, 1000, 2, 1.7  # K: how much bigger than the real window
T = pc.THEMES[MODE]
BACK = T["bg"] if DARK else "#e8edf5"  # (behind the windows)
WF = "C:/Windows/Fonts/"
WIN_W, TITLE = 502, 34
BLUE = T["accent"]
ONBLUE = "blue" in sys.argv  # white words on solid blue, the app itself in light
if ONBLUE:
    BACK = BLUE
INK, HI, DISC, MARK = ("#ffffff", "#bcd3ff", "#ffffff", BLUE) if ONBLUE else (
    T["text"], BLUE, BLUE, T["bg"] if DARK else "#ffffff")


def font(file, px):
    return ImageFont.truetype(WF + file, max(1, round(px)))


def fitted(file, words, width):
    """The font that makes these words as wide as in the real window."""
    return font(file, 100 * width * K * SS / font(file, 100).getlength(words))


HEAD = fitted("seguisb.ttf", "Install DropConvert", 246)
SUB = fitted("segoeui.ttf", "You can delete the setup file now.", 257)
OPT = fitted("segoeui.ttf", "Right-click menu", 127)
DESC = fitted("segoeui.ttf", "Right-click a file to convert it.", 194)
BTN = fitted("seguisb.ttf", "Open DropConvert", 172)
BAR = fitted("segoeui.ttf", "Install DropConvert", 103)


class Win:
    """Draws in the real window's pixels, onto the big picture."""

    def __init__(self, im, x, y):
        self.im, self.d, self.x, self.y = im, ImageDraw.Draw(im), x, y

    def at(self, x, y):
        return ((self.x + x * K) * SS, (self.y + y * K) * SS)

    def box(self, x0, y0, x1, y1, r, fill):
        a, b = self.at(x0, y0), self.at(x1, y1)
        self.d.rounded_rectangle((*a, b[0] - 1, b[1] - 1), min(r * K * SS, (b[1] - a[1]) / 2),
                                 fill=fill)

    def text(self, x, y, words, f, fill, anchor="lm"):
        self.d.text(self.at(x, y), words, font=f, fill=fill, anchor=anchor)

    def lines(self, shapes):
        for _, pts, fill, w in shapes:
            pts, w = [self.at(*p) for p in pts], w * K * SS
            self.d.line(pts, fill=fill, width=round(w), joint="curve")
            for x, y in (pts[0], pts[-1]):
                self.d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=fill)

    def button(self, x0, y0, x1, words, icon, fill, fg):
        self.box(x0, y0, x1, y0 + 46, 99, fill)
        if not icon:  # (plain words, in the middle)
            x, y = self.at((x0 + x1) / 2, y0 + 23.5)
            return self.d.text((x, y), words, font=BTN, fill=fg, anchor="mm")
        self.lines(pc.pill_icon(x0 + 35.5, y0 + 23, 23, icon, fg))
        self.text(x0 + 56, y0 + 23.5, words, BTN, fg)

    def logo(self, x, y, size):
        px = round(size * K * SS)
        im = pc.draw_logo(px, DARK).convert("RGBA")
        self.im.paste(im, tuple(round(v) for v in self.at(x, y)), im)


SHADES = {}


def shade(im, x, y, w, h, k=1):
    """A window's soft shadow and thin edge, on a picture k times the size."""
    key = (round(x), round(y), round(w), round(h), k)
    if key not in SHADES:
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).rounded_rectangle((x, y + 14, x + w, y + h + 14), 14, fill=90 if DARK else 46)
        SHADES[key] = m.filter(ImageFilter.GaussianBlur(24)).resize((W * k, H * k))
    im.paste("#0a0f18" if DARK else "#0b2560" if ONBLUE else "#334155", (0, 0), SHADES[key])
    ImageDraw.Draw(im).rounded_rectangle([round(v * k) for v in (x - 1.5, y - 1.5, x + w + 1.5, y + h + 1.5)],
                                         15 * k, fill=T["line"])


def window(im, done, fill=None, hot=False, height=None):
    """fill: None, or 0..1 while it installs. hot: the pointer is on the main button."""
    h = height or TITLE + (215 if done else 453)
    x, y = W - 80 - WIN_W * K, (H - h * K) / 2
    shade(im, x, y, WIN_W * K, h * K, SS)
    w = Win(im, x, y)
    w.box(0, 0, WIN_W, h, 8, T["bg"])
    w.logo(8, 9, 16)
    w.text(31, 17.5, "Install DropConvert", BAR, T["text"])
    w.lines([("line", ((382, 18), (392, 18)), T["text"], 1),
             ("line", ((474, 13), (484, 23)), T["text"], 1),
             ("line", ((474, 23), (484, 13)), T["text"], 1)])
    w.y += TITLE * K
    w.logo(31, 31, 52)
    w.text(97, 48, "DropConvert is ready" if done else "Install DropConvert", HEAD, T["text"])
    w.text(97, 77, "You can delete the setup file now." if done
           else "Version %s   ·   Free and open source" % pc.APP_VERSION, SUB, T["muted"])
    go = T["go_hover"] if hot else T["go"]
    if done:
        w.button(144, 143, 241, "Close", None, T["tint_hover"], T["text"])
        w.button(251, 143, 471, "Open DropConvert", None, go, T["on_go"])
        return w
    for ty, on, words, desc in ((112, 1, "Start menu", "Search for DropConvert to open it."),
                                (176, 1, "Desktop icon", ""),
                                (222, 1, "Right-click menu", "Right-click a file to convert it."),
                                (286, 1, "Open with", "Adds it to Windows' “Open with” list.")):
        w.box(31, ty, 81, ty + 28, 14, BLUE if on else T["switch_off"])
        kx = 56 if on else 34
        w.box(kx, ty + 3, kx + 22, ty + 25, 11, "#ffffff")
        w.text(95, ty + 15, words, OPT, T["text"])
        w.text(95, ty + 37, desc, DESC, T["muted"])
    if fill is None:
        w.button(188, 381, 327, "Cancel", "x", T["tint_hover"], T["text"])
        w.button(337, 381, 471, "Install", "tray", go, T["on_go"])
        return w
    w.button(188, 381, 327, "Cancel", "x", T["tint"], T["dim"])
    w.button(337, 381, 471, "Install", "tray", T["tint"], T["dim"])
    if fill > 0:  # the green one, uncovered from the left
        full = im.copy()
        Win(full, w.x, w.y).button(337, 381, 471, "Install", "tray", T["go"], T["on_go"])
        a, b = w.at(337, 381), w.at(337 + 134 * fill, 427)
        spot = tuple(round(v) for v in (*a, *b))
        if spot[2] > spot[0]:
            im.paste(full.crop(spot), spot[:2])
    return w


def tick(d, x, y, k, fill, w):
    pts = [(x + a * k, y + b * k) for a, b in ((-8, 0.5), (-2.5, 6), (8.500, -5.500))]
    d.line(pts, fill=fill, width=round(w), joint="curve")
    for px, py in (pts[0], pts[-1]):
        d.ellipse((px - w / 2, py - w / 2, px + w / 2, py + w / 2), fill=fill)


def two(d, x, y, a, b, f, anchor="lm"):
    """Words in two colours, like the logo's name."""
    if anchor == "mm":
        x -= f.getlength(a + b) / 2
    d.text((x, y), a, font=f, fill=INK, anchor="lm")
    d.text((x + f.getlength(a), y), b, font=f, fill=HI, anchor="lm")


def words(im):
    """The left side: the name, "Easy install", and three points with round ticks (no boxes)."""
    d = ImageDraw.Draw(im)
    logo = pc.draw_logo(54 * SS, DARK).convert("RGBA")
    if ONBLUE:  # the logo the other way round: a white tile with a blue page
        low = int(BLUE[1:3], 16)
        k = logo.convert("RGB").getchannel("R").point(lambda v: 255 - max(0, min(255, round((v - low) * 255 / (255 - low)))))
        turned = Image.composite(Image.new("RGB", logo.size, "#ffffff"), Image.new("RGB", logo.size, BLUE), k)
        turned.putalpha(logo.getchannel("A"))
        logo = turned
    im.paste(logo, (72 * SS, 290 * SS), logo)
    two(d, 139 * SS, 316 * SS, "drop", "convert", font("segoeuib.ttf", 40 * SS))
    two(d, 69 * SS, 426 * SS, "Easy ", "install", font("segoeuib.ttf", 84 * SS))
    for i, t in enumerate(("One small file", "No admin password", "No account, no ads")):
        y = 528 + i * 76
        d.ellipse([v * SS for v in (72, y - 23, 118, y + 23)], fill=DISC)
        tick(d, 95 * SS, y * SS, 23 / 17 * SS, MARK, 5.52 * SS)
        d.text((138 * SS, (y - 1) * SS), t, font=font("seguisb.ttf", 35 * SS), fill=INK, anchor="lm")


def pointer(im, x, y, down=False):
    k = 2.1 * SS * (0.88 if down else 1)
    pts = [(0, 0), (0, 17), (4, 13.2), (6.8, 19.4), (9.4, 18.2), (6.7, 12.2), (12, 12)]
    pts = [(x * SS + a * k, y * SS + b * k) for a, b in pts]
    d = ImageDraw.Draw(im)
    d.line(pts + pts[:2], fill="#ffffff", width=round(2.6 * k), joint="curve")
    d.polygon(pts, fill="#111827")


BASE = Image.new("RGB", (W * SS, H * SS), BACK)
words(BASE)
if os.environ.get("INSTALL_LOOK"):  # just a still of these words
    im = BASE.copy()
    window(im, False)
    im.resize((W, H), Image.LANCZOS).save(os.environ["INSTALL_LOOK"])
    raise SystemExit
frames, times = [], []


def frame(ms, done=False, fill=None, hot=False, at=None, down=False, height=None):
    im = BASE.copy()
    window(im, done, fill, hot, height)
    if at:
        pointer(im, *at, down=down)
    frames.append(im.resize((W, H), Image.HAMMING))
    times.append(ms)


def ease(t):
    return t * t * t * (t * (6 * t - 15) + 10)


def spot(done, x, y):
    h = TITLE + (215 if done else 453)
    return W - 80 - WIN_W * K + x * K, (H - h * K) / 2 + (TITLE + y) * K


away, install, openit = (1010, 905), spot(False, 452, 416), spot(True, 452, 178)


def move(a, b, n, soft=None, **k):
    for i in range(1, n + 1):
        t = (soft or ease)(i / n)
        at = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        frame(30, at=at, hot=i > n - 5, **k)


frame(300, at=away)  # (it gets going at once)
move(away, install, 22, soft=lambda t: 1 - (1 - t) ** 3 if t > .2 else t * 2.44)
frame(350, at=install, hot=True)
frame(120, at=install, hot=True, down=True)
N = 60
for i in range(N + 1):  # the green sweeps across
    frame(30, fill=1 - (1 - i / N) ** 1.7, at=install)
frame(400, fill=1, at=install)
frame(500, done=True, at=install)
move(install, openit, 26, done=True)
frame(450, done=True, at=openit, hot=True)
frame(120, done=True, at=openit, hot=True, down=True)

# ---- the app opens, and two photos become one PDF
SHOTS = os.path.join(ROOT, "work", "tests", "next")
G = json.load(open(os.path.join(SHOTS, "inst.json")))
AH = 900
AW = round(AH * 1240 / 880)
AX, AY, AK = (W - AW) // 2, (H - AH) // 2, AW / 1240


def corners(size, r):
    m = Image.new("L", (size[0] * 4, size[1] * 4), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] * 4 - 1, size[1] * 4 - 1), r * 4, fill=255)
    return m.resize(size, Image.LANCZOS)


ROUND, APP = corners((AW, AH), 14), {}
for n in ("empty", "over", "files", "hot", "p0", "p100", "saved"):
    im = Image.open(os.path.join(SHOTS, "inst_%s_%s.png" % (MODE, n))).convert("RGB")
    APP[n] = Image.new("RGB", (W, H), BACK)
    shade(APP[n], AX, AY, AW, AH)
    APP[n].paste(im.resize((AW, AH), Image.LANCZOS), (AX, AY), ROUND)


def show(im, ms=30, at=None, down=False):
    im = (APP[im] if isinstance(im, str) else im).copy()
    if at:  # the pointer, drawn big and shrunk
        x, y = int(at[0]), int(at[1])
        spot = im.crop((x - 6, y - 6, x + 44, y + 54)).resize((50 * SS, 60 * SS), Image.LANCZOS)
        pointer(spot, 6 + at[0] - x, 6 + at[1] - y, down)
        im.paste(spot.resize((50, 60), Image.LANCZOS), (x - 6, y - 6))
    frames.append(im)
    times.append(ms)


def tile(photos, name, badge=None, w=330):
    """A white card with a photo (or a little pile of pages) and its name."""
    k, h = 3, round(w * .98)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), 22 * k, fill=T["card"], outline=T["line"] if DARK else "#c3cede", width=2 * k)
    n = len(photos)
    step = 34 / (n - 1) if n > 1 else 0  # (the pile is as wide with 2 photos as with 4)
    for i, p in reversed(list(enumerate(photos))):
        pw = round((w - 44 - (n - 1) * step) * k)
        ph = pw * 2 // 3
        x, y = round((22 + i * step) * k), round((22 + (n - 1 - i) * step) * k)
        t = (Image.open(p).convert("RGB") if isinstance(p, str) else p).resize((pw, ph), Image.LANCZOS)
        if n > 1:
            d.rounded_rectangle((x - 5 * k, y - 5 * k, x + pw + 5 * k, y + ph + 5 * k), 11 * k, fill="#cfd8e6")
            d.rounded_rectangle((x - 4 * k, y - 4 * k, x + pw + 4 * k, y + ph + 4 * k), 10 * k, fill="#ffffff")
        c.paste(t, (x, y), corners((pw, ph), 8 * k).resize((pw, ph)))
    y, f = (h - 38) * k, font("seguisb.ttf", 25 * k)
    if badge:
        b = ImageFont.truetype(os.path.join(ROOT, "fonts", "Archivo-SemiExpanded-ExtraBold.ttf"), 20 * k)
        bw, tw = b.getlength(badge) + 24 * k, f.getlength(name)
        x = (w * k - bw - 12 * k - tw) / 2
        d.rounded_rectangle((x, y - 18 * k, x + bw, y + 18 * k), 9 * k, fill=BLUE)
        d.text((x + bw / 2, y), badge, font=b, fill="#ffffff", anchor="mm")
        d.text((x + bw + 12 * k, y), name, font=f, fill=T["text"], anchor="lm")
    else:
        d.text((w * k / 2, y), name, font=f, fill=T["text"], anchor="mm")
    return c


def put(im, c, x, y, k=1.0, see=1.0):
    """A card with its middle at x, y, k times its size."""
    w, h = max(2, round(c.width / 3 * k)), max(2, round(c.height / 3 * k))
    t = c.resize((w, h), Image.LANCZOS)
    if see < 1:
        t.putalpha(t.getchannel("A").point(lambda v: round(v * see)))
    im.paste(t, (round(x - w / 2), round(y - h / 2)), t)


PHOTOS = [os.path.join(SHOTS, "inst", "Documents", n) for n in ("Sunset hills.jpg", "Green valley.jpg")]
TWO = [tile([p], os.path.basename(p)) for p in PHOTOS]
ONE = tile(PHOTOS, G["name"][:-4], "PDF", 380)
mid = (AX + (G["drop"][0] + G["drop"][2] / 2) * AK, AY + (G["drop"][1] + G["drop"][3] / 2) * AK)
gx, gy, gw, gh = G["go"][0] * AK + AX, G["go"][1] * AK + AY, G["go"][2] * AK, G["go"][3] * AK
press = (gx + gw * .62, gy + gh * .55)

last, plain = frames[-1], Image.new("RGB", (W, H), BACK)
for i in range(1, 9):  # the installer goes
    show(Image.blend(last, plain, ease(i / 8)))
for i in range(1, 15):  # the app comes up, a little smaller at first
    t = ease(i / 14)
    k = .86 + .14 * t
    small = APP["empty"].crop((AX, AY, AX + AW, AY + AH)).resize((round(AW * k), round(AH * k)), Image.LANCZOS)
    im = plain.copy()
    im.paste(small, ((W - small.width) // 2, (H - small.height) // 2),
             corners(small.size, 14).point(lambda v: round(v * t)))
    show(im)
show("empty", 450)
for i in range(1, 41):  # two photos come in from the sides
    t = ease(i / 40)
    im = APP["over" if t > .55 else "empty"].copy()
    for c, s in zip(TWO, (-1, 1)):
        put(im, c, mid[0] + s * (150 + (1 - t) * 1000), mid[1] + 10 - 60 * 4 * t * (1 - t), .8)
    show(im)
show(frames[-1], 250)
for i in range(1, 10):  # and drop
    im = APP["over"].copy()
    for c, s in zip(TWO, (-1, 1)):
        put(im, c, mid[0] + s * 150, mid[1] + 10, .8 * (1 - .5 * ease(i / 9)), 1 - ease(i / 9))
    show(im)
for i in range(1, 9):
    show(Image.blend(APP["over"], APP["files"], ease(i / 8)))
show("files", 500)
start = (mid[0], mid[1] + 40)
for i in range(1, 27):
    t = ease(i / 26)
    at = (start[0] + (press[0] - start[0]) * t, start[1] + (press[1] - start[1]) * t)
    show("hot" if t > .93 else "files", at=at)
show("hot", 250, press)
show("hot", 110, press, True)
for i in range(31):  # Export fills with green
    im, x = APP["p0"].copy(), round(gx + gw * ease(i / 30))
    if x > gx + 1:
        spot = (int(gx) - 2, int(gy) - 2, x, int(gy + gh) + 3)
        im.paste(APP["p100"].crop(spot), spot[:2])
    show(im, at=press)
for i in range(1, 7):
    show(Image.blend(APP["p100"], APP["saved"], ease(i / 6)), at=press)
show("saved", 350, press)
veil = plain
cx, cy = W / 2, H / 2
for i in range(1, 17):  # the two photos come forward over the blue
    t = ease(i / 16)
    im = Image.blend(APP["saved"], veil, t)
    for c, s in zip(TWO, (-1, 1)):
        put(im, c, cx + s * 260, cy, .7 + .4 * t, t)
    show(im)
show(frames[-1], 450)
for i in range(1, 25):  # slide together
    t = ease(i / 24)
    im = veil.copy()
    for c, s in reversed(list(zip(TWO, (-1, 1)))):
        put(im, c, cx + s * 260 * (1 - t), cy, 1.1)
    show(im)
LINES = {}


def line(im, see, n=2):
    """"24 photos. One PDF." under the card; the words stay put while the number runs."""
    if n not in LINES:
        t = Image.new("RGBA", (W * SS, 160 * SS), Image.new("RGB", (1, 1), BACK).getpixel((0, 0)) + (0,))
        f, d = font("segoeuib.ttf", 62 * SS), ImageDraw.Draw(t)
        x = (W * SS - f.getlength("24 photos. One PDF.")) / 2 + f.getlength("24")
        d.text((x, 80 * SS), str(n), font=f, fill=HI, anchor="rm")
        d.text((x, 80 * SS), " photos. One PDF.", font=f, fill=INK, anchor="lm")
        LINES[n] = t.resize((W, 160), Image.LANCZOS)
    t = LINES[n].copy()
    if see < 1:
        t.putalpha(t.getchannel("A").point(lambda v: round(v * see)))
    im.paste(t, (0, round(H / 2 + 218 + 24 * (1 - see))), t)


for i in range(1, 17):  # and are one
    t = ease(i / 16)
    im = veil.copy()
    if t < .6:
        put(im, TWO[0], cx, cy - 70 * t, 1.1)
    put(im, ONE, cx, cy - 70 * t, .9 + .25 * t + .06 * 4 * t * (1 - t), min(1, t * 1.7))
    line(im, t)
    show(im)
im = veil.copy()
put(im, ONE, cx, cy - 70, 1.15)
line(im, 1)
show(im, 700)


def tinted(p, turn):
    """The same picture in other colours: more made-up photos."""
    h, a, v = Image.open(p).convert("HSV").split()
    return Image.merge("HSV", (h.point(lambda x: (x + turn) % 256), a, v)).convert("RGB")


MORE = [Image.open(p).convert("RGB") for p in PHOTOS] + [
    Image.open(os.path.join(SHOTS, "inst", "Lake morning.jpg")).convert("RGB"), tinted(PHOTOS[1], 244),
    tinted(PHOTOS[0], 12), tinted(PHOTOS[1], 18)]
PILES = [ONE] + [tile([PHOTOS[0]] + MORE[2:2 + n], G["name"][:-4], "PDF", 380) for n in (1, 2, 3)]
MINI = []
for t in MORE:  # little photos with a white edge
    c = Image.new("RGBA", (3 * 200, 3 * 137), "#ffffff")
    c.paste(t.resize((3 * 188, 3 * 125), Image.LANCZOS), (18, 18))
    c.putalpha(corners(c.size, 30))
    MINI.append(c)
FLY, leave, at_ = 15, [], 0.0
for i in range(22):  # (each leaves a little sooner after the one before)
    leave.append(round(at_))
    at_ += max(1.3, 4.5 - i * .3)
for f in range(leave[-1] + FLY + 5):  # 22 more fly in from all round, and the number runs up
    im = veil.copy()
    there = sum(f >= x + FLY for x in leave)
    just = max([x + FLY for x in leave if f >= x + FLY] or [-9])
    put(im, PILES[min(3, (there + 2) // 3)], cx, cy - 70, 1.15 + .025 * max(0, 1 - (f - just) / 4))
    for i, x in reversed(list(enumerate(leave))):
        if x <= f < x + FLY:
            t = ((f - x + 1) / FLY) ** 1.6
            # (the golden ratio spreads them out; none comes from below, over the words)
            a = -math.pi * 1.12 + (i * .618 % 1) * math.pi * 1.24
            put(im, MINI[i % len(MINI)], cx + math.cos(a) * 1000 * (1 - t), cy - 90 + math.sin(a) * 700 * (1 - t),
                1.15 - .35 * t, min(1, (1 - t) * 5))
    line(im, 1, 2 + there)
    show(im)
im = frames[-1]
show(im, 2400)
for i in range(1, 11):  # back to the start, without a jump
    show(Image.blend(im, frames[0], ease(i / 10)))

if __name__ == "__main__":
    # two sets of colours, one for the installer and one for the app, each from every kind of
    # frame there (the fades too) and with the exact background: nothing flickers or goes grey
    first = times.index(120, times.index(120) + 1) + 1

    def colours(some):
        mix = Image.new("RGB", (800, 500 * len(some)))
        for i, f in enumerate(some):
            mix.paste(f.resize((800, 500), Image.LANCZOS), (0, i * 500))
        own = [BACK, INK, HI, T["text"], BLUE, T["card"], T["bg"], T["go"], T["muted"]]  # (exactly these too)
        n = 256 - len(own)
        pal = mix.quantize(n, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).getpalette()[:n * 3]
        for c in own:
            pal += Image.new("RGB", (1, 1), c).getpixel((0, 0))
        out = Image.new("P", (1, 1))
        out.putpalette(pal)
        return out
    A = colours([frames[0], frames[32], frames[33 + N // 2], frames[first - 1]])
    both = Image.new("RGB", (W, H), BACK)
    for i, c in enumerate(TWO):  # (the photos count for more: their skies are soft)
        put(both, c, W / 4 + i * W / 2, H / 2, 2.2)
    B = colours([APP["over"], APP["files"], APP["p100"], im, both, both] + [frames[i] for i in range(first, len(frames), 9)] + frames[-60:-12:8])
    frames = [f.resize((1200, 750), Image.LANCZOS) for f in frames]  # (lighter, so it starts sooner)
    out = [f.quantize(palette=A if i < first else B, dither=Image.Dither.NONE) for i, f in enumerate(frames)]
    path = os.environ.get("INSTALL_OUT") or os.path.join(ROOT, "docs", "install.gif" if ONBLUE else "install_%s.gif" % MODE)
    out[0].save(path, save_all=True, append_images=out[1:], duration=times, loop=0, optimize=False)
    sheet = Image.new("RGB", (4 * 610, 4 * 385), "#888")
    for n in range(16):
        i = 0 if not n else first + (n - 1) * (len(out) - 90 - first) // 5 if n < 6 else len(out) - 90 + (n - 6) * 77 // 9
        sheet.paste(out[i].convert("RGB").resize((600, 375), Image.LANCZOS), (n % 4 * 610, n // 4 * 385))
    sheet.save(os.path.join(S, "install_gif_sheet_%s.png" % ("blue" if ONBLUE else MODE)))
    print(os.path.join(S, "install_gif_sheet_%s.png" % ("blue" if ONBLUE else MODE)))
    print(len(out), "frames", sum(times) / 1000, "s", round(os.path.getsize(path) / 1e6, 2), "MB")

"""Two README pictures, light and dark: docs/looks_*.png (six looks, fanned out, over the nine colours: the owner's B) and
docs/desktop_*.png (right-click a file, or drop it on the taskbar's panel, in one picture: the owner's ask). The panel is the
real one, from github_shots; the menu is drawn, with the words the app really adds for a HEIC photo."""
from look import *
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, ROOT); import dropconvert as c
F = lambda n, z: ImageFont.truetype(n, z); L = Image.LANCZOS; DOCS = os.path.join(ROOT, "docs"); BLACK = (0, 0, 0)
def rnd(im, r, line=None):
    im = im.convert("RGB"); w, h = im.size; m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), r * 2, fill=255)
    if line: ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), r, outline=line, width=2)
    im = im.convert("RGBA"); im.putalpha(m.resize((w, h), L)); return im
def put(S, im, x, y, blur=0, dark=110):
    if blur: s = Image.new("RGBA", S.size, (0, 0, 0, 0)); s.paste(BLACK + (dark,), (x, y + blur // 2), im.getchannel("A").point(lambda v: v * dark // 255)); S.alpha_composite(s.filter(ImageFilter.GaussianBlur(blur)))
    S.alpha_composite(im, (x, y))
# ----- the looks
LOOKS = [("dark", "black", "Blue"), ("dark", "slate", "Teal"), ("dark", "slate", "Blue"), ("light", "slate", "Pink"), ("light", "slate", "Cream"), ("light", "slate", "Blue")]; ims = []
with Look(name="looks", size=(1116, 748), settings={"tray": False}) as d:
    w, h = d.js("[innerWidth,innerHeight]"); d.add([D + n for n in ("Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg")]); d.mouse("mouseMoved", 120, h - 190); d.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2, mobile=False); d.js("document.activeElement.blur();return 1")
    for t, s, k in LOOKS: d.js("await call('set','theme','%s');await call('set','dark_style','%s');await call('set','color','%s');return 1" % (t, s, k)); d.settle(700); ims.append(Image.open(d.shot("looks")).convert("RGB"))
def looks(t):
    S = Image.new("RGBA", (2000, 1090), (0, 0, 0, 0)); w = 1180; r, gap = 26, 24
    for i, im in enumerate(ims): put(S, rnd(im.resize((w, im.height * w // im.width), L), 18, "#4a5260" if i < 3 else "#cfd6e2"), 2000 - 16 - w - 158 * i, 14 + 30 * i, 20, 90)
    x = (2000 - 10 * r * 2 - 9 * gap) // 2; k = 4; n = r * 2 * k; wheel = [tuple(int(v[i:i + 2], 16) for i in (1, 3, 5)) for v in ("#e5484d", "#f5a524", "#46a758", "#0091ff", "#8e4ec6", "#e5484d")]
    for a in ["#f3e6cb" if name == "Cream" else v[t == "dark"] for name, v in c.COLORS.items()] + [None]:  # (the dots in Settings, the last one for a colour of your own)
        o = Image.new("RGB", (n, n), a or "#fff"); g = ImageDraw.Draw(o)
        if not a:
            for i in range(720): q, f = divmod(i / 144, 1); u, v = wheel[int(q)], wheel[int(q) + 1]; g.pieslice((-n, -n, n * 2, n * 2), i / 2 - 90, i / 2 - 89, fill=tuple(round(m + (z - m) * f) for m, z in zip(u, v)))
        m = Image.new("L", (n, n), 0); ImageDraw.Draw(m).ellipse((0, 0, n - 1, n - 1), fill=255); o = o.convert("RGBA"); e = Image.new("RGBA", (n, n), (0, 0, 0, 0)); ImageDraw.Draw(e).ellipse((0, 0, n - 1, n - 1), outline=(127, 127, 127, 90), width=2 * k); o.alpha_composite(e); o.putalpha(m)
        S.alpha_composite(o.resize((r * 2, r * 2), L), (x, 1026)); x += r * 2 + gap
    S.save(os.path.join(DOCS, "looks_%s.png" % t), optimize=True)
# ----- the desktop
def desktop(t):
    dark = t == "dark"; desk, bar, tx, ln, mb, ho, pick, edge = ("#1d232c", "#161b22", "#f4f6f9", "#434a55", "#2b2f36", "#3f4651", "#2a3a52", "#4d74ad") if dark else ("#e8edf5", "#f6f8fc", "#1f2937", "#d0d7e2", "#fbfcfe", "#e6ebf3", "#d3e2fb", "#8db4f2")
    W, H, B = 1910, 1000, 88; S = Image.new("RGBA", (W, H), desk); g = ImageDraw.Draw(S); f = F("segoeui.ttf", 34); head = F("seguisb.ttf", 40); sub, soft = F("segoeui.ttf", 32), "#a3adbb" if dark else "#566173"; g.text((40, 30), "Right-click a file", font=head, fill=tx); g.text((40, 84), "Pick a type and it converts right away", font=sub, fill=soft)
    logo = Image.open(os.path.join(DOCS, "logo.png")).convert("RGBA"); photo = Image.open(D + "Sunset hills.jpg").convert("RGB")
    g.rounded_rectangle((40, 162, 318, 408), 14, fill=pick, outline=edge, width=2); put(S, rnd(photo.resize((246, 164), L), 10), 56, 178); g.text((179, 352), "Sunset hills.heic", font=F("segoeui.ttf", 31), fill=tx, anchor="ma")
    def menu(x, y, w, rows, on, own=None):
        h = sum(14 if r == "-" else 60 for r in rows) + 20; m = Image.new("RGB", (w, h), mb); q = ImageDraw.Draw(m); Y = 10; at = {}
        for r in rows:
            if r == "-": q.line((14, Y + 7, w - 14, Y + 7), fill=ln, width=2); Y += 14; continue
            if r == on: q.rounded_rectangle((8, Y + 1, w - 8, Y + 59), 10, fill=ho)
            q.text((74 if own else 32, Y + 30), r, font=f, fill=tx, anchor="lm"); at[r] = y + Y
            if r == own: i = logo.resize((38, 38), L); m.paste(i, (22, Y + 11), i); q.line([(w - 36, Y + 20), (w - 25, Y + 30), (w - 36, Y + 40)], fill=tx, width=4, joint="curve")
            Y += 60
        put(S, rnd(m, 16, ln), x, y, 22); return at
    own = "Convert with DropConvert"; a = menu(334, 190, 544, ["Open", own, "Open with", "-", "Cut", "Copy", "-", "Delete", "Rename", "Properties"], own, own)
    b = menu(870, a[own] - 10, 286, [n[0] for n in c.QuickPage.targets("x.heic")] + ["-", "More options…"], "PNG")
    cur = Image.new("RGBA", (240, 336), (0, 0, 0, 0)); q = ImageDraw.Draw(cur); P = [(16, 16), (16, 240), (68, 194), (104, 278), (148, 259), (112, 178), (184, 172)]; q.polygon(P, fill="#111827"); q.line(P + P[:2], fill="#fff", width=16, joint="curve"); S.alpha_composite(cur.resize((58, 81), L), (1000, b["PNG"] + 22))
    g.rectangle((0, H - B, W, H), fill=bar); g.line((0, H - B, W, H - B), fill=ln, width=2); X = 1680; g.rounded_rectangle((X - 14, H - 76, X + 54, H - 12), 12, fill=ln); S.alpha_composite(logo.resize((40, 40), L), (X, H - 64)); g.line([(X - 78, H - 38), (X - 66, H - 50), (X - 54, H - 38)], fill=tx, width=4, joint="curve"); g.text((W - 40, H - 44), "10:24", font=F("segoeui.ttf", 30), fill=tx, anchor="rm")
    p = Image.open(os.path.join(DOCS, "tray_%s.png" % t)).convert("RGBA"); p = p.resize((590, 590 * p.height // p.width), L); px, py = W - 40 - 590, H - B - 22 - p.height; put(S, p, px, py, 22); g.text((px, py - 122), "Or use the taskbar icon", font=head, fill=tx); g.text((px, py - 68), "Click it, then drop a file in the panel", font=sub, fill=soft)
    k = 3; o = Image.new("RGB", (232 * k, 160 * k), "#fff"); o.paste(photo.resize((216 * k, 144 * k), L), (8 * k, 8 * k)); o = rnd(o, 12 * k).rotate(-6, Image.BICUBIC, True); o = o.resize((o.width // k, o.height // k), L); put(S, o, px - 84, py + 176, 16, 130)
    rnd(S, 22).save(os.path.join(DOCS, "desktop_%s.png" % t), optimize=True)
for t in ("light", "dark"): looks(t); desktop(t)
print("done")

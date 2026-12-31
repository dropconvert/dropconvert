"""The README's "A closer look" (docs/closer_*.png): the whole app in a small window, so its words can be read, with the title built in.
They sit side by side in a <pre>, which GitHub lets slide sideways. python github_closer.py light|dark"""
from look import *
from PIL import Image, ImageDraw, ImageFont
part = sys.argv[1]; DARK = part == "dark"; W, H, Z = 1180, 760, 2; TOP = 104; shots = {}
F = lambda f, s: ImageFont.truetype("C:/Windows/Fonts/" + f, s * Z)
SAY = [("quick", "Quick Convert", "Drop one file and pick what it becomes"), ("viewer", "View/Edit PDF", "Sign, fill in, highlight and move pages"), ("images", "To images", "See the exact size before you export"), ("lang", "Your language", "English, Spanish, French, German, Portuguese")]
def grab(d, n):
    w, h = d.js("[innerWidth,innerHeight]"); d.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=Z, mobile=False); d.mouse("mouseMoved", 120, h - 170); d.js("document.activeElement.blur();return 1"); d.settle(1000); shots[n] = Image.open(d.shot("cl_%s_%s" % (n, part))).convert("RGB"); d.cmd("Emulation.clearDeviceMetricsOverride"); d.settle(200)
def card(o):
    """The picture on a card of its own, in the colour GitHub has behind it. Never see-through: a phone in dark mode can show GitHub's light
    page (the GitHub setting wins over the phone's) and still pick the dark pictures, and their white titles were gone."""
    p = 24 * Z; w, h = o.width + 2 * p, o.height + 2 * p; m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 32 * Z, fill=255); c = Image.new("RGBA", (w, h), "#151b23" if DARK else "#f6f8fa"); c.alpha_composite(o, (p, p)); c.putalpha(m.resize((w, h), Image.LANCZOS)); return c
def rounded(im, r=12):
    """Round corners and a hairline, like the window on screen."""
    w, h = im.size; r *= Z; m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), r * 2, fill=255); im = im.copy(); ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), r, outline="#3a404c" if DARK else "#cfd6e2", width=Z); im.putalpha(m.resize((w, h), Image.LANCZOS)); return im
with Look(name="clo" + part, size=(W + 16, H + 8), settings={"theme": part, "tray": False}) as d:
    d.js("UI.links[1].click();return 1"); d.add([D + "Garden planner.pdf"]); d.js("preview();return 1"); grab(d, "images"); d.js("await call('clear');return 1")
    d.click(".quickbtn"); d.settle(200); d.drop([D + "Sunset hills.heic"]); d.wait("S.quick&&S.quick.file", 5); d.js("await call('quick_pick','PNG');return 1"); d.settle(400); grab(d, "quick"); d.js("await call('quick_close',false);await call('clear');UI.links[9].click();return 1")
    d.drop([D + "Garden planner.pdf"]); d.settle(600); grab(d, "viewer")
for l in ("es", "fr", "de", "pt"):
    with Look(name="clo" + part + l, size=(W + 16, H + 8), settings={"theme": part, "language": l, "tray": False}) as d: grab(d, l); side = d.js("document.querySelector('.side').getBoundingClientRect().width")
w, h = shots["quick"].size; g = 16 * Z; c = (w - 3 * g) // 4; s = Image.new("RGBA", (w, h), (0, 0, 0, 0))
for i, l in enumerate(("es", "fr", "de", "pt")):
    k = Image.new("RGB", (c, h), shots[l].getpixel((4 * Z, h // 2))); a = shots[l].crop((0, 0, int(side * Z) - 2 * Z, h)); k.paste(a, ((c - a.width) // 2, 0)); k = rounded(k); s.paste(k, (i * (c + g), 0), k)
shots["lang"] = s
for i, (n, a, b) in enumerate(SAY):
    im = shots[n] if n == "lang" else rounded(shots[n]); o = Image.new("RGBA", (w, h + TOP * Z), (0, 0, 0, 0)); t = ImageDraw.Draw(o); ink, sub = ("#e6edf3", "#9aa4b2") if DARK else ("#0f172a", "#56627a")
    t.text((4 * Z, 42 * Z), a, ink, F("seguisb.ttf", 38), anchor="ls"); t.text((4 * Z, 84 * Z), b, sub, F("segoeui.ttf", 28), anchor="ls"); t.text((w - 4 * Z, 42 * Z), "%d of %d" % (i + 1, len(SAY)), sub, F("segoeui.ttf", 28), anchor="rs"); o.paste(im, (0, TOP * Z), im)
    card(o).save(os.path.join(ROOT, "docs", "closer_%s_%s.png" % (n, part)), optimize=True)
print(part, "done", w, h, side)

"""The README's languages picture (docs/languages_*.png): the same page in four languages."""
from look import *
from PIL import Image, ImageDraw
part = sys.argv[1]; W, H = 1500, 940; ims = []
for k in ("es", "fr", "de", "pt"):
    with Look(name="gl" + part + k, size=(W + 16, H + 8), settings={"theme": part, "language": k}) as d:
        w, h = d.js("[innerWidth,innerHeight]"); d.add([D + n for n in ("Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg")]); d.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2, mobile=False); d.mouse("mouseMoved", 120, h - 170); d.js("document.activeElement.blur();preview();return 1"); d.settle(1000); ims.append(Image.open(d.shot("gl" + part + k)).convert("RGB"))
w, h = 1480, ims[0].height * 1480 // ims[0].width; G = 40; S = Image.new("RGBA", (2 * w + G, 2 * h + G), (0, 0, 0, 0))
m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 28, fill=255); m = m.resize((w, h), Image.LANCZOS)
for i, im in enumerate(ims):
    im = im.resize((w, h), Image.LANCZOS); ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), 14, outline="#3a404c" if part == "dark" else "#cfd6e2", width=2); S.paste(im, (i % 2 * (w + G), i // 2 * (h + G)), m)
S.save(os.path.join(ROOT, "docs", "languages_%s.png" % part), optimize=True)

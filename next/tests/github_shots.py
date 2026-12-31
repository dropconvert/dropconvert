"""The README's pictures (docs/), at double sharpness: made-up samples, clean settings, the default
blue, light and dark. python github_shots.py light|dark"""
from look import *
def heic():
    """An iPhone kind of photo: what Quick Convert is picked for most (HEIC to PNG)."""
    import pillow_heif; from PIL import Image
    pillow_heif.register_heif_opener(); f = D + "Sunset hills.heic"; Image.open(D + "Sunset hills.jpg").save(f, quality=80); return f
from PIL import Image, ImageDraw
part = sys.argv[1]; DOCS = os.path.join(ROOT, "docs"); W, H = 1500, 940
def frame(png, name, r=20):
    """Round corners and a hairline round it, like the window on screen."""
    im = Image.open(png).convert("RGB"); w, h = im.size; m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), r * 2, fill=255); m = m.resize((w, h), Image.LANCZOS)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), r, outline="#3a404c" if part == "dark" else "#cfd6e2", width=2)
    im = im.quantize(255, method=Image.FASTOCTREE, dither=Image.NONE) if False else im; out = im.convert("RGBA"); out.putalpha(m); out.save(os.path.join(DOCS, "%s_%s.png" % (name, part)), optimize=True)
with Look(name="gh" + part, size=(W + 16, H + 8), settings={"theme": part, "tray": True, "tray_told": True}) as d:
    w, h = d.js("[innerWidth,innerHeight]"); sharp = lambda: (d.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=2, mobile=False), d.mouse("mouseMoved", 120, h - 170), d.js("document.activeElement.blur();preview();return 1"), d.settle(1100))
    plain = lambda: (d.cmd("Emulation.clearDeviceMetricsOverride"), d.settle(200))
    def take(name): sharp(); frame(d.shot("gh_" + name + part), name); plain()
    d.add([D + n for n in ("Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg")]); take("to_pdf")
    d.js("await call('clear');UI.links[1].click();return 1"); d.add([D + "Garden planner.pdf"]); take("to_images")
    d.js("await call('clear');return 1"); d.click(".quickbtn"); d.settle(200); d.drop([heic()]); d.wait("S.quick&&S.quick.file", 5); d.js("await call('quick_pick','PNG');return 1"); d.settle(400); take("quick"); d.js("await call('quick_close',false);await call('clear');UI.links[9].click();return 1")
    d.drop([D + "Garden planner.pdf"]); d.settle(600); take("view"); os.replace(os.path.join(DOCS, "view_%s.png" % part), os.path.join(DOCS, "viewer_%s.png" % part))
    d.js("post({tray:1});return 1"); t = None
    for _ in range(60):
        t = next((x for x in json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % d.port)) if "tray.html" in x["url"]), None)
        if t: break
        time.sleep(.05)
    q = Drive.__new__(Drive); q.ws, q.n, q.errors, q.fails, q.port = WS(t["webSocketDebuggerUrl"]), 0, [], 0, d.port; q.cmd("Runtime.enable"); tw, th = q.js("[innerWidth,innerHeight]"); q.cmd("Emulation.setDeviceMetricsOverride", width=tw, height=th, deviceScaleFactor=2, mobile=False); q.settle(500)
    f = os.path.join(OUT, "gh_tray%s.png" % part); open(f, "wb").write(base64.b64decode(q.cmd("Page.captureScreenshot", format="png")["data"])); frame(f, "tray", 16)
    print(part, "done, fails", d.fails)

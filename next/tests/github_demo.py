"""The README's moving parts, from the real app with made-up samples: docs/demo_dark.gif (the README shows this one; plain "gif" makes a light one) (three
photos become one PDF) and the click-through tour's pictures (docs/tour/*.png). python github_demo.py gif [dark]|tour1|tour2"""
from look import *
from PIL import Image, ImageDraw, ImageFont, ImageFilter
part = sys.argv[1]; MODE = "dark" if "dark" in sys.argv else "light"; TAG = part + "_" + MODE; T = os.path.join(OUT, "demo_" + TAG, "Documents"); shutil.rmtree(os.path.dirname(T), ignore_errors=True); os.makedirs(T); TOUR = os.path.join(ROOT, "docs", "tour"); os.makedirs(TOUR, exist_ok=True)
PH = [shutil.copy(D + n, T) for n in ("Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg")]; PDF = shutil.copy(D + "Garden planner.pdf", T)
W, H = (1440, 940) if part == "tour2" else (1240, 880)  # (wide enough that Find has room for its word)
def corners(im, r):
    w, h = im.size; m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), r * 2, fill=255); return m.resize((w, h), Image.LANCZOS)
POINTER = ('<svg width="42" height="57" viewBox="0 0 30 42" style="filter:drop-shadow(0 2px 3px rgba(0,0,0,.35))"><path d="M2 2v28l6.5-5.7 4.500 10.500 5.500-2.400-4.500-10.200 9-.700z" '
           'fill="#111827" stroke="#fff" stroke-width="2" stroke-linejoin="round"/></svg>')
class Film(Look):
    def big(self):
        self.cmd("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=2, mobile=False); self.settle(500)
    def frame(self): return Image.open(self.shot("demo_" + TAG)).convert("RGB")
    def away(self): self.js("document.querySelector('#toast')?.remove();return 1"); self.mouse("mouseMoved", 120, H - 160); self.settle(150)
    def ring(self, *what, pad=7):
        """A mouse pointer on what to click next (no coloured rings: they fight with the app's look)."""
        if not what: return
        r = self.at(what[-1]); x, y, w, h = r[2:6]; x, y = (x + w * .5 + 30, y + h * .5 + 105) if h > 200 else (x + w * (.72 if w < 130 else .9), y + h * .6)
        self.js("const e=document.createElement('div');e.className='ringed';e.style.cssText=%s;e.innerHTML=%s;document.body.append(e);return 1" % (json.dumps("position:fixed;pointer-events:none;z-index:999;left:%fpx;top:%fpx" % (x, y)), json.dumps(POINTER)))
    def page(self, name, *rings, pad=7):
        self.away(); self.ring(*rings, pad=pad); self.settle(200); im = self.frame(); self.js("document.querySelectorAll('.ringed').forEach(e=>e.remove());return 1"); im = im.resize((1600, 1600 * im.height // im.width), Image.LANCZOS)
        ImageDraw.Draw(im).rounded_rectangle((0, 0, im.width - 1, im.height - 1), 14, outline="#cfd6e2", width=2); out = im.convert("RGBA"); out.putalpha(corners(im, 14)); out.save(os.path.join(TOUR, name + ".png"), optimize=True)
go = lambda d: (d.wait("S.status.kind=='ok'", 20), d.settle(300))
with Film(name="demo" + TAG, size=(W + 16, H + 8), settings={"recent": [], "theme": MODE}) as d:
    d.big()
    if part == "gif":
        S = 1400 / (W * 2); sc = lambda im: im.resize((1400, round(H * 2 * S)), Image.LANCZOS); k = 1400 / W; shots = {}
        shots["empty"] = sc(d.frame()); big = d.at(".drop.big"); d.js("document.querySelector('.drop.big').style.cssText+=';border-color:var(--accent);background:var(--soft);filter:brightness(%s)';return 1" % (1.12 if MODE == "dark" else .97)); shots["over"] = sc(d.frame()); d.js("document.querySelector('.drop.big').removeAttribute('style');return 1")
        d.add(PH); d.away(); d.settle(500); shots["files"] = sc(d.frame()); e = d.at("#run .go"); d.mouse("mouseMoved", *e[:2]); d.settle(200); shots["hot"] = sc(d.frame()); d.js("UI.go.classList.add('busy');return 1")
        for n in (0, 100): d.js("UI.go.style.setProperty('--p','%d%%');return 1" % n); d.settle(120); shots["p%d" % n] = sc(d.frame())
        d.js("UI.go.classList.remove('busy');await call('export');return 1"); go(d); d.away(); shots["saved"] = sc(d.frame()); d.js("openRecent(S.recent[0].path);return 1"); d.wait("pane()&&pane().sheets.size", 6); d.settle(900); d.away(); shots["open"] = sc(d.frame())
        # a pointer, and the three photos it carries
        cur = Image.new("RGBA", (120, 168), (0, 0, 0, 0)); g = ImageDraw.Draw(cur); P = [(8, 8), (8, 118), (34, 94), (52, 136), (74, 126), (56, 86), (92, 84)]; g.polygon(P, fill="#111827"); g.line(P + [P[0], P[1]], fill="#fff", width=8, joint="curve"); cur = cur.resize((30, 42), Image.LANCZOS)
        load = Image.new("RGBA", (190, 150), (0, 0, 0, 0))
        for i, p in enumerate(PH): t = Image.open(p).convert("RGB").resize((120, 80), Image.LANCZOS); b = Image.new("RGBA", (128, 88), "#fff"); b.paste(t, (4, 4)); b.putalpha(corners(b.convert("RGB"), 8)); load.paste(b, (8 + i * 22, 8 + i * 20), b)
        F = []; ease = lambda t: t * t * t * (t * (6 * t - 15) + 10); MS = 30  # (a frame every 30 ms: the browser shows them all)
        def put(im, at=None, carry=1.0, load_=False, ms=MS, press=False):
            im = (shots[im] if isinstance(im, str) else im).copy()
            if load_: L = load if carry >= 1 else load.resize((max(1, int(load.width * carry)), max(1, int(load.height * carry))), Image.LANCZOS); im.paste(L, (int(at[0]) + 6, int(at[1]) + 10), L)
            if at: c = cur.resize((26, 37), Image.LANCZOS) if press else cur; im.paste(c, (round(at[0]), round(at[1])), c)
            F.append((im, ms))
        def glide(a, b, n, bend, look, **k):  # (a hand moves in a slight curve)
            for i in range(1, n + 1): t = ease(i / n); p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - bend * 4 * t * (1 - t)); put(look(p, i / n), p, **k)
        def fade(x, y, n, at=None):
            for i in range(1, n + 1): put(Image.blend(shots[x], shots[y], ease(i / n)), at)
        a, b, c = (1330, 1010), (big[0] * k - 70, big[1] * k - 60), (e[0] * k, e[1] * k); inside = lambda p: big[2] * k < p[0] < (big[2] + big[4]) * k and p[1] < (big[3] + big[5]) * k
        put("empty", ms=600); glide(a, b, 46, 60, lambda p, t: "over" if inside(p) else "empty", load_=True); put("over", b, load_=True, ms=260)
        for i in range(1, 7): put("over", b, carry=1 - i / 7, load_=True)
        fade("over", "files", 8, b); put("files", b, ms=900); glide(b, c, 34, -50, lambda p, t: "hot" if t > .9 else "files"); put("hot", c, ms=280); put("hot", c, ms=110, press=True)
        gx, gy, gw, gh = [v * k for v in e[2:6]]
        for i in range(0, 43): x = int(gx + gw * ease(i / 42)); im = shots["p0"].copy(); im.paste(shots["p100"].crop((int(gx) - 2, int(gy) - 2, x, int(gy + gh) + 3)), (int(gx) - 2, int(gy) - 2)) if x > gx else None; put(im, c)
        fade("p100", "saved", 6, c); put("saved", c, ms=1300); fade("saved", "open", 10); put("open", ms=2400)
        pal = Image.new("RGB", (1400, 5 * 200)); [pal.paste(shots[s].resize((1400, 200)), (0, i * 200)) for i, s in enumerate(("empty", "over", "files", "saved", "open"))]; pal = pal.quantize(255, method=Image.MEDIANCUT)
        fs = [im.quantize(palette=pal, dither=Image.NONE) for im, _ in F]; f = os.path.join(ROOT, "docs", "demo_%s.gif" % MODE); fs[0].save(f, save_all=True, append_images=fs[1:], duration=[m for _, m in F], loop=0, optimize=False, disposal=1); print(len(F), "frames", sum(m for _, m in F) / 1000, "s", os.path.getsize(f) // 1024, "KB")
        sh = Image.new("RGB", (1400, 1490)); [sh.paste(F[i][0].resize((700, round(H * 2 * S / 2))), (j % 2 * 700, j // 2 * 497)) for j, i in enumerate((20, 47, 60, len(F) * 5 // 8, len(F) - 14, len(F) - 1))]; sh.save(os.path.join(OUT, "demo_sheet_%s.png" % MODE))
    if part == "tour1":
        d.page("photos-1", ".drop.big", pad=-6); d.add(PH); d.settle(400); d.page("photos-2", "#run .go"); d.js("await call('export');return 1"); go(d); d.page("photos-3", ".status"); d.js("openRecent(S.recent[0].path);return 1"); d.wait("pane()&&pane().sheets.size", 6); d.settle(900); d.page("photos-4")
        d.js("UI.links[1].click();await call('clear');return 1"); d.add([PDF]); d.settle(500); d.page("pictures-1", ".nav a.on"); d.page("pictures-2", "#run .go"); d.js("await call('export');return 1"); go(d); d.page("pictures-3", ".status")
    if part == "tour2":
        import pymupdf as fitz; from scan_make import make
        pt = lambda i, x, y: d.js("const p=pane(),g=p.geo[%d],b=p.el.getBoundingClientRect();return [b.left+g.x+%f*p.s-p.el.scrollLeft,b.top+g.y+%f*p.s-p.el.scrollTop]" % (i, x, y))
        d.js("UI.links[9].click();return 1"); d.settle(300); d.page("edit-1", ".drop.big", pad=-6); d.drop([PDF]); d.wait("pane()&&pane().sheets.size", 6); d.settle(900); d.page("edit-2", "text=Text")
        d.click("text=Text"); d.click(pt(0, 72, 546)); d.type("Start the seeds this weekend!"); d.key("Escape"); d.settle(200); d.click("text=Highlight"); d.drag(pt(0, 74, 66), pt(0, 300, 74)); d.settle(200); d.click("text=Highlight"); d.key("Escape"); d.settle(300); d.page("edit-3", "text=Save as…")
        SC = shutil.copy(make("tilt3"), os.path.join(T, "Letter scan.pdf")); d.drop([SC]); d.wait("curDoc()&&/Letter/.test(curDoc().name)&&pane().sheets.size", 6); d.settle(900); d.page("scan-1", "text=Read scan"); d.js("window.SAID=[];hear('v_say',m=>SAID.push(m.say));return 1"); d.click("text=Read scan"); d.wait("SAID.some(s=>/words/.test(s))", 30); d.click(".vbar input"); d.type("warehouse"); d.settle(900); d.js("$('#toast')&&$('#toast').remove();return 1"); d.page("scan-2")
    print(part, "done", d.errors[:2])

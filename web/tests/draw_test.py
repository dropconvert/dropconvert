"""Draw in View/Edit PDF (ink.js): lines like a pen's, and shapes made neat by holding still at the end. draw_test.py phone|computer [folder for pictures]"""
import fitz, math
from drive import *
from PIL import Image
KIND = (sys.argv[1:] or ["phone"])[0]; PICS = (sys.argv[2:] or [None])[0]; PH = KIND == "phone"; fails = 0
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + name + ("" if cond else "   " + str(note)[:500]), flush=True)
T = tempfile.mkdtemp(prefix="dc-draw-"); f = os.path.join(T, "Blank.pdf"); d = fitz.open(); d.new_page(); d.save(f); s = serve(); u = "http://127.0.0.1:%d/" % s.server_port; rnd = random.Random(4)
with Phone(u, (390, 844) if PH else (1440, 900), 2.5 if PH else 1, "iphone" if PH else "windows") as p:
    p.js("HTMLInputElement.prototype.click=function(){};goTo('edit');return 1"); p.tap(".drop"); p.files("#pick", [f]); p.wait("document.querySelector('.leaf img')", 30); time.sleep(.4)
    p.js("TOOLS.edit.tool('ink');return 1"); time.sleep(.3); hint = p.js("return document.body.innerText.includes('Hold still at the end')"); ok("says what holding still does", hint)
    r = p.js("const r=document.querySelector('.leaf').getBoundingClientRect();return [r.x,r.y,r.width]"); k = r[2] / 595; at = lambda q: (r[0] + q[0] * k, r[1] + q[1] * k); marks = lambda: p.js("return TOOLS.edit.s.marks"); undo = lambda: p.js("TOOLS.edit.undo();return 1")
    def draw(pts, hold=0, wob=1.2, slow=.012, after=None):
        pts = [at((x + rnd.uniform(-wob, wob), y + rnd.uniform(-wob, wob))) for x, y in pts]
        if PH: g = lambda t, q: p.cmd("Input.dispatchTouchEvent", type=t, touchPoints=[{"x": q[0], "y": q[1]}] if q else [])
        else: g = lambda t, q: p.cmd("Input.dispatchMouseEvent", type={"touchStart": "mousePressed", "touchMove": "mouseMoved", "touchEnd": "mouseReleased"}[t], x=(q or pts[-1])[0], y=(q or pts[-1])[1], button="left", buttons=1, clickCount=1)
        g("touchStart", pts[0]); [(time.sleep(slow), g("touchMove", q)) for q in pts[1:]]; time.sleep(hold)
        for q in after or []: g("touchMove", at(q)); time.sleep(.02)
        g("touchEnd", None); time.sleep(.1)
    lerp = lambda a, b, n=18: [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]; loop = lambda x, y, a, b, n=44: [(x + a * math.cos(i / n * 6.35 - 1.5), y + b * math.sin(i / n * 6.35 - 1.5)) for i in range(n + 1)]
    box_ = lambda x, y, w, h: lerp((x, y), (x + w, y), 12) + lerp((x + w, y), (x + w, y + h), 10)[1:] + lerp((x + w, y + h), (x, y + h), 12)[1:] + lerp((x, y + h), (x, y + 3), 10)[1:]
    arrow = lerp((60, 330), (230, 300)) + lerp((230, 300), (212, 290), 4)[1:] + lerp((212, 290), (230, 300), 4)[1:] + lerp((230, 300), (216, 318), 4)[1:]; word = [(300 + i * 2.4, 330 + 16 * math.sin(i * .55) - i * .1) for i in range(70)]
    size = lambda m: (round(m["w"] - 2 * m["sig"]["line"]), round(m["h"] - 2 * m["sig"]["line"]))
    draw(word); m = marks(); ok("a drawn line is ink, thick and thin", len(m) == 1 and m[0]["sig"].get("fill") and len({q[2] for q in m[0]["sig"]["pts"]}) > 3 and p.js("return document.querySelector('.mk.ink path').getAttribute('fill')") != "none", m[:1]); ok("a small one to keep", len(json.dumps(m[0]["sig"]["paths"])) < 20000, len(json.dumps(m[0]["sig"]["paths"])))
    draw(word[:60] , .7); m = marks(); ok("handwriting stays as written, held or not", len(m) == 2 and m[1]["sig"].get("fill"), m[-1:]); undo()
    for name, pts, want in (("circle", loop(120, 130, 60, 56), lambda m: abs(size(m)[0] - size(m)[1]) < 2 and abs(size(m)[0] - 116) < 8), ("oval", loop(330, 130, 90, 40), lambda m: abs(size(m)[0] - 180) < 8 and abs(size(m)[1] - 80) < 8), ("box", box_(60, 210, 150, 60), lambda m: abs(size(m)[0] - 150) < 8 and len(m["sig"]["paths"][0]) == 6), ("line", lerp((280, 240), (500, 246)), lambda m: size(m)[1] == 0), ("arrow", arrow, lambda m: len(m["sig"]["paths"]) == 2)):
        n = len(marks()); draw(pts); ok(name + ": let go at once, it stays as drawn", marks()[-1]["sig"].get("fill")); undo()
        draw(pts, .7); m = marks(); ok(name + ": held still, it's made neat", len(m) == n + 1 and not m[-1]["sig"].get("fill") and want(m[-1]), (name, m[-1]["sig"]["paths"], size(m[-1]))); undo(); m2 = marks(); ok(name + ": Undo brings back the drawn one", len(m2) == n + 1 and m2[-1]["sig"].get("fill")); p.js("TOOLS.edit.redo();return 1"); ok(name + ": Redo the neat one", not marks()[-1]["sig"].get("fill"))
    heads = [lerp((40, 560), (40 + a * 170, 560 + b * 170), 22) + [(40 + a * 170 - q * (a * .8 - s_ * b * .55), 560 + b * 170 - q * (b * .8 + s_ * a * .55)) for s_, l in ((1, 1), (1, 0), (-1, 1)) for q in ([l * 8, l * 16, l * 25] if l else [16, 8, 0])] for a, b in ((1, 0), (.98, -.2), (.7, .7), (.2, -.98), (.9, .43)) for _ in range(3)]
    got = []; [(draw(h, .6), got.append(len(marks()[-1]["sig"]["paths"]) == 2 and not marks()[-1]["sig"].get("fill")), undo(), undo()) for h in heads]; ok("arrows every way, the head drawn through the tip", sum(got) >= 14, got)
    draw(lerp((60, 400), (200, 400)), .7, after=[(210, 420), (240, 470)]); a = marks()[-1]; ok("a neat line's end still follows", size(a)[0] > 160 and size(a)[1] > 45, size(a)); undo(); undo()
    draw([(520, 60)]); m = marks()[-1]; ok("a tap is a dot", m["sig"].get("fill") and m["w"] < 12, m)
    for w in (1, 8): p.js("TOOLS.edit.s.line=%d;return 1" % w); draw([(60 + i * 3, (420 if w == 1 else 470) + 14 * math.sin(i * .6)) for i in range(110)])
    PICS and p.shot(os.path.join(PICS, "draw_%s.png" % KIND))
    p.js("TOOLS.edit.tool('ink');TOOLS.edit.pick(TOOLS.edit.s.marks[0].id);return 1"); b = marks()[0]; p.js("document.querySelector('[aria-label=Thicker]').click();return 1"); c = marks()[0]; ok("picked, it can still get thicker", c["sig"]["line"] > b["sig"]["line"] and c["sig"]["paths"] != b["sig"]["paths"] and c["w"] == b["w"]); p.js("TOOLS.edit.pick(null);TOOLS.edit.tool('ink');return 1"); time.sleep(.2)
    q = [x for x in marks()]; raw = p.js("const T=TOOLS.edit,r=await work('edit',{id:T.s.doc.id,pages:[[0,0]],fills:[],marks:T.s.marks.map(m=>({...m,p:0}))});let s='';for(let i=0;i<r.length;i+=30000)s+=String.fromCharCode(...r.subarray(i,i+30000));return btoa(s)"); raw = base64.b64decode(raw); o = fitz.open("pdf", raw)[0].get_pixmap(dpi=144); im = Image.frombytes("RGB", (o.width, o.height), o.samples); PICS and im.save(os.path.join(PICS, "draw_pdf_%s.png" % KIND)); bad = []
    for m in q:
        v = im.crop((int(m["x"] * 2), int(m["y"] * 2), int((m["x"] + m["w"]) * 2) + 1, int((m["y"] + m["h"]) * 2) + 1)).convert("L").point(lambda c: 255 if c < 128 else 0).getbbox(); L = m["sig"]["line"] * 2
        if not v or v[0] > L * 1.6 + 2 or v[1] > L * 1.6 + 2: bad.append((m["x"], m["y"], v))
    ok("all of it in the PDF, where it was drawn", not bad, bad); ok("the PDF stays small", len(raw) < 60000, len(raw)); 
    # the signature pad has the same pen; one kept from before still works
    old = {"w": 60, "h": 30, "line": 2, "rgb": [0, 0, 0], "paths": [[["m", 1, 1], ["l", 59, 29]], [["m", 1, 29], ["l", 59, 1]]]}; p.js("TOOLS.edit.tool('');mine=null;keep.set('sig',null);window.GOT=null;signature(s=>GOT=s);return 1"); p.wait("document.querySelector('.pad')"); time.sleep(.4); x, y = p.at(".pad")[2:4]; off = p.js("return document.querySelector('.modal .blue').disabled")
    p.drag([(x + 40 + i * 2.6 + 12 * math.sin(i * .5), y + 110 - 34 * (1 - math.cos(i * .5)) * .8) for i in range(80)]); p.drag([(x + 60, y + 150), (x + 150, y + 140), (x + 250, y + 146)]); p.tap((x + 280, y + 60)); PICS and p.shot(os.path.join(PICS, "sign_%s.png" % KIND)); p.js("[...document.querySelectorAll('.modal .btn')].find(b=>b.innerText=='Use it').click();return 1"); time.sleep(.2); g = p.js("return GOT")
    ok("signing: the same pen, every line and the dot", off and g and g["fill"] and len(g["paths"]) >= 3 and g["w"] > 200, g and (g["w"], g["h"], len(g["paths"]))); ok("signing: small enough to keep", len(json.dumps(g)) < 40000, len(json.dumps(g)))
    p.js("TOOLS.edit.s.marks=[];TOOLS.edit.sign(GOT);return 1"); q = p.js("return TOOLS.edit.s.marks[0]"); ok("signing: lands on the page, filled", q["k"] == "sign" and p.js("return document.querySelector('.mk.sign path').getAttribute('stroke')") is None, q["k"]); p.js("TOOLS.edit.sign(%s);return 1" % json.dumps(old)); ok("one kept from before still shows as it was", p.js("return [...document.querySelectorAll('.mk.sign path')].pop().getAttribute('stroke-width')") == "2")
    raw = base64.b64decode(p.js("const T=TOOLS.edit,r=await work('edit',{id:T.s.doc.id,pages:[[0,0]],fills:[],marks:T.s.marks.map(m=>({...m,p:0}))});let s='';for(let i=0;i<r.length;i+=30000)s+=String.fromCharCode(...r.subarray(i,i+30000));return btoa(s)")); o = fitz.open("pdf", raw)[0].get_drawings(); ok("signing: both in the PDF, one filled and one drawn", {"f", "s"} <= {d["type"] for d in o}, [d["type"] for d in o][:6]); p.js("TOOLS.edit.s.hist=[];return 1"); ok("no errors in the page", not p.errors, p.errors)
print("draw fails", fails)

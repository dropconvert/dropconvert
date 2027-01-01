"""Is every icon drawn one to one on the screen's own pixels? On a browser really running at each display size (a faked one
rounds differently). An icon is sharp when its drawing has exactly as many dots as the place it fills."""
import drive
from drive import *
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); S = lambda *n: [os.path.join(HERE, "samples", x) for x in n]; WORK = os.path.join(WEB, "work"); os.makedirs(WORK, exist_ok=True)
sc = float(sys.argv[1]); phone = "phone" in sys.argv; s = serve(); u = "http://127.0.0.1:%d/" % s.server_port; P = subprocess.Popen; seen, bad, closeups = 0, {}, {}
drive.subprocess.Popen = lambda a, **k: P(a[:1] + ["--force-device-scale-factor=%s" % sc, "--window-size=%s" % ("420,900" if phone else "1440,900")] + a[1:], **k)
LOOK = """const d=devicePixelRatio;return [...document.querySelectorAll('svg:not(.ink)')].map(s=>{const b=s.getBoundingClientRect(),v=(s.getAttribute('viewBox')||'').split(' ')[2];return b.width&&s.k?[s.k,b.width,b.width*d,+v,b.x*d,b.y*d,s.d===d]:null}).filter(Boolean)"""
with Phone("about:blank", (390, 844) if phone else (1440, 860), 0, "android" if phone else "windows") as p:
    def look(name):
        global seen
        time.sleep(.35); f = os.path.join(WORK, "c%s.png" % sc); p.shot(f); im = Image.open(f).convert("RGB")
        for k, css, w, v, x, y, drawn in p.js(LOOK):
            seen += 1; R = lambda q: int(q + .5 + 1e-4); dots = R(x + w) - R(x), R(y + w) - R(y)
            if not drawn or set(dots) != {v}: bad.setdefault((k, round(css, 1)), set()).add((name, v) + dots)
            if (k, round(css)) not in closeups and 0 <= x < im.width - w and 0 <= y < im.height - w: closeups[k, round(css)] = im.crop((round(x) - 1, round(y) - 1, round(x + w) + 1, round(y + w) + 1))
    def tool(k, files, cond): p.go(u); p.js("HTMLInputElement.prototype.click=function(){};history.pushState({at:'%s'},'');show();return 1" % k); look(k + " empty"); p.tap(".drop"); p.files("#pick", S(*files)); p.wait(cond); look(k)
    p.go(u); assert abs(p.js("return devicePixelRatio") - sc) < .01; look("start"); p.js("settings();return 1"); look("settings")
    tool("photos", ["Sunset hills.jpg", "Lake morning.jpg"], "document.querySelectorAll('.file img').length==2"); p.tap(".go"); p.wait("document.querySelector('.done h2')"); look("done")
    tool("merge", ["Garden report.pdf"], "document.querySelectorAll('.file img').length==1"); tool("split", ["Garden report.pdf"], "document.querySelectorAll('.page img').length>=3"); p.tap(".page:nth-child(2)"); look("split ticked"); tool("images", ["Garden report.pdf"], "document.querySelectorAll('.page img').length>=3")
    tool("edit", ["Garden report.pdf"], "TOOLS.edit.s.doc&&document.querySelector('.leaf img')"); p.js("const T=TOOLS.edit;T.tool('text');T.add({i:0,t:0,k:'note',x:60,y:60,w:20,h:20,text:'x'});T.add({i:0,t:0,k:'sign',sig:signSig([[[0,0,1],[40,20,1],[80,0,1]]],[0,0,0]),rgb:[0,0,0],x:60,y:90,w:90,h:30});return 1"); look("signed"); p.js("const T=TOOLS.edit;T.s.on=null;T.s.tool='';T.s.pages=!wide;T.tools();return 1"); look("edit pages"); tool("video", ["Bouncing ball.gif"], "document.querySelector('.clip img')")
    p.go(u); p.js("tell('A','b');return 1"); look("message"); p.go(u); p.js("askPassword('x.pdf',()=>{});return 1"); look("password"); p.go(u); p.js("addHome=null;addIt();return 1"); look("steps")
print("%s%s: %d icons looked at, %d kinds not one to one" % (sc, " phone" if phone else "", seen, len(bad)))
for k, v in sorted(bad.items()): print("   ", k, sorted(v)[:2])
c = [x for _, x in sorted(closeups.items())]; Z = 150; im = Image.new("RGB", (12 * Z, -(-len(c) // 12) * Z), "#889")
for i, x in enumerate(c): z = max(1, (Z - 8) // max(x.size)); x = x.resize((x.width * z, x.height * z), Image.NEAREST); im.paste(x, (i % 12 * Z + 4, i // 12 * Z + 4))
im.save(os.path.join(WORK, "crisp_%s%s.png" % (sc, "_phone" if phone else ""))); sys.exit(len(bad) > 0)

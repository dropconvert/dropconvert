"""Is the viewer quick, also with a big PDF? view_speed.py phone|computer [pages]. The phone is a computer slowed down 4 times, about a
middling phone. Prints how long each thing holds up the page (more than 50 ms can be felt), and how many page pictures it keeps."""
import fitz, io
from drive import *
from PIL import Image
KIND = sys.argv[1]; N = int((sys.argv[2:] or [400])[0]); PH = KIND == "phone"; T = tempfile.mkdtemp(prefix="dc-speed-"); f = os.path.join(T, "Big.pdf"); fails = 0
D = fitz.open(); b = io.BytesIO(); Image.effect_noise((1200, 800), 50).convert("RGB").save(b, "JPEG", quality=85)
for i in range(N):
    q = D.new_page(); q.insert_text((60, 60), "Page %d of a big one" % (i + 1), fontsize=20)
    for k in range(38): q.insert_text((60, 100 + k * 16), "The garden needs water twice a week, and the beds near the wall a little more, line %d." % k, fontsize=11)
    if i % 5 == 0: q.insert_image((60, 420, 500, 700), stream=b.getvalue())
D.save(f, deflate=True); s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
def ok(name, ms, most): global fails; bad = ms > most; fails += bad; print("%s %-52s %6.0f  (at most %d)" % ("FAIL " if bad else "ok   ", KIND + ": " + name, ms, most), flush=True)
with Phone(u, (390, 844) if PH else (1440, 860), 2.5 if PH else 1.5, "android" if PH else "windows") as p:
    p.js("HTMLInputElement.prototype.click=function(){};history.pushState({at:'edit'},'');show();window.LONG=[];new PerformanceObserver(l=>LONG.push(...l.getEntries().map(e=>e.duration))).observe({entryTypes:['longtask']});return 1"); p.wait("window.W&&!early||typeof W!='undefined'&&W&&!early"); PH and p.cmd("Emulation.setCPUThrottlingRate", rate=4); k = 2.5 if PH else 1
    p.tap(".drop"); t = time.time(); p.files("#pick", [f]); p.wait("TOOLS.edit.s.doc&&document.querySelector('.leaf img')", 60); ok("open %d pages, first one seen (ms)" % N, (time.time() - t) * 1000, 2500 * k); time.sleep(1)
    took = lambda c: p.js("const T=TOOLS.edit,s=T.s;await new Promise(r=>setTimeout(r,60));const t0=performance.now();{%s};document.body.offsetHeight;return performance.now()-t0" % c); med = lambda c, n=5: sorted(took(c) for _ in range(n))[n // 2]
    ok("a tool pressed (ms)", med("T.tool('text')"), 34 * k); ok("something added (ms)", med("T.add({i:0,t:0,k:'text',text:'29 December',size:13,rgb:[0,0,0],x:80,y:60,w:70,h:16})"), 34 * k); ok("a letter typed (ms)", med("const a=document.querySelector('.mk textarea');a.value+='x';a.dispatchEvent(new Event('input'))"), 16 * k); ok("undo (ms)", med("T.undo()", 3), 40 * k); ok("a colour picked (ms)", med("s.tool==='ink'||T.tool('ink');document.querySelectorAll('.dotc')[1].click()", 3), 45 * k)
    p.js("TOOLS.edit.s.tool='';TOOLS.edit.tools();return 1"); r = p.js("""const b=document.querySelector('.vw'),f=[];let y=b.scrollTop,last=performance.now();LONG.length=0;for(let i=0;i<150;i++){b.scrollTop=y+=90;await new Promise(requestAnimationFrame);const n=performance.now();f.push(n-last);last=n}f.sort((a,b)=>a-b);return [f[75],f[142],Math.max(0,...LONG)]"""); ok("scrolling: a usual frame (ms)", r[0], 20 * k); ok("scrolling: a slow frame, 1 in 20 (ms)", r[1], 34 * k)
    t = time.time(); p.js("TOOLS.edit.goTo(%d);return 1" % (N - 20)); p.wait("(l=>l.url&&l.pic.isConnected)(document.querySelectorAll('.leaf')[%d])" % (N - 20), 20); ok("jump to page %d, drawn (ms)" % (N - 19), (time.time() - t) * 1000, 700 * k)
    r = p.js("""const T=TOOLS.edit,f=[];let last=performance.now();for(let i=0;i<40;i++){T.zoomTo(T.z*(i<20?1.04:1/1.04));await new Promise(requestAnimationFrame);const n=performance.now();f.push(n-last);last=n}T.s.zoom=0;T.fit();f.sort((a,b)=>a-b);return f[37]"""); ok("zooming: a slow frame (ms)", r, 50 * k)
    p.js("TOOLS.edit.s.find={q:'',hits:[],at:0};TOOLS.edit.tools();TOOLS.edit.search('garden');LONG.length=0;return 1"); t = time.time(); p.wait("TOOLS.edit.s.find.hits.length", 40); ok("find a word that's everywhere (ms)", (time.time() - t) * 1000, 2500 * k); ok("and what it holds up (ms)", p.js("return Math.max(0,...LONG)"), 120 * k); ok("the next one (ms)", med("T.toHit(1)", 3), 34 * k); p.js("TOOLS.edit.s.find=null;TOOLS.edit.all();TOOLS.edit.tools();return 1")
    if PH: ok("the pages view opened (ms)", med("s.pages=!s.pages;T.tools()", 3), 150 * k); p.js("TOOLS.edit.s.pages=false;TOOLS.edit.tools();return 1")
    ok("a page turned (ms)", med("T.turnThem()", 3), 90 * k); time.sleep(1.5); ok("page pictures kept (how many)", p.js("return [...TOOLS.edit.leaves.values()].filter(l=>l.url).length"), 26); PH and p.cmd("Emulation.setCPUThrottlingRate", rate=1)
    t = time.time(); p.js("document.querySelector('.go').click();return 1"); p.wait("document.querySelector('.done h2')", 60); ok("export (ms)", (time.time() - t) * 1000, 9000); print("   errors:", p.errors); fails += bool(p.errors)
shutil.rmtree(T, True); print("speed %s: %d failed" % (KIND, fails)); sys.exit(bool(fails))

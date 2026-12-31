"""Random use of the viewer while the window keeps changing size, over and over: nothing may break, nothing that was added may get lost
or move, and what comes out has to match. view_mess.py [seed] [steps]"""
import fitz
from drive import *
HERE = os.path.dirname(os.path.abspath(__file__)); seed = int((sys.argv[1:] or [1])[0]); steps = int((sys.argv[2:] or [110])[0]); R = random.Random(seed); fails = 0; s = serve(); u = "http://127.0.0.1:%d/" % s.server_port; touch = seed % 2 == 0
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + "%d: " % seed + name + ("" if cond else "   " + str(note)[:500]), flush=True)
SIZES = [(280, 653), (320, 568), (390, 844), (430, 932), (568, 320), (600, 960), (844, 390), (820, 1180), (979, 800), (980, 540), (1024, 600), (1180, 820), (1280, 720), (1440, 900), (1920, 1080), (2560, 1440)]
with Phone(u, (1300, 800) if not touch else (390, 844), 1, "android" if touch else "windows") as p:
    p.js("HTMLInputElement.prototype.click=function(){};history.pushState({at:'edit'},'');show();return 1"); p.tap(".drop"); p.files("#pick", [os.path.join(HERE, "samples", "Garden report.pdf")]); p.wait("TOOLS.edit.s.doc&&document.querySelector('.leaf img')"); log = []; bad = []; p.js("const b=history.back.bind(history);window.BACK=[];history.back=()=>{BACK.push(new Error().stack.split('\\n').slice(2,4).join(' ')+' '+performance.now());b()};return 1")
    js = lambda c: p.js("const T=TOOLS.edit,s=T.s;" + c + ";return 1")
    def spot():
        return p.js("const v=document.querySelector('.vw:not([hidden])');if(!v)return null;const b=v.getBoundingClientRect(),o=[];for(const l of document.querySelectorAll('.leaf')){const r=l.getBoundingClientRect(),x0=Math.max(r.left,b.left)+8,x1=Math.min(r.right,b.right-14)-8,y0=Math.max(r.top,b.top)+8,y1=Math.min(r.bottom,b.bottom)-8;if(x1>x0&&y1>y0)o.push([x0,y0,x1,y1])}return o[0]")
    def tapin(): r = spot(); r and p.tap((R.uniform(r[0], r[2]), R.uniform(r[1], r[3])))
    def dragin(): r = spot(); r and p.drag([(R.uniform(r[0], r[2]), R.uniform(r[1], r[3])) for _ in range(5)])
    def press(q): n = p.js("return [...document.querySelectorAll(%s)].filter(b=>!b.disabled&&b.getBoundingClientRect().width).length" % json.dumps(q)); n and p.tap(p.js("const b=[...document.querySelectorAll(%s)].filter(b=>!b.disabled&&b.getBoundingClientRect().width)[%d];b.scrollIntoView({block:'nearest'});const r=b.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]" % (json.dumps(q), R.randrange(n))))
    def size(): w, h = R.choice(SIZES); p.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=touch); time.sleep(R.choice((0, .05, .3))); log.append("%dx%d" % (w, h))
    def shut(): # whatever box is open
        if p.js("return !!document.querySelector('.shade .pad')"): x, y, w, h = p.at(".pad")[2:]; p.drag([(x + w * k, y + h * q) for k, q in ((.2, .6), (.4, .3), (.6, .7), (.8, .4))]); p.js("const b=[...document.querySelectorAll('.shade .btn.blue')].at(-1);b&&b.click();return 1")
        elif p.js("return !!document.querySelector('.shade textarea')"): p.js("document.querySelector('.shade textarea').focus();return 1"); p.cmd("Input.insertText", text="note %d" % R.randrange(99)); p.js("const b=[...document.querySelectorAll('.shade .btn')][%d];b&&b.click();return 1" % R.randrange(2))
        elif p.js("return !!document.querySelector('.shade')"): p.js("const b=[...document.querySelectorAll('.shade .btn')].at(-1);b&&b.click();return 1")
    acts = [("size", size, 5), ("tool", lambda: press(".vtabs button,.g2 .btn"), 5), ("tap", tapin, 6), ("drag", dragin, 5), ("type", lambda: p.js("return /TEXTAREA|INPUT/.test(document.activeElement.tagName)") and p.cmd("Input.insertText", text=R.choice(["abc", "é ñ", "zwölf 12", "two\nlines"])), 5), ("row", lambda: press(".vrow button"), 3), ("undo", lambda: js("T.%s()" % R.choice(("undo", "undo", "redo"))), 3), ("page", lambda: press(".pill .rb,.board .page"), 2), ("acts", lambda: press(".vacts button"), 2), ("zoom", lambda: js("T.zoomTo(T.z*%f)" % R.choice((.7, 1.4, 1.9))), 2), ("fit", lambda: js("s.zoom=0;T.fit()"), 1), ("away", lambda: (p.js("history.pushState({at:'merge'},'');show();return 1"), time.sleep(.05), p.js("history.back();return 1"), time.sleep(.15)), 1), ("dark", lambda: p.js("document.documentElement.classList.toggle('dark');return 1"), 1)]
    CHECK = """const T=TOOLS.edit,s=T.s,out=[];if(document.querySelector('.shade'))return out;const v=document.querySelector('.vw');if(!v)return ['the pages are gone: '+at+' '+JSON.stringify([history.state,window.BACK,innerWidth])];if(document.scrollingElement.scrollWidth>innerWidth||scrollX||scrollY)out.push('page slid '+[document.scrollingElement.scrollWidth,innerWidth,scrollX,scrollY]);
      const ls=[...v.querySelectorAll('.leaf')];if(ls.map(l=>l.i).join()!==s.order.map(p=>p.i).join())out.push('pages out of order');if(new Set(s.order.map(p=>p.i)).size!==s.order.length)out.push('a page twice');const on=s.order.map(p=>p.i),m=s.marks.filter(m=>on.includes(m.i));
      const near=ls.filter(l=>!l.dirty),want=m.filter(m=>m.k!=='hl'&&near.some(l=>l.i===m.i)).length,got=near.reduce((n,l)=>n+l.querySelectorAll('.mk').length,0);if(want!==got)out.push('marks shown '+got+' of '+want);for(const x of m){const o=T.turned(x.i),[W,H]=T.frame(x.i,x.t);if(x.k!=='hl'&&(!(x.x>=-1)||!(x.y>=-1)||x.k!=='text'&&(x.x+x.w>W+2||x.y+x.h>H+2)||!isFinite(x.w)))out.push('off its page: '+JSON.stringify([x.k,x.x,x.y,x.w,x.h,W,H]))}
      const g=document.querySelector('.go').getBoundingClientRect();if(g.width<30||g.right>innerWidth+1||g.bottom>innerHeight+1)out.push('Export out of sight '+[g.right,g.bottom,innerWidth,innerHeight]);if(!v.hidden&&v.clientHeight<90)out.push('no room for the page '+v.clientHeight+' at '+innerWidth+'x'+innerHeight);if(wide!==document.body.classList.contains('desk'))out.push('layout mixed up');if(!v.hidden&&!s.zoom&&Math.abs(v.clientWidth-24-T.widest()*T.z)>2&&T.z<(wide?4:2))out.push('not fitted '+[v.clientWidth,T.widest()*T.z]);return out"""
    for n in range(steps):
        name, f, _ = R.choices(acts, [a[2] for a in acts])[0]; log.append(name)
        try: f(); p.js("return !!document.querySelector('.shade')") and R.random() < .7 and shut()
        except RuntimeError as e: bad.append((n, name, str(e)[:200]))
        if name in ("size", "undo", "acts", "away") or n % 6 == 0:
            time.sleep(.2); b = p.js(CHECK)
            if b: bad.append((n, name, b, log[-22:]))
        if p.errors or len(bad) > 3: break
    ok("%d random steps, %d sizes: nothing broke" % (n + 1, sum("x" in x for x in log)), not bad and not p.errors, (bad, p.errors[:2]))
    for _ in range(4): shut(); time.sleep(.25)
    p.js("document.activeElement&&document.activeElement.blur();TOOLS.edit.pick(null);return 1"); time.sleep(.3); b = p.js(CHECK); ok("and all is well after", not b, b); st = p.js("const s=TOOLS.edit.s,on=s.order.map(p=>p.i);return [s.order.map(p=>[p.i,p.t]),s.marks.filter(m=>on.includes(m.i)).map(m=>[m.k,m.text||'',on.indexOf(m.i)])]")
    if p.js("return TOOLS.edit.changed()"):
        p.js("document.querySelector('.go').click();return 1"); p.wait("document.querySelector('.done h2')||document.querySelector('.modal')", 40); d = fitz.open("pdf", base64.b64decode(p.js("const f=TOOLS.edit.result.files[0],b=new Uint8Array(await f.blob.arrayBuffer());let s='';for(let i=0;i<b.length;i+=30000)s+=String.fromCharCode(...b.subarray(i,i+30000));return btoa(s)"))); lost = []; notes = 0
        for k, t, i in st[1]:
            pg = d[i]
            if k == "text": lost += [x for x in t.split("\n") if x.strip() and x.strip() not in pg.get_text().replace("\xa0", " ")]
        n_ = sum(1 for q in d for a in q.annots() if a.type[1] in ("Text", "Highlight")); ok("what comes out matches: %d pages, %d marks" % (len(d), len(st[1])), len(d) == len(st[0]) and [q.rotation for q in d] == [90 * t for _, t in st[0]] and not lost and n_ == sum(k in ("note", "hl") for k, _, _ in st[1]), (len(d), st, lost, n_))
    ok("no errors in the page", not p.errors, p.errors[:3])
print("mess %d: %d failed" % (seed, fails)); sys.exit(bool(fails))

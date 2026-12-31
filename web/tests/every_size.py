"""Every screen at every size, in one language: every_size.py de [phone|computer] [quick | zip | pages: only those screens]. Nothing sticks out, is cut off, sits on
top of something else, or breaks a word in two. Pictures of what fails go to work/."""
from drive import *
HERE = os.path.dirname(os.path.abspath(__file__)); S = lambda *n: [os.path.join(HERE, "samples", x) for x in n]; WORK = os.path.join(WEB, "work"); os.makedirs(WORK, exist_ok=True)
L, KIND = sys.argv[1], (sys.argv[2:] or ["phone"])[0]; checked = 0; bad = {}
PHONES = [(280, 653), (320, 568), (344, 882), (360, 640), (375, 667), (390, 844), (412, 915), (430, 932), (480, 854), (540, 720), (568, 320), (600, 960), (667, 375), (740, 360), (768, 1024), (820, 1180), (844, 390), (932, 430), (979, 800), (1024, 1366), (1180, 820)]
COMPUTERS = [(980, 679), (980, 681), (400, 500), (500, 700), (700, 500), (900, 900), (979, 600), (980, 540), (980, 700), (1000, 620), (1024, 600), (1100, 620), (1200, 700), (1280, 720), (1366, 768), (1389, 700), (1391, 700), (1440, 900), (1536, 730), (1600, 900), (1920, 1080), (2560, 1440), (3440, 1440)]
CHECK = """const out=[],vis=e=>{const b=e.getBoundingClientRect();return b.width>0&&b.height>0&&getComputedStyle(e).visibility!='hidden'},top=document.querySelector('.modal')||document.body,name=e=>(e.className&&e.className.baseVal==null?'.'+e.className:e.tagName)+' "'+(e.textContent||e.value||'').trim().slice(0,34)+'"';
 if(document.scrollingElement.scrollWidth>innerWidth)out.push('page scrolls sideways: '+document.scrollingElement.scrollWidth);
 const all=[...top.querySelectorAll('*')].filter(e=>!e.closest('svg')&&!e.matches('script,noscript,option,br')&&vis(e));
 for(const e of all){const b=e.getBoundingClientRect(),c=getComputedStyle(e);if(e.closest('.sig,.vw'))continue;
  if(b.right>innerWidth+1||b.left<-1)out.push('off the side: '+name(e));
  if(!e.closest('.cut')&&e.scrollWidth>e.clientWidth+1&&c.display!='inline'&&!e.matches('input,select,.paper,.sheet,.pad'))out.push('too wide inside: '+name(e));
  if(e.matches('input:not([type=range],[type=file])')&&e.scrollWidth>e.clientWidth+1&&c.textOverflow!='ellipsis')out.push('name cut mid-letter: '+name(e));if(e.matches('input:not([type=range],[type=file])')&&e.clientWidth<70)out.push('no room to type: '+name(e));
  if(e.matches('button,.btn,.go,.box,.seg,.pill')&&e.scrollHeight>e.clientHeight+2)out.push('too tall inside: '+name(e));
  if(e.matches('.btn,.seg button,h1,h2,.go span')&&!e.matches('h1.lead,.modal h2,.done h2')){const r=document.createRange();r.selectNodeContents(e);const l=parseFloat(c.lineHeight)||22;const tops=new Set([...r.getClientRects()].filter(q=>q.width>1).map(q=>Math.round(q.top/6)));if(b.height>0&&e.textContent.trim()&&r.getBoundingClientRect().height>l*1.8&&tops.size>1)out.push('broken over two lines: '+name(e))}
  if(e.matches('.cut')&&e.clientWidth<48&&e.scrollWidth>e.clientWidth+1)out.push('hardly anything left of: '+name(e));}
 const walk=document.createTreeWalker(top,NodeFilter.SHOW_TEXT);for(let n;n=walk.nextNode();){const p=n.parentElement;if(!p||p.closest('svg,script,noscript,option,.cut,.n,.vw')||!vis(p))continue;for(const m of n.data.matchAll(/[^\\s\\u00a0-]+/g)){const r=document.createRange();r.setStart(n,m.index);r.setEnd(n,m.index+m[0].length);const q=[...r.getClientRects()].filter(x=>x.width>.5);if(q.length>1&&Math.abs(q[0].top-q[q.length-1].top)>4&&!/[.\\/]/.test(m[0]))out.push('word broken: '+m[0])}}
 const kids='.vbar,.vrow,.vtabs,.vacts,.vd,.vmain,.g2,.row,.head,.hd,.top,.win,.dock,.btns,.files,.main,.cols,.mid,.rt,.nav,.low,main,.modal,.tools,.pages,.cols>*,.end,.brand,.file,body';for(const p of [top,...top.querySelectorAll(kids)]){if(!p.matches(kids+',.modal')||p.closest('.sheet,.vw'))continue;const k=[...p.children].filter(e=>vis(e)&&!e.matches('script,.shade,.dock,.win>.rb,svg,.tick')&&getComputedStyle(e).position!='absolute').map(e=>[e,e.getBoundingClientRect()]);for(let i=0;i<k.length;i++)for(let j=i+1;j<k.length;j++){const a=k[i][1],b=k[j][1],x=Math.min(a.right,b.right)-Math.max(a.left,b.left),y=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top);if(x>2&&y>2&&!(k[i][0].matches('.rb')||k[j][0].matches('.rb'))||x>10&&y>10)out.push('on top of each other: '+name(k[i][0])+' / '+name(k[j][0]))}}
 const dock=document.querySelector('.dock'),sh=document.querySelector('.sheet');if(!document.querySelector('.shade')&&dock&&dock.getBoundingClientRect().bottom>innerHeight+1)out.push('Export is below the window');for(const h of document.querySelectorAll('.head')){const n=h.querySelector('h2'),c=h.querySelector('.muted');if(!c||!vis(c)||c.getBoundingClientRect().top<n.getBoundingClientRect().bottom-4)continue;const r=document.createRange();r.selectNodeContents(c);const rest=[...h.querySelectorAll('.btn')].reduce((t,b)=>t+b.offsetWidth+8,0);if(n.scrollWidth+8+r.getBoundingClientRect().width+rest+4<h.clientWidth)out.push('count dropped a line for nothing: '+name(n))}
 if(!document.body.classList.contains('desk')&&dock&&dock.offsetHeight>innerHeight*(innerHeight<=480&&innerWidth>=480?.22:.5))out.push('Export takes too much of the screen');
 const md=document.querySelector('.modal');if(md){const b=md.getBoundingClientRect();if(b.top<-1||b.bottom>innerHeight+1)out.push('box taller than the window')}
 const vw=document.querySelector('.vw:not([hidden])');if(vw&&vw.clientHeight<(innerHeight<=480?120:200))out.push('hardly room for the page: '+vw.clientHeight);const pp=document.querySelector('.desk .paper');if(pp&&pp.getBoundingClientRect().height<120)out.push('page tiny');const dr=document.querySelector('.drop');if(dr){if(dr.scrollHeight>dr.clientHeight+1)out.push('drop area too low for its words');const b=dr.getBoundingClientRect();if(b.height<90)out.push('drop area tiny '+b.height)}
 return [...new Set(out)].slice(0,5)"""
def go(half):
    global checked
    sizes = PHONES if KIND == "phone" else COMPUTERS
    with Phone("about:blank", (390, 844) if KIND == "phone" else (1300, 800), 1, "android" if KIND == "phone" else "windows") as p:
        def look(name):
            global checked
            for w, h in sizes:
                p.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=p.touch); p.js("await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>setTimeout(r,25))));scrollTo(0,0);return 1"); checked += 1; b = p.js(CHECK)
                for x in b: bad.setdefault((name, x), []).append((w, h))
                if b and len(bad) < 25: p.shot(os.path.join(WORK, "z_%s_%s_%s_%dx%d.png" % (L, KIND, name.replace(" ", "-"), w, h)))
        def fit(): p.size(*((390, 844) if KIND == "phone" else (1300, 800)))
        def tool(k, files=None, cond=None): fit(); p.go(u); p.js("HTMLInputElement.prototype.click=function(){};history.pushState({at:'%s'},'');show();return 1" % k); files and (p.tap(".drop"), p.files("#pick", S(*files)), p.wait(cond))
        def edit():
            tool("edit", ["Garden report.pdf"], "TOOLS.edit.s.doc&&document.querySelector('.leaf img')"); p.js("TOOLS.edit.s.doc.name='A yearly garden report with a very long name indeed 2026.pdf';show();return 1"); look("edit"); T = lambda c, n: (p.js("const T=TOOLS.edit,s=T.s;" + c + ";return 1"), time.sleep(.1), look("edit, " + n))
            T("T.tool('text')", "text"); T("T.add({i:0,t:0,k:'text',text:'29 December',size:13,rgb:[0,0,0],x:80,y:60,w:70,h:16})", "text picked"); T("T.pick(null);T.tool('hl')", "highlight"); T("T.tool('ink')", "draw"); T("T.tool('note')", "note"); T("T.tool('note');s.find={q:'garden',hits:[{i:0,boxes:[[70,60,60,14]]},{i:1,boxes:[[70,60,60,14]]}],at:0};T.all();T.tools();T.finder.dispatchEvent(new Event('x'))", "find"); T("s.find=null;T.undo();T.all();s.pages=true;T.tools()", "pages"); T("s.on=null;s.tool='';s.sel=new Set([0]);T.turnThem();T.turnAll()", "all pages turned"); T("T.undo();T.undo()", "turned back"); T("s.pages=false;T.tools();T.noteBox({i:0,t:0,k:'note',x:9,y:9,w:20,h:20,text:''},true)", "note box")
        p.go(u); p.js("keep.set('lang','%s');return 1" % L); p.go(u)
        if half == 2 and 'pages' in sys.argv:
            for n in ('heic-to-jpg', 'heic-to-pdf', 'webp-to-png', 'compress-pdf', 'sign-pdf', 'open-rar', 'video-to-gif'): fit(); p.go('about:blank'); p.go(u + n + '.html'); look(n); p.js("const d=document.querySelector('details');if(d)d.open=true;return 1"); look(n + ', open')
            tool('compress', ['Garden report.pdf'], "TOOLS.compress.s.doc&&document.querySelector('.go')"); p.js("TOOLS.compress.s.how='fit';TOOLS.compress.s.doc.size=9e7;show();return 1"); look('compress under a size')
        elif half == 2 and 'zip' in sys.argv:
            look('start'); tool('zip'); look('zip empty'); tool('zip', ['zips/a.7z'], "document.querySelector('.zr')"); p.js("const d=TOOLS.zip.s.doc;d.name='A yearly garden report with a very long name indeed 2026.7z';d.files[1].name='A holiday photo with a really very long name that never seems to end 2026.jpg';show();return 1"); look('zip open'); fit(); p.js("document.querySelector('.go').click();return 1"); p.wait("document.querySelector('.done h2')", 60); look('zip done')
            tool('zip', ['Garden report.pdf', 'Sunset hills.jpg'], "document.querySelectorAll('.file').length==2"); p.js("TOOLS.zip.s.list[0].name='A holiday photo with a really very long name that never seems to end 2026.pdf';TOOLS.zip.s.list[0].dir='Holiday/Photos/';show();return 1"); look('zip make')
        elif half == 2:
            RD = "document.querySelector('.qto')&&!QUICK.busy&&!document.querySelector('.spin')"; look("start"); tool("quick"); look("quick empty")
            for n, f in (("photo", ["Sunset hills.jpg"]), ("photos", ["Sunset hills.jpg", "Lake morning.jpg"]), ("pdf", ["Garden report.pdf"]), ("pdfs", ["Garden report.pdf", "Travel notes.pdf"]), ("video", ["A day outside.mp4"]), ("gif", ["Bouncing ball.gif"])):
                tool("quick", f, RD); p.js("const s=QUICK.s;(s.doc||s.list[0]).name='A holiday photo with a really very long name that never seems to end 2026.jpg';show();return 1"); look("quick " + n)
                for i in range(1, p.js("return document.querySelectorAll('.qto button').length") if n in ("photo", "pdf", "video") else 1): p.js("document.querySelectorAll('.qto button')[%d].click();return 1" % i); look("quick %s, choice %d" % (n, i + 1))
        elif half == 0:
            look("start"); fit(); p.js("settings();return 1"); time.sleep(.3); look("settings"); fit(); p.go(u); p.js("addHome=null;addIt();return 1"); time.sleep(.3); look("home screen steps")
            for k in ("photos", "images", "merge", "split", "compress", "text", "lock", "zip", "video", "edit"): tool(k); look(k + " empty")
            fit(); p.go(u); p.js("askPassword('A rather long name for a file with a password.pdf',()=>{});return 1"); time.sleep(.3); look("password"); fit(); p.go(u); p.js("oops(new Error('engine'),'A rather long name for a broken file that goes on.pdf');return 1"); time.sleep(.3); look("message")
        else:
            tool("photos", ["Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg"], "document.querySelectorAll('.file img').length==3"); p.js("TOOLS.photos.s.list[0].name='A holiday photo with a really very long name that never seems to end 2026.jpg';show();return 1"); look("photos"); fit(); p.tap(".go"); p.wait("document.querySelector('.done h2')", 60); look("done")
            fit(); p.js("TOOLS.photos.view={page:0};[...document.querySelectorAll('.done .btn')].at(-2).click();return 1"); p.wait("document.querySelector('.paper img')"); look("open")
            tool("merge", ["Garden report.pdf", "Travel notes.pdf"], "document.querySelectorAll('.file img').length==2"); look("merge")
            tool("images", ["Clear logo.png", "Sunset hills.jpg"], "document.querySelectorAll('.file img').length==2"); p.js("TOOLS.images.s.list[0].name='A holiday photo with a really very long name that never seems to end 2026.png';show();return 1"); look("pictures"); p.js("document.querySelector('.seg').children[0].click();TOOLS.images.s.list.splice(1);show();return 1"); look("pictures, one already PNG")
            for k in ("split", "images"): tool(k, ["Garden report.pdf"], "document.querySelectorAll('.page img').length>=3"); p.js("TOOLS['%s'].s.doc.name='A yearly garden report with a very long name indeed 2026.pdf';show();return 1" % k); look(k)
            for k in ("compress", "text", "lock"):
                tool(k, ["Garden report.pdf"], "TOOLS['%s'].s.doc&&document.querySelector('.go')" % k); p.js("TOOLS['%s'].s.doc.name='A yearly garden report with a very long name indeed 2026.pdf';show();return 1" % k); look(k)
            tool("text", ["Garden report.pdf"], "TOOLS.text.s.doc&&document.querySelector('.go')"); fit(); p.tap(".go"); p.wait("document.querySelector('.done h2')", 60); look("text done")
            edit(); fit(); p.js("signature(()=>{});return 1"); time.sleep(.3); look("signature pad"); p.js("document.querySelectorAll('.modal .seg button')[1].click();return 1"); look("signature picture"); tool("video", ["Beach clip.mp4"], "document.querySelector('.clip video')"); look("video"); tool("video", ["A day outside.mp4"], "document.querySelector('.strip')"); look("video, a part"); tool("video", ["Bouncing ball.gif"], "document.querySelector('.clip img')"); look("gif")
        if p.errors: bad[("errors", str(p.errors)[:200])] = [(0, 0)]
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port; e = []
def safe(h):
    try: go(h)
    except Exception as x: e.append(repr(x)[:500])
ts = [threading.Thread(target=safe, args=(h,)) for h in ((2,) if {"quick", "zip", "pages"} & set(sys.argv) else (0, 1))]; [t.start() for t in ts]; [t.join() for t in ts]
print("%s %s: %d screens and sizes looked at, %d kinds of trouble%s" % (L, KIND, checked, len(bad), "  STOPPED EARLY " + str(e) if e else ""))
for (n, x), z in sorted(bad.items()): print("   %s | %s | %s" % (n, x, " ".join("%dx%d" % q for q in z[:9]) + (" +%d" % (len(z) - 9) if len(z) > 9 else "")))
sys.exit(bool(bad or e))

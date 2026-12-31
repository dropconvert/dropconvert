"""Tries to break it: fast clicks, odd names, broken and locked files, doing two things at once."""
from look import *
import pymupdf as fitz
part = sys.argv[1]; T = os.path.join(OUT, "break_" + part); shutil.rmtree(T, ignore_errors=True); os.makedirs(T)
G = D + "Garden planner.pdf"
def named(n): return shutil.copy(G, os.path.join(T, n))
alive = lambda d, w: d.ok(w, d.p.poll() is None and d.js("1+1") == 2 and d.js("call('timing').then(()=>1)") == 1)
def big(n, pages):
    x = fitz.open()
    for i in range(pages): p = x.new_page(); p.insert_text((72, 100), "Page %d of a long one. needle %d" % (i + 1, i % 7), fontsize=14)
    f = os.path.join(T, n); x.save(f); return f
with Look(name="break_" + part) as d:
    if part == "a":
        fs = [named(n) for n in ("ünïcödé 你好 😀.pdf", "a & b &amp; 'q' %41 #x.pdf", "L" + "o" * 120 + "ng.pdf", "dots...many...pdf.pdf")]
        d.add(fs); d.ok("odd names listed as typed", d.js("$$('.file .n').map(e=>e.textContent)") == [os.path.basename(f) for f in fs], d.js("$$('.file .n').map(e=>e.textContent)")); d.look("b_names"); d.js("await call('export');return 1"); d.ok("and exported", d.wait("S.status.kind=='ok'", 20), d.js("S.status"))
        d.js("for(let k=0;k<200;k++)UI.links[k%10].click();return 1"); d.settle(400); alive(d, "200 fast tool clicks"); d.js("for(let k=0;k<40;k++){call(k%2?'quick_open':'quick_close')}return 1"); d.settle(300); alive(d, "Quick Convert open and shut 20 times"); d.js("await call('quick_close');UI.links[1].click();return 1"); d.settle(200)
        d.js("await call('export');call('remove',S.sel);call('clear');return 1"); d.wait("!S.converting", 20); d.settle(200); alive(d, "list cleared while exporting"); d.js("for(let k=0;k<30;k++)call('set','dark',k%2==1);return 1"); d.settle(300); alive(d, "30 light/dark flips"); d.key("Escape")
        many = [named("f%03d.pdf" % k) for k in range(150)]; t = time.time(); d.add(many); d.ok("150 files listed", d.wait("S.files.length==150", 10)); d.js("await call('move',1);return 1"); t = d.js("const t=performance.now();await call('select',[S.files[77].path]);return performance.now()-t"); d.ok("and still quick (%.0f ms)" % t, t < 150); d.shot("b_many")
        d.js("call('page_error','x'.repeat(5));return 1"); d.js("await call('opt','nonsense',5);await call('folder','Z:/no/such');return 1"); d.settle(200); d.ok("a folder that's gone: says so", d.js("modals.length") == 1); d.key("Escape")
    if part == "b":
        L = big("long.pdf", 600); d.js("UI.links[9].click();return 1"); t = time.time(); d.drop([L]); d.ok("600 pages open", d.wait("pane()&&[...pane().sheets.values()].some(s=>s.key)", 10)); print("      in %.1f s" % (time.time() - t)); d.ok("few pages drawn at once", d.js("pane().sheets.size") < 8, d.js("pane().sheets.size"))
        for k in range(30): d.js("pane().el.scrollTop=Math.random()*pane().paper.offsetHeight;return 1")
        d.settle(800); d.ok("jumping about ends sharp", d.js("pane().see().filter(i=>i===pane().cur).every(i=>pane().sheets.get(i).key)")); d.key("f", 2); d.type("needle 3"); d.ok("found in 600 pages", d.wait("V.hits.length>=85", 8), d.js("V.hits.length")); d.key("Escape")
        d.js("for(let k=0;k<25;k++)vdo('rotate');return 1"); d.settle(500); d.ok("25 fast turns", d.js("curDoc().pages[pane().cur][1]") > d.js("curDoc().pages[pane().cur][2]")); d.js("for(let k=0;k<25;k++)vdo('undo');return 1"); d.settle(500); d.ok("and all undone", not d.js("curDoc().dirty")); d.js("for(let k=0;k<60;k++)stepZoom(k%3?1:-1);return 1"); d.settle(900); alive(d, "60 fast zooms")
        d.js("setTool('text');return 1"); d.click([d.at(".pgs")[0], d.at(".pgs")[1]]); d.type("half typed"); d.click(".th:nth-child(3)"); d.settle(300); d.ok("typing kept when you click elsewhere", d.js("curDoc().marks.length") == 1); d.click([d.at(".pgs")[0], d.at(".pgs")[1]]); d.type("then closed"); d.click("#ctl .x"); d.settle(300); d.ok("closing the window asks first", d.js("modals.length") == 1 and d.js("curDoc().marks.length") == 2, d.js("curDoc().marks.length")); d.key("Escape"); alive(d, "Esc stays")
        d.click("text=Read scan"); d.settle(200); alive(d, "Read scan with text already there")
    if part == "c":
        bad = {"empty.pdf": b"", "junk.pdf": b"\x00\xff" * 500, "half.pdf": open(G, "rb").read()[:20000], "notapic.jpg": b"hello", "x.docx": b"PK\x03\x04junk"}; ps = []
        for n, b in bad.items(): p = os.path.join(T, n); open(p, "wb").write(b); ps.append(p)
        d.add(ps); d.settle(400)
        for k in range(1, 6): d.click(".file:nth-child(%d) .n" % k); d.settle(250); t = d.js("UI.well.textContent"); d.ok("%s: plain words" % list(bad)[k - 1], "\\" not in t and "Error" not in t, t)
        d.js("await call('export');return 1"); d.wait("!S.converting", 25); d.settle(300); d.shot("b_bad"); d.ok("export says what failed", d.js("modals.length") == 1 and d.js("S.log.length") > 0); d.ok("no raw paths in it", "Traceback" not in " ".join(d.js("S.log")), d.js("S.log")); d.key("Escape")
        x = fitz.open(G); lk = os.path.join(T, "locked.pdf"); x.save(lk, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="q", owner_pw="q"); d.js("await call('clear');UI.links[9].click();return 1"); d.drop([ps[1]]); d.settle(300); d.ok("a broken PDF in the viewer: a box", d.js("modals.length") == 1); d.look("b_vbad"); d.key("Escape"); d.drop([lk, G]); d.settle(500); d.ok("a locked one beside a good one", d.js("S.docs.length") == 2)
        d.drop([os.path.join(T, "notapic.jpg")]); d.ok("a picture dropped in the viewer: says so", d.js("!!$('#toast')")); d.js("UI.links[0].click();return 1"); d.drop([T]); d.ok("a whole folder dropped", d.wait("S.files.length>=6", 5), d.js("S.files.length"))
        y = named("gone.pdf"); d.js("await call('clear');await call('add',[%s]);return 1" % json.dumps(y)); d.js("await call('set','preview',false);await call('remove',[]);app=0;await call('opt','paper','Legal');return 1") if 0 else d.js("await call('add',[%s]);await call('select',[S.files[1].path]);preview();return 1" % json.dumps(G)); d.settle(400); os.remove(y); d.js("await call('select',[S.files[0].path]);return 1"); d.js("await call('opt','paper','A4');return 1"); d.settle(300); d.ok("a file deleted meanwhile", "isn" in d.js("UI.well.textContent") or "not found" in d.js("UI.well.textContent"), d.js("UI.well.textContent")); alive(d, "still fine")
    print(part, "fails:", d.fails)

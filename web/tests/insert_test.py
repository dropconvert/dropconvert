"""Insert in View/Edit PDF: pages from other PDFs and photos, read back with MuPDF. insert_test.py phone|computer"""
from drive import *
import io
try: import pymupdf as fitz
except ImportError: import fitz
from PIL import Image
KIND = (sys.argv[1:] or ["phone"])[0]; PH = KIND == "phone"; fails = 0; T = tempfile.mkdtemp(prefix="dc-insert-"); f = lambda n: os.path.join(T, n); S = lambda n: os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples", n)
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + KIND + ": " + name + ("" if cond else "   " + str(note)[:400]), flush=True)
def pdf(name, words, pw=None, form=None, att=None, size=(612, 792)):
    d = fitz.open()
    for i, w in enumerate(words):
        p = d.new_page(width=size[0], height=size[1]); p.insert_text((72, 90), w)
        if form is not None: g = fitz.Widget(); g.field_name = "Name"; g.field_type = fitz.PDF_WIDGET_TYPE_TEXT; g.field_value = form; g.rect = fitz.Rect(72, 200, 300, 222); p.add_widget(g)
    if att: d.embfile_add("secret.txt", att)
    d.set_toc([[1, words[0], 1]]); d.save(f(name), **({"encryption": fitz.PDF_ENCRYPT_AES_256, "user_pw": pw, "owner_pw": pw} if pw else {})); d.close()
pdf("Main.pdf", ["Main one", "Main two", "Main three"], form="Ann"); pdf("Extra.pdf", ["Extra one", "Extra two"], form="Bob", att=b"nothing of this may stay"); pdf("Locked.pdf", ["Hidden one"], pw="abc123"); pdf("Wide.pdf", ["Wide one"], size=(842, 595)); Image.open(S("Lake morning.jpg")).save(f("Scan.png")); open(f("Bad.pdf"), "wb").write(b"%PDF-1.4 no"); open(f("Bad.jpg"), "wb").write(b"\xff\xd8\xff nothing")
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
with Phone("about:blank", (390, 844) if PH else (1440, 860), 1, "iphone" if PH else "windows") as p:
    E = "TOOLS.edit"; order = lambda: p.js("return TOOLS.edit.s.order.map(q=>q.i)"); box = lambda: p.js("return (document.querySelector('.modal')||{innerText:''}).innerText")
    def start(n="Main.pdf", pw=None):
        p.js("if(typeof TOOLS!='undefined'&&TOOLS.edit.s.doc)TOOLS.edit.s.kept=TOOLS.edit.stamp();return 1"); p.go("about:blank"); p.go(u + "#edit-pdf"); p.js("HTMLInputElement.prototype.click=function(){window.asked=[this.accept,this.multiple]};return 1"); p.tap(".drop"); p.files("#pick", [f(n)]); pw and unlock(pw); p.wait("document.querySelector('.vw')&&!TOOLS.edit.busy", 30); time.sleep(.3); PH and p.tap("text=Pages"); time.sleep(.2)
    def unlock(pw): p.wait("document.querySelector('input[type=password]')"); p.js("document.querySelector('input[type=password]').value='%s';document.querySelector('.btns .blue').click();return 1" % pw)
    def pick(n): p.js(("TOOLS.edit.s.sel=new Set([%d]);TOOLS.edit.tools();return 1" if PH else "const T=TOOLS.edit;T.board.querySelectorAll('.page')[T.s.order.findIndex(q=>q.i===%d)].click();return 1") % n); time.sleep(.4)
    def insert(*n, pw=None, wait=True):
        p.js("[...document.querySelectorAll('.vacts button,.g2 .btn')].find(b=>b.innerText.trim()==='Insert').click();return 1"); p.files("#pick", [f(x) for x in n]); pw and unlock(pw); time.sleep(.3); wait and p.wait("!TOOLS.edit.busy", 40); time.sleep(.3)
    def out(): b = p.js("const r=await TOOLS.edit.make('x',()=>0),b=new Uint8Array(await r.files[0].blob.arrayBuffer());let s='';for(let i=0;i<b.length;i+=30000)s+=String.fromCharCode(...b.subarray(i,i+30000));return btoa(s)"); return fitz.open("pdf", base64.b64decode(b))
    words = lambda d: [q.get_text().split("\n")[0].strip() for q in d]
    start(); ok("the button is there, once", p.js("return [...document.querySelectorAll('.vacts button,.g2 .btn')].filter(b=>b.offsetWidth&&b.innerText.trim()==='Insert').length") == 1); pick(1); insert("Extra.pdf"); a = p.js("return asked"); ok("it takes PDFs and photos, several at once", "pdf" in a[0] and "image" in a[0] and a[1], a); ok("the new pages come after the picked one", order() == [0, 1, 3, 4, 2], order()); ok("and are the picked ones now", p.js("return [...TOOLS.edit.s.sel]") == [3, 4]); ok("each has its small picture", p.js("await new Promise(r=>setTimeout(r,700));return document.querySelectorAll('.board .page img').length") == 5)
    d = out(); ok("saved in that order", words(d) == ["Main one", "Main two", "Extra one", "Extra two", "Main three"], words(d)); w = [(x.field_name, x.field_value) for q in d for x in q.widgets()]; ok("both forms keep their own answers", sorted(v for _, v in w) == ["Ann"] * 3 + ["Bob"] * 2 and len({n for n, _ in w}) >= 2, w)
    p.js("TOOLS.edit.undo();return 1"); time.sleep(.3); ok("undo takes them out in one go, and nothing is unsaved", order() == [0, 1, 2] and not p.js("return TOOLS.edit.changed()")); d = out(); ok("nothing of that PDF stays in the file", words(d) == ["Main one", "Main two", "Main three"] and d.embfile_count() == 0 and [t[1] for t in d.get_toc()] == ["Main one"], (d.embfile_count(), d.get_toc())); p.js("TOOLS.edit.redo();return 1"); time.sleep(.3); ok("redo brings them back", order() == [0, 1, 3, 4, 2] and words(out())[2] == "Extra one")
    pick(3); p.js("TOOLS.edit.turnThem();TOOLS.edit.add({i:4,t:0,k:'text',text:'Signed here',size:13,rgb:[0,0,0],x:80,y:300,w:90,h:16});return 1"); time.sleep(.3); d = out(); ok("they can be turned and written on", d[2].rotation == 90 and "Signed here" in d[3].get_text() and "Signed here" not in d[2].get_text(), (d[2].rotation, d[3].get_text())); pick(4); p.js("TOOLS.edit.deleteThem();return 1"); time.sleep(.2); ok("and deleted", words(out()) == ["Main one", "Main two", "Extra one", "Main three"])
    start(); p.js("const T=TOOLS.edit,k=T.s.doc;T.keep();k.fields[0]=k.fields[0]||await work('fields',{id:k.id,i:0});for(const x of k.fields[0])k.was['0.'+x.n]=x.v;T.s.fills['0.0']='Cleo';T.sync();return 1"); time.sleep(.3); insert("Extra.pdf"); d = out(); ok("what was filled in before stays", [x.field_value for x in d[0].widgets()] == ["Cleo"], [x.field_value for x in d[0].widgets()])
    start(); pick(2); insert("Scan.png"); d = out(); r = d[3].rect; ok("a photo becomes a page as big as its neighbour", len(d) == 4 and sorted([round(r.width), round(r.height)]) == [612, 792] and len(d[3].get_images()) == 1, r); insert("Wide.pdf", "Extra.pdf"); d = out(); ok("two at once, in the order they were picked, after that", words(d)[4:] == ["Wide one", "Extra one", "Extra two"], words(d)); ok("a wide page stays wide", round(d[4].rect.width) == 842)
    start(); pick(0); insert("Locked.pdf", pw="abc123"); d = out(); ok("a locked one asks for its password and joins", words(d) == ["Main one", "Hidden one", "Main two", "Main three"] and not d.needs_pass); start("Locked.pdf", "abc123"); insert("Extra.pdf"); d = out(); ok("into a locked one: the password stays", d.needs_pass and d.authenticate("abc123") and words(d) == ["Hidden one", "Extra one", "Extra two"])
    for n, w in (("Bad.pdf", "damaged"), ("Bad.jpg", "")): start(); insert(n, wait=False); time.sleep(.7); t = box(); p.js("(document.querySelector('.modal .btn')||{click(){}}).click();return 1"); time.sleep(.4); ok(n + ": says so, and nothing changes", "Couldn't open" in t and order() == [0, 1, 2] and not p.js("return TOOLS.edit.busy||TOOLS.edit.changed()"), t); insert("Wide.pdf"); ok(n + ": and it still works after", len(order()) == 4)
    start(); p.js("TOOLS.edit.take([new File([await (await fetch('img/icon-192.png')).blob()],'Shot.png',{type:'image/png'})]);return 1"); time.sleep(.3); p.wait("!TOOLS.edit.busy", 20); time.sleep(.3); ok("a photo dropped or pasted on an open PDF goes in as a page", len(order()) == 4 and not box(), box())
    if not PH:
        p.js("window.got=[];const d=window.download;HTMLAnchorElement.prototype.click=function(){this.download&&got.push(this.download)};return 1"); p.tap(".qx"); time.sleep(.3); t = box(); p.tap("text=Save"); time.sleep(1); ok("X with something unsaved: Save saves it, then takes it off", "Save your changes?" in t and p.js("return got") == ["Main edited.pdf"] and not p.js("return !!TOOLS.edit.s.doc"), (t, p.js("return got")))
    else: p.tap(".qx"); time.sleep(.3); p.tap("text=Save"); p.wait("document.querySelector('.done h2')", 20); ok("X with something unsaved: Save leads to the finished PDF, still there", p.js("return !!TOOLS.edit.s.doc&&TOOLS.edit.s.order.length") == 4)
    ok("no errors in the page", not p.errors, p.errors[:3])
print("insert fails", fails)

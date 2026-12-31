"""What the viewer puts into a PDF, asked of its engine directly (no clicking): each mark lands where it was put on plain, turned and
cropped pages, whatever way the page was turned in the viewer; forms; page order; passwords. Checked with the desktop's own MuPDF."""
import fitz, math
from drive import *
from PIL import Image, ImageChops
HERE = os.path.dirname(os.path.abspath(__file__)); F = lambda n: os.path.join(HERE, "samples", n); fails = 0
def ok(name, cond, note=""):
    global fails; fails += not cond; print(("ok    " if cond else "FAIL  ") + name + ("" if cond else "   " + str(note)[:400]), flush=True)
def img(page, dpi=144): q = page.get_pixmap(dpi=dpi); return Image.frombytes("RGB", (q.width, q.height), q.samples)
def where(a, b): d = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 50 else 0).getbbox(); return d and [v / 2 for v in d]
def tmp(d, **k): f = os.path.join(T, "t%d.pdf" % random.randrange(10**9)); d.save(f, **k); return f
T = tempfile.mkdtemp(prefix="dc-marks-"); s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
with Phone(u) as p:
    def b64(f): return base64.b64encode(open(f, "rb").read()).decode()
    def edit(f, a, pw=None):
        r = p.js("const b=Uint8Array.from(atob('%s'),c=>c.charCodeAt(0)).buffer,o=await work('open',{bytes:b,pw:%s});const a=%s;a.id=o.id;a.pages=a.pages||Array.from({length:o.pages},(_,i)=>[i,0]);a.marks=a.marks||[];a.fills=a.fills||[];for(const m of a.marks)if(m.png)m.png=Uint8Array.from(atob(m.png),c=>c.charCodeAt(0)).buffer;const r=await work('edit',a);let s='';for(let i=0;i<r.length;i+=30000)s+=String.fromCharCode(...r.subarray(i,i+30000));return btoa(s)" % (b64(f), json.dumps(pw), json.dumps(a)))
        d = fitz.open("pdf", base64.b64decode(r)); pw and d.authenticate(pw); return d
    ask = lambda f, op, a: p.js("const b=Uint8Array.from(atob('%s'),c=>c.charCodeAt(0)).buffer,o=await work('open',{bytes:b});return await work('%s',{id:o.id,...%s})" % (b64(f), op, json.dumps(a)))
    sig = {"w": 60, "h": 30, "line": 2, "paths": [[["m", 1, 1], ["l", 59, 29]], [["m", 1, 29], ["l", 59, 1]]]}
    for n in ("Rental agreement.pdf", "Turned agreement.pdf", "Cropped agreement.pdf"):
        for t in range(4):
            a = fitz.open(F(n)); base = fitz.open(F(n)); base[0].set_rotation((base[0].rotation + 90 * t) % 360); W, H = base[0].rect.width, base[0].rect.height; x, y = W - 150, H - 90; bad = []
            for m, box in (({"k": "tick", "w": 30, "h": 24, "rgb": [0, 0, 1]}, (x + 2.4, y + 2.9, x + 27.6, y + 20.4)), ({"k": "ink", "w": 60, "h": 30, "sig": sig, "rgb": [1, 0, 0]}, (x + 1, y + 1, x + 59, y + 29)), ({"k": "text", "size": 20, "text": "HHHH", "rgb": [0, 0, 0]}, (x + 1.6, y + 4.6, x + 56, y + 19))):
                d = edit(F(n), {"pages": [[0, t]], "marks": [dict(m, p=0, t=t, x=x, y=y)]}); g = where(img(d[0]), img(base[0]))
                if d[0].rotation != base[0].rotation or not g or max(abs(i - j) for i, j in zip(g, box)) > 2.6: bad.append((m["k"], g, box))
            d = edit(F(n), {"pages": [[0, t]], "marks": [{"p": 0, "t": t, "k": "note", "x": 200, "y": 100, "text": "x"}]}); g = where(img(d[0]), img(base[0]))
            if not g or max(abs(i - j) for i, j in zip(g, (200, 100, 220, 120))) > 2: bad.append(("note", g))
            ok("%s, turned %d more: tick, pen, text and note right where they were put" % (n[:-4], t * 90), not bad, bad)
        wd = fitz.open(F(n)); w = wd[0]; q = w.get_text("words"); r = (fitz.Rect(q[5][:4]) * w.rotation_matrix).normalize(); ws = ask(F(n), "words", {"i": 0}); got = [ws[5][:4]]
        ok("%s: its words are where they're seen" % n[:-4], len(ws) == len(q) and max(abs(i - j) for i, j in zip((got[0][0], got[0][1], got[0][0] + got[0][2], got[0][1] + got[0][3]), r)) < 4, (len(ws), len(q), got, r))
        d = edit(F(n), {"marks": [{"p": 0, "k": "hl", "boxes": got, "rgb": [1, .88, .3]}, {"p": 0, "t": 0, "k": "note", "x": 200, "y": 100, "text": "Call Ana\nCafé"}]}); pg = d[0]; an = list(pg.annots()); g = where(img(d[0]), img(w))
        ok("%s: a real highlight on that word, and a real note" % n[:-4], [i.type[1] for i in an] == ["Highlight", "Text"] and an[1].info["content"].replace("\r", "\n") == "Call Ana\nCafé" and g and abs((an[0].rect * w.rotation_matrix).normalize().x0 - r.x0) < 5, ([(i.type, i.rect, i.info["content"]) for i in an], r, (an[1].rect * w.rotation_matrix)))
    d = edit(F("Rental agreement.pdf"), {"marks": [{"p": 0, "t": 0, "k": "text", "x": 60, "y": 700, "size": 14, "text": "Señor Müller, “99 €” – (a\\b)\nline two", "rgb": [0, 0, 0]}]}); ok("text: every Western letter, real words, both lines", "Señor Müller, “99 €” – (a\\b)\nline two" in d[0].get_text(), d[0].get_text()[-90:])
    im = Image.new("RGBA", (200, 80), (255, 0, 0, 255)); im.putpixel((0, 0), (0, 0, 0, 0)); f = os.path.join(T, "i.png"); im.save(f); d = edit(F("Cropped agreement.pdf"), {"marks": [{"p": 0, "t": 1, "k": "text", "png": b64(f), "x": 100, "y": 60, "w": 100, "h": 40, "size": 12, "text": "x"}], "pages": [[0, 1]]}); base = fitz.open(F("Cropped agreement.pdf")); base[0].set_rotation((base[0].rotation + 90) % 360); g = where(img(d[0]), img(base[0])); ok("text in other alphabets goes in as a picture, in its place", g and max(abs(i - j) for i, j in zip(g, (100, 60, 200, 100))) < 1.5, g)
    # forms
    D = fitz.open(); q = D.new_page(); W = lambda **k: (lambda w: ([setattr(w, a, b) for a, b in k.items()], q.add_widget(w)))(fitz.Widget())
    W(field_name="who", field_type=fitz.PDF_WIDGET_TYPE_TEXT, rect=fitz.Rect(60, 60, 260, 84), field_value="Old"); W(field_name="long", field_type=fitz.PDF_WIDGET_TYPE_TEXT, field_flags=4096, rect=fitz.Rect(60, 100, 260, 160)); W(field_name="yes", field_type=fitz.PDF_WIDGET_TYPE_CHECKBOX, rect=fitz.Rect(60, 180, 78, 198)); W(field_name="no", field_type=fitz.PDF_WIDGET_TYPE_CHECKBOX, rect=fitz.Rect(90, 180, 108, 198), field_value=True); W(field_name="col", field_type=fitz.PDF_WIDGET_TYPE_COMBOBOX, choice_values=["Red", "Green"], rect=fitz.Rect(60, 220, 200, 240), field_value="Red"); W(field_name="fixed", field_type=fitz.PDF_WIDGET_TYPE_TEXT, field_flags=1, rect=fitz.Rect(60, 260, 200, 280), field_value="Stay")
    D.new_page().insert_text((72, 72), "Second page"); form = tmp(D); fs = ask(form, "fields", {"i": 0}); ok("form: its boxes are found, the locked one left alone", [(x["name"], x["k"], x["v"]) for x in fs] == [("who", "text", "Old"), ("long", "text", ""), ("yes", "checkbox", False), ("no", "checkbox", True), ("col", "combobox", "Red")] and fs[4]["options"] == ["Red", "Green"] and abs(fs[0]["x"] - 60) < 2 and abs(fs[0]["w"] - 200) < 3, fs)
    N = {x["name"]: x["n"] for x in fs}; d = edit(form, {"fills": [[0, N["who"], "Zoë Núñez"], [0, N["long"], "one\ntwo"], [0, N["yes"], True], [0, N["no"], False], [0, N["col"], "Green"]], "pages": [[1, 0], [0, 0]]}); pg = d[1]; v = {w.field_name: w.field_value for w in pg.widgets()}
    ok("form: filled in, still a form, after its page moved", v == {"who": "Zoë Núñez", "long": "one\ntwo", "yes": "Yes", "no": "Off", "col": "Green", "fixed": "Stay"} or (v.pop("long").replace("\r", "\n"), v) == ("one\ntwo", {"who": "Zoë Núñez", "yes": "Yes", "no": "Off", "col": "Green", "fixed": "Stay"}), v); ok("form: the page shows it", "Zoë Núñez" in d[1].get_text() and "Green" in d[1].get_text() and where(img(d[1]), img(D[0])), d[1].get_text())
    r = """%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R/AcroForm<</Fields[4 0 R]>>>>endobj
2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj
3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 300]/Annots[5 0 R 6 0 R]>>endobj
4 0 obj<</FT/Btn/Ff 49152/T(size)/V/S/Kids[5 0 R 6 0 R]>>endobj
5 0 obj<</Type/Annot/Subtype/Widget/Parent 4 0 R/Rect[50 200 70 220]/AS/S/AP<</N<</S 7 0 R/Off 8 0 R>>>>>>endobj
6 0 obj<</Type/Annot/Subtype/Widget/Parent 4 0 R/Rect[50 100 70 120]/AS/Off/AP<</N<</L 7 0 R/Off 8 0 R>>>>>>endobj
7 0 obj<</Type/XObject/Subtype/Form/BBox[0 0 20 20]/Length 21>>stream
0 g 5 5 10 10 re f   
endstream endobj
8 0 obj<</Type/XObject/Subtype/Form/BBox[0 0 20 20]/Length 21>>stream
0 G 5 5 10 10 re S   
endstream endobj
trailer<</Root 1 0 R>>"""
    f = os.path.join(T, "radio.pdf"); open(f, "w").write(r); f = tmp(fitz.open(f)); fs = ask(f, "fields", {"i": 0}); d = edit(f, {"fills": [[0, 0, False], [0, 1, True]]}); pg = d[0]; st = [d.xref_get_key(w.xref, "AS")[1] for w in pg.widgets()]; ok("form: one of several, the other goes off", [x["v"] for x in fs] == [True, False] and st == ["/Off", "/L"], (fs, st)); d = edit(f, {"fills": [[0, 0, False]]}); pg = d[0]; ok("form: and it can be left empty", [d.xref_get_key(w.xref, "AS")[1] for w in pg.widgets()] == ["/Off", "/Off"])
    # pages
    src = fitz.open(F("Garden report.pdf")); d = edit(F("Garden report.pdf"), {"pages": [[2, 0], [-1, 0, 400, 300], [0, 1], [5, 0]], "numbers": 1, "marks": [{"p": 1, "t": 0, "k": "text", "x": 40, "y": 40, "size": 12, "text": "On the blank one", "rgb": [0, 0, 0]}, {"p": 2, "t": 1, "k": "text", "x": 40, "y": 40, "size": 12, "text": "Turned", "rgb": [0, 0, 0]}]}); tx = [q.get_text() for q in d]
    ok("pages: moved, turned, a blank one in, others gone, numbered, marks follow", len(d) == 4 and tuple(d[1].rect[2:]) == (400, 300) and "On the blank one" in tx[1] and "Turned" in tx[2] and d[2].rotation == 90 and src[2].get_text().strip()[:40] in tx[0] and [t.strip().split("\n")[-1] for t in tx] == ["1", "2", "3", "4"], [t[-60:] for t in tx])
    d = edit(F("Locked notes.pdf"), {"marks": [{"p": 0, "t": 0, "k": "tick", "x": 50, "y": 50, "w": 20, "h": 16, "rgb": [0, 0, 0]}]}, "open"); ok("a locked one keeps its password", "AES" in str(d.metadata.get("encryption")) or d.is_encrypted or d.needs_pass, d.metadata)
    h = ask(F("Garden report.pdf"), "find", {"q": "page 3"}); ok("find: the page and the spot", [x["i"] for x in h] == [2] and h[0]["boxes"][0][2] > 5, h); ok("no errors in the page", not p.errors, p.errors[:3])
shutil.rmtree(T, True); print("marks: %d failed" % fails); sys.exit(bool(fails))

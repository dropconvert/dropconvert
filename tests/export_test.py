"""PDF to Excel, PowerPoint, SVG, web page and e-book."""
import os, sys, zipfile
import scratch
import pymupdf as fitz
from no_window import pc, new_app, update
import xml.dom.minidom as dom

W = os.path.join(scratch.S, f"export{os.getpid()}")
os.makedirs(W)
errors = []


def check(what, ok, *more):
    print("ok  " if ok else "FAIL", what, *more)
    if not ok:
        errors.append(what)


d = fitz.open()
p = d.new_page()
p.insert_text((72, 80), "Yearly report", fontsize=26, fontname="hebo")
p.insert_textbox((72, 100, 520, 170), "The first paragraph is long enough to go over more than "
                 "one line so it has to be joined back together as one. " * 2, fontsize=11)
rows = [("Item", "Count", "Price"), ("Apples", "1,200", "$3,400.50"), ("Ref 007", "007", "12%")]
for y in range(4):
    p.draw_line((72, 200 + y * 24), (432, 200 + y * 24))
for x in range(4):
    p.draw_line((72 + x * 120, 200), (72 + x * 120, 272))
for y, r in enumerate(rows):
    for x, t in enumerate(r):
        p.insert_text((78 + x * 120, 217 + y * 24), t, fontsize=11)
p.draw_circle((300, 420), 60, color=(0, 0, 1), fill=(0.7, 0.8, 1))
p.insert_text((280, 424), "Blue <dot> & co", fontsize=12, color=(1, 0, 0))
p.insert_text((300, 800), "1", fontsize=9)
p = d.new_page()
p.insert_text((72, 80), "Second chapter", fontsize=26, fontname="hebo")
for y, (a, b) in enumerate((("Rent", "900.00"), ("Gas and power", "85.10"), ("Total", "985.10"))):
    p.insert_text((72, 130 + 20 * y), a)
    p.insert_text((300, 130 + 20 * y), b)
PDF = os.path.join(W, "Report é.pdf")
d.save(PDF)

x = os.path.join(W, "r.xlsx")
pc.pdf_to_excel(PDF, x)
with fitz.open(PDF) as doc:
    got = pc.page_rows(doc[0])
    check("finds the table", ["Apples", "1,200", "$3,400.50"] in got)
    check("lines up plain columns", ["Gas and power", "85.10"] in pc.page_rows(doc[1]),
          pc.page_rows(doc[1]))
check("numbers", [pc.sheet_cell(t) for t in ("1,200", "$3,400.50", "12%", "007", "(5.5)", "a1")]
      == [(1200, 4), (3400.5, 2), (0.12, 3), (None, 0), (-5.5, 0), (None, 0)])
with zipfile.ZipFile(x) as z:
    for n in z.namelist():
        dom.parseString(z.read(n))
h = os.path.join(W, "r.html")
pc.pdf_to_web(PDF, h)
t = open(h, encoding="utf-8").read()
check("web page", "<h1><b>Yearly report</b></h1>" in t and "&lt;dot&gt; &amp; co" in t)
check("no page number", "<p>1</p>" not in t)
e = os.path.join(W, "r.epub")
pc.pdf_to_book(PDF, e)
with zipfile.ZipFile(e) as z:
    check("e-book starts with its type", z.namelist()[0] == "mimetype")
    for n in z.namelist():
        if n.endswith(("xhtml", "opf", "xml")):
            dom.parseString(z.read(n))
    check("a chapter per heading", "book/c2.xhtml" in z.namelist() and "book/c3.xhtml"
          not in z.namelist())
with fitz.open(e) as doc:
    check("MuPDF reads the e-book", "Second chapter" in "".join(p.get_text() for p in doc))

app = new_app()
for fmt, act, end in (("SVG", "PDF to images", 2), ("XLSX", "PDF to Word (.docx)", 0),
                      ("HTML", "PDF to text", 0), ("EPUB", "PDF to text", 0)):
    del app.made[:]
    app._run(act, [PDF], W, dict(img_fmt=fmt, office_fmt=fmt, text_fmt=fmt, dpi="300", name=""))
    update(app)
    got = app.made[0] if app.made else ""
    check("the app makes " + fmt, os.path.isdir(got) and len(os.listdir(got)) == end if end
          else os.path.isfile(got) and got.endswith(fmt.lower()), app.last_fail)

if "--no-office" not in sys.argv:
    import pythoncom
    pythoncom.CoInitialize()
    o = pc.Office()
    try:
        s = os.path.join(W, "r.pptx")
        pc.pdf_to_pptx(PDF, s)  # (written directly; PowerPoint only opens it to check)
        o.ppt_to_pdf(s, os.path.join(W, "slides.pdf"))
        with fitz.open(os.path.join(W, "slides.pdf")) as doc:
            check("slides", doc.page_count == 2 and "Yearly report" in doc[0].get_text())
            w = [w for w in doc[0].get_text("words") if w[4] == "Apples"]
            check("words stay in place", len(w) == 1 and abs(w[0][0] - 78) < 4
                  and abs(w[0][3] - 244) < 8, w)
            doc[0].get_pixmap(dpi=70).save(os.path.join(W, "slide.png"))
        with fitz.open(PDF) as doc:
            doc[0].get_pixmap(dpi=70).save(os.path.join(W, "page.png"))
        wb = o._app("Excel.Application").Workbooks.Open(x)
        ws = wb.Worksheets(1)
        vals = [c.Value for c in ws.UsedRange.Cells]
        check("Excel opens it", 1200.0 in vals and "007" in vals and wb.Worksheets.Count == 2)
        wb.Close(False)
    finally:
        o.quit()
print("errors:", errors)
print(W)
sys.exit(bool(errors))

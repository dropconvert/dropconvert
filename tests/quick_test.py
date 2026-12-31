"""Every kind of conversion, end to end, without a window (Word makes the sample letter)."""
import os, sys, random
import scratch
from scratch import S
scratch.use_settings("quick_settings.json")
from no_window import new_app, update
import pymupdf as fitz
from PIL import Image

W = os.path.join(S, "pdftest_quick")
os.makedirs(W, exist_ok=True)
for f in os.listdir(W):
    p = os.path.join(W, f)
    if os.path.isfile(p):
        os.remove(p)

# sample inputs
img = Image.new("RGB", (2400, 1600))
px = img.load()
for x in range(0, 2400, 4):
    for y in range(0, 1600, 4):
        px[x, y] = (random.randint(0, 255), x % 256, y % 256)
img.save(os.path.join(W, "photo.png"))
img.save(os.path.join(W, "photo.jpg"), quality=95)
with open(os.path.join(W, "notes.txt"), "w", encoding="utf-8") as f:
    f.write("Hello PDF ✓\n\tindented\n" + ("A long line of text that should wrap. " * 20 + "\n") * 120)
with open(os.path.join(W, "page.html"), "w", encoding="utf-8") as f:
    f.write("<h1>Title</h1><p>Some <b>bold</b> text.</p><ul><li>one</li><li>two</li></ul>")

import win32com.client
word = win32com.client.DispatchEx("Word.Application")
word.Visible = False
d = word.Documents.Add()
d.Content.Text = "Word document test. Second sentence."
d.SaveAs2(os.path.join(W, "letter.docx"), FileFormat=16)
d.Close(False)
word.Quit()

app = new_app()
bad = []

def run(action, files, **kw):
    o = dict(paper="Letter", combine=True, img_fmt="PNG", dpi="100",
             split_mode="every", ranges="1-2, 3-", shrink=True)
    o.update(kw)
    app._run(action, [os.path.join(W, f) for f in files], "", o)
    update(app)
    for v in app.log_lines:
        print("   ", v)
        if v.startswith("FAILED"):
            bad.append(v)
    app.log_lines = []
    print("==", action, kw)

run("Convert files to PDF", ["photo.png", "notes.txt", "page.html", "letter.docx"])
run("Convert files to PDF", ["photo.jpg", "notes.txt"], combine=False, paper="Fit to image")
run("Merge PDFs", ["Combined.pdf", "notes.pdf"])
run("Split PDF", ["Combined.pdf"], split_mode="ranges", ranges="1, 2-4, 5-")
run("PDF to images", ["photo.pdf"], img_fmt="JPG")
run("PDF to text", ["Combined.pdf"])
run("PDF to Word (.docx)", ["Combined.pdf"], office_fmt="DOCX")  # (written directly, no Word)
run("Compress PDF", ["photo.pdf"])

for f in sorted(os.listdir(W)):
    p = os.path.join(W, f)
    extra = ""
    if f.endswith(".pdf"):
        with fitz.open(p) as doc:
            extra = f"{doc.page_count} pages"
    print(f"{f:45} {os.path.getsize(p) if os.path.isfile(p) else 'dir':>10} {extra}")
print(open(os.path.join(W, "Combined.txt"), encoding="utf-8").read()[:120])
print("errors:", bad)
sys.exit(bool(bad))

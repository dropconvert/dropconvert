"""Makes the sample photos and PDFs the tests and mock-ups use (all made up)."""
import os, re, math, random, fitz
from PIL import Image, ImageDraw
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")
os.makedirs(D, exist_ok=True)
P = lambda n: os.path.join(D, n)

def hills(name, sky, sun, layers, size=(1600, 1200), exif=None, seed=1):
    w, h = size; im = Image.new("RGB", size); d = ImageDraw.Draw(im); R = random.Random(seed)
    for y in range(h):
        t = y / h; d.line((0, y, w, y), fill=tuple(int(a + (b - a) * t) for a, b in zip(*sky)))
    r = h // 11; cx, cy = int(w * .66), int(h * .4); d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=sun)
    for k, c in enumerate(layers):
        base = h * (.58 + .13 * k); a, b = R.uniform(0, 6), R.uniform(0, 6)
        d.polygon([(0, h)] + [(x, base + h * .05 * math.sin(x / w * 5 + a) + h * .025 * math.sin(x / w * 13 + b)) for x in range(0, w + 8, 8)] + [(w, h)], fill=c)
    if exif:  # as a phone does it: the pixels lie on their side, a tag says how to turn them
        im = im.transpose(Image.ROTATE_90); e = Image.Exif(); e[274] = exif; im.save(P(name), quality=88, exif=e.tobytes())
    else: im.save(P(name), quality=88)

hills("Sunset hills.jpg", ((250, 168, 118), (255, 220, 170)), (255, 244, 214), [(196, 112, 94), (150, 80, 82), (102, 58, 70)])
hills("Lake morning.jpg", ((150, 200, 235), (225, 240, 248)), (255, 250, 225), [(120, 160, 180), (84, 128, 150), (54, 92, 116)], seed=2)
hills("Green valley.jpg", ((180, 220, 240), (236, 246, 232)), (255, 246, 200), [(150, 190, 120), (104, 156, 92), (64, 112, 70)], size=(1200, 1600), exif=6, seed=3)
im = Image.new("RGBA", (600, 400), (0, 0, 0, 0)); ImageDraw.Draw(im).ellipse((60, 40, 540, 360), fill=(37, 99, 235, 255)); im.save(P("Clear logo.png"))

LINES = ["The meeting room is booked from nine until noon, with coffee at half past ten.", "Please bring a printed copy and one pen each.", "Parking is behind the building; the side door is open.", "Questions go to the front desk on the ground floor.", "We finish with a short walk through the garden."]
def report(name, title, n, size=(612, 792), **save):
    d = fitz.open()
    for i in range(n):
        p = d.new_page(width=size[0], height=size[1]); p.insert_text((64, 92), title, fontsize=24, fontname="hebo"); p.insert_text((64, 118), "Page %d of %d" % (i + 1, n), fontsize=12, color=(.35, .4, .5))
        p.draw_line((64, 132), (size[0] - 64, 132), color=(.15, .39, .92), width=2)
        for k in range(14): p.insert_text((64, 166 + 22 * k), LINES[(k * 2 + i) % 5], fontsize=11)
        p.draw_rect((64, 490, 64 + 60 + 40 * ((i * 3) % 7), 520), fill=(.15, .39, .92), color=None); p.draw_rect((64, 530, 64 + 90 + 30 * ((i * 5) % 7), 560), fill=(.09, .64, .29), color=None)
    d.set_toc([[1, "Part %d" % (i + 1), i + 1] for i in range(n)]); d.save(P(name), **save)
report("Garden report.pdf", "Garden report", 6)
report("Travel notes.pdf", "Travel notes", 3, (595, 842))
report("Locked notes.pdf", "Locked notes", 2, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="open", owner_pw="owner")
d = fitz.open(); p = d.new_page(); p.insert_text((64, 92), "Rental agreement", fontsize=24, fontname="hebo")
for k in range(16): p.insert_text((64, 130 + 24 * k), LINES[k % 5], fontsize=11.5)
for x, t in ((64, "Signature"), (380, "Date")): p.draw_line((x, 640), (x + (250 if x == 64 else 168), 640)); p.insert_text((x, 656), t, fontsize=10, color=(.35, .4, .5))
d.save(P("Rental agreement.pdf"))
p.set_rotation(90); d.save(P("Turned agreement.pdf"))
p.set_rotation(0); p.set_cropbox(fitz.Rect(40, 50, 560, 700)); p.set_rotation(270); d.save(P("Cropped agreement.pdf"))
open(P("Broken.pdf"), "wb").write(b"this is not a pdf at all" * 40); open(P("Empty.pdf"), "wb").close()
print(os.listdir(D))

# a form with an answer, a note and a web link: Merge mustn't lose them
d = fitz.open(); p = d.new_page(); p.insert_text((64, 92), "Sign-up form", fontsize=24, fontname="hebo"); w = fitz.Widget(); w.field_name = "name"; w.field_type = fitz.PDF_WIDGET_TYPE_TEXT; w.rect = fitz.Rect(64, 120, 320, 146); w.field_value = "Alex Rivera"; p.add_widget(w)
p.add_highlight_annot(fitz.Rect(64, 70, 220, 98)); p.insert_text((64, 200), "example.com"); p.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(64, 188, 140, 204), "uri": "https://example.com/"}); d.save(P("Filled form.pdf"))

# a GIF with see-through parts, uneven timing and small changed areas; numbers so the order shows
fr = []
for i in range(8):
    im = Image.new("RGBA", (201, 121), (0, 0, 0, 0)); g = ImageDraw.Draw(im); g.rectangle((20, 20, 180, 100), fill=(37, 99, 235, 255)); g.ellipse((10 + 20 * i, 40, 50 + 20 * i, 80), fill=(250, 204, 21, 255)); fr.append(im)
fr[0].save(P("Bouncing ball.gif"), save_all=True, append_images=fr[1:], duration=[100, 60, 60, 200, 60, 60, 100, 300], loop=0, disposal=2)

# two files with everything Merge must keep: a form (the same box names in both), notes, bookmarks in two levels, links
# inside the file (by page and by name), an attachment, a hidden layer, and pages that get their size from the page above
def full(name, who, n, color):
    d = fitz.open()
    for i in range(n): p = d.new_page(); p.insert_text((64, 92), "%s, page %d" % (who, i + 1), fontsize=22, fontname="hebo")
    p = d[0]
    for k, (nm, ty, r, v) in enumerate((("name", fitz.PDF_WIDGET_TYPE_TEXT, (64, 120, 300, 144), who), ("agree", fitz.PDF_WIDGET_TYPE_CHECKBOX, (64, 160, 80, 176), True), ("color", fitz.PDF_WIDGET_TYPE_COMBOBOX, (64, 190, 200, 212), color))):
        w = fitz.Widget(); w.field_name = nm; w.field_type = ty; w.rect = fitz.Rect(r); w.field_value = v
        if ty == fitz.PDF_WIDGET_TYPE_COMBOBOX: w.choice_values = ["Red", "Green", "Blue"]
        p.add_widget(w)
    a = p.add_text_annot((330, 120), "A note from " + who); a.set_info(title=who); a.update(); p.add_highlight_annot(fitz.Rect(64, 72, 250, 98))
    p.insert_link({"kind": fitz.LINK_GOTO, "from": fitz.Rect(64, 300, 200, 320), "page": n - 1, "to": fitz.Point(0, 50)}); p.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(64, 330, 200, 350), "uri": "https://example.com/" + who.split()[0]})
    p.insert_link({"kind": fitz.LINK_GOTO, "from": fitz.Rect(64, 360, 200, 380), "page": 1, "to": fitz.Point(0, 50)}); x = int(re.findall(r"(\d+) 0 R", d.xref_get_key(p.xref, "Annots")[1])[-1]); d.xref_set_key(x, "Dest", "(second)"); d.xref_set_key(x, "A", "null")
    d.xref_set_key(d.pdf_catalog(), "Names", "<</Dests<</Names[(second) [%d 0 R/XYZ 0 700 0]]>>>>" % d[1].xref)
    d.set_toc([[1, who + " start", 1], [2, who + " middle", 2], [1, who + " end", n]]); d.embfile_add(who + ".txt", ("hello from " + who).encode()); d.embfile_add("same.txt", who.encode())
    oc = d.add_ocg(who + " hidden", on=False); d[1].insert_text((64, 200), "HIDDEN " + who, fontsize=30, oc=oc); d.save(P(name))
full("First full.pdf", "Ana Lopez", 3, "Green"); full("Second full.pdf", "Ben Okafor", 4, "Blue")
d = fitz.open(P("Garden report.pdf")); top = int(d.xref_get_key(d.pdf_catalog(), "Pages")[1].split()[0]); d.xref_set_key(top, "MediaBox", "[0 0 612 792]"); d.xref_set_key(top, "Rotate", "90")
for q in range(len(d)): d.xref_set_key(d[q].xref, "MediaBox", "null"); d.xref_set_key(d[q].xref, "Rotate", "null")
d.set_toc([[1 + (i % 3 > 0), "Mark %d" % i, 1 + i % 6] for i in range(3000)]); d.save(P("Many marks.pdf"))

"""Every picture format "To images" can write, from photos, see-through pictures and pages."""
import os, time
from scratch import S
W = os.path.join(S, f"imgfmt_{os.getpid()}"); os.makedirs(W)
import pymupdf as fitz
import dropconvert as pc
from PIL import Image

bad = 0
doc = fitz.open(); doc.new_page().insert_text((72, 72), "Hello", fontsize=40)
page = pc.render_page(doc[0], 300)
photo = Image.linear_gradient("L").resize((600, 400))
kinds = {"page": page, "photo": photo.convert("RGB"), "grey": photo, "cmyk": photo.convert("CMYK"),
         "palette": photo.convert("P"), "clear": Image.new("RGBA", (300, 500), (255, 0, 0, 80))}
for fmt, (label, ext) in pc.IMG_FORMATS.items():
    for kind, im in kinds.items():
        if fmt == "SVG" or fmt not in [m[0] for m in pc.IMG_MORE] + ["WEBP", "JPG"]:
            continue
        p, t = os.path.join(W, kind + ext), time.time()
        try:
            pc.save_image(im, p)
            back = Image.open(p); back.load()
            ok = back.size == ((256, 256) if fmt == "ICO" else im.size)
            if kind == "page":
                pdf = pc.image_to_pdf_doc(p, "Letter"); ok = ok and pdf.page_count == 1
                print("ok  " if ok else "FAIL", label, f"{os.path.getsize(p) // 1024} KB",
                      f"{time.time() - t:.1f} s")
        except Exception as e:
            ok = False; print("FAIL", label, kind, repr(e))
        bad += not ok
# many TIFFs at once, as an export of a long PDF does (they used to shut each other's files now and then)
saver, small, jobs = pc.Savers(), page.convert("RGB").resize((850, 1100)), []
for k in range(1200):
    jobs.append(saver.put(small.copy(), os.path.join(W, f"many{k % 40}.tif")))
lost = [repr(j.exception()) for j in jobs if j.exception()]; saver.close(); bad += len(lost)
for k in range(40):
    with Image.open(os.path.join(W, f"many{k}.tif")) as t:
        bad += t.tobytes() != small.tobytes()
print("FAIL" if lost else "ok  ", "1200 TIFFs, several at once", lost[:2])
print("errors:", bad)

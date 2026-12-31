"""Made-up scans with known words: straight, tilted, sideways, upside down, faint, noisy, a phone
photo with a shadow, low resolution, small print, two columns, a table, and a mix."""
import io, os, random, pymupdf as fitz
from PIL import Image, ImageDraw, ImageFilter, ImageChops
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T = os.path.join(ROOT, "work", "tests", "scans"); os.makedirs(T, exist_ok=True)
BODY = ("The quarterly report covers deliveries made between January and March. Every order was checked twice before "
        "leaving the warehouse, and only three parcels arrived late. Customers praised the clearer labels, while the "
        "drivers asked for wider shelves near the loading door. Total spending came to 4,318 dollars, which is 12 percent "
        "below the plan. Repairs to the roof will begin in April, weather permitting.\n\n"
        "Next season we expect more visitors, longer opening hours and a second counter beside the garden entrance. "
        "Please send any questions to the front office before Friday 17 May, and keep a copy of this letter for your records.")
def base(kind="page"):
    d = fitz.open(); p = d.new_page(width=612, height=792)
    if kind == "columns":
        p.insert_text((60, 80), "Community News", fontsize=24, fontname="hebo")
        p.insert_textbox((60, 110, 295, 760), BODY, fontsize=11, fontname="tiro"); p.insert_textbox((320, 110, 555, 760), BODY[::1].replace("quarterly", "monthly"), fontsize=11, fontname="tiro")
    elif kind == "table":
        p.insert_text((60, 80), "Price List", fontsize=22, fontname="hebo")
        for r, row in enumerate([("Item", "Amount", "Price")] + [(n, str(k * 7 + 3), "%d.50" % (k * 11 + 12)) for k, n in enumerate(("Lantern", "Watering can", "Garden gloves", "Bird feeder", "Clay pot", "Wheelbarrow"))]):
            for c, x in enumerate(row): p.insert_text((70 + c * 170, 130 + r * 28), x, fontsize=12)
    elif kind == "small":
        p.insert_textbox((60, 60, 552, 740), (BODY + "\n\n") * 3, fontsize=7.5, fontname="helv")
    else:
        p.insert_text((60, 90), "Warehouse Letter", fontsize=24, fontname="hebo"); p.insert_textbox((60, 120, 552, 740), BODY, fontsize=12, fontname="tiro")
    return d
def pic(d, dpi=200): return Image.open(io.BytesIO(d[0].get_pixmap(dpi=dpi).tobytes("png"))).convert("L")
def shade(im, lo): g = Image.linear_gradient("L").resize(im.size).point(lambda v: lo + v * (255 - lo) // 255); return ImageChops.multiply(im, g)
def noise(im, n=40): return Image.blend(im, Image.effect_noise(im.size, n), .22)
KINDS = {"straight": lambda: pic(base()), "tilt3": lambda: pic(base()).rotate(3, Image.BICUBIC, True, fillcolor=255), "tilt-8": lambda: pic(base()).rotate(-8, Image.BICUBIC, True, fillcolor=255),
         "side90": lambda: pic(base()).transpose(Image.ROTATE_90), "side270": lambda: pic(base()).transpose(Image.ROTATE_270), "upside": lambda: pic(base()).transpose(Image.ROTATE_180),
         "faint": lambda: pic(base()).point(lambda v: 205 + v * 50 // 255), "noisy": lambda: noise(pic(base()), 90), "photo": lambda: shade(pic(base()).rotate(2, Image.BICUBIC, True, fillcolor=235), 70).filter(ImageFilter.GaussianBlur(.8)),
         "low": lambda: pic(base(), 96), "small": lambda: pic(base("small"), 200), "columns": lambda: pic(base("columns")), "table": lambda: pic(base("table")), "side-tilt": lambda: pic(base()).rotate(92.5, Image.BICUBIC, True, fillcolor=255)}
def truth(kind): return base(kind if kind in ("small", "columns", "table") else "page")[0].get_text().split()
def make(kind, rot=0):
    f = os.path.join(T, kind + ("_r%d" % rot if rot else "") + ".pdf"); im = KINDS[kind](); b = io.BytesIO(); im.save(b, "JPEG", quality=80)
    d = fitz.open(); w, h = (792, 612) if im.width > im.height else (612, 792); p = d.new_page(width=w, height=h); p.insert_image(p.rect, stream=b.getvalue()); rot and p.set_rotation(rot); d.save(f); return f
def score(want, got):
    """How many of the words came out exactly right (each counted once)."""
    clean = lambda ws: [w.strip(".,;:").lower() for w in ws]; g = clean(got); n = 0
    for w in clean(want):
        if w in g: g.remove(w); n += 1
    return 100 * n // len(want)

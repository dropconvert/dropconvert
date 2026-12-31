"""The name at the top left on every page: what it says, that it fits, and that its menu still works."""
from look import *
from PIL import Image
WANT = ["pdfconvert", "pngconvert", "docxconvert", "txtconvert"] + ["dropconvert"] * 5 + ["pdfconvert"]; ims = []
for own in (False, True):
    with Look(name="name%d" % own, size=(1190, 860), settings={"app_colors": own, "theme": "dark" if own else "light"}) as d:
        for i, w in enumerate(WANT):
            d.js("UI.links[%d].click();return 1" % i); d.settle(200); got = d.js("UI.word.textContent"); r = d.js("const a=UI.word.getBoundingClientRect(),b=UI.brand.lastElementChild.getBoundingClientRect();return [a.right,b.left,UI.word.scrollWidth-UI.word.clientWidth]")
            d.ok("%s: %s" % (d.js("UI.links[%d].textContent" % i), w), got == w and d.js("getComputedStyle(UI.word).fontSize") == "24px" and r[1] - r[0] >= 4 and r[2] <= 1 and r[0] <= r[1], (got, r)); d.mouse("mouseMoved", 700, 500)
            if i in (0, 4, 7): ims.append(Image.open(d.shot("name")).convert("RGB").crop((0, 0, 250, 80)))
        d.js("UI.links[4].click();return 1"); d.settle(150); d.click(".brand"); d.settle(200); d.ok("its menu opens, nothing ticked", d.js("!!popNow&&!document.querySelector('.brandrow.on')")); d.click(".brandrow:nth-child(1)"); d.settle(300); d.ok("and picking one goes there", d.js("UI.word.textContent") != "dropconvert", d.js("[S.action,UI.word.textContent]"))
        print("name fails", d.fails)
S = Image.new("RGB", (770, 170), "#888"); [S.paste(m, (k % 3 * 260, k // 3 * 88)) for k, m in enumerate(ims)]; S.resize((1540, 340), Image.LANCZOS).save(OUT + "/names.png")

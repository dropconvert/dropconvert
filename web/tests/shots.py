"""Pictures of the real page, light and dark (screenshots/), and: does anything stick out on a 320-wide phone?"""
import sys
from drive import *
HERE = os.path.dirname(os.path.abspath(__file__)); from sheets import sheet, Image
OUT = os.path.join(WEB, "screenshots"); os.makedirs(OUT, exist_ok=True); S = lambda *n: [os.path.join(HERE, "samples", x) for x in n]
def go(dark, size, tmp):
    fs = []
    with Phone(u, size) as p:
        p.js("keep.set('look','%s');look();return 1" % ("dark" if dark else "light"))
        def snap(n):
            time.sleep(.35); wide = p.js("return [...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1&&!e.closest('svg')).map(e=>e.tagName+'.'+e.className+' '+e.textContent.slice(0,30))"); cut = p.js("return [...document.querySelectorAll('button,.seg button,h2,.note')].filter(e=>e.scrollWidth>e.clientWidth+1&&!e.matches('.x')).map(e=>e.textContent.slice(0,40))")
            if wide or cut: print("STICKS OUT", size, n, wide[:4], cut[:4])
            fs.append(p.shot(os.path.join(tmp, "%s%d%d.png" % (n, dark, size[0]))))
        def tool(name, files, cond): p.go(u); p.tap("text=" + name); p.js("HTMLInputElement.prototype.click=function(){};return 1"); p.tap(".drop"); p.files("#pick", S(*files)); p.wait(cond)
        p.go(u); snap("home"); p.tap("text=Merge"); snap("choose"); p.go(u)
        tool("Photos to PDF", ["Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg"], "document.querySelectorAll('.file img').length==3"); snap("photos")
        tool("Merge", ["Garden report.pdf", "Travel notes.pdf"], "document.querySelectorAll('.file img').length==2"); snap("merge")
        tool("Split", ["Garden report.pdf"], "document.querySelectorAll('.page img').length>=6"); p.tap(".page:nth-child(2)"); p.tap(".page:nth-child(3)"); p.js("scrollTo(0,0);return 1"); snap("split")
        tool("Convert images", ["Garden report.pdf"], "document.querySelectorAll('.page img').length>=3"); snap("images")
        tool("View/Edit PDF", ["Rental agreement.pdf"], "TOOLS.edit.s.doc&&document.querySelector('.leaf img')"); p.tap(".vtabs button:nth-child(5)"); time.sleep(.3); x, y, w = p.at(".pad")[2:5]; k = w / 354
        for st in ([(60, 130), (72, 70), (88, 38), (92, 70), (84, 128), (108, 104), (124, 84), (128, 122), (152, 90), (160, 124), (184, 98)], [(192, 122), (214, 60), (232, 42), (226, 90), (216, 128), (244, 98), (262, 118), (310, 88)]): p.drag([(x + a * k, y + b) for a, b in st])
        snap("pad"); p.tap("text=Use it"); p.wait("document.querySelector('.mk.sign')"); m = "const m=TOOLS.edit.s.marks[0];m.x=78;m.y=640-m.h+4;TOOLS.edit.all();return 1"; p.js(m); snap("sign")
        tool("Video & GIF", ["Beach clip.mp4"], "document.querySelector('.clip video')"); snap("video"); p.tap(".go"); p.wait("document.querySelector('.done h2')", 40); snap("done")
        if p.errors: print(p.errors)
    return fs
if __name__ == "__main__":
    srv = serve(); u = "http://127.0.0.1:%d/" % srv.server_port; tmp = tempfile.mkdtemp(); got = {}
    ts = [threading.Thread(target=lambda d=d, z=z: got.__setitem__((d, z[0]), go(d, z, tmp))) for d, z in ((0, (390, 844)), (1, (390, 844)), (0, (320, 640)))]; [t.start() for t in ts]; [t.join() for t in ts]
    H = ["Start", "Choosing", "Photos to PDF", "Merge", "Split", "Convert images", "Draw it", "View/Edit PDF", "Video & GIF", "Finished"]
    for d, n in ((0, "light"), (1, "dark")): sheet(got[d, 390], H, os.path.join(OUT, n + ".png"), 5)
    os.makedirs(os.path.join(WEB, "work"), exist_ok=True); a = [Image.open(f).convert("RGB").resize((320, 640)) for f in got[0, 320]]; im = Image.new("RGB", (5 * 330, 2 * 650)); [im.paste(x, (i % 5 * 330, i // 5 * 650)) for i, x in enumerate(a)]; im.save(os.path.join(WEB, "work", "narrow.png")); shutil.rmtree(tmp)

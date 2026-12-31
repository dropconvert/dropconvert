"""Pictures of the computer layout, sharp enough to zoom in on: screenshots/desk_*.png"""
from drive import *
HERE = os.path.dirname(os.path.abspath(__file__)); S = lambda *n: [os.path.join(HERE, "samples", x) for x in n]; OUT = os.path.join(WEB, "screenshots"); os.makedirs(OUT, exist_ok=True); s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
with Phone(u, (1280, 800), 2, "windows") as p:
    def tool(k, files, cond, look="light"): p.js("keep.set('look','%s');return 1" % look); p.go(u); p.js("HTMLInputElement.prototype.click=function(){};history.pushState({at:'%s'},'');show();return 1" % k); files and (p.tap(".drop"), p.files("#pick", S(*files)), p.wait(cond))
    shot = lambda n: (time.sleep(.4), p.cmd("Input.dispatchMouseEvent", type="mouseMoved", x=5, y=795), p.shot(os.path.join(OUT, "desk_%s.png" % n)))
    tool("photos", None, None); shot("1_start"); tool("photos", None, None, "dark"); shot("2_start_dark")
    tool("photos", ["Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg"], "document.querySelectorAll('.file img').length==3"); shot("3_photos")
    tool("split", ["Garden report.pdf"], "document.querySelectorAll('.page img').length>=6", "dark"); p.tap(".page:nth-child(2)"); p.tap(".page:nth-child(3)"); shot("4_split_dark")
    tool("edit", ["Rental agreement.pdf"], "TOOLS.edit.s.doc&&document.querySelector('.leaf img')"); p.js("document.querySelectorAll('.g2 .btn')[5].click();return 1"); time.sleep(.4); x, y = p.at(".pad")[2:4]
    for st in ([(60, 130), (72, 70), (88, 38), (92, 70), (84, 128), (108, 104), (124, 84), (128, 122), (152, 90), (160, 124), (184, 98)], [(192, 122), (214, 60), (232, 42), (226, 90), (216, 128), (244, 98), (262, 118), (310, 88)]): p.drag([(x + a, y + b) for a, b in st])
    p.tap("text=Use it"); p.wait("document.querySelector('.mk.sign')"); p.js("const T=TOOLS.edit,m=T.s.marks[0];m.x=78;m.y=640-m.h+4;T.all();T.box.scrollTop=9999;return 1"); shot("5_edit"); print(p.errors)

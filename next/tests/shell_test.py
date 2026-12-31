"""The window itself: hiding to the tray, the drop panel, coming back, files handed over by a
second start, the right-click ways in, printing, moving and maximizing."""
from look import *
import pymupdf as fitz
part = sys.argv[1]; T = os.path.join(OUT, "shell_" + part); shutil.rmtree(T, ignore_errors=True); os.makedirs(T)
A = shutil.copy(D + "Garden planner.pdf", os.path.join(T, "Garden.pdf")); P = shutil.copy(D + "Sunset hills.jpg", os.path.join(T, "Sunset.jpg"))
u = ctypes.windll.user32
def page(d, name):  # another page of the same app (the tray's panel)
    for _ in range(60):
        for t in json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % d.port)):
            if name in t["url"]:
                w = Drive.__new__(Drive); w.ws, w.n, w.errors, w.fails, w.port = WS(t["webSocketDebuggerUrl"]), 0, [], 0, d.port; w.cmd("Runtime.enable"); return w
        time.sleep(.05)
if part == "tray":
    with Look(name="tray", settings={"tray": True, "tray_told": True}) as d:
        h = d.hwnd(); d.ok("shown", u.IsWindowVisible(h)); d.click("#ctl .x"); d.settle(200); d.ok("X hides it", not u.IsWindowVisible(h) and d.p.poll() is None, (u.IsWindowVisible(h), d.p.poll(), d.said()))
        d.js("post({tray:1}); return 1"); w = page(d, "tray.html"); d.ok("panel opens", bool(w)); w.settle(200)
        r = w.cmd("Page.captureScreenshot", format="png"); open(os.path.join(OUT, "tray.png"), "wb").write(base64.b64decode(r["data"]))
        
        try:
            w.drop([P], (150, 120))
        except (EOFError, OSError):
            pass  # (it closes as soon as it has the file)
        d.wait("S.quick && S.quick.file", 5); d.ok("dropped there: Quick Convert opens with it", d.js("S.quick && S.quick.file && S.quick.file.name") == "Sunset.jpg", str(d.js("[S.quick,S.files,S.action]")) + d.said()); d.ok("and the window's back", u.IsWindowVisible(h))
        d.js("post({tray:1}); return 1"); w = page(d, "tray.html"); w.settle(200)
        try:
            w.click(".off")
        except (EOFError, OSError):
            pass
        time.sleep(1.2); d.ok("Quit really quits", d.p.poll() is not None)
        print("tray fails", d.fails)
if part == "ways":
    for args, check, what in (([A], "S.docs.length==1 && S.action==F.view", "a PDF opens in the viewer"), ([P], "S.files.length==1", "a picture is listed"), (["--convert", A], "S.files.length==1 && S.action!=F.view", "right-click, More options"), (["--to", "PNG", P], "S.quick && S.quick.saved", "right-click, to PNG")):
        with Look(args=args, name="ways") as d:
            d.ok(what, d.wait(check, 8), d.js("[S.action,S.files,S.quick]")); d.shot("way_" + str(len(what)))
    print("made", os.path.exists(os.path.join(T, "Sunset.png")))
if part == "frame":
    with Look(name="frame") as d:
        h = d.hwnd(); R = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(R)); a = (R.left, R.top, R.right, R.bottom)
        d.click('#ctl [data-w="max"]'); d.settle(300); d.ok("maximize", u.IsZoomed(h) and d.js("document.body.classList.contains('big')")); d.look("frame_max"); d.click('#ctl [data-w="max"]'); d.settle(300); u.GetWindowRect(h, ctypes.byref(R)); d.ok("and back", (R.left, R.top, R.right, R.bottom) == a, (a, (R.left, R.top, R.right, R.bottom)))
        d.click('#ctl [data-w="min"]'); d.settle(200); d.ok("minimize", u.IsIconic(h)); u.ShowWindow(h, 9); d.mouse("mouseMoved", *d.at("#ctl .x")[:2]); d.settle(200); d.ok("X goes red", d.js("getComputedStyle(document.querySelector('#ctl .x')).backgroundColor") == "rgb(232, 17, 35)"); d.shot("frame_x")
        d.js("UI.links[9].click();return 1"); d.drop([A]); d.settle(400); d.js("window.SAID=[];hear('printed',m=>SAID.push(m));await vcall('print','Choose','1-2',0,{printer:'Microsoft Print to PDF',copies:1,color:true,both:false,fit:true},%s);return 1" % json.dumps(os.path.join(T, "printed.pdf"))); d.ok("printed", d.wait("SAID.length", 30) and d.js("SAID[0].err") == "", d.js("SAID")); time.sleep(1); d.ok("two pages on paper", fitz.open(os.path.join(T, "printed.pdf")).page_count == 2)
        print("frame fails", d.fails)

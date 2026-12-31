"""Quit from the tray panel: a tucked-away window never flashes up; one with unsaved changes comes up to ask."""
from look import *
import threading
def page(d, name):
    for _ in range(80):
        for t in json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % d.port)):
            if name in t["url"]: w = Drive.__new__(Drive); w.ws, w.n, w.errors, w.fails, w.port = WS(t["webSocketDebuggerUrl"]), 0, [], 0, d.port; w.cmd("Runtime.enable"); return w
        time.sleep(.05)
u = ctypes.windll.user32
def go(name, dirty, hidden):
    with Look(name="quit" + name, settings={"tray": True, "tray_told": True}) as d:
        h = d.hwnd()
        if dirty: d.js("UI.links[9].click();return 1"); d.drop([D + "Garden planner.pdf"]); d.wait("pane()&&pane().sheets.size", 8); d.settle(400); d.click("text=Rotate"); d.wait("curDoc().dirty", 4)
        if hidden: u.PostMessageW(h, 0x10, 0, 0); time.sleep(.6); d.ok(name + ": tucked away", not u.IsWindowVisible(h))
        d.js("post({tray:1}); return 1"); w = page(d, "tray.html"); w.settle(250)
        seen = []; t0 = time.perf_counter(); stop = []
        def watch():
            while not stop: seen.append((time.perf_counter() - t0, bool(u.IsWindowVisible(h)))); time.sleep(.002)
        t = threading.Thread(target=watch); t.start()
        try: w.click(".off")
        except (EOFError, OSError): pass  # (the panel goes with the app)
        end = time.time() + 4
        while time.time() < end and d.p.poll() is None: time.sleep(.02)
        took = time.perf_counter() - t0; stop.append(1); t.join(); up = [a for a, v in seen if v]
        if dirty: d.ok(name + ": came up to ask", d.p.poll() is None and u.IsWindowVisible(h) and d.js("modals.length") == 1); d.p.kill()
        else: d.ok(name + ": closed (%.2f s)" % took, d.p.poll() is not None); d.ok(name + ": never flashed" if hidden else name + ": gone at once (%.0f ms)" % (1000 * (up[-1] if up else 0)), not up if hidden else bool(up) and up[-1] < .4, up[:3])
        return d.fails
print("quit fails", go("hidden", 0, 1) + go("open", 0, 0) + go("unsaved", 1, 1))

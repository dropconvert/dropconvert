"""Someone who was here before gets the new version at once, not at the visit after; and work that was started is never thrown away. python update_test.py"""
import http.server, threading
from drive import *
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); mark = [1]; bad = 0
class H(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".wasm": "application/wasm", ".webmanifest": "application/manifest+json"}
    def translate_path(self, p): self.directory = W; return super().translate_path(p)
    def do_GET(self):
        f = self.path.split("?")[0]
        if f not in ("/sw.js", "/app.js"): return super().do_GET()
        b = open(W + f, encoding="utf-8").read(); b = (b.replace('const V = "dropconvert-web-', 'const V = "dropconvert-web-t%d-' % mark[0]) if f == "/sw.js" else b + "\nwindow.MARK=%d;" % mark[0]).encode()
        self.send_response(200); self.send_header("Content-Type", "text/javascript"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def end_headers(self): self.send_header("Cache-Control", "max-age=600"); super().end_headers()  # (as GitHub's pages do)
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); U = "http://127.0.0.1:%d/" % srv.server_port
def ok(what, good, more=""):
    global bad; bad += not good; print("ok   " if good else "FAIL ", what, "" if good else more)
M = lambda p: p.js("return window.MARK"); F = os.path.join(W, "tests", "samples", "Garden report.pdf")
def comes(p, n, secs=12):
    end = time.time() + secs
    while time.time() < end:
        try:
            if M(p) == n and p.js("return document.readyState") == "complete": return True
        except RuntimeError: pass
        time.sleep(.1)
    return False
for os_, size in (("iphone", (390, 844)), ("windows", (1440, 860))):
    mark[0] = 1
    with Phone(U, size, 1, os_) as p:
        p.js("window.stay=1;saveOffline();return 1"); p.wait("navigator.serviceWorker.controller&&ready", 30); time.sleep(1); ok(os_ + ": the first visit isn't loaded twice", p.js("return window.stay") == 1)
        mark[0] = 2; p.go(U); t = time.time(); ok(os_ + ": back after an update, the new one comes by itself", comes(p, 2), M(p)); print("      after %.1f s" % (time.time() - t)); time.sleep(1.5); p.js("window.stay=2;return 1"); time.sleep(2.5); ok(os_ + ": and it's loaded only once more", p.js("return window.stay") == 2)
        p.js("history.pushState({at:'edit'},'');show();return 1"); mark[0] = 3; p.js("navigator.serviceWorker.getRegistration().then(r=>r.update());return 1"); ok(os_ + ": in an empty tool: the new one, and the same tool", comes(p, 3) and p.js("return at") == "edit", (M(p), p.js("return at")))
        p.wait("document.querySelector('.drop')"); p.js("HTMLInputElement.prototype.click=function(){};return 1"); p.tap(".drop"); p.files("#pick", [F]); p.wait("TOOLS.edit.s.doc&&document.querySelector('.leaf img')", 40); mark[0] = 4; p.js("await (await navigator.serviceWorker.getRegistration()).update();return 1"); time.sleep(5); ok(os_ + ": a PDF that's open is left alone", M(p) == 3 and p.js("return !!TOOLS.edit.s.doc"), M(p)); ok(os_ + ": no errors", not p.errors, p.errors)
print("update fails", bad)

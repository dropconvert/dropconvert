"""Drives the page in a hidden Chrome with a throwaway profile (never your own), at phone size.
Also a small server for localhost."""
import base64, functools, http.server, json, os, random, shutil, socket, struct, subprocess, sys, tempfile, threading, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Throwaway files (Chrome's profile, made-up videos) go beside the project, not on the system drive (the owner's ask).
TMP = os.path.join(os.path.dirname(WEB), "work", "tmp"); os.makedirs(TMP, exist_ok=True); tempfile.tempdir = TMP; os.environ["TMP"] = os.environ["TEMP"] = TMP
for _f in os.scandir(TMP):  # (what earlier tests left there)
    if _f.is_dir() and _f.name.startswith("dc-") and time.time() - _f.stat().st_mtime > 3600: shutil.rmtree(_f.path, ignore_errors=True)
CHROME = next(p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe") if os.path.exists(p))

class H(http.server.SimpleHTTPRequestHandler):
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map, **{".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm", ".webmanifest": "application/manifest+json"})
    def log_message(self, *a): pass
    def translate_path(self, path):  # (as GitHub does: /merge is merge.html)
        p = super().translate_path(path); return p + ".html" if not os.path.exists(p) and os.path.isfile(p + ".html") else p

class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # (Python's own 5 turns some files away when the page and its offline copy load together)

def serve(port=0):
    s = Server(("127.0.0.1", port), functools.partial(H, directory=WEB)); s.daemon_threads = True; s.handle_error = lambda *a: None  # (a browser that hangs up early is no fault)
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s

class WS:
    def __init__(self, url):
        host, path = url[5:].split("/", 1); h, p = host.split(":"); self.s = socket.create_connection((h, int(p)), 10); self.s.settimeout(90)
        self.s.sendall(("GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, host, base64.b64encode(os.urandom(16)).decode())).encode())
        self.buf = b""
        while b"\r\n\r\n" not in self.buf: self.buf += self.s.recv(4096)
        self.buf = self.buf.split(b"\r\n\r\n", 1)[1]
    def _read(self, n):
        while len(self.buf) < n:
            d = self.s.recv(1 << 20)
            if not d: raise EOFError
            self.buf += d
        out, self.buf = self.buf[:n], self.buf[n:]; return out
    def send(self, text):
        b, m = text.encode(), os.urandom(4); n = len(b)
        head = struct.pack("!BB", 0x81, 0x80 | n) if n < 126 else struct.pack("!BBH", 0x81, 0xFE, n) if n < 65536 else struct.pack("!BBQ", 0x81, 0xFF, n)
        self.s.sendall(head + m + (int.from_bytes(b, "big") ^ int.from_bytes((m * (n // 4 + 1))[:n], "big")).to_bytes(n, "big"))
    def recv(self):
        out = b""
        while True:
            a, b = self._read(2); n = b & 127
            if n == 126: n = struct.unpack("!H", self._read(2))[0]
            elif n == 127: n = struct.unpack("!Q", self._read(8))[0]
            out += self._read(n)
            if a & 128: return out.decode("utf-8", "replace")

UA = {"android": ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36", "Linux armv81"), "windows": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36", "Win32"),
      "linux": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36", "Linux x86_64"), "unknown": ("Mozilla/5.0 (Something Else) Browser/1.0", "Other"),
      "iphone": ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1", "iPhone"), "ipad": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15", "MacIntel"),
      "mac": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36", "MacIntel")}

def tie(p):
    """Windows closes this browser by itself if the test is stopped halfway, so none are left running."""
    import ctypes; from ctypes import wintypes as w; k = ctypes.WinDLL("kernel32", use_last_error=True); k.CreateJobObjectW.restype = w.HANDLE; info = (ctypes.c_byte * 144)(); ctypes.c_uint32.from_buffer(info, 16).value = 0x2000
    job = w.HANDLE(k.CreateJobObjectW(None, None)); k.SetInformationJobObject(job, 9, ctypes.byref(info), 144); k.AssignProcessToJobObject(job, w.HANDLE(int(p._handle))); return job

class Phone:  # android, iphone and ipad have a touch screen; windows, mac, linux and unknown a mouse
    def __init__(self, url="about:blank", size=(390, 844), scale=2.5, os_="android"):
        self.touch = os_ in ("android", "iphone", "ipad")
        self.dir = tempfile.mkdtemp(prefix="dc-web-"); port = random.randint(20000, 40000); self.n, self.errors, self.asked = 0, [], []; self.dialogs = []
        self.p = subprocess.Popen([CHROME, "--headless=new", "--remote-debugging-port=%d" % port, "--remote-allow-origins=*", "--user-data-dir=" + self.dir, "--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-background-networking", "--disable-lcd-text", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); self.job = tie(self.p)
        self.ws = None; end = time.time() + 45
        while not self.ws and time.time() < end:
            try: self.ws = WS(next(t for t in json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % port, timeout=1)) if t["type"] == "page")["webSocketDebuggerUrl"])
            except (OSError, StopIteration): time.sleep(.1)
        for c in ("Runtime", "Page", "Network", "DOM"): self.cmd(c + ".enable")
        self.cmd("Emulation.setDeviceMetricsOverride", width=size[0], height=size[1], deviceScaleFactor=scale, mobile=self.touch); self.scale = scale; self.cmd("Emulation.setUserAgentOverride", userAgent=UA[os_][0], platform=UA[os_][1]); self.touch and self.cmd("Emulation.setTouchEmulationEnabled", enabled=True, maxTouchPoints=5)
        if url != "about:blank": self.go(url)
    def __enter__(self): return self
    def __exit__(self, *a):
        try: self.ws.send(json.dumps({"id": 0, "method": "Browser.close"})); self.p.wait(5)
        except Exception: self.p.kill()
        for _ in range(20):
            shutil.rmtree(self.dir, ignore_errors=True)
            if not os.path.exists(self.dir): break
            time.sleep(.1)
        for e in self.errors: print("PAGE ERROR", e)
    def cmd(self, m, **p):
        self.n += 1; n = self.n; self.ws.send(json.dumps({"id": n, "method": m, "params": p}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == n:
                if "error" in r: raise RuntimeError(m + ": " + str(r["error"]))
                return r["result"]
            k = r.get("method")
            if k == "Page.javascriptDialogOpening": self.dialogs.append(r["params"]["type"]); self.n += 1; self.ws.send(json.dumps({"id": self.n, "method": "Page.handleJavaScriptDialog", "params": {"accept": True}}))  # ("Leave site?": yes, but it's noted)
            if k == "Runtime.exceptionThrown": e = r["params"]["exceptionDetails"]; self.errors.append((e.get("exception", {}).get("description") or e.get("text"))[:600])
            elif k == "Runtime.consoleAPICalled" and r["params"]["type"] == "error": self.errors.append(" ".join(str(a.get("value", a.get("description"))) for a in r["params"]["args"])[:600])
            elif k == "Network.requestWillBeSent": self.asked.append((r["params"]["request"]["method"], r["params"]["request"]["url"]))
    def js(self, code):
        r = self.cmd("Runtime.evaluate", expression="(async()=>{%s})()" % (code if "return" in code else "return (%s)" % code), awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r: raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", str(r))[:800])
        return r["result"].get("value")
    def wait(self, cond, secs=20):
        end = time.time() + secs
        while time.time() < end:
            if self.js("return !!(%s)" % cond): return True
            time.sleep(.05)
        raise RuntimeError("waited for " + cond + " | " + str(self.js("return JSON.stringify([document.readyState,document.body&&document.body.innerText,!!navigator.serviceWorker.controller,performance.getEntriesByType(\"resource\").map(e=>[e.name.slice(-20),e.workerStart|0,e.responseEnd|0])])"))[:900])
    def go(self, url): self.js("window.__old=1;return 1"); self.cmd("Page.navigate", url=url); time.sleep(.1); self.wait("!window.__old && document.readyState=='complete'"); self.js("await document.fonts.ready; return 1")
    def at(self, q):
        r = self.js("""const q=%s,t=q.startsWith('text=')?q.slice(5):null,ok=e=>e.getBoundingClientRect().width>0;
          const e=t?[...document.querySelectorAll('button,span,b,h1,h2,label')].filter(ok).filter(e=>e.textContent.trim()===t)[0]:[...document.querySelectorAll(q)].filter(ok)[0];
          if(!e)return null;e.scrollIntoView({block:'center'});const b=e.getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2,b.x,b.y,b.width,b.height]""" % json.dumps(q))
        if not r: raise RuntimeError("can't see " + q)
        return r
    def tap(self, q):
        x, y = (self.at(q) if isinstance(q, str) else q)[:2]
        if not self.touch: return self.drag([(x, y)])
        self.cmd("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}]); self.cmd("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[]); time.sleep(.12)
    def size(self, w, h): self.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=self.scale, mobile=self.touch); time.sleep(.25)
    def drop(self, paths, x=600, y=400):
        data = {"items": [], "files": [os.path.abspath(q) for q in paths], "dragOperationsMask": 1}
        for k in ("dragEnter", "dragOver", "drop"): self.cmd("Input.dispatchDragEvent", type=k, x=x, y=y, data=data)
    def drag(self, pts):
        if not self.touch:
            m = lambda t, q, **k: self.cmd("Input.dispatchMouseEvent", type=t, x=q[0], y=q[1], **k); m("mouseMoved", pts[0]); m("mousePressed", pts[0], button="left", clickCount=1, buttons=1)
            for q in pts[1:]: time.sleep(.02); m("mouseMoved", q, button="left", buttons=1)
            m("mouseReleased", pts[-1], button="left", clickCount=1); time.sleep(.12); return
        f = lambda t, p: self.cmd("Input.dispatchTouchEvent", type=t, touchPoints=[{"x": p[0], "y": p[1]}] if p else [])
        f("touchStart", pts[0]); [(time.sleep(.05), f("touchMove", p)) for p in pts[1:]]; f("touchEnd", None); time.sleep(.12)
    def files(self, q, paths):
        o = self.cmd("Runtime.evaluate", expression="document.querySelector(%s)" % json.dumps(q))["result"]["objectId"]; self.cmd("DOM.setFileInputFiles", files=[os.path.abspath(p) for p in paths], objectId=o)
    def shot(self, path):
        time.sleep(.2)
        with open(path, "wb") as f: f.write(base64.b64decode(self.cmd("Page.captureScreenshot", format="png")["data"]))
        return path

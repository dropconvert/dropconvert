"""Drives the new app the way a person does: real clicks, keys and dropped files, sent to its
own page (DevTools protocol), and pictures of that page only, never of the screen.

    with Drive(size=(1500, 940)) as d:
        d.click("text=To images"); d.shot("name")
"""
import base64, ctypes, json, os, random, shutil, socket, struct, subprocess, sys, time, urllib.request
from ctypes import wintypes
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
NEXT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(NEXT)
OUT = os.path.join(ROOT, "work", "tests", "next")
os.makedirs(OUT, exist_ok=True)


def left_screen():
    """The top-left of the leftmost screen (where test windows go)."""
    got = []
    P = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(wintypes.RECT), ctypes.c_void_p)
    ctypes.windll.user32.EnumDisplayMonitors(None, None, P(lambda a, b, r, c: got.append((r[0].left, r[0].top, r[0].right, r[0].bottom)) or 1), 0)
    return min(got)


class WS:
    def __init__(self, url):
        host, path = url[5:].split("/", 1)
        h, p = host.split(":")
        self.s = socket.create_connection((h, int(p)), 10)
        self.s.sendall(("GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, host, base64.b64encode(os.urandom(16)).decode())).encode())
        self.buf = b""
        while b"\r\n\r\n" not in self.buf:
            self.buf += self.s.recv(4096)
        self.buf = self.buf.split(b"\r\n\r\n", 1)[1]

    def _read(self, n):
        while len(self.buf) < n:
            d = self.s.recv(1 << 20)
            if not d:
                raise EOFError
            self.buf += d
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, text):
        b, m = text.encode(), os.urandom(4)
        n = len(b)
        head = struct.pack("!BB", 0x81, 0x80 | n) if n < 126 else struct.pack("!BBH", 0x81, 0xFE, n) if n < 65536 else struct.pack("!BBQ", 0x81, 0xFF, n)
        k = (m * (n // 4 + 1))[:n]
        self.s.sendall(head + m + (int.from_bytes(b, "big") ^ int.from_bytes(k, "big")).to_bytes(n, "big"))

    def recv(self):
        out = b""
        while True:
            a, b = self._read(2)
            n = b & 127
            if n == 126:
                n = struct.unpack("!H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack("!Q", self._read(8))[0]
            out += self._read(n)
            if a & 128:
                return out.decode("utf-8", "replace")


class Drive:
    def __init__(self, args=(), size=(1500, 940), settings=None, keep=False, name="t", cmd=None):
        self.keep = keep
        self.port = random.randint(20000, 40000)
        self.dir = os.path.join(OUT, "set_" + name + ("" if keep else "_%d" % os.getpid()))
        if not keep:
            shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(self.dir, exist_ok=True)
        self.settings = os.path.join(self.dir, "settings.json")
        x, y, _, _ = left_screen()
        if not keep:
            with open(self.settings, "w") as f:
                json.dump(dict({"theme": "light", "tray": False, "check_updates": False, "win": [x + 20, y + 20, size[0], size[1], False]}, **(settings or {})), f)
        env = dict(os.environ, PDFCONVERT_SETTINGS=self.settings, PDFCONVERT_AT="%d,%d" % (x + 20, y + 20),
                   WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--remote-debugging-port=%d --remote-allow-origins=* --disable-features=CalculateNativeWinOcclusion" % self.port,
                   PYTHONIOENCODING="utf-8", PDFCONVERT_PICK=os.path.join(self.dir, "pick.json"))
        self.pick(None)
        self.log = open(os.path.join(self.dir, "log.txt"), "w+", encoding="utf-8", errors="replace")
        self.t0 = time.perf_counter()
        self.p = subprocess.Popen((cmd or [sys.executable, os.path.join(NEXT, "main.py")]) + list(args), env=env, stdout=self.log, stderr=self.log, cwd=ROOT)
        self.n, self.fails, self.ws, self.errors = 0, 0, None, []
        end = time.time() + 20
        while time.time() < end and not self.ws:
            try:
                for t in json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % self.port, timeout=1)):
                    if t["type"] == "page" and "index.html" in t["url"]:
                        self.ws = WS(t["webSocketDebuggerUrl"])
            except OSError:
                time.sleep(.05)
            if self.p.poll() is not None:
                raise SystemExit("the app stopped: " + self.said())
        if not self.ws:
            raise SystemExit("no page: " + self.said())
        self.cmd("Runtime.enable"); self.cmd("Page.enable")
        self.wait("typeof UI!=='undefined' && UI.main && S.T && S.files", 15)
        self.settle(350)  # (the engine takes no clicks until it has painted once)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.stop()

    def said(self):
        self.log.flush(); self.log.seek(0)
        return self.log.read()[-3000:]

    def cmd(self, m, **p):
        self.n += 1
        n = self.n
        self.ws.send(json.dumps({"id": n, "method": m, "params": p}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == n:
                if "error" in r:
                    raise RuntimeError(m + ": " + str(r["error"]))
                return r["result"]
            if r.get("method") == "Runtime.exceptionThrown":
                e = r["params"]["exceptionDetails"]
                self.errors.append((e.get("exception", {}).get("description") or e.get("text"))[:600])
            elif r.get("method") == "Runtime.consoleAPICalled" and r["params"]["type"] == "error":
                self.errors.append(" ".join(str(a.get("value", a.get("description"))) for a in r["params"]["args"])[:900])

    def js(self, code):
        r = self.cmd("Runtime.evaluate", expression="(async()=>{%s})()" % (code if "return" in code or ";" in code else "return (%s)" % code), awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", str(r))[:800])
        return r["result"].get("value")

    def wait(self, cond, secs=6):
        end = time.time() + secs
        while time.time() < end:
            if self.js("return !!(%s)" % cond):
                return True
            time.sleep(.04)
        return False

    def settle(self, ms=160):
        self.js("await new Promise(ok=>setTimeout(ok,%d)); await new Promise(ok=>{setTimeout(ok,300);requestAnimationFrame(()=>requestAnimationFrame(ok))}); return 1" % ms)

    FIND = """const q=%s,t=q.startsWith('text=')?q.slice(5):null,vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!='hidden'};
      const top=document.querySelector('#layer .pop')||[...document.querySelectorAll('#layer .modal')].pop();const root=top||document;
      const find=r=>t?[...r.querySelectorAll('button,a,.item,.rec,.brandrow,.tab,.chip,.fld,label,.file,.signt,.prn,span,b,h2,div')].filter(vis).filter(e=>e.textContent.trim()===t).sort((a,b)=>(b.matches('button,a,.item,.rec,.chip')-a.matches('button,a,.item,.rec,.chip')))[0]:[...r.querySelectorAll(q)].filter(vis)[0];
      let e=find(root)||find(document);if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2,b.x,b.y,b.width,b.height]"""

    def at(self, what):
        if not isinstance(what, str):
            return what
        r = self.js(self.FIND % json.dumps(what))
        if not r:
            raise RuntimeError("can't see " + what)
        return r

    def mouse(self, kind, x, y, **k):
        self.cmd("Input.dispatchMouseEvent", type=kind, x=x, y=y, **k)

    def click(self, what, n=1, mods=0, button="left"):
        x, y = self.at(what)[:2]
        self.mouse("mouseMoved", x, y)
        for k in range(1, n + 1):
            self.mouse("mousePressed", x, y, button=button, clickCount=k, modifiers=mods, buttons=1)
            self.mouse("mouseReleased", x, y, button=button, clickCount=k, modifiers=mods)
        self.settle(90)

    def drag(self, a, b, steps=12, mods=0):
        a, b = self.at(a), self.at(b)
        self.mouse("mouseMoved", a[0], a[1])
        self.mouse("mousePressed", a[0], a[1], button="left", clickCount=1, buttons=1, modifiers=mods)
        for k in range(1, steps + 1):
            self.mouse("mouseMoved", a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps, button="left", buttons=1, modifiers=mods)
        self.mouse("mouseReleased", b[0], b[1], button="left", clickCount=1, modifiers=mods)
        self.settle(120)

    def key(self, key, mods=0, code=None, vk=None):
        vks = {"Enter": 13, "Escape": 27, "Delete": 46, "Tab": 9, "ArrowDown": 40, "ArrowUp": 38, "ArrowLeft": 37, "ArrowRight": 39, "End": 35, "Home": 36, "PageDown": 34, "PageUp": 33, "F3": 114, "Backspace": 8, "Alt": 18}
        v = vk or vks.get(key) or ord(key.upper())
        t = {"text": "\r"} if key == "Enter" else {}
        self.cmd("Input.dispatchKeyEvent", type="keyDown", key=key, windowsVirtualKeyCode=v, modifiers=mods, **t)
        self.cmd("Input.dispatchKeyEvent", type="keyUp", key=key, windowsVirtualKeyCode=v, modifiers=mods)
        self.settle(60)

    def type(self, text):
        self.cmd("Input.insertText", text=text)
        self.settle(60)

    def drop(self, paths, at=None):
        x, y = (at or (700, 420))[:2]
        data = {"items": [], "files": [os.path.abspath(p) for p in paths], "dragOperationsMask": 1}
        for k in ("dragEnter", "dragOver", "drop"):
            self.cmd("Input.dispatchDragEvent", type=k, x=x, y=y, data=data)
        self.settle(250)

    def pick(self, answer):
        """What the next Windows dialog "answers": a path, several, or None for Cancel."""
        with open(os.path.join(self.dir, "pick.json"), "w", encoding="utf-8") as f:
            json.dump(answer, f)

    def add(self, paths):
        """Files straight into the list (when dropping isn't what's being tested)."""
        self.js("await call('add', %s); return 1" % json.dumps([os.path.abspath(p) for p in paths]))
        self.settle(250)

    def shot(self, name):
        self.settle(230)
        r = self.cmd("Page.captureScreenshot", format="png")
        p = os.path.join(OUT, name + ".png")
        with open(p, "wb") as f:
            f.write(base64.b64decode(r["data"]))
        return p

    def hwnd(self):
        got = []
        P = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.LPARAM)

        def one(h, _):
            pid = wintypes.DWORD()
            ctypes.windll.user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            n = ctypes.create_unicode_buffer(80)
            ctypes.windll.user32.GetClassNameW(h, n, 80)
            if pid.value == self.p.pid and n.value.startswith("DropConvertWindow"):
                got.append(h)
            return 1
        ctypes.windll.user32.EnumWindows(P(one), 0)
        return got[-1]

    def size(self, w, h):
        ctypes.windll.user32.SetWindowPos(self.hwnd(), None, 0, 0, w, h, 0x16)
        self.settle(350)

    def ok(self, name, cond, note=""):
        if not cond:
            self.fails += 1
        print(("ok    " if cond else "FAIL  ") + name + ("" if cond or not note else "   " + str(note)[:300]), flush=True)
        return cond

    def stop(self):
        try:
            self.js("post({quit:1}); return 1")
            self.p.wait(4)
        except Exception:
            pass
        if self.p.poll() is None:
            self.p.kill()  # (only ever the one started here)
        for e in self.errors:
            print("PAGE ERROR", e)
        t = self.said()
        if "Traceback" in t or "PAGE" in t:
            print("LOG", t)
        self.log.close()
        if not self.keep:
            for _ in range(20):  # (its engine lets go of the folder a moment later)
                shutil.rmtree(self.dir, ignore_errors=True)
                if not os.path.exists(self.dir):
                    break
                time.sleep(.1)

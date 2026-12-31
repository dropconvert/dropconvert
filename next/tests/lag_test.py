"""How far the page trails the window's edge while it's resized, seen on the real screen (one row of the
test window's own pixels): the right card's edge should always sit the same distance from the window's."""
from look import *
u, g = ctypes.windll.user32, ctypes.windll.gdi32
for f, r in ((u.GetDC, ctypes.c_void_p), (g.CreateCompatibleDC, ctypes.c_void_p), (g.CreateCompatibleBitmap, ctypes.c_void_p), (g.SelectObject, ctypes.c_void_p)): f.restype = r
V = ctypes.c_void_p; ctypes.windll.shcore.SetProcessDpiAwareness(2)
class BI(ctypes.Structure): _fields_ = [("a", ctypes.c_uint32), ("w", ctypes.c_int32), ("h", ctypes.c_int32), ("p", ctypes.c_uint16), ("b", ctypes.c_uint16)] + [(k, ctypes.c_uint32) for k in ("c", "d", "e", "f", "g", "i")]
g.CreateDIBSection.restype = V; bits = V(); sdc = V(u.GetDC(None)); mdc = V(g.CreateCompatibleDC(sdc)); dib = V(g.CreateDIBSection(sdc, ctypes.byref(BI(40, 400, -1, 1, 32)), 0, ctypes.byref(bits), None, 0)); g.SelectObject(mdc, dib); buf = (ctypes.c_uint32 * 400).from_address(bits.value)
def row(x, y): assert g.BitBlt(mdc, 0, 0, 400, 1, sdc, int(x), int(y), 0x00CC0020), (x, y); g.GdiFlush(); return [v & 0xFFFFFF for v in buf]
class Lag(Look):
    def right(self, h, y):
        R = wintypes.RECT(); P = wintypes.POINT(0, 0); u.GetClientRect(V(h), ctypes.byref(R)); u.ClientToScreen(V(h), ctypes.byref(P)); px = row(P.x + R.right - 400, P.y + y); return R.right, px
    def run(self, a, b, secs=3.0):
        h = self.hwnd(); u.SetWindowPos(V(h), V(-1), 0, 0, a, 940, 0x12); self.settle(500); y = int(self.js("const r=UI.pv.getBoundingClientRect();return r.y+r.height*.5")); w, px = self.right(h, y); bg = px[-3]; edge = next((i for i in range(399, 0, -1) if px[i] != bg), 0); assert edge, set(px)
        import threading; go = [1]
        def move():
            t0 = time.perf_counter()
            while go[0]:
                k = (time.perf_counter() - t0) / 1.0 % 2; k = k if k < 1 else 2 - k; u.SetWindowPos(V(h), None, 0, 0, int(a + (b - a) * k), 940, 0x16); time.sleep(.004)
        t = threading.Thread(target=move); t.start(); off = []; end = time.perf_counter() + secs
        while time.perf_counter() < end:
            w, px = self.right(h, y); w2 = self.right(h, y)[0]
            if w != w2: continue
            e = next((i for i in range(399, 0, -1) if px[i] != bg), 399); off.append(e - edge)
        go[0] = 0; t.join(); s = sorted(abs(o) for o in off); cut = sum(o > 8 for o in off)
        return "%4d looks: typically %d px behind, 95%% within %d, worst %d; cut off at the right in %d%%" % (len(s), s[len(s) // 2], s[int(len(s) * .95)], s[-1], 100 * cut // len(s))
if __name__ == "__main__":
    with Lag(name="lag", settings={}) as d:
        d.add([D + n for n in ("Garden planner.pdf", "Sunset hills.jpg")]); [print(d.run(1300, 1700)) for _ in range(3)]

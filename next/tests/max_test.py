"""Films the test window going full screen and back (over a plain backdrop of our own, so nothing else is
seen), and says what each frame shows: backdrop, unpainted colour, or a page smaller than its window."""
from look import *
import threading, tkinter as tk
from PIL import Image
ctypes.windll.shcore.SetProcessDpiAwareness(2)
u, g = ctypes.windll.user32, ctypes.windll.gdi32; V = ctypes.c_void_p
for f in (u.GetDC, g.CreateCompatibleDC, g.CreateDIBSection, g.SelectObject): f.restype = V
class BI(ctypes.Structure): _fields_ = [("a", ctypes.c_uint32), ("w", ctypes.c_int32), ("h", ctypes.c_int32), ("p", ctypes.c_uint16), ("b", ctypes.c_uint16)] + [(k, ctypes.c_uint32) for k in ("c", "d", "e", "f", "g", "i")]
def main(tag, start=(1190, 860), theme="light"):
    x0, y0, x1, y1 = left_screen(); W, H = x1 - x0, y1 - y0; w, h = W // 3, H // 3
    root = tk.Tk(); root.overrideredirect(True); root.configure(bg="#ff00ff"); root.geometry("%dx%d+%d+%d" % (W, H, x0, y0)); root.attributes("-topmost", True); root.update()
    with Look(name="max", size=start, settings={"theme": theme}) as d:
        d.add([D + n for n in ("Garden planner.pdf", "Sunset hills.jpg")]); hw = d.hwnd(); u.SetWindowPos(V(hw), V(-1), x0 + 260, y0 + 120, 0, 0, 0x11); root.update(); d.settle(700)
        sdc = V(u.GetDC(None)); mdc = V(g.CreateCompatibleDC(sdc)); g.SetStretchBltMode(mdc, 3)
        def film(secs):
            got = []; t0 = time.perf_counter()
            while time.perf_counter() - t0 < secs:
                bits = V(); b = V(g.CreateDIBSection(sdc, ctypes.byref(BI(40, w, -h, 1, 32)), 0, ctypes.byref(bits), None, 0)); old = V(g.SelectObject(mdc, b)); ctypes.windll.dwmapi.DwmFlush()
                g.StretchBlt(mdc, 0, 0, w, h, sdc, x0, y0, W, H, 0x00CC0020); g.GdiFlush(); got.append((time.perf_counter() - t0, ctypes.string_at(bits, w * h * 4))); g.SelectObject(mdc, old); g.DeleteObject(b)
            return [(t, Image.frombuffer("RGB", (w, h), s, "raw", "BGRX", 0, 1)) for t, s in got]
        out = []
        for what in ("max", "back"):
            box = d.at('#ctl [data-w="max"]'); res = []; t = threading.Thread(target=lambda: res.extend(film(1.1))); t.start(); time.sleep(.12); d.mouse("mouseMoved", *box[:2]); d.mouse("mousePressed", box[0], box[1], button="left", clickCount=1, buttons=1); d.mouse("mouseReleased", box[0], box[1], button="left", clickCount=1); t.join(); root.update()
            seen = []; last = None
            for tt, im in res:
                s = im.tobytes()
                if s != last: seen.append((tt, im)); last = s
            print("%-5s %d frames filmed, %d different, moving for %d ms" % (what, len(res), len(seen), 1000 * (seen[-1][0] - seen[1][0]) if len(seen) > 1 else 0)); out.append(seen); d.settle(400)
        n = max(map(len, out)); cols = 6; rows = [(min(24, len(s)) + cols - 1) // cols for s in out]; S = Image.new("RGB", (cols * 420, sum(rows) * (420 * h // w + 6) + 20), "#fff"); y = 0
        for s, r in zip(out, rows):
            for i, (tt, im) in enumerate(s[:24]): S.paste(im.resize((414, 414 * h // w)), (i % cols * 420, y + i // cols * (420 * h // w + 6)))
            y += r * (420 * h // w + 6) + 20
        S.save(os.path.join(OUT, "max_%s.png" % tag))
    root.destroy()
if __name__ == "__main__": main(sys.argv[1] if len(sys.argv) > 1 else "now", theme=sys.argv[2] if len(sys.argv) > 2 else "light")

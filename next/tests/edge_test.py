"""Resizes the window over and over and looks at its right and bottom edges on the real screen
(only inside the window): black, white or stale strips would show up as odd colours."""
from look import *
from PIL import ImageGrab
import collections
u = ctypes.windll.user32
for look, bg in (("light", (243, 245, 249)), ("dark", None)):
    with Look(name="edge" + look, settings={"theme": look, "color": "Cream" if look == "light" else "Blue"}) as d:
        d.add([D + n for n in ("Garden planner.pdf", "Sunset hills.jpg")]); h = d.hwnd(); u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x13); d.settle(300)
        T = d.js("S.T"); C = [tuple(int(T[k][i:i + 2], 16) for i in (1, 3, 5)) for k in ("bg", "card", "edge", "dim", "accent")]
        near = lambda p: any(sum(abs(a - b) for a, b in zip(p[:3], c)) < 40 for c in C)
        R = wintypes.RECT(); odd = n = late = 0; worst = 0; kept = None; t0 = time.time(); k = 0
        while time.time() - t0 < 8:
            k += 1; a = abs((k * 23) % 800 - 400); u.SetWindowPos(h, None, 0, 0, 1200 + a, 800 + a // 3, 0x16)
            if k % 2: continue
            u.GetClientRect(h, ctypes.byref(R)); P = wintypes.POINT(0, 0); u.ClientToScreen(h, ctypes.byref(P)); x, y, w, hh = P.x, P.y, R.right, R.bottom
            im = ImageGrab.grab((x + w - 14, y + 60, x + w - 2, y + hh - 40), all_screens=True); im2 = ImageGrab.grab((x + 300, y + hh - 14, x + w - 40, y + hh - 2), all_screens=True); n += 1
            for i in (im, im2):
                px = list(i.convert("RGB").resize((max(1, i.width // 3), max(1, i.height // 3)), 0).getdata()); bad = sum(p == (0, 0, 0) for p in px) / len(px); worst = max(worst, bad); late += sum(not near(p) for p in px) / len(px) > .02
                if bad > .02: print('   ', 'right' if i is im else 'bottom', (x, y, w, hh), '%.0f%%' % (bad * 100)) if odd < 14 else 0; odd += 1; kept = kept or i.save(os.path.join(OUT, "edge_%s.png" % look)) or collections.Counter(px).most_common(2)
        print("%-5s %d looks: black in %d (worst %.0f%%), a frame behind in %d" % (look, n, odd, worst * 100, late))

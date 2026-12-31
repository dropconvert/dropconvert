"""How smooth resizing is, and how fast the rest, with real files listed."""
from look import *
u = ctypes.windll.user32
FR = "window.FR=[];(function f(t){FR.push([t,innerWidth,innerHeight]);requestAnimationFrame(f)})(performance.now());return 1"
def sweep(d, a, b, secs=2.0):
    h = d.hwnd(); u.SetWindowPos(h, None, 0, 0, a[0], a[1], 0x16); d.settle(500); d.js("FR.length=0;return 1")
    t0 = time.perf_counter(); n = 0
    while True:
        k = (time.perf_counter() - t0) / secs
        if k >= 1: break
        k = 1 - abs(2 * k - 1)
        u.SetWindowPos(h, None, 0, 0, int(a[0] + (b[0] - a[0]) * k), int(a[1] + (b[1] - a[1]) * k), 0x16); n += 1; time.sleep(.004)
    d.settle(200); f = d.js("FR"); f = [x for x in f if True]
    f = f[:max(i for i in range(1, len(f)) if f[i][1:] != f[i - 1][1:]) + 1]
    sizes = sum(1 for i in range(1, len(f)) if f[i][1:] != f[i - 1][1:]); gaps = sorted(f[i][0] - f[i - 1][0] for i in range(1, len(f)))
    return "%3d sizes a second, typical frame %4.1f ms, 99%% within %4.1f ms, worst %4.1f ms" % (sizes / secs, gaps[len(gaps) // 2], gaps[int(len(gaps) * .99)], gaps[-1])
with Look(name="speed", settings={}) as d:
    print("start: page up %(page)d ms, tools ready %(tools)d ms" % d.js("await call('timing')" if 0 else "return await call('timing')"))
    d.add([D + n for n in ("Garden planner.pdf", "Sunset hills.jpg", "Lake morning.jpg", "Green valley.jpg")]); d.js(FR)
    for _ in range(3): print("tools, wide      ", sweep(d, (1300, 900), (1700, 1000)))
    print("across the line   ", sweep(d, (1120, 760), (1500, 940)))
    d.js("UI.links[1].click();return 1"); print("To images, across ", sweep(d, (1120, 760), (1500, 940)))
    u.SetWindowPos(d.hwnd(), None, 0, 0, 1500, 940, 0x16); d.settle(400)
    t = d.js("const o=[];for(let k=0;k<18;k++){const t=performance.now();UI.links[k%9].click();await new Promise(r=>requestAnimationFrame(()=>setTimeout(r)));o.push(performance.now()-t);await new Promise(r=>setTimeout(r,120))}return o")
    print("switching tools    typical %.1f ms, worst %.1f ms" % (sorted(t)[9], max(t)))
    d.js("UI.links[9].click();return 1"); d.drop([D + "Garden planner.pdf"]); d.settle(600); print("viewer, resizing  ", sweep(d, (1300, 860), (1700, 1000)))
    t = d.js("const t=performance.now();call('set','dark',true);while(!S.dark)await new Promise(r=>setTimeout(r));await new Promise(r=>requestAnimationFrame(()=>setTimeout(r)));return performance.now()-t"); print("light to dark      %.0f ms" % t)

"""Reloading at once on a first visit, while the offline copy is still being saved: the page mustn't wait for it."""
from drive import *
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port; t = []; end = time.time() + 40
while time.time() < end:
    with Phone("about:blank", (1440, 860), 1, "windows") as p:
        for k in range(6):
            p.cmd("Page.navigate", url=u + "?%d" % k); time.sleep([.15, .3, .45, .6, .8, 1][(len(t) + k) % 6])
            a = time.time(); p.go(u); t.append(round(time.time() - a, 1))
            p.go("about:blank"); p.cmd("Storage.clearDataForOrigin", origin=u[:-1], storageTypes="all")
            if time.time() > end: break
print("%d quick reloads, slowest %.1f s, over 3 s: %s" % (len(t), max(t), [x for x in t if x > 3])); sys.exit(max(t) > 3)

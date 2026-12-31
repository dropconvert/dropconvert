"""No files yet: the drop area takes the room that recent exports don't need."""
from look import *
n = []
for size in ((1500, 940), (1138, 930), (1100, 740)):
    for rec in (0, 3):
        r = [{"path": os.path.abspath(D + x), "at": time.time() - 4000 * k} for k, x in enumerate(("Garden planner.pdf", "Sunset hills.jpg", "Lake morning.jpg")[:rec])]
        with Look(name="em", size=size, settings={"recent": r, "recent_pdfs": [{"path": x["path"], "page": 0} for x in r[:1]]}) as d:
            t = "e%d_%d" % (size[1], rec); a = d.at("#files"); d.look(t); n.append(t); print("     ", size, "recents", d.js("S.recent.length"), "drop area %d x %d" % tuple(a[4:6]), "card", d.js("getComputedStyle(UI.side).display!='none'"))
            d.js("UI.links[1].click();return 1"); d.look(t + "i"); d.js("UI.links[9].click();return 1"); d.settle(200); d.look(t + "v"); n.append(t + "v")
            d.js("UI.links[0].click();await call('add',%s);return 1" % json.dumps([D + "Garden planner.pdf"])); d.ok("files come in as before", d.wait("UI.pv.offsetHeight>100", 4))
sheet(n, "empties", 4, 700)

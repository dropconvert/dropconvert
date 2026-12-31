"""The top of every page: the title level with the logo, Quick Convert clear of the window's buttons,
the cards right under it, and the top of the window still there to drag it by."""
from look import *
n = []
r = [{"path": os.path.abspath(D + "Garden planner.pdf"), "at": time.time()}]
for size, tag in (((1540, 980), "big"), ((1138, 930), "small")):
    for rec in ([], r):
        with Look(name="top" + tag + str(len(rec)), size=size, settings={"recent": rec}) as d:
            box = lambda e: d.js("const r=(%s).getBoundingClientRect();return [r.x,r.y,r.right,r.bottom]" % e)
            def check(what):
                h = "[...document.querySelectorAll('.page')].find(p=>p.offsetWidth)"; ctl, q, t, k, l = box("$('#ctl')"), box(h + ".querySelector('.quickbtn')"), d.js("const g=document.createRange();g.selectNodeContents(%s.querySelector('h1'));const r=g.getBoundingClientRect();return [r.x,r.y,r.right,r.bottom]" % h), box(h + ".querySelector('.kinds')"), box("UI.logo")
                cards = d.js("return [...%s.querySelectorAll('.card,.drop.big')].filter(e=>e.offsetWidth).map(e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.right,r.bottom]})" % h)
                p = box(h + ".querySelector('.help')"); hit = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
                bad = [w for w, x in (("help/kinds", hit(p, k)), ("help on the kinds' line", abs((p[1] + p[3]) - (k[1] + k[3])) > 1.2), ("help/quick", hit(p, q)), ("help/ctl", hit(p, ctl)), ("help/cards", any(hit(c, p) for c in cards)), ("help in line with the cards", min(abs(c[2] - p[2]) for c in cards) > 1.5), ("quick/ctl", hit(q, ctl)), ("quick/kinds", hit(q, k)), ("quick/title", hit(q, t)), ("cards/ctl", any(hit(c, ctl) for c in cards)), ("cards/quick", any(hit(c, q) for c in cards)), ("logo level", abs((l[1] + l[3]) - (t[1] + t[3])) > 2), ("quick beside ?, same line and height", abs(q[1] - p[1]) > .6 or abs(q[3] - p[3]) > .6 or not 6 < p[0] - q[2] < 14 or q[3] - q[1] < 35)) if x]
                first = min(c[1] for c in cards if c[0] <= t[0] + 5); d.ok("%s %s%d" % (what, tag, len(rec)), not bad and 90 < first < 102, (bad, first, q)); d.look("t_%s_%s%d" % (what, tag, len(rec))); n.append("t_%s_%s%d" % (what, tag, len(rec)))
            check("empty"); d.js("UI.links[9].click();return 1"); d.settle(200); check("viewempty"); d.click(".quickbtn"); d.settle(200); check("quick"); d.js("await call('quick_close');return 1")
            d.drop([D + "Garden planner.pdf"]); d.settle(600); check("view"); d.js("UI.links[1].click();return 1"); d.js("await call('add',%s);return 1" % json.dumps([D + "Garden planner.pdf"])); d.settle(500); check("files")
            d.ok("the logo's menu opens at its very top", (d.click((90, 16)), d.settle(150), d.js("!!popNow"))[2]); d.key("Escape")
sheet(n, "tops", 5, 700)

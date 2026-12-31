"""Every icon on every page, at its real pixels: which sit between two pixels (and so look soft),
and a sheet of them all enlarged 6x without smoothing."""
from look import *
from PIL import Image
JS = """const o=[];const pop=[...document.querySelectorAll('#layer .pop, #layer .modal')].pop();for(const e of (pop||document).querySelectorAll('svg:not(.ov)')){const r=e.getBoundingClientRect();if(!r.width||!r.height||r.right<0||r.x>innerWidth||r.y>innerHeight||getComputedStyle(e).visibility=='hidden')continue;const t=e.parentElement;o.push([r.x,r.y,r.width,r.height,(t.id||t.className||t.tagName)+' '+(t.textContent||t.dataset.tip||t.ariaLabel||'').trim().slice(0,16)])}return o"""
got, off = {}, {}
def take(d, page):
    d.mouse("mouseMoved", 3, 300); p = d.shot("cr_" + page); im = Image.open(p).convert("RGB")
    for x, y, w, h, n in d.js(JS):
        f = max(abs(x - round(x)), abs(y - round(y)))
        if f > .02 or abs(w - round(w)) > .02: off[n] = (page, round(x % 1, 2), round(y % 1, 2), w)
        k = (n, w)
        if k not in got: got[k] = im.crop((int(x) - 3, int(y) - 3, int(x + w) + 4, int(y + h) + 4))
with Look(name="crisp") as d:
    d.add([D + n for n in ("Garden planner.pdf", "Sunset hills.jpg")]); take(d, "tools")
    d.click(".cog"); take(d, "set"); d.key("Escape"); d.click(".help"); take(d, "help"); d.key("Escape"); d.click(".brand"); take(d, "brand"); d.key("Escape"); d.js("UI.links[1].click();return 1"); d.click(".file:nth-child(2) .n"); d.settle(300); take(d, "img"); d.js("await call('clear');return 1"); take(d, "empty")
    for k in ("info", "ask", "error"): d.js("ask('A title','And a line of words.','%s');return 1" % k); take(d, "b" + k); d.key("Escape")
    d.click(".quickbtn"); d.drop([D + "Sunset hills.jpg"]); d.click("text=PNG"); take(d, "quick"); d.js("await call('quick_close',false);UI.links[9].click();return 1"); d.drop([D + "Garden planner.pdf"]); d.settle(600); take(d, "view"); d.js("passwordPop();return 1"); take(d, "pw"); d.key("Escape"); d.js("printPanel();return 1"); d.settle(400); take(d, "print")
soft = []
for (n, w), im in got.items():  # how much of an icon is neither its colour nor the background
    px = list(im.getdata()); bg = max(set(px), key=px.count); far = lambda p, q: sum(abs(a - b) for a, b in zip(p, q)); ink = max(px, key=lambda p: far(p, bg)); T = far(ink, bg) or 1
    half = sum(.12 < far(p, bg) / T < .88 for p in px); full = sum(far(p, bg) / T >= .88 for p in px); soft.append((half / max(1, half + full), n))
print(len(got), "icons, soft pixels on average %.0f%%" % (100 * sum(s for s, _ in soft) / len(soft))); print("softest:", [(n, round(s, 2)) for s, n in sorted(soft, reverse=True)[:8]])
W, S = 14, Image.new("RGB", (14 * 200, (len(got) // 14 + 1) * 200), "#777")
for i, im in enumerate(got.values()): im = im.crop((0, 0, min(im.width, 33), min(im.height, 33))); S.paste(im.resize((im.width * 6, im.height * 6), 0), (i % W * 200, i // W * 200))
S.save(os.path.join(OUT, "crisp.png"))

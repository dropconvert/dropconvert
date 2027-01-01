"""What's new: tucked at the foot of Settings, in every language, nothing cut off, and Settings is still there behind it."""
from look import *
from PIL import Image
o = []
for look, L in (("light", "en"), ("dark", "en"), ("light", "de"), ("light", "fr"), ("light", "es"), ("light", "pt")):
    with Look(name="news" + look + L, size=(1300, 860), settings={"theme": look, "dark": look == "dark", "language": L}) as d:
        d.ok(L + ": nothing comes up by itself", d.js("modals.length") == 0); d.js("settingsPanel();return 1"); d.settle(500); L == "en" and o.append(Image.open(d.shot("news_set_" + look)).convert("RGB")); d.click(".newsb"); d.settle(500); t = d.js("document.querySelector('.news').innerText"); d.ok(L + ": the newest version first", "0.1.1" in t and t.index("0.1.1") < t.index("0.1.0"), t); L == "en" and o.append(Image.open(d.shot("news_" + look)).convert("RGB"))
        d.ok(L + ": every line is translated", L == "en" or not d.js("return F.changes.flatMap(c=>c[1]).filter(l=>tr(l)===l&&!l.startsWith('Version '))"), d.js("return F.changes.flatMap(c=>c[1]).filter(l=>tr(l)===l&&!l.startsWith('Version '))")); d.ok(L + ": nothing cut off", not d.js("return [...document.querySelectorAll('.news *,.setfoot *')].filter(e=>e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).display!=='inline').map(e=>e.innerText)")); d.js("modals[modals.length-1].close();return 1"); d.settle(300); d.ok(L + ": closed: back in Settings", d.js("modals.length") == 1)
w, h = o[0].size; S = Image.new("RGB", (2 * w + 16, 2 * h + 16), "#c9ced6"); [S.paste(x, (i % 2 * (w + 16), i // 2 * (h + 16))) for i, x in enumerate(o)]; S.save("S:/ClaudePDFConverter/work/arc/news.png")

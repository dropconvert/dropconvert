"""Every icon the app has, at every size it's shown in, drawn by the page itself and enlarged 6x; and
how soft each is: the share of its pixels that are neither ink nor paper in the straight parts."""
from look import *
from PIL import Image
SIZES = (14, 16, 18, 20, 22, 24, 26)
with Look(name="sheet", size=(1500, 940)) as d:
    ks = d.js("Object.keys(ICONS).filter(k=>k!='logo')")
    d.js("document.body.replaceChildren(...%s.map((k,r)=>{const e=document.createElement('div');e.style.cssText=`position:fixed;left:${8+Math.floor(r/24)*200}px;top:${8+(r%%24)*36}px;display:flex;gap:4px;align-items:center;height:32px;color:#0f172a`;for(const n of %s){const s=icon(k);s.style.cssText=`width:${n}px;height:${n}px`;e.append(s)}return e}));document.body.style.background='#fff';crisp();return 1" % (json.dumps(ks), json.dumps(SIZES))); d.settle(400)
    im = Image.open(d.shot("icons_all")).convert("L")
soft = []
for r, k in enumerate(ks):
    x = 8 + r // 24 * 200; y = 8 + r % 24 * 36
    for n in SIZES:
        px = list(im.crop((x, y + (32 - n) // 2, x + n, y + (32 - n) // 2 + n)).getdata()); ink = sum(p < 60 for p in px); mid = sum(60 <= p < 215 for p in px); soft.append((mid / max(1, ink + mid), k, n)); x += n + 4
print(len(ks), "icons at", len(SIZES), "sizes; soft on average %.0f%%" % (100 * sum(s[0] for s in soft) / len(soft))); print("softest:", [(k, n, round(s, 2)) for s, k, n in sorted(soft, reverse=True)[:14]])
im = Image.open(os.path.join(OUT, "icons_all.png")).convert("RGB").crop((0, 0, 620, 880)); im.resize((620 * 3, 880 * 3), 0).save(os.path.join(OUT, "icons_all_big.png"))

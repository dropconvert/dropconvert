"""The README's three chips under the big buttons (docs/chip_*_light.png and _dark.png), like the app's own."""
from look import *
from PIL import Image
CUR = '<svg viewBox="0 0 24 24"><path d="M5 4l5.500 15 2.300-6.200 6.200-2.300z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>'
TAG = '<svg viewBox="0 0 24 24"><path d="M4 5.500v6l8.500 8.500 7-7-8.500-8.500h-5.500a1.500 1.500 0 0 0-1.500 1z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><circle cx="8.300" cy="8.800" r="1.300" fill="currentColor"/></svg>'
L = [("tour", CUR, "Click through the app"), ("install", "", "How to install"), ("new", TAG, "What's new")]
with Look(name="glinks", size=(1190, 860)) as d:
    d.js("document.getElementById('app').style.display='none';document.querySelectorAll('#ctl,#grip').forEach(e=>e.style.display='none');document.documentElement.style.background=document.body.style.background='transparent';return 1")
    d.cmd("Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0}); d.cmd("Emulation.setDeviceMetricsOverride", width=1100, height=400, deviceScaleFactor=3, mobile=False)
    for m, bg, fg, ac in (("light", "#edf1f6", "#0f172a", "#2563eb"), ("dark", "#28303b", "#f4f6f9", "#4d94f8")):
        for k, svg, t in L:
            r = d.js("""document.getElementById('chip')?.remove();const b=document.createElement('div');b.id='chip';b.style.cssText='position:fixed;left:100px;top:100px;z-index:9999;height:38px;padding:0 17px 1px 13px;border-radius:99px;background:%s;color:%s;display:inline-flex;align-items:center;gap:8px;font:15.500px "Segoe UI Semibold";white-space:nowrap';
              let i;if(%s){const g=document.createElement('div');g.innerHTML=%s;i=g.firstChild}else i=icon('p_tray');i.style.cssText='width:19px;height:19px;flex:none;color:%s';b.append(i,Object.assign(document.createElement('span'),{textContent:%s}));document.body.append(b);crisp();const q=b.getBoundingClientRect();return [q.x,q.y,q.width,q.height]""" % (bg, fg, json.dumps(bool(svg)), json.dumps(svg), ac, json.dumps(t)))
            d.settle(150); s = d.cmd("Page.captureScreenshot", format="png", clip={"x": r[0], "y": r[1], "width": r[2], "height": r[3], "scale": 1}); f = os.path.join(ROOT, "docs", "chip_%s_%s.png" % (k, m)); open(f, "wb").write(base64.b64decode(s["data"])); print(k, m, Image.open(f).size)

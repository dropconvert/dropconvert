"""The README's two buttons (docs/download.png, docs/browser.png), drawn by the app's own page so it matches its buttons."""
from look import *
from PIL import Image
GLOBE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c5.500 5 5.500 13 0 18M12 3c-5.500 5-5.500 13 0 18"/></svg>'
with Look(name="gtop", size=(1190, 860)) as d:
    d.js("""document.getElementById('app').style.display='none';document.querySelectorAll('#ctl,#grip').forEach(e=>e.style.display='none');document.documentElement.style.background=document.body.style.background='transparent';
      const make=(id,top,color,text,ic)=>{const b=document.createElement('div');b.id=id;b.style.cssText='position:fixed;left:100px;top:'+top+'px;z-index:9999;height:60px;padding:0 30px 2px 24px;border-radius:99px;background:'+color+';color:#fff;display:inline-flex;align-items:center;gap:13px;font:21px "Segoe UI Semibold";letter-spacing:.2px;white-space:nowrap';b.append(ic,Object.assign(document.createElement('span'),{textContent:text}));ic.style.cssText='width:28px;height:28px';document.body.append(b)};
      const g=document.createElement('div');g.innerHTML=%s;make('dl',100,'#16a34a','Download for Windows',icon('p_tray'));make('web',200,'#2563eb','Try it in your browser',g.firstChild);crisp();return 1""" % json.dumps(GLOBE))
    d.cmd("Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0}); d.cmd("Emulation.setDeviceMetricsOverride", width=1100, height=400, deviceScaleFactor=3, mobile=False); d.settle(400)
    for k, n in (("dl", "download"), ("web", "browser")):
        r = d.js("const q=document.getElementById('%s').getBoundingClientRect();return [q.x,q.y,q.width,q.height]" % k)
        s = d.cmd("Page.captureScreenshot", format="png", clip={"x": r[0], "y": r[1], "width": r[2], "height": r[3], "scale": 1}); f = os.path.join(ROOT, "docs", n + ".png"); open(f, "wb").write(base64.b64decode(s["data"])); im = Image.open(f); print(n, im.size, im.mode, im.getpixel((0, 0)))

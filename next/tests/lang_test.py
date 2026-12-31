"""Panels and the viewer in another language: nothing cut off. python lang_test.py de"""
from look import *
L = sys.argv[1]
with Look(name="lang_" + L, size=(1100, 740) if "small" in sys.argv else (1500, 940), settings={"language": L}) as d:
    d.js("window.MISS=new Set;const o=trNew;trNew=s=>{const r=o(s);if(r===s&&/[a-z]{3}/.test(s))MISS.add(s);return r};return 1")
    n = []
    def lk(x): d.look("l_%s_%s" % (L, x)); n.append("l_%s_%s" % (L, x))
    d.settle(200); side = d.js("const R=UI.brand.parentNode.getBoundingClientRect().right;return [...document.querySelectorAll('.nav a span,.badge,.foot .dark span')].filter(e=>{const g=document.createRange();g.selectNodeContents(e);const r=g.getBoundingClientRect();return r.right>R-6||r.height>30}).map(e=>e.textContent)"); d.ok("sidebar words fit, on one line", not side, side)
    d.click(".cog"); lk("set"); d.key("Escape"); d.click(".help"); lk("help"); d.key("Escape"); d.click("#opts .head .chip"); lk("prof"); d.key("Escape")
    d.click(".quickbtn"); d.drop([D + "Sunset hills.jpg"]); lk("quick"); d.js("await call('quick_close',false);UI.links[9].click();return 1"); d.settle(200); lk("vnone"); d.drop([D + "Garden planner.pdf"]); d.settle(500)
    d.js("setTool('draw');return 1"); lk("view"); d.js("signPanel(()=>1);return 1"); d.settle(200); lk("sign"); d.key("Escape"); d.js("printPanel();return 1"); d.settle(500); lk("print"); d.key("Escape"); d.js("passwordPop();return 1"); d.settle(100); lk("pw"); d.key("Escape"); d.js("numbersPop();return 1"); d.settle(100); lk("num"); d.key("Escape")
    print(L, "problems", d.fails, "| still English:", d.js("[...MISS]")); sheet(n, "l_" + L, 2, 900)

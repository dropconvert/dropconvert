"""The part of a video that becomes a GIF, at every size of window, in German and dark too: nothing cut off."""
from look import *
V = os.path.join(ROOT, "web", "tests", "samples", "A day outside.mp4"); n = []
PICK = sys.argv[1:]
for tag, size, st in (("narrow", (900, 640), {}), ("usual", (1190, 860), {"language": "de"}), ("wide", (1500, 940), {"theme": "dark"}), ("run", (1900, 1000), {"language": "fr"})):
    if PICK and tag not in PICK: continue
    with Look(name="part_" + tag, size=size, settings=st) as d:
        d.js("UI.links[8].click();return 1"); d.drop([V]); d.wait("S.files.length===1", 5); d.js("opt('media_fmt','GIF');optsPart();return 1"); d.ok(tag + ": the strip", d.wait("document.querySelector('.strip')&&document.querySelector('.pg.film')", 10) if d.js("pvOn()") else d.wait("document.querySelector('.strip')", 10)); d.settle(900)
        d.js("const s=document.querySelector('.strip');s.focus();for(let i=0;i<4;i++)s.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));return 1"); d.settle(1200); d.ok(tag + ": the arrow keys move it", abs(d.js("gifSecs(S.opts.gif_from)") - 2) < .06, d.js("S.opts.gif_from")); r = d.js("(b=>[b.width,b.height])(document.querySelector('.strip').getBoundingClientRect())"); d.ok(tag + ": wide enough to use", r[0] > 180 and r[1] >= 50, r); d.look("part_" + tag); n.append("part_" + tag); print("part", tag, d.fails)
sheet(n, "part_all", 2, 1000)

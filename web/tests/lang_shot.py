"""screenshots/languages.png: the start screen in each language, and Settings under it."""
import sys
from drive import *
from sheets import sheet
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port; tmp = tempfile.mkdtemp(); a, b = [], []; names = ["English", "Español", "Français", "Deutsch", "Português"]
with Phone(u) as p:
    for l in "en es fr de pt".split():
        p.js("keep.set('lang','%s');keep.set('look','light');return 1" % l); p.go(u); a.append(p.shot(os.path.join(tmp, l + "1.png"))); p.tap(".top .rb"); time.sleep(.4); b.append(p.shot(os.path.join(tmp, l + "2.png")))
sheet(a + b, names * 2, os.path.join(WEB, "screenshots", "languages.png"), 5); shutil.rmtree(tmp)

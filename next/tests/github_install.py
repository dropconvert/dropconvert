"""The README's "Easy install" animation (docs/install.gif, on solid blue). First pictures of the real app with two
photos, in light, then tests/install_gif.py puts them after the installer."""
from look import *
W, H = 1240, 880; T = os.path.join(OUT, "inst", "Documents"); shutil.rmtree(os.path.dirname(T), ignore_errors=True); os.makedirs(T)
PH = [shutil.copy(D + n, T) for n in ("Sunset hills.jpg", "Green valley.jpg")]
shutil.copy(D + "Lake morning.jpg", os.path.dirname(T))
for M in ("light",):
    for f in os.listdir(T): f in ("Sunset hills.jpg", "Green valley.jpg") or os.remove(os.path.join(T, f))
    with Look(name="inst", size=(W + 16, H + 8), settings={"recent": [], "theme": M}) as d:
        d.cmd("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=2, mobile=False); d.settle(500)
        away = lambda: (d.js("document.querySelector('#toast')?.remove();return 1"), d.mouse("mouseMoved", 120, H - 160), d.settle(200)); away(); g = {"drop": d.at(".drop.big")[2:6]}; d.shot("inst_" + M + "_empty")
        d.js("document.querySelector('.drop.big').style.cssText+=';border-color:var(--accent);background:var(--soft);filter:brightness(.97)';return 1"); d.shot("inst_" + M + "_over"); d.js("document.querySelector('.drop.big').removeAttribute('style');return 1")
        d.add(PH); away(); d.settle(500); d.shot("inst_" + M + "_files"); e = d.at("#run .go"); g["go"] = e[2:6]; d.mouse("mouseMoved", *e[:2]); d.settle(200); d.shot("inst_" + M + "_hot"); d.js("UI.go.classList.add('busy');return 1")
        for n in (0, 100): d.js("UI.go.style.setProperty('--p','%d%%');return 1" % n); d.settle(150); d.shot("inst_%s_p%d" % (M, n))
        d.js("UI.go.classList.remove('busy');await call('export');return 1"); d.wait("S.status.kind=='ok'", 20); d.settle(300); away(); d.shot("inst_" + M + "_saved"); g["name"] = d.js("S.recent[0].path.split('\\\\').pop()"); print(g, d.errors[:2])
json.dump(g, open(os.path.join(OUT, "inst.json"), "w")); sys.exit(subprocess.call([sys.executable, os.path.join(ROOT, "tests", "install_gif.py"), "light", "blue"], cwd=os.path.join(ROOT, "tests")))

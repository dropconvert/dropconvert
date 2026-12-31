"""Every card closes on a click beside it, wherever that is (the top strip too), and the app stays open.
Questions, passwords and signatures don't: a stray click mustn't answer or lose them."""
from look import *
with Look(name="off", size=(1540, 980), settings={"recent": [{"path": os.path.abspath(D + "Sunset hills.jpg"), "at": time.time()}]}) as d:
    spots = {"left": (12, 700), "top strip": (700, 8), "corner by the logo": (120, 5), "title": (300, 36), "right edge": (1518, 600)}
    gone = lambda: d.js("!modals.length&&!popNow")
    def every(name, opens, setup=""):
        setup and d.js(setup + ";return 1")
        bad = []
        for w, at in spots.items():
            d.js(opens + ";return 1")
            if not d.wait("modals.length||popNow", 4): bad.append("didn't open"); break
            d.settle(120); d.click(at); d.settle(150)
            if not gone() or d.p.poll() is not None: bad.append(w); d.js("modals.slice().forEach(m=>m.close());shut();return 1")
        d.ok(name + " closes from anywhere", not bad, bad)
    every("preview card", "openRecent(S.recent[0].path)"); every("Settings", "settingsPanel()"); every("a notice", "ask('Title','Words')"); every("the ? list", "helpPanel($('#tools .help'))"); every("Profiles", "profilePanel()"); every("Switch app", "brandMenu()"); every("Recent menu", "recentMenu(UI.prof)")
    d.add([D + "Sunset hills.jpg"]); d.settle(300); every("Crop", "cropPanel()"); d.js("await call('clear');UI.links[9].click();return 1"); d.drop([D + "Garden planner.pdf"]); d.settle(600); every("Print", "printPanel()")
    for name, opens in (("a question", "ask('Save?','','ask',[['No',1,''],['Yes',2,'primary']])"), ("password", "passwordPop()"), ("signature", "signPanel(()=>0)")):
        d.js(opens + ";return 1"); d.wait("modals.length||popNow", 4); d.settle(150); d.click(spots["left"]); d.settle(150); d.ok(name + " stays put", not gone()); d.key("Escape"); d.settle(100); d.js("modals.slice().forEach(m=>m.close());shut();return 1")
    d.ok("the app is still open", d.p.poll() is None); print("off fails", d.fails)

"""The steps to the home screen: each phone browser gets its own path, in every language, and it fits a 320-wide phone. home_test.py"""
from drive import *
I = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "; A = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) "; fails = 0
B = {"Safari 26": (I + "Version/26.0 Mobile/15E148 Safari/604.1", "In Safari", ["Tap the three dots", "Tap Share", "Tap Add to Home Screen"]), "Safari 18": (I + "Version/18.6 Mobile/15E148 Safari/604.1", "In Safari", ["Tap Share", "Tap Add to Home Screen"]),
     "Chrome, iPhone": (I + "CriOS/142.0.0.0 Mobile/15E148 Safari/604.1", "In Chrome", ["Tap Share", "Tap Add to Home Screen"]), "Firefox, iPhone": (I + "FxiOS/145.0 Mobile/15E148 Safari/605.1.15", "", ["Tap Share", "Tap Add to Home Screen"]), "Edge, iPhone": (I + "Version/18.0 EdgiOS/142.0 Mobile/15E148 Safari/604.1", "", ["Tap Share", "Tap Add to Home Screen"]),
     "Instagram, iPhone": (I + "Mobile/15E148 Instagram 400.0", "", ["Open this page in Safari", "Tap Add there"]), "Chrome, Android": (A + "Chrome/142.0.0.0 Mobile Safari/537.36", "In Chrome", ["Tap the three dots", "Tap Add to home screen"]), "Firefox, Android": ("Mozilla/5.0 (Android 15; Mobile; rv:145.0) Gecko/145.0 Firefox/145.0", "In Firefox", ["Tap the three dots", "Tap Add to home screen"]),
     "Samsung": (A + "SamsungBrowser/29.0 Chrome/136.0.0.0 Mobile Safari/537.36", "In Samsung Internet", ["Tap the three lines", "Tap Add to"]), "Edge, Android": (A + "Chrome/142.0.0.0 Mobile Safari/537.36 EdgA/142.0", "", ["Open the browser's menu", "Tap Add to home screen"]), "an app, Android": ("Mozilla/5.0 (Linux; Android 15; SM-S931 Build/A; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/142.0.0.0 Mobile Safari/537.36", "", ["Open this page in Chrome", "Tap Add there"])}
s = serve(); u = "http://127.0.0.1:%d/" % s.server_port
with Phone("about:blank", (320, 640), 1, "iphone") as p:
    for n, (ua, where, steps) in B.items():
        p.cmd("Emulation.setUserAgentOverride", userAgent=ua, platform="iPhone" if "iPhone" in ua else "Linux armv81"); bad = []
        for l in ("en", "es", "fr", "de", "pt"):
            p.go("about:blank"); p.go(u); p.js("keep.set('lang','%s');return 1" % l); p.go("about:blank"); p.go(u); p.js("addHome=null;addIt();return 1"); time.sleep(.25)
            r = p.js("const q=s=>[...document.querySelectorAll('.shade '+s)].map(e=>e.innerText);return {w:q('.where')[0]||'',b:q('.hstep b'),d:q('.hstep .small'),cut:[...document.querySelectorAll('.shade *')].filter(e=>e.offsetWidth&&!e.closest('svg')&&(e.getBoundingClientRect().right>innerWidth||e.getBoundingClientRect().top<0)).length}")
            if l == "en": en = r; right = r["w"] == where and [x[3:] for x in r["b"]] == steps
            elif [x for x, y in zip(r["b"] + r["d"], en["b"] + en["d"]) if x == y]: bad.append(l + ": still English")
            if r["cut"]: bad.append(l + ": cut off")
        ok = right and not bad; fails += not ok; print("ok   " if ok else "FAIL ", n, "" if ok else (en, bad), flush=True)
    if p.errors: fails += 1; print("FAIL  errors", p.errors[:3])
print("home fails", fails)

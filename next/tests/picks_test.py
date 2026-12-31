"""Design choices kept from the old app: each one checked on the real page, with a picture."""
from look import *
from ctypes import wintypes
part = sys.argv[1]; dark = part == "dark"
T = os.path.join(OUT, "Reports " + part); shutil.rmtree(T, ignore_errors=True); os.makedirs(T)
rec = [{"path": os.path.abspath(D + x), "at": time.time() - 4000 * k} for k, x in enumerate(("Garden planner.pdf", "Sunset hills.jpg"))] + [{"path": os.path.abspath(D), "at": time.time() - 90000}]
with Look(name="picks" + part, size=(1880, 1000), settings={"recent": rec, "theme": "dark" if dark else "light", "favorites": [os.path.abspath(D)]}) as d:
    hover = lambda s: d.mouse("mouseMoved", *d.at(s)[:2])
    d.ok("recents have tags", d.js("[...document.querySelectorAll('.rec .type')].map(e=>e.textContent)") == ["PDF", "JPG", ""]); d.shot("k_empty_" + part)
    d.add([D + n for n in ("Garden planner.pdf", "Sunset hills.jpg")]); d.settle(300)
    top = lambda s: d.at(s)[1]
    d.ok("very wide: printer in words", d.js("UI.print.innerText.trim()") == "Export & print", d.js("[UI.run.clientWidth,UI.print.innerText]")); d.ok("very wide: favorites under the folder", top(".favs") > top(".saves"), (top(".favs"), top(".saves")))
    d.ok("file names a bit bolder", "Semibold" in d.js("getComputedStyle($('.file .n')).fontFamily"))
    d.js("await call('folder',%s);await call('export');return 1" % json.dumps(T)); d.ok("exported", d.wait("S.status.kind=='ok'", 15)); d.settle(300)
    d.ok("Saved to, a folder icon, the folder", d.js("UI.status.querySelectorAll('svg').length") == 2 and "…" not in d.js("UI.status.innerText") and d.js("UI.status.innerText").strip().endswith("Reports " + part), d.js("UI.status.innerText")); d.look("k_wide_" + part)
    hover(".help"); d.settle(500); d.ok("? doesn't open when pointed at", not d.js("!!popNow")); d.click(".help"); d.settle(150); d.ok("? opens on a click", d.js("!!popNow")); d.look("k_help_" + part); was = d.js("S.set.check_updates"); d.click("text=Check for updates"); d.settle(300); d.ok("its update switch works", d.js("S.set.check_updates") is (not was)); d.click(".help"); d.settle(150); d.ok("a second click closes it", not d.js("!!popNow"))
    d.click(".recbtn"); d.settle(200); d.look("k_recent_" + part); d.js("window.R=[];window.oldCall=call;return 1"); d.ok("every recent has show in folder", d.js("$$('.pop .xb.end').length==S.recent.length")); d.key("Escape")
    d.js("await call('profile_save','Letters');UI.links[1].click();await call('profile_save','Web pictures');await call('opt','img_fmt','JPG');await call('profile_save','Photos');return 1"); d.click("#opts .chip"); d.settle(200)
    d.ok("profiles grouped by tool", d.js("$$('.pop .group').map(e=>e.innerText.replace(/\\s+/g,' ').trim())") == ["To PDF 1", "To images 2"], d.js("$$('.pop .group').map(e=>e.innerText)")); d.look("k_prof_" + part); d.key("Escape"); d.key("Escape")
    d.js("await call('clear');UI.links[9].click();return 1"); d.drop([D + "Garden planner.pdf"]); d.settle(700)
    ids = lambda: d.js("curDoc().pages.map(p=>p[0])"); a = ids(); d.ok("arrows on the chosen page only", d.js("$$('.th .no button').length") == 2 and d.js("$('.th .no button').disabled")); d.click(".th.on .no button:last-child"); d.settle(400)
    d.ok("down moves it", ids() == [a[1], a[0]] + a[2:], (a, ids())); d.ok("and it stays chosen", d.js("[...pane().sel]") == [1], d.js("[...pane().sel]")); d.look("k_view_" + part); d.click(".th.on .no button:first-child"); d.settle(400); d.ok("up moves it back", ids() == a, ids())
    print(part, "fails", d.fails)
